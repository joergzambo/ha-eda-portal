"""Feste Entitäts-IDs, damit Dashboards in jeder Sprache gleich funktionieren."""

from __future__ import annotations

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN


def fixed_id(domain: str, key: str) -> str:
    return f"{domain}.sonnenfenster_{key}"


@callback
def migrate_entity_id(hass: HomeAssistant, domain: str, unique_id: str, key: str) -> None:
    """Eine schon angelegte Entität auf die feste ID umbenennen (falls frei)."""
    registry = er.async_get(hass)
    current = registry.async_get_entity_id(domain, DOMAIN, unique_id)
    wanted = fixed_id(domain, key)
    if current and current != wanted and registry.async_get(wanted) is None:
        registry.async_update_entity(current, new_entity_id=wanted)
