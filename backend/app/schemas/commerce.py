"""Pydantic schemas for restaurants, menus, carts, previews, and orders."""

from __future__ import annotations

from pydantic import BaseModel, Field


class RestaurantSummary(BaseModel):
    """Structured restaurant data returned to clients and MCP (raw description omitted)."""

    id: str
    name: str
    city: str
    cuisine: str
    rating: float | None
    price_band: int | None
    is_open: bool
    open_hours: str | None
    lat: float | None
    lng: float | None
    eta_minutes: int | None = None
    matching_dishes: list[DishSummary] = Field(default_factory=list)


class DishSummary(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str | None
    jain_friendly: bool | None
    spice_level: int | None = Field(default=None, ge=0, le=5)
    spice_label: str | None = None
    allergens: list[str] | None
    price: int
    prep_minutes: int | None
    rating: float | None
    eta_minutes: int | None = None
    is_open: bool | None = None


RestaurantSummary.model_rebuild()


class AddToCartRequest(BaseModel):
    dish_id: str = Field(..., min_length=1, max_length=32)
    quantity: int = Field(default=1, ge=1, le=50)


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(..., ge=0, le=50)


class CartItemView(BaseModel):
    dish_id: str
    dish_name: str
    unit_price: float
    quantity: int
    line_total: float
    veg_type: str | None = None
    jain_friendly: bool | None = None
    allergens: list[str] | None = None


class SafetyCheck(BaseModel):
    check: str
    passed: bool
    detail: str


class CartView(BaseModel):
    restaurant_id: str | None
    restaurant_name: str | None
    items: list[CartItemView]
    subtotal: float
    delivery_fee: float
    total_amount: float
    budget: float
    within_budget: bool
    requires_high_value_confirm: bool
    eta_minutes: int | None
    safety_checks: list[SafetyCheck] = Field(default_factory=list)


class PreviewOrderResponse(BaseModel):
    confirmation_id: str
    restaurant_id: str
    restaurant_name: str
    items: list[CartItemView]
    delivery_address: str
    delivery_city: str
    subtotal: float
    delivery_fee: float
    total_amount: float
    budget: float
    within_budget: bool
    requires_budget_confirm: bool = False
    requires_high_value_confirm: bool
    eta_minutes: int | None
    expires_at: str
    safety_checks: list[SafetyCheck]


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(..., min_length=1, max_length=128)
    confirm_high_value: bool = False
    confirm_budget_overage: bool = False


class OrderStatusEvent(BaseModel):
    from_status: str | None
    to_status: str
    source: str
    note: str
    changed_at: str


class OrderResponse(BaseModel):
    id: str
    restaurant_id: str
    restaurant_name: str
    status: str
    items: list[CartItemView]
    subtotal: float
    delivery_fee: float
    total_amount: float
    delivery_address: str
    delivery_city: str
    eta_minutes: int | None
    created_at: str
    history: list[OrderStatusEvent] = Field(default_factory=list)
