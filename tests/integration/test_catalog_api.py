ADMIN = {"X-Admin-Key": "dev-admin-key"}

ELECTRIC_FIELDS = [{"name": "meter_number", "label": "Meter number"}]


def create_biller(client, code="ELECTROCO", name="ElectroCo", headers=ADMIN):
    return client.post(
        "/admin/billers",
        json={"code": code, "name": name, "protocol": "REST_JSON"},
        headers=headers,
    )


def add_service(client, biller_id, name="Electricity bill", fields=None, **extra):
    body = {
        "name": name,
        "required_fields": fields or ELECTRIC_FIELDS,
        "min_amount": "5.00",
        "max_amount": "10000.00",
        **extra,
    }
    return client.post(f"/admin/billers/{biller_id}/services", json=body, headers=ADMIN)


def test_list_is_empty_when_no_billers(client):
    assert client.get("/billers").json() == []


def test_admin_creates_biller_and_service_and_customer_sees_them(client):
    biller = create_biller(client).json()
    assert add_service(client, biller["id"]).status_code == 201

    listing = client.get("/billers").json()
    assert len(listing) == 1
    assert listing[0]["code"] == "ELECTROCO"
    service = listing[0]["services"][0]
    assert service["name"] == "Electricity bill"
    assert service["required_fields"] == ELECTRIC_FIELDS
    assert service["min_amount"] == "5.00"
    assert service["max_amount"] == "10000.00"


def test_non_admin_cannot_create_biller(client):
    assert create_biller(client, headers={}).status_code == 403
    assert create_biller(client, headers={"X-Admin-Key": "wrong"}).status_code == 403
    assert client.get("/billers").json() == []


def test_duplicate_biller_code_is_rejected(client):
    create_biller(client)
    assert create_biller(client, name="Other").status_code == 409


def test_invalid_biller_code_is_rejected(client):
    assert create_biller(client, code="electro co").status_code == 422


def test_admin_can_edit_biller(client):
    biller = create_biller(client).json()
    r = client.put(
        f"/admin/billers/{biller['id']}", json={"name": "ElectroCo Egypt"}, headers=ADMIN
    )
    assert r.status_code == 200
    assert r.json()["name"] == "ElectroCo Egypt"


def test_disabled_biller_is_hidden_from_customers(client):
    biller = create_biller(client).json()
    add_service(client, biller["id"])
    client.put(f"/admin/billers/{biller['id']}", json={"active": False}, headers=ADMIN)
    assert client.get("/billers").json() == []


def test_disabled_service_is_hidden_but_biller_stays(client):
    biller = create_biller(client).json()
    svc = add_service(client, biller["id"]).json()
    client.put(f"/admin/services/{svc['id']}", json={"active": False}, headers=ADMIN)
    listing = client.get("/billers").json()
    assert len(listing) == 1
    assert listing[0]["services"] == []


def test_service_with_min_greater_than_max_is_rejected(client):
    biller = create_biller(client).json()
    r = add_service(client, biller["id"], min_amount="100.00", max_amount="50.00")
    assert r.status_code == 422


def test_service_requires_at_least_one_input_field(client):
    biller = create_biller(client).json()
    body = {"name": "X", "required_fields": [], "min_amount": "5", "max_amount": "10"}
    r = client.post(f"/admin/billers/{biller['id']}/services", json=body, headers=ADMIN)
    assert r.status_code == 422


def test_unknown_biller_or_service_returns_404(client):
    r = client.put("/admin/billers/nope", json={"name": "Zed"}, headers=ADMIN)
    assert (r.status_code, r.json()["detail"]) == (404, "Biller not found")
    r = add_service(client, "nope")
    assert (r.status_code, r.json()["detail"]) == (404, "Biller not found")
    r = client.put("/admin/services/nope", json={"active": False}, headers=ADMIN)
    assert (r.status_code, r.json()["detail"]) == (404, "Service not found")


def test_admin_cannot_edit_service_into_invalid_range(client):
    biller = create_biller(client).json()
    svc = add_service(client, biller["id"]).json()
    r = client.put(f"/admin/services/{svc['id']}", json={"max_amount": "1.00"}, headers=ADMIN)
    assert r.status_code == 422
