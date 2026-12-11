from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.core.security import require_admin
from app.modules.catalog import service
from app.modules.catalog.models import Biller, Service

SessionDep = Annotated[Session, Depends(get_session)]
Protocol = Literal["REST_JSON", "SOAP_XML", "REST_JSON_ASYNC", "BATCH_CSV"]
Money = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]

public_router = APIRouter(tags=["catalog"])
admin_router = APIRouter(
    prefix="/admin", tags=["catalog-admin"], dependencies=[Depends(require_admin)]
)


class RequiredField(BaseModel):
    name: str = Field(pattern=r"^[a-z][a-z0-9_]{1,39}$")
    label: str = Field(min_length=2, max_length=60)


class BillerIn(BaseModel):
    code: str = Field(pattern=r"^[A-Z][A-Z0-9_]{1,29}$")
    name: str = Field(min_length=2, max_length=100)
    protocol: Protocol


class BillerUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    protocol: Protocol | None = None
    active: bool | None = None


class ServiceIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    required_fields: list[RequiredField] = Field(min_length=1)
    min_amount: Money
    max_amount: Money

    @model_validator(mode="after")
    def _range(self):
        if self.min_amount > self.max_amount:
            raise ValueError("min_amount must not exceed max_amount")
        return self


class ServiceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    required_fields: list[RequiredField] | None = Field(default=None, min_length=1)
    min_amount: Money | None = None
    max_amount: Money | None = None
    active: bool | None = None


def _service_view(s: Service) -> dict:
    return {
        "id": s.id,
        "biller_id": s.biller_id,
        "name": s.name,
        "required_fields": s.required_fields,
        "min_amount": f"{Decimal(s.min_amount):.2f}",
        "max_amount": f"{Decimal(s.max_amount):.2f}",
        "active": s.active,
    }


def _biller_view(b: Biller, services: list[Service] | None = None) -> dict:
    view = {
        "id": b.id,
        "code": b.code,
        "name": b.name,
        "protocol": b.protocol,
        "active": b.active,
    }
    if services is not None:
        view["services"] = [_service_view(s) for s in services]
    return view


def _changes(body: BaseModel) -> dict:
    return body.model_dump(exclude_unset=True, exclude_none=True)


@public_router.get("/billers")
def list_billers(session: SessionDep):
    return [
        _biller_view(b, services)
        for b, services in service.list_active_billers(session)
    ]


@admin_router.post("/billers", status_code=201)
def create_biller(body: BillerIn, session: SessionDep):
    try:
        biller = service.create_biller(session, body.code, body.name, body.protocol)
    except service.BillerCodeExists:
        raise HTTPException(409, "Biller code already exists")
    return _biller_view(biller)


@admin_router.put("/billers/{biller_id}")
def update_biller(biller_id: str, body: BillerUpdate, session: SessionDep):
    try:
        return _biller_view(service.update_biller(session, biller_id, _changes(body)))
    except service.BillerNotFound:
        raise HTTPException(404, "Biller not found")


@admin_router.post("/billers/{biller_id}/services", status_code=201)
def add_service(biller_id: str, body: ServiceIn, session: SessionDep):
    try:
        created = service.add_service(
            session,
            biller_id,
            body.name,
            [f.model_dump() for f in body.required_fields],
            body.min_amount,
            body.max_amount,
        )
    except service.BillerNotFound:
        raise HTTPException(404, "Biller not found")
    except service.InvalidAmountRange as e:
        raise HTTPException(422, str(e))
    return _service_view(created)


@admin_router.put("/services/{service_id}")
def update_service(service_id: str, body: ServiceUpdate, session: SessionDep):
    changes = _changes(body)
    if "required_fields" in changes:
        changes["required_fields"] = [f.model_dump() for f in body.required_fields]
    try:
        return _service_view(service.update_service(session, service_id, changes))
    except service.ServiceNotFound:
        raise HTTPException(404, "Service not found")
    except service.InvalidAmountRange as e:
        raise HTTPException(422, str(e))
