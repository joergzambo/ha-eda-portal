"""Schlanker, rein lesender Client für die interne API des EDA-Portals."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from datetime import date
from typing import Any

import aiohttp

from .const import API_BASE, LOGIN_URL, REQUEST_PAUSE_SECONDS, SURYA_BASE

_LOGGER = logging.getLogger(__name__)

USER_AGENT = "HomeAssistant-EDA-Portal/0.1 (+read-only)"
TOKEN_MAX_AGE = 20 * 3600  # Token gilt 7 Tage, wir erneuern täglich


class EdaError(Exception):
    """Allgemeiner Fehler bei der Kommunikation mit dem Portal."""


class EdaAuthError(EdaError):
    """Anmeldung fehlgeschlagen."""


def _find_token(body: Any) -> str | None:
    if isinstance(body, dict):
        for key in ("token", "accessToken", "access_token", "jwt"):
            if isinstance(body.get(key), str):
                return body[key]
        for val in body.values():
            tok = _find_token(val)
            if tok:
                return tok
    return None


def time_body(community_id: str, start: date, end: date, group_by: str) -> dict[str, Any]:
    """Zeitfilter im Format, das auch das Portal selbst verwendet."""
    return {
        "energyCommunityId": community_id,
        "time": {"in": {"min": f"{start.isoformat()}T00:00", "max": f"{end.isoformat()}T23:45"}},
        "groupBy": group_by,
    }


class EdaClient:
    """Client für das EDA-Portal. Führt ausschließlich lesende Abfragen aus."""

    def __init__(self, session: aiohttp.ClientSession, email: str, password: str) -> None:
        self._session = session
        self._email = email
        self._password = password
        self._token: str | None = None
        self._token_time = 0.0
        self._lock = asyncio.Lock()

    async def _raw(self, method: str, url: str, payload: Any = None, auth: bool = True) -> tuple[int, Any]:
        headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
        if auth and self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        try:
            async with self._session.request(
                method, url, json=payload, headers=headers,
                timeout=aiohttp.ClientTimeout(total=90),
            ) as resp:
                text = await resp.text()
                try:
                    body = json.loads(text) if text else None
                except ValueError:
                    body = None
                return resp.status, body
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise EdaError(f"Verbindung zum EDA-Portal fehlgeschlagen: {err}") from err

    async def login(self) -> None:
        """Am Portal anmelden."""
        status, body = await self._raw(
            "POST", LOGIN_URL, {"email": self._email, "password": self._password}, auth=False
        )
        if status in (400, 401, 403, 404, 422):
            raise EdaAuthError("E-Mail oder Passwort falsch")
        if status >= 400:
            raise EdaError(f"Login: HTTP {status}")
        token = _find_token(body)
        if not token:
            raise EdaAuthError("Login ohne Token")
        self._token = token
        self._token_time = time.monotonic()

    async def _request(self, method: str, url: str, payload: Any = None) -> Any:
        async with self._lock:
            if not self._token or time.monotonic() - self._token_time > TOKEN_MAX_AGE:
                await self.login()
            status, body = await self._raw(method, url, payload)
            if status == 401:
                await self.login()
                status, body = await self._raw(method, url, payload)
                if status == 401:
                    raise EdaAuthError("Token ungültig")
            await asyncio.sleep(REQUEST_PAUSE_SECONDS)
        if status >= 400:
            raise EdaError(f"HTTP {status} bei {url}")
        return body

    # ---- lesende Endpunkte -------------------------------------------------

    async def communities(self) -> list[dict[str, Any]]:
        body = await self._request("GET", f"{API_BASE}/energycommunities")
        data = (body or {}).get("data") if isinstance(body, dict) else body
        return data if isinstance(data, list) else []

    async def community(self, community_id: str) -> dict[str, Any]:
        body = await self._request("GET", f"{API_BASE}/energycommunities/{community_id}")
        data = (body or {}).get("data") if isinstance(body, dict) else None
        return data if isinstance(data, dict) else {}

    async def meterpoint_series(
        self, community_id: str, zp: str, part: str, start: date, end: date, group_by: str
    ) -> list[Any]:
        """Reihe eines Zählpunkts. part 'g' = gesamt, 'p' = Netzanteil."""
        payload = time_body(community_id, start, end, group_by)
        payload["name"] = zp
        body = await self._request("POST", f"{SURYA_BASE}/consumptionsurya/{part}/{zp}", payload)
        data = body.get("data") if isinstance(body, dict) else None
        return data if isinstance(data, list) else []
