"""Select entities: next injection site, chart range and the injection editor."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .calc import next_site
from .const import CHART_RANGES
from .entity import DraftEntity, GLP1Entity
from .models import Injection
from .tracker import GLP1ConfigEntry, GLP1Tracker


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GLP1ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    tracker = entry.runtime_data
    async_add_entities(
        [SiteSelect(tracker), ChartRangeSelect(tracker), EditInjectionSelect(tracker), DraftSiteSelect(tracker)]
    )


class SiteSelect(GLP1Entity, SelectEntity):
    """Where the next injection goes. Defaults to the site used longest ago."""

    _attr_icon = "mdi:human-handsdown"

    def __init__(self, tracker: GLP1Tracker) -> None:
        super().__init__(tracker, "volgende_prikplek", "select")

    @property
    def options(self) -> list[str]:
        return self.tracker.sites

    @property
    def current_option(self) -> str | None:
        return next_site(self.tracker.records, self.tracker.sites)

    async def async_select_option(self, option: str) -> None:
        await self.tracker.async_set(next_site=option)


class ChartRangeSelect(GLP1Entity, SelectEntity):
    """Period shown in the dashboard weight chart."""

    _attr_options = CHART_RANGES
    _attr_icon = "mdi:calendar-range"

    def __init__(self, tracker: GLP1Tracker) -> None:
        super().__init__(tracker, "grafiekperiode", "select")

    @property
    def current_option(self) -> str:
        return self.tracker.records.chart_range

    async def async_select_option(self, option: str) -> None:
        await self.tracker.async_set(chart_range=option)


class EditInjectionSelect(GLP1Entity, SelectEntity):
    """Opens a logged injection in the editor. Newest first, like the injection list."""

    def __init__(self, tracker: GLP1Tracker) -> None:
        super().__init__(tracker, "injectie_bewerken", "select")

    @staticmethod
    def _label(number: int, injection: Injection) -> str:
        return f"{number} · {dt_util.as_local(injection.time):%d-%m-%Y %H:%M} · {injection.dose_mg:g} mg"

    @property
    def options(self) -> list[str]:
        return [self._label(n, i) for n, i in enumerate(self.tracker.records.injections, start=1)][::-1]

    @property
    def current_option(self) -> str | None:
        draft = self.tracker.draft
        if draft is None or self.tracker.draft_is_new:
            return None
        return next(
            (self._label(n, i) for n, i in enumerate(self.tracker.records.injections, start=1) if i.id == draft.id),
            None,
        )

    async def async_select_option(self, option: str) -> None:
        self.tracker.async_open_draft(self.tracker.records.injections[::-1][self.options.index(option)])


class DraftSiteSelect(DraftEntity, SelectEntity):
    def __init__(self, tracker: GLP1Tracker) -> None:
        super().__init__(tracker, "bewerken_prikplek", "select")

    @property
    def options(self) -> list[str]:
        # Also the sites used before that are no longer in the rotation.
        used = [i.site for i in self.tracker.records.injections if i.site]
        return list(dict.fromkeys([*self.tracker.sites, *used]))

    @property
    def current_option(self) -> str | None:
        return self.tracker.draft.site

    async def async_select_option(self, option: str) -> None:
        await self.tracker.async_update_draft(site=option)
