# Contribution Guide

Contributions are welcome. This integration is still early in development, so
small, focused pull requests are easiest to review.

## Non-code Contributions

You can help by:

- Opening issues for reproducible bugs.
- Sharing STIB-MIVB stop, line, or destination cases that do not behave as
  expected.
- Improving documentation for setup or troubleshooting.

## Development

This project uses [uv](https://docs.astral.sh/uv/) for dependency management.

```bash
uv sync
```

For local Home Assistant testing, mount the integration directory into your
Home Assistant config folder:

```yaml
services:
  homeassistant:
    image: ghcr.io/home-assistant/home-assistant:stable
    volumes:
      - ./config:/config
      - ./custom_components/stib_mivb:/config/custom_components/stib_mivb
    ports:
      - 8123:8123
```

## Useful Commands

Common development commands are defined in the `justfile`:

```bash
just lint
just format
just typecheck
just test
just check
```

## Pull Requests

Before opening a pull request, run:

```bash
uv run pre-commit run --all-files --show-diff-on-failure --color=always
uv run pytest --timeout=9 --durations=10 -n auto -p no:sugar tests
```

Keep changes scoped to one behavior or maintenance task where possible.

## Marketplace Releases

1. Update the version in the integration manifest, `const.py`, and
   `pyproject.toml`, then regenerate `uv.lock` with `uv lock`. Keep the
   minimum Home Assistant version in `hacs.json` and the README in sync.
2. On the public repository, verify that HACS and Hassfest pass for the release
   commit. The HACS workflow runs all checks once the repository is public.
3. Publish a full GitHub release with a tag matching the integration manifest.
4. Verify that the Marketplace link in the README opens the repository and that
   the released integration can be installed and configured.
5. For inclusion in the default catalog, follow the
   [Marketplace catalog guide](https://contributors.home-assistant.io/marketplace/guides/catalog/).
   Add `Antoninj/stib-mivb` to the sorted `integration` list in your fork of
   `hacs/default`. Include links to the release and the passing HACS and Hassfest runs.
