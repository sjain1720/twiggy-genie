from math import ceil, radians, sin, cos, asin, sqrt
from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from twiggy_genie.commerce_schemas import (
    AddCartItemInput,
    CartItemOutput,
    CartOutput,
    DishOutput,
    MenuOutput,
    RestaurantSummary,
)
from twiggy_genie.models import Cart, CartItem, Dish, OrderConfirmation, Restaurant, User, UserProfile

TRAVEL_SPEED_KMH = 20.0
EARTH_RADIUS_KM = 6371.0088


def diet_allows(profile: UserProfile, dish: Dish) -> bool:
    if profile.diet == "veg":
        return dish.veg_type == "veg"
    if profile.diet == "eggetarian":
        return dish.veg_type in {"veg", "egg"}
    if profile.diet == "jain":
        return dish.veg_type == "veg" and dish.jain_friendly
    return profile.diet == "nonveg"


def allergens_allow(profile: UserProfile, dish: Dish) -> bool:
    if not profile.allergens:
        return True
    if not dish.allergens:
        return False
    return not set(profile.allergens).intersection(dish.allergens)


def dish_is_eligible(profile: UserProfile, dish: Dish) -> bool:
    return diet_allows(profile, dish) and allergens_allow(profile, dish)


def city_origin(session: Session, city: str) -> tuple[float, float] | None:
    coordinates = session.execute(
        select(func.avg(Restaurant.lat), func.avg(Restaurant.lng)).where(func.lower(Restaurant.city) == city.lower())
    ).one()
    if coordinates[0] is None or coordinates[1] is None:
        return None
    return float(coordinates[0]), float(coordinates[1])


def distance_km(origin: tuple[float, float], destination: tuple[float, float]) -> float:
    lat1, lng1 = radians(origin[0]), radians(origin[1])
    lat2, lng2 = radians(destination[0]), radians(destination[1])
    dlat = lat2 - lat1
    dlng = lng2 - lng1
    haversine = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlng / 2) ** 2
    return 2 * EARTH_RADIUS_KM * asin(sqrt(min(1.0, haversine)))


def travel_minutes(origin: tuple[float, float] | None, destination: tuple[float, float]) -> int | None:
    if origin is None:
        return None
    return ceil(distance_km(origin, destination) / TRAVEL_SPEED_KMH * 60)


def _eligible_dishes(session: Session, restaurant_id: str, profile: UserProfile) -> list[Dish]:
    dishes = session.scalars(select(Dish).where(Dish.restaurant_id == restaurant_id).order_by(Dish.id)).all()
    return [dish for dish in dishes if dish_is_eligible(profile, dish)]


def _restaurant_summary(
    session: Session,
    restaurant: Restaurant,
    profile: UserProfile,
    eligible_dishes: list[Dish] | None = None,
) -> RestaurantSummary:
    origin = city_origin(session, profile.city)
    travel = travel_minutes(origin, (restaurant.lat, restaurant.lng))
    dishes = eligible_dishes if eligible_dishes is not None else _eligible_dishes(session, restaurant.id, profile)
    eta_values = [dish.prep_minutes + travel for dish in dishes] if travel is not None else []
    return RestaurantSummary(
        id=restaurant.id,
        name=restaurant.name,
        city=restaurant.city,
        cuisine=restaurant.cuisine,
        rating=restaurant.rating,
        is_open=restaurant.is_open,
        price_band=restaurant.price_band,
        eta_minutes=min(eta_values) if eta_values else None,
    )


def search_restaurants(
    session: Session,
    user: User,
    *,
    city: str | None = None,
    cuisine: str | None = None,
    vegetarian: bool | None = None,
    price_band: int | None = None,
    min_rating: float | None = None,
) -> list[RestaurantSummary]:
    profile = user.profile
    if profile is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User profile is unavailable")
    statement = select(Restaurant).where(func.lower(Restaurant.city) == (city or profile.city).strip().lower())
    if cuisine:
        statement = statement.where(func.lower(Restaurant.cuisine) == cuisine.strip().lower())
    if price_band is not None:
        statement = statement.where(Restaurant.price_band == price_band)
    if min_rating is not None:
        statement = statement.where(Restaurant.rating >= min_rating)

    restaurants = session.scalars(statement.order_by(Restaurant.id)).all()
    results: list[RestaurantSummary] = []
    for restaurant in restaurants:
        menu_types = set(
            session.scalars(select(Dish.veg_type).where(Dish.restaurant_id == restaurant.id)).all()
        )
        if vegetarian is True and "veg" not in menu_types:
            continue
        if vegetarian is False and not menu_types.intersection({"egg", "nonveg"}):
            continue
        dishes = _eligible_dishes(session, restaurant.id, profile)
        results.append(_restaurant_summary(session, restaurant, profile, dishes))
    return results


def get_menu(session: Session, user: User, restaurant_id: str) -> MenuOutput:
    profile = user.profile
    if profile is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User profile is unavailable")
    restaurant = session.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found")
    summary = _restaurant_summary(session, restaurant, profile)
    travel = travel_minutes(city_origin(session, profile.city), (restaurant.lat, restaurant.lng))
    dishes = _eligible_dishes(session, restaurant.id, profile)
    output: list[DishOutput] = []
    for dish in dishes:
        output.append(
            DishOutput(
                id=dish.id,
                restaurant_id=dish.restaurant_id,
                name=dish.name,
                veg_type=dish.veg_type,
                jain_friendly=dish.jain_friendly,
                spice_level=dish.spice_level,
                allergens=dish.allergens,
                price=dish.price,
                prep_minutes=dish.prep_minutes,
                rating=dish.rating,
                eta_minutes=dish.prep_minutes + travel if travel is not None else None,
            )
        )
    return MenuOutput(restaurant=summary, dishes=output)


def _get_user_cart(session: Session, user_id: UUID, *, lock: bool = False) -> Cart:
    statement = select(Cart).where(Cart.user_id == user_id)
    if lock:
        statement = statement.with_for_update()
    cart = session.scalar(statement)
    if cart is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User cart is unavailable")
    return cart


def _cart_output(session: Session, user: User, cart: Cart) -> CartOutput:
    profile = user.profile
    if profile is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User profile is unavailable")
    rows = session.execute(
        select(CartItem, Dish)
        .join(Dish, Dish.id == CartItem.dish_id)
        .where(CartItem.cart_id == cart.id)
        .order_by(CartItem.dish_id)
    ).all()
    items = [
        CartItemOutput(
            dish_id=dish.id,
            restaurant_id=dish.restaurant_id,
            name=dish.name,
            quantity=item.quantity,
            unit_price=dish.price,
            line_total=dish.price * item.quantity,
        )
        for item, dish in rows
    ]
    subtotal = sum(item.line_total for item in items)
    return CartOutput(items=items, subtotal=subtotal, budget=profile.default_budget, version=cart.version)


def view_cart(session: Session, user: User) -> CartOutput:
    cart = _get_user_cart(session, user.id)
    return _cart_output(session, user, cart)


def _invalidate_confirmations(session: Session, cart: Cart) -> None:
    session.execute(
        update(OrderConfirmation)
        .where(OrderConfirmation.cart_id == cart.id, OrderConfirmation.consumed_at.is_(None))
        .values(consumed_at=datetime.now(timezone.utc))
    )


def add_to_cart(session: Session, user: User, payload: AddCartItemInput) -> CartOutput:
    profile = user.profile
    if profile is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User profile is unavailable")
    cart = _get_user_cart(session, user.id, lock=True)
    dish = session.get(Dish, payload.dish_id)
    if dish is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dish not found")
    restaurant = session.get(Restaurant, dish.restaurant_id)
    if restaurant is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Dish restaurant is unavailable")
    if not restaurant.is_open:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Restaurant is closed")
    if not dish_is_eligible(profile, dish):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Dish does not meet the profile diet/allergen constraints")

    existing = session.get(CartItem, (cart.id, dish.id))
    new_quantity = payload.quantity + (existing.quantity if existing else 0)
    subtotal = sum(
        item.quantity * item_dish.price
        for item, item_dish in session.execute(
            select(CartItem, Dish).join(Dish, Dish.id == CartItem.dish_id).where(CartItem.cart_id == cart.id)
        ).all()
    )
    new_subtotal = subtotal + (payload.quantity * dish.price)
    if new_subtotal > profile.default_budget:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cart subtotal would exceed the profile budget")

    if existing is None:
        session.add(CartItem(cart_id=cart.id, dish_id=dish.id, quantity=new_quantity))
    else:
        existing.quantity = new_quantity
    cart.version += 1
    _invalidate_confirmations(session, cart)
    session.commit()
    session.refresh(cart)
    return _cart_output(session, user, cart)


def remove_from_cart(session: Session, user: User, dish_id: str) -> CartOutput:
    cart = _get_user_cart(session, user.id, lock=True)
    item = session.get(CartItem, (cart.id, dish_id))
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")
    session.delete(item)
    cart.version += 1
    _invalidate_confirmations(session, cart)
    session.commit()
    session.refresh(cart)
    return _cart_output(session, user, cart)
