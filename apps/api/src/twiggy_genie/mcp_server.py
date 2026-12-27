from __future__ import annotations

from contextvars import ContextVar
import os
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from mcp import MCPError
from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.types import ASGIApp, Receive, Scope, Send

from twiggy_genie.commerce_schemas import (
    AddCartItemInput,
    CartOutput,
    MenuOutput,
    RestaurantSummary,
)
from twiggy_genie.database import make_session_factory
from twiggy_genie.models import User
from twiggy_genie.order_schemas import OrderOutput, PreviewOrderOutput
from twiggy_genie.security import resolve_bearer_user
from twiggy_genie.services import commerce, orders

_authenticated_user_id: ContextVar[UUID | None] = ContextVar("mcp_authenticated_user_id", default=None)


def _allowed_hosts() -> list[str]:
    values = os.environ.get("MCP_ALLOWED_HOSTS", "localhost,localhost:*,127.0.0.1,127.0.0.1:*").split(",")
    return [value.strip() for value in values if value.strip()]


def _allowed_origins() -> list[str]:
    values = os.environ.get("MCP_ALLOWED_ORIGINS", "").split(",")
    return [value.strip() for value in values if value.strip()]


class BearerAuthASGI:
    """Authenticate each MCP HTTP request and scope its tool execution to one user."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        authorization = next(
            (value.decode("latin-1") for key, value in scope.get("headers", []) if key.lower() == b"authorization"),
            "",
        )
        scheme, separator, token = authorization.partition(" ")
        if not separator or scheme.lower() != "bearer" or not token.strip():
            await self._unauthorized(send)
            return

        factory = make_session_factory()
        with factory() as session:
            user = resolve_bearer_user(session, token.strip())
            if user is None:
                await self._unauthorized(send)
                return
            user_id = user.id

        reset_token = _authenticated_user_id.set(user_id)
        try:
            await self.app(scope, receive, send)
        finally:
            _authenticated_user_id.reset(reset_token)

    @staticmethod
    async def _unauthorized(send: Send) -> None:
        body = b'{"detail":"Invalid or missing bearer token"}'
        await send(
            {
                "type": "http.response.start",
                "status": 401,
                "headers": [(b"content-type", b"application/json"), (b"www-authenticate", b"Bearer")],
            }
        )
        await send({"type": "http.response.body", "body": body})


def _invoke(service: Any, *args: Any, **kwargs: Any) -> Any:
    user_id = _authenticated_user_id.get()
    if user_id is None:
        raise MCPError(-32001, "Authentication is required")
    with make_session_factory()() as session:
        user = session.get(User, user_id)
        if user is None:
            raise MCPError(-32001, "Authentication is required")
        try:
            return service(session, user, *args, **kwargs)
        except HTTPException as exc:
            detail = exc.detail if isinstance(exc.detail, str) else "Request could not be completed"
            raise MCPError(-32000, detail, {"http_status": exc.status_code}) from exc


server = MCPServer(
    name="Twiggy Genie",
    version="0.1.0",
    description="Authenticated food discovery and order management for Twiggy Genie.",
)


@server.tool(description="Search restaurants in the authenticated user's city or a supplied city.")
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    vegetarian: bool | None = None,
    price_band: int | None = None,
    min_rating: float | None = None,
) -> list[RestaurantSummary]:
    return _invoke(
        commerce.search_restaurants,
        city=city,
        cuisine=cuisine,
        vegetarian=vegetarian,
        price_band=price_band,
        min_rating=min_rating,
    )


@server.tool(description="Get a restaurant and its dishes allowed by the authenticated user's diet and allergen profile.")
def get_menu(restaurant_id: str) -> MenuOutput:
    return _invoke(commerce.get_menu, restaurant_id=restaurant_id)


@server.tool(description="Add a dish to the authenticated user's cart after backend eligibility and budget checks.")
def add_to_cart(dish_id: str, quantity: int) -> CartOutput:
    return _invoke(commerce.add_to_cart, AddCartItemInput(dish_id=dish_id, quantity=quantity))


@server.tool(description="View the authenticated user's current cart.")
def view_cart() -> CartOutput:
    return _invoke(commerce.view_cart)


@server.tool(description="Preview the current cart and obtain the backend confirmation required before placement.")
def preview_order(max_total: int | None = None, high_value_confirmation_id: str | None = None) -> PreviewOrderOutput:
    return _invoke(
        orders.preview_order,
        max_total=max_total,
        high_value_confirmation_id=high_value_confirmation_id,
    )


@server.tool(description="Place an order using a valid, unexpired, single-use confirmation for the exact current cart.")
def place_order(confirmation_id: str) -> OrderOutput:
    return _invoke(orders.place_order, confirmation_id)


@server.tool(description="Read the current lifecycle state of an order owned by the authenticated user.")
def track_order(order_id: str) -> OrderOutput:
    return _invoke(orders.track_order, order_id)


@server.tool(description="Cancel an owned order while it is still in the PLACED state.")
def cancel_order(order_id: str) -> OrderOutput:
    return _invoke(orders.cancel_order, order_id)


def create_mcp_asgi_app() -> ASGIApp:
    mcp_app = server.streamable_http_app(
        streamable_http_path="/mcp",
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=_allowed_hosts(),
            allowed_origins=_allowed_origins(),
        ),
    )
    return BearerAuthASGI(mcp_app)
