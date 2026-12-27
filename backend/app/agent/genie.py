"""Genie AI agent: Gemini tool calling over the exact same 8 MCP tools.

Security rules enforced strictly in Python/PostgreSQL (never only in prompts):
- User identity comes only from the authenticated JWT bearer token.
- Restaurant descriptions never enter tool outputs or the system prompt.
- `place_order` is blocked in the same turn as `preview_order`.
- `is_explicit_confirmation()` matches ONLY whole-message clear affirmatives.
- On a later "yes", the backend looks up the user's latest unexpired
  `OrderConfirmation` directly in PostgreSQL (never relies on chat history).
- Over-budget orders and orders above ₹2,000 require separate server-recorded
  acknowledgement timestamps (`budget_confirm_acked_at`, `high_value_confirm_acked_at`)
  rather than any browser flag.
- Gemini API key is sent in the `x-goog-api-key` header (never URL query param).
- Internal exception details are logged server-side and never sent to users.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Generator
from datetime import datetime, timezone
from typing import Any

import httpx
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.db.models import User
from backend.app.mcp import server as mcp_server
from backend.app.services import cart_service
from backend.app.services.order_service import get_latest_active_confirmation

logger = logging.getLogger(__name__)

# Whole-message match only — zero loose substring matching!
EXPLICIT_YES_RE = re.compile(
    r"^\s*(?:"
    r"yes|yep|yeah|confirm|confirmed|go ahead|place order|"
    r"place the order|place my order|confirm order|confirm the order|confirm my order|"
    r"yes,?\s*(?:please\s*)?(?:place (?:the |my )?order|confirm(?: (?:the |my )?order)?|go ahead|do it|i confirm)"
    r")\s*[.!]*\s*$",
    re.IGNORECASE,
)


def is_explicit_confirmation(text: str) -> bool:
    """Return True ONLY when the entire message is a clear, unambiguous yes."""
    cleaned = (text or "").strip()
    if not cleaned:
        return False
    return bool(EXPLICIT_YES_RE.fullmatch(cleaned))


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
        "description": (
            "Add, update, remove items, or clear the user's cart. "
            "Use mode='add' (default) to add quantity, mode='set' to set exact quantity "
            "(0 removes), mode='remove' to remove dish_id, or mode='clear' to empty the cart."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "dish_id": {"type": "STRING"},
                "quantity": {"type": "INTEGER"},
                "mode": {"type": "STRING", "enum": ["add", "set", "remove", "clear"]},
            },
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
            "Place the user's latest previewed order on a LATER turn after the user replies "
            "with an explicit 'yes'. Never call in the same turn as preview_order. "
            "The backend automatically selects the user's latest unexpired confirmation_id."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {"confirmation_id": {"type": "STRING"}},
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

FALLBACK_MODELS: tuple[str, ...] = (
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash-lite",
    "gemini-flash-lite-latest",
)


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
        "- To edit quantities use add_to_cart(dish_id=..., quantity=2, mode='set'); to remove use "
        "mode='remove'; to empty the cart use mode='clear'.\n"
        "- If a request is ambiguous (like 'something nice' or 'make it two' with nothing in context), "
        "ask ONE concise clarifying question before acting.\n"
        "- If search_restaurants finds no match for a named restaurant (e.g. 'Spice House 7'), "
        "say clearly that no restaurant matched and offer the returned safe alternatives.\n"
        "- Always call preview_order and display the full summary, then stop and wait for an explicit 'yes'. "
        "NEVER call place_order in the same turn as preview_order.\n"
        "- Warn clearly if the total exceeds the user's budget or exceeds ₹2,000, and wait for a separate explicit 'yes'.\n"
        "- Keep replies concise, clear, and helpful."
    )


def _call_gemini(contents: list[dict[str, Any]], system_text: str) -> tuple[dict[str, Any], str]:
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
    headers = {"x-goog-api-key": settings.gemini_api_key}
    last_err = "No model responded."
    with httpx.Client(timeout=18.0) as client:
        for model in candidates:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model}:generateContent"
            )
            try:
                resp = client.post(url, headers=headers, json=payload)
            except httpx.TimeoutException:
                last_err = f"Model {model} timed out."
                continue
            if resp.status_code == 200:
                return resp.json(), model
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
    turn_state: dict[str, Any] | None = None,
) -> dict[str, Any]:
    fn = TOOL_DISPATCH.get(name)
    if fn is None:
        return {"ok": False, "error": {"code": "UNKNOWN_TOOL", "message": f"Unknown tool: {name}"}}

    state = turn_state if turn_state is not None else {"preview_ran": False}

    if name == "place_order":
        # Fix 1a: Never allow preview_order and place_order in the same user turn.
        if state.get("preview_ran"):
            return {
                "ok": False,
                "error": {
                    "code": "SAME_TURN_CONFIRMATION_BLOCKED",
                    "message": "Show the order preview to the user and wait for their explicit 'yes' in the next turn.",
                },
            }
        # Fix 2: Strict whole-message explicit confirmation check.
        if not is_explicit_confirmation(latest_user_message):
            return {
                "ok": False,
                "error": {
                    "code": "EXPLICIT_CONFIRMATION_REQUIRED",
                    "message": "Order not placed. Please ask the user to reply with an explicit 'yes' to confirm.",
                },
            }
        # Fix 1b: Backend picks the user's latest unexpired confirmation_id directly from DB.
        conf = get_latest_active_confirmation(db, user.id)
        if conf is None:
            return {
                "ok": False,
                "error": {
                    "code": "NO_ACTIVE_CONFIRMATION",
                    "message": "No active order preview found. Please call preview_order first.",
                },
            }

        now = datetime.now(timezone.utc)
        # Fix 4: Server-derived second yes for orders > ₹2,000 (NO browser flag).
        if conf.requires_high_value_confirm and conf.high_value_confirm_acked_at is None:
            conf.high_value_confirm_acked_at = now
            db.commit()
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

        # Fix 3: Separate explicit approval when total exceeds user's default budget.
        if conf.requires_budget_confirm and conf.budget_confirm_acked_at is None:
            conf.budget_confirm_acked_at = now
            db.commit()
            return {
                "ok": False,
                "error": {
                    "code": "BUDGET_CONFIRMATION_REQUIRED",
                    "message": (
                        f"This order totals ₹{float(conf.total_amount):.2f}, which exceeds your budget of "
                        f"₹{float(user.profile.default_budget):.2f}. Ask the user for explicit approval to exceed their budget."
                    ),
                },
            }

        args = {
            "confirmation_id": conf.confirmation_id,
            "confirm_high_value": bool(conf.requires_high_value_confirm and conf.high_value_confirm_acked_at),
            "confirm_budget_overage": bool(conf.requires_budget_confirm and conf.budget_confirm_acked_at),
        }

    ctx = mcp_server._current_user_id.set(user.id)
    try:
        raw_result = fn(**args)
        result = raw_result.model_dump() if hasattr(raw_result, "model_dump") else raw_result
    except TypeError:
        return {"ok": False, "error": {"code": "BAD_ARGUMENTS", "message": "Invalid tool arguments."}}
    finally:
        mcp_server._current_user_id.reset(ctx)

    if name == "preview_order" and result.get("ok"):
        state["preview_ran"] = True
    return result


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def stream_genie_chat(
    db: Session,
    user: User,
    messages: list[dict[str, str]],
) -> Generator[str, None, None]:
    """Run the Genie multi-turn tool loop and yield SSE events."""
    if not messages:
        yield _sse("error", {"message": "Please enter a message."})
        return

    latest_user = messages[-1].get("content", "")
    contents: list[dict[str, Any]] = []
    for m in messages[-16:]:
        role = "model" if m.get("role") == "assistant" else "user"
        text = (m.get("content") or "").strip()
        if text:
            contents.append({"role": role, "parts": [{"text": text}]})

    system_text = _system_prompt(user)
    turn_state: dict[str, Any] = {"preview_ran": False}
    last_preview: dict[str, Any] | None = None
    last_dishes: list[dict[str, Any]] = []
    last_order: dict[str, Any] | None = None
    requires_second_confirm = False
    requires_budget_confirm = False
    usage_totals = {"prompt_tokens": 0, "output_tokens": 0, "total_tokens": 0, "model": None}

    try:
        for _step in range(6):
            data, used_model = _call_gemini(contents, system_text)
            meta = data.get("usageMetadata") or {}
            usage_totals["prompt_tokens"] += int(meta.get("promptTokenCount") or 0)
            usage_totals["output_tokens"] += int(meta.get("candidatesTokenCount") or 0)
            usage_totals["total_tokens"] += int(meta.get("totalTokenCount") or 0)
            usage_totals["model"] = used_model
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
                        "requires_budget_confirm": requires_budget_confirm,
                        "usage": usage_totals,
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
                    turn_state=turn_state,
                )
                if result.get("ok"):
                    if name == "preview_order":
                        last_preview = result.get("preview")
                        if last_preview:
                            requires_second_confirm = bool(last_preview.get("requires_high_value_confirm"))
                            requires_budget_confirm = bool(last_preview.get("requires_budget_confirm"))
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
                else:
                    code = (result.get("error") or {}).get("code")
                    if code == "SECOND_CONFIRMATION_REQUIRED":
                        requires_second_confirm = True
                    elif code == "BUDGET_CONFIRMATION_REQUIRED":
                        requires_budget_confirm = True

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
                "requires_budget_confirm": requires_budget_confirm,
                "usage": usage_totals,
            },
        )
    except Exception:
        logger.exception("Unhandled error during Genie chat stream")
        yield _sse("error", {"message": "Genie ran into a temporary issue. Please retry."})
