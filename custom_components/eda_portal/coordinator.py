"""Datenabruf und Statistik-Import."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta, timezone
from typing import Any

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import (
    async_add_external_statistics,
    get_last_statistics,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfEnergy
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import EdaAuthError, EdaClient, EdaError
from .const import (
    CONF_BACKFILL_DAYS,
    CONF_COMMUNITY_ID,
    CONF_SCAN_HOURS,
    CONF_TIMESTAMPS_UTC,
    DEFAULT_BACKFILL_DAYS,
    DEFAULT_SCAN_HOURS,
    DEFAULT_TIMESTAMPS_UTC,
    DOMAIN,
    PORTAL_TIMEZONE,
    STATS_CHUNK_DAYS,
)
from .parsing import (
    MeterPoint,
    MeterPointDays,
    complete_hours,
    daily,
    extract_meterpoints,
    convert_anchor,
    default_month,
    history_start,
    hourly,
    normalize_anchor,
    parse_points,
    period_label,
    period_options,
    selection_range,
    summarize,
)

_LOGGER = logging.getLogger(__name__)

try:  # HA >= 2025.4
    from homeassistant.components.recorder.models import StatisticMeanType

    _MEAN = {"mean_type": StatisticMeanType.NONE}
except ImportError:  # pragma: no cover - ältere Versionen
    _MEAN = {}

# Statistik-Arten pro Zählpunkt: (Schlüssel, Reihe, Name)
CONSUMPTION_STATS = (
    ("bezug_gesamt", "total", "Bezug gesamt"),
    ("bezug_netz", "grid", "Bezug aus dem Netz"),
    ("bezug_eeg", "eeg", "Bezug aus der Gemeinschaft"),
)
GENERATION_STATS = (
    ("erzeugung_gesamt", "total", "Erzeugung gesamt"),
    ("einspeisung_netz", "grid", "Einspeisung ins Netz"),
    ("abgabe_eeg", "eeg", "Abgabe an die Gemeinschaft"),
)
COMMUNITY_STATS = (
    ("erzeugung_gesamt", "generation", "Erzeugung gesamt"),
    ("einspeisung_netz", "feed", "Einspeisung ins Netz"),
    ("geteilt", "shared", "In der Gemeinschaft geteilt"),
    ("verbrauch_gesamt", "consumption", "Verbrauch gesamt"),
    ("bezug_netz", "grid", "Bezug aus dem Netz"),
)


@dataclass
class EdaData:
    """Was die Sensoren lesen."""

    community_id: str
    community_name: str
    community_ecid: str | None
    meterpoints: list[MeterPoint]
    summary: dict[str, Any]
    updated: datetime
    view: str = "month"
    selected: date | None = None
    options: list[date] = field(default_factory=list)
    label: str | None = None

    @property
    def selected_month(self) -> date | None:
        """Nur sinnvoll in der Monatsansicht (Kompatibilität)."""
        return self.selected if self.view == "month" else None


def slug(text: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in text.lower()).strip("_")


class EdaCoordinator(DataUpdateCoordinator[EdaData]):
    """Holt die Daten alle paar Stunden."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: EdaClient) -> None:
        hours = entry.options.get(CONF_SCAN_HOURS, DEFAULT_SCAN_HOURS)
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(hours=hours),
        )
        self.client = client
        self.community_id: str = entry.data[CONF_COMMUNITY_ID]
        self._utc = entry.options.get(CONF_TIMESTAMPS_UTC, DEFAULT_TIMESTAMPS_UTC)
        self._backfill_days = entry.options.get(CONF_BACKFILL_DAYS, DEFAULT_BACKFILL_DAYS)
        self._portal_tz = dt_util.get_time_zone(PORTAL_TIMEZONE)
        self._stats_task: asyncio.Task | None = None
        self.view: str = "month"
        self.selected: date | None = None
        self._days: dict[str, MeterPointDays] = {}
        self._meterpoints: list[MeterPoint] = []
        # "range": mehrtägige Viertelstunden-Abfragen funktionieren, "day": nur tageweise
        self._qh_mode: str | None = None

    # ------------------------------------------------------------------ Abruf

    async def _async_update_data(self) -> EdaData:
        try:
            details = await self.client.community(self.community_id)
            meterpoints = extract_meterpoints(details)
            today = dt_util.now(self._portal_tz).date()
            start = history_start(today)

            days: dict[str, MeterPointDays] = {}
            for mp in meterpoints:
                total = await self._day_series(mp.zp, "g", start, today)
                grid = await self._day_series(mp.zp, "p", start, today)
                days[mp.zp] = MeterPointDays(daily(parse_points(total)), daily(parse_points(grid)))
            self._days = days
            self._meterpoints = meterpoints
            if self.selected is None:
                self.selected = default_month(today)
            summary = self._summary(today)
        except EdaAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except EdaError as err:
            raise UpdateFailed(str(err)) from err

        data = EdaData(
            community_id=self.community_id,
            community_name=str(details.get("name") or self.community_id),
            community_ecid=details.get("ecid"),
            meterpoints=meterpoints,
            summary=summary,
            updated=dt_util.utcnow(),
            view=self.view,
            selected=self.selected,
            options=period_options(self.view, today),
            label=period_label(self.view, self.selected),
        )

        # Statistik läuft im Hintergrund, damit der erste Start nicht blockiert
        if self._stats_task is None or self._stats_task.done():
            self._stats_task = self.config_entry.async_create_background_task(
                self.hass, self._safe_import(data), f"{DOMAIN}_statistics"
            )
        return data

    def _today(self) -> date:
        return dt_util.now(self._portal_tz).date()

    def _summary(self, today: date) -> dict[str, Any]:
        rng = selection_range(self.view, self.selected, today)
        return summarize(self._meterpoints, self._days, today, sel_range=rng)

    @callback
    def _recompute(self) -> None:
        today = self._today()
        self.async_set_updated_data(replace(
            self.data,
            summary=self._summary(today),
            view=self.view,
            selected=self.selected,
            options=period_options(self.view, today),
            label=period_label(self.view, self.selected),
        ))

    @callback
    def async_set_selection(self, view: str, anchor: date) -> None:
        """Ansicht und Zeitraum setzen und neu rechnen (ohne neue Abfrage)."""
        if self.data is None:
            return
        anchor = normalize_anchor(view, anchor)
        if anchor not in period_options(view, self._today()):
            return
        self.view, self.selected = view, anchor
        self._recompute()

    @callback
    def async_set_view(self, view: str) -> None:
        """Ansicht (Tag/Monat/Jahr) wechseln und den Zeitraum sinnvoll mitnehmen."""
        if self.data is None or self.selected is None or view == self.view:
            return
        today = self._today()
        anchor = convert_anchor(self.view, view, self.selected, today)
        self.async_set_selection(view, anchor)

    @callback
    def async_shift(self, step: int) -> None:
        """Einen Tag, Monat oder ein Jahr vor oder zurück, an den Rändern stehen bleiben."""
        if self.data is None or self.selected is None:
            return
        options = self.data.options
        if self.selected in options:
            idx = options.index(self.selected) + step
            if 0 <= idx < len(options):
                self.async_set_selection(self.view, options[idx])

    async def _safe_import(self, data: EdaData) -> None:
        try:
            await self._import_statistics(data)
        except EdaAuthError:
            self.config_entry.async_start_reauth(self.hass)
        except Exception:  # Statistik darf die Sensoren nicht beeinträchtigen
            _LOGGER.exception("Import der Langzeitstatistiken fehlgeschlagen")

    # ------------------------------------------------------------- Statistik

    def _stat_id(self, owner: str, key: str) -> str:
        return f"{DOMAIN}:{slug(owner)}_{key}"

    async def _last_stat(self, statistic_id: str) -> tuple[datetime | None, float]:
        last = await get_instance(self.hass).async_add_executor_job(
            get_last_statistics, self.hass, 1, statistic_id, True, {"sum"}
        )
        rows = last.get(statistic_id) if last else None
        if not rows:
            return None, 0.0
        row = rows[0]
        start = row["start"]
        if isinstance(start, (int, float)):
            start = datetime.fromtimestamp(start, tz=timezone.utc)
        return start, float(row.get("sum") or 0.0)

    def _to_utc(self, naive: datetime) -> datetime:
        if naive.tzinfo is not None:
            return naive.astimezone(timezone.utc)
        tz = timezone.utc if self._utc else self._portal_tz
        return naive.replace(tzinfo=tz).astimezone(timezone.utc)

    async def _import_statistics(self, data: EdaData) -> None:
        mps = data.meterpoints
        if not mps:
            return
        owners = {mp.zp: (GENERATION_STATS if mp.is_generation else CONSUMPTION_STATS) for mp in mps}
        community_owner = data.community_ecid or data.community_name

        # Stand der bestehenden Statistiken
        last: dict[str, tuple[datetime | None, float]] = {}
        for zp, kinds in owners.items():
            for key, _, _ in kinds:
                sid = self._stat_id(zp, key)
                last[sid] = await self._last_stat(sid)
        for key, _, _ in COMMUNITY_STATS:
            sid = self._stat_id(community_owner, key)
            last[sid] = await self._last_stat(sid)

        today = dt_util.now(self._portal_tz).date()
        known = [t for t, _ in last.values() if t is not None]
        if len(known) == len(last):
            oldest = min(known)
            fetch_start = dt_util.as_local(oldest).date()
        else:
            fetch_start = today - timedelta(days=self._backfill_days)
        fetch_end = today - timedelta(days=1)
        if fetch_start > fetch_end:
            return

        # Viertelstunden laden und zu Stunden zusammenfassen (UTC)
        hours: dict[str, dict[str, dict[datetime, tuple[float, bool, int]]]] = {}
        for mp in mps:
            parts = {}
            for part in ("g", "p"):
                pts = []
                chunk_start = fetch_start
                while chunk_start <= fetch_end:
                    chunk_end = min(chunk_start + timedelta(days=STATS_CHUNK_DAYS - 1), fetch_end)
                    pts.extend(await self._quarter_hours(mp.zp, part, chunk_start, chunk_end))
                    chunk_start = chunk_end + timedelta(days=1)
                for p in pts:
                    p.time = self._to_utc(p.time)
                parts[part] = hourly(pts)
            total, grid = parts["g"], parts["p"]
            eeg = {
                h: (max(total[h][0] - grid[h][0], 0.0), total[h][1] and grid[h][1],
                    min(total[h][2], grid[h][2]))
                for h in total if h in grid
            }
            hours[mp.zp] = {"total": total, "grid": grid, "eeg": eeg}

        # Gemeinschaft als Summe der Zählpunkte
        comm: dict[str, dict[datetime, tuple[float, bool, int]]] = {
            k: {} for k in ("generation", "feed", "shared", "consumption", "grid")}
        all_hours = set().union(*(h["total"].keys() for h in hours.values()))
        for h in all_hours:
            acc = {k: [0.0, True, 4] for k in comm}
            for mp in mps:
                series = hours[mp.zp]
                for src, dst in (("total", "generation" if mp.is_generation else "consumption"),
                                 ("grid", "feed" if mp.is_generation else "grid")):
                    val = series[src].get(h)
                    if val is None:
                        acc[dst][1] = False
                        acc[dst][2] = 0
                    else:
                        acc[dst][0] += val[0]
                        acc[dst][1] = acc[dst][1] and val[1]
                        acc[dst][2] = min(acc[dst][2], val[2])
            gen, feed = acc["generation"], acc["feed"]
            acc["shared"] = [max(gen[0] - feed[0], 0.0), gen[1] and feed[1], min(gen[2], feed[2])]
            for k in comm:
                comm[k][h] = tuple(acc[k])  # type: ignore[assignment]

        # Schreiben
        for mp in mps:
            for key, series, label in owners[mp.zp]:
                self._write(self._stat_id(mp.zp, key), f"{mp.name} – {label}",
                            hours[mp.zp][series], last[self._stat_id(mp.zp, key)])
        for key, series, label in COMMUNITY_STATS:
            sid = self._stat_id(community_owner, key)
            self._write(sid, f"EEG {data.community_name} – {label}", comm[series], last[sid])

    async def _day_series(self, zp: str, part: str, start: date, end: date) -> list:
        """Tageswerte über einen langen Zeitraum; bei Fehler in Blöcken zu je 92 Tagen."""
        try:
            return await self.client.meterpoint_series(
                self.community_id, zp, part, start, end, "day")
        except EdaAuthError:
            raise
        except EdaError:
            _LOGGER.debug("Langer Zeitraum für %s abgelehnt, hole in Blöcken", zp)
        rows: list = []
        chunk_start = start
        while chunk_start <= end:
            chunk_end = min(chunk_start + timedelta(days=91), end)
            rows.extend(await self.client.meterpoint_series(
                self.community_id, zp, part, chunk_start, chunk_end, "day"))
            chunk_start = chunk_end + timedelta(days=1)
        return rows

    async def _quarter_hours(self, zp: str, part: str, start: date, end: date) -> list:
        """Viertelstunden für einen Zeitraum; fällt auf Einzeltage zurück, falls das
        Portal bei mehrtägigen Abfragen weniger Werte liefert."""
        n_days = (end - start).days + 1
        pts: list = []
        if self._qh_mode != "day" or n_days == 1:
            raw = await self.client.meterpoint_series(
                self.community_id, zp, part, start, end, "quarterHour")
            pts = parse_points(raw)
            if n_days == 1 or self._qh_mode == "range":
                return pts
            if len({p.time.date() for p in pts}) > 1:
                self._qh_mode = "range"
                return pts
        # Mehrtägige Abfrage lieferte höchstens einen Tag: tageweise probieren
        result = []
        day = start
        while day <= end:
            raw = await self.client.meterpoint_series(
                self.community_id, zp, part, day, day, "quarterHour")
            result.extend(parse_points(raw))
            day += timedelta(days=1)
        if len({p.time.date() for p in result}) > len({p.time.date() for p in pts}):
            if self._qh_mode != "day":
                _LOGGER.info("Portal liefert Viertelstunden nur tageweise, frage künftig je Tag ab")
            self._qh_mode = "day"
            return result
        return pts

    def _write(self, statistic_id: str, name: str,
               data: dict[datetime, tuple[float, bool, int]],
               last: tuple[datetime | None, float]) -> None:
        last_start, running = last
        rows = complete_hours(data, last_start)
        if not rows:
            return
        stats = []
        for start, value in rows:
            running += value
            stats.append({"start": start, "state": value, "sum": round(running, 6)})
        metadata = {
            "has_mean": False,
            "has_sum": True,
            "name": name,
            "source": DOMAIN,
            "statistic_id": statistic_id,
            "unit_of_measurement": UnitOfEnergy.KILO_WATT_HOUR,
            "unit_class": "energy",
            **_MEAN,
        }
        async_add_external_statistics(self.hass, metadata, stats)  # type: ignore[arg-type]
        _LOGGER.debug("%s: %d Stunden importiert", statistic_id, len(stats))
