"""Raw stops-by-line payload models."""

from __future__ import annotations

from pydantic import AliasChoices, Field

from .common import LocalizedText, RawModel, RecordList, SoftInt


class LinePointRecord(RawModel):
    """Raw line stop point."""

    stop_id: LocalizedText = Field(
        default=None,
        validation_alias=AliasChoices("id", "stop_id", "stopId"),
    )
    order: SoftInt = None


class StopsByLineRecord(RawModel):
    """Raw stops-by-line record."""

    line_id: LocalizedText = Field(
        default=None,
        validation_alias=AliasChoices("lineid", "lineId", "line_id"),
    )
    direction: LocalizedText = None
    destination: LocalizedText = Field(
        default=None,
        validation_alias=AliasChoices("destination", "destinationName"),
    )
    points: RecordList[LinePointRecord] = Field(
        default_factory=list,
        validation_alias=AliasChoices("points", "point"),
    )
