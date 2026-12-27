"""Twiggy remote MCP server (Streamable HTTP at /mcp).

Exposes EXACTLY 8 typed tools sharing the Commerce API business services:
1. search_restaurants
2. get_menu
3. add_to_cart (supports mode='add'|'set'|'remove'|'clear' without renaming tools)
4. view_cart
5. preview_order
6. place_order
7. track_order
8. cancel_order

Security:
- Per-request Bearer token authentication via ASGI middleware + ContextVar.
- Zero shared global user context across concurrent clients.
- Raw restaurant descriptions (potential prompt injections) are never returned.
- All diet, allergen, budget, is_open, and confirmation checks run in backend code.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Literal

from mcp.server.mcpserver import MCPServer
from starlette.responses import JSONResponse

from backend.app.core.security import decode_access_token
from backend.app.db.models import User
from backend.app.db.postgres import get_db
from backend.app.schemas.mcp_outputs import (
    CartOutput,
    GetMenuOutput,
    MCPError,
    OrderOutput,
    PreviewOrderOutput,
    SearchRestaurantsOutput,
)
from backend.app.services import cart_service, catalogue_service, order_service
from backend.app.services.guardrails import GuardrailViolation

# Isolated per-request user identity set strictly by Bearer token middleware.
_current_user_id: ContextVar[str | None] = ContextVar("mcp_current_user_id", default=None)

mcp = MCPServer(
    name="Twiggy Genie MCP",
    instructions=(
        "Twiggy food-ordering tools. Always respect the user's diet, allergens, "
        "and budget. Always order by dish_id. If two dishes share a name, ask which "
        "one. Use add_to_cart with mode='set', 'remove', or 'clear' to edit the cart. "
        "Always call preview_order and obtain explicit user confirmation before "
        "calling place_order. For totals above ₹2,000, ask for a second explicit "
        "confirmation before setting confirm_high_value=true."
    ),
)

REQUIRED_TOOL_NAMES = (
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
)


@contextmanager
def _authenticated_session():
    user_id = _current_user_id.get()
    if not user_id:
        raise PermissionError("Authentication required: missing user context.")
    db_gen = get_db()
    db = next(db_gen)
    try:
        user = db.get(User, user_id)
        if user is None:
            raise PermissionError("Authenticated user not found.")
        yield db, user
    finally:
        db_gen.close()


@mcp.tool()
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    query: str | None = None,
    diet: str | None = None,
    exclude_allergens: list[str] | None = None,
    max_price: float | None = None,
    min_rating: float | None = None,
    max_eta_minutes: int | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    price_band: int | None = None,
    open_only: bool = True,
    limit: int = 10,
) -> SearchRestaurantsOutput:
    """Search open restaurants and dishes respecting the user's diet and allergens.

    Spice level is 0..5, price_band is 1..3. Raw descriptions are omitted.
    If no restaurant/dish matches `query`, returns empty matches with real
    profile-safe alternatives instead of guessing a restaurant name.
    """
    try:
        with _authenticated_session() as (_db, user):
            eff_city = city or user.profile.city
            eff_diet = diet or user.profile.diet
            eff_allergens = list(
                set(user.profile.allergens or []).union(exclude_allergens or [])
            )
            results = catalogue_service.search_restaurants(
                city=eff_city,
                cuisine=cuisine,
                query=query,
                diet=eff_diet,
                exclude_allergens=eff_allergens,
                max_price=max_price,
                min_rating=min_rating,
                max_eta_minutes=max_eta_minutes,
                min_spice=min_spice,
                max_spice=max_spice,
                price_band=price_band,
                open_only=open_only,
                user_lat=user.profile.lat,
                user_lng=user.profile.lng,
                limit=limit,
            )
            if not results and query:
                alternatives = catalogue_service.search_restaurants(
                    city=eff_city,
                    diet=eff_diet,
                    exclude_allergens=eff_allergens,
                    open_only=True,
                    user_lat=user.profile.lat,
                    user_lng=user.profile.lng,
                    limit=3,
                )
                return SearchRestaurantsOutput(
                    ok=True,
                    restaurants=[],
                    message=(
                        f"No open restaurant or dish matched '{query}' in {eff_city} "
                        f"for your diet ({eff_diet}) and allergen rules."
                    ),
                    alternatives=alternatives,
                )
            return SearchRestaurantsOutput(ok=True, restaurants=results)
    except ValueError as exc:
        return SearchRestaurantsOutput(ok=False, error=MCPError(code="INVALID_FILTER", message=str(exc)))
    except PermissionError as exc:
        return SearchRestaurantsOutput(ok=False, error=MCPError(code="UNAUTHORIZED", message=str(exc)))


@mcp.tool()
def get_menu(
    restaurant_id: str,
    diet: str | None = None,
    exclude_allergens: list[str] | None = None,
    max_price: float | None = None,
) -> GetMenuOutput:
    """Retrieve a restaurant's menu (structured fields only, no raw description)."""
    try:
        with _authenticated_session() as (_db, user):
            eff_diet = diet or user.profile.diet
            eff_allergens = list(
                set(user.profile.allergens or []).union(exclude_allergens or [])
            )
            restaurant, dishes = catalogue_service.get_menu(
                restaurant_id,
                diet=eff_diet,
                exclude_allergens=eff_allergens,
                max_price=max_price,
                user_lat=user.profile.lat,
                user_lng=user.profile.lng,
            )
            return GetMenuOutput(ok=True, restaurant=restaurant, dishes=dishes)
    except KeyError as exc:
        return GetMenuOutput(ok=False, error=MCPError(code="RESTAURANT_NOT_FOUND", message=str(exc)))
    except ValueError as exc:
        return GetMenuOutput(ok=False, error=MCPError(code="INVALID_FILTER", message=str(exc)))
    except PermissionError as exc:
        return GetMenuOutput(ok=False, error=MCPError(code="UNAUTHORIZED", message=str(exc)))


@mcp.tool()
def add_to_cart(
    dish_id: str | None = None,
    quantity: int = 1,
    mode: Literal["add", "set", "remove", "clear"] = "add",
) -> CartOutput:
    """Add, update, remove items, or clear the authenticated user's cart.

    - mode='add' (default): add `quantity` of `dish_id` (requires safety checks).
    - mode='set': set exact `quantity` of `dish_id` (`0` removes it).
    - mode='remove': remove `dish_id` from the cart.
    - mode='clear': remove all items from the cart (`dish_id` optional).
    """
    try:
        with _authenticated_session() as (db, user):
            if mode == "clear":
                cart = cart_service.clear_cart(db, user)
                return CartOutput(ok=True, cart=cart)
            if not dish_id or not dish_id.strip():
                return CartOutput(
                    ok=False,
                    error=MCPError(code="MISSING_DISH_ID", message=f"dish_id is required for mode='{mode}'."),
                )
            if mode == "remove":
                cart = cart_service.update_item_quantity(db, user, dish_id.strip(), 0)
            elif mode == "set":
                cart = cart_service.update_item_quantity(db, user, dish_id.strip(), quantity)
            else:
                cart = cart_service.add_item(db, user, dish_id.strip(), quantity)
            return CartOutput(ok=True, cart=cart)
    except GuardrailViolation as exc:
        return CartOutput(ok=False, error=MCPError(code=exc.code, message=exc.message))
    except PermissionError as exc:
        return CartOutput(ok=False, error=MCPError(code="UNAUTHORIZED", message=str(exc)))


@mcp.tool()
def view_cart() -> CartOutput:
    """View the authenticated user's current cart, totals, ETA, and safety checks."""
    try:
        with _authenticated_session() as (db, user):
            cart = cart_service.build_cart_view(db, user)
            return CartOutput(ok=True, cart=cart)
    except PermissionError as exc:
        return CartOutput(ok=False, error=MCPError(code="UNAUTHORIZED", message=str(exc)))


@mcp.tool()
def preview_order() -> PreviewOrderOutput:
    """Validate cart and create an expiring, single-use confirmation_id without ordering."""
    try:
        with _authenticated_session() as (db, user):
            preview = order_service.preview_order(db, user)
            return PreviewOrderOutput(ok=True, preview=preview)
    except GuardrailViolation as exc:
        return PreviewOrderOutput(ok=False, error=MCPError(code=exc.code, message=exc.message))
    except PermissionError as exc:
        return PreviewOrderOutput(ok=False, error=MCPError(code="UNAUTHORIZED", message=str(exc)))


@mcp.tool()
def place_order(
    confirmation_id: str,
    confirm_high_value: bool = False,
    confirm_budget_overage: bool = False,
) -> OrderOutput:
    """Place an order using a valid confirmation_id from preview_order.

    Orders exceeding budget require confirm_budget_overage=true after explicit user approval.
    Orders above ₹2,000 require confirm_high_value=true after a separate explicit user yes.
    """
    try:
        with _authenticated_session() as (db, user):
            order = order_service.place_order(
                db, user, confirmation_id, confirm_high_value, confirm_budget_overage
            )
            return OrderOutput(ok=True, order=order)
    except GuardrailViolation as exc:
        return OrderOutput(ok=False, error=MCPError(code=exc.code, message=exc.message))
    except PermissionError as exc:
        return OrderOutput(ok=False, error=MCPError(code="UNAUTHORIZED", message=str(exc)))


@mcp.tool()
def track_order(order_id: str) -> OrderOutput:
    """Retrieve status (auto-advanced over time) and history for an owned order."""
    try:
        with _authenticated_session() as (db, user):
            order = order_service.track_order(db, user, order_id)
            return OrderOutput(ok=True, order=order)
    except GuardrailViolation as exc:
        return OrderOutput(ok=False, error=MCPError(code=exc.code, message=exc.message))
    except PermissionError as exc:
        return OrderOutput(ok=False, error=MCPError(code="UNAUTHORIZED", message=str(exc)))


@mcp.tool()
def cancel_order(order_id: str) -> OrderOutput:
    """Cancel an eligible order (PLACED or ACCEPTED) owned by the authenticated user."""
    try:
        with _authenticated_session() as (db, user):
            order = order_service.cancel_order(db, user, order_id)
            return OrderOutput(ok=True, order=order)
    except GuardrailViolation as exc:
        return OrderOutput(ok=False, error=MCPError(code=exc.code, message=exc.message))
    except PermissionError as exc:
        return OrderOutput(ok=False, error=MCPError(code="UNAUTHORIZED", message=str(exc)))


class BearerAuthMCPMiddleware:
    """ASGI middleware enforcing per-request Bearer auth on /mcp."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        auth_header = headers.get("authorization", "")
        if not auth_header.lower().startswith("bearer "):
            resp = JSONResponse({"error": "Missing bearer token for /mcp"}, status_code=401)
            await resp(scope, receive, send)
            return

        token = auth_header[7:].strip()
        try:
            payload = decode_access_token(token)
            user_id = payload.get("sub")
            if not user_id:
                raise ValueError("Missing sub claim")
        except Exception:
            resp = JSONResponse({"error": "Invalid or expired bearer token for /mcp"}, status_code=401)
            await resp(scope, receive, send)
            return

        token_ctx = _current_user_id.set(user_id)
        try:
            await self.app(scope, receive, send)
        finally:
            _current_user_id.reset(token_ctx)


def create_mcp_asgi_app():
    from mcp.server.transport_security import TransportSecuritySettings

    raw_app = mcp.streamable_http_app(
        streamable_http_path="/",
        stateless_http=True,
        json_response=True,
        # Disable localhost-only Host header lock so Render/cloud domains work on /mcp.
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
    return BearerAuthMCPMiddleware(raw_app)
