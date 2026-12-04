set shell := ["bash", "-eu", "-o", "pipefail", "-c"]

default:
    just --list

lint:
    uv run ruff check custom_components tests

format:
    uv run ruff format custom_components tests

typecheck:
    uv run ty check

test:
    uv run pytest --timeout=9 --durations=10 -n auto -p no:sugar tests

pre-commit:
    uv run pre-commit run --all-files --show-diff-on-failure --color=always

check: pre-commit test
