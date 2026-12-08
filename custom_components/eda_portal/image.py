"""Energiefluss als Bild-Entität (für die Bildkarte im Dashboard)."""

from __future__ import annotations

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from . import EdaConfigEntry
from .coordinator import EdaCoordinator
from .ids import fixed_id, migrate_entity_id
from .sankey import build_full_sankey_svg, build_sankey_svg
from .select import community_device


async def async_setup_entry(
    hass: HomeAssistant, entry: EdaConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    for key in ("sankey", "sankey_total", "sankey_year"):
        migrate_entity_id(hass, "image", f"{coordinator.data.community_id}_{key}", key)
    async_add_entities([EdaSankeyImage(coordinator, hass, "sankey"),
                        EdaSankeyImage(coordinator, hass, "sankey_total"),
                        EdaSankeyImage(coordinator, hass, "sankey_year")])


class EdaSankeyImage(CoordinatorEntity[EdaCoordinator], ImageEntity):
    """Sankey-Grafik des gewählten Monats (Gemeinschaft oder Gesamtfluss inkl. Netzbezug)."""

    _attr_has_entity_name = True
    _attr_content_type = "image/svg+xml"

    def __init__(self, coordinator: EdaCoordinator, hass: HomeAssistant, key: str) -> None:
        CoordinatorEntity.__init__(self, coordinator)
        ImageEntity.__init__(self, hass)
        self._full = key == "sankey_total"
        self._period = "year" if key == "sankey_year" else "sel"
        self._attr_translation_key = key
        self._attr_unique_id = f"{coordinator.data.community_id}_{key}"
        self.entity_id = fixed_id("image", key)
        self._attr_device_info = community_device(coordinator)
        self._attr_image_last_updated = dt_util.utcnow()

    @callback
    def _handle_coordinator_update(self) -> None:
        self._attr_image_last_updated = dt_util.utcnow()
        self.async_write_ha_state()

    async def async_image(self) -> bytes | None:
        data = self.coordinator.data
        summary = data.summary.get("meterpoints", {})
        label = data.label if self._period == "sel" else None
        producers, consumers = [], []
        grid_import = 0.0
        for mp in data.meterpoints:
            block = (summary.get(mp.zp) or {}).get(self._period)
            if not block:
                continue
            if mp.is_generation:
                producers.append({"name": mp.name, "total": block["total"],
                                  "eeg": block["eeg"], "grid": block["grid"]})
            else:
                consumers.append({"name": mp.name, "eeg": block["eeg"],
                                  "total": block["total"], "grid": block["grid"]})
                grid_import += block["grid"]
        if self._full:
            return build_full_sankey_svg(producers, consumers, label).encode("utf-8")
        return build_sankey_svg(producers, consumers, grid_import, label).encode("utf-8")
