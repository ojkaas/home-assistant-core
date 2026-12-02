"""Test the MELCloud fan platform."""

from typing import Any
from unittest.mock import MagicMock

import pytest
from pytest_homeassistant.common import MockConfigEntry, snapshot_platform
from syrupy.assertion import SnapshotAssertion

from homeassistant.components.fan import (
    DOMAIN as FAN_DOMAIN,
    FanEntityStateAttribute,
    FanService,
    FanServiceArgument,
)
from homeassistant.const import STATE_OFF, STATE_ON, Platform, TargetKey
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from . import setup_platform

ERV_FAN_ENTITY = "fan.lossnay"


@pytest.mark.usefixtures("mock_get_erv_devices")
async def test_all_entities(
    hass: HomeAssistant,
    snapshot: SnapshotAssertion,
    mock_config_entry: MockConfigEntry,
    entity_registry: er.EntityRegistry,
) -> None:
    """Test all fan entities with snapshot."""
    await setup_platform(hass, mock_config_entry, [Platform.FAN])
    await snapshot_platform(hass, entity_registry, snapshot, mock_config_entry.entry_id)


@pytest.mark.parametrize(
    ("power", "fan_speed", "ventilation_mode", "state", "percentage", "preset"),
    [
        (True, "2", "recovery", STATE_ON, 50, "recovery"),
        (True, "4", "bypass", STATE_ON, 100, "bypass"),
        (False, "0", "auto", STATE_OFF, 0, "auto"),
        (True, "undefined", "undefined", STATE_ON, None, None),
    ],
)
@pytest.mark.usefixtures("mock_get_erv_devices")
async def test_state(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_erv_device: MagicMock,
    power: bool,
    fan_speed: str,
    ventilation_mode: str,
    state: str,
    percentage: int | None,
    preset: str | None,
) -> None:
    """The state reflects power, fan speed and ventilation mode."""
    mock_erv_device.power = power
    mock_erv_device.fan_speed = fan_speed
    mock_erv_device.ventilation_mode = ventilation_mode
    await setup_platform(hass, mock_config_entry, [Platform.FAN])
    fan_state = hass.states.get(ERV_FAN_ENTITY)
    assert fan_state is not None
    assert fan_state.state == state
    assert fan_state.attributes[FanEntityStateAttribute.PERCENTAGE] == percentage
    assert fan_state.attributes[FanEntityStateAttribute.PRESET_MODE] == preset


@pytest.mark.parametrize(
    ("service", "service_data", "expected"),
    [
        (FanService.TURN_ON, {}, {"power": True}),
        (
            FanService.TURN_ON,
            {FanServiceArgument.PERCENTAGE: 75},
            {"power": True, "fan_speed": "3"},
        ),
        (
            FanService.TURN_ON,
            {FanServiceArgument.PRESET_MODE: "bypass"},
            {"power": True, "ventilation_mode": "bypass"},
        ),
        (FanService.TURN_OFF, {}, {"power": False}),
        (
            FanService.SET_PERCENTAGE,
            {FanServiceArgument.PERCENTAGE: 30},
            {"power": True, "fan_speed": "2"},
        ),
        (
            FanService.SET_PERCENTAGE,
            {FanServiceArgument.PERCENTAGE: 0},
            {"power": False},
        ),
        (
            FanService.SET_PRESET_MODE,
            {FanServiceArgument.PRESET_MODE: "auto"},
            {"ventilation_mode": "auto"},
        ),
    ],
)
@pytest.mark.usefixtures("mock_get_erv_devices")
async def test_services(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_erv_device: MagicMock,
    service: str,
    service_data: dict[str, Any],
    expected: dict[str, Any],
) -> None:
    """Fan services write the matching ERV properties."""
    await setup_platform(hass, mock_config_entry, [Platform.FAN])
    await hass.services.async_call(
        FAN_DOMAIN,
        service,
        {TargetKey.ENTITY_ID: ERV_FAN_ENTITY, **service_data},
        blocking=True,
    )
    mock_erv_device.set.assert_awaited_once_with(expected)


@pytest.mark.usefixtures("mock_get_erv_devices")
async def test_no_fan_speeds(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_erv_device: MagicMock,
) -> None:
    """A unit without reported fan speeds does not offer speed control."""
    mock_erv_device.fan_speeds = None
    await setup_platform(hass, mock_config_entry, [Platform.FAN])
    fan_state = hass.states.get(ERV_FAN_ENTITY)
    assert fan_state is not None
    assert FanEntityStateAttribute.PERCENTAGE not in fan_state.attributes
    assert fan_state.attributes[FanEntityStateAttribute.PRESET_MODE] == "recovery"
