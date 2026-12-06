"""Tasten zum Blättern durch die Monate."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import EdaConfigEntry
from .coordinator import EdaCoordinator
from .ids import fixed_id, migrate_entity_id
from .select import community_device


async def async_setup_entry(
    hass: HomeAssistant, entry: EdaConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    for key in ("previous_month", "next_month"):
        migrate_entity_id(hass, "button", f"{coordinator.data.community_id}_{key}", key)
    async_add_entities(
        [
            EdaMonthButton(coordinator, "previous_month", -1),
            EdaMonthButton(coordinator, "next_month", 1),
        ]
    )


class EdaMonthButton(ButtonEntity):
    """Taste: einen Monat zurück oder vor."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: EdaCoordinator, key: str, step: int) -> None:
        self._coordinator = coordinator
        self._step = step
        self._attr_translation_key = key
        self._attr_unique_id = f"{coordinator.data.community_id}_{key}"
        self.entity_id = fixed_id("button", key)
        self._attr_device_info = community_device(coordinator)

    async def async_press(self) -> None:
        self._coordinator.async_shift_month(self._step)
