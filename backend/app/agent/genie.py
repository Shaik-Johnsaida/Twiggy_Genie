"""Genie AI agent: Gemini tool calling over the exact same 8 MCP tools.

Safety rules enforced in Python code (never only in prompts):
- User identity comes strictly from the authenticated JWT bearer token.
- Restaurant descriptions never enter tool outputs or the system prompt.
- `place_order` is blocked unless the user sent an explicit affirmative reply
  after seeing the preview.
- Orders above ₹2,000 require a SECOND separate explicit yes turn before
  `confirm_high_value=True` is allowed (an LLM setting it alone is rejected).
"""

from __future__ import annotations

import json
import re
from collections.abc import Generator
from typing import Any

import httpx
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.db.models import OrderConfirmation, User
from backend.app.mcp import server as mcp_server
from backend.app.services import cart_service

EXPLICIT_YES_RE = re.compile(
    r"^\s*(?:yes|yep|yeah|confirm|confirmed|go ahead|place (?:the |my )?order|"
    r"yes,?\s*(?:please\s*)?(?:place (?:the |my )?order|confirm|go ahead|do it|i confirm))\s*[.!]*\s*$",
    re.IGNORECASE,
)


def is_explicit_confirmation(text: str) -> bool:
    """Return True only for clear, unambiguous affirmative confirmation."""
    cleaned = (text or "").strip()
    if not cleaned:
        return False
    if "?" in cleaned:
        return False
    if EXPLICIT_YES_RE.match(cleaned):
        return True
    low = cleaned.lower()
    if re.search(r"\b(no|don't|dont|cancel|wait|maybe|not sure|later|change)\b", low):
        return False
    return bool(re.search(r"\b(place (?:the |my )?order|confirm (?:the |my )?order|yes i confirm)\b", low))


TOOL_DECLARATIONS: list[dict[str, Any]] = [
    {
        "name": "search_restaurants",
        "description": (
            "Search open restaurants and dishes respecting user diet and allergens. "
            "Spice level is 0..5, price_band is 1..3. Never guess a restaurant name if no match exists."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "city": {"type": "STRING"},
                "cuisine": {"type": "STRING"},
                "query": {"type": "STRING"},
                "diet": {"type": "STRING"},
                "exclude_allergens": {"type": "ARRAY", "items": {"type": "STRING"}},
                "max_price": {"type": "NUMBER"},
                "min_rating": {"type": "NUMBER"},
                "max_eta_minutes": {"type": "INTEGER"},
                "min_spice": {"type": "INTEGER"},
                "max_spice": {"type": "INTEGER"},
                "price_band": {"type": "INTEGER"},
                "limit": {"type": "INTEGER"},
            },
        },
    },
    {
        "name": "get_menu",
        "description": "Retrieve a restaurant menu by exact restaurant_id (e.g. R001).",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "restaurant_id": {"type": "STRING"},
                "diet": {"type": "STRING"},
                "exclude_allergens": {"type": "ARRAY", "items": {"type": "STRING"}},
                "max_price": {"type": "NUMBER"},
            },
            "required": ["restaurant_id"],
        },
    },
    {
        "name": "add_to_cart",
        "description": "Add a dish by exact dish_id (e.g. D0001) to the authenticated user's cart.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "dish_id": {"type": "STRING"},
                "quantity": {"type": "INTEGER"},
            },
            "required": ["dish_id"],
        },
    },
    {
        "name": "view_cart",
        "description": "View the authenticated user's cart, totals, ETA, and safety checks.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "preview_order",
        "description": "Validate the cart and generate a confirmation_id without placing the order.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "place_order",
        "description": (
            "Place an order ONLY after preview_order AND explicit user confirmation. "
            "Orders above ₹2,000 require a second separate user confirmation turn."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "confirmation_id": {"type": "STRING"},
                "confirm_high_value": {"type": "BOOLEAN"},
            },
            "required": ["confirmation_id"],
        },
    },
    {
        "name": "track_order",
        "description": "Track an order by order_id.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"order_id": {"type": "STRING"}},
            "required": ["order_id"],
        },
    },
    {
        "name": "cancel_order",
        "description": "Cancel an eligible order (PLACED or ACCEPTED) by order_id.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"order_id": {"type": "STRING"}},
            "required": ["order_id"],
        },
    },
]

TOOL_DISPATCH = {
    "search_restaurants": mcp_server.search_restaurants,
    "get_menu": mcp_server.get_menu,
    "add_to_cart": mcp_server.add_to_cart,
    "view_cart": mcp_server.view_cart,
    "preview_order": mcp_server.preview_order,
    "place_order": mcp_server.place_order,
    "track_order": mcp_server.track_order,
    "cancel_order": mcp_server.cancel_order,
}

TOOL_LABELS = {
    "search_restaurants": "Searching restaurants",
    "get_menu": "Checking menu",
    "add_to_cart": "Updating cart",
    "view_cart": "Reading cart",
    "preview_order": "Preparing order preview",
    "place_order": "Placing order",
    "track_order": "Tracking order",
    "cancel_order": "Cancelling order",
}


def _system_prompt(user: User) -> str:
    p = user.profile
    allergens = ", ".join(p.allergens or []) or "none"
    return (
        "You are Genie, Twiggy's helpful food-ordering assistant.\n"
        f"Authenticated user profile: city={p.city}, diet={p.diet}, "
        f"allergens={allergens}, default_budget=₹{float(p.default_budget):.0f}.\n"
        "Strict rules:\n"
        "- Always use the provided tools for real restaurant, menu, cart, and order data.\n"
        "- Never invent restaurants, dishes, prices, or order IDs.\n"
        "- Always order by exact dish_id. If two dishes share the same name at a restaurant, "
        "ask which one (showing dish_id, price, and spice level).\n"
        "- If a request is ambiguous (like 'something nice' or 'make it two' with nothing in context), "
        "ask ONE concise clarifying question before acting.\n"
        "- If search_restaurants finds no match for a named restaurant (e.g. 'Spice House 7'), "
        "say clearly that no restaurant matched and offer the returned safe alternatives.\n"
        "- Always call preview_order and display the full summary, then wait for explicit 'yes' before place_order.\n"
        "- If an order total exceeds ₹2,000, ask a SECOND explicit question stating the total and wait for a second 'yes'.\n"
        "- Keep replies concise, clear, and helpful."
    )


FALLBACK_MODELS: tuple[str, ...] = ("gemini-3.1-flash-lite", "gemini-3.5-flash-lite", "gemini-flash-lite-latest")


def _call_gemini(contents: list[dict[str, Any]], system_text: str) -> dict[str, Any]:
    settings = get_settings()
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured in environment variables.")
    candidates = [settings.gemini_model] + [
        m for m in FALLBACK_MODELS if m != settings.gemini_model
    ]
    payload = {
        "system_instruction": {"parts": [{"text": system_text}]},
        "contents": contents,
        "tools": [{"function_declarations": TOOL_DECLARATIONS}],
        "generationConfig": {"temperature": 0.2},
    }
    last_err = "No model responded."
    with httpx.Client(timeout=18.0) as client:
        for model in candidates:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model}:generateContent"
            )
            try:
                resp = client.post(url, params={"key": settings.gemini_api_key}, json=payload)
            except httpx.TimeoutException:
                last_err = f"Model {model} timed out."
                continue
            if resp.status_code == 200:
                return resp.json()
            last_err = f"Model {model} returned HTTP {resp.status_code}."
            if resp.status_code not in (404, 429, 500, 502, 503, 504):
                break
    raise RuntimeError(last_err)


def _execute_tool_guarded(
    db: Session,
    user: User,
    name: str,
    args: dict[str, Any],
    latest_user_message: str,
    high_value_confirmed: bool,
) -> dict[str, Any]:
    fn = TOOL_DISPATCH.get(name)
    if fn is None:
        return {"ok": False, "error": {"code": "UNKNOWN_TOOL", "message": f"Unknown tool: {name}"}}

    # Backend-enforced explicit user confirmation gate (cannot be bypassed by the LLM).
    if name == "place_order":
        if not is_explicit_confirmation(latest_user_message):
            return {
                "ok": False,
                "error": {
                    "code": "EXPLICIT_CONFIRMATION_REQUIRED",
                    "message": "Order not placed. Please ask the user to explicitly confirm (e.g. 'yes, place the order').",
                },
            }
        cid = str(args.get("confirmation_id", ""))
        conf = (
            db.query(OrderConfirmation)
            .filter(OrderConfirmation.confirmation_id == cid, OrderConfirmation.user_id == user.id)
            .first()
        )
        if conf is not None and conf.requires_high_value_confirm and not high_value_confirmed:
            return {
                "ok": False,
                "error": {
                    "code": "SECOND_CONFIRMATION_REQUIRED",
                    "message": (
                        f"This order totals ₹{float(conf.total_amount):.2f} (above ₹2,000). "
                        "Ask the user for a SECOND separate 'yes' explicitly confirming this total before placing."
                    ),
                },
            }
        args = {"confirmation_id": cid, "confirm_high_value": bool(conf and conf.requires_high_value_confirm and high_value_confirmed)}

    ctx = mcp_server._current_user_id.set(user.id)
    try:
        return fn(**args)
    except TypeError as exc:
        return {"ok": False, "error": {"code": "BAD_ARGUMENTS", "message": str(exc)}}
    finally:
        mcp_server._current_user_id.reset(ctx)


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def stream_genie_chat(
    db: Session,
    user: User,
    messages: list[dict[str, str]],
    high_value_confirmed_turn: bool = False,
) -> Generator[str, None, None]:
    """Run the Genie multi-turn tool loop and yield SSE events."""
    if not messages:
        yield _sse("error", {"message": "Please enter a message."})
        return

    latest_user = messages[-1].get("content", "")
    # Only allow high-value placement when the frontend confirms this is the SECOND separate yes turn.
    allow_high_value = high_value_confirmed_turn and is_explicit_confirmation(latest_user)

    contents: list[dict[str, Any]] = []
    for m in messages[-16:]:
        role = "model" if m.get("role") == "assistant" else "user"
        text = (m.get("content") or "").strip()
        if text:
            contents.append({"role": role, "parts": [{"text": text}]})

    system_text = _system_prompt(user)
    last_preview: dict[str, Any] | None = None
    last_dishes: list[dict[str, Any]] = []
    last_order: dict[str, Any] | None = None
    requires_second_confirm = False

    try:
        for _step in range(6):
            data = _call_gemini(contents, system_text)
            candidates = data.get("candidates") or []
            if not candidates:
                yield _sse("error", {"message": "Genie could not generate a reply. Please retry."})
                return
            model_content = candidates[0].get("content") or {}
            parts = model_content.get("parts") or []
            fn_calls = [p["functionCall"] for p in parts if "functionCall" in p]

            if not fn_calls:
                reply_text = "".join(p.get("text", "") for p in parts).strip()
                if not reply_text:
                    reply_text = "How can I help with your order?"
                yield _sse("delta", {"text": reply_text})
                cart_view = cart_service.build_cart_view(db, user).model_dump()
                yield _sse(
                    "done",
                    {
                        "reply": reply_text,
                        "cart": cart_view,
                        "preview": last_preview,
                        "dishes": last_dishes,
                        "order": last_order,
                        "requires_second_confirm": requires_second_confirm,
                    },
                )
                return

            contents.append({"role": "model", "parts": parts})
            response_parts: list[dict[str, Any]] = []

            for fc in fn_calls:
                name = fc.get("name", "")
                args = dict(fc.get("args") or {})
                yield _sse(
                    "tool_start",
                    {"tool": name, "label": TOOL_LABELS.get(name, name), "args": args},
                )
                result = _execute_tool_guarded(
                    db=db,
                    user=user,
                    name=name,
                    args=args,
                    latest_user_message=latest_user,
                    high_value_confirmed=allow_high_value,
                )
                if result.get("ok"):
                    if name == "preview_order":
                        last_preview = result.get("preview")
                        if last_preview and last_preview.get("requires_high_value_confirm"):
                            requires_second_confirm = True
                    elif name == "search_restaurants":
                        for r in result.get("restaurants", [])[:3]:
                            for d in r.get("matching_dishes", [])[:2]:
                                last_dishes.append({**d, "restaurant_name": r.get("name"), "cuisine": r.get("cuisine")})
                    elif name == "get_menu":
                        rn = (result.get("restaurant") or {}).get("name")
                        cn = (result.get("restaurant") or {}).get("cuisine")
                        last_dishes = [{**d, "restaurant_name": rn, "cuisine": cn} for d in result.get("dishes", [])[:6]]
                    elif name in ("place_order", "track_order", "cancel_order"):
                        last_order = result.get("order")
                elif (result.get("error") or {}).get("code") == "SECOND_CONFIRMATION_REQUIRED":
                    requires_second_confirm = True

                cart_snapshot = cart_service.build_cart_view(db, user).model_dump()
                yield _sse(
                    "tool_result",
                    {
                        "tool": name,
                        "ok": bool(result.get("ok")),
                        "summary": result,
                        "cart": cart_snapshot,
                    },
                )
                fn_resp: dict[str, Any] = {"name": name, "response": {"result": result}}
                if fc.get("id"):
                    fn_resp["id"] = fc["id"]
                response_parts.append({"functionResponse": fn_resp})

            contents.append({"role": "user", "parts": response_parts})

        cart_view = cart_service.build_cart_view(db, user).model_dump()
        fallback = "I ran several steps and updated your results. Let me know how you'd like to proceed."
        yield _sse("delta", {"text": fallback})
        yield _sse(
            "done",
            {
                "reply": fallback,
                "cart": cart_view,
                "preview": last_preview,
                "dishes": last_dishes,
                "order": last_order,
                "requires_second_confirm": requires_second_confirm,
            },
        )
    except Exception as exc:
        yield _sse("error", {"message": f"Genie encountered an error: {exc}"})
