"""Monatsauswahl: bestimmt, welchen Monat die „gewählter Monat“-Sensoren zeigen."""

from __future__ import annotations

from datetime import date

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import EdaConfigEntry
from .const import DOMAIN
from .coordinator import EdaCoordinator
from .ids import fixed_id, migrate_entity_id


def month_label(month: date) -> str:
    return f"{month.year}-{month.month:02d}"


def community_device(coordinator: EdaCoordinator) -> DeviceInfo:
    data = coordinator.data
    return DeviceInfo(
        identifiers={(DOMAIN, data.community_id)},
        name=f"EEG {data.community_name}",
        manufacturer="EDA-Portal",
        model="Energiegemeinschaft",
        serial_number=data.community_ecid,
        entry_type=DeviceEntryType.SERVICE,
        configuration_url="https://prod.eda-portal.at/",
    )


async def async_setup_entry(
    hass: HomeAssistant, entry: EdaConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    migrate_entity_id(hass, "select", f"{coordinator.data.community_id}_month", "month")
    async_add_entities([EdaMonthSelect(coordinator)])


class EdaMonthSelect(CoordinatorEntity[EdaCoordinator], SelectEntity, RestoreEntity):
    """Auswahl des Monats, z. B. „2026-11“."""

    _attr_has_entity_name = True
    _attr_translation_key = "month"

    def __init__(self, coordinator: EdaCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.data.community_id}_month"
        self.entity_id = fixed_id("select", "month")
        self._attr_device_info = community_device(coordinator)

    @property
    def options(self) -> list[str]:
        return [month_label(m) for m in reversed(self.coordinator.data.months)]

    @property
    def current_option(self) -> str | None:
        month = self.coordinator.data.selected_month
        return month_label(month) if month else None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None:
            for month in self.coordinator.data.months:
                if month_label(month) == last.state:
                    self.coordinator.async_set_month(month)
                    break

    async def async_select_option(self, option: str) -> None:
        for month in self.coordinator.data.months:
            if month_label(month) == option:
                self.coordinator.async_set_month(month)
                return

    @callback
    def _handle_coordinator_update(self) -> None:
        self.async_write_ha_state()
