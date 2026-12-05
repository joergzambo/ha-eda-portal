"""Konstanten der EDA-Portal-Integration."""

from __future__ import annotations

DOMAIN = "eda_portal"

LOGIN_URL = "https://prod.eda-portal.at/api/login"
API_BASE = "https://prod-api.eda-portal.at/api/pwa"
SURYA_BASE = "https://prod.eda-portal.at/api"

CONF_COMMUNITY_ID = "community_id"
CONF_SCAN_HOURS = "scan_hours"
CONF_BACKFILL_DAYS = "backfill_days"
CONF_TIMESTAMPS_UTC = "timestamps_utc"

DEFAULT_SCAN_HOURS = 3
DEFAULT_BACKFILL_DAYS = 60
DEFAULT_TIMESTAMPS_UTC = False

PORTAL_TIMEZONE = "Europe/Vienna"

# Abstand zwischen zwei API-Aufrufen, um das Portal nicht zu belasten
REQUEST_PAUSE_SECONDS = 0.3
# Viertelstundenwerte werden in Blöcken dieser Länge (Tage) abgefragt
STATS_CHUNK_DAYS = 7

DIRECTION_CONSUMPTION = "consumption"
DIRECTION_GENERATION = "generation"
