
"""Payment creation, biller execution, and ledger settlement."""

import os
import uuid
from decimal import Decimal

import httpx
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.dependencies import get_business_rules
from app.modules.accounts.domain import EntryType, validate_hold
from app.modules.accounts.models import User, Wallet
from app.modules.accounts.service import (
    _add_entry_without_commit,
    get_balance,
)
from app.modules.catalog.models import Biller, Service
from app.modules.payments.adapters.aquaco import AquaCoAdapter
from app.modules.payments.adapters.base import (
    BillerPaymentRequest,
    BillerStatus,
)
from app.modules.payments.adapters.electroco import ElectroCoAdapter
from app.modules.payments.adapters.topupnet import TopUpNetAdapter
from app.modules.payments.domain import Payment as DomainPayment
from app.modules.payments.domain import Status
from app.modules.payments.models import OutboxEvent, PaymentEvent
from app.modules.payments.models import Payment as PaymentRecord
from app.modules.payments.pricing import calculate_fee


class PaymentError(Exception):
    """Base payment service error."""


class PaymentValidationError(PaymentError):
    """Invalid payment request."""


class PaymentNotFound(PaymentError):
    """Payment does not exist."""


def _record_transition(
    session: Session,
    payment: PaymentRecord,
    domain: DomainPayment,
) -> None:
    """Persist all transitions produced by the domain state machine."""

    for transition in domain.history:
        payment.status = transition.to_status.value
        session.add(
            PaymentEvent(
                payment_id=payment.id,
                old_status=transition.from_status.value,
                new_status=transition.to_status.value,
                event=transition.event,
                reason=transition.reason,
            )
        )
        session.add(
            OutboxEvent(
                payment_id=payment.id,
                event_type=f"payment.{transition.to_status.value.lower()}",
                payload={
                    "payment_id": payment.id,
                    "reference": payment.reference,
                    "status": transition.to_status.value,
                    "event": transition.event,
                    "reason": transition.reason,
                    "amount": str(payment.amount),
                    "fee": str(payment.fee),
                    "biller_code": payment.biller_code,
                },
            )
        )


def _validate_idempotent_request(
    payment: PaymentRecord,
    service_id: str,
    amount: Decimal,
    biller_request: dict,
) -> None:
    """Ensure a reused idempotency key represents the same request."""

    if (
        payment.service_id != service_id
        or Decimal(payment.amount) != amount
        or payment.biller_request != biller_request
    ):
        raise PaymentValidationError(
            "Idempotency key was already used with a different payment request"
        )


def create_payment(
    session: Session,
    user_id: str,
    service_id: str,
    amount: Decimal,
    biller_request: dict,
    idempotency_key: str,
) -> PaymentRecord:
    """Create a payment and reserve amount plus fee atomically."""

    if not idempotency_key or not idempotency_key.strip():
        raise PaymentValidationError("Idempotency key is required")

    amount = Decimal(str(amount))
    if amount <= 0:
        raise PaymentValidationError("Payment amount must be positive")

    if not isinstance(biller_request, dict):
        raise PaymentValidationError("Biller request must be an object")

    rules = get_business_rules()
    if amount < rules.min_payment or amount > rules.max_payment:
        raise PaymentValidationError("Payment amount is outside allowed limits")

    try:
        user = session.get(User, user_id)
        if user is None:
            raise PaymentValidationError("Customer not found")
        if user.account_status != "ACTIVE":
            raise PaymentValidationError("Customer account is not active")
        if user.wallet is None:
            raise PaymentValidationError("Customer wallet not found")

        wallet = session.scalar(
            select(Wallet)
            .where(Wallet.id == user.wallet.id)
            .with_for_update()
        )
        if wallet is None:
            raise PaymentValidationError("Customer wallet not found")

        existing = session.scalar(
            select(PaymentRecord).where(
                PaymentRecord.user_id == user_id,
                PaymentRecord.idempotency_key == idempotency_key,
            )
        )

        if existing is not None:
            _validate_idempotent_request(
                existing,
                service_id,
                amount,
                biller_request,
            )
            session.commit()
            return existing

        service = session.get(Service, service_id)
        if service is None or not service.active:
            raise PaymentValidationError("Service is not available")

        biller = session.get(Biller, service.biller_id)
        if biller is None or not biller.active:
            raise PaymentValidationError("Biller is not available")

        if service.min_amount is not None and amount < service.min_amount:
            raise PaymentValidationError("Amount is below service minimum")
        if service.max_amount is not None and amount > service.max_amount:
            raise PaymentValidationError("Amount exceeds service maximum")

        required_fields = service.required_fields or []
        if isinstance(required_fields, list):
            field_names = [
                field["name"] if isinstance(field, dict) else field
                for field in required_fields
            ]
            missing = [
                field
                for field in field_names
                if field not in biller_request
                or biller_request[field] in (None, "")
            ]
            if missing:
                raise PaymentValidationError(
                    f"Missing required biller fields: {', '.join(missing)}"
                )

        fee = calculate_fee(amount, biller.code, rules.fees)
        total = amount + fee
        validate_hold(get_balance(session, wallet.id), total)

        payment = PaymentRecord(
            user_id=user_id,
            wallet_id=wallet.id,
            biller_id=biller.id,
            service_id=service.id,
            biller_code=biller.code,
            biller_request=biller_request,
            amount=amount,
            fee=fee,
            status=Status.INITIATED.value,
            idempotency_key=idempotency_key,
            reference=str(uuid.uuid4()),
        )
        session.add(payment)
        session.flush()

        domain = DomainPayment(amount, fee, biller.code)
        domain.hold_funds("Payment amount and fee reserved")
        _record_transition(session, payment, domain)

        _add_entry_without_commit(
            session,
            wallet.id,
            EntryType.HOLD,
            total,
            payment.reference,
            payment.id,
        )

        session.commit()
        session.refresh(payment)
        return payment

    except IntegrityError:
        session.rollback()

        existing = session.scalar(
            select(PaymentRecord).where(
                PaymentRecord.user_id == user_id,
                PaymentRecord.idempotency_key == idempotency_key,
            )
        )

        if existing is not None:
            _validate_idempotent_request(
                existing,
                service_id,
                amount,
                biller_request,
            )
            return existing

        raise

    except (SQLAlchemyError, ValueError, PaymentError):
        session.rollback()
        raise


def get_payment(
    session: Session,
    payment_id: str,
    user_id: str | None = None,
) -> PaymentRecord:
    """Retrieve a payment, optionally restricted to its owner."""

    statement = select(PaymentRecord).where(PaymentRecord.id == payment_id)
    if user_id is not None:
        statement = statement.where(PaymentRecord.user_id == user_id)

    payment = session.scalar(statement)
    if payment is None:
        raise PaymentNotFound("Payment not found")
    return payment


def _build_adapter(biller_code: str):
    """Select the adapter for a configured biller."""

    code = biller_code.upper()
    if code == "ELECTROCO":
        return ElectroCoAdapter(
            base_url=os.getenv("ELECTROCO_URL", "http://electroco:8000")
        )
    if code == "AQUACO":
        return AquaCoAdapter(
            base_url=os.getenv("AQUACO_URL", "http://aquaco:8000")
        )
    if code == "TOPUPNET":
        return TopUpNetAdapter(
            base_url=os.getenv("TOPUPNET_URL", "http://topupnet:8000")
        )
    raise PaymentValidationError(f"No adapter configured for {code}")


def _account_number(payment: PaymentRecord) -> str:
    """Extract the account field expected by the selected biller."""

    fields = {
        "ELECTROCO": "meter_number",
        "AQUACO": "account_number",
        "TOPUPNET": "phone_number",
    }
    field = fields.get(payment.biller_code.upper())
    value = payment.biller_request.get(field) if field else None
    if not value:
        raise PaymentValidationError(
            f"Missing account field for {payment.biller_code}"
        )
    return str(value)


async def execute_payment(
    session: Session,
    payment_id: str,
) -> PaymentRecord:
    """Send a reserved payment to its biller and settle confirmed results."""

    payment = session.scalar(
        select(PaymentRecord)
        .where(PaymentRecord.id == payment_id)
        .with_for_update()
    )
    if payment is None:
        raise PaymentNotFound("Payment not found")

    if payment.status != Status.FUNDS_HELD.value:
        raise PaymentValidationError(
            f"Payment cannot be sent from status {payment.status}"
        )

    domain = DomainPayment(
        payment.amount,
        payment.fee,
        payment.biller_code,
        status=Status.FUNDS_HELD,
    )
    domain.send_to_biller("Funds reserved; sending request to biller")
    _record_transition(session, payment, domain)
    session.commit()

    callback_url = None
    if payment.biller_code.upper() == "TOPUPNET":
        base_url = os.getenv("PUBLIC_API_BASE_URL", "http://api:8000").rstrip("/")
        callback_url = f"{base_url}/payments/callbacks/topupnet"

    try:
        adapter = _build_adapter(payment.biller_code)
        result = await adapter.pay(
            BillerPaymentRequest(
                reference=payment.reference,
                account_number=_account_number(payment),
                amount=payment.amount,
                callback_url=callback_url,
            )
        )
    except httpx.HTTPError:
        result = None

    payment = session.scalar(
        select(PaymentRecord)
        .where(PaymentRecord.id == payment_id)
        .with_for_update()
    )
    if payment is None:
        raise PaymentNotFound("Payment not found")

    if payment.status != Status.SENT_TO_BILLER.value:
        session.commit()
        return payment

    domain = DomainPayment(
        payment.amount,
        payment.fee,
        payment.biller_code,
        status=Status.SENT_TO_BILLER,
    )

    try:
        if result is None or result.status == BillerStatus.UNKNOWN:
            domain.time_out(
                result.message if result else "Biller request outcome is unknown"
            )
            _record_transition(session, payment, domain)

        elif result.status == BillerStatus.PENDING:
            payment.failure_reason = None

        elif result.status == BillerStatus.SUCCESS:
            domain.confirm("Biller confirmed successful payment")
            _record_transition(session, payment, domain)

            total = payment.amount + payment.fee
            _add_entry_without_commit(
                session,
                payment.wallet_id,
                EntryType.CHARGE,
                total,
                payment.reference,
                payment.id,
            )

            if payment.fee > 0:
                system_wallet = session.scalar(
                    select(Wallet)
                    .where(Wallet.wallet_type == "SYSTEM")
                    .with_for_update()
                )
                if system_wallet is None:
                    system_wallet = Wallet(wallet_type="SYSTEM")
                    session.add(system_wallet)
                    session.flush()

                _add_entry_without_commit(
                    session,
                    system_wallet.id,
                    EntryType.FEE_INCOME,
                    payment.fee,
                    payment.reference,
                    payment.id,
                )

        elif result.status == BillerStatus.FAILED:
            reason = result.message or "Biller refused the payment"
            domain.refuse(reason)
            _record_transition(session, payment, domain)

            domain.release_hold(reason)
            _record_transition(session, payment, domain)

            _add_entry_without_commit(
                session,
                payment.wallet_id,
                EntryType.RELEASE,
                payment.amount + payment.fee,
                payment.reference,
                payment.id,
            )

        session.commit()
        session.refresh(payment)
        return payment

    except (SQLAlchemyError, ValueError, PaymentError):
        session.rollback()
        raise


def process_topupnet_callback(
    session: Session,
    reference: str,
    callback_status: str,
) -> PaymentRecord:
    """Process a TopUpNet callback exactly once."""

    status = callback_status.strip().lower()

    if status not in {"success", "failed"}:
        raise PaymentValidationError("Invalid callback status")

    try:
        payment = session.scalar(
            select(PaymentRecord)
            .where(PaymentRecord.reference == reference)
            .with_for_update()
        )

        if payment is None:
            raise PaymentNotFound("Payment reference not found")

        if payment.biller_code.upper() != "TOPUPNET":
            raise PaymentValidationError("Payment is not a TopUpNet payment")

        # A terminal payment must never be settled twice.
        if payment.status in {
            Status.COMPLETED.value,
            Status.REFUNDED.value,
            Status.REJECTED.value,
        }:
            return payment

        if payment.status not in {
            Status.SENT_TO_BILLER.value,
            Status.UNKNOWN.value,
        }:
            raise PaymentValidationError(
                f"Callback cannot be processed from {payment.status}"
            )

        domain = DomainPayment(
            payment.amount,
            payment.fee,
            payment.biller_code,
            status=Status(payment.status),
        )

        if status == "success":
            domain.confirm("TopUpNet confirmed successful payment")
            _record_transition(session, payment, domain)

            _add_entry_without_commit(
                session,
                payment.wallet_id,
                EntryType.CHARGE,
                payment.total,
                payment.reference,
                payment.id,
            )

            if payment.fee > 0:
                system_wallet = session.scalar(
                    select(Wallet)
                    .where(Wallet.wallet_type == "SYSTEM")
                    .with_for_update()
                )

                if system_wallet is None:
                    system_wallet = Wallet(wallet_type="SYSTEM")
                    session.add(system_wallet)
                    session.flush()

                _add_entry_without_commit(
                    session,
                    system_wallet.id,
                    EntryType.FEE_INCOME,
                    payment.fee,
                    payment.reference,
                    payment.id,
                )

        else:
            reason = "TopUpNet reported a failed payment"
            domain.refuse(reason)
            _record_transition(session, payment, domain)
            domain.release_hold(reason)
            _record_transition(session, payment, domain)

            payment.failure_reason = reason

            _add_entry_without_commit(
                session,
                payment.wallet_id,
                EntryType.RELEASE,
                payment.total,
                payment.reference,
                payment.id,
            )

        session.commit()
        session.refresh(payment)
        return payment

    except (SQLAlchemyError, ValueError, PaymentError):
        session.rollback()
        raise
