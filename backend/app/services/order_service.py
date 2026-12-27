"""Transactional order preview, placement, tracking, cancellation, and status simulator."""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.db.models import (
    Order,
    OrderConfirmation,
    OrderItem,
    OrderStatusHistory,
    User,
)
from backend.app.db.mongo import get_catalogue_repo
from backend.app.schemas.commerce import (
    CartItemView,
    OrderResponse,
    OrderStatusEvent,
    PreviewOrderResponse,
    SafetyCheck,
)
from backend.app.services.cart_service import get_or_create_cart, invalidate_active_confirmations
from backend.app.services.eta import estimate_eta_minutes
from backend.app.services.guardrails import (
    GuardrailViolation,
    evaluate_budget,
    validate_dish_for_user,
)

ORDER_LIFECYCLE = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
CANCELLABLE_STATES = {"PLACED", "ACCEPTED"}

# Automatic elapsed-time thresholds (seconds since order.created_at) for status progression.
AUTO_STATUS_SCHEDULE: list[tuple[int, str]] = [
    (30, "ACCEPTED"),
    (90, "PREPARING"),
    (180, "OUT_FOR_DELIVERY"),
    (300, "DELIVERED"),
]


def auto_advance_order_if_due(
    db: Session,
    order: Order,
    now: datetime | None = None,
) -> Order:
    """Automatically advance an active order through the lifecycle based on elapsed time."""
    if order.status in ("CANCELLED", "DELIVERED"):
        return order
    if order.status not in ORDER_LIFECYCLE:
        return order
    ref_now = _ensure_utc(now or datetime.now(timezone.utc))
    elapsed = (ref_now - _ensure_utc(order.created_at)).total_seconds()
    current_idx = ORDER_LIFECYCLE.index(order.status)

    target_idx = current_idx
    for threshold_sec, status_name in AUTO_STATUS_SCHEDULE:
        if elapsed >= threshold_sec:
            target_idx = max(target_idx, ORDER_LIFECYCLE.index(status_name))

    if target_idx <= current_idx:
        return order

    for step_idx in range(current_idx, target_idx):
        prev = ORDER_LIFECYCLE[step_idx]
        nxt = ORDER_LIFECYCLE[step_idx + 1]
        db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=prev,
                to_status=nxt,
                source="auto_simulator",
                note=f"Auto-advanced {prev} -> {nxt} based on elapsed time.",
            )
        )
    order.status = ORDER_LIFECYCLE[target_idx]
    db.commit()
    db.refresh(order)
    return order


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _snapshot_hash(restaurant_id: str, items: list[tuple[str, str, int]], total: Decimal) -> str:
    payload = {
        "restaurant_id": restaurant_id,
        "items": sorted(items, key=lambda x: x[0]),
        "total": f"{total:.2f}",
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def _validate_live_cart(db: Session, user: User):
    settings = get_settings()
    cart = get_or_create_cart(db, user)
    if not cart.items or not cart.restaurant_id:
        raise GuardrailViolation("EMPTY_CART", "Your cart is empty.")

    repo = get_catalogue_repo()
    restaurant = repo.get_restaurant(cart.restaurant_id)
    if restaurant is None:
        raise GuardrailViolation("RESTAURANT_NOT_FOUND", "Restaurant no longer exists.")

    subtotal = Decimal("0.00")
    snapshot_items: list[tuple[str, str, int]] = []
    item_views: list[CartItemView] = []
    checks: list[SafetyCheck] = []
    seen_checks: set[tuple[str, bool, str]] = set()
    max_prep = 0

    for ci in sorted(cart.items, key=lambda x: x.dish_id):
        dish = repo.get_dish(ci.dish_id)
        if dish is None:
            raise GuardrailViolation("DISH_NOT_FOUND", f"Dish '{ci.dish_id}' is no longer available.")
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

        price = Decimal(str(dish["price"]))
        line_total = price * ci.quantity
        subtotal += line_total
        snapshot_items.append((dish["id"], f"{price:.2f}", ci.quantity))
        max_prep = max(max_prep, int(dish.get("prep_minutes") or 15))
        item_views.append(
            CartItemView(
                dish_id=dish["id"],
                dish_name=dish["name"],
                unit_price=float(price),
                quantity=ci.quantity,
                line_total=float(line_total),
                veg_type=dish.get("veg_type") or dish.get("veg_type_raw"),
                jain_friendly=dish.get("jain_friendly"),
                allergens=dish.get("allergens"),
            )
        )

    delivery_fee = Decimal(str(settings.delivery_fee_rupees))
    total = subtotal + delivery_fee
    budget = Decimal(str(user.profile.default_budget))
    within, high_value, budget_chk = evaluate_budget(total, budget, settings.high_value_threshold_rupees)
    checks.append(budget_chk)

    loc = restaurant.get("location") or {}
    eta = estimate_eta_minutes(
        prep_minutes=max_prep,
        rest_lat=loc.get("lat", restaurant.get("lat")),
        rest_lng=loc.get("lng", restaurant.get("lng")),
        user_lat=user.profile.lat,
        user_lng=user.profile.lng,
        city=user.profile.city or restaurant.get("city"),
        avg_speed_kmh=settings.avg_speed_kmh,
    )
    snap = _snapshot_hash(restaurant["id"], snapshot_items, total)
    return cart, restaurant, item_views, subtotal, delivery_fee, total, budget, within, high_value, eta, checks, snap


def preview_order(db: Session, user: User) -> PreviewOrderResponse:
    settings = get_settings()
    cart, restaurant, items, subtotal, fee, total, budget, within, high_value, eta, checks, snap = (
        _validate_live_cart(db, user)
    )
    invalidate_active_confirmations(db, user.id)
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=settings.confirmation_ttl_minutes)
    conf_id = f"cfm_{secrets.token_urlsafe(24)}"

    record = OrderConfirmation(
        confirmation_id=conf_id,
        user_id=user.id,
        cart_id=cart.id,
        restaurant_id=restaurant["id"],
        cart_snapshot_hash=snap,
        total_amount=total,
        requires_budget_confirm=not within,
        requires_high_value_confirm=high_value,
        expires_at=expires_at,
    )
    db.add(record)
    db.commit()

    return PreviewOrderResponse(
        confirmation_id=conf_id,
        restaurant_id=restaurant["id"],
        restaurant_name=restaurant["name"],
        items=items,
        delivery_address=user.profile.address or f"{user.profile.city}",
        delivery_city=user.profile.city,
        subtotal=float(subtotal),
        delivery_fee=float(fee),
        total_amount=float(total),
        budget=float(budget),
        within_budget=within,
        requires_budget_confirm=not within,
        requires_high_value_confirm=high_value,
        eta_minutes=eta,
        expires_at=expires_at.isoformat(),
        safety_checks=checks,
    )


def get_latest_active_confirmation(db: Session, user_id: str) -> OrderConfirmation | None:
    """Return the user's newest unused, un-invalidated, unexpired confirmation record."""
    now = datetime.now(timezone.utc)
    candidates = (
        db.query(OrderConfirmation)
        .filter(
            OrderConfirmation.user_id == user_id,
            OrderConfirmation.used_at.is_(None),
            OrderConfirmation.invalidated_at.is_(None),
        )
        .order_by(OrderConfirmation.created_at.desc())
        .all()
    )
    for conf in candidates:
        if _ensure_utc(conf.expires_at) > now:
            return conf
    return None


def place_order(
    db: Session,
    user: User,
    confirmation_id: str,
    confirm_high_value: bool = False,
    confirm_budget_overage: bool = False,
) -> OrderResponse:
    conf = (
        db.query(OrderConfirmation)
        .filter(OrderConfirmation.confirmation_id == confirmation_id)
        .first()
    )
    if conf is None or conf.user_id != user.id:
        raise GuardrailViolation("INVALID_CONFIRMATION", "Confirmation ID is invalid or does not belong to you.")
    if conf.used_at is not None:
        raise GuardrailViolation("CONFIRMATION_ALREADY_USED", "This confirmation ID has already been used.")
    if conf.invalidated_at is not None:
        raise GuardrailViolation("CONFIRMATION_INVALIDATED", "Cart changed after preview. Please run preview_order again.")
    now = datetime.now(timezone.utc)
    if _ensure_utc(conf.expires_at) <= now:
        raise GuardrailViolation("CONFIRMATION_EXPIRED", "Confirmation ID has expired. Please run preview_order again.")

    cart, restaurant, items, subtotal, fee, total, budget, within, high_value, eta, _checks, snap = (
        _validate_live_cart(db, user)
    )
    if snap != conf.cart_snapshot_hash or conf.restaurant_id != restaurant["id"]:
        conf.invalidated_at = now
        db.commit()
        raise GuardrailViolation(
            "CART_CHANGED",
            "Cart contents or prices changed since preview. Please run preview_order again.",
        )

    if not within and not confirm_budget_overage:
        raise GuardrailViolation(
            "BUDGET_CONFIRMATION_REQUIRED",
            f"Order total ₹{total:.2f} exceeds your budget ₹{budget:.2f}. Explicit approval (confirm_budget_overage=true) is required.",
        )

    if high_value and not confirm_high_value:
        raise GuardrailViolation(
            "HIGH_VALUE_CONFIRMATION_REQUIRED",
            f"Order total ₹{total:.2f} exceeds ₹2,000. Explicit second confirmation (confirm_high_value=true) is required.",
        )

    # Atomic state transition: mark confirmation used, create order, clear cart.
    conf.used_at = now
    order = Order(
        user_id=user.id,
        restaurant_id=restaurant["id"],
        restaurant_name=restaurant["name"],
        confirmation_id=conf.confirmation_id,
        status="PLACED",
        subtotal=subtotal,
        delivery_fee=fee,
        total_amount=total,
        delivery_address=user.profile.address or user.profile.city,
        delivery_city=user.profile.city,
        eta_minutes=eta,
    )
    db.add(order)
    db.flush()

    for it in items:
        db.add(
            OrderItem(
                order_id=order.id,
                dish_id=it.dish_id,
                dish_name=it.dish_name,
                unit_price=Decimal(str(it.unit_price)),
                quantity=it.quantity,
            )
        )
    db.add(
        OrderStatusHistory(
            order_id=order.id,
            from_status=None,
            to_status="PLACED",
            source="checkout",
            note="Order placed after validated confirmation.",
        )
    )

    for ci in list(cart.items):
        db.delete(ci)
    cart.restaurant_id = None
    db.commit()
    db.refresh(order)
    return _to_order_response(order)


def _get_user_order(db: Session, user: User, order_id: str) -> Order:
    order = db.query(Order).filter(Order.id == order_id, Order.user_id == user.id).first()
    if order is None:
        raise GuardrailViolation("ORDER_NOT_FOUND", f"Order '{order_id}' not found.")
    return order


def track_order(db: Session, user: User, order_id: str) -> OrderResponse:
    order = _get_user_order(db, user, order_id)
    order = auto_advance_order_if_due(db, order)
    return _to_order_response(order)


def list_orders(db: Session, user: User) -> list[OrderResponse]:
    orders = (
        db.query(Order)
        .filter(Order.user_id == user.id)
        .order_by(Order.created_at.desc())
        .all()
    )
    return [_to_order_response(auto_advance_order_if_due(db, o)) for o in orders]


def cancel_order(db: Session, user: User, order_id: str) -> OrderResponse:
    order = _get_user_order(db, user, order_id)
    order = auto_advance_order_if_due(db, order)
    if order.status == "CANCELLED":
        raise GuardrailViolation("ALREADY_CANCELLED", "Order is already cancelled.")
    if order.status not in CANCELLABLE_STATES:
        raise GuardrailViolation(
            "CANNOT_CANCEL",
            f"Order cannot be cancelled while in status '{order.status}'.",
        )
    prev = order.status
    order.status = "CANCELLED"
    db.add(
        OrderStatusHistory(
            order_id=order.id,
            from_status=prev,
            to_status="CANCELLED",
            source="user",
            note="Cancelled by user.",
        )
    )
    db.commit()
    db.refresh(order)
    return _to_order_response(order)


def advance_order_status(db: Session, user: User, order_id: str) -> OrderResponse:
    """Order-status simulator: advances real order records through the lifecycle."""
    order = _get_user_order(db, user, order_id)
    if order.status == "CANCELLED":
        raise GuardrailViolation("ORDER_CANCELLED", "Cancelled orders cannot advance.")
    idx = ORDER_LIFECYCLE.index(order.status)
    if idx >= len(ORDER_LIFECYCLE) - 1:
        raise GuardrailViolation("ALREADY_DELIVERED", "Order is already DELIVERED.")
    prev = order.status
    nxt = ORDER_LIFECYCLE[idx + 1]
    order.status = nxt
    db.add(
        OrderStatusHistory(
            order_id=order.id,
            from_status=prev,
            to_status=nxt,
            source="simulator",
            note=f"Simulated transition {prev} -> {nxt}.",
        )
    )
    db.commit()
    db.refresh(order)
    return _to_order_response(order)


def _to_order_response(order: Order) -> OrderResponse:
    return OrderResponse(
        id=order.id,
        restaurant_id=order.restaurant_id,
        restaurant_name=order.restaurant_name,
        status=order.status,
        items=[
            CartItemView(
                dish_id=it.dish_id,
                dish_name=it.dish_name,
                unit_price=float(it.unit_price),
                quantity=it.quantity,
                line_total=float(Decimal(str(it.unit_price)) * it.quantity),
            )
            for it in order.items
        ],
        subtotal=float(order.subtotal),
        delivery_fee=float(order.delivery_fee),
        total_amount=float(order.total_amount),
        delivery_address=order.delivery_address,
        delivery_city=order.delivery_city,
        eta_minutes=order.eta_minutes,
        created_at=_ensure_utc(order.created_at).isoformat(),
        history=[
            OrderStatusEvent(
                from_status=h.from_status,
                to_status=h.to_status,
                source=h.source,
                note=h.note,
                changed_at=_ensure_utc(h.changed_at).isoformat(),
            )
            for h in order.history
        ],
    )
