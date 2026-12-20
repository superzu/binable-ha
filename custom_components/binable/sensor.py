"""Sensori: prossima data per ogni tipo di rifiuto, prossima raccolta, oggi e domani."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.components.sensor import SensorStateClass
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import BinableConfigEntry
from .const import WASTE_TYPES, translation_key, waste_name
from .coordinator import BinableCoordinator
from .entity import BinableEntity

NONE_TEXT = {"it": "Nessuna", "en": "None"}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BinableConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def _add_new_types() -> None:
        """Crea i sensori dei tipi comparsi nei dati (es. alberi di Natale a gennaio)."""
        new = [t for t in (coordinator.data.collections if coordinator.data else {}) if t not in known]
        if new:
            known.update(new)
            async_add_entities(
                [BinableWasteSensor(coordinator, t) for t in new]
                + [BinableDaysSensor(coordinator, t) for t in new]
            )

    async_add_entities(
        [
            BinableNextSensor(coordinator),
            BinableDaySensor(coordinator, "today", 0),
            BinableDaySensor(coordinator, "tomorrow", 1),
        ]
    )
    _add_new_types()
    entry.async_on_unload(coordinator.async_add_listener(_add_new_types))


def _lang(hass: HomeAssistant) -> str:
    return (hass.config.language or "en").split("-")[0]


class BinableWasteSensor(BinableEntity, SensorEntity):
    """Prossima data di raccolta di un tipo di rifiuto."""

    _attr_device_class = SensorDeviceClass.DATE

    def __init__(self, coordinator: BinableCoordinator, waste_type: str) -> None:
        super().__init__(coordinator, waste_type)
        self.waste_type = waste_type
        if waste_type in WASTE_TYPES:
            self._attr_translation_key = translation_key(waste_type)
            self._attr_icon = WASTE_TYPES[waste_type]
        else:  # tipo nuovo non ancora previsto dall'integrazione
            self._attr_name = waste_type
            self._attr_icon = "mdi:trash-can-outline"

    @property
    def native_value(self) -> date | None:
        return self.coordinator.data.next_date(self.waste_type, self.today())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        today = self.today()
        upcoming = self.coordinator.data.upcoming(self.waste_type, today)
        return {
            "waste_type": self.waste_type,
            "days_until": (upcoming[0] - today).days if upcoming else None,
            "upcoming": [d.isoformat() for d in upcoming],
        }


class BinableDaysSensor(BinableWasteSensor):
    """Giorni mancanti alla prossima raccolta di un tipo di rifiuto (0 = oggi)."""

    _attr_device_class = None
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator: BinableCoordinator, waste_type: str) -> None:
        super().__init__(coordinator, waste_type)
        self._attr_unique_id = f"{self._attr_unique_id}_days"
        if waste_type in WASTE_TYPES:
            self._attr_translation_key = f"{translation_key(waste_type)}_days"
        else:
            self._attr_name = f"{waste_type} days"

    @property
    def native_value(self) -> int | None:  # type: ignore[override]
        next_date = self.coordinator.data.next_date(self.waste_type, self.today())
        return (next_date - self.today()).days if next_date else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        next_date = self.coordinator.data.next_date(self.waste_type, self.today())
        return {"waste_type": self.waste_type, "next": next_date.isoformat() if next_date else None}


class BinableNextSensor(BinableEntity, SensorEntity):
    """Prossima raccolta in assoluto, con l'elenco dei tipi."""

    _attr_device_class = SensorDeviceClass.DATE
    _attr_translation_key = "next_collection"
    _attr_icon = "mdi:calendar-clock"

    def __init__(self, coordinator: BinableCoordinator) -> None:
        super().__init__(coordinator, "next_collection")

    def _next(self) -> tuple[date | None, list[str]]:
        data, today = self.coordinator.data, self.today()
        dates = [d for t in data.collections if (d := data.next_date(t, today))]
        if not dates:
            return None, []
        first = min(dates)
        return first, data.types_on(first)

    @property
    def native_value(self) -> date | None:
        return self._next()[0]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        first, types = self._next()
        lang = _lang(self.hass)
        return {
            "days_until": (first - self.today()).days if first else None,
            "waste_types": types,
            "waste_names": [waste_name(t, lang) for t in types],
        }


class BinableDaySensor(BinableEntity, SensorEntity):
    """Cosa si raccoglie oggi / domani, come testo pronto per notifiche e assistenti vocali."""

    def __init__(self, coordinator: BinableCoordinator, key: str, offset: int) -> None:
        super().__init__(coordinator, key)
        self._offset = offset
        self._attr_translation_key = key
        self._attr_icon = "mdi:calendar-today" if offset == 0 else "mdi:calendar-arrow-right"

    def _types(self) -> list[str]:
        return self.coordinator.data.types_on(self.today() + timedelta(days=self._offset))

    @property
    def native_value(self) -> str:
        lang = _lang(self.hass)
        types = self._types()
        if not types:
            return NONE_TEXT.get(lang, NONE_TEXT["en"])
        return ", ".join(waste_name(t, lang) for t in types)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        types = self._types()
        return {"waste_types": types, "count": len(types)}
