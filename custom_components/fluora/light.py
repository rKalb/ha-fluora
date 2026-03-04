"""Fluora LED houseplant light entity."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_EFFECT,
    ATTR_HS_COLOR,
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    ANIMATION_EFFECTS,
    CONF_DEVICE_IP,
    CONF_PALETTE_ROUTES,
    CONF_ROUTES,
    CONF_SERIAL,
    DOMAIN,
    SCENES,
)
from .device import FluoraDevice

_LOGGER = logging.getLogger(__name__)

# Combined effects list: Auto + Scenes + Animations
EFFECTS_LIST: list[str] = (
    ["Auto"]
    + [f"Scene: {name}" for name in SCENES]
    + [name for name in ANIMATION_EFFECTS.values()]
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Fluora light from a config entry."""
    device: FluoraDevice = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([FluoraLight(device, entry)])


class FluoraLight(LightEntity):
    """Representation of a Fluora LED houseplant."""

    _attr_has_entity_name = True
    _attr_name = None  # Use device name
    _attr_color_mode = ColorMode.HS
    _attr_supported_color_modes = {ColorMode.HS}
    _attr_supported_features = LightEntityFeature.EFFECT
    _attr_effect_list = EFFECTS_LIST

    def __init__(self, device: FluoraDevice, entry: ConfigEntry) -> None:
        """Initialize the Fluora light."""
        self._device = device
        self._attr_unique_id = f"fluora_{device.serial}"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, device.serial)},
            "name": f"Fluora {device.serial}",
            "manufacturer": "Fluora",
            "model": "LED Houseplant",
        }

    @property
    def is_on(self) -> bool:
        """Return true if light is on."""
        return self._device.is_on

    @property
    def brightness(self) -> int | None:
        """Return the brightness of the light (0-255)."""
        return round(self._device.brightness * 255)

    @property
    def hs_color(self) -> tuple[float, float] | None:
        """Return the hue/saturation color value [hue (0-360), sat (0-100)]."""
        return (
            self._device.hue * 360.0,
            self._device.saturation * 100.0,
        )

    @property
    def effect(self) -> str | None:
        """Return the current effect."""
        return self._device.effect

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on the light with optional brightness, color, and effect."""
        # Handle effect first (may change mode)
        if ATTR_EFFECT in kwargs:
            await self._device.async_set_effect(kwargs[ATTR_EFFECT])

        # Handle color (auto-switches to Manual + Solid Color)
        if ATTR_HS_COLOR in kwargs:
            ha_hue, ha_sat = kwargs[ATTR_HS_COLOR]
            device_hue = ha_hue / 360.0
            device_sat = ha_sat / 100.0
            await self._device.async_set_color(device_hue, device_sat)
            self._device._effect = "Solid Color"

        # Handle brightness
        if ATTR_BRIGHTNESS in kwargs:
            device_brightness = kwargs[ATTR_BRIGHTNESS] / 255.0
            await self._device.async_set_brightness(device_brightness)

        # Ensure light is on
        if not self._device.is_on:
            await self._device.async_turn_on()

        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off the light."""
        await self._device.async_turn_off()
        self.async_write_ha_state()
