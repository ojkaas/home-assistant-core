"""Support for MELCloud Energy Recovery Ventilation (ERV) units."""

from typing import Any, override

from pymelcloud import DEVICE_TYPE_ERV
from pymelcloud.device import PROPERTY_POWER
from pymelcloud.erv_device import (
    FAN_SPEED_STOPPED,
    PROPERTY_FAN_SPEED,
    PROPERTY_VENTILATION_MODE,
)

from homeassistant.components.fan import FanEntity, FanEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util.percentage import (
    ordered_list_item_to_percentage,
    percentage_to_ordered_list_item,
)

from .coordinator import MelCloudConfigEntry, MelCloudDeviceUpdateCoordinator
from .entity import MelCloudEntity


async def async_setup_entry(
    _hass: HomeAssistant,
    entry: MelCloudConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up MELCloud ERV fans based on config_entry."""
    coordinators = entry.runtime_data
    async_add_entities(
        ErvFan(coordinator) for coordinator in coordinators.get(DEVICE_TYPE_ERV, [])
    )


class ErvFan(MelCloudEntity, FanEntity):
    """Fan entity for a MELCloud Energy Recovery Ventilation unit."""

    _attr_name = None
    _attr_translation_key = "ventilation"

    def __init__(self, coordinator: MelCloudDeviceUpdateCoordinator) -> None:
        """Initialize the ERV fan."""
        super().__init__(coordinator)
        self._device = coordinator.device
        self._attr_unique_id = f"{self._device.serial}-{self._device.mac}"
        self._attr_device_info = coordinator.device_info
        self._attr_preset_modes = self._device.ventilation_modes
        self._attr_supported_features = (
            FanEntityFeature.PRESET_MODE
            | FanEntityFeature.TURN_ON
            | FanEntityFeature.TURN_OFF
        )
        if self._fan_speeds:
            self._attr_supported_features |= FanEntityFeature.SET_SPEED

    @property
    def _fan_speeds(self) -> list[str]:
        """Return the fan speeds the unit supports, slowest first."""
        return self._device.fan_speeds or []

    @property
    @override
    def is_on(self) -> bool | None:
        """Return True if the unit is running."""
        return self._device.power

    @property
    @override
    def speed_count(self) -> int:
        """Return the number of speeds the unit supports."""
        return len(self._fan_speeds)

    @property
    @override
    def percentage(self) -> int | None:
        """Return the current speed as a percentage."""
        speed = self._device.fan_speed
        if speed == FAN_SPEED_STOPPED:
            return 0
        if speed not in self._fan_speeds:
            return None
        return ordered_list_item_to_percentage(self._fan_speeds, speed)

    @property
    @override
    def preset_mode(self) -> str | None:
        """Return the current ventilation mode."""
        mode = self._device.ventilation_mode
        return mode if mode in self._device.ventilation_modes else None

    @override
    async def async_turn_on(
        self,
        percentage: int | None = None,
        preset_mode: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Turn the unit on, optionally with a speed or ventilation mode."""
        properties: dict[str, Any] = {PROPERTY_POWER: True}
        if percentage:
            properties[PROPERTY_FAN_SPEED] = self._speed_for(percentage)
        if preset_mode is not None:
            properties[PROPERTY_VENTILATION_MODE] = preset_mode
        await self.coordinator.async_set(properties)

    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the unit off."""
        await self.coordinator.async_set({PROPERTY_POWER: False})

    @override
    async def async_set_percentage(self, percentage: int) -> None:
        """Set the fan speed; 0 turns the unit off."""
        if percentage == 0:
            await self.async_turn_off()
            return
        await self.coordinator.async_set(
            {PROPERTY_POWER: True, PROPERTY_FAN_SPEED: self._speed_for(percentage)}
        )

    @override
    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Set the ventilation mode."""
        await self.coordinator.async_set({PROPERTY_VENTILATION_MODE: preset_mode})

    def _speed_for(self, percentage: int) -> str:
        """Return the fan speed closest to a percentage."""
        return percentage_to_ordered_list_item(self._fan_speeds, percentage)
