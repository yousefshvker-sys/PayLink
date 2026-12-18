
from decimal import Decimal

from app.modules.accounts.models import LedgerEntryModel
from app.modules.catalog.models import Biller, Service
from app.modules.payments.service import create_payment


def setup_payment_data(db_session, client):
    customer = client.post(
        "/customers",
        json={
            "full_name": "Test Customer",
            "phone": "01012345678",
        },
    ).json()

    client.post(
        f"/wallets/{customer['wallet']['id']}/topups",
        json={"amount": "500.00", "source": "CARD"},
    )

    biller = Biller(
        code="ELECTROCO",
        name="ElectroCo",
        protocol="REST_JSON",
        active=True,
    )
    db_session.add(biller)
    db_session.flush()

    payment_service = Service(
        biller_id=biller.id,
        name="Electricity",
        required_fields=[
            {"name": "meter_number", "label": "Meter Number"}
        ],
        min_amount=Decimal("5.00"),
        max_amount=Decimal("10000.00"),
        active=True,
    )
    db_session.add(payment_service)
    db_session.commit()

    return customer, payment_service


def test_create_payment_success(client, db_session, monkeypatch):
    customer, payment_service = setup_payment_data(db_session, client)

    async def fake_execute(session, payment_id):
        from app.modules.payments.service import get_payment

        payment = get_payment(session, payment_id)
        payment.status = "COMPLETED"
        session.commit()
        session.refresh(payment)
        return payment

    monkeypatch.setattr(
        "app.modules.payments.api.service.execute_payment",
        fake_execute,
    )

    response = client.post(
        "/payments",
        headers={"Idempotency-Key": "test-payment-001"},
        json={
            "user_id": customer["id"],
            "service_id": payment_service.id,
            "amount": "100.00",
            "biller_request": {"meter_number": "123456"},
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "COMPLETED"
    assert body["amount"] == "100.00"
    assert body["fee"] == "2.50"
    assert body["total"] == "102.50"


def test_create_payment_with_unknown_service_returns_400(
    client,
    db_session,
):
    customer, _ = setup_payment_data(db_session, client)

    response = client.post(
        "/payments",
        headers={"Idempotency-Key": "test-payment-002"},
        json={
            "user_id": customer["id"],
            "service_id": "missing-service",
            "amount": "100.00",
            "biller_request": {"meter_number": "123456"},
        },
    )

    assert response.status_code == 400


def test_create_payment_requires_idempotency_key(client, db_session):
    customer, payment_service = setup_payment_data(db_session, client)

    response = client.post(
        "/payments",
        json={
            "user_id": customer["id"],
            "service_id": payment_service.id,
            "amount": "100.00",
            "biller_request": {"meter_number": "123456"},
        },
    )

    assert response.status_code == 422


def setup_topupnet_payment(db_session, client):
    customer = client.post(
        "/customers",
        json={
            "full_name": "TopUpNet Customer",
            "phone": "01012345678",
        },
    ).json()

    client.post(
        f"/wallets/{customer['wallet']['id']}/topups",
        json={"amount": "500.00", "source": "CARD"},
    )

    biller = Biller(
        code="TOPUPNET",
        name="TopUpNet",
        protocol="REST_JSON",
        active=True,
    )
    db_session.add(biller)
    db_session.flush()

    payment_service = Service(
        biller_id=biller.id,
        name="Mobile TopUp",
        required_fields=[{"name": "phone_number"}],
        min_amount=Decimal("5.00"),
        max_amount=Decimal("10000.00"),
        active=True,
    )
    db_session.add(payment_service)
    db_session.commit()

    payment = create_payment(
        session=db_session,
        user_id=customer["id"],
        service_id=payment_service.id,
        amount=Decimal("100.00"),
        biller_request={"phone_number": "01012345678"},
        idempotency_key="topupnet-test-001",
    )

    payment.status = "SENT_TO_BILLER"
    db_session.commit()
    db_session.refresh(payment)

    return payment


def test_topupnet_callback_rejects_invalid_secret(
    client,
    monkeypatch,
):
    monkeypatch.setenv("TOPUPNET_CALLBACK_SECRET", "correct-secret")

    response = client.post(
        "/payments/callbacks/topupnet",
        headers={"X-TopUpNet-Secret": "wrong-secret"},
        json={
            "reference": "unknown-reference",
            "status": "success",
        },
    )

    assert response.status_code == 403


def test_topupnet_success_callback_is_idempotent(
    client,
    db_session,
    monkeypatch,
):
    monkeypatch.setenv("TOPUPNET_CALLBACK_SECRET", "correct-secret")
    payment = setup_topupnet_payment(db_session, client)

    payload = {
        "reference": payment.reference,
        "status": "success",
    }
    headers = {"X-TopUpNet-Secret": "correct-secret"}

    first = client.post(
        "/payments/callbacks/topupnet",
        headers=headers,
        json=payload,
    )

    assert first.status_code == 200
    assert first.json()["status"] == "COMPLETED"

    entries_after_first = (
        db_session.query(LedgerEntryModel)
        .filter_by(payment_id=payment.id)
        .count()
    )

    second = client.post(
        "/payments/callbacks/topupnet",
        headers=headers,
        json=payload,
    )

    assert second.status_code == 200
    assert second.json()["status"] == "COMPLETED"

    entries_after_second = (
        db_session.query(LedgerEntryModel)
        .filter_by(payment_id=payment.id)
        .count()
    )

    assert entries_after_first == entries_after_second


def test_topupnet_failed_callback_releases_held_funds(
    client,
    db_session,
    monkeypatch,
):
    monkeypatch.setenv("TOPUPNET_CALLBACK_SECRET", "correct-secret")
    payment = setup_topupnet_payment(db_session, client)

    response = client.post(
        "/payments/callbacks/topupnet",
        headers={"X-TopUpNet-Secret": "correct-secret"},
        json={
            "reference": payment.reference,
            "status": "failed",
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "REFUNDED"

def test_create_payment_rejects_reused_idempotency_key_with_different_payload(
    client,
    db_session,
    monkeypatch,
):
    customer, payment_service = setup_payment_data(db_session, client)

    async def fake_execute(session, payment_id):
        from app.modules.payments.service import get_payment

        payment = get_payment(session, payment_id)
        payment.status = "COMPLETED"
        session.commit()
        session.refresh(payment)
        return payment

    monkeypatch.setattr(
        "app.modules.payments.api.service.execute_payment",
        fake_execute,
    )

    headers = {"Idempotency-Key": "same-payment-key"}

    first = client.post(
        "/payments",
        headers=headers,
        json={
            "user_id": customer["id"],
            "service_id": payment_service.id,
            "amount": "100.00",
            "biller_request": {"meter_number": "123456"},
        },
    )

    assert first.status_code == 201

    second = client.post(
        "/payments",
        headers=headers,
        json={
            "user_id": customer["id"],
            "service_id": payment_service.id,
            "amount": "200.00",
            "biller_request": {"meter_number": "123456"},
        },
    )

    assert second.status_code == 400
    assert "Idempotency key" in second.json()["detail"]
