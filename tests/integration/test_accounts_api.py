
from decimal import Decimal

import pytest
from sqlalchemy import event, select
from sqlalchemy.exc import IntegrityError

from app.modules.accounts.domain import EntryType
from app.modules.accounts.models import LedgerEntryModel, User, Wallet
from app.modules.accounts.service import _add_entry_without_commit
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
    wallet_id = customer["wallet"]["id"]

    r = client.post(
        f"/wallets/{wallet_id}/topups",
        json={"amount": "500.00", "source": "CARD"},
    )

    assert r.status_code == 201

    wallet = client.get(f"/wallets/{wallet_id}").json()
    assert wallet["available"] == "500.00"
    assert wallet["held"] == "0.00"

    history = client.get(f"/wallets/{wallet_id}/transactions").json()

    assert len(history) == 1
    assert history[0]["entry_type"] == "TOPUP"
    assert history[0]["amount"] == "500.00"


def test_topup_with_non_positive_amount_is_rejected(client):
    wallet_id = register(client).json()["wallet"]["id"]

    for bad in ["0", "-10.00"]:
        r = client.post(
            f"/wallets/{wallet_id}/topups",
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


def test_add_entry_without_commit_does_not_commit(db_session):
    user = User(full_name="Test User", phone="01012345678")
    user.wallet = Wallet()

    db_session.add(user)
    db_session.flush()

    wallet_id = user.wallet.id
    commit_calls = []

    def track_commit(session):
        commit_calls.append(True)

    event.listen(db_session, "before_commit", track_commit)

    try:
        row = _add_entry_without_commit(
            db_session,
            wallet_id,
            EntryType.TOPUP,
            Decimal("100.00"),
            reference="TEST",
        )

        assert row.id is not None
        assert commit_calls == []

        row_id = row.id
        db_session.rollback()

        assert db_session.get(LedgerEntryModel, row_id) is None

    finally:
        event.remove(db_session, "before_commit", track_commit)


def test_customer_wallet_is_user_type(client, db_session):
    customer = register(client).json()

    wallet = db_session.get(Wallet, customer["wallet"]["id"])

    assert wallet is not None
    assert wallet.wallet_type == "USER"
    assert wallet.owner_user_id is not None


def test_system_wallet_can_exist_without_owner(db_session):
    system_wallet = Wallet(wallet_type="SYSTEM")

    db_session.add(system_wallet)
    db_session.flush()

    assert system_wallet.id is not None
    assert system_wallet.wallet_type == "SYSTEM"
    assert system_wallet.owner_user_id is None


def test_only_one_system_wallet_is_allowed(db_session):
    first_wallet = Wallet(wallet_type="SYSTEM")

    db_session.add(first_wallet)
    db_session.flush()

    second_wallet = Wallet(wallet_type="SYSTEM")
    db_session.add(second_wallet)

    with pytest.raises(IntegrityError):
        db_session.flush()

    db_session.rollback()


def test_user_wallet_requires_owner(db_session):
    wallet = Wallet(wallet_type="USER")

    db_session.add(wallet)

    with pytest.raises(IntegrityError):
        db_session.flush()

    db_session.rollback()
