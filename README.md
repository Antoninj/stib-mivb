# STIB-MIVB

[![License][license-shield]](LICENSE)
[![pre-commit][pre-commit-shield]][pre-commit]
[![Ruff][ruff-shield]][ruff]
[![hacs][hacsbadge]][hacs]
[![Project Maintenance][maintenance-shield]][user_profile]

Custom Home Assistant integration for STIB-MIVB transit data.

This repository is still in early development. The current codebase is being cleaned up before the first real integration behavior is implemented.

## Development

This project uses [uv](https://docs.astral.sh/uv/) for local dependency management.

```bash
uv sync
uv run pre-commit run --all-files
uv run pytest
```

## HACS

The repository is structured as a HACS custom integration under `custom_components/stib_mivb`.

The integration is not ready for general use yet.

## Contributing

If you want to contribute to this please read the [Contribution guidelines](CONTRIBUTING.md)

## Credits

This project was generated from [@oncleben31](https://github.com/oncleben31)'s [Home Assistant Custom Component Cookiecutter](https://github.com/oncleben31/cookiecutter-homeassistant-custom-component) template.

---

[hacs]: https://hacs.xyz
[hacsbadge]: https://img.shields.io/badge/HACS-Custom-orange.svg?style=for-the-badge
[license-shield]: https://img.shields.io/github/license/antoninj/stib-mivb.svg?style=for-the-badge
[maintenance-shield]: https://img.shields.io/badge/maintainer-%40antoninj-blue.svg?style=for-the-badge
[pre-commit]: https://github.com/pre-commit/pre-commit
[pre-commit-shield]: https://img.shields.io/badge/pre--commit-enabled-brightgreen?style=for-the-badge
[ruff]: https://github.com/astral-sh/ruff
[ruff-shield]: https://img.shields.io/badge/lint%20%26%20format-ruff-46a7f5.svg?style=for-the-badge
[user_profile]: https://github.com/antoninj
