import pytest
from fastapi.testclient import TestClient

from mock_billers import topupnet
from mock_billers.topupnet import app, state


@pytest.fixture()
def mock(monkeypatch):
    state.reset()
    calls = []

    async def fake_deliver(url, payload):
        calls.append((url, payload))

    monkeypatch.setattr(topupnet, "deliver", fake_deliver)
    client = TestClient(app)
    client.calls = calls
    return client


def topup(mock, reference="TU-REF-1"):
    return mock.post(
        "/api/topups",
        json={
            "phone_number": "01012345678",
            "amount": "50.00",
            "reference": reference,
            "callback_url": "http://paylink/callbacks/topupnet",
        },
    )


def test_request_is_accepted_first_then_callback_says_success(mock):
    r = topup(mock)
    assert r.status_code == 202
    assert r.json()["status"] == "ACCEPTED"
    assert len(mock.calls) == 1
    url, payload = mock.calls[0]
    assert url == "http://paylink/callbacks/topupnet"
    assert payload["status"] == "success"
    assert payload["reference"] == "TU-REF-1"


def test_fail_mode_calls_back_with_failed(mock):
    mock.post("/admin/behavior", json={"mode": "fail"})
    topup(mock)
    assert mock.calls[0][1]["status"] == "failed"


def test_duplicate_callback_mode_sends_the_same_callback_twice(mock):
    mock.post("/admin/behavior", json={"mode": "duplicate_callback"})
    topup(mock)
    assert len(mock.calls) == 2
    assert mock.calls[0][1] == mock.calls[1][1]


def test_no_callback_mode_never_calls_back(mock):
    mock.post("/admin/behavior", json={"mode": "no_callback"})
    assert topup(mock).status_code == 202
    assert mock.calls == []
    assert mock.get("/api/topups/TU-REF-1").json()["status"] == "PENDING"


def test_same_reference_does_not_trigger_a_second_callback(mock):
    topup(mock)
    topup(mock)
    assert len(mock.calls) == 1


def test_status_endpoint_shows_final_state(mock):
    topup(mock)
    assert mock.get("/api/topups/TU-REF-1").json()["status"] == "SUCCESS"
    assert mock.get("/api/topups/NOPE").status_code == 404


def test_invalid_phone_is_rejected(mock):
    r = mock.post(
        "/api/topups",
        json={"phone_number": "123", "amount": "5", "reference": "X", "callback_url": "http://x"},
    )
    assert r.status_code == 422


def test_error_mode_returns_500(mock):
    mock.post("/admin/behavior", json={"mode": "error"})
    assert topup(mock).status_code == 500
