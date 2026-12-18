
import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(UTC)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="CUSTOMER")
    verification_level: Mapped[str] = mapped_column(
        String(20), nullable=False, default="BASIC"
    )
    account_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="ACTIVE"
    )

    wallet: Mapped["Wallet | None"] = relationship(
        back_populates="owner",
        uselist=False,
    )


class Wallet(Base):
    __tablename__ = "wallets"

    __table_args__ = (
        CheckConstraint(
            "(wallet_type = 'USER' AND owner_user_id IS NOT NULL) "
            "OR (wallet_type = 'SYSTEM' AND owner_user_id IS NULL)",
            name="ck_wallet_type_owner",
        ),
        Index(
            "uq_single_system_wallet",
            "wallet_type",
            unique=True,
            sqlite_where=text("wallet_type = 'SYSTEM'"),
            postgresql_where=text("wallet_type = 'SYSTEM'"),
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)

    owner_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id"),
        unique=True,
        nullable=True,
    )

    wallet_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default="USER", index=True
    )

    currency: Mapped[str] = mapped_column(
        String(3), nullable=False, default="EGP"
    )

    owner: Mapped["User | None"] = relationship(back_populates="wallet")

    entries: Mapped[list["LedgerEntryModel"]] = relationship(
        back_populates="wallet"
    )


class LedgerEntryModel(Base):
    __tablename__ = "ledger_entries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)

    wallet_id: Mapped[str] = mapped_column(
        ForeignKey("wallets.id"), nullable=False, index=True
    )

    payment_id: Mapped[str | None] = mapped_column(
        ForeignKey("payments.id"),
        nullable=True,
        index=True,
    )

    entry_type: Mapped[str] = mapped_column(String(20), nullable=False)

    amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)

    reference: Mapped[str | None] = mapped_column(String(100), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_now
    )

    wallet: Mapped["Wallet"] = relationship(back_populates="entries")
