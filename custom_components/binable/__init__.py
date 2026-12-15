"""binable: calendario della raccolta rifiuti in Home Assistant tramite binable.app."""
from __future__ import annotations

from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_API_KEY, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import Address, BinableClient
from .const import (
    CONF_CITY,
    CONF_COUNTRY,
    CONF_HOUSE_NUMBER,
    CONF_SCAN_INTERVAL_HOURS,
    CONF_STREET,
    CONF_ZIP,
    DEFAULT_SCAN_INTERVAL_HOURS,
)
from .coordinator import BinableCoordinator

PLATFORMS = [Platform.CALENDAR, Platform.SENSOR]

type BinableConfigEntry = ConfigEntry[BinableCoordinator]


def address_from_data(data: dict) -> Address:
    return Address(
        street=data[CONF_STREET],
        house_number=data[CONF_HOUSE_NUMBER],
        zip=data[CONF_ZIP],
        city=data[CONF_CITY],
        country=data[CONF_COUNTRY],
    )


async def async_setup_entry(hass: HomeAssistant, entry: BinableConfigEntry) -> bool:
    api_key = entry.data.get(CONF_API_KEY)
    hours = entry.options.get(CONF_SCAN_INTERVAL_HOURS, DEFAULT_SCAN_INTERVAL_HOURS)
    client = BinableClient(
        async_get_clientsession(hass), address_from_data(entry.data), api_key
    )
    coordinator = BinableCoordinator(hass, entry, client, timedelta(hours=hours))
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    entry.async_on_unload(coordinator.async_start_midnight_refresh())
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_reload(hass: HomeAssistant, entry: BinableConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: BinableConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
