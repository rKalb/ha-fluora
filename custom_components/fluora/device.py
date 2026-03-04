"""Async Fluora device protocol and shadow state management."""

from __future__ import annotations

import asyncio
import json
import logging
import struct
from typing import Any

from .const import (
    ANIM_SOLID,
    ANIMATIONS,
    DEFAULT_PALETTE_ROUTES,
    DEFAULT_ROUTES,
    MODE_AUTO,
    MODE_MANUAL,
    MODE_SCENE,
    PLATFORM_IOS,
    PORT_CONTROL,
    PORT_DISCOVERY,
    PORT_RECEIVE,
    SCENES,
)

_LOGGER = logging.getLogger(__name__)


# --- OSC Protocol (pure functions, ported directly from fluora_control.py) ---


def osc_string(s: str) -> bytes:
    """Encode a string in OSC format (null-terminated, padded to 4 bytes)."""
    encoded = s.encode("utf-8") + b"\x00"
    padding = (4 - len(encoded) % 4) % 4
    return encoded + b"\x00" * padding


def osc_int(i: int) -> bytes:
    """Encode an integer in OSC format (big-endian 32-bit)."""
    return struct.pack(">i", i)


def osc_float(f: float) -> bytes:
    """Encode a float in OSC format (big-endian 32-bit)."""
    return struct.pack(">f", f)


def build_osc_message(address: str, args: list | None = None) -> bytes:
    """Build an OSC message with typed arguments."""
    msg = osc_string(address)
    if args:
        type_tags = ","
        arg_bytes = b""
        for v in args:
            if isinstance(v, float):
                type_tags += "f"
                arg_bytes += osc_float(v)
            else:
                type_tags += "i"
                arg_bytes += osc_int(int(v))
        msg += osc_string(type_tags)
        msg += arg_bytes
    else:
        msg += osc_string(",")
    return msg


# --- Value Encoding ---


def encode_float(value: float) -> list:
    """Encode a float value + platform byte."""
    return [float(value), PLATFORM_IOS]


def encode_int(value: int) -> list[int]:
    """Encode an integer value + platform byte."""
    return [int(value), PLATFORM_IOS]


def encode_bool(value: bool) -> list[int]:
    """Encode a boolean value + platform byte."""
    return [1 if value else 0, PLATFORM_IOS]


# --- FlatBuffer Route Parsing ---


def parse_routes(state_data: bytes) -> dict[str, str]:
    """Extract route -> label mapping from FlatBuffer state data.

    In the FlatBuffer binary, each route string is immediately followed by
    its label string (with null padding + 4-byte LE length prefix between them).
    """
    routes: dict[str, str] = {}
    i = 0
    while i < len(state_data):
        if state_data[i] == ord("/"):
            end = i + 1
            while end < len(state_data) and end - i < 20:
                c = state_data[end]
                if (48 <= c <= 57) or (65 <= c <= 90) or (97 <= c <= 122):
                    end += 1
                else:
                    break
            route_len = end - i
            if 10 <= route_len <= 16:
                try:
                    route = state_data[i:end].decode("ascii")
                except (UnicodeDecodeError, ValueError):
                    i = end
                    continue
                pos = end
                while pos < len(state_data) and state_data[pos] == 0:
                    pos += 1
                if pos + 4 < len(state_data):
                    label_len = struct.unpack_from("<I", state_data, pos)[0]
                    if 1 <= label_len <= 50:
                        label_start = pos + 4
                        label_end = label_start + label_len
                        if label_end <= len(state_data):
                            try:
                                label = state_data[label_start:label_end].decode(
                                    "utf-8", errors="strict"
                                )
                                if all(32 <= ord(c) < 127 for c in label):
                                    if route not in routes:
                                        routes[route] = label
                            except (UnicodeDecodeError, ValueError):
                                pass
                i = end
            else:
                i += 1
        else:
            i += 1
    return routes


# --- UDP Protocol ---


class FluoraUDPProtocol(asyncio.DatagramProtocol):
    """Asyncio datagram protocol for Fluora communication."""

    def __init__(self) -> None:
        self.transport: asyncio.DatagramTransport | None = None
        self._response_future: asyncio.Future | None = None
        self._fragments: dict[int, bytes] = {}
        self._total_expected: int | None = None

    def connection_made(self, transport: asyncio.DatagramTransport) -> None:
        self.transport = transport

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        if self._response_future and not self._response_future.done():
            self._response_future.set_result((data, addr))

    def error_received(self, exc: Exception) -> None:
        _LOGGER.debug("UDP error: %s", exc)

    def connection_lost(self, exc: Exception | None) -> None:
        self.transport = None

    async def wait_for_response(self, timeout: float = 2.0) -> tuple[bytes, tuple[str, int]] | None:
        """Wait for a single UDP response."""
        loop = asyncio.get_running_loop()
        self._response_future = loop.create_future()
        try:
            return await asyncio.wait_for(self._response_future, timeout=timeout)
        except asyncio.TimeoutError:
            return None
        finally:
            self._response_future = None


class FluoraDevice:
    """Async interface to a Fluora LED houseplant device."""

    def __init__(
        self,
        ip: str,
        serial: str,
        routes: dict[str, str] | None = None,
        palette_routes: dict[str, dict[str, str]] | None = None,
    ) -> None:
        self.ip = ip
        self.serial = serial
        self.routes = routes or dict(DEFAULT_ROUTES)
        self.palette_routes = palette_routes or dict(DEFAULT_PALETTE_ROUTES)

        # Shadow state
        self._is_on: bool = False
        self._brightness: float = 1.0
        self._hue: float = 0.0
        self._saturation: float = 1.0
        self._mode: int = MODE_AUTO
        self._scene_index: int = 0
        self._animation_index: int = ANIM_SOLID
        self._effect: str | None = "Auto"

        # Protocol
        self._protocol: FluoraUDPProtocol | None = None
        self._transport: asyncio.DatagramTransport | None = None
        self._registered: bool = False

    # --- Properties (shadow state) ---

    @property
    def is_on(self) -> bool:
        return self._is_on

    @property
    def brightness(self) -> float:
        return self._brightness

    @property
    def hue(self) -> float:
        return self._hue

    @property
    def saturation(self) -> float:
        return self._saturation

    @property
    def mode(self) -> int:
        return self._mode

    @property
    def scene_index(self) -> int:
        return self._scene_index

    @property
    def animation_index(self) -> int:
        return self._animation_index

    @property
    def effect(self) -> str | None:
        return self._effect

    # --- Route lookup ---

    def _find(self, label: str) -> str:
        """Find a route by its label name."""
        for route, rlabel in self.routes.items():
            if rlabel == label:
                return route
        raise ValueError(f"Route not found for '{label}'")

    # --- Transport ---

    async def async_setup(self, hass_loop: asyncio.AbstractEventLoop) -> None:
        """Create UDP transport for sending commands."""
        self._transport, self._protocol = await hass_loop.create_datagram_endpoint(
            FluoraUDPProtocol,
            local_addr=("0.0.0.0", 0),  # Ephemeral port for sending
        )

    async def async_teardown(self) -> None:
        """Close UDP transport."""
        if self._transport:
            self._transport.close()
            self._transport = None
            self._protocol = None
        self._registered = False

    def _send(self, route: str, values: list) -> None:
        """Send an OSC command via UDP (fire-and-forget)."""
        if not self._transport:
            _LOGGER.warning("Cannot send: transport not initialized")
            return
        msg = build_osc_message(route, values)
        self._transport.sendto(msg, (self.ip, PORT_CONTROL))

    # --- Registration ---

    async def async_register(self, local_ip: str) -> bool:
        """Register with the device via /fluoraDiscovery.

        Uses a temporary socket on the receive port to get the response.
        """
        loop = asyncio.get_running_loop()
        transport = None
        try:
            transport, protocol = await loop.create_datagram_endpoint(
                FluoraUDPProtocol,
                local_addr=("0.0.0.0", PORT_RECEIVE),
                reuse_port=True,
            )
            ip_chars = [ord(c) for c in local_ip]
            msg = build_osc_message("/fluoraDiscovery", ip_chars)
            transport.sendto(msg, (self.ip, PORT_DISCOVERY))
            result = await protocol.wait_for_response(timeout=2.0)
            self._registered = True
            if result:
                _LOGGER.debug("Registered with Fluora at %s", self.ip)
            else:
                _LOGGER.debug("Registration sent to %s (no response)", self.ip)
            return True
        except OSError as err:
            _LOGGER.warning("Registration failed for %s: %s", self.ip, err)
            return False
        finally:
            if transport:
                transport.close()

    # --- Discovery (class method for config flow) ---

    @staticmethod
    async def async_discover(timeout: float = 3.0) -> list[dict[str, Any]]:
        """Broadcast discovery and find Fluora devices."""
        loop = asyncio.get_running_loop()
        devices: list[dict[str, Any]] = []

        class DiscoveryProtocol(asyncio.DatagramProtocol):
            def __init__(self) -> None:
                self.transport: asyncio.DatagramTransport | None = None

            def connection_made(self, transport: asyncio.DatagramTransport) -> None:
                self.transport = transport

            def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
                if data and data[0] == ord("$"):
                    try:
                        info = json.loads(data[1:].decode("utf-8"))
                        info["ip"] = addr[0]
                        devices.append(info)
                    except (json.JSONDecodeError, UnicodeDecodeError):
                        pass

        transport = None
        try:
            transport, protocol = await loop.create_datagram_endpoint(
                DiscoveryProtocol,
                local_addr=("0.0.0.0", PORT_RECEIVE),
                reuse_port=True,
                allow_broadcast=True,
            )
            msg = build_osc_message("/fluoraDiscovery")
            transport.sendto(msg, ("255.255.255.255", PORT_DISCOVERY))
            await asyncio.sleep(timeout)
        except OSError as err:
            _LOGGER.warning("Discovery failed: %s", err)
        finally:
            if transport:
                transport.close()

        return devices

    # --- State fetch (for config flow and sync) ---

    @staticmethod
    async def async_get_state(ip: str, timeout: float = 5.0) -> bytes | None:
        """Request and reassemble the FlatBuffer state from a device."""
        loop = asyncio.get_running_loop()
        fragments: dict[int, bytes] = {}
        total_expected: int | None = None
        done_event = asyncio.Event()

        class StateProtocol(asyncio.DatagramProtocol):
            def __init__(self) -> None:
                self.transport: asyncio.DatagramTransport | None = None

            def connection_made(self, transport: asyncio.DatagramTransport) -> None:
                self.transport = transport

            def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
                nonlocal total_expected
                if len(data) >= 4 and data[0] == 0x46:  # 'F' = FlatBuffer
                    total_expected = data[2]
                    frag_idx = data[3]
                    fragments[frag_idx] = data[4:]
                    if total_expected and len(fragments) == total_expected:
                        done_event.set()

        transport = None
        try:
            transport, protocol = await loop.create_datagram_endpoint(
                StateProtocol,
                local_addr=("0.0.0.0", PORT_RECEIVE),
                reuse_port=True,
            )
            msg = build_osc_message("/getState")
            transport.sendto(msg, (ip, PORT_DISCOVERY))

            try:
                await asyncio.wait_for(done_event.wait(), timeout=timeout)
            except asyncio.TimeoutError:
                pass
        except OSError as err:
            _LOGGER.warning("State fetch failed for %s: %s", ip, err)
            return None
        finally:
            if transport:
                transport.close()

        if not fragments:
            return None

        total = total_expected or (max(fragments.keys()) + 1)
        assembled = b""
        for i in range(total):
            assembled += fragments.get(i, b"\x00" * 512)
        return assembled

    # --- High-level commands ---

    async def async_turn_on(self) -> None:
        """Turn the Fluora on."""
        self._send(self._find("isDisplaying"), encode_bool(True))
        self._is_on = True

    async def async_turn_off(self) -> None:
        """Turn the Fluora off."""
        self._send(self._find("isDisplaying"), encode_bool(False))
        self._is_on = False

    async def async_set_brightness(self, value: float) -> None:
        """Set brightness (0.0 to 1.0)."""
        value = max(0.0, min(1.0, value))
        self._send(self._find("brightness"), encode_float(value))
        self._brightness = value

    async def async_set_mode(self, mode: int) -> None:
        """Set engine mode (0=Auto, 1=Scene, 2=Manual)."""
        self._send(self._find("mode"), encode_int(mode))
        self._mode = mode

    async def async_set_scene(self, index: int) -> None:
        """Set active scene (0-4)."""
        index = max(0, min(4, index))
        self._send(self._find("activeSceneIndex"), encode_int(index))
        self._scene_index = index

    async def async_set_animation(self, index: int) -> None:
        """Set manual mode animation (0-28). Switches to manual mode first."""
        index = max(0, min(28, index))
        self._send(self._find("mode"), encode_int(MODE_MANUAL))
        self._mode = MODE_MANUAL
        await asyncio.sleep(0.05)
        self._send(self._find("activeAnimMan"), encode_int(index))
        self._animation_index = index

    async def async_set_color(self, hue: float, saturation: float = 1.0) -> None:
        """Set solid color in manual mode.

        Switches to Manual mode + Solid Color animation, then sets sat + hue.
        hue: 0.0-1.0, saturation: 0.0-1.0
        """
        hue = max(0.0, min(1.0, hue))
        saturation = max(0.0, min(1.0, saturation))

        self._send(self._find("mode"), encode_int(MODE_MANUAL))
        self._mode = MODE_MANUAL
        await asyncio.sleep(0.05)

        self._send(self._find("activeAnimMan"), encode_int(ANIM_SOLID))
        self._animation_index = ANIM_SOLID
        await asyncio.sleep(0.05)

        self._send(
            self.palette_routes["manual"]["sat"], encode_float(saturation)
        )
        await asyncio.sleep(0.05)

        self._send(self.palette_routes["manual"]["hue"], encode_float(hue))

        self._hue = hue
        self._saturation = saturation

    async def async_set_effect(self, effect: str) -> None:
        """Set an effect by name from the combined effects list."""
        self._effect = effect

        if effect == "Auto":
            await self.async_set_mode(MODE_AUTO)
            return

        if effect.startswith("Scene: "):
            scene_name = effect[7:]  # Strip "Scene: " prefix
            if scene_name in SCENES:
                await self.async_set_mode(MODE_SCENE)
                await asyncio.sleep(0.05)
                await self.async_set_scene(SCENES.index(scene_name))
                return

        # Must be an animation name
        for idx, name in ANIMATIONS.items():
            if name == effect:
                await self.async_set_animation(idx)
                return

        _LOGGER.warning("Unknown effect: %s", effect)
