"""Tests for STIB-MIVB domain models."""

from custom_components.stib_mivb.adapters.stib.parsers import (
    parse_stops,
    parse_stops_by_line,
    parse_waiting_times,
)


def test_parse_stop_details_payload():
    """Test parsing the current Belgian Mobility stop-details shape."""
    stops = parse_stops(
        {
            "results": [
                {
                    "gpscoordinates": '{"latitude":50.901558,"longitude":4.348599}',
                    "id": "2746",
                    "name": '{"fr":"ESPLANADE","nl":"ESPLANADE"}',
                }
            ],
            "total_count": 1,
        }
    )

    assert len(stops) == 1
    assert stops[0].stop_id == "2746"
    assert stops[0].name == "ESPLANADE"
    assert stops[0].latitude == 50.901558
    assert stops[0].longitude == 4.348599


def test_parse_stops_ignores_unexpected_results():
    """Test unexpected stop records do not break parsing."""
    stops = parse_stops(
        {
            "results": [
                None,
                "bad",
                {"name": '{"fr":"Missing ID"}'},
                {"id": "123", "gpscoordinates": "bad"},
            ],
            "total_count": 4,
        }
    )

    assert len(stops) == 1
    assert stops[0].stop_id == "123"
    assert stops[0].latitude is None
    assert stops[0].longitude is None


def test_parse_stops_rejects_non_list_results():
    """Test non-list stop results are ignored."""
    assert parse_stops({"results": {}, "total_count": 0}) == []


def test_parse_stops_by_line_payload():
    """Test parsing the current Belgian Mobility stops-by-line shape."""
    line_sequences = parse_stops_by_line(
        {
            "results": [
                {
                    "destination": '{"fr":"BOONDAEL GARE","nl":"BOONDAAL STATION"}',
                    "direction": "City",
                    "lineid": "25",
                    "points": (
                        '[{"id":"0539","order":1},{"id":"0536","order":2},'
                        '{"id":"5762","order":3}]'
                    ),
                }
            ],
            "total_count": 1,
        }
    )

    assert len(line_sequences) == 1
    assert line_sequences[0].line_id == "25"
    assert line_sequences[0].direction == "City"
    assert line_sequences[0].destination == "BOONDAEL GARE"
    assert [point.stop_id for point in line_sequences[0].points] == [
        "0539",
        "0536",
        "5762",
    ]
    assert [point.order for point in line_sequences[0].points] == [1, 2, 3]


def test_parse_stops_by_line_ignores_unexpected_results():
    """Test unexpected line records do not break parsing."""
    line_sequences = parse_stops_by_line({"results": [None, "bad"], "total_count": 2})

    assert line_sequences == []


def test_parse_flat_waiting_time_payload():
    """Test parsing a flat waiting-time result."""
    waiting_times = parse_waiting_times(
        {
            "results": [
                {
                    "stop_id": "123",
                    "stop_name": "Central Station",
                    "line_id": "1",
                    "destination": "Stockel",
                    "waiting_time": 5,
                }
            ],
            "total_count": 1,
        }
    )

    assert len(waiting_times) == 1
    assert waiting_times[0].stop_id == "123"
    assert waiting_times[0].stop_name == "Central Station"
    assert waiting_times[0].line_id == "1"
    assert waiting_times[0].destination == "Stockel"
    assert waiting_times[0].minutes == 5


def test_parse_passtimes_payload():
    """Test parsing nested STIB pass-time results."""
    waiting_times = parse_waiting_times(
        {
            "results": [
                {
                    "pointid": "8122",
                    "stopName": "Gare Centrale",
                    "lineid": "5",
                    "destination": "Erasme",
                    "passingtimes": [
                        {"message": "0"},
                        {
                            "message": "8",
                            "expectedArrivalTime": "2026-06-12T10:08:00+00:00",
                        },
                        {
                            "message": "3",
                            "expectedArrivalTime": "2026-06-12T10:03:00+00:00",
                        },
                    ],
                }
            ],
            "total_count": 1,
        }
    )

    assert [waiting_time.minutes for waiting_time in waiting_times] == [0, 3, 8]
    assert waiting_times[0].stop_id == "8122"
    assert waiting_times[0].stop_name == "Gare Centrale"
    assert waiting_times[0].line_id == "5"
    assert waiting_times[0].destination == "Erasme"


def test_parse_live_passtimes_shape():
    """Test parsing the current Belgian Mobility waiting-times shape."""
    waiting_times = parse_waiting_times(
        {
            "results": [
                {
                    "pointid": "3751",
                    "lineid": "T81",
                    "passingtimes": (
                        '[{"destination":{"fr":"NEERPEDE","nl":"NEERPEDE"},'
                        '"expectedArrivalTime":"2026-06-12T23:28:41.633+02:00",'
                        '"lineId":"T81","message":{"fr":"Ne pas embarquer"}}]'
                    ),
                }
            ],
            "total_count": 1,
        }
    )

    assert len(waiting_times) == 1
    assert waiting_times[0].stop_id == "3751"
    assert waiting_times[0].line_id == "T81"
    assert waiting_times[0].destination == "NEERPEDE"
    assert waiting_times[0].expected_arrival is not None


def test_parse_waiting_times_ignores_unexpected_results():
    """Test unexpected records do not break parsing."""
    waiting_times = parse_waiting_times({"results": [None, "bad"], "total_count": 2})

    assert waiting_times == []
