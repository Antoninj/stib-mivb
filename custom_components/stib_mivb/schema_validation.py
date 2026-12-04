"""Use Home Assistant's schema validator across supported releases."""

from typing import TYPE_CHECKING

# Home Assistant 2026.9+ aliases voluptuous to Probatio at runtime.
# The development environment uses Probatio types, while older releases use voluptuous.
if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

__all__ = ["vol"]
