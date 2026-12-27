"""PostgreSQL-backed cart service (single source of truth for carts & pricing)."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.db.models import Cart, CartItem, OrderConfirmation, User
from backend.app.db.mongo import get_catalogue_repo
from backend.app.schemas.commerce import CartItemView, CartView, SafetyCheck
from backend.app.services.eta import estimate_eta_minutes
from backend.app.services.guardrails import (
    GuardrailViolation,
    evaluate_budget,
    validate_dish_for_user,
)


def get_or_create_cart(db: Session, user: User) -> Cart:
    cart = db.query(Cart).filter(Cart.user_id == user.id).first()
    if cart is None:
        cart = Cart(user_id=user.id)
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart


def invalidate_active_confirmations(db: Session, user_id: str) -> None:
    """Any cart mutation immediately invalidates prior unused confirmation IDs."""
    now = datetime.now(timezone.utc)
    active = (
        db.query(OrderConfirmation)
        .filter(
            OrderConfirmation.user_id == user_id,
            OrderConfirmation.used_at.is_(None),
            OrderConfirmation.invalidated_at.is_(None),
        )
        .all()
    )
    for conf in active:
        conf.invalidated_at = now


def add_item(db: Session, user: User, dish_id: str, quantity: int = 1) -> CartView:
    if quantity <= 0:
        raise GuardrailViolation("INVALID_QUANTITY", "Quantity must be at least 1.")

    repo = get_catalogue_repo()
    dish = repo.get_dish(dish_id)
    if dish is None:
        raise GuardrailViolation("DISH_NOT_FOUND", f"Dish '{dish_id}' not found.")
    restaurant = repo.get_restaurant(dish["restaurant_id"])
    if restaurant is None:
        raise GuardrailViolation("RESTAURANT_NOT_FOUND", f"Restaurant '{dish['restaurant_id']}' not found.")

    # Enforce authoritative safety checks before modifying the cart.
    validate_dish_for_user(
        dish=dish,
        restaurant=restaurant,
        user_diet=user.profile.diet,
        user_allergens=list(user.profile.allergens or []),
    )

    cart = get_or_create_cart(db, user)
    if cart.restaurant_id and cart.restaurant_id != restaurant["id"] and cart.items:
        raise GuardrailViolation(
            "DIFFERENT_RESTAURANT",
            f"Your cart has items from {cart.restaurant_id}. Clear the cart before ordering from {restaurant['id']}.",
        )

    cart.restaurant_id = restaurant["id"]
    item = next((i for i in cart.items if i.dish_id == dish["id"]), None)
    price = Decimal(str(dish["price"]))
    if item is None:
        item = CartItem(
            cart_id=cart.id,
            dish_id=dish["id"],
            dish_name=dish["name"],
            unit_price=price,
            quantity=quantity,
        )
        db.add(item)
    else:
        item.quantity += quantity
        item.unit_price = price

    invalidate_active_confirmations(db, user.id)
    db.commit()
    db.refresh(cart)
    return build_cart_view(db, user)


def update_item_quantity(db: Session, user: User, dish_id: str, quantity: int) -> CartView:
    cart = get_or_create_cart(db, user)
    item = next((i for i in cart.items if i.dish_id == dish_id), None)
    if item is None:
        raise GuardrailViolation("ITEM_NOT_IN_CART", f"Dish '{dish_id}' is not in your cart.")

    if quantity <= 0:
        db.delete(item)
        db.flush()
        if not cart.items:
            cart.restaurant_id = None
    else:
        item.quantity = quantity

    invalidate_active_confirmations(db, user.id)
    db.commit()
    return build_cart_view(db, user)


def clear_cart(db: Session, user: User) -> CartView:
    cart = get_or_create_cart(db, user)
    for item in list(cart.items):
        db.delete(item)
    cart.restaurant_id = None
    invalidate_active_confirmations(db, user.id)
    db.commit()
    return build_cart_view(db, user)


def build_cart_view(db: Session, user: User) -> CartView:
    settings = get_settings()
    cart = get_or_create_cart(db, user)
    budget = Decimal(str(user.profile.default_budget))

    if not cart.items:
        return CartView(
            restaurant_id=None,
            restaurant_name=None,
            items=[],
            subtotal=0.0,
            delivery_fee=0.0,
            total_amount=0.0,
            budget=float(budget),
            within_budget=True,
            requires_high_value_confirm=False,
            eta_minutes=None,
            safety_checks=[],
        )

    repo = get_catalogue_repo()
    restaurant = repo.get_restaurant(cart.restaurant_id) if cart.restaurant_id else None
    subtotal = Decimal("0.00")
    views: list[CartItemView] = []
    max_prep = 0
    checks: list[SafetyCheck] = []
    seen_checks: set[tuple[str, bool, str]] = set()

    for ci in sorted(cart.items, key=lambda x: x.dish_id):
        dish = repo.get_dish(ci.dish_id)
        unit_price = Decimal(str(dish["price"])) if dish else Decimal(str(ci.unit_price))
        line_total = unit_price * ci.quantity
        subtotal += line_total
        if dish and dish.get("prep_minutes"):
            max_prep = max(max_prep, int(dish["prep_minutes"]))

        if dish and restaurant:
            try:
                item_checks = validate_dish_for_user(
                    dish=dish,
                    restaurant=restaurant,
                    user_diet=user.profile.diet,
                    user_allergens=list(user.profile.allergens or []),
                )
                for chk in item_checks:
                    key = (chk.check, chk.passed, chk.detail)
                    if key not in seen_checks:
                        seen_checks.add(key)
                        checks.append(chk)
            except GuardrailViolation as exc:
                checks.append(SafetyCheck(check=exc.code.lower(), passed=False, detail=exc.message))

        views.append(
            CartItemView(
                dish_id=ci.dish_id,
                dish_name=dish["name"] if dish else ci.dish_name,
                unit_price=float(unit_price),
                quantity=ci.quantity,
                line_total=float(line_total),
                veg_type=(dish.get("veg_type") or dish.get("veg_type_raw")) if dish else None,
                jain_friendly=dish.get("jain_friendly") if dish else None,
                allergens=dish.get("allergens") if dish else None,
            )
        )

    delivery_fee = Decimal(str(settings.delivery_fee_rupees))
    total = subtotal + delivery_fee
    within, high_value, budget_chk = evaluate_budget(total, budget, settings.high_value_threshold_rupees)
    checks.append(budget_chk)

    eta = None
    if restaurant:
        loc = restaurant.get("location") or {}
        eta = estimate_eta_minutes(
            prep_minutes=max_prep or 15,
            rest_lat=loc.get("lat", restaurant.get("lat")),
            rest_lng=loc.get("lng", restaurant.get("lng")),
            user_lat=user.profile.lat,
            user_lng=user.profile.lng,
            city=user.profile.city or restaurant.get("city"),
            avg_speed_kmh=settings.avg_speed_kmh,
        )

    return CartView(
        restaurant_id=cart.restaurant_id,
        restaurant_name=restaurant["name"] if restaurant else None,
        items=views,
        subtotal=float(subtotal),
        delivery_fee=float(delivery_fee),
        total_amount=float(total),
        budget=float(budget),
        within_budget=within,
        requires_high_value_confirm=high_value,
        eta_minutes=eta,
        safety_checks=checks,
    )
