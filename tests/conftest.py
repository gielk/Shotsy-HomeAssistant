"""Fixtures for GLP-1 Tracker tests."""

from pathlib import Path

from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.glp1_tracker.const import DOMAIN

pytest_plugins = "pytest_homeassistant_custom_component"

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def sample_csv() -> str:
    return (FIXTURES / "shotsy_sample.csv").read_text()


@pytest.fixture
async def entry(hass: HomeAssistant, enable_custom_integrations, freezer) -> MockConfigEntry:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2025-01-14 12:00:00+01:00")
    hass.states.async_set("sensor.phone_weight", "118.0", {"unit_of_measurement": "kg", "device_class": "weight"})
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Retatrutide",
        unique_id="retatrutide",
        data={
            "medication": "retatrutide",
            "name": "Retatrutide",
            "interval_days": 7,
            "height_cm": 203,
            "weight_entity": "sensor.phone_weight",
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry
