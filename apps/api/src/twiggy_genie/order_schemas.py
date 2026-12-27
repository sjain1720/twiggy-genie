from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

OrderStatus = Literal["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED", "CANCELLED"]


class PreviewOrderInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_total: int | None = Field(default=None, gt=0)
    high_value_confirmation_id: str | None = Field(default=None, min_length=20, max_length=128)


class PreviewItem(BaseModel):
    dish_id: str
    restaurant_id: str
    name: str
    quantity: int
    unit_price: int
    line_total: int


class PreviewOrderOutput(BaseModel):
    items: list[PreviewItem]
    subtotal: int
    budget: int
    max_total: int
    requires_additional_confirmation: bool
    confirmation_id: str | None
    high_value_confirmation_id: str | None
    expires_at: datetime


class PlaceOrderInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmation_id: str = Field(min_length=20, max_length=128)


class OrderItemOutput(BaseModel):
    dish_id: str
    restaurant_id: str
    name: str
    quantity: int
    unit_price: int
    line_total: int


class OrderOutput(BaseModel):
    id: UUID
    status: OrderStatus
    subtotal: int
    placed_at: datetime
    items: list[OrderItemOutput]
