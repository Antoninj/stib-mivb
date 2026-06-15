"""Generic dataset containers used at the domain boundary."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Generic, TypeVar

_T = TypeVar("_T")


@dataclass(frozen=True)
class DatasetPage(Generic[_T]):
    """A typed page of results returned by the STIB gateway."""

    results: list[_T] = field(default_factory=list)
    total_count: int = 0
