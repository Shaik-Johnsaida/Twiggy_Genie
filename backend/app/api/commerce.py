"""Commerce REST API routes: restaurants, menus, cart, preview, orders, simulator."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.core.security import get_current_user
from backend.app.db.models import User
from backend.app.db.postgres import get_db
from backend.app.schemas.commerce import (
    AddToCartRequest,
    CartView,
    DishSummary,
    OrderResponse,
    PlaceOrderRequest,
    PreviewOrderResponse,
    RestaurantSummary,
    UpdateCartItemRequest,
)
from backend.app.services import cart_service, catalogue_service, order_service
from backend.app.services.guardrails import GuardrailViolation

router = APIRouter(prefix="/api", tags=["commerce"])


def _handle_violation(exc: GuardrailViolation) -> HTTPException:
    code_map = {
        "DISH_NOT_FOUND": status.HTTP_404_NOT_FOUND,
        "RESTAURANT_NOT_FOUND": status.HTTP_404_NOT_FOUND,
        "ORDER_NOT_FOUND": status.HTTP_404_NOT_FOUND,
        "ITEM_NOT_IN_CART": status.HTTP_404_NOT_FOUND,
        "INVALID_CONFIRMATION": status.HTTP_400_BAD_REQUEST,
        "CONFIRMATION_ALREADY_USED": status.HTTP_409_CONFLICT,
        "CONFIRMATION_INVALIDATED": status.HTTP_409_CONFLICT,
        "CONFIRMATION_EXPIRED": status.HTTP_409_CONFLICT,
        "CART_CHANGED": status.HTTP_409_CONFLICT,
        "BUDGET_CONFIRMATION_REQUIRED": status.HTTP_409_CONFLICT,
        "HIGH_VALUE_CONFIRMATION_REQUIRED": status.HTTP_409_CONFLICT,
    }
    http_code = code_map.get(exc.code, status.HTTP_400_BAD_REQUEST)
    return HTTPException(status_code=http_code, detail={"code": exc.code, "message": exc.message})


@router.get("/restaurants", response_model=list[RestaurantSummary])
def list_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    query: str | None = None,
    diet: str | None = None,
    allergens: list[str] | None = Query(default=None),
    max_price: float | None = Query(default=None, gt=0),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    max_eta_minutes: int | None = Query(default=None, gt=0),
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    price_band: int | None = Query(default=None, ge=1, le=3),
    open_only: bool = True,
    limit: int = Query(default=10, ge=1, le=50),
) -> list[RestaurantSummary]:
    try:
        return catalogue_service.search_restaurants(
            city=city,
            cuisine=cuisine,
            query=query,
            diet=diet,
            exclude_allergens=allergens,
            max_price=max_price,
            min_rating=min_rating,
            max_eta_minutes=max_eta_minutes,
            min_spice=min_spice,
            max_spice=max_spice,
            price_band=price_band,
            open_only=open_only,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/restaurants/{restaurant_id}/menu")
def read_menu(
    restaurant_id: str,
    diet: str | None = None,
    allergens: list[str] | None = Query(default=None),
    max_price: float | None = Query(default=None, gt=0),
) -> dict:
    try:
        restaurant, dishes = catalogue_service.get_menu(
            restaurant_id,
            diet=diet,
            exclude_allergens=allergens,
            max_price=max_price,
        )
        return {"restaurant": restaurant.model_dump(), "dishes": [d.model_dump() for d in dishes]}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/cart", response_model=CartView)
def get_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> CartView:
    return cart_service.build_cart_view(db, user)


@router.post("/cart/items", response_model=CartView)
def add_cart_item(
    req: AddToCartRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartView:
    try:
        return cart_service.add_item(db, user, req.dish_id, req.quantity)
    except GuardrailViolation as exc:
        raise _handle_violation(exc) from exc


@router.put("/cart/items/{dish_id}", response_model=CartView)
def update_cart_item(
    dish_id: str,
    req: UpdateCartItemRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartView:
    try:
        return cart_service.update_item_quantity(db, user, dish_id, req.quantity)
    except GuardrailViolation as exc:
        raise _handle_violation(exc) from exc


@router.delete("/cart/items/{dish_id}", response_model=CartView)
def delete_cart_item(
    dish_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartView:
    try:
        return cart_service.update_item_quantity(db, user, dish_id, 0)
    except GuardrailViolation as exc:
        raise _handle_violation(exc) from exc


@router.delete("/cart", response_model=CartView)
def clear_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> CartView:
    return cart_service.clear_cart(db, user)


@router.post("/orders/preview", response_model=PreviewOrderResponse)
def preview_order(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> PreviewOrderResponse:
    try:
        return order_service.preview_order(db, user)
    except GuardrailViolation as exc:
        raise _handle_violation(exc) from exc


@router.post("/orders/place", response_model=OrderResponse, status_code=201)
def place_order(
    req: PlaceOrderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderResponse:
    try:
        return order_service.place_order(
            db, user, req.confirmation_id, req.confirm_high_value, req.confirm_budget_overage
        )
    except GuardrailViolation as exc:
        raise _handle_violation(exc) from exc


@router.get("/orders", response_model=list[OrderResponse])
def list_orders(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[OrderResponse]:
    return order_service.list_orders(db, user)


@router.get("/orders/{order_id}", response_model=OrderResponse)
def track_order(order_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> OrderResponse:
    try:
        return order_service.track_order(db, user, order_id)
    except GuardrailViolation as exc:
        raise _handle_violation(exc) from exc


@router.post("/orders/{order_id}/cancel", response_model=OrderResponse)
def cancel_order(order_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> OrderResponse:
    try:
        return order_service.cancel_order(db, user, order_id)
    except GuardrailViolation as exc:
        raise _handle_violation(exc) from exc


@router.post("/orders/{order_id}/simulate-next", response_model=OrderResponse)
def simulate_next_status(
    order_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderResponse:
    try:
        return order_service.advance_order_status(db, user, order_id)
    except GuardrailViolation as exc:
        raise _handle_violation(exc) from exc
