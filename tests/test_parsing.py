"""Tests der Datenaufbereitung mit echten (anonymisierten) Portal-Antworten."""

from datetime import date, datetime

from custom_components.eda_portal.parsing import (
    MeterPointDays,
    complete_hours,
    daily,
    extract_meterpoints,
    hourly,
    parse_points,
    summarize,
)

from .conftest import load


def _days():
    series = load("series.json")
    return {
        zp: MeterPointDays(daily(parse_points(s["day/g"])), daily(parse_points(s["day/p"])))
        for zp, s in series.items()
    }


def test_meterpoints():
    mps = extract_meterpoints(load("community.json"))
    assert len(mps) == 6
    assert sum(mp.is_generation for mp in mps) == 2


def test_missing_value_is_invalid():
    series = load("series.json")
    pts = parse_points(series["AT009900000000000000000000000002E"]["day/g"])
    last = pts[-1]
    assert last.time == datetime(2026, 12, 4)
    assert last.valid is False


def test_summary_balances():
    mps = extract_meterpoints(load("community.json"))
    summary = summarize(mps, _days(), date(2026, 12, 5))
    comm = summary["community"]
    # Ein Einspeiser hat für den 4.12. noch keinen Wert -> letzter gemeinsamer Tag ist der 3.12.
    assert comm["last_day"] == date(2026, 12, 3)
    # Was die Erzeuger abgeben, kommt bei den Verbrauchern an
    for period in ("day", "prev_month"):
        assert abs(comm[period]["shared"] - comm[period]["received"]) < 0.01
    nov = comm["prev_month"]
    assert round(nov["shared"], 1) == 77.4
    assert round(nov["generation"], 1) == 141.8
    assert nov["own_consumption_rate"] == 54.6


def test_meterpoint_values():
    mps = extract_meterpoints(load("community.json"))
    summary = summarize(mps, _days(), date(2026, 12, 5))
    a = summary["meterpoints"]["AT0099000000000000000000000000000"]
    assert a["last_day"] == date(2026, 12, 4)
    assert round(a["prev_month"]["total"], 1) == 309.2
    assert round(a["prev_month"]["eeg"], 1) == 31.4


def test_hourly_complete():
    series = load("series.json")["AT0099000000000000000000000000000"]
    hours = hourly(parse_points(series["quarterHour/g"]))
    rows = complete_hours(hours, None)
    assert len(rows) == 24
    assert rows[0][0] == datetime(2026, 12, 2, 0)
    assert abs(sum(v for _, v in rows) - 20.381) < 0.01
    # ab einer bekannten Stunde weiter
    rows2 = complete_hours(hours, datetime(2026, 12, 2, 10))
    assert rows2[0][0] == datetime(2026, 12, 2, 11)
    assert len(rows2) == 13
