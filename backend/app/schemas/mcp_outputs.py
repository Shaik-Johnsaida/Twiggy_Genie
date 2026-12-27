"""Typed Pydantic output schemas exposed by the 8 Twiggy MCP tools."""

from __future__ import annotations

from pydantic import BaseModel, Field

from backend.app.schemas.commerce import (
    CartView,
    DishSummary,
    OrderResponse,
    PreviewOrderResponse,
    RestaurantSummary,
)


class MCPError(BaseModel):
    code: str
    message: str


class SearchRestaurantsOutput(BaseModel):
    ok: bool
    restaurants: list[RestaurantSummary] = Field(default_factory=list)
    message: str | None = None
    alternatives: list[RestaurantSummary] = Field(default_factory=list)
    error: MCPError | None = None


class GetMenuOutput(BaseModel):
    ok: bool
    restaurant: RestaurantSummary | None = None
    dishes: list[DishSummary] = Field(default_factory=list)
    error: MCPError | None = None


class CartOutput(BaseModel):
    ok: bool
    cart: CartView | None = None
    error: MCPError | None = None


class PreviewOrderOutput(BaseModel):
    ok: bool
    preview: PreviewOrderResponse | None = None
    error: MCPError | None = None


class OrderOutput(BaseModel):
    ok: bool
    order: OrderResponse | None = None
    error: MCPError | None = None
