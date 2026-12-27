import asyncio
from collections.abc import Iterator
from datetime import datetime, timezone, timedelta
import hashlib
from typing import Any
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from twiggy_genie.database import get_session
from twiggy_genie.main import app
from twiggy_genie.models import (
    Base,
    Cart,
    CartItem,
    ApiToken,
    Dish,
    Order,
    OrderConfirmation,
    OrderItem,
    Restaurant,
    User,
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


def test_low_value_preview_places_single_use_order_and_clears_cart(commerce: CommerceHarness) -> None:
    token = commerce.user_token(budget=500)
    assert commerce.request("POST", "/api/cart/items", token=token, payload={"dish_id": "D0001", "quantity": 1}).status_code == 200
    preview = commerce.request("POST", "/api/orders/preview", token=token)
    assert preview.status_code == 200
    preview_body = preview.json()
    assert preview_body["subtotal"] == 100
    assert preview_body["confirmation_id"]
    assert preview_body["high_value_confirmation_id"] is None

    placed = commerce.request("POST", "/api/orders", token=token, payload={"confirmation_id": preview_body["confirmation_id"]})
    assert placed.status_code == 200
    assert placed.json()["status"] == "PLACED"
    assert placed.json()["subtotal"] == 100
    assert placed.json()["items"][0]["dish_id"] == "D0001"
    assert commerce.request("GET", "/api/cart", token=token).json()["items"] == []

    replay = commerce.request("POST", "/api/orders", token=token, payload={"confirmation_id": preview_body["confirmation_id"]})
    assert replay.status_code == 409


def test_high_value_requires_second_backend_confirmation(commerce: CommerceHarness) -> None:
    token = commerce.user_token(diet="nonveg", budget=5000)
    added = commerce.request("POST", "/api/cart/items", token=token, payload={"dish_id": "D0004", "quantity": 11})
    assert added.status_code == 200
    assert added.json()["subtotal"] == 2200

    first_response = commerce.request(
        "POST", "/api/orders/preview", token=token, payload={"max_total": 3000}
    )
    assert first_response.status_code == 200
    first = first_response.json()
    assert first["requires_additional_confirmation"] is True
    assert first["confirmation_id"] is None
    assert first["max_total"] == 3000
    challenge_id = first["high_value_confirmation_id"]
    assert challenge_id
    assert commerce.request("POST", "/api/orders", token=token, payload={"confirmation_id": challenge_id}).status_code == 409

    second = commerce.request(
        "POST", "/api/orders/preview", token=token,
        payload={"high_value_confirmation_id": challenge_id},
    )
    assert second.status_code == 200
    confirmation_id = second.json()["confirmation_id"]
    assert confirmation_id
    assert second.json()["max_total"] == 3000
    assert second.json()["high_value_confirmation_id"] is None

    replay_challenge = commerce.request(
        "POST", "/api/orders/preview", token=token,
        payload={"high_value_confirmation_id": challenge_id},
    )
    assert replay_challenge.status_code == 409
    placed = commerce.request("POST", "/api/orders", token=token, payload={"confirmation_id": confirmation_id})
    assert placed.status_code == 200
    assert placed.json()["subtotal"] == 2200


def test_high_value_challenge_expiry_is_enforced(commerce: CommerceHarness) -> None:
    token = commerce.user_token(diet="nonveg", budget=5000)
    commerce.request("POST", "/api/cart/items", token=token, payload={"dish_id": "D0004", "quantity": 11})
    challenge_id = commerce.request("POST", "/api/orders/preview", token=token).json()["high_value_confirmation_id"]
    challenge_hash = hashlib.sha256(challenge_id.encode()).hexdigest()
    with commerce.factory.begin() as session:
        challenge = session.get(OrderConfirmation, challenge_hash)
        assert challenge is not None
        challenge.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    response = commerce.request(
        "POST",
        "/api/orders/preview",
        token=token,
        payload={"high_value_confirmation_id": challenge_id},
    )
    assert response.status_code == 409


def test_confirmation_is_user_bound_and_expires(commerce: CommerceHarness) -> None:
    owner_token = commerce.user_token()
    other_token = commerce.user_token(city="Delhi")
    commerce.request("POST", "/api/cart/items", token=owner_token, payload={"dish_id": "D0001", "quantity": 1})
    confirmation_id = commerce.request("POST", "/api/orders/preview", token=owner_token).json()["confirmation_id"]

    wrong_user = commerce.request("POST", "/api/orders", token=other_token, payload={"confirmation_id": confirmation_id})
    assert wrong_user.status_code == 409
    token_hash = hashlib.sha256(confirmation_id.encode()).hexdigest()
    with commerce.factory.begin() as session:
        confirmation = session.get(OrderConfirmation, token_hash)
        assert confirmation is not None
        confirmation.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    expired = commerce.request("POST", "/api/orders", token=owner_token, payload={"confirmation_id": confirmation_id})
    assert expired.status_code == 409


def test_cart_change_makes_prior_preview_unusable(commerce: CommerceHarness) -> None:
    token = commerce.user_token()
    commerce.request("POST", "/api/cart/items", token=token, payload={"dish_id": "D0001", "quantity": 1})
    confirmation_id = commerce.request("POST", "/api/orders/preview", token=token).json()["confirmation_id"]
    commerce.request("POST", "/api/cart/items", token=token, payload={"dish_id": "D0001", "quantity": 1})
    assert commerce.request("POST", "/api/orders", token=token, payload={"confirmation_id": confirmation_id}).status_code == 409


def test_preview_rechecks_closed_restaurants(commerce: CommerceHarness) -> None:
    token = commerce.user_token()
    with commerce.factory.begin() as session:
        user_id = session.scalar(select(User.id))
        cart = session.scalar(select(Cart).where(Cart.user_id == user_id))
        assert cart is not None
        cart.version += 1
        session.add(CartItem(cart_id=cart.id, dish_id="D0006", quantity=1))
    assert commerce.request("POST", "/api/orders/preview", token=token).status_code == 409


def test_order_progress_is_derived_from_persisted_placed_at(commerce: CommerceHarness) -> None:
    token = commerce.user_token()
    with commerce.factory.begin() as session:
        user_id = session.scalar(select(User.id))
        assert user_id is not None
        order = Order(user_id=user_id, status="PLACED", subtotal=100, placed_at=datetime.now(timezone.utc) - timedelta(seconds=130))
        session.add(order)
        session.flush()
        order_id = str(order.id)
        session.add(OrderItem(order_id=order.id, dish_id="D0001", restaurant_id="R001", dish_name="Veg Plain", unit_price=100, quantity=1))
    tracked = commerce.request("GET", f"/api/orders/{order_id}", token=token)
    assert tracked.status_code == 200
    assert tracked.json()["status"] == "PREPARING"
    with commerce.factory() as session:
        persisted = session.get(Order, UUID(order_id))
        assert persisted is not None
        assert persisted.status == "PREPARING"


def test_cancel_only_succeeds_before_first_simulator_transition(commerce: CommerceHarness) -> None:
    token = commerce.user_token()
    with commerce.factory.begin() as session:
        user_id = session.scalar(select(User.id))
        assert user_id is not None
        placed = Order(user_id=user_id, status="PLACED", subtotal=100, placed_at=datetime.now(timezone.utc))
        too_late = Order(user_id=user_id, status="PLACED", subtotal=100, placed_at=datetime.now(timezone.utc) - timedelta(seconds=61))
        session.add_all([placed, too_late])
        session.flush()
        placed_id, too_late_id = str(placed.id), str(too_late.id)

    cancelled = commerce.request("POST", f"/api/orders/{placed_id}/cancel", token=token)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"
    rejected = commerce.request("POST", f"/api/orders/{too_late_id}/cancel", token=token)
    assert rejected.status_code == 409
    with commerce.factory() as session:
        persisted = session.get(Order, UUID(too_late_id))
        assert persisted is not None
        assert persisted.status == "ACCEPTED"


def test_order_lookup_does_not_disclose_another_users_order(commerce: CommerceHarness) -> None:
    owner_token = commerce.user_token()
    other_token = commerce.user_token(city="Delhi")
    with commerce.factory.begin() as session:
        owner_hash = hashlib.sha256(owner_token.encode()).hexdigest()
        owner_id = session.scalar(select(ApiToken.user_id).where(ApiToken.token_hash == owner_hash))
        assert owner_id is not None
        order = Order(user_id=owner_id, status="PLACED", subtotal=100, placed_at=datetime.now(timezone.utc))
        session.add(order)
        session.flush()
        order_id = str(order.id)
    assert commerce.request("GET", f"/api/orders/{order_id}", token=other_token).status_code == 404
