"""Client asincrono minimale per l'API pubblica di binable.app."""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any

import aiohttp

from .const import API_URL

_LOGGER = logging.getLogger(__name__)

USER_AGENT = "binable-ha (+https://github.com/superzu/binable-ha)"
TIMEOUT = aiohttp.ClientTimeout(total=30)


class BinableError(Exception):
    """Errore generico dell'API."""


class BinableConnectionError(BinableError):
    """Server non raggiungibile o risposta non valida."""


class BinableAuthError(BinableError):
    """Chiave API non valida o revocata (HTTP 401)."""


class BinableAddressError(BinableError):
    """Indirizzo non valido o non coperto (HTTP 400/404 o risposta vuota)."""


class BinableRateLimitError(BinableError):
    """Troppe richieste (HTTP 429)."""

    def __init__(self, message: str, retry_at: datetime | None = None) -> None:
        super().__init__(message)
        self.retry_at = retry_at


@dataclass(slots=True)
class Address:
    street: str
    house_number: str
    zip: str
    city: str
    country: str

    def as_params(self) -> dict[str, str]:
        return {
            "street": self.street.strip(),
            "houseNumber": self.house_number.strip(),
            "zip": self.zip.strip(),
            "city": self.city.strip(),
            "country": self.country.strip().upper(),
        }


@dataclass(slots=True)
class BinableData:
    """Risultato normalizzato di /api/fetch."""

    provider_name: str | None
    provider_uri: str | None
    collections: dict[str, list[date]] = field(default_factory=dict)
    rate_limit: int | None = None
    rate_remaining: int | None = None

    def upcoming(self, waste_type: str, today: date) -> list[date]:
        return [d for d in self.collections.get(waste_type, []) if d >= today]

    def next_date(self, waste_type: str, today: date) -> date | None:
        upcoming = self.upcoming(waste_type, today)
        return upcoming[0] if upcoming else None

    def types_on(self, day: date) -> list[str]:
        return [t for t, dates in self.collections.items() if day in dates]


def _parse_dates(raw: Any) -> list[date]:
    dates: set[date] = set()
    for item in raw or []:
        try:
            dates.add(date.fromisoformat(str(item)[:10]))
        except ValueError:
            _LOGGER.debug("Data non riconosciuta ignorata: %s", item)
    return sorted(dates)


def parse_result(payload: dict[str, Any]) -> BinableData:
    """Converte la risposta JSON in BinableData."""
    provider = payload.get("provider") or {}
    # La risposta contiene le date sia in "collections" sia come chiavi di primo livello.
    source: dict[str, Any] = payload.get("collections") or {
        k: v
        for k, v in payload.items()
        if isinstance(v, dict) and "dates" in v
    }
    collections = {
        key: dates
        for key, value in source.items()
        if isinstance(value, dict) and (dates := _parse_dates(value.get("dates")))
    }
    return BinableData(
        provider_name=provider.get("name"),
        provider_uri=provider.get("uri"),
        collections=collections,
    )


def _int_header(headers: Any, name: str) -> int | None:
    try:
        return int(headers.get(name))
    except (TypeError, ValueError):
        return None


class BinableClient:
    """Interroga /api/fetch per un indirizzo."""

    def __init__(
        self, session: aiohttp.ClientSession, address: Address, api_key: str | None = None
    ) -> None:
        self._session = session
        self._address = address
        self._api_key = (api_key or "").strip() or None

    async def async_fetch(self) -> BinableData:
        headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
        if self._api_key:
            headers["Authorization"] = f"ApiKey {self._api_key}"
        try:
            async with self._session.post(
                API_URL, params=self._address.as_params(), headers=headers, timeout=TIMEOUT
            ) as resp:
                limit = _int_header(resp.headers, "x-ratelimit-limit")
                remaining = _int_header(resp.headers, "x-ratelimit-remaining")
                if resp.status == 401:
                    raise BinableAuthError("Chiave API non valida")
                if resp.status == 429:
                    reset = _int_header(resp.headers, "x-ratelimit-reset")
                    retry_at = (
                        datetime.fromtimestamp(reset, tz=timezone.utc) if reset else None
                    )
                    raise BinableRateLimitError("Limite di richieste raggiunto", retry_at)
                if resp.status in (400, 404, 422):
                    raise BinableAddressError(await _error_message(resp))
                if resp.status >= 400:
                    raise BinableConnectionError(f"HTTP {resp.status}")
                payload = await resp.json(content_type=None)
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as err:
            raise BinableConnectionError(str(err) or type(err).__name__) from err

        if not isinstance(payload, dict):
            raise BinableConnectionError("Risposta non valida")
        data = parse_result(payload)
        if payload.get("empty") or not data.collections:
            raise BinableAddressError("Nessuna data di raccolta per questo indirizzo")
        data.rate_limit, data.rate_remaining = limit, remaining
        return data


async def _error_message(resp: aiohttp.ClientResponse) -> str:
    try:
        body = await resp.json(content_type=None)
        if isinstance(body, dict) and body.get("error"):
            return str(body["error"])
    except (aiohttp.ClientError, ValueError):
        pass
    return f"HTTP {resp.status}"
