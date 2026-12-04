"""Use the schema types provided by the running Home Assistant version."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import probatio as vol
else:
    # Home Assistant aliases voluptuous to Probatio starting with 2026.9.
    import voluptuous as vol

__all__ = ["vol"]
