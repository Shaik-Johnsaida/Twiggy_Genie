"""Tests for the 4 targeted upgrades: cart modes, typed MCP schemas, auto status, usageMetadata."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from backend.app.agent import genie
from backend.app.db.models import Order, User
from backend.app.db.postgres import get_db
from backend.app.mcp.server import _current_user_id, add_to_cart, view_cart
from backend.app.services.order_service import auto_advance_order_if_due


def _eval_user(client, budget=1000):
    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": budget},
    ).json()["token"]
    uid = client.get("/api/profile", headers={"Authorization": f"Bearer {tok}"}).json()["user_id"]
    return tok, uid


def test_add_to_cart_modes_add_set_remove_clear(client):
    _tok, uid = _eval_user(client)
    ctx = _current_user_id.set(uid)
    try:
        # Missing dish_id rejected for add/set/remove
        err = add_to_cart(dish_id=None, mode="add")
        assert err.ok is False and err.error and err.error.code == "MISSING_DISH_ID"

        # Add 1
        r1 = add_to_cart(dish_id="D0001", quantity=1, mode="add")
        assert r1.ok and r1.cart and r1.cart.items[0].quantity == 1

        # Set exact quantity to 3
        r2 = add_to_cart(dish_id="D0001", quantity=3, mode="set")
        assert r2.ok and r2.cart and r2.cart.items[0].quantity == 3

        # Remove item
        r3 = add_to_cart(dish_id="D0001", mode="remove")
        assert r3.ok and r3.cart and r3.cart.items == []

        # Re-add then clear cart
        add_to_cart(dish_id="D0001", quantity=2, mode="add")
        r4 = add_to_cart(mode="clear")
        assert r4.ok and r4.cart and r4.cart.items == []
        assert view_cart().cart.total_amount == 0.0
    finally:
        _current_user_id.reset(ctx)


def test_order_status_auto_advances_over_time(client):
    tok, _uid = _eval_user(client, budget=1000)
    h = {"Authorization": f"Bearer {tok}"}
    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=h)
    cid = client.post("/api/orders/preview", headers=h).json()["confirmation_id"]
    oid = client.post("/api/orders/place", json={"confirmation_id": cid}, headers=h).json()["id"]

    db_gen = get_db()
    db = next(db_gen)
    try:
        order = db.get(Order, oid)
        t0 = datetime.now(timezone.utc)
        order.created_at = t0
        db.commit()

        assert auto_advance_order_if_due(db, order, now=t0 + timedelta(seconds=10)).status == "PLACED"
        assert auto_advance_order_if_due(db, order, now=t0 + timedelta(seconds=40)).status == "ACCEPTED"
        assert auto_advance_order_if_due(db, order, now=t0 + timedelta(seconds=100)).status == "PREPARING"
        assert auto_advance_order_if_due(db, order, now=t0 + timedelta(seconds=200)).status == "OUT_FOR_DELIVERY"
        done = auto_advance_order_if_due(db, order, now=t0 + timedelta(seconds=320))
        assert done.status == "DELIVERED"
        assert len(done.history) == 5
        assert any(h.source == "auto_simulator" for h in done.history)
    finally:
        db_gen.close()


def test_genie_records_usage_metadata_in_done_event(client, monkeypatch):
    _tok, uid = _eval_user(client)

    def fake_gemini(_contents, _sys):
        return (
            {
                "candidates": [{"content": {"parts": [{"text": "Which cuisine would you like?"}]}}],
                "usageMetadata": {
                    "promptTokenCount": 120,
                    "candidatesTokenCount": 18,
                    "totalTokenCount": 138,
                },
            },
            "gemini-3.1-flash-lite",
        )

    monkeypatch.setattr(genie, "_call_gemini", fake_gemini)

    db_gen = get_db()
    db = next(db_gen)
    try:
        user = db.get(User, uid)
        chunks = list(genie.stream_genie_chat(db, user, [{"role": "user", "content": "something nice"}]))
        done_chunk = next(c for c in chunks if c.startswith("event: done"))
        data_line = next(line for line in done_chunk.splitlines() if line.startswith("data:"))
        payload = json.loads(data_line[5:].strip())
        assert payload["usage"] == {
            "prompt_tokens": 120,
            "output_tokens": 18,
            "total_tokens": 138,
            "model": "gemini-3.1-flash-lite",
        }
    finally:
        db_gen.close()
