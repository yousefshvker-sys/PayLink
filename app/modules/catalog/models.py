import uuid

from sqlalchemy import JSON, Boolean, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class Biller(Base):
    __tablename__ = "billers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    protocol: Mapped[str] = mapped_column(String(30))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    services: Mapped[list["Service"]] = relationship(
        back_populates="biller", order_by="Service.name"
    )


class Service(Base):
    __tablename__ = "services"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    biller_id: Mapped[str] = mapped_column(ForeignKey("billers.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    required_fields: Mapped[list] = mapped_column(JSON)
    min_amount: Mapped[float] = mapped_column(Numeric(12, 2, asdecimal=True))
    max_amount: Mapped[float] = mapped_column(Numeric(12, 2, asdecimal=True))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    biller: Mapped[Biller] = relationship(back_populates="services")
