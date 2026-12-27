import asyncio
from collections.abc import Iterator
from datetime import datetime, timezone, timedelta
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from twiggy_genie.database import get_session
from twiggy_genie.main import app
from twiggy_genie.models import (
    Base,
    Cart,
    Dish,
    OrderConfirmation,
    Restaurant,
)


class CommerceHarness:
    def __init__(self):
        self.engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.factory = sessionmaker(bind=self.engine, expire_on_commit=False)

        def override_session() -> Iterator[Session]:
            with self.factory() as session:
                yield session

        app.dependency_overrides[get_session] = override_session
        self._load_catalogue()
        self.transport = ASGITransport(app=app)

    def close(self) -> None:
        app.dependency_overrides.pop(get_session, None)
        self.engine.dispose()

    def _load_catalogue(self) -> None:
        restaurants = [
            Restaurant(
                id="R001", name="Open Pune", city="Pune", cuisine="Test", description="Fixture",
                lat=18.5204, lng=73.8567, rating=4.8, open_hours="", is_open=True, price_band=2,
            ),
            Restaurant(
                id="R002", name="Closed Pune", city="Pune", cuisine="Test", description="Fixture",
                lat=18.5304, lng=73.8667, rating=4.5, open_hours="", is_open=False, price_band=2,
            ),
            Restaurant(
                id="R003", name="Open Delhi", city="Delhi", cuisine="Other", description="Fixture",
                lat=28.6139, lng=77.2090, rating=4.1, open_hours="", is_open=True, price_band=3,
            ),
        ]
        dishes = [
            Dish(id="D0001", restaurant_id="R001", name="Veg Plain", veg_type="veg", jain_friendly=True, spice_level=0, allergens=["dairy"], price=100, prep_minutes=10, rating=4.5),
            Dish(id="D0002", restaurant_id="R001", name="Veg Peanut", veg_type="veg", jain_friendly=True, spice_level=1, allergens=["peanut"], price=120, prep_minutes=12, rating=4.1),
            Dish(id="D0003", restaurant_id="R001", name="Egg Dish", veg_type="egg", jain_friendly=False, spice_level=2, allergens=["egg"], price=150, prep_minutes=15, rating=4.2),
            Dish(id="D0004", restaurant_id="R001", name="Meat Dish", veg_type="nonveg", jain_friendly=False, spice_level=3, allergens=[], price=200, prep_minutes=18, rating=4.3),
            Dish(id="D0005", restaurant_id="R001", name="Unknown Tags", veg_type="veg", jain_friendly=True, spice_level=0, allergens=[], price=90, prep_minutes=9, rating=4.0),
            Dish(id="D0006", restaurant_id="R002", name="Closed Dish", veg_type="veg", jain_friendly=True, spice_level=0, allergens=[], price=100, prep_minutes=10, rating=4.0),
        ]
        with self.factory.begin() as session:
            session.add_all(restaurants + dishes)

    def request(
        self,
        method: str,
        path: str,
        *,
        payload: dict[str, Any] | None = None,
        token: str | None = None,
    ) -> Response:
        headers = {"Authorization": f"Bearer {token}"} if token else {}

        async def send() -> Response:
            async with AsyncClient(transport=self.transport, base_url="http://test") as client:
                return await client.request(method, path, json=payload, headers=headers)

        return asyncio.run(send())

    def user_token(self, *, diet: str = "veg", allergens: list[str] | None = None, city: str = "Pune", budget: int = 500) -> str:
        response = self.request(
            "POST",
            "/api/eval/token",
            payload={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget},
        )
        assert response.status_code == 200, response.text
        return response.json()["token"]


@pytest.fixture
def commerce() -> Iterator[CommerceHarness]:
    harness = CommerceHarness()
    try:
        yield harness
    finally:
        harness.close()


def test_restaurant_filters_and_city_level_eta(commerce: CommerceHarness) -> None:
    token = commerce.user_token()
    response = commerce.request(
        "GET",
        "/api/restaurants?city=Pune&cuisine=Test&vegetarian=true&price_band=2&min_rating=4.5",
        token=token,
    )
    assert response.status_code == 200
    rows = response.json()
    assert [row["id"] for row in rows] == ["R001", "R002"]
    assert all(row["eta_minutes"] is not None for row in rows)
    assert rows[0]["is_open"] is True
    assert rows[1]["is_open"] is False

    nonvegetarian = commerce.request("GET", "/api/restaurants?city=Pune&vegetarian=false", token=token)
    assert [row["id"] for row in nonvegetarian.json()] == ["R001"]


def test_menu_applies_eggetarian_and_allergen_rules(commerce: CommerceHarness) -> None:
    token = commerce.user_token(diet="eggetarian", allergens=["peanut"])
    response = commerce.request("GET", "/api/restaurants/R001/menu", token=token)
    assert response.status_code == 200
    assert {dish["id"] for dish in response.json()["dishes"]} == {"D0001", "D0003"}


def test_jain_menu_uses_only_explicit_dataset_flag(commerce: CommerceHarness) -> None:
    token = commerce.user_token(diet="jain")
    response = commerce.request("GET", "/api/restaurants/R001/menu", token=token)
    assert response.status_code == 200
    assert {dish["id"] for dish in response.json()["dishes"]} == {"D0001", "D0002", "D0005"}


def test_menu_remains_available_when_city_eta_origin_is_unavailable(commerce: CommerceHarness) -> None:
    token = commerce.user_token(city="No Dataset City")
    response = commerce.request("GET", "/api/restaurants/R001/menu", token=token)
    assert response.status_code == 200
    assert response.json()["restaurant"]["eta_minutes"] is None
    assert len(response.json()["dishes"]) == 3


def test_cart_add_enforces_diet_allergen_budget_and_version(commerce: CommerceHarness) -> None:
    token = commerce.user_token(allergens=["peanut"], budget=250)
    first = commerce.request("POST", "/api/cart/items", token=token, payload={"dish_id": "D0001", "quantity": 2})
    assert first.status_code == 200
    assert first.json()["subtotal"] == 200
    assert first.json()["version"] == 1

    increased = commerce.request("POST", "/api/cart/items", token=token, payload={"dish_id": "D0001", "quantity": 1})
    assert increased.status_code == 409
    assert commerce.request("POST", "/api/cart/items", token=token, payload={"dish_id": "D0002", "quantity": 1}).status_code == 409
    assert commerce.request("POST", "/api/cart/items", token=token, payload={"dish_id": "D0003", "quantity": 1}).status_code == 409
    cart = commerce.request("GET", "/api/cart", token=token).json()
    assert cart["subtotal"] == 200
    assert cart["version"] == 1


def test_closed_restaurant_dish_cannot_be_added(commerce: CommerceHarness) -> None:
    token = commerce.user_token()
    response = commerce.request("POST", "/api/cart/items", token=token, payload={"dish_id": "D0006", "quantity": 1})
    assert response.status_code == 409
    assert commerce.request("GET", "/api/cart", token=token).json()["items"] == []


def test_carts_are_isolated_between_users(commerce: CommerceHarness) -> None:
    first_token = commerce.user_token(city="Pune")
    second_token = commerce.user_token(city="Delhi")
    assert commerce.request("POST", "/api/cart/items", token=first_token, payload={"dish_id": "D0001", "quantity": 1}).status_code == 200

    second_cart = commerce.request("GET", "/api/cart", token=second_token)
    assert second_cart.status_code == 200
    assert second_cart.json()["items"] == []
    assert second_cart.json()["subtotal"] == 0
    assert commerce.request("DELETE", "/api/cart/items/D0001", token=second_token).status_code == 404


def test_cart_mutation_invalidates_existing_confirmation(commerce: CommerceHarness) -> None:
    token = commerce.user_token()
    user_id = None
    with commerce.factory() as session:
        from sqlalchemy import select
        from twiggy_genie.models import User

        user_id = session.scalar(select(User.id))
        cart = session.scalar(select(Cart).where(Cart.user_id == user_id))
        assert cart is not None
        confirmation_hash = "a" * 64
        session.add(
            OrderConfirmation(
                token_hash=confirmation_hash,
                user_id=user_id,
                cart_id=cart.id,
                cart_version=cart.version,
                snapshot_hash="b" * 64,
                subtotal=0,
                stage="placeable",
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
            )
        )
        session.commit()

    assert commerce.request("POST", "/api/cart/items", token=token, payload={"dish_id": "D0001", "quantity": 1}).status_code == 200
    with commerce.factory() as session:
        confirmation = session.get(OrderConfirmation, "a" * 64)
        assert confirmation is not None
        assert confirmation.consumed_at is not None


def test_remove_cart_item_updates_subtotal_and_version(commerce: CommerceHarness) -> None:
    token = commerce.user_token()
    commerce.request("POST", "/api/cart/items", token=token, payload={"dish_id": "D0001", "quantity": 1})
    response = commerce.request("DELETE", "/api/cart/items/D0001", token=token)
    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["subtotal"] == 0
    assert response.json()["version"] == 2
