# STIB-MIVB

<!-- ha-marketplace:exclude-start -->

[![License][license-shield]](LICENSE)
[![pre-commit][pre-commit-shield]][pre-commit]
[![Ruff][ruff-shield]][ruff]
[![Project Maintenance][maintenance-shield]][user_profile]

<!-- ha-marketplace:exclude-end -->

Custom Home Assistant integration for STIB-MIVB transit data.

This integration creates Home Assistant sensors for Brussels STIB-MIVB departures
and exposes services for ad hoc stop, line, and waiting-time queries.

## Requirements

- Home Assistant 2026.12.0 or later.
- An API key from the [Belgian Mobility developer portal][api-portal] with access
  to the STIB-MIVB datasets.

<!-- ha-marketplace:exclude-start -->

## Install from the Marketplace

[![Open STIB-MIVB in your Home Assistant Marketplace][marketplace-badge]][marketplace-link]

Open the repository with the button above. If it is outside the default catalog,
connect GitHub under **Settings → Marketplace** when prompted and add it as a
custom repository. Select **Install**.

For a manual installation, copy `custom_components/stib_mivb` from the latest
release into the `custom_components` folder in your Home Assistant configuration
directory and restart Home Assistant.

<!-- ha-marketplace:exclude-end -->

## Setup

1. In Home Assistant, go to **Settings → Devices & services → Add integration**
   and select **STIB-MIVB**.
2. Enter your Belgian Mobility API key.
3. Choose a line, direction, and stop for your first departure monitor.
4. Confirm the sensor name, destination filter, and number of departures to keep.
5. Add more monitors or finish setup.

If guided setup can't load the stop list, use the manual form to enter a sensor
name and STIB-MIVB stop ID. You can also enter a line ID and destination filter.

If a previously working API key is rejected, go to **Settings → System →
Repairs**, open **STIB-MIVB API key rejected**, and enter a replacement key.

## Sensors

Each configured monitor creates one sensor. The sensor state is the number of
minutes until the next matching departure. A destination filter matches part
of the destination name regardless of case. If no departure matches, the sensor
is `unknown` and its departure list is empty.

Sensor attributes include:

- `stop_id`
- `stop_name`
- `line_id`
- `destination`
- `expected_arrival`
- `departures`

Existing monitors can be removed or edited from the integration options flow.
See the [user guide][user-guide] for monitor setup and troubleshooting.

## Services

The integration registers these response-only services:

- `stib_mivb.get_waiting_times`
- `stib_mivb.get_stop_details`
- `stib_mivb.get_stops_by_line`

These services can be used for ad hoc discovery or automations without creating
a persistent sensor.

## Data source

Departure data comes from STIB-MIVB via the [Belgian Mobility Open Data Portal][data-portal].

<!-- ha-marketplace:exclude-start -->

## Development

This project uses [uv](https://docs.astral.sh/uv/) for local dependency management.

```bash
uv sync
uv run pre-commit run --all-files
uv run pytest
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for the local development workflow and
[docs/](docs/) for longer-form integration notes.

<!-- ha-marketplace:exclude-end -->

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE).

## Credits

This project was generated from [@oncleben31](https://github.com/oncleben31)'s [Home Assistant Custom Component Cookiecutter](https://github.com/oncleben31/cookiecutter-homeassistant-custom-component) template.

---

[api-portal]: https://api-management-opendata-production.developer.azure-api.net/signin
[data-portal]: https://data.belgianmobility.io/en/data.html?agency=stibmivb
[marketplace-badge]: https://my.home-assistant.io/badges/marketplace_repository.svg
[marketplace-link]: https://my.home-assistant.io/redirect/marketplace_repository/?owner=Antoninj&repository=stib-mivb&category=integration
[license-shield]: https://img.shields.io/badge/license-MIT-green.svg?style=for-the-badge
[maintenance-shield]: https://img.shields.io/badge/maintainer-%40antoninj-blue.svg?style=for-the-badge
[pre-commit]: https://github.com/pre-commit/pre-commit
[pre-commit-shield]: https://img.shields.io/badge/pre--commit-enabled-brightgreen?style=for-the-badge
[ruff]: https://github.com/astral-sh/ruff
[ruff-shield]: https://img.shields.io/badge/lint%20%26%20format-ruff-46a7f5.svg?style=for-the-badge
[user_profile]: https://github.com/antoninj
[user-guide]: https://github.com/Antoninj/stib-mivb/blob/master/docs/README.md
