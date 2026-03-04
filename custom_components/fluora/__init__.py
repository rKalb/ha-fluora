"""The Fluora integration."""

from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.network import get_url

from .const import (
    CONF_DEVICE_IP,
    CONF_PALETTE_ROUTES,
    CONF_ROUTES,
    CONF_SERIAL,
    DOMAIN,
    REREGISTER_INTERVAL,
)
from .device import FluoraDevice

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.LIGHT]


def _get_local_ip(hass: HomeAssistant) -> str:
    """Get the local IP address from HA's network config."""
    try:
        internal_url = get_url(hass, allow_external=False)
        # Parse IP from URL like http://192.168.1.x:8123
        from urllib.parse import urlparse

        parsed = urlparse(internal_url)
        host = parsed.hostname
        if host and host not in ("localhost", "127.0.0.1"):
            return host
    except Exception:
        pass

    # Fallback: use socket to detect local IP
    import socket

    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.168.1.1", 80))
        return s.getsockname()[0]
    except Exception:
        return "0.0.0.0"
    finally:
        s.close()


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Fluora from a config entry."""
    hass.data.setdefault(DOMAIN, {})

    ip = entry.data[CONF_DEVICE_IP]
    serial = entry.data[CONF_SERIAL]
    routes = entry.data.get(CONF_ROUTES)
    palette_routes = entry.data.get(CONF_PALETTE_ROUTES)

    device = FluoraDevice(
        ip=ip,
        serial=serial,
        routes=routes,
        palette_routes=palette_routes,
    )

    # Set up UDP transport
    await device.async_setup(hass.loop)

    # Initial registration
    local_ip = await hass.async_add_executor_job(_get_local_ip, hass)
    await device.async_register(local_ip)

    # Periodic re-registration to stay connected
    async def _reregister(_now=None) -> None:
        lip = await hass.async_add_executor_job(_get_local_ip, hass)
        await device.async_register(lip)

    cancel_reregister = async_track_time_interval(
        hass, _reregister, timedelta(seconds=REREGISTER_INTERVAL)
    )

    hass.data[DOMAIN][entry.entry_id] = device
    hass.data[DOMAIN][f"{entry.entry_id}_cancel"] = cancel_reregister

    # Set up light platform
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Register sync_state service
    async def handle_sync_state(call: ServiceCall) -> None:
        """Re-register with all configured devices."""
        for eid, obj in hass.data[DOMAIN].items():
            if isinstance(obj, FluoraDevice):
                lip = await hass.async_add_executor_job(_get_local_ip, hass)
                await obj.async_register(lip)

    if not hass.services.has_service(DOMAIN, "sync_state"):
        hass.services.async_register(DOMAIN, "sync_state", handle_sync_state)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    if unload_ok:
        # Cancel re-registration timer
        cancel = hass.data[DOMAIN].pop(f"{entry.entry_id}_cancel", None)
        if cancel:
            cancel()

        # Tear down device
        device: FluoraDevice = hass.data[DOMAIN].pop(entry.entry_id, None)
        if device:
            await device.async_teardown()

        # Remove service if no devices left
        has_devices = any(
            isinstance(v, FluoraDevice) for v in hass.data[DOMAIN].values()
        )
        if not has_devices:
            hass.services.async_remove(DOMAIN, "sync_state")
            hass.data.pop(DOMAIN, None)

    return unload_ok
