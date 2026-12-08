"""Energiefluss als SVG-Grafik (Einspeiser → Gemeinschaft / Netz → Verbraucher)."""

from __future__ import annotations

from html import escape
from typing import Any

ORANGE, TEAL, GRAY, BLUE = "#f47230", "#00b894", "#8c8c8c", "#257de0"
INK, INK_SOFT = "#808792", "#9aa0a8"


def de(value: float, decimals: int = 1) -> str:
    """Zahl deutsch formatieren: 1.234,5"""
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "\0").replace(".", ",").replace("\0", ".")


def _ribbon(x1: float, a1: float, b1: float, x2: float, a2: float, b2: float, color: str, opacity: float) -> str:
    mid = (x1 + x2) / 2
    return (
        f'<path d="M{x1:.1f},{a1:.1f} C{mid:.1f},{a1:.1f} {mid:.1f},{a2:.1f} {x2:.1f},{a2:.1f} '
        f'L{x2:.1f},{b2:.1f} C{mid:.1f},{b2:.1f} {mid:.1f},{b1:.1f} {x1:.1f},{b1:.1f} Z" '
        f'fill="{color}" fill-opacity="{opacity}"/>'
    )


def _text(x: float, y: float, content: str, anchor: str = "start", weight: int = 400, size: int = 12,
          color: str = INK, extra: str = "") -> str:
    extra = extra.strip().replace("  ", "\u00a0\u00a0")
    small = (f'<tspan dx="8" font-size="{size - 1}" fill="{INK_SOFT}">{escape(extra)}</tspan>' if extra else "")
    return (f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-size="{size}" '
            f'font-weight="{weight}" fill="{color}" '
            f'font-family="system-ui, -apple-system, Segoe UI, Roboto, sans-serif">{escape(content)}{small}</text>')


def _label(label: str | None, width: float, foot: float) -> str:
    """Gewählten Zeitraum rechts in der Legendenzeile anzeigen."""
    if not label:
        return ""
    return _text(width - 20, foot + 9, f"Zeitraum: {label}", "end", size=11, color=INK_SOFT)


def _pct(part: float, whole: float) -> float | None:
    return part / whole * 100 if whole and whole > 0 else None


def _pct_text(value: float | None) -> str:
    return f"{de(value)} %" if value is not None else ""


def _layout(left_labels: list[str], right_labels: list[str]) -> tuple[float, float, float, int]:
    """Spaltenpositionen und Breite so wählen, dass lange Namen nicht abgeschnitten werden."""
    char = 6.9
    lx = max(200.0, 24 + char * max((len(t) for t in left_labels), default=0))
    mx = lx + 190
    rx = mx + 190
    width = max(760, int(rx + 20 + char * max((len(t) for t in right_labels), default=0) + 16))
    return lx, mx, rx, width


def build_sankey_svg(
    producers: list[dict[str, Any]], consumers: list[dict[str, Any]], grid_import: float = 0.0,
    label: str | None = None,
) -> str:
    """producers: name, total, eeg, grid. consumers: name, eeg."""
    producers = [p for p in producers if (p.get("total") or 0) > 0]
    consumers = sorted((c for c in consumers if (c.get("eeg") or 0) > 0.0005),
                       key=lambda c: c["eeg"], reverse=True)
    width = 760
    if not producers:
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 120" width="100%">'
                + _text(width / 2, 64, "Für diesen Zeitraum gibt es keine Erzeugungsdaten.", "middle", size=14)
                + "</svg>")

    top, gap, row_min, node_w = 14.0, 14.0, 17.0, 12.0
    lx, mx, rx, width = _layout(
        [p["name"] for p in producers] + ["Einspeisung"],
        [f"{c['name']}  {de(c['eeg'])} kWh  ·  100,0 %" for c in consumers])
    eeg_total = sum(p["eeg"] for p in producers)
    grid_total = sum(p["grid"] for p in producers)
    total = eeg_total + grid_total
    left_gaps = (len(producers) - 1) * gap
    scale = max(260.0 - max(left_gaps, gap), 40.0) / total if total else 1.0

    parts: list[str] = []
    nodes: list[str] = []
    labels: list[str] = []

    # Einspeiser (links)
    mid_eeg_top = top
    mid_grid_top = top + eeg_total * scale + gap
    eeg_in = mid_eeg_top
    grid_in = mid_grid_top
    cur = top
    for p in producers:
        h_eeg, h_grid = p["eeg"] * scale, p["grid"] * scale
        h = max(h_eeg + h_grid, 3.0)
        if h_eeg > 0:
            parts.append(_ribbon(lx + node_w, cur, cur + h_eeg, mx, eeg_in, eeg_in + h_eeg, TEAL, 0.45))
        if h_grid > 0:
            parts.append(_ribbon(lx + node_w, cur + h_eeg, cur + h_eeg + h_grid, mx,
                                 grid_in, grid_in + h_grid, GRAY, 0.35))
        eeg_in += h_eeg
        grid_in += h_grid
        nodes.append(f'<rect x="{lx}" y="{cur:.1f}" width="{node_w}" height="{h:.1f}" rx="2" fill="{ORANGE}"/>')
        mid = cur + h / 2
        labels.append(_text(lx - 8, mid - 1, p["name"], "end", 500))
        labels.append(_text(lx - 8, mid + 14, f"{de(p['total'])} kWh", "end"))
        cur += h + gap

    # Mitte
    h_e, h_g = eeg_total * scale, grid_total * scale
    if h_e > 0:
        nodes.append(f'<rect x="{mx}" y="{mid_eeg_top:.1f}" width="{node_w}" height="{max(h_e, 3):.1f}" rx="2" fill="{TEAL}"/>')
        labels.append(_text(mx + 20, mid_eeg_top + min(h_e / 2, 40) - 1, "In der Gemeinschaft genutzt", "start", 500))
        labels.append(_text(mx + 20, mid_eeg_top + min(h_e / 2, 40) + 14, f"{de(eeg_total)} kWh"))
    if h_g > 0:
        nodes.append(f'<rect x="{mx}" y="{mid_grid_top:.1f}" width="{node_w}" height="{max(h_g, 3):.1f}" rx="2" fill="{GRAY}"/>')
        labels.append(_text(mx + 20, mid_grid_top + h_g / 2 - 1, "Ins Netz", "start", 500))
        labels.append(_text(mx + 20, mid_grid_top + h_g / 2 + 14, f"{de(grid_total)} kWh"))

    # Verbraucher (rechts)
    src = mid_eeg_top
    cur = top
    for c in consumers:
        seg = c["eeg"] * scale
        h = max(seg, 3.0)
        parts.append(_ribbon(mx + node_w, src, src + seg, rx, cur, cur + seg, TEAL, 0.45))
        nodes.append(f'<rect x="{rx}" y="{cur:.1f}" width="{node_w}" height="{h:.1f}" rx="2" fill="{BLUE}"/>')
        share = _pct(c["eeg"], c.get("total") or 0)
        labels.append(_text(rx + 20, cur + h / 2 + 4, f"{c['name']}  {de(c['eeg'])} kWh",
                            extra=f"  ·  {_pct_text(share)}" if share is not None else ""))
        src += seg
        cur += max(h, row_min) + 6

    bottom = max(cur, mid_grid_top + h_g, top + left_gaps + total * scale)
    foot = bottom + 18
    legend = (
        f'<rect x="20" y="{foot:.1f}" width="10" height="10" rx="2" fill="{TEAL}"/>'
        + _text(36, foot + 9, "bleibt in der Gemeinschaft", size=11)
        + f'<rect x="{lx:.0f}" y="{foot:.1f}" width="10" height="10" rx="2" fill="{GRAY}"/>'
        + _text(lx + 16, foot + 9, "geht ins Netz", size=11)
        + _label(label, width, foot)
    )
    note = ""
    cons_total = sum(c.get("total") or 0 for c in consumers) + 0.0
    cons_eeg = sum(c["eeg"] for c in consumers)
    if cons_total > 0 and grid_import > 0:
        note = (
            _text(20, foot + 30,
                  f"Verbrauch gesamt {de(cons_total)} kWh: {_pct_text(_pct(cons_eeg, cons_total))} aus der "
                  f"Gemeinschaft, {_pct_text(_pct(grid_import, cons_total))} aus dem Netz", size=11, color=INK)
            + _text(20, foot + 46,
                    f"Netzbezug {de(grid_import)} kWh nicht dargestellt. "
                    "Prozent bei den Verbrauchern: Anteil aus der Gemeinschaft.", size=11, color=INK_SOFT))
    elif grid_import > 0:
        note = _text(20, foot + 30, f"Netzbezug der Verbraucher: {de(grid_import)} kWh (nicht dargestellt)",
                     size=11, color=INK_SOFT)
    height = foot + 56
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height:.0f}" width="100%" '
        f'role="img" aria-label="Energiefluss der Gemeinschaft">'
        + "".join(parts) + "".join(nodes) + "".join(labels) + legend + note + "</svg>"
    )


def build_full_sankey_svg(
    producers: list[dict[str, Any]], consumers: list[dict[str, Any]], label: str | None = None
) -> str:
    """Gesamtfluss maßstabsgetreu: Einspeiser + Netzbezug → Gemeinschaft → Verbraucher + Einspeisung.

    producers: name, total, eeg, grid. consumers: name, total, eeg, grid.
    """
    producers = [p for p in producers if (p.get("total") or 0) > 0]
    consumers = sorted((c for c in consumers if (c.get("total") or 0) > 0),
                       key=lambda c: c["total"], reverse=True)
    width = 760
    if not consumers and not producers:
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 120" width="100%">'
                + _text(width / 2, 64, "Für diesen Zeitraum gibt es keine Daten.", "middle", size=14)
                + "</svg>")

    top, gap, row_min, node_w = 14.0, 12.0, 17.0, 12.0
    lx, mx, rx, width = _layout(
        [f"{p['name']}  {de(p['total'])} kWh" for p in producers] + ["1.000.000,0 kWh  ·  100,0 % des Verbrauchs"],
        [f"{c['name']}  {de(c['total'])} kWh  ·  100,0 % Gemeinschaft  ·  100,0 % Netz" for c in consumers]
        + ["Ins Netz  1.000,0 kWh"])
    eeg_total = sum(p["eeg"] for p in producers)
    feed_total = sum(p["grid"] for p in producers)
    import_total = sum(c["grid"] for c in consumers)
    gen_total = eeg_total + feed_total
    flow_total = max(gen_total + import_total, sum(c["total"] for c in consumers) + feed_total, 1.0)
    gaps = max(len(producers) + 1, len(consumers) + 1) * gap
    scale = max(300.0 - gaps, 60.0) / flow_total

    under: list[str] = []
    over: list[str] = []
    nodes: list[str] = []
    labels: list[str] = []

    # rechte Spalte: Verbraucher, dann Einspeisung (Positionen zuerst, die Bänder brauchen sie)
    right_pos: list[tuple[dict[str, Any], float, float]] = []
    cur = top
    for c in consumers:
        h = max(c["total"] * scale, 3.0)
        right_pos.append((c, cur, h))
        cur += max(h, row_min) + gap / 2
    feed_top = cur + gap / 2
    feed_h = max(feed_total * scale, 3.0) if feed_total > 0 else 0.0

    # Mitte: Gemeinschaft
    mid_top = top
    mid_h = max(eeg_total * scale, 3.0)

    # linke Spalte: Einspeiser, darunter Netzbezug
    eeg_in = mid_top
    feed_in = feed_top
    cur = top
    for p in producers:
        he, hg = p["eeg"] * scale, p["grid"] * scale
        h = max(he + hg, 3.0)
        if he > 0:
            over.append(_ribbon(lx + node_w, cur, cur + he, mx, eeg_in, eeg_in + he, TEAL, 0.5))
        if hg > 0:
            under.append(_ribbon(lx + node_w, cur + he, cur + he + hg, rx, feed_in, feed_in + hg, GRAY, 0.3))
        eeg_in += he
        feed_in += hg
        nodes.append(f'<rect x="{lx}" y="{cur:.1f}" width="{node_w}" height="{h:.1f}" rx="2" fill="{ORANGE}"/>')
        mid = cur + h / 2
        labels.append(_text(lx - 8, mid + 4, f"{p['name']}  {de(p['total'])} kWh", "end"))
        cur += max(h, row_min) + gap / 2
    import_top = cur + gap / 2
    import_h = max(import_total * scale, 3.0) if import_total > 0 else 0.0
    if import_total > 0:
        nodes.append(f'<rect x="{lx}" y="{import_top:.1f}" width="{node_w}" height="{import_h:.1f}" rx="2" fill="{GRAY}"/>')
        labels.append(_text(lx - 8, import_top + import_h / 2 - 1, "Netzbezug", "end", 500))
        cons_all = sum(c["total"] for c in consumers)
        labels.append(_text(lx - 8, import_top + import_h / 2 + 14, f"{de(import_total)} kWh", "end",
                            extra=f"  ·  {_pct_text(_pct(import_total, cons_all))} des Verbrauchs"))

    # Mitte zeichnen
    if eeg_total > 0:
        nodes.append(f'<rect x="{mx}" y="{mid_top:.1f}" width="{node_w}" height="{mid_h:.1f}" rx="2" fill="{TEAL}"/>')
        labels.append(_text(mx + 20, mid_top + mid_h + 14, "Gemeinschaft", "start", 500))
        cons_all = sum(c["total"] for c in consumers)
        labels.append(_text(mx + 20, mid_top + mid_h + 28, f"{de(eeg_total)} kWh"))
        labels.append(_text(mx + 20, mid_top + mid_h + 42, f"{_pct_text(_pct(eeg_total, cons_all))} des Verbrauchs",
                            size=11, color=INK_SOFT))

    # Verbraucher + Bänder
    src_eeg = mid_top
    src_imp = import_top
    for c, y, h in right_pos:
        he, hg = c["eeg"] * scale, c["grid"] * scale
        if he > 0:
            over.append(_ribbon(mx + node_w, src_eeg, src_eeg + he, rx, y, y + he, TEAL, 0.5))
        if hg > 0:
            under.append(_ribbon(lx + node_w, src_imp, src_imp + hg, rx, y + he, y + he + hg, GRAY, 0.3))
        src_eeg += he
        src_imp += hg
        nodes.append(f'<rect x="{rx}" y="{y:.1f}" width="{node_w}" height="{h:.1f}" rx="2" fill="{BLUE}"/>')
        labels.append(_text(
            rx + 20, y + h / 2 + 4, f"{c['name']}  {de(c['total'])} kWh",
            extra=f"  ·  {_pct_text(_pct(c['eeg'], c['total']))} Gemeinschaft"
                  f"  ·  {_pct_text(_pct(c['grid'], c['total']))} Netz"))
    if feed_total > 0:
        nodes.append(f'<rect x="{rx}" y="{feed_top:.1f}" width="{node_w}" height="{feed_h:.1f}" rx="2" fill="{GRAY}"/>')
        labels.append(_text(rx + 20, feed_top + feed_h / 2 + 4, f"Ins Netz  {de(feed_total)} kWh"))

    bottom = max(feed_top + feed_h, import_top + import_h, cur)
    foot = bottom + 18
    legend = (
        f'<rect x="20" y="{foot:.1f}" width="10" height="10" rx="2" fill="{TEAL}"/>'
        + _text(36, foot + 9, "aus der Gemeinschaft", size=11)
        + f'<rect x="{lx:.0f}" y="{foot:.1f}" width="10" height="10" rx="2" fill="{GRAY}"/>'
        + _text(lx + 16, foot + 9, "aus dem Netz bzw. ins Netz", size=11)
        + _label(label, width, foot)
    )
    height = foot + 26
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height:.0f}" width="100%" '
        f'role="img" aria-label="Gesamtfluss der Gemeinschaft inklusive Netzbezug">'
        + "".join(under) + "".join(over) + "".join(nodes) + "".join(labels) + legend + "</svg>"
    )
