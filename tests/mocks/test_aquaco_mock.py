import xml.etree.ElementTree as ET

import pytest
from fastapi.testclient import TestClient

from mock_billers import aquaco
from mock_billers.aquaco import app, state


@pytest.fixture()
def mock(monkeypatch):
    monkeypatch.setattr(aquaco, "DEFAULT_DELAY", (0.0, 0.0))
    state.reset()
    return TestClient(app)


def inquiry_xml(account="55555555"):
    return (
        "<Envelope><Body><BillInquiryRequest>"
        f"<AccountNumber>{account}</AccountNumber>"
        "</BillInquiryRequest></Body></Envelope>"
    )


def payment_xml(account="55555555", amount="120.00", reference="AQ-REF-1"):
    return (
        "<Envelope><Body><PaymentRequest>"
        f"<AccountNumber>{account}</AccountNumber><Amount>{amount}</Amount>"
        f"<Reference>{reference}</Reference>"
        "</PaymentRequest></Body></Envelope>"
    )


def post(mock, path, xml):
    r = mock.post(path, content=xml, headers={"Content-Type": "application/xml"})
    return r, ET.fromstring(r.content)


def test_inquiry_answers_in_xml_with_amount_due(mock):
    r, root = post(mock, "/soap/inquiry", inquiry_xml())
    assert r.headers["content-type"].startswith("application/xml")
    assert root.findtext("ResultCode") == "0"
    assert root.findtext("AmountDue") == "120.00"


def test_unknown_account_uses_its_own_error_code(mock):
    _, root = post(mock, "/soap/inquiry", inquiry_xml("00000000"))
    assert root.findtext("ResultCode") == "1001"
    assert root.findtext("Message") == "ACCOUNT_NOT_FOUND"


def test_payment_of_the_bill_amount_succeeds(mock):
    _, root = post(mock, "/soap/payment", payment_xml())
    assert root.findtext("ResultCode") == "0"
    assert root.findtext("TransactionId")
    assert len(mock.get("/admin/payments").json()) == 1


def test_payment_above_bill_amount_is_rejected(mock):
    _, root = post(mock, "/soap/payment", payment_xml(amount="120.01"))
    assert root.findtext("ResultCode") == "1002"
    assert root.findtext("Message") == "AMOUNT_EXCEEDS_BILL"
    assert mock.get("/admin/payments").json() == []


def test_refuse_mode_declines_payment(mock):
    mock.post("/admin/behavior", json={"mode": "refuse"})
    _, root = post(mock, "/soap/payment", payment_xml())
    assert root.findtext("ResultCode") == "1003"


def test_same_reference_is_idempotent(mock):
    _, first = post(mock, "/soap/payment", payment_xml())
    _, second = post(mock, "/soap/payment", payment_xml())
    assert first.findtext("TransactionId") == second.findtext("TransactionId")
    assert len(mock.get("/admin/payments").json()) == 1


def test_malformed_xml_is_a_400(mock):
    r, root = post(mock, "/soap/payment", "<broken")
    assert r.status_code == 400
    assert root.findtext("ResultCode") == "1000"


def test_default_delay_is_between_2_and_4_seconds():
    assert aquaco.DEFAULT_DELAY == (2.0, 4.0)
