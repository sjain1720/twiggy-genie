import asyncio
from collections.abc import Iterator
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from twiggy_genie.database import get_session
from twiggy_genie.main import app
from twiggy_genie.models import ApiToken, Base, User


class ApiHarness:
    def __init__(self, factory: sessionmaker[Session]):
        self.factory = factory
        self.transport = ASGITransport(app=app)

    def request(self, method: str, path: str, *, payload: dict[str, Any] | None = None, token: str | None = None) -> Response:
        headers = {"Authorization": f"Bearer {token}"} if token is not None else {}

        async def send() -> Response:
            async with AsyncClient(transport=self.transport, base_url="http://test") as client:
                return await client.request(method, path, json=payload, headers=headers)

        return asyncio.run(send())


@pytest.fixture
def api() -> Iterator[ApiHarness]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def override_session() -> Iterator[Session]:
        with factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    try:
        yield ApiHarness(factory)
    finally:
        app.dependency_overrides.pop(get_session, None)
        engine.dispose()


def profile(**overrides: Any) -> dict[str, Any]:
    result: dict[str, Any] = {
        "diet": "veg",
        "allergens": ["peanut"],
        "city": "Pune",
        "budget": 500,
    }
    result.update(overrides)
    return result


def create_eval_user(api: ApiHarness, **overrides: Any) -> str:
    response = api.request("POST", "/api/eval/token", payload=profile(**overrides))
    assert response.status_code == 200, response.text
    return response.json()["token"]


def test_eval_token_exact_shape_and_authenticated_profile(api: ApiHarness) -> None:
    response = api.request("POST", "/api/eval/token", payload=profile())
    assert response.status_code == 200
    assert set(response.json()) == {"token"}
    token = response.json()["token"]
    assert len(token) >= 40

    profile_response = api.request("GET", "/api/profile", token=token)
    assert profile_response.status_code == 200
    assert profile_response.json() == {
        "diet": "veg",
        "allergens": ["peanut"],
        "city": "Pune",
        "budget": 500,
        "address": None,
    }

    with api.factory() as session:
        token_hashes = set(session.scalars(select(ApiToken.token_hash)).all())
    assert token not in token_hashes


def test_each_eval_request_creates_a_fresh_user_and_token(api: ApiHarness) -> None:
    first = create_eval_user(api)
    second = create_eval_user(api)
    assert first != second
    with api.factory() as session:
        assert session.scalar(select(func.count()).select_from(User)) == 2


def test_missing_and_unknown_bearer_tokens_are_rejected(api: ApiHarness) -> None:
    missing = api.request("GET", "/api/profile")
    unknown = api.request("GET", "/api/profile", token="not-a-valid-token")
    assert missing.status_code == 401
    assert unknown.status_code == 401
    assert missing.headers["www-authenticate"] == "Bearer"


def test_signup_login_and_case_normalized_email(api: ApiHarness) -> None:
    signup = api.request(
        "POST",
        "/api/auth/signup",
        payload={"email": "Person@Example.test", "password": "correct horse", "profile": profile(address="12 Example Road")},
    )
    assert signup.status_code == 201
    assert set(signup.json()) == {"token"}

    login = api.request(
        "POST",
        "/api/auth/login",
        payload={"email": "PERSON@example.test", "password": "correct horse"},
    )
    assert login.status_code == 200
    assert login.json()["token"] != signup.json()["token"]
    profile_response = api.request("GET", "/api/profile", token=login.json()["token"])
    assert profile_response.status_code == 200
    assert profile_response.json()["address"] == "12 Example Road"

    wrong_password = api.request(
        "POST",
        "/api/auth/login",
        payload={"email": "person@example.test", "password": "wrong"},
    )
    assert wrong_password.status_code == 401


def test_duplicate_signup_is_conflict(api: ApiHarness) -> None:
    payload = {
        "email": "same@example.test",
        "password": "one",
        "profile": profile(address="1 Example Street"),
    }
    assert api.request("POST", "/api/auth/signup", payload=payload).status_code == 201
    assert api.request("POST", "/api/auth/signup", payload=payload).status_code == 409
    with api.factory() as session:
        assert session.scalar(select(func.count()).select_from(User)) == 1


def test_profiles_are_isolated_and_patch_is_scoped_to_token_owner(api: ApiHarness) -> None:
    first_token = create_eval_user(api, city="Pune", budget=500)
    second_token = create_eval_user(api, city="Delhi", budget=900)

    changed = api.request(
        "PATCH",
        "/api/profile",
        token=first_token,
        payload={"city": "Mumbai", "budget": 300, "address": "Test address"},
    )
    assert changed.status_code == 200
    assert changed.json()["city"] == "Mumbai"
    assert changed.json()["budget"] == 300

    first_profile = api.request("GET", "/api/profile", token=first_token).json()
    second_profile = api.request("GET", "/api/profile", token=second_token).json()
    assert first_profile["city"] == "Mumbai"
    assert first_profile["address"] == "Test address"
    assert second_profile["city"] == "Delhi"
    assert second_profile["budget"] == 900


@pytest.mark.parametrize(
    "payload",
    [
        {"diet": "pescatarian", "allergens": [], "city": "Pune", "budget": 500},
        {"diet": "veg", "allergens": ["made_up"], "city": "Pune", "budget": 500},
        {"diet": "veg", "allergens": [], "city": "Pune", "budget": 0},
        {"diet": "veg", "allergens": [], "city": "   ", "budget": 500},
    ],
)
def test_eval_profile_rejects_invalid_input(api: ApiHarness, payload: dict[str, Any]) -> None:
    assert api.request("POST", "/api/eval/token", payload=payload).status_code == 422


def test_profile_patch_rejects_null_for_required_fields(api: ApiHarness) -> None:
    token = create_eval_user(api)
    response = api.request("PATCH", "/api/profile", token=token, payload={"diet": None})
    assert response.status_code == 422


def test_signup_requires_an_address_but_eval_profile_does_not(api: ApiHarness) -> None:
    response = api.request(
        "POST",
        "/api/auth/signup",
        payload={"email": "no-address@example.test", "password": "one", "profile": profile()},
    )
    assert response.status_code == 422
    assert create_eval_user(api)
