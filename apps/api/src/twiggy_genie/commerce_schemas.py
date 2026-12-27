from pydantic import BaseModel, ConfigDict, Field


class RestaurantSummary(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    rating: float
    is_open: bool
    price_band: int
    eta_minutes: int | None


class DishOutput(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: int
    prep_minutes: int
    rating: float
    eta_minutes: int | None


class MenuOutput(BaseModel):
    restaurant: RestaurantSummary
    dishes: list[DishOutput]


class AddCartItemInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dish_id: str = Field(min_length=1, max_length=16)
    quantity: int = Field(gt=0)


class CartItemOutput(BaseModel):
    dish_id: str
    restaurant_id: str
    name: str
    quantity: int
    unit_price: int
    line_total: int


class CartOutput(BaseModel):
    items: list[CartItemOutput]
    subtotal: int
    budget: int
    version: int
