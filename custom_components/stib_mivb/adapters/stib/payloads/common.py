"""Shared raw payload coercion helpers."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Annotated, Any, Generic, TypeVar

from pydantic import AliasChoices, BaseModel, BeforeValidator, ConfigDict, Field

_T = TypeVar("_T")


def _coerce_text(value: Any) -> str | None:
    if isinstance(value, str) and value.strip().startswith("{"):
        value = _decode_json(value)
    if isinstance(value, dict):
        value = _get_localized_text(value)
    if value is None:
        return None
    text = str(value).strip()
    if text:
        return text
    return None


def _coerce_float(value: Any) -> float | None:
    if isinstance(value, int | float):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return None


def _coerce_int(value: Any) -> int | None:
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value)
    return None


def _coerce_datetime(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _coerce_record_sequence(value: Any) -> list[dict[str, Any]]:
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    if isinstance(value, str):
        parsed = _decode_json(value)
        if isinstance(parsed, list):
            return [item for item in parsed if isinstance(item, dict)]
    return []


def _coerce_mapping(value: Any) -> dict[str, Any] | None:
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        parsed = _decode_json(value)
        if isinstance(parsed, dict):
            return parsed
    return None


def _decode_json(value: str) -> Any:
    try:
        return json.loads(value)
    except ValueError:
        return value


def _get_localized_text(data: dict[str, Any]) -> str | None:
    for key in ("fr", "nl", "en", "de"):
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


LocalizedText = Annotated[str | None, BeforeValidator(_coerce_text)]
SoftDateTime = Annotated[datetime | None, BeforeValidator(_coerce_datetime)]
SoftFloat = Annotated[float | None, BeforeValidator(_coerce_float)]
SoftInt = Annotated[int | None, BeforeValidator(_coerce_int)]
RecordList = Annotated[list[_T], BeforeValidator(_coerce_record_sequence)]


class RawModel(BaseModel):
    """Base model for permissive API-boundary parsing."""

    model_config = ConfigDict(extra="ignore")


class DatasetResponse(RawModel, Generic[_T]):
    """Belgian Mobility dataset response."""

    results: RecordList[_T] = Field(default_factory=list)
    total_count: int = 0


class Coordinates(RawModel):
    """Raw coordinate payload."""

    latitude: SoftFloat = Field(
        default=None,
        validation_alias=AliasChoices("latitude", "lat"),
    )
    longitude: SoftFloat = Field(
        default=None,
        validation_alias=AliasChoices("longitude", "lon", "lng"),
    )
