"""Entità base: tutte appartengono al dispositivo dell'indirizzo configurato."""
from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN, SITE_URL
from .coordinator import BinableCoordinator


class BinableEntity(CoordinatorEntity[BinableCoordinator]):
    _attr_has_entity_name = True
    _attr_attribution = "Dati forniti da binable.app"

    def __init__(self, coordinator: BinableCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        data = coordinator.data
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="binable",
            model=(data.provider_name if data else None) or "Raccolta rifiuti",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=(data.provider_uri if data else None) or SITE_URL,
        )

    @staticmethod
    def today():
        return dt_util.now().date()
