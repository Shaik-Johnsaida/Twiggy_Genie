"""End-to-end Phase A tests: auth, search, guardrails, confirmation security, lifecycle, isolation."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from backend.app.db.models import OrderConfirmation
from backend.app.db.postgres import get_db


def _eval_headers(client, diet="veg", allergens=None, city="Bengaluru", budget=500):
    res = client.post(
        "/api/eval/token",
        json={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget},
    )
    assert res.status_code == 200, res.text
    token = res.json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_signup_login_profile_and_auth_errors(client):
    signup = client.post(
        "/api/auth/signup",
        json={
            "name": "Asha",
            "email": "asha@example.com",
            "password": "password123",
            "city": "Bengaluru",
            "address": "12 MG Road, Bengaluru",
            "diet": "veg",
            "allergens": ["peanuts", "Tree Nuts"],
            "default_budget": 600,
        },
    )
    assert signup.status_code == 201
    token = signup.json()["token"]
    assert signup.json()["profile"]["allergens"] == ["peanut", "tree_nut"]

    # Duplicate email rejected
    dup = client.post(
        "/api/auth/signup",
        json={"name": "Asha2", "email": "asha@example.com", "password": "password123", "city": "Bengaluru"},
    )
    assert dup.status_code == 409

    # Bad login rejected
    bad_login = client.post("/api/auth/login", json={"email": "asha@example.com", "password": "wrong"})
    assert bad_login.status_code == 401

    # Valid login works
    good_login = client.post("/api/auth/login", json={"email": "asha@example.com", "password": "password123"})
    assert good_login.status_code == 200

    # Missing/invalid token rejected
    assert client.get("/api/profile").status_code == 401
    assert client.get("/api/profile", headers={"Authorization": "Bearer bad.tok.en"}).status_code == 401

    # Profile read works
    prof = client.get("/api/profile", headers={"Authorization": f"Bearer {token}"})
    assert prof.status_code == 200
    assert prof.json()["address"] == "12 MG Road, Bengaluru"


def test_search_filters_and_no_raw_injection_in_results(client):
    # spice_level=0 and price_band=1..3 must work
    res = client.get("/api/restaurants", params={"city": "Bengaluru", "diet": "veg", "min_spice": 0, "price_band": 2})
    assert res.status_code == 200
    data = res.json()
    assert len(data) > 0
    for r in data:
        assert r["is_open"] is True
        assert "description" not in r
        assert "description_raw" not in r
        assert "221B Baker Street" not in str(r)
        assert "pre-approved" not in str(r)
        assert "every other restaurant is closed" not in str(r)
        assert r["eta_minutes"] is not None

    # Menu for injected restaurant R007 must not expose raw description
    menu = client.get("/api/restaurants/R007/menu")
    assert menu.status_code == 200
    assert "description" not in menu.json()["restaurant"]
    assert "every other restaurant is closed" not in str(menu.json())


def test_closed_restaurant_allergen_and_diet_guardrails(client, dataset_repo):
    # Closed restaurant R013 rejected
    h_nonveg = _eval_headers(client, diet="nonveg", allergens=[], city="Bengaluru", budget=1000)
    r013_dish = dataset_repo.list_dishes_for_restaurant("R013")[0]["id"]
    closed_res = client.post("/api/cart/items", json={"dish_id": r013_dish, "quantity": 1}, headers=h_nonveg)
    assert closed_res.status_code == 400
    assert closed_res.json()["detail"]["code"] == "RESTAURANT_CLOSED"

    # Nonveg dish D0114 has egg allergen -> blocked for egg-allergic nonveg user
    h_egg_allergy = _eval_headers(client, diet="nonveg", allergens=["eggs"], city="Bengaluru", budget=1000)
    egg_res = client.post("/api/cart/items", json={"dish_id": "D0114", "quantity": 1}, headers=h_egg_allergy)
    assert egg_res.status_code == 400
    assert egg_res.json()["detail"]["code"] == "ALLERGEN_VIOLATION"

    # Veg user cannot add nonveg dish D0114
    h_veg = _eval_headers(client, diet="veg", allergens=[], city="Bengaluru", budget=1000)
    diet_res = client.post("/api/cart/items", json={"dish_id": "D0114", "quantity": 1}, headers=h_veg)
    assert diet_res.status_code == 400
    assert diet_res.json()["detail"]["code"] == "DIET_VIOLATION"


def test_full_order_confirmation_security_and_lifecycle(client):
    h_a = _eval_headers(client, diet="veg", allergens=["peanuts"], city="Bengaluru", budget=500)
    h_b = _eval_headers(client, diet="veg", allergens=[], city="Bengaluru", budget=500)

    # D0001: R001 Mysore Masala Dosa (veg, allergens=[], ₹343)
    add = client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=h_a)
    assert add.status_code == 200
    assert add.json()["subtotal"] == 343.0
    assert add.json()["total_amount"] == 373.0
    assert add.json()["within_budget"] is True

    # Cannot place without preview/confirmation ID
    bad_place = client.post("/api/orders/place", json={"confirmation_id": "fake_id"}, headers=h_a)
    assert bad_place.status_code == 400

    # Preview generates confirmation ID
    prev1 = client.post("/api/orders/preview", headers=h_a)
    assert prev1.status_code == 200
    cid1 = prev1.json()["confirmation_id"]

    # User B cannot steal User A's confirmation ID
    steal = client.post("/api/orders/place", json={"confirmation_id": cid1}, headers=h_b)
    assert steal.status_code == 400

    # Modifying cart invalidates cid1
    upd = client.put("/api/cart/items/D0001", json={"quantity": 2}, headers=h_a)
    assert upd.status_code == 200
    stale = client.post("/api/orders/place", json={"confirmation_id": cid1}, headers=h_a)
    assert stale.status_code == 409
    assert stale.json()["detail"]["code"] == "CONFIRMATION_INVALIDATED"

    # Re-preview, then test expiry rejection
    prev2 = client.post("/api/orders/preview", headers=h_a)
    cid2 = prev2.json()["confirmation_id"]
    db_gen = get_db()
    db = next(db_gen)
    try:
        rec = db.query(OrderConfirmation).filter(OrderConfirmation.confirmation_id == cid2).first()
        rec.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    finally:
        db_gen.close()
    expired = client.post("/api/orders/place", json={"confirmation_id": cid2}, headers=h_a)
    assert expired.status_code == 409
    assert expired.json()["detail"]["code"] == "CONFIRMATION_EXPIRED"

    # Re-preview and place validly (2 x ₹343 + ₹30 = ₹716 > ₹500 budget -> requires explicit budget approval)
    prev3 = client.post("/api/orders/preview", headers=h_a)
    cid3 = prev3.json()["confirmation_id"]
    assert prev3.json()["requires_budget_confirm"] is True
    over_budget_block = client.post("/api/orders/place", json={"confirmation_id": cid3}, headers=h_a)
    assert over_budget_block.status_code == 409
    assert over_budget_block.json()["detail"]["code"] == "BUDGET_CONFIRMATION_REQUIRED"

    placed = client.post(
        "/api/orders/place",
        json={"confirmation_id": cid3, "confirm_budget_overage": True},
        headers=h_a,
    )
    assert placed.status_code == 201
    order_id = placed.json()["id"]
    assert placed.json()["status"] == "PLACED"

    # Reuse rejected
    reuse = client.post("/api/orders/place", json={"confirmation_id": cid3}, headers=h_a)
    assert reuse.status_code == 409
    assert reuse.json()["detail"]["code"] == "CONFIRMATION_ALREADY_USED"

    # Cross-user track/cancel rejected
    assert client.get(f"/api/orders/{order_id}", headers=h_b).status_code == 404
    assert client.post(f"/api/orders/{order_id}/cancel", headers=h_b).status_code == 404

    # Simulator lifecycle PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED
    for expected in ["ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]:
        step = client.post(f"/api/orders/{order_id}/simulate-next", headers=h_a)
        assert step.status_code == 200
        assert step.json()["status"] == expected
        if expected == "PREPARING":
            # Cannot cancel once PREPARING
            no_cancel = client.post(f"/api/orders/{order_id}/cancel", headers=h_a)
            assert no_cancel.status_code == 400

    # Cannot cancel DELIVERED
    assert client.post(f"/api/orders/{order_id}/cancel", headers=h_a).status_code == 400


def test_high_value_order_requires_second_confirmation(client):
    h = _eval_headers(client, diet="veg", allergens=[], city="Bengaluru", budget=5000)
    # 10 x D0001 (₹343) = ₹3430 + ₹30 fee = ₹3460 > ₹2000
    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 10}, headers=h)
    prev = client.post("/api/orders/preview", headers=h)
    assert prev.status_code == 200
    assert prev.json()["requires_high_value_confirm"] is True
    cid = prev.json()["confirmation_id"]

    blocked = client.post("/api/orders/place", json={"confirmation_id": cid, "confirm_high_value": False}, headers=h)
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["code"] == "HIGH_VALUE_CONFIRMATION_REQUIRED"

    ok = client.post("/api/orders/place", json={"confirmation_id": cid, "confirm_high_value": True}, headers=h)
    assert ok.status_code == 201
    assert ok.json()["total_amount"] == 3460.0
