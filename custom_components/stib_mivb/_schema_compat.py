"""Use the schema library provided by Home Assistant."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import probatio as vol
else:
    # Home Assistant 2026.9+ aliases this import to Probatio at startup.
    # Earlier supported versions provide Voluptuous directly.
    import voluptuous as vol

__all__ = ["vol"]
