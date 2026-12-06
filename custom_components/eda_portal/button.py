"""Tasten zum Blättern durch die Monate."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import EdaConfigEntry
from .coordinator import EdaCoordinator
from .select import community_device


async def async_setup_entry(
    hass: HomeAssistant, entry: EdaConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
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
        self._attr_device_info = community_device(coordinator)

    async def async_press(self) -> None:
        self._coordinator.async_shift_month(self._step)
