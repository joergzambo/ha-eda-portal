"""Tasten zum Blättern durch Tage, Monate oder Jahre."""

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
    for old, key in (("previous_month", "previous"), ("next_month", "next")):
        migrate_entity_id(hass, "button", f"{coordinator.data.community_id}_{old}", key)
    async_add_entities([EdaShiftButton(coordinator, "previous", -1, "previous_month"),
                        EdaShiftButton(coordinator, "next", 1, "next_month")])


class EdaShiftButton(ButtonEntity):
    """Taste: einen Tag, Monat oder ein Jahr zurück oder vor (je nach Ansicht)."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: EdaCoordinator, key: str, step: int, uid: str) -> None:
        self._coordinator = coordinator
        self._step = step
        self._attr_translation_key = key
        self._attr_unique_id = f"{coordinator.data.community_id}_{uid}"
        self.entity_id = fixed_id("button", key)
        self._attr_device_info = community_device(coordinator)

    async def async_press(self) -> None:
        self._coordinator.async_shift(self._step)
