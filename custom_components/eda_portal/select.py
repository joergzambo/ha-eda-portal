"""Auswahl von Ansicht (Tag/Monat/Jahr) und Zeitraum für die „gewählter Zeitraum“-Sensoren."""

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
from .parsing import VIEWS, parse_period_label, period_label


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
    # frühere Monatsauswahl wird zur Zeitraumauswahl
    migrate_entity_id(hass, "select", f"{coordinator.data.community_id}_month", "period")
    async_add_entities([EdaViewSelect(coordinator), EdaPeriodSelect(coordinator)])


class EdaViewSelect(CoordinatorEntity[EdaCoordinator], SelectEntity, RestoreEntity):
    """Ansicht: Tag, Monat oder Jahr."""

    _attr_has_entity_name = True
    _attr_translation_key = "view"
    _attr_options = list(VIEWS)

    def __init__(self, coordinator: EdaCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.data.community_id}_view"
        self.entity_id = fixed_id("select", "view")
        self._attr_device_info = community_device(coordinator)

    @property
    def current_option(self) -> str:
        return self.coordinator.data.view

    async def async_select_option(self, option: str) -> None:
        self.coordinator.async_set_view(option)

    @callback
    def _handle_coordinator_update(self) -> None:
        self.async_write_ha_state()


class EdaPeriodSelect(CoordinatorEntity[EdaCoordinator], SelectEntity, RestoreEntity):
    """Zeitraum innerhalb der Ansicht, z. B. „2026-12-07“, „2026-11“ oder „2026“."""

    _attr_has_entity_name = True
    _attr_translation_key = "period"

    def __init__(self, coordinator: EdaCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.data.community_id}_month"
        self.entity_id = fixed_id("select", "period")
        self._attr_device_info = community_device(coordinator)

    @property
    def options(self) -> list[str]:
        data = self.coordinator.data
        return [period_label(data.view, d) for d in reversed(data.options)]

    @property
    def current_option(self) -> str | None:
        data = self.coordinator.data
        return data.label

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None:
            await self.async_select_option(last.state)

    async def async_select_option(self, option: str) -> None:
        parsed = parse_period_label(option)
        if parsed:
            self.coordinator.async_set_selection(*parsed)

    @callback
    def _handle_coordinator_update(self) -> None:
        self.async_write_ha_state()
