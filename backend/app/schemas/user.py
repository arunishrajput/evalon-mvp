"""Pydantic v2 schemas for `users`. `UserResponse` never carries `hashed_password`."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import UserRole

# Deliberately not pydantic's `EmailStr` — that requires the `email-validator`
# package, an undeclared new dependency. A basic shape check is enough for the MVP.
_EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class UserCreate(BaseModel):
    """Registration payload."""

    email: str = Field(max_length=255, pattern=_EMAIL_PATTERN)
    password: str = Field(min_length=8, max_length=72)
    full_name: str | None = Field(default=None, max_length=255)
    role: UserRole = UserRole.PARTICIPANT


class UserLogin(BaseModel):
    """Login payload."""

    email: str
    password: str


class UserResponse(BaseModel):
    """A user as returned to clients. Deliberately omits `hashed_password`."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str | None
    role: UserRole
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    """Login/register response: the access token plus the authenticated user."""

    access_token: str
    token_type: str = "bearer"
    user: UserResponse
