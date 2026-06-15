"""Raw waiting-times payload models."""

from __future__ import annotations

from pydantic import AliasChoices, Field

from .common import LocalizedText, RawModel, RecordList, SoftDateTime, SoftInt


class PassingTimeRecord(RawModel):
    """Raw passing-time record."""

    line_id: LocalizedText = Field(
        default=None,
        validation_alias=AliasChoices("lineId", "lineid", "line_id"),
    )
    destination: LocalizedText = Field(
        default=None,
        validation_alias=AliasChoices("destination", "destinationName"),
    )
    minutes: SoftInt = Field(
        default=None,
        validation_alias=AliasChoices("message", "waiting_time", "waitingTime"),
    )
    expected_arrival: SoftDateTime = Field(
        default=None,
        validation_alias=AliasChoices(
            "expectedArrivalTime",
            "expectedArrival",
            "arrivalTime",
        ),
    )


class WaitingTimeRecord(RawModel):
    """Raw waiting-time record."""

    stop_id: LocalizedText = Field(
        default=None,
        validation_alias=AliasChoices("pointid", "pointId", "stop_id", "stopId"),
    )
    stop_name: LocalizedText = Field(
        default=None,
        validation_alias=AliasChoices("stop_name", "stopName"),
    )
    line_id: LocalizedText = Field(
        default=None,
        validation_alias=AliasChoices("lineid", "lineId", "line_id"),
    )
    destination: LocalizedText = Field(
        default=None,
        validation_alias=AliasChoices("destination", "destinationName"),
    )
    minutes: SoftInt = Field(
        default=None,
        validation_alias=AliasChoices("waiting_time", "waitingTime", "message"),
    )
    expected_arrival: SoftDateTime = Field(
        default=None,
        validation_alias=AliasChoices(
            "expected_arrival",
            "expectedArrival",
            "expectedArrivalTime",
            "arrivalTime",
        ),
    )
    passing_times: RecordList[PassingTimeRecord] = Field(
        default_factory=list,
        validation_alias=AliasChoices("passingtimes", "passingTimes"),
    )
