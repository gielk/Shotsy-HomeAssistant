"""Text entities: notes for the agenda day and in the injection editor."""

from __future__ import annotations

from homeassistant.components.text import TextEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import GLP1Entity
from .tracker import GLP1ConfigEntry, GLP1Tracker


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GLP1ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([DayNote(entry.runtime_data), DraftNote(entry.runtime_data)])


class DayNote(GLP1Entity, TextEntity):
    _attr_icon = "mdi:note-text-outline"
    _attr_native_max = 255

    def __init__(self, tracker: GLP1Tracker) -> None:
        super().__init__(tracker, "dagnotitie", "text")

    @property
    def native_value(self) -> str:
        return self.tracker.records.day(self.tracker.day).notes

    async def async_set_value(self, value: str) -> None:
        await self.tracker.async_log_day(self.tracker.day, notes=value.strip())


class DraftNote(GLP1Entity, TextEntity):
    _attr_native_max = 255

    def __init__(self, tracker: GLP1Tracker) -> None:
        super().__init__(tracker, "bewerken_notitie", "text")

    @property
    def native_value(self) -> str | None:
        # Imported notes can be longer than a state may be; they stay whole unless edited.
        return self.tracker.draft.notes[: self._attr_native_max] if self.tracker.draft else None

    async def async_set_value(self, value: str) -> None:
        await self.tracker.async_update_draft(notes=value.strip())
