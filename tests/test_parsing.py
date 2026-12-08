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


def test_period_ranges():
    from custom_components.eda_portal.parsing import period_ranges, history_start

    r = period_ranges(date(2026, 12, 5))
    assert r["prev_month"] == (date(2026, 11, 1), date(2026, 11, 30))
    assert r["year"] == (date(2026, 1, 1), date(2026, 12, 4))
    assert r["prev_year"] == (date(2025, 1, 1), date(2025, 12, 31))
    assert r["last_12"] == (date(2025, 12, 5), date(2026, 12, 4))
    assert history_start(date(2026, 1, 1)) == date(2025, 1, 1)
    # Januar: Vormonat liegt im Vorjahr
    assert period_ranges(date(2026, 1, 15))["prev_month"] == (date(2025, 12, 1), date(2025, 12, 31))


def test_long_period_rates():
    mps = extract_meterpoints(load("community.json"))
    comm = summarize(mps, _days(), date(2026, 12, 5))["community"]
    # Die Fixture enthält nur Nov/Dez: Jahres- und 12-Monats-Quote enthalten diese Werte
    assert comm["year"]["own_consumption_rate"] is not None
    assert comm["last_12"]["shared"] >= comm["prev_month"]["shared"]
    # Vorjahr ohne Daten: keine Quote statt Division durch null
    assert comm["prev_year"]["own_consumption_rate"] is None
    assert comm["prev_year"]["autarky"] is None


def test_selected_month():
    from custom_components.eda_portal.parsing import available_months, default_month, month_range

    today = date(2026, 12, 5)
    assert default_month(today) == date(2026, 11, 1)
    months = available_months(today)
    assert months[0] == date(2025, 1, 1) and months[-1] == date(2026, 12, 1)
    assert len(months) == 24
    assert month_range(date(2026, 11, 1), today) == (date(2026, 11, 1), date(2026, 11, 30))
    # laufender Monat endet gestern
    assert month_range(date(2026, 12, 1), today) == (date(2026, 12, 1), date(2026, 12, 4))
    mps = extract_meterpoints(load("community.json"))
    nov = summarize(mps, _days(), today, date(2026, 11, 1))["community"]
    assert nov["sel"] == nov["prev_month"]
    # Monat ohne Daten: Quote leer statt Fehler
    old = summarize(mps, _days(), today, date(2025, 3, 1))["community"]
    assert old["sel"]["own_consumption_rate"] is None


def test_views_and_conversion():
    from custom_components.eda_portal.parsing import (
        convert_anchor, parse_period_label, period_label, period_options, selection_range)

    today = date(2026, 12, 8)
    assert selection_range("day", date(2026, 12, 3), today) == (date(2026, 12, 3), date(2026, 12, 3))
    assert selection_range("month", date(2026, 12, 1), today) == (date(2026, 12, 1), date(2026, 12, 7))
    assert selection_range("year", date(2026, 1, 1), today) == (date(2026, 1, 1), date(2026, 12, 7))
    assert selection_range("year", date(2025, 1, 1), today) == (date(2025, 1, 1), date(2025, 12, 31))
    for view, anchor in (("day", date(2026, 3, 4)), ("month", date(2026, 3, 1)), ("year", date(2025, 1, 1))):
        assert parse_period_label(period_label(view, anchor)) == (view, anchor)
    assert parse_period_label("quatsch") is None
    assert period_options("year", today) == [date(2025, 1, 1), date(2026, 1, 1)]
    assert period_options("day", today)[-1] == date(2026, 12, 7)
    assert convert_anchor("month", "year", date(2025, 4, 1), today) == date(2025, 1, 1)
    assert convert_anchor("year", "month", date(2025, 1, 1), today) == date(2025, 12, 1)
    assert convert_anchor("year", "month", date(2026, 1, 1), today) == date(2026, 11, 1)
    assert convert_anchor("month", "day", date(2026, 11, 1), today) == date(2026, 11, 30)
    assert convert_anchor("month", "day", date(2026, 12, 1), today) == date(2026, 12, 7)
