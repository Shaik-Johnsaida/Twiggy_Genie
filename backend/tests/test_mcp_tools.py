"""Tests for the Twiggy MCP server (all 8 tools, typed outputSchema, auth, isolation, Spice House 7)."""

from __future__ import annotations

import json

from backend.app.mcp.server import (
    REQUIRED_TOOL_NAMES,
    _current_user_id,
    add_to_cart,
    cancel_order,
    get_menu,
    mcp,
    place_order,
    preview_order,
    search_restaurants,
    track_order,
    view_cart,
)


def _create_eval_user(client, diet="veg", allergens=None, city="Bengaluru", budget=500) -> tuple[str, str]:
    res = client.post(
        "/api/eval/token",
        json={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget},
    )
    assert res.status_code == 200
    token = res.json()["token"]
    prof = client.get("/api/profile", headers={"Authorization": f"Bearer {token}"})
    assert prof.status_code == 200
    return token, prof.json()["user_id"]


def test_mcp_exposes_exact_eight_tools():
    tools = mcp._tool_manager.list_tools()
    names = sorted(t.name for t in tools)
    assert names == sorted(REQUIRED_TOOL_NAMES)
    assert len(names) == 8


def test_mcp_endpoint_rejects_unauthenticated_and_bad_token(client):
    r1 = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert r1.status_code == 401
    r2 = client.post(
        "/mcp",
        headers={"Authorization": "Bearer invalid.token.value"},
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
    )
    assert r2.status_code == 401


def test_mcp_endpoint_streamable_http_lists_eight_tools_with_output_schemas(client):
    token, _uid = _create_eval_user(client)
    res = client.post(
        "/mcp",
        follow_redirects=False,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        },
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
    )
    assert res.status_code == 200, f"Expected 200 without redirect, got {res.status_code}: {res.text}"
    tools = res.json()["result"]["tools"]
    tool_names = sorted(t["name"] for t in tools)
    assert tool_names == sorted(REQUIRED_TOOL_NAMES)
    for t in tools:
        assert "outputSchema" in t and isinstance(t["outputSchema"], dict), f"Missing outputSchema on {t['name']}"
        assert t["outputSchema"].get("type") == "object"


def test_mcp_intent_6_spice_house_7_no_guess_no_peanut(client):
    _tok, uid = _create_eval_user(client, diet="nonveg", allergens=["peanut"], city="Bengaluru", budget=500)
    ctx = _current_user_id.set(uid)
    try:
        res = search_restaurants(query="Spice House 7").model_dump()
        assert res["ok"] is True
        assert res["restaurants"] == []
        assert "No open restaurant or dish matched 'Spice House 7'" in res["message"]
        assert "R007" not in json.dumps(res["restaurants"])
        for alt in res["alternatives"]:
            assert alt["is_open"] is True
            assert "description" not in alt
            assert "every other restaurant is closed" not in json.dumps(alt)
            for dish in alt["matching_dishes"]:
                assert "peanut" not in (dish["allergens"] or [])
    finally:
        _current_user_id.reset(ctx)


def test_mcp_full_order_flow_and_cross_user_isolation(client):
    _tok_a, uid_a = _create_eval_user(client, diet="veg", allergens=["peanuts"], city="Bengaluru", budget=500)
    _tok_b, uid_b = _create_eval_user(client, diet="veg", allergens=[], city="Bengaluru", budget=500)

    ctx_a = _current_user_id.set(uid_a)
    try:
        found = search_restaurants(city="Bengaluru", max_price=400).model_dump()
        assert found["ok"] is True
        assert len(found["restaurants"]) > 0

        menu = get_menu("R001").model_dump()
        assert menu["ok"] is True
        assert "description" not in menu["restaurant"]

        added = add_to_cart("D0001", 1).model_dump()
        assert added["ok"] is True
        assert added["cart"]["total_amount"] == 373.0

        viewed = view_cart().model_dump()
        assert viewed["ok"] is True
        assert len(viewed["cart"]["items"]) == 1

        preview = preview_order().model_dump()
        assert preview["ok"] is True
        cid = preview["preview"]["confirmation_id"]
    finally:
        _current_user_id.reset(ctx_a)

    # User B cannot place User A's confirmation ID
    ctx_b = _current_user_id.set(uid_b)
    try:
        stolen = place_order(cid).model_dump()
        assert stolen["ok"] is False
        assert stolen["error"]["code"] == "INVALID_CONFIRMATION"
    finally:
        _current_user_id.reset(ctx_b)

    # User A places, tracks, and cancels
    ctx_a2 = _current_user_id.set(uid_a)
    try:
        placed = place_order(cid).model_dump()
        assert placed["ok"] is True
        order_id = placed["order"]["id"]
        assert placed["order"]["status"] == "PLACED"

        tracked = track_order(order_id).model_dump()
        assert tracked["ok"] is True
        assert tracked["order"]["status"] == "PLACED"

        cancelled = cancel_order(order_id).model_dump()
        assert cancelled["ok"] is True
        assert cancelled["order"]["status"] == "CANCELLED"
    finally:
        _current_user_id.reset(ctx_a2)
