import asyncio
from collections.abc import Iterator
from typing import Any

import httpx2
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from twiggy_genie.database import get_session
from twiggy_genie.main import app
from twiggy_genie.mcp_server import server
from twiggy_genie.models import Base, Dish, Restaurant


class MCPHarness:
    def __init__(self, monkeypatch: pytest.MonkeyPatch):
        engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(engine)
        self.engine = engine
        self.factory = sessionmaker(bind=engine, expire_on_commit=False)

        def override_session() -> Iterator[Session]:
            with self.factory() as session:
                yield session

        app.dependency_overrides[get_session] = override_session
        monkeypatch.setattr("twiggy_genie.mcp_server.make_session_factory", lambda: self.factory)
        with self.factory.begin() as session:
            session.add(
                Restaurant(
                    id="R001", name="Test Kitchen", city="Pune", cuisine="Test", description="Fixture",
                    lat=18.52, lng=73.85, rating=4.8, open_hours="", is_open=True, price_band=2,
                )
            )
            session.add(
                Dish(
                    id="D0001", restaurant_id="R001", name="Veg Dish", veg_type="veg", jain_friendly=True,
                    spice_level=0, allergens=["dairy"], price=100, prep_minutes=10, rating=4.5,
                )
            )

    async def request(self, method: str, path: str, *, payload: dict[str, Any] | None = None, token: str | None = None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            return await client.request(method, path, json=payload, headers=headers)

    def close(self) -> None:
        app.dependency_overrides.pop(get_session, None)
        self.engine.dispose()


@pytest.fixture
def mcp_harness(monkeypatch: pytest.MonkeyPatch) -> Iterator[MCPHarness]:
    harness = MCPHarness(monkeypatch)
    try:
        yield harness
    finally:
        harness.close()


async def _exercise_mcp(harness: MCPHarness) -> tuple[list[str], dict[str, Any]]:
    token_response = await harness.request(
        "POST",
        "/api/eval/token",
        payload={"diet": "veg", "allergens": [], "city": "Pune", "budget": 500},
    )
    token = token_response.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    transport = httpx2.ASGITransport(app=app)
    async with httpx2.AsyncClient(transport=transport, base_url="http://localhost", headers=headers) as http_client:
        async with server.session_manager.run():
            async with streamable_http_client("http://localhost/mcp", http_client=http_client) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as client:
                    await client.initialize()
                    listed = await client.list_tools()
                    names = [tool.name for tool in listed.tools]
                    outputs: dict[str, Any] = {}
                    for name, args in [
                        ("search_restaurants", {"city": "Pune"}),
                        ("get_menu", {"restaurant_id": "R001"}),
                        ("add_to_cart", {"dish_id": "D0001", "quantity": 1}),
                        ("view_cart", {}),
                        ("preview_order", {}),
                    ]:
                        result = await client.call_tool(name, args)
                        assert not result.is_error, result
                        outputs[name] = result.structured_content
                    confirmation_id = outputs["preview_order"]["confirmation_id"]
                    placed = await client.call_tool("place_order", {"confirmation_id": confirmation_id})
                    assert not placed.is_error, placed
                    order = placed.structured_content
                    tracked = await client.call_tool("track_order", {"order_id": str(order["id"])})
                    assert not tracked.is_error, tracked
                    cancelled = await client.call_tool("cancel_order", {"order_id": str(order["id"])})
                    assert not cancelled.is_error, cancelled
                    outputs["order"] = cancelled.structured_content
                    return names, outputs


def test_mcp_streamable_http_exposes_eight_tools_and_uses_shared_services(mcp_harness: MCPHarness) -> None:
    names, outputs = asyncio.run(_exercise_mcp(mcp_harness))
    assert names == [
        "search_restaurants", "get_menu", "add_to_cart", "view_cart",
        "preview_order", "place_order", "track_order", "cancel_order",
    ]
    assert outputs["search_restaurants"]["result"][0]["id"] == "R001"
    assert outputs["get_menu"]["dishes"][0]["id"] == "D0001"
    assert outputs["view_cart"]["subtotal"] == 100
    assert outputs["order"]["status"] == "CANCELLED"


def test_mcp_rejects_missing_and_invalid_bearer_tokens(mcp_harness: MCPHarness) -> None:
    async def request(token: str | None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://localhost") as client:
            return await client.post("/mcp", headers=headers, json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})

    async def both():
        return await asyncio.gather(request(None), request("invalid"))

    missing, invalid = asyncio.run(both())
    assert missing.status_code == 401
    assert invalid.status_code == 401

