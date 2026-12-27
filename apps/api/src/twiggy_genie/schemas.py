import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Diet = Literal["veg", "jain", "eggetarian", "nonveg"]
ALLERGENS = {"dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"}


class ProfileInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    diet: Diet
    allergens: list[str]
    city: str = Field(min_length=1, max_length=80)
    budget: int = Field(gt=0)
    address: str | None = Field(default=None, max_length=500)

    @field_validator("allergens")
    @classmethod
    def validate_allergens(cls, values: list[str]) -> list[str]:
        invalid = sorted(set(values) - ALLERGENS)
        if invalid:
            raise ValueError(f"unsupported allergen values: {', '.join(invalid)}")
        return values

    @field_validator("city")
    @classmethod
    def trim_city(cls, value: str) -> str:
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("city must not be blank")
        return trimmed


class SignupProfileInput(ProfileInput):
    address: str = Field(min_length=1, max_length=500)


class SignupRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=256)
    profile: SignupProfileInput

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized) is None:
            raise ValueError("email must be a valid email address")
        return normalized


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=256)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized) is None:
            raise ValueError("email must be a valid email address")
        return normalized


class ProfilePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    diet: Diet | None = None
    allergens: list[str] | None = None
    city: str | None = Field(default=None, min_length=1, max_length=80)
    budget: int | None = Field(default=None, gt=0)
    address: str | None = Field(default=None, max_length=500)

    @field_validator("diet", "allergens", "city", "budget", mode="before")
    @classmethod
    def reject_null_nonnullable_fields(cls, value):
        if value is None:
            raise ValueError("field cannot be null")
        return value

    @field_validator("allergens")
    @classmethod
    def validate_allergens(cls, values: list[str] | None) -> list[str] | None:
        invalid = sorted(set(values or []) - ALLERGENS)
        if invalid:
            raise ValueError(f"unsupported allergen values: {', '.join(invalid)}")
        return values

    @field_validator("city")
    @classmethod
    def trim_city(cls, value: str | None) -> str | None:
        if value is None:
            return value
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("city must not be blank")
        return trimmed


class ProfileOutput(BaseModel):
    diet: Diet
    allergens: list[str]
    city: str
    budget: int
    address: str | None


class TokenOutput(BaseModel):
    token: str
