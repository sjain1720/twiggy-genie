from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from twiggy_genie.commerce_schemas import AddCartItemInput, CartOutput, MenuOutput, RestaurantSummary
from twiggy_genie.database import get_session
from twiggy_genie.models import User
from twiggy_genie.security import get_current_user
from twiggy_genie.services.commerce import add_to_cart, get_menu, remove_from_cart, search_restaurants, view_cart

router = APIRouter()


@router.get("/api/restaurants", response_model=list[RestaurantSummary])
def restaurant_search(
    city: str | None = Query(default=None, min_length=1, max_length=80),
    cuisine: str | None = Query(default=None, min_length=1, max_length=80),
    vegetarian: bool | None = None,
    price_band: int | None = Query(default=None, ge=1, le=4),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[RestaurantSummary]:
    return search_restaurants(
        session,
        user,
        city=city,
        cuisine=cuisine,
        vegetarian=vegetarian,
        price_band=price_band,
        min_rating=min_rating,
    )


@router.get("/api/restaurants/{restaurant_id}/menu", response_model=MenuOutput)
def restaurant_menu(
    restaurant_id: str,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> MenuOutput:
    return get_menu(session, user, restaurant_id)


@router.get("/api/cart", response_model=CartOutput)
def cart_view(
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> CartOutput:
    return view_cart(session, user)


@router.post("/api/cart/items", response_model=CartOutput)
def cart_add(
    payload: AddCartItemInput,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> CartOutput:
    return add_to_cart(session, user, payload)


@router.delete("/api/cart/items/{dish_id}", response_model=CartOutput)
def cart_remove(
    dish_id: str,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> CartOutput:
    return remove_from_cart(session, user, dish_id)
