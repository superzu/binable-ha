"""Coordinator: scarica il calendario a intervalli e aggiorna le entità a mezzanotte."""
from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    BinableAddressError,
    BinableAuthError,
    BinableClient,
    BinableData,
    BinableError,
    BinableRateLimitError,
)
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


class BinableCoordinator(DataUpdateCoordinator[BinableData]):
    """Mantiene l'ultimo calendario valido anche se un aggiornamento fallisce."""

    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: BinableClient,
        interval: timedelta,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.title}",
            update_interval=interval,
        )
        self.client = client
        self._unsub_midnight: CALLBACK_TYPE | None = None

    async def _async_update_data(self) -> BinableData:
        try:
            return await self.client.async_fetch()
        except BinableAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except BinableRateLimitError as err:
            when = f" (riprova dopo {err.retry_at.isoformat()})" if err.retry_at else ""
            return self._keep_or_fail(f"Limite di richieste di binable raggiunto{when}")
        except BinableAddressError as err:
            return self._keep_or_fail(f"Indirizzo senza dati: {err}")
        except BinableError as err:
            return self._keep_or_fail(f"Errore di comunicazione con binable: {err}")

    def _keep_or_fail(self, message: str) -> BinableData:
        """Se ho già date future le tengo (il calendario cambia di rado), altrimenti fallisco."""
        today = dt_util.now().date()
        if self.data and any(self.data.upcoming(t, today) for t in self.data.collections):
            _LOGGER.warning("%s: mantengo i dati precedenti", message)
            return self.data
        raise UpdateFailed(message)

    @callback
    def async_start_midnight_refresh(self) -> CALLBACK_TYPE:
        """Ricalcola stati (giorni mancanti, oggi/domani) subito dopo mezzanotte."""

        @callback
        def _midnight(_now) -> None:
            self.async_update_listeners()

        self._unsub_midnight = async_track_time_change(
            self.hass, _midnight, hour=0, minute=0, second=5
        )
        return self._unsub_midnight
