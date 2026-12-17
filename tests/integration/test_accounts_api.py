from sqlalchemy import select

from app.modules.accounts.models import LedgerEntryModel
from app.modules.audit.models import AuditLog


def register(client, phone="01012345678", name="Sara"):
    return client.post("/customers", json={"full_name": name, "phone": phone})


def test_register_creates_basic_customer_with_empty_wallet(client):
    r = register(client)
    assert r.status_code == 201
    body = r.json()
    assert body["verification_level"] == "BASIC"
    assert body["wallet"]["available"] == "0.00"
    assert body["wallet"]["held"] == "0.00"


def test_duplicate_phone_is_rejected(client):
    register(client)
    r = register(client, name="Other")
    assert r.status_code == 409


def test_invalid_phone_is_rejected(client):
    r = register(client, phone="123")
    assert r.status_code == 422


def test_topup_increases_balance_and_creates_ledger_entry(client):
    customer = register(client).json()
    wid = customer["wallet"]["id"]

    r = client.post(
        f"/wallets/{wid}/topups",
        json={"amount": "500.00", "source": "CARD"},
    )
    assert r.status_code == 201

    wallet = client.get(f"/wallets/{wid}").json()
    assert wallet["available"] == "500.00"
    assert wallet["held"] == "0.00"

    history = client.get(f"/wallets/{wid}/transactions").json()
    assert len(history) == 1
    assert history[0]["entry_type"] == "TOPUP"
    assert history[0]["amount"] == "500.00"


def test_topup_with_non_positive_amount_is_rejected(client):
    wid = register(client).json()["wallet"]["id"]

    for bad in ["0", "-10.00"]:
        r = client.post(
            f"/wallets/{wid}/topups",
            json={"amount": bad, "source": "CARD"},
        )
        assert r.status_code == 422


def test_unknown_wallet_returns_404(client):
    assert client.get("/wallets/does-not-exist").status_code == 404


def test_topup_creates_matching_audit_log(client, db_session):
    customer = register(client).json()
    wallet_id = customer["wallet"]["id"]

    response = client.post(
        f"/wallets/{wallet_id}/topups",
        json={"amount": "500.00", "source": "CARD"},
    )
    assert response.status_code == 201

    ledger_entries = db_session.scalars(
        select(LedgerEntryModel).where(
            LedgerEntryModel.wallet_id == wallet_id
        )
    ).all()

    audit_logs = db_session.scalars(
        select(AuditLog).where(
            AuditLog.entity_id == wallet_id
        )
    ).all()

    assert len(ledger_entries) == 1
    assert len(audit_logs) == 1

    assert audit_logs[0].action == "TOPUP"
    assert audit_logs[0].entity_type == "WALLET"
    assert audit_logs[0].amount == ledger_entries[0].amount
    assert (
        audit_logs[0].metadata_json["ledger_entry_id"]
        == ledger_entries[0].id
    )
