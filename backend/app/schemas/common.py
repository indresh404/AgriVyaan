from __future__ import annotations

from typing import Any, Generic, List, Optional, TypeVar
from pydantic import BaseModel, Field

T = TypeVar("T")


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorBody


class Paginated(BaseModel, Generic[T]):
    items: List[T]
    total: int
    limit: int
    offset: int


class MessageResponse(BaseModel):
    message: str
    data: Optional[dict[str, Any]] = None
