"""Tests for the reminders: when they come, and the example automation that sends them."""

from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from homeassistant.util import yaml as yaml_util
import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed, async_mock_service

from custom_components.glp1_tracker.calc import next_reminder
from custom_components.glp1_tracker.const import DOMAIN
from custom_components.glp1_tracker.models import TrackerData

TZ = ZoneInfo("Europe/Amsterdam")
NIGHT = (time(23), time(8))
HOUR = timedelta(hours=1)
EXAMPLE = Path(__file__).parent.parent / "examples" / "injectie_herinnering.yaml"
PLANNED = "sensor.retatrutide_volgende_injectie"
REMINDER = "sensor.retatrutide_volgende_herinnering"


def at(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=TZ)


def sequence(due: str, count: int, **options) -> list[str]:
    """The reminders one after the other, as day and time."""
    now = at(due) - timedelta(days=5)
    found = []
    while len(found) < count and (now := next_reminder(at(due), now, TZ, **options)):
        found.append(f"{now.astimezone(TZ):%d %H:%M}")
    return found


def test_one_reminder_without_repeat():
    assert sequence("2026-12-18 22:10", 5) == ["18 22:10"]


def test_repeats_until_logged():
    assert sequence("2026-12-18 22:10", 4, repeat=HOUR) == ["18 22:10", "18 23:10", "19 00:10", "19 01:10"]


def test_repeat_pauses_at_night():
    assert sequence("2026-12-18 21:34", 6, repeat=HOUR, quiet=NIGHT) == [
        "18 21:34",
        "18 22:34",
        "19 08:00",
        "19 09:00",
        "19 10:00",
        "19 11:00",
    ]


def test_every_night_is_quiet():
    reminders = sequence("2026-12-18 21:34", 40, repeat=HOUR, quiet=NIGHT)
    assert not [r for r in reminders if r[3:] < "08:00" or r[3:] >= "23:00"]
    assert {"19 08:00", "20 08:00", "21 08:00"} <= set(reminders)


@pytest.mark.parametrize(
    ("due", "expected"),
    [
        # Planned during the quiet hours: that reminder still comes, the next ones wait.
        ("2026-12-18 23:30", ["18 23:30", "19 08:00", "19 09:00"]),
        ("2026-12-18 05:00", ["18 05:00", "18 08:00", "18 09:00"]),
        ("2026-12-18 07:17", ["18 07:17", "18 08:17", "18 09:17"]),
        ("2026-12-18 07:00", ["18 07:00", "18 08:00", "18 09:00"]),
        ("2026-12-18 23:00", ["18 23:00", "19 08:00", "19 09:00"]),
    ],
)
def test_planned_time_always_reminds(due, expected):
    assert sequence(due, 3, repeat=HOUR, quiet=NIGHT) == expected


def test_quiet_hours_during_the_day():
    assert sequence("2026-12-18 11:30", 4, repeat=HOUR, quiet=(time(12), time(14))) == [
        "18 11:30",
        "18 14:00",
        "18 15:00",
        "18 16:00",
    ]


def test_repeat_longer_than_the_quiet_hours():
    assert sequence("2026-12-18 10:00", 4, repeat=4 * HOUR, quiet=(time(13, 30), time(14, 30))) == [
        "18 10:00",
        "18 14:30",
        "18 18:00",
        "18 22:00",
    ]


def test_equal_quiet_times_are_no_quiet_hours():
    assert sequence("2026-12-18 22:10", 3, repeat=HOUR, quiet=(time(8), time(8))) == [
        "18 22:10",
        "18 23:10",
        "19 00:10",
    ]


@pytest.mark.parametrize("due", ["2026-12-18 21:34", "2026-12-18 07:17", "2026-12-18 23:30", "2026-10-24 21:30"])
@pytest.mark.parametrize("repeat", [timedelta(minutes=15), HOUR, 4 * HOUR])
@pytest.mark.parametrize("quiet", [None, NIGHT, (time(13, 30), time(14, 30))])
def test_next_reminder_stays_the_same_until_it_comes(due, repeat, quiet):
    """The time is calculated again every few minutes, which must not move a reminder."""
    options = {"before": 3 * HOUR, "repeat": repeat, "quiet": quiet}
    now = at(due).astimezone(dt_util.UTC) - timedelta(hours=5)
    expected = next_reminder(at(due), now, TZ, **options)
    for _ in range(3 * 24 * 60):
        now += timedelta(minutes=1)
        if now >= expected:
            assert now == expected
            expected = next_reminder(at(due), now, TZ, **options)
        assert next_reminder(at(due), now, TZ, **options) == expected


def test_reminder_before():
    assert sequence("2026-12-18 21:34", 3, before=timedelta(days=1), repeat=HOUR) == [
        "17 21:34",
        "18 21:34",
        "18 22:34",
    ]
    # Waits for the end of the night, and is left out if that is after the planned time.
    assert sequence("2026-12-18 09:00", 2, before=3 * HOUR, quiet=NIGHT) == ["18 08:00", "18 09:00"]
    assert sequence("2026-12-18 07:30", 2, before=3 * HOUR, quiet=NIGHT) == ["18 07:30"]


def test_snooze():
    options = {"repeat": HOUR, "quiet": NIGHT, "snoozed": at("2026-12-18 23:15")}
    # A snooze is chosen on purpose, so it may end at night.
    assert next_reminder(at("2026-12-18 21:34"), at("2026-12-18 22:16"), TZ, **options) == at("2026-12-18 23:15")
    assert next_reminder(at("2026-12-18 21:34"), at("2026-12-18 23:16"), TZ, **options) == at("2026-12-19 08:00")


@pytest.mark.parametrize("day", ["2026-03-28", "2026-10-24"])
def test_clock_change(day):
    reminders = sequence(f"{day} 21:30", 5, repeat=HOUR, quiet=NIGHT)
    assert [r[3:] for r in reminders] == ["21:30", "22:30", "08:00", "09:00", "10:00"]


def test_data_from_before_the_settings():
    data = TrackerData.from_dict({"injections": [], "interval_days": 5})
    assert (data.reminder_before, data.reminder_repeat, data.reminder_snooze) == ("off", "1h", "1h")
    assert (data.quiet, data.quiet_from, data.quiet_to) == (True, *NIGHT)
    assert TrackerData.from_dict(data.to_dict()) == data


# ----- the integration with the example automation -----


@pytest.fixture
async def notifications(hass: HomeAssistant, entry) -> list:
    """The example automation, for an injection planned on 18 January 2025 at 21:34."""
    calls = async_mock_service(hass, "notify", "mobile_app_jouw_telefoon")
    assert await async_setup_component(
        hass, "automation", {"automation": {"id": "herinnering", **yaml_util.load_yaml_dict(str(EXAMPLE))}}
    )
    await hass.services.async_call(
        DOMAIN, "log_injection", {"dose_mg": 6, "time": "2025-01-11 21:34:00"}, blocking=True
    )
    await hass.async_block_till_done()
    calls.clear()
    return calls


async def move_to(hass: HomeAssistant, freezer, moment: str) -> None:
    freezer.move_to(at(moment))
    async_fire_time_changed(hass, at(moment))
    await hass.async_block_till_done(wait_background_tasks=True)


async def tap(hass: HomeAssistant, action: str) -> None:
    hass.bus.async_fire("mobile_app_notification_action", {"action": action})
    await hass.async_block_till_done(wait_background_tasks=True)


async def choose(hass: HomeAssistant, key: str, option: str) -> None:
    await hass.services.async_call(
        "select", "select_option", {"entity_id": f"select.retatrutide_{key}", "option": option}, blocking=True
    )
    await hass.async_block_till_done()


def next_time(hass: HomeAssistant) -> str:
    state = hass.states.get(REMINDER).state
    return state if state == "unknown" else f"{dt_util.parse_datetime(state).astimezone(TZ):%d %H:%M}"


async def test_keeps_reminding_until_logged(hass: HomeAssistant, entry, notifications, freezer) -> None:
    assert next_time(hass) == "18 21:34"
    await move_to(hass, freezer, "2025-01-18 21:33:50")
    assert notifications == []

    await move_to(hass, freezer, "2025-01-18 21:34:00")
    assert [c.data["title"] for c in notifications] == ["Tijd voor injectie 2"]
    assert notifications[0].data["message"] == "6 mg retatrutide, Buik - Midden Boven."
    assert [a["title"] for a in notifications[0].data["data"]["actions"]] == ["Gezet", "Over 1 uur", "Morgen"]

    # The sensor moves on a moment later, without sending the same reminder again.
    await move_to(hass, freezer, "2025-01-18 21:34:11")
    assert next_time(hass) == "18 22:34"
    assert len(notifications) == 1

    await move_to(hass, freezer, "2025-01-18 22:34:00")
    assert notifications[1].data["title"] == "Injectie 2 nog niet gezet?"
    assert notifications[1].data["message"].endswith("Gepland vandaag om 21:34.")
    await move_to(hass, freezer, "2025-01-18 22:34:11")
    assert next_time(hass) == "19 08:00"
    await move_to(hass, freezer, "2025-01-19 08:00:00")
    assert notifications[2].data["message"].endswith("Gepland gisteren om 21:34.")
    await move_to(hass, freezer, "2025-01-19 08:00:11")

    await tap(hass, "GLP1_GEZET")
    assert hass.states.get("sensor.retatrutide_aantal_injecties").state == "2"
    assert notifications[3].data["title"] == "Injectie 2 geregistreerd"
    assert notifications[4].data == {"message": "clear_notification", "data": {"tag": "glp1-injectie"}}
    assert len(notifications) == 5
    assert next_time(hass) == "26 08:00"
    await move_to(hass, freezer, "2025-01-19 09:00:00")
    assert len(notifications) == 5


async def test_stops_when_logged_in_the_dashboard(hass: HomeAssistant, entry, notifications, freezer) -> None:
    await move_to(hass, freezer, "2025-01-18 21:34:00")
    await move_to(hass, freezer, "2025-01-18 22:00:00")
    await hass.services.async_call(
        "button", "press", {"entity_id": "button.retatrutide_injectie_registreren"}, blocking=True
    )
    await hass.async_block_till_done()
    assert [c.data["message"] for c in notifications[1:]] == ["clear_notification"]
    await move_to(hass, freezer, "2025-01-18 22:34:00")
    assert len(notifications) == 2


async def test_snooze_buttons(hass: HomeAssistant, entry, notifications, freezer) -> None:
    await choose(hass, "herinnering_uitstel", "2h")
    await move_to(hass, freezer, "2025-01-18 21:34:00")
    assert notifications[0].data["data"]["actions"][1]["title"] == "Over 2 uur"
    await move_to(hass, freezer, "2025-01-18 21:40:00")
    await tap(hass, "GLP1_LATER")
    assert next_time(hass) == "18 23:40"

    # The snooze survives a restart.
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert next_time(hass) == "18 23:40"
    await move_to(hass, freezer, "2025-01-18 22:34:00")
    assert len(notifications) == 1
    await move_to(hass, freezer, "2025-01-18 23:40:00")
    assert len(notifications) == 2

    await tap(hass, "GLP1_MORGEN")
    assert next_time(hass) == "19 21:34"

    # Another planned time makes the snooze void.
    await hass.services.async_call(
        "datetime",
        "set_value",
        {"entity_id": "datetime.retatrutide_volgende_injectie", "datetime": "2025-01-19 12:00:00"},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert next_time(hass) == "19 12:00"


async def test_tomorrow_just_after_midnight(hass: HomeAssistant, entry, notifications, freezer) -> None:
    await move_to(hass, freezer, "2025-01-19 00:30:00")
    await tap(hass, "GLP1_MORGEN")
    assert next_time(hass) == "19 21:34"


async def test_reminder_settings(hass: HomeAssistant, entry, notifications, freezer) -> None:
    await choose(hass, "herinnering_vooraf", "1d")
    assert next_time(hass) == "17 21:34"
    await move_to(hass, freezer, "2025-01-17 21:34:00")
    assert notifications[0].data["title"] == "Injectie 2 staat gepland"
    assert notifications[0].data["message"].endswith("Gepland morgen om 21:34.")
    assert [a["title"] for a in notifications[0].data["data"]["actions"]] == ["Gezet"]
    await move_to(hass, freezer, "2025-01-17 21:34:11")
    assert next_time(hass) == "18 21:34"

    await move_to(hass, freezer, "2025-01-18 22:40:00")
    assert next_time(hass) == "19 08:00"
    await hass.services.async_call(
        "time", "set_value", {"entity_id": "time.retatrutide_niet_storen_tot", "time": "07:30:00"}, blocking=True
    )
    assert next_time(hass) == "19 07:30"
    await hass.services.async_call(
        "time", "set_value", {"entity_id": "time.retatrutide_niet_storen_van", "time": "23:45:00"}, blocking=True
    )
    assert next_time(hass) == "18 23:34"
    await choose(hass, "herinnering_herhalen", "4h")
    assert next_time(hass) == "19 07:30"
    await hass.services.async_call("switch", "turn_off", {"entity_id": "switch.retatrutide_niet_storen"}, blocking=True)
    assert next_time(hass) == "19 01:34"
    await choose(hass, "herinnering_herhalen", "off")
    assert next_time(hass) == "unknown"

    # The settings survive a restart.
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("select.retatrutide_herinnering_vooraf").state == "1d"
    assert hass.states.get("select.retatrutide_herinnering_herhalen").state == "off"
    assert hass.states.get("switch.retatrutide_niet_storen").state == "off"
    assert hass.states.get("time.retatrutide_niet_storen_van").state == "23:45:00"
    assert hass.states.get("time.retatrutide_niet_storen_tot").state == "07:30:00"
