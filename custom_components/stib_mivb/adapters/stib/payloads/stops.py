"""Raw stop-details payload models."""

from __future__ import annotations

from typing import Annotated

from pydantic import AliasChoices, BeforeValidator, Field

from .common import Coordinates, LocalizedText, RawModel, _coerce_mapping


class StopRecord(RawModel):
    """Raw stop-details record."""

    stop_id: LocalizedText = Field(
        default=None,
        validation_alias=AliasChoices("id", "stop_id", "stopId"),
    )
    name: LocalizedText = Field(
        default=None,
        validation_alias=AliasChoices("name", "stop_name", "stopName"),
    )
    coordinates: Annotated[Coordinates | None, BeforeValidator(_coerce_mapping)] = (
        Field(
            default=None,
            validation_alias=AliasChoices("gpscoordinates", "gpsCoordinates"),
        )
    )
