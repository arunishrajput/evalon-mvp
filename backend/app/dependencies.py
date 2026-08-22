"""Shared FastAPI dependencies: current user, role checks, hackathon ownership.

Authorization is always a dependency, never an if-statement inside a handler.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import InactiveUserError, InvalidCredentialsError, NotFoundError, PermissionDeniedError
from app.core.security import decode_token
from app.database import get_session
from app.models.enums import UserRole
from app.models.hackathon import Hackathon
from app.models.user import User

_bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> User:
    """Resolve the authenticated user from the `Authorization: Bearer` header."""
    if credentials is None:
        raise InvalidCredentialsError("Missing authentication token.")
    user_id = decode_token(credentials.credentials)
    user = await session.get(User, user_id)
    if user is None:
        raise InvalidCredentialsError()
    if not user.is_active:
        raise InactiveUserError()
    return user


async def require_admin(current_user: Annotated[User, Depends(get_current_user)]) -> User:
    """Require the authenticated user to hold the `admin` role."""
    if current_user.role != UserRole.ADMIN:
        raise PermissionDeniedError("Admin access required.")
    return current_user


async def require_hackathon_owner(
    hackathon_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Hackathon:
    """Require the authenticated user to be an admin or the hackathon's owning organizer.

    Returns the loaded hackathon so handlers don't have to re-query it.
    """
    hackathon = await session.get(Hackathon, hackathon_id)
    if hackathon is None:
        raise NotFoundError("Hackathon not found.")
    if current_user.role != UserRole.ADMIN and hackathon.admin_id != current_user.id:
        raise PermissionDeniedError("Only the hackathon owner or an admin can do that.")
    return hackathon
