"""Shared schema pieces: the pagination response envelope."""

from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    """A page of results plus enough metadata to render pagination controls."""

    items: list[T]
    total: int
    page: int
    page_size: int
