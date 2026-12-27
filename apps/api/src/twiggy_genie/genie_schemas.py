from uuid import UUID

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class GenieMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(min_length=1, max_length=4000)


class GenieChatInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    conversation_id: UUID | None = None
    messages: list[GenieMessage] = Field(min_length=1, max_length=20)
    confirmation_id: str | None = Field(default=None, min_length=20, max_length=128)


class GenieToolCall(BaseModel):
    name: str
    arguments: dict[str, object]
    result: object


class GenieModelUsage(BaseModel):
    request_count: int
    input_tokens: int
    output_tokens: int


class GenieChatOutput(BaseModel):
    conversation_id: UUID
    message: str
    tool_calls: list[GenieToolCall]
    cart: dict[str, object]
    preview: dict[str, object] | None = None
    order: dict[str, object] | None = None
    awaiting_confirmation: bool = False
    confirmation_step: Literal["high_value_acknowledgement", "place_order"] | None = None
    pending_confirmation_id: str | None = None
    model_usage: GenieModelUsage | None = None
