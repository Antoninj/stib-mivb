"""Tests for static setup discovery data."""

from custom_components.stib_mivb.adapters.stib.parsers import (
    parse_stops,
    parse_stops_by_line,
)
from custom_components.stib_mivb.application.discovery import (
    build_discovery_data,
    direction_label,
)


def test_build_discovery_data():
    """Test discovery choices are built from static datasets."""
    data = build_discovery_data(
        parse_stops_by_line(
            {
                "results": [
                    {
                        "destination": '{"fr":"NEERPEDE"}',
                        "direction": "Suburb",
                        "lineid": "T81",
                        "points": '[{"id":"3751","order":1},{"id":"3752F","order":2},{"id":"0001","order":3}]',
                    }
                ],
                "total_count": 1,
            }
        ),
        parse_stops(
            {
                "results": [
                    {"id": "3751", "name": '{"fr":"ESPLANADE"}'},
                    {"id": "3752", "name": '{"fr":"OTHER STOP"}'},
                ],
                "total_count": 2,
            }
        ),
    )

    assert list(data.stops) == ["3751", "3752F", "0001"]
    assert [line.line_id for line in data.lines] == ["T81"]
    direction = data.directions_for_line("T81")[0]
    assert direction.destination == "NEERPEDE"
    assert direction_label(direction) == "NEERPEDE - Suburb"
    assert [
        (stop.stop_id, stop.name) for stop in data.stops_for_direction(direction.key)
    ] == [
        ("3751", "ESPLANADE"),
        ("3752F", "OTHER STOP"),
        ("0001", None),
    ]
