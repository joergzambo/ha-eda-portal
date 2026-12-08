"""Reine Datenaufbereitung ohne Home-Assistant-Abhängigkeiten (gut testbar)."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

from .const import DIRECTION_CONSUMPTION, DIRECTION_GENERATION

ZP_PATTERN = re.compile(r"AT\d{4}\w{20,}")


@dataclass
class Point:
    """Ein Messwert des Portals."""

    time: datetime
    value: float
    valid: bool


@dataclass
class MeterPoint:
    """Ein Zählpunkt der Gemeinschaft."""

    zp: str
    name: str
    direction: str
    internal_id: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def is_generation(self) -> bool:
        return self.direction == DIRECTION_GENERATION


def parse_datetime(raw: str) -> datetime:
    """Zeitstempel des Portals lesen (meist ohne Zeitzone, z. B. 2026-11-26T00:00:00)."""
    text = raw.strip().replace("Z", "+00:00")
    if len(text) == 10:
        text += "T00:00:00"
    return datetime.fromisoformat(text)


def parse_points(raw: Iterable[Any] | None) -> list[Point]:
    """Reihen in beiden bekannten Formaten lesen.

    - Zählpunkt-Endpunkt: [[datum, wert, methode], ...]
    - Gemeinschafts-Endpunkt: [{"date":..., "value":..., "methods":...}, ...]
    Methode None bedeutet: Wert fehlt noch (z. B. Netzbetreiber hat noch nicht geliefert).
    """
    points: list[Point] = []
    for item in raw or []:
        if isinstance(item, dict):
            ts, value, method = item.get("date"), item.get("value"), item.get("methods")
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            ts, value = item[0], item[1]
            method = item[2] if len(item) > 2 else "unknown"
        else:
            continue
        if not ts:
            continue
        try:
            when = parse_datetime(str(ts))
            val = float(value or 0)
        except (TypeError, ValueError):
            continue
        points.append(Point(when, val, method is not None))
    points.sort(key=lambda p: p.time)
    return points


def daily(points: Iterable[Point]) -> dict[date, tuple[float, bool]]:
    """Tageswerte: Datum -> (Wert, gültig)."""
    out: dict[date, tuple[float, bool]] = {}
    for p in points:
        d = p.time.date()
        val, ok = out.get(d, (0.0, True))
        out[d] = (val + p.value, ok and p.valid)
    return out


def hourly(points: Iterable[Point]) -> dict[datetime, tuple[float, bool, int]]:
    """Viertelstunden zu Stunden summieren: Stundenbeginn -> (Summe, alle gültig, Anzahl)."""
    out: dict[datetime, tuple[float, bool, int]] = {}
    for p in points:
        h = p.time.replace(minute=0, second=0, microsecond=0)
        val, ok, n = out.get(h, (0.0, True, 0))
        out[h] = (val + p.value, ok and p.valid, n + 1)
    return out


def complete_hours(
    data: dict[datetime, tuple[float, bool, int]], after: datetime | None
) -> list[tuple[datetime, float]]:
    """Lückenlose, vollständige Stunden ab `after` (exklusiv) liefern.

    Bricht bei der ersten fehlenden oder unvollständigen Stunde ab, damit
    Lücken später nachgefüllt werden können, statt sie dauerhaft zu überspringen.
    """
    hours = sorted(h for h in data if after is None or h > after)
    result: list[tuple[datetime, float]] = []
    expected = hours[0] if hours else None
    if after is not None:
        expected = after + timedelta(hours=1)
    for h in hours:
        if expected is not None and h != expected:
            break
        val, ok, n = data[h]
        if not ok or n < 4:
            break
        result.append((h, round(val, 6)))
        expected = h + timedelta(hours=1)
    return result


def extract_meterpoints(community: dict[str, Any]) -> list[MeterPoint]:
    """Zählpunkte aus den Gemeinschaftsdetails holen."""
    result: list[MeterPoint] = []
    for mp in community.get("meterpoints") or []:
        if not isinstance(mp, dict):
            continue
        if str(mp.get("ecState") or "").lower() in ("removed", "deleted", "rejected", "revoked"):
            continue
        zp = None
        for key in ("meteringPointId", "meterPointNumber", "number", "name"):
            val = mp.get(key)
            if isinstance(val, str) and ZP_PATTERN.fullmatch(val):
                zp = val
                break
        if zp is None:
            for val in mp.values():
                if isinstance(val, str) and ZP_PATTERN.fullmatch(val):
                    zp = val
                    break
        if zp is None:
            continue
        direction = str(mp.get("energyDirection") or mp.get("type") or "").lower()
        if direction not in (DIRECTION_CONSUMPTION, DIRECTION_GENERATION):
            direction = DIRECTION_GENERATION if zp.endswith("E") else DIRECTION_CONSUMPTION
        name = mp.get("alternativeName") or mp.get("alternateName") or zp
        result.append(MeterPoint(zp=zp, name=str(name), direction=direction,
                                 internal_id=mp.get("id")))
    return result


@dataclass
class MeterPointDays:
    """Tageswerte eines Zählpunkts: Gesamt und Netzanteil (Gemeinschaft = Differenz)."""

    total: dict[date, tuple[float, bool]]
    grid: dict[date, tuple[float, bool]]

    def valid_days(self) -> set[date]:
        return {d for d, (_, ok) in self.total.items() if ok and self.grid.get(d, (0, False))[1]}

    def values(self, day: date) -> tuple[float, float, float]:
        total = self.total.get(day, (0.0, False))[0]
        grid = self.grid.get(day, (0.0, False))[0]
        return total, grid, max(total - grid, 0.0)

    def sums(self, start: date, end: date) -> tuple[float, float, float]:
        t = g = 0.0
        for d in self.valid_days():
            if start <= d <= end:
                total, grid, _ = self.values(d)
                t += total
                g += grid
        return t, g, max(t - g, 0.0)


def month_range(first: date, today: date) -> tuple[date, date]:
    """Tage eines Monats, höchstens bis gestern (für den laufenden Monat)."""
    nxt = (first.replace(day=28) + timedelta(days=4)).replace(day=1)
    return first, min(nxt - timedelta(days=1), today - timedelta(days=1))


def available_months(today: date) -> list[date]:
    """Monatsersten vom Beginn der Historie bis zum laufenden Monat."""
    out: list[date] = []
    cur = history_start(today)
    while cur <= today.replace(day=1):
        out.append(cur)
        cur = (cur.replace(day=28) + timedelta(days=4)).replace(day=1)
    return out


def default_month(today: date) -> date:
    """Standardmäßig der letzte volle Monat."""
    return (today.replace(day=1) - timedelta(days=1)).replace(day=1)


VIEWS = ("day", "month", "year")


def selection_range(view: str, anchor: date, today: date) -> tuple[date, date]:
    """Zeitraum der Auswahl: Tag, Monat (erster des Monats) oder Jahr, höchstens bis gestern."""
    yesterday = today - timedelta(days=1)
    if view == "day":
        return anchor, anchor
    if view == "year":
        return date(anchor.year, 1, 1), min(date(anchor.year, 12, 31), yesterday)
    return month_range(anchor.replace(day=1), today)


def normalize_anchor(view: str, anchor: date) -> date:
    """Ankerdatum passend zur Ansicht: Monatserster bzw. Jahresanfang bzw. der Tag selbst."""
    if view == "year":
        return date(anchor.year, 1, 1)
    if view == "month":
        return anchor.replace(day=1)
    return anchor


def period_label(view: str, anchor: date) -> str:
    """Bezeichnung: 2026-12-07, 2026-11 oder 2026."""
    if view == "day":
        return anchor.isoformat()
    if view == "year":
        return str(anchor.year)
    return f"{anchor.year}-{anchor.month:02d}"


def parse_period_label(label: str) -> tuple[str, date] | None:
    """Umkehrung von `period_label`; None bei ungültigem Text."""
    try:
        if len(label) == 10:
            return "day", date.fromisoformat(label)
        if len(label) == 7:
            return "month", date(int(label[:4]), int(label[5:7]), 1)
        if len(label) == 4:
            return "year", date(int(label), 1, 1)
    except ValueError:
        return None
    return None


def period_options(view: str, today: date) -> list[date]:
    """Wählbare Anker (aufsteigend) für eine Ansicht."""
    if view == "month":
        return available_months(today)
    if view == "year":
        return [date(y, 1, 1) for y in range(history_start(today).year, today.year + 1)]
    out: list[date] = []
    cur, last = history_start(today), today - timedelta(days=1)
    while cur <= last:
        out.append(cur)
        cur += timedelta(days=1)
    return out


def convert_anchor(old: str, new: str, anchor: date, today: date) -> date:
    """Beim Wechsel der Ansicht einen sinnvollen Anker behalten."""
    yesterday = today - timedelta(days=1)
    if new == "day":
        if old == "day":
            return anchor
        _, end = selection_range(old, anchor, today)
        return max(min(end, yesterday), history_start(today))
    if new == "month":
        if old == "year":
            if anchor.year >= today.year:
                return default_month(today)
            return date(anchor.year, 12, 1)
        return anchor.replace(day=1)
    return date(anchor.year, 1, 1)


def summarize(
    meterpoints: list[MeterPoint],
    days: dict[str, MeterPointDays],
    today: date,
    selected: date | None = None,
    sel_range: tuple[date, date] | None = None,
) -> dict[str, Any]:
    """Kennzahlen für Sensoren berechnen.

    Die Auswahl ("sel") ist `sel_range` oder, wenn nicht angegeben, der Monat `selected`.
    """
    periods = {
        **period_ranges(today),
        "sel": sel_range or month_range(selected or default_month(today), today),
    }

    mp_out: dict[str, Any] = {}
    common_days: set[date] | None = None
    for mp in meterpoints:
        d = days.get(mp.zp)
        if d is None:
            continue
        valid = {x for x in d.valid_days() if x < today}
        common_days = valid if common_days is None else common_days & valid
        last = max(valid) if valid else None
        mp_out[mp.zp] = {
            "last_day": last,
            "day": _triple(d.values(last)) if last else None,
            **{name: _triple(d.sums(start, end)) for name, (start, end) in periods.items()},
        }

    last_common = max(common_days) if common_days else None
    community = {"last_day": last_common}
    for key, (start, end) in {"day": (last_common, last_common), **periods}.items():
        if start is None:
            community[key] = None
            continue
        gen = feed = cons = grid = 0.0
        for mp in meterpoints:
            d = days.get(mp.zp)
            if d is None:
                continue
            total, g, _ = d.sums(start, end)
            if mp.is_generation:
                gen += total
                feed += g
            else:
                cons += total
                grid += g
        shared_gen = max(gen - feed, 0.0)
        shared_cons = max(cons - grid, 0.0)
        community[key] = {
            "generation": round(gen, 3),
            "feed": round(feed, 3),
            "shared": round(shared_gen, 3),
            "consumption": round(cons, 3),
            "grid": round(grid, 3),
            "received": round(shared_cons, 3),
            "own_consumption_rate": round(shared_gen / gen * 100, 1) if gen else None,
            "autarky": round(shared_cons / cons * 100, 1) if cons else None,
        }
    return {"community": community, "meterpoints": mp_out}


def period_ranges(today: date) -> dict[str, tuple[date, date]]:
    """Auswertungszeiträume (jeweils bis einschließlich gestern, da heute noch keine Daten da sind)."""
    yesterday = today - timedelta(days=1)
    month_start = today.replace(day=1)
    prev_month_end = month_start - timedelta(days=1)
    return {
        "month": (month_start, yesterday),
        "prev_month": (prev_month_end.replace(day=1), prev_month_end),
        "year": (today.replace(month=1, day=1), yesterday),
        "prev_year": (date(today.year - 1, 1, 1), date(today.year - 1, 12, 31)),
        "last_12": (today - timedelta(days=365), yesterday),
    }


def history_start(today: date) -> date:
    """Frühester benötigter Tag: Jahresbeginn des Vorjahres (deckt alle Zeiträume ab)."""
    return date(today.year - 1, 1, 1)


def _triple(values: tuple[float, float, float]) -> dict[str, float | None]:
    total, grid, eeg = values
    return {
        "total": round(total, 3),
        "grid": round(grid, 3),
        "eeg": round(eeg, 3),
        "quote": round(eeg / total * 100, 1) if total else None,
    }
