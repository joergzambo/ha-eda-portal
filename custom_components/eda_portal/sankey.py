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
          color: str = INK) -> str:
    return (f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-size="{size}" '
            f'font-weight="{weight}" fill="{color}" '
            f'font-family="system-ui, -apple-system, Segoe UI, Roboto, sans-serif">{escape(content)}</text>')


def build_sankey_svg(
    producers: list[dict[str, Any]], consumers: list[dict[str, Any]], grid_import: float = 0.0
) -> str:
    """producers: name, total, eeg, grid. consumers: name, eeg."""
    producers = [p for p in producers if (p.get("total") or 0) > 0]
    consumers = sorted((c for c in consumers if (c.get("eeg") or 0) > 0.0005),
                       key=lambda c: c["eeg"], reverse=True)
    width = 760
    if not producers:
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 120" width="100%">'
                + _text(width / 2, 64, "Für diesen Monat gibt es keine Erzeugungsdaten.", "middle", size=14)
                + "</svg>")

    top, gap, row_min, node_w = 14.0, 14.0, 17.0, 12.0
    lx, mx, rx = 200.0, 390.0, 580.0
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
        labels.append(_text(rx + 20, cur + h / 2 + 4, f"{c['name']}  {de(c['eeg'])} kWh"))
        src += seg
        cur += max(h, row_min) + 6

    bottom = max(cur, mid_grid_top + h_g, top + left_gaps + total * scale)
    foot = bottom + 18
    legend = (
        f'<rect x="20" y="{foot:.1f}" width="10" height="10" rx="2" fill="{TEAL}"/>'
        + _text(36, foot + 9, "bleibt in der Gemeinschaft", size=11)
        + f'<rect x="200" y="{foot:.1f}" width="10" height="10" rx="2" fill="{GRAY}"/>'
        + _text(216, foot + 9, "geht ins Netz", size=11)
    )
    note = ""
    if grid_import > 0:
        note = _text(width - 20, foot + 9, f"Netzbezug der Verbraucher: {de(grid_import)} kWh (nicht dargestellt)",
                     "end", size=11, color=INK_SOFT)
    height = foot + 26
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height:.0f}" width="100%" '
        f'role="img" aria-label="Energiefluss der Gemeinschaft">'
        + "".join(parts) + "".join(nodes) + "".join(labels) + legend + note + "</svg>"
    )
