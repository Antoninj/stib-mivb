# STIB-MIVB user guide

See the [main README](../README.md) for installation and API key requirements.

## Set up a departure monitor

1. In Home Assistant, go to **Settings → Devices & services → Add integration**,
   select **STIB-MIVB**, and enter your Belgian Mobility API key.
2. Choose a line, then a direction and stop. The direction determines which stops
   you can choose. The **Destination filter** field controls which real-time
   departures the sensor shows.
3. Give the sensor a name and choose how many departures to keep. Leave the
   destination filter blank to show every destination for that stop and line.
   To narrow it down, enter part of the destination name as it appears in the
   real-time feed. Matching ignores case.
4. Save the monitor and choose whether to add another.

If guided setup is unavailable, enter a sensor name and the exact STIB-MIVB
stop ID in the manual form. Line and destination are optional. Keep leading
zeros and any letter suffix shown with the stop ID. The integration handles
the difference between static and real-time stop IDs when polling.

To make changes later, open STIB-MIVB under **Settings → Devices & services**
and select **Configure** on the integration entry.
You can add or remove monitors and edit a monitor's name, destination filter,
or departure limit. To change its stop or line, remove it and add a new monitor.

## Troubleshoot missing departures

| What you see | What to check |
| --- | --- |
| The sensor is `unknown` | Check the stop and line, then clear the destination filter temporarily. The filter uses the destination in the live feed, which can differ from the label shown during setup. |
| The sensor is `unavailable` | A refresh failed. Check whether Home Assistant can reach the Belgian Mobility API and look in its logs for an API error. |
| Home Assistant reports **STIB-MIVB API key rejected** | In **Settings → System → Repairs**, open that issue and enter a replacement key with access to the STIB-MIVB datasets. |
| There is no sensor after setup | Open the integration options and add a departure monitor. An entry with no monitors can still run the query actions. |

To inspect the live feed, go to **Settings → Tools → Actions** and run
`stib_mivb.get_waiting_times` with the stop and line. If the static stop ID has a
letter suffix, use the real-time ID without the suffix for this action. Leave
the destination blank, then check the `departures` in the response for the
destination text reported by the feed. Use `stib_mivb.get_stop_details` to look up a stop and
`stib_mivb.get_stops_by_line` to check a line's stop sequence.

## Sensors and devices

Each monitor creates one sensor. Sensors from the same configuration entry
are grouped under one STIB-MIVB device. Editing a monitor preserves its entity
identity. A replacement monitor gets a new identity.

The sensor state is the number of minutes to the next matching departure.
A value of `0` means the next departure is due now. The `departures` attribute
contains the retained departures in arrival order, including their destination
and expected arrival when available. The integration refreshes monitored
departures every 30 seconds, grouping monitors into one request in normal use.
If the API reports a rate or quota limit, the integration waits 15 minutes
before polling again. It returns to 30-second polling after a successful
refresh.

## Belgian Mobility datasets

| Dataset | Fields used by the integration |
| --- | --- |
| `static/StopDetails` | Stop ID, localized name, and coordinates. |
| `static/stopsByLine` | Line ID, direction, localized destination, and ordered stop IDs. |
| `rt/WaitingTimes` | Real-time stop ID and passing times, with the line, destination, expected arrival, and minutes when supplied. |

Dataset responses contain `results` and `total_count`. A waiting-times record
can contain several passing times, so `total_count` counts upstream records
and can differ from the number of departures returned after filtering.
The [OpenAPI reference](../openapi/stib-mivb.yaml) describes the HTTP endpoints.
