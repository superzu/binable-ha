"""Calendario con un evento di un giorno intero per ogni raccolta."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import BinableConfigEntry
from .const import waste_name
from .coordinator import BinableCoordinator
from .entity import BinableEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BinableConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([BinableCalendar(entry.runtime_data)])


class BinableCalendar(BinableEntity, CalendarEntity):
    _attr_translation_key = "collections"
    _attr_icon = "mdi:delete-clock"

    def __init__(self, coordinator: BinableCoordinator) -> None:
        super().__init__(coordinator, "calendar")

    def _events(self, start: date, end: date) -> list[CalendarEvent]:
        """Eventi con data in [start, end)."""
        data = self.coordinator.data
        if data is None:
            return []
        lang = (self.hass.config.language or "en").split("-")[0]
        events = [
            CalendarEvent(
                start=day,
                end=day + timedelta(days=1),
                summary=waste_name(waste_type, lang),
                description=data.provider_name,
                uid=f"{self.unique_id}_{waste_type}_{day.isoformat()}",
            )
            for waste_type, dates in data.collections.items()
            for day in dates
            if start <= day < end
        ]
        return sorted(events, key=lambda e: (e.start, e.summary))

    @property
    def event(self) -> CalendarEvent | None:
        today = self.today()
        upcoming = self._events(today, date.max)
        return upcoming[0] if upcoming else None

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        # Un evento di tutto il giorno "tocca" l'intervallo se il suo giorno vi cade anche in parte.
        start = dt_util.as_local(start_date).date()
        end_local = dt_util.as_local(end_date)
        end = end_local.date()
        if end_local.time() != datetime.min.time():
            end += timedelta(days=1)
        return self._events(start, end)
