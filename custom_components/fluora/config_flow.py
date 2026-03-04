"""Config flow for Fluora integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST

from .const import (
    CONF_DEVICE_IP,
    CONF_PALETTE_ROUTES,
    CONF_ROUTES,
    CONF_SERIAL,
    DEFAULT_PALETTE_ROUTES,
    DEFAULT_ROUTES,
    DOMAIN,
)
from .device import FluoraDevice, parse_routes

_LOGGER = logging.getLogger(__name__)


class FluoraConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Fluora."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the config flow."""
        self._discovered_devices: list[dict[str, Any]] = []
        self._device_ip: str | None = None
        self._serial: str | None = None
        self._routes: dict[str, str] = {}
        self._palette_routes: dict[str, dict[str, str]] = {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step — discover or manual entry."""
        errors: dict[str, str] = {}

        if user_input is not None:
            selection = user_input.get("device")
            if selection == "manual":
                return await self.async_step_manual()

            # User selected a discovered device
            for dev in self._discovered_devices:
                serial = str(dev.get("serial_number", ""))
                if serial == selection:
                    self._device_ip = dev["ip"]
                    self._serial = serial
                    return await self.async_step_confirm()

            errors["base"] = "device_not_found"

        # Run discovery
        self._discovered_devices = await FluoraDevice.async_discover(timeout=3.0)

        if not self._discovered_devices:
            # No devices found, go straight to manual entry
            return await self.async_step_manual()

        # Build selection list
        device_options = {}
        for dev in self._discovered_devices:
            serial = str(dev.get("serial_number", "unknown"))
            ip = dev.get("ip", "unknown")
            device_options[serial] = f"Fluora {serial} ({ip})"
        device_options["manual"] = "Enter IP address manually"

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {vol.Required("device"): vol.In(device_options)}
            ),
            errors=errors,
        )

    async def async_step_manual(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle manual IP entry."""
        errors: dict[str, str] = {}

        if user_input is not None:
            ip = user_input[CONF_HOST]
            # Try to reach the device
            state_data = await FluoraDevice.async_get_state(ip, timeout=5.0)
            if state_data:
                self._device_ip = ip
                routes = parse_routes(state_data)
                if routes:
                    self._routes = routes
                # Try discovery for serial
                devices = await FluoraDevice.async_discover(timeout=2.0)
                for dev in devices:
                    if dev.get("ip") == ip:
                        self._serial = str(dev.get("serial_number", ""))
                        break
                if not self._serial:
                    self._serial = ip.replace(".", "_")
                return await self.async_step_confirm()

            errors["base"] = "cannot_connect"

        return self.async_show_form(
            step_id="manual",
            data_schema=vol.Schema({vol.Required(CONF_HOST): str}),
            errors=errors,
        )

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm device addition and extract routes."""
        if user_input is not None:
            # Check uniqueness
            await self.async_set_unique_id(self._serial)
            self._abort_if_unique_id_configured()

            # Build final route and palette data
            routes = self._routes or dict(DEFAULT_ROUTES)
            palette_routes = self._palette_routes or dict(DEFAULT_PALETTE_ROUTES)

            return self.async_create_entry(
                title=f"Fluora {self._serial}",
                data={
                    CONF_DEVICE_IP: self._device_ip,
                    CONF_SERIAL: self._serial,
                    CONF_ROUTES: routes,
                    CONF_PALETTE_ROUTES: palette_routes,
                },
            )

        # Try to extract routes if we haven't yet
        if not self._routes and self._device_ip:
            state_data = await FluoraDevice.async_get_state(
                self._device_ip, timeout=5.0
            )
            if state_data:
                self._routes = parse_routes(state_data)
                _LOGGER.info(
                    "Extracted %d routes from device %s",
                    len(self._routes),
                    self._serial,
                )

        route_count = len(self._routes) if self._routes else len(DEFAULT_ROUTES)
        description_placeholders = {
            "serial": self._serial or "unknown",
            "ip": self._device_ip or "unknown",
            "route_count": str(route_count),
        }

        return self.async_show_form(
            step_id="confirm",
            description_placeholders=description_placeholders,
        )
