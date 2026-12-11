import pytest
from fastapi.testclient import TestClient

from mock_billers.electroco import app, state


@pytest.fixture()
def mock():
    state.reset()
    return TestClient(app)


def pay(mock, reference="REF-1", amount="352.50"):
    return mock.post(
        "/api/v1/payments",
        json={"meter_number": "12345678", "amount": amount, "reference": reference},
    )


def test_inquiry_returns_amount_due(mock):
    body = mock.get("/api/v1/bills/12345678").json()
    assert body["amount_due"] == "350.00"
    assert body["currency"] == "EGP"


def test_inquiry_for_unknown_meter_is_404(mock):
    r = mock.get("/api/v1/bills/00000000")
    assert r.status_code == 404
    assert r.json()["detail"]["error_code"] == "METER_NOT_FOUND"


def test_payment_is_confirmed_immediately_and_recorded(mock):
    body = pay(mock).json()
    assert body["status"] == "PAID"
    assert [p["reference"] for p in mock.get("/admin/payments").json()] == ["REF-1"]


def test_same_reference_is_idempotent(mock):
    first = pay(mock).json()
    second = pay(mock).json()
    assert first["biller_transaction_id"] == second["biller_transaction_id"]
    assert len(mock.get("/admin/payments").json()) == 1


def test_refuse_mode_refuses_and_records_nothing(mock):
    mock.post("/admin/behavior", json={"mode": "refuse"})
    assert pay(mock).json()["status"] == "REFUSED"
    assert mock.get("/admin/payments").json() == []


def test_error_mode_returns_500(mock):
    mock.post("/admin/behavior", json={"mode": "error"})
    assert pay(mock).status_code == 500


def test_slow_mode_still_records_the_payment(mock):
    mock.post("/admin/behavior", json={"mode": "slow", "delay_seconds": 0.05})
    assert pay(mock).json()["status"] == "PAID"
    assert mock.get("/api/v1/payments/REF-1").status_code == 200


def test_unknown_reference_status_is_404(mock):
    assert mock.get("/api/v1/payments/NOPE").status_code == 404


def test_invalid_mode_is_rejected(mock):
    assert mock.post("/admin/behavior", json={"mode": "magic"}).status_code == 422


def test_reset_clears_payments_and_behavior(mock):
    mock.post("/admin/behavior", json={"mode": "refuse"})
    mock.post("/admin/reset")
    assert pay(mock).json()["status"] == "PAID"
