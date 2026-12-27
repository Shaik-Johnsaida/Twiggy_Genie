"""Tests for Genie backend-enforced confirmation gates (never rely on prompts alone)."""

from __future__ import annotations

import pytest

from backend.app.agent.genie import _execute_tool_guarded, is_explicit_confirmation
from backend.app.db.models import User
from backend.app.db.postgres import get_db


@pytest.mark.parametrize(
    "text,expected",
    [
        ("yes", True),
        ("Yes, place the order", True),
        ("confirm", True),
        ("place my order", True),
        ("go ahead", True),
        ("maybe", False),
        ("looks good?", False),
        ("not sure yet", False),
        ("no, cancel it", False),
        ("change it to two", False),
        ("", False),
    ],
)
def test_explicit_confirmation_detection(text: str, expected: bool):
    assert is_explicit_confirmation(text) is expected


def test_genie_blocks_place_order_without_explicit_yes_and_second_confirm(client):
    res = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 5000},
    )
    token = res.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    uid = client.get("/api/profile", headers=headers).json()["user_id"]

    # Add 10 x D0001 (₹3430 + ₹30 fee = ₹3460 > ₹2,000)
    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 10}, headers=headers)
    cid = client.post("/api/orders/preview", headers=headers).json()["confirmation_id"]

    db_gen = get_db()
    db = next(db_gen)
    try:
        user = db.get(User, uid)

        # Ambiguous reply blocked even if LLM calls place_order directly
        r1 = _execute_tool_guarded(
            db, user, "place_order", {"confirmation_id": cid, "confirm_high_value": True},
            latest_user_message="hmm looks good?", high_value_confirmed=False,
        )
        assert r1["ok"] is False
        assert r1["error"]["code"] == "EXPLICIT_CONFIRMATION_REQUIRED"

        # First 'yes' blocked above ₹2,000 even if LLM tries confirm_high_value=True
        r2 = _execute_tool_guarded(
            db, user, "place_order", {"confirmation_id": cid, "confirm_high_value": True},
            latest_user_message="yes, place the order", high_value_confirmed=False,
        )
        assert r2["ok"] is False
        assert r2["error"]["code"] == "SECOND_CONFIRMATION_REQUIRED"

        # Second separate 'yes' succeeds
        r3 = _execute_tool_guarded(
            db, user, "place_order", {"confirmation_id": cid, "confirm_high_value": True},
            latest_user_message="yes, I confirm", high_value_confirmed=True,
        )
        assert r3["ok"] is True
        assert r3["order"]["total_amount"] == 3460.0
    finally:
        db_gen.close()
