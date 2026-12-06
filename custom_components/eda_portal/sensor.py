"""Sensoren für Gemeinschaft und Zählpunkte."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfEnergy
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from . import EdaConfigEntry
from .const import DOMAIN, PORTAL_TIMEZONE
from .coordinator import EdaCoordinator, EdaData
from .ids import fixed_id, migrate_entity_id
from .parsing import MeterPoint


@dataclass(frozen=True, kw_only=True)
class EdaSensorDescription(SensorEntityDescription):
    """Beschreibung: Zeitraum + Feld."""

    period: str  # "day", "month", "prev_month", "year", "prev_year", "last_12", "sel" oder "meta"
    field: str
    generation_only: bool = False
    consumption_only: bool = False


def _energy(key: str, period: str, field: str, **kw: Any) -> EdaSensorDescription:
    return EdaSensorDescription(
        key=key, translation_key=key, period=period, field=field,
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=2,
        state_class=SensorStateClass.TOTAL if period == "month" else None,
        **kw,
    )


def _percent(key: str, period: str, field: str, **kw: Any) -> EdaSensorDescription:
    return EdaSensorDescription(
        key=key, translation_key=key, period=period, field=field,
        native_unit_of_measurement=PERCENTAGE, suggested_display_precision=1,
        state_class=SensorStateClass.MEASUREMENT, **kw,
    )


LONG_PERIODS = ("prev_month", "year", "prev_year", "last_12")

COMMUNITY_SENSORS: tuple[EdaSensorDescription, ...] = (
    _energy("community_shared_day", "day", "shared"),
    _energy("community_generation_day", "day", "generation"),
    _energy("community_feed_day", "day", "feed"),
    _energy("community_consumption_day", "day", "consumption"),
    _energy("community_shared_month", "month", "shared"),
    _energy("community_generation_month", "month", "generation"),
    _energy("community_feed_month", "month", "feed"),
    _energy("community_consumption_month", "month", "consumption"),
    _energy("community_grid_month", "month", "grid"),
    _energy("community_shared_prev_month", "prev_month", "shared"),
    _percent("community_own_consumption_rate_month", "month", "own_consumption_rate"),
    _percent("community_autarky_month", "month", "autarky"),
    _percent("community_own_consumption_rate_day", "day", "own_consumption_rate"),
    _percent("community_autarky_day", "day", "autarky"),
    *(_percent(f"community_own_consumption_rate_{p}", p, "own_consumption_rate")
      for p in LONG_PERIODS),
    *(_percent(f"community_autarky_{p}", p, "autarky") for p in LONG_PERIODS),
    *(_energy(f"community_shared_{p}", p, "shared") for p in ("year", "prev_year", "last_12")),
    *(_energy(f"community_{f}_sel", "sel", f) for f in (
        "shared", "generation", "feed", "consumption", "grid", "received")),
    _percent("community_own_consumption_rate_sel", "sel", "own_consumption_rate"),
    _percent("community_autarky_sel", "sel", "autarky"),
    EdaSensorDescription(key="last_data_day", translation_key="last_data_day",
                         period="meta", field="last_day", device_class=SensorDeviceClass.DATE),
)

METERPOINT_SENSORS: tuple[EdaSensorDescription, ...] = (
    _energy("consumption_total_day", "day", "total", consumption_only=True),
    _energy("consumption_grid_day", "day", "grid", consumption_only=True),
    _energy("consumption_eeg_day", "day", "eeg", consumption_only=True),
    _energy("consumption_total_month", "month", "total", consumption_only=True),
    _energy("consumption_grid_month", "month", "grid", consumption_only=True),
    _energy("consumption_eeg_month", "month", "eeg", consumption_only=True),
    _percent("consumption_quote_month", "month", "quote", consumption_only=True),
    *(_energy(f"consumption_{f}_sel", "sel", f, consumption_only=True) for f in ("total", "grid", "eeg")),
    _percent("consumption_quote_sel", "sel", "quote", consumption_only=True),
    *(_percent(f"consumption_quote_{p}", p, "quote", consumption_only=True) for p in LONG_PERIODS),
    _energy("generation_total_day", "day", "total", generation_only=True),
    _energy("generation_grid_day", "day", "grid", generation_only=True),
    _energy("generation_eeg_day", "day", "eeg", generation_only=True),
    _energy("generation_total_month", "month", "total", generation_only=True),
    _energy("generation_grid_month", "month", "grid", generation_only=True),
    _energy("generation_eeg_month", "month", "eeg", generation_only=True),
    _percent("generation_quote_month", "month", "quote", generation_only=True),
    *(_energy(f"generation_{f}_sel", "sel", f, generation_only=True) for f in ("total", "grid", "eeg")),
    _percent("generation_quote_sel", "sel", "quote", generation_only=True),
    *(_percent(f"generation_quote_{p}", p, "quote", generation_only=True) for p in LONG_PERIODS),
    EdaSensorDescription(key="last_data_day", translation_key="last_data_day",
                         period="meta", field="last_day", device_class=SensorDeviceClass.DATE),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: EdaConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    data = coordinator.data
    entities: list[SensorEntity] = [
        CommunitySensor(coordinator, desc) for desc in COMMUNITY_SENSORS
    ]
    for mp in data.meterpoints:
        for desc in METERPOINT_SENSORS:
            if desc.generation_only and not mp.is_generation:
                continue
            if desc.consumption_only and mp.is_generation:
                continue
            entities.append(MeterPointSensor(coordinator, desc, mp))
    migrate_entity_id(hass, "sensor", f"{data.community_id}_dashboard", "dashboard")
    entities.append(DashboardSensor(coordinator))
    async_add_entities(entities)


def _month_start() -> datetime:
    now = dt_util.now(dt_util.get_time_zone(PORTAL_TIMEZONE))
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


class _Base(CoordinatorEntity[EdaCoordinator], SensorEntity):
    entity_description: EdaSensorDescription
    _attr_has_entity_name = True
    _attr_attribution = "Daten: EDA-Portal (inoffiziell)"

    def _block(self) -> dict[str, Any] | None:
        raise NotImplementedError

    @property
    def native_value(self) -> float | date | None:
        block = self._block()
        if block is None:
            return None
        desc = self.entity_description
        if desc.period == "meta":
            return block.get("last_day")
        values = block.get(desc.period)
        return values.get(desc.field) if values else None

    @property
    def last_reset(self) -> datetime | None:
        if self.entity_description.period == "month" and \
                self.entity_description.state_class == SensorStateClass.TOTAL:
            return _month_start()
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        block = self._block()
        if block and self.entity_description.period == "day" and block.get("last_day"):
            return {"datum": block["last_day"].isoformat()}
        month = self.coordinator.data.selected_month
        if self.entity_description.period == "sel" and month:
            return {"monat": f"{month.year}-{month.month:02d}"}
        return None


class CommunitySensor(_Base):
    """Sensor der ganzen Gemeinschaft."""

    def __init__(self, coordinator: EdaCoordinator, desc: EdaSensorDescription) -> None:
        super().__init__(coordinator)
        self.entity_description = desc
        data: EdaData = coordinator.data
        self._attr_unique_id = f"{data.community_id}_{desc.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, data.community_id)},
            name=f"EEG {data.community_name}",
            manufacturer="EDA-Portal",
            model="Energiegemeinschaft",
            serial_number=data.community_ecid,
            entry_type=DeviceEntryType.SERVICE,
            configuration_url="https://prod.eda-portal.at/",
        )

    def _block(self) -> dict[str, Any] | None:
        return self.coordinator.data.summary.get("community")


class MeterPointSensor(_Base):
    """Sensor eines Zählpunkts."""

    def __init__(self, coordinator: EdaCoordinator, desc: EdaSensorDescription, mp: MeterPoint) -> None:
        super().__init__(coordinator)
        self.entity_description = desc
        self._zp = mp.zp
        data: EdaData = coordinator.data
        self._attr_unique_id = f"{mp.zp}_{desc.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, mp.zp)},
            name=mp.name,
            manufacturer="EDA-Portal",
            model="Einspeisezählpunkt" if mp.is_generation else "Verbrauchszählpunkt",
            serial_number=mp.zp,
            via_device=(DOMAIN, data.community_id),
            entry_type=DeviceEntryType.SERVICE,
        )

    def _block(self) -> dict[str, Any] | None:
        return self.coordinator.data.summary.get("meterpoints", {}).get(self._zp)


DASHBOARD_PERIODS = ("month", "prev_month", "year", "prev_year", "last_12")


class DashboardSensor(_Base):
    """Alle Werte für das Dashboard in einer Entität (Attribute), unabhängig von Spracheinstellung."""

    _attr_translation_key = "dashboard"
    _unrecorded_attributes = frozenset(
        {"monat", "letzter_tag", "teilnehmer", "zeitraeume", "own_consumption_rate", "autarky",
         "shared", "generation", "feed", "consumption", "grid", "received"}
    )

    def __init__(self, coordinator: EdaCoordinator) -> None:
        super().__init__(coordinator)
        self.entity_description = EdaSensorDescription(
            key="dashboard", translation_key="dashboard", period="meta", field="last_day")
        data: EdaData = coordinator.data
        self._attr_unique_id = f"{data.community_id}_dashboard"
        self.entity_id = fixed_id("sensor", "dashboard")
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, data.community_id)})

    def _block(self) -> dict[str, Any] | None:
        return self.coordinator.data.summary.get("community")

    @property
    def native_value(self) -> str | None:
        month = self.coordinator.data.selected_month
        return f"{month.year}-{month.month:02d}" if month else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data: EdaData = self.coordinator.data
        community = data.summary.get("community") or {}
        sel = dict(community.get("sel") or {})
        people = []
        for mp in data.meterpoints:
            block = (data.summary.get("meterpoints", {}).get(mp.zp) or {}).get("sel")
            if not block:
                continue
            people.append({
                "name": mp.name,
                "rolle": "erzeuger" if mp.is_generation else "verbraucher",
                "gesamt": block["total"], "netz": block["grid"],
                "eeg": block["eeg"], "quote": block["quote"],
            })
        periods = {
            p: {k: (community.get(p) or {}).get(k)
                for k in ("own_consumption_rate", "autarky", "shared")}
            for p in DASHBOARD_PERIODS
        }
        month = data.selected_month
        return {
            "monat": f"{month.year}-{month.month:02d}" if month else None,
            "letzter_tag": (community.get("last_day").isoformat()
                            if community.get("last_day") else None),
            **sel,
            "teilnehmer": people,
            "zeitraeume": periods,
        }
