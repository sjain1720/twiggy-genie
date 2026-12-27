from datetime import datetime, timedelta, timezone
import hashlib
import json
import secrets
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from twiggy_genie.models import (
    Cart,
    CartItem,
    Dish,
    Order,
    OrderConfirmation,
    OrderItem,
    Restaurant,
    User,
)
from twiggy_genie.order_schemas import OrderItemOutput, OrderOutput, PreviewItem, PreviewOrderOutput
from twiggy_genie.services.commerce import _get_user_cart, _invalidate_confirmations, dish_is_eligible

CONFIRMATION_TTL = timedelta(minutes=10)
ORDER_STAGE_INTERVAL = timedelta(seconds=60)
ORDER_STAGES = ("PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _token_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _issue_confirmation(
    session: Session,
    *,
    user_id: UUID,
    cart: Cart,
    snapshot_hash: str,
    subtotal: int,
    max_total: int,
    stage: str,
    expires_at: datetime,
    challenge_hash: str | None = None,
) -> str:
    value = secrets.token_urlsafe(32)
    session.add(
        OrderConfirmation(
            token_hash=_token_hash(value),
            user_id=user_id,
            cart_id=cart.id,
            cart_version=cart.version,
            snapshot_hash=snapshot_hash,
            subtotal=subtotal,
            max_total=max_total,
            stage=stage,
            challenge_hash=challenge_hash,
            expires_at=expires_at,
        )
    )
    return value


def _cart_rows(session: Session, cart: Cart) -> list[tuple[CartItem, Dish, Restaurant]]:
    return list(
        session.execute(
            select(CartItem, Dish, Restaurant)
            .join(Dish, Dish.id == CartItem.dish_id)
            .join(Restaurant, Restaurant.id == Dish.restaurant_id)
            .where(CartItem.cart_id == cart.id)
            .order_by(CartItem.dish_id)
        ).all()
    )


def _snapshot(rows: list[tuple[CartItem, Dish, Restaurant]]) -> tuple[str, int, list[PreviewItem]]:
    snapshot = [
        {
            "dish_id": dish.id,
            "restaurant_id": restaurant.id,
            "quantity": item.quantity,
            "unit_price": dish.price,
        }
        for item, dish, restaurant in rows
    ]
    encoded = json.dumps(snapshot, separators=(",", ":"), sort_keys=True).encode("utf-8")
    output = [
        PreviewItem(
            dish_id=dish.id,
            restaurant_id=restaurant.id,
            name=dish.name,
            quantity=item.quantity,
            unit_price=dish.price,
            line_total=dish.price * item.quantity,
        )
        for item, dish, restaurant in rows
    ]
    return hashlib.sha256(encoded).hexdigest(), sum(item.line_total for item in output), output


def _validate_rows(user: User, rows: list[tuple[CartItem, Dish, Restaurant]]) -> None:
    profile = user.profile
    if profile is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User profile is unavailable")
    if not rows:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cart is empty")
    for _, dish, restaurant in rows:
        if not restaurant.is_open:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A restaurant in the cart is closed")
        if not dish_is_eligible(profile, dish):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A cart dish no longer meets profile constraints")


def _preview_output(
    *,
    user: User,
    items: list[PreviewItem],
    subtotal: int,
    max_total: int,
    expires_at: datetime,
    confirmation_id: str | None = None,
    high_value_confirmation_id: str | None = None,
) -> PreviewOrderOutput:
    return PreviewOrderOutput(
        items=items,
        subtotal=subtotal,
        budget=user.profile.default_budget,
        max_total=max_total,
        requires_additional_confirmation=subtotal > 2000,
        confirmation_id=confirmation_id,
        high_value_confirmation_id=high_value_confirmation_id,
        expires_at=expires_at,
    )


def preview_order(
    session: Session,
    user: User,
    *,
    max_total: int | None = None,
    high_value_confirmation_id: str | None = None,
    now: datetime | None = None,
) -> PreviewOrderOutput:
    current_time = _utc(now or _now())
    profile = user.profile
    if profile is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User profile is unavailable")
    challenge: OrderConfirmation | None = None
    if high_value_confirmation_id is not None:
        challenge = session.scalar(
            select(OrderConfirmation)
            .where(
                OrderConfirmation.token_hash == _token_hash(high_value_confirmation_id),
                OrderConfirmation.user_id == user.id,
            )
            .with_for_update()
        )
        if (
            challenge is None
            or challenge.stage != "high_value_challenge"
            or challenge.consumed_at is not None
            or _utc(challenge.expires_at) <= current_time
        ):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="High-value confirmation is invalid, expired, or already used")
        effective_max_total = max_total if max_total is not None else (challenge.max_total or profile.default_budget)
        if challenge.max_total is not None and effective_max_total != challenge.max_total:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="High-value confirmation budget does not match the preview")
    else:
        effective_max_total = max_total if max_total is not None else profile.default_budget

    if effective_max_total > profile.default_budget:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="max_total cannot exceed the profile budget")

    cart = _get_user_cart(session, user.id, lock=True)
    rows = _cart_rows(session, cart)
    _validate_rows(user, rows)
    snapshot_hash, subtotal, items = _snapshot(rows)
    if subtotal > effective_max_total:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cart subtotal exceeds the applicable budget")

    if subtotal <= 2000:
        if high_value_confirmation_id is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="No additional confirmation is required for this subtotal")
        expires_at = current_time + CONFIRMATION_TTL
        confirmation_id = _issue_confirmation(
            session,
            user_id=user.id,
            cart=cart,
            snapshot_hash=snapshot_hash,
            subtotal=subtotal,
            max_total=effective_max_total,
            stage="placeable",
            expires_at=expires_at,
        )
        session.commit()
        return _preview_output(
            user=user,
            items=items,
            subtotal=subtotal,
            max_total=effective_max_total,
            expires_at=expires_at,
            confirmation_id=confirmation_id,
        )

    if high_value_confirmation_id is None:
        expires_at = current_time + CONFIRMATION_TTL
        challenge_id = _issue_confirmation(
            session,
            user_id=user.id,
            cart=cart,
            snapshot_hash=snapshot_hash,
            subtotal=subtotal,
            max_total=effective_max_total,
            stage="high_value_challenge",
            expires_at=expires_at,
        )
        session.commit()
        return _preview_output(
            user=user,
            items=items,
            subtotal=subtotal,
            max_total=effective_max_total,
            expires_at=expires_at,
            high_value_confirmation_id=challenge_id,
        )

    if (
        challenge is None
        or challenge.cart_id != cart.id
        or challenge.cart_version != cart.version
        or challenge.snapshot_hash != snapshot_hash
        or challenge.subtotal != subtotal
    ):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="High-value confirmation is invalid, expired, or stale")

    challenge.consumed_at = current_time
    expires_at = current_time + CONFIRMATION_TTL
    confirmation_id = _issue_confirmation(
        session,
        user_id=user.id,
        cart=cart,
        snapshot_hash=snapshot_hash,
        subtotal=subtotal,
        max_total=effective_max_total,
        stage="placeable",
        expires_at=expires_at,
        challenge_hash=challenge.token_hash,
    )
    session.commit()
    return _preview_output(
        user=user,
        items=items,
        subtotal=subtotal,
        max_total=effective_max_total,
        expires_at=expires_at,
        confirmation_id=confirmation_id,
    )


def _find_confirmation(session: Session, user: User, confirmation_id: str) -> OrderConfirmation:
    confirmation = session.scalar(
        select(OrderConfirmation)
        .where(
            OrderConfirmation.token_hash == _token_hash(confirmation_id),
            OrderConfirmation.user_id == user.id,
        )
        .with_for_update()
    )
    if confirmation is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Confirmation is invalid or does not belong to this user")
    return confirmation


def place_order(session: Session, user: User, confirmation_id: str, *, now: datetime | None = None) -> OrderOutput:
    current_time = _utc(now or _now())
    profile = user.profile
    if profile is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User profile is unavailable")
    confirmation = _find_confirmation(session, user, confirmation_id)
    if confirmation.stage != "placeable" or confirmation.consumed_at is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Confirmation is invalid or already used")
    if _utc(confirmation.expires_at) <= current_time:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Confirmation has expired")

    cart = _get_user_cart(session, user.id, lock=True)
    rows = _cart_rows(session, cart)
    _validate_rows(user, rows)
    snapshot_hash, subtotal, _ = _snapshot(rows)
    if (
        confirmation.cart_id != cart.id
        or confirmation.cart_version != cart.version
        or confirmation.snapshot_hash != snapshot_hash
        or confirmation.subtotal != subtotal
    ):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cart changed after preview")
    max_total = confirmation.max_total or profile.default_budget
    if subtotal > min(profile.default_budget, max_total):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cart subtotal exceeds the current budget")
    if subtotal > 2000:
        challenge = session.get(OrderConfirmation, confirmation.challenge_hash) if confirmation.challenge_hash else None
        if challenge is None or challenge.stage != "high_value_challenge" or challenge.consumed_at is None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Additional high-value confirmation is required")

    order = Order(user_id=user.id, status="PLACED", subtotal=subtotal, placed_at=current_time)
    session.add(order)
    session.flush()
    for item, dish, restaurant in rows:
        session.add(
            OrderItem(
                order_id=order.id,
                dish_id=dish.id,
                restaurant_id=restaurant.id,
                dish_name=dish.name,
                unit_price=dish.price,
                quantity=item.quantity,
            )
        )
    confirmation.consumed_at = current_time
    session.execute(delete(CartItem).where(CartItem.cart_id == cart.id))
    cart.version += 1
    _invalidate_confirmations(session, cart)
    session.commit()
    session.refresh(order)
    return _order_output(session, order)


def _order_output(session: Session, order: Order) -> OrderOutput:
    rows = session.scalars(select(OrderItem).where(OrderItem.order_id == order.id).order_by(OrderItem.id)).all()
    items = [
        OrderItemOutput(
            dish_id=item.dish_id,
            restaurant_id=item.restaurant_id,
            name=item.dish_name,
            quantity=item.quantity,
            unit_price=item.unit_price,
            line_total=item.unit_price * item.quantity,
        )
        for item in rows
    ]
    return OrderOutput(id=order.id, status=order.status, subtotal=order.subtotal, placed_at=order.placed_at, items=items)


def _advance_order(order: Order, now: datetime) -> bool:
    if order.status == "CANCELLED":
        return False
    placed_at = _utc(order.placed_at)
    elapsed = max(0.0, (now - placed_at).total_seconds())
    target_index = min(int(elapsed // ORDER_STAGE_INTERVAL.total_seconds()), len(ORDER_STAGES) - 1)
    current_index = ORDER_STAGES.index(order.status)
    if target_index <= current_index:
        return False
    order.status = ORDER_STAGES[target_index]
    order.updated_at = now
    return True


def _owned_order(session: Session, user: User, order_id: str) -> Order:
    try:
        parsed_id = UUID(order_id)
    except (ValueError, TypeError):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found") from None
    order = session.scalar(
        select(Order).where(Order.id == parsed_id, Order.user_id == user.id).with_for_update()
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return order


def track_order(session: Session, user: User, order_id: str, *, now: datetime | None = None) -> OrderOutput:
    current_time = _utc(now or _now())
    order = _owned_order(session, user, order_id)
    _advance_order(order, current_time)
    session.commit()
    session.refresh(order)
    return _order_output(session, order)


def cancel_order(session: Session, user: User, order_id: str, *, now: datetime | None = None) -> OrderOutput:
    current_time = _utc(now or _now())
    order = _owned_order(session, user, order_id)
    _advance_order(order, current_time)
    if order.status != "PLACED":
        session.commit()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Order can only be cancelled while PLACED")
    order.status = "CANCELLED"
    order.updated_at = current_time
    session.commit()
    session.refresh(order)
    return _order_output(session, order)
