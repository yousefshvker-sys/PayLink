
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.modules.accounts.models import LedgerEntryModel, User, Wallet
from app.modules.catalog.models import Biller, Service
from app.modules.payments.models import Payment, PaymentEvent


def create_payment_dependencies(db_session, phone, biller_code):
    user = User(
        full_name="Test Customer",
        phone=phone,
    )
    user.wallet = Wallet()

    biller = Biller(
        code=biller_code,
        name="Test Biller",
        protocol="REST_JSON",
        active=True,
    )

    db_session.add_all([user, biller])
    db_session.flush()

    service = Service(
        biller_id=biller.id,
        name="Electricity",
        required_fields=[
            {"name": "meter_number", "label": "Meter Number"}
        ],
        min_amount=Decimal("5.00"),
        max_amount=Decimal("10000.00"),
        active=True,
    )

    db_session.add(service)
    db_session.flush()

    return user, biller, service


def create_payment(user, biller, service, idempotency_key):
    return Payment(
        user_id=user.id,
        wallet_id=user.wallet.id,
        biller_id=biller.id,
        service_id=service.id,
        biller_code=biller.code,
        biller_request={"meter_number": "123456"},
        amount=Decimal("350.00"),
        fee=Decimal("2.50"),
        idempotency_key=idempotency_key,
    )


def test_payment_can_be_created_and_saved(db_session):
    user, biller, service = create_payment_dependencies(
        db_session,
        "01012345678",
        "TEST_BILLER",
    )

    payment = create_payment(
        user, biller, service, "test-payment-001"
    )

    db_session.add(payment)
    db_session.commit()

    saved_payment = db_session.get(Payment, payment.id)

    assert saved_payment is not None
    assert saved_payment.id is not None
    assert saved_payment.status == "INITIATED"
    assert saved_payment.amount == Decimal("350.00")
    assert saved_payment.fee == Decimal("2.50")
    assert saved_payment.total == Decimal("352.50")
    assert saved_payment.created_at is not None
    assert saved_payment.updated_at is not None


def test_payment_event_is_saved_and_linked_to_payment(db_session):
    user, biller, service = create_payment_dependencies(
        db_session,
        "01098765432",
        "EVENT_BILLER",
    )

    payment = create_payment(
        user, biller, service, "event-payment-001"
    )

    payment.events.append(
        PaymentEvent(
            old_status="INITIATED",
            new_status="FUNDS_HELD",
            event="hold_funds",
            reason="Funds reserved",
        )
    )

    db_session.add(payment)
    db_session.commit()

    saved_payment = db_session.get(Payment, payment.id)

    assert len(saved_payment.events) == 1

    saved_event = saved_payment.events[0]

    assert saved_event.id is not None
    assert saved_event.payment_id == saved_payment.id
    assert saved_event.old_status == "INITIATED"
    assert saved_event.new_status == "FUNDS_HELD"
    assert saved_event.event == "hold_funds"
    assert saved_event.reason == "Funds reserved"
    assert saved_event.created_at is not None


def test_payment_idempotency_key_is_unique_per_user(db_session):
    user, biller, service = create_payment_dependencies(
        db_session,
        "01011112222",
        "IDEMPOTENCY_BILLER",
    )

    first_payment = create_payment(
        user, biller, service, "same-key-001"
    )

    second_payment = create_payment(
        user, biller, service, "same-key-001"
    )

    db_session.add(first_payment)
    db_session.commit()

    db_session.add(second_payment)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_different_users_can_use_same_idempotency_key(db_session):
    first_user, first_biller, first_service = create_payment_dependencies(
        db_session,
        "01022223333",
        "FIRST_BILLER",
    )

    second_user, second_biller, second_service = create_payment_dependencies(
        db_session,
        "01033334444",
        "SECOND_BILLER",
    )

    first_payment = create_payment(
        first_user,
        first_biller,
        first_service,
        "shared-key-001",
    )

    second_payment = create_payment(
        second_user,
        second_biller,
        second_service,
        "shared-key-001",
    )

    db_session.add_all([first_payment, second_payment])
    db_session.commit()

    assert first_payment.id is not None
    assert second_payment.id is not None
    assert first_payment.user_id != second_payment.user_id
    assert first_payment.idempotency_key == second_payment.idempotency_key


def test_ledger_entry_can_be_linked_to_payment(db_session):
    user, biller, service = create_payment_dependencies(
        db_session,
        "01044445555",
        "LEDGER_BILLER",
    )

    payment = create_payment(
        user,
        biller,
        service,
        "ledger-payment-001",
    )

    db_session.add(payment)
    db_session.flush()

    ledger_entry = LedgerEntryModel(
        wallet_id=user.wallet.id,
        payment_id=payment.id,
        entry_type="DEBIT",
        amount=Decimal("352.50"),
        reference="PAYMENT-REF-001",
    )

    db_session.add(ledger_entry)
    db_session.commit()

    saved_entry = db_session.get(LedgerEntryModel, ledger_entry.id)

    assert saved_entry is not None
    assert saved_entry.payment_id == payment.id
    assert saved_entry.wallet_id == user.wallet.id
    assert saved_entry.amount == Decimal("352.50")
    assert saved_entry.entry_type == "DEBIT"

def test_outbox_event_can_be_saved_and_retrieved(db_session):
    from app.modules.payments.models import OutboxEvent

    user, biller, service = create_payment_dependencies(
        db_session,
        "01055556666",
        "OUTBOX_BILLER",
    )
    payment = create_payment(
        user, biller, service, "outbox-payment-001"
    )
    db_session.add(payment)
    db_session.flush()

    event = OutboxEvent(
        payment_id=payment.id,
        event_type="payment.completed",
        payload={
            "payment_id": payment.id,
            "status": "COMPLETED",
        },
    )
    db_session.add(event)
    db_session.commit()

    saved = db_session.get(OutboxEvent, event.id)
    assert saved is not None
    assert saved.status == "PENDING"
    assert saved.attempts == 0
    assert saved.payload["status"] == "COMPLETED"
    assert saved.processed_at is None
