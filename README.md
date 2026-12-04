# STIB-MIVB

[![License][license-shield]](LICENSE)
[![pre-commit][pre-commit-shield]][pre-commit]
[![Ruff][ruff-shield]][ruff]
[![hacs][hacsbadge]][hacs]
[![Project Maintenance][maintenance-shield]][user_profile]

Custom Home Assistant integration for STIB-MIVB transit data.

This integration creates Home Assistant sensors for Brussels STIB-MIVB departures
and exposes services for ad hoc stop, line, and waiting-time queries.

The integration is still in early development and is not ready for broad general
use yet.

## Requirements

You need Home Assistant 2026.12.0 or later and a Belgian Mobility open-data API
key. The key is sent as the `bmc-partner-key` header when querying the STIB-MIVB
datasets.

## Setup

1. Install the custom integration under `custom_components/stib_mivb`.
2. Restart Home Assistant.
3. Add the `STIB-MIVB` integration from the Home Assistant integrations UI.
4. Enter your Belgian Mobility API key.
5. Configure departure monitors with the guided setup flow:
   - choose a line
   - choose a destination/direction
   - choose a stop
   - confirm the sensor name, destination filter, and number of departures to keep
6. Add more monitors or finish setup.

The setup flow helps you choose a line, direction, and stop from the available
STIB-MIVB data.

## Sensors

Each configured monitor creates one sensor. The sensor state is the number of
minutes until the next matching departure.

Sensor attributes include:

- `stop_id`
- `stop_name`
- `line_id`
- `destination`
- `expected_arrival`
- `departures`

Existing monitors can be removed or edited from the integration options flow.

## Services

The integration registers these response-only services:

- `stib_mivb.get_waiting_times`
- `stib_mivb.get_stop_details`
- `stib_mivb.get_stops_by_line`

These services can be used for ad hoc discovery or automations without creating
a persistent sensor.

## Development

This project uses [uv](https://docs.astral.sh/uv/) for local dependency management.

```bash
uv sync
uv run pre-commit run --all-files
uv run pytest
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for the local development workflow and
[docs/](docs/) for longer-form integration notes.

## HACS

The repository is structured as a HACS custom integration under `custom_components/stib_mivb`.

The integration is not ready for general use yet.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE).

## Credits

This project was generated from [@oncleben31](https://github.com/oncleben31)'s [Home Assistant Custom Component Cookiecutter](https://github.com/oncleben31/cookiecutter-homeassistant-custom-component) template.

---

[hacs]: https://hacs.xyz
[hacsbadge]: https://img.shields.io/badge/HACS-Custom-orange.svg?style=for-the-badge
[license-shield]: https://img.shields.io/badge/license-MIT-green.svg?style=for-the-badge
[maintenance-shield]: https://img.shields.io/badge/maintainer-%40antoninj-blue.svg?style=for-the-badge
[pre-commit]: https://github.com/pre-commit/pre-commit
[pre-commit-shield]: https://img.shields.io/badge/pre--commit-enabled-brightgreen?style=for-the-badge
[ruff]: https://github.com/astral-sh/ruff
[ruff-shield]: https://img.shields.io/badge/lint%20%26%20format-ruff-46a7f5.svg?style=for-the-badge
[user_profile]: https://github.com/antoninj
