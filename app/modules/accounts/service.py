"""Public interface of the Accounts & Wallet module."""
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.accounts.domain import (
    Balance,
    EntryType,
    LedgerEntry,
    compute_balance,
)
from app.modules.accounts.models import LedgerEntryModel, User, Wallet
from app.modules.audit.models import AuditLog


class PhoneAlreadyRegistered(Exception):
    pass


class WalletNotFound(Exception):
    pass


def register_customer(session: Session, full_name: str, phone: str) -> User:
    user = User(full_name=full_name, phone=phone)
    user.wallet = Wallet()
    session.add(user)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise PhoneAlreadyRegistered(phone)
    return user


def _get_wallet(session: Session, wallet_id: str) -> Wallet:
    wallet = session.get(Wallet, wallet_id)
    if wallet is None:
        raise WalletNotFound(wallet_id)
    return wallet


def get_balance(session: Session, wallet_id: str) -> Balance:
    _get_wallet(session, wallet_id)
    rows = session.scalars(
        select(LedgerEntryModel).where(LedgerEntryModel.wallet_id == wallet_id)
    ).all()
    return compute_balance(
        LedgerEntry(EntryType(r.entry_type), Decimal(r.amount)) for r in rows
    )


def _add_entry_without_commit(
    session: Session,
    wallet_id: str,
    entry_type: EntryType,
    amount: Decimal,
    reference: str | None = None,
    payment_id: str | None = None,
) -> LedgerEntryModel:
    """Append a ledger entry and its audit record without committing."""
    LedgerEntry(entry_type, amount)
    _get_wallet(session, wallet_id)

    row = LedgerEntryModel(
        wallet_id=wallet_id,
        entry_type=entry_type.value,
        amount=amount,
        reference=reference,
        payment_id=payment_id,
    )
    session.add(row)
    session.flush()

    audit = AuditLog(
        actor_id=None,
        action=entry_type.value,
        entity_type="WALLET",
        entity_id=wallet_id,
        amount=amount,
        reason=reference,
        metadata_json={
            "ledger_entry_id": row.id,
            "payment_id": payment_id,
        },
    )
    session.add(audit)
    session.flush()

    return row


def add_entry(
    session: Session,
    wallet_id: str,
    entry_type: EntryType,
    amount: Decimal,
    reference: str | None = None,
    payment_id: str | None = None,
) -> LedgerEntryModel:
    """Append a ledger entry and its audit record atomically."""
    try:
        row = _add_entry_without_commit(
            session,
            wallet_id,
            entry_type,
            amount,
            reference,
            payment_id,
        )
        session.commit()
        return row
    except Exception:
        session.rollback()
        raise


def top_up(session: Session, wallet_id: str, amount: Decimal, source: str):
    return add_entry(session, wallet_id, EntryType.TOPUP, amount, reference=source)


def list_transactions(session: Session, wallet_id: str) -> list[LedgerEntryModel]:
    _get_wallet(session, wallet_id)
    return list(
        session.scalars(
            select(LedgerEntryModel)
            .where(LedgerEntryModel.wallet_id == wallet_id)
            .order_by(LedgerEntryModel.created_at, LedgerEntryModel.id)
        )
    )
