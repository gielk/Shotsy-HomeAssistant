"""Button entities: log an injection with the planned dose and site, and the injection editor."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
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
            LogInjectionButton(tracker),
            AddInjectionButton(tracker),
            SaveDraftButton(tracker),
            CancelDraftButton(tracker),
            DeleteDraftButton(tracker),
        ]
    )


class LogInjectionButton(GLP1Entity, ButtonEntity):
    _attr_icon = "mdi:needle"

    def __init__(self, tracker: GLP1Tracker) -> None:
        super().__init__(tracker, "injectie_registreren", "button")

    async def async_press(self) -> None:
        await self.tracker.async_log_injection()


class AddInjectionButton(GLP1Entity, ButtonEntity):
    """Opens a new injection in the editor, to log one with another date or time."""

    def __init__(self, tracker: GLP1Tracker) -> None:
        super().__init__(tracker, "injectie_toevoegen", "button")

    async def async_press(self) -> None:
        self.tracker.async_open_draft()


class DraftButton(GLP1Entity, ButtonEntity):
    """Button of the injection editor. Only available while an injection is open in it."""

    @property
    def available(self) -> bool:
        return super().available and self.tracker.draft is not None


class SaveDraftButton(DraftButton):
    def __init__(self, tracker: GLP1Tracker) -> None:
        super().__init__(tracker, "bewerken_opslaan", "button")

    async def async_press(self) -> None:
        await self.tracker.async_save_draft()


class CancelDraftButton(DraftButton):
    def __init__(self, tracker: GLP1Tracker) -> None:
        super().__init__(tracker, "bewerken_annuleren", "button")

    async def async_press(self) -> None:
        self.tracker.async_close_draft()


class DeleteDraftButton(DraftButton):
    def __init__(self, tracker: GLP1Tracker) -> None:
        super().__init__(tracker, "bewerken_verwijderen", "button")

    @property
    def available(self) -> bool:
        return super().available and not self.tracker.draft_is_new

    async def async_press(self) -> None:
        await self.tracker.async_delete_draft()
