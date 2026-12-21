import math
from dataclasses import dataclass
from typing import Generic, TypeVar

from fastapi import Query
from pydantic import BaseModel

T = TypeVar("T")


@dataclass
class PaginationParams:
    """Page number and page size received in the URL (?page=1&size=10)."""

    page: int
    size: int

    @property
    def offset(self) -> int:
        """Number of rows to skip before the current page."""
        return (self.page - 1) * self.size


def pagination_params(
    page: int = Query(1, ge=1, description="Numéro de page (commence à 1)"),
    size: int = Query(10, ge=1, le=100, description="Nombre d'éléments par page (max 100)"),
) -> PaginationParams:
    """Dependency used with Depends() in every list endpoint."""
    return PaginationParams(page=page, size=size)


class Page(BaseModel, Generic[T]):
    """Standard paginated response."""

    items: list[T]
    total: int
    page: int
    size: int
    pages: int

    @classmethod
    def create(cls, items: list[T], total: int, params: PaginationParams) -> "Page[T]":
        """Build a page from the items, the total count and the pagination params."""
        return cls(
            items=items,
            total=total,
            page=params.page,
            size=params.size,
            pages=math.ceil(total / params.size),
        )