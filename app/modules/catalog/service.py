"""Public interface of the Biller Catalog module."""
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.modules.catalog.models import Biller, Service


class BillerNotFound(Exception):
    pass


class ServiceNotFound(Exception):
    pass


class BillerCodeExists(Exception):
    pass


class InvalidAmountRange(Exception):
    pass


def list_active_billers(session: Session) -> list[tuple[Biller, list[Service]]]:
    """Active billers with only their active services (for customers)."""
    billers = session.scalars(
        select(Biller)
        .where(Biller.active.is_(True))
        .options(selectinload(Biller.services))
        .order_by(Biller.name)
    ).all()
    return [(b, [s for s in b.services if s.active]) for b in billers]


def get_biller(session: Session, biller_id: str) -> Biller:
    biller = session.get(Biller, biller_id)
    if biller is None:
        raise BillerNotFound(biller_id)
    return biller


def get_service(session: Session, service_id: str) -> Service:
    service = session.get(Service, service_id)
    if service is None:
        raise ServiceNotFound(service_id)
    return service


def create_biller(session: Session, code: str, name: str, protocol: str) -> Biller:
    biller = Biller(code=code, name=name, protocol=protocol)
    session.add(biller)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise BillerCodeExists(code)
    return biller


def update_biller(session: Session, biller_id: str, changes: dict) -> Biller:
    biller = get_biller(session, biller_id)
    for key, value in changes.items():
        setattr(biller, key, value)
    session.commit()
    return biller


def _check_range(min_amount: Decimal, max_amount: Decimal) -> None:
    if min_amount > max_amount:
        raise InvalidAmountRange("min_amount must not exceed max_amount")


def add_service(
    session: Session,
    biller_id: str,
    name: str,
    required_fields: list[dict],
    min_amount: Decimal,
    max_amount: Decimal,
) -> Service:
    get_biller(session, biller_id)
    _check_range(min_amount, max_amount)
    service = Service(
        biller_id=biller_id,
        name=name,
        required_fields=required_fields,
        min_amount=min_amount,
        max_amount=max_amount,
    )
    session.add(service)
    session.commit()
    return service


def update_service(session: Session, service_id: str, changes: dict) -> Service:
    service = get_service(session, service_id)
    new_min = changes.get("min_amount", Decimal(service.min_amount))
    new_max = changes.get("max_amount", Decimal(service.max_amount))
    _check_range(new_min, new_max)
    for key, value in changes.items():
        setattr(service, key, value)
    session.commit()
    return service
