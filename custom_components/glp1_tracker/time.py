"""Time entities: start and end of the quiet hours."""

from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import GLP1Entity
from .tracker import GLP1ConfigEntry, GLP1Tracker


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GLP1ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    tracker = entry.runtime_data
    async_add_entities(
        [
            QuietTime(tracker, "niet_storen_van", "quiet_from"),
            QuietTime(tracker, "niet_storen_tot", "quiet_to"),
        ]
    )


class QuietTime(GLP1Entity, TimeEntity):
    def __init__(self, tracker: GLP1Tracker, key: str, field: str) -> None:
        super().__init__(tracker, key, "time")
        self._field = field

    @property
    def native_value(self) -> time:
        return getattr(self.tracker.records, self._field)

    async def async_set_value(self, value: time) -> None:
        await self.tracker.async_set(**{self._field: value})
