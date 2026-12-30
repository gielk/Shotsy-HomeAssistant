"""Switch entity: quiet hours for the repeated reminders."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import GLP1Entity
from .tracker import GLP1ConfigEntry, GLP1Tracker


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GLP1ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([QuietSwitch(entry.runtime_data)])


class QuietSwitch(GLP1Entity, SwitchEntity):
    def __init__(self, tracker: GLP1Tracker) -> None:
        super().__init__(tracker, "niet_storen", "switch")

    @property
    def is_on(self) -> bool:
        return self.tracker.records.quiet

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.tracker.async_set(quiet=True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.tracker.async_set(quiet=False)
