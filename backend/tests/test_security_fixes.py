"""TDD regression tests for the 5 security hardening fixes.

Run BEFORE implementing fixes to confirm every test fails first.
"""

from __future__ import annotations

import inspect

import pytest

from backend.app.agent import genie
from backend.app.db.models import User
from backend.app.db.postgres import get_db


# --- Fix 1: Same-turn preview+place blocked & server selects latest active confirmation_id ---
def test_same_turn_preview_then_place_blocked_and_later_yes_uses_server_confirmation(client):
    res = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500},
    )
    tok = res.json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    uid = client.get("/api/profile", headers=h).json()["user_id"]
    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=h)

    db_gen = get_db()
    db = next(db_gen)
    try:
        user = db.get(User, uid)
        # Same turn: preview runs, then LLM tries place_order immediately -> MUST be blocked
        turn_state = {"preview_ran": False}
        pv = genie._execute_tool_guarded(
            db, user, "preview_order", {}, latest_user_message="yes, preview it",
            turn_state=turn_state,
        )
        assert pv["ok"] is True
        cid = pv["preview"]["confirmation_id"]
        blocked = genie._execute_tool_guarded(
            db, user, "place_order", {"confirmation_id": cid}, latest_user_message="yes",
            turn_state=turn_state,
        )
        assert blocked["ok"] is False
        assert blocked["error"]["code"] == "SAME_TURN_CONFIRMATION_BLOCKED"

        # Later turn: user just says "yes", LLM passes empty/wrong confirmation_id ->
        # backend MUST pick user's latest unexpired confirmation_id from DB.
        later = genie._execute_tool_guarded(
            db, user, "place_order", {"confirmation_id": ""}, latest_user_message="yes",
            turn_state={"preview_ran": False},
        )
        assert later["ok"] is True
        assert later["order"]["status"] == "PLACED"
    finally:
        db_gen.close()


# --- Fix 2: Strict whole-message confirmation (no loose substring matching) ---
@pytest.mark.parametrize(
    "text",
    [
        "do not place the order",
        "don't place my order",
        "how do I place the order",
        "how do I confirm the order",
        "can you place the order?",
        "yes, but remove the dosa",
        "maybe place the order later",
    ],
)
def test_strict_confirmation_rejects_negations_and_questions(text: str):
    assert genie.is_explicit_confirmation(text) is False


# --- Fix 3: Over-budget warning & separate explicit approval ---
def test_over_budget_preview_requires_explicit_budget_approval(client):
    # D0001 = ₹343 + ₹30 fee = ₹373 > budget ₹300
    res = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 300},
    )
    tok = res.json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=h)
    pv = client.post("/api/orders/preview", headers=h).json()
    assert pv["within_budget"] is False
    assert pv["requires_budget_confirm"] is True
    cid = pv["confirmation_id"]

    blocked = client.post("/api/orders/place", json={"confirmation_id": cid}, headers=h)
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["code"] == "BUDGET_CONFIRMATION_REQUIRED"

    ok = client.post(
        "/api/orders/place",
        json={"confirmation_id": cid, "confirm_budget_overage": True},
        headers=h,
    )
    assert ok.status_code == 201


# --- Fix 4: Second ₹2,000 yes derived strictly on server (no browser flag) ---
def test_high_value_second_yes_is_server_derived_not_browser_flag(client):
    # ChatRequest must NOT expose high_value_confirmed_turn anymore
    from backend.app.api.chat import ChatRequest

    assert "high_value_confirmed_turn" not in ChatRequest.model_fields

    res = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 5000},
    )
    tok = res.json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    uid = client.get("/api/profile", headers=h).json()["user_id"]
    # 10 x D0001 = ₹3430 + ₹30 = ₹3460 > ₹2000
    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 10}, headers=h)
    client.post("/api/orders/preview", headers=h)

    db_gen = get_db()
    db = next(db_gen)
    try:
        user = db.get(User, uid)
        # First separate "yes" -> server records ack and asks for second yes
        first_yes = genie._execute_tool_guarded(
            db, user, "place_order", {"confirmation_id": ""}, latest_user_message="yes",
            turn_state={"preview_ran": False},
        )
        assert first_yes["ok"] is False
        assert first_yes["error"]["code"] == "SECOND_CONFIRMATION_REQUIRED"

        # Second separate "yes" -> server sees recorded ack and places order!
        second_yes = genie._execute_tool_guarded(
            db, user, "place_order", {"confirmation_id": ""}, latest_user_message="yes",
            turn_state={"preview_ran": False},
        )
        assert second_yes["ok"] is True
        assert second_yes["order"]["total_amount"] == 3460.0
    finally:
        db_gen.close()


# --- Fix 5: JWT_SECRET required, x-goog-api-key header, hidden errors, rate limit, contact ---
def test_refuses_to_start_without_jwt_secret(monkeypatch):
    from backend.app.core import config

    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        config.require_jwt_secret()


def test_gemini_uses_header_not_query_param():
    src = inspect.getsource(genie._call_gemini)
    assert "x-goog-api-key" in src
    assert 'params={"key"' not in src


def test_genie_hides_internal_exception_details():
    src = inspect.getsource(genie.stream_genie_chat)
    assert 'f"Genie encountered an error: {exc}"' not in src


def test_rate_limiter_enforces_limit_but_allows_eval_burst(client):
    from backend.app.core.rate_limit import reset_rate_limits

    reset_rate_limits()
    # Must allow at least 25+ eval token calls cleanly
    for _ in range(30):
        r = client.post(
            "/api/eval/token",
            json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500},
        )
        assert r.status_code == 200

    # Login endpoint must rate limit abusive bursts
    reset_rate_limits()
    statuses = [
        client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "wrong"}).status_code
        for _ in range(25)
    ]
    assert 429 in statuses


def test_no_fake_twiggy_local_support_email():
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    for rel in (
        "frontend/src/components/Shell.tsx",
        "frontend/src/app/privacy/page.tsx",
        "frontend/src/app/terms/page.tsx",
    ):
        text = (root / rel).read_text(encoding="utf-8")
        assert "support@twiggy.local" not in text
