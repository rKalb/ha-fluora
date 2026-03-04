# Fluora for Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Local network control of the [Fluora LED houseplant](https://www.thefluora.com/) for [Home Assistant](https://www.home-assistant.io/), built on a reverse-engineered OSC/UDP protocol. No cloud, no internet required — everything stays on your LAN.

---

## What You Get

| Feature | Details |
|---------|---------|
| Power | On / off toggle |
| Brightness | 0–100% slider |
| Color | Full hue + saturation color wheel |
| Effects | 33 total — Auto mode, 5 scenes, 27 animations |
| Voice control | Works with Google Home, Alexa, and Siri (via HomeKit Bridge) |
| Automations | Full Home Assistant automation and scripting support |
| Multi-device | Add as many Fluora plants as you have on the network |
| Discovery | Automatically finds Fluora devices on your LAN |

### Full Effects List

<details>
<summary>Click to expand all 33 effects</summary>

**Modes**
- Auto

**Scenes**
- Scene: Awaken
- Scene: Bedtime
- Scene: Focus
- Scene: Chill
- Scene: Party

**Animations** (Manual mode)
- Twinkle
- Leaf Swirl
- Mirage
- Rainbow
- Rainbow Bloom
- Rainbow Swirl
- Snakes
- Hue Cycle
- Gradient
- Hue EQ
- Boom Clap
- Stem EQ
- Leaf EQ
- Leaf Fade
- Stem Fade
- Sweep
- Pulse
- Lamp
- Solid Color
- Star Spangled Banner
- Star Spangled Sparkle
- Halloween Fade
- Halloween Twinkle
- Holiday Fade
- Holiday Ripple
- Holiday Twinkle

</details>

---

## Prerequisites

- **Home Assistant** 2024.1 or later (any install method — HA OS, Container, Core, Supervised)
- **Fluora LED houseplant** connected to your local Wi-Fi (2.4 GHz)
- Home Assistant and Fluora must be on the **same network/subnet**
- **Close the Fluora mobile app** before using this integration (the app takes exclusive control of the device — see [Known Limitations](#known-limitations))

---

## Installation

### Option A: HACS (Recommended)

[HACS](https://hacs.xyz/) (Home Assistant Community Store) makes it easy to install and update custom integrations.

1. Make sure [HACS is installed](https://hacs.xyz/docs/use/)
2. In Home Assistant, go to **HACS → Integrations**
3. Click the **three-dot menu** (top right) → **Custom repositories**
4. Paste the repository URL:
   ```
   https://github.com/ryankalb/ha-fluora
   ```
   and select category **Integration**. Click **Add**.
5. Back in HACS Integrations, search for **Fluora** and click **Download**
6. **Restart Home Assistant** (Settings → System → Restart)

After a HACS update is available, HACS will notify you in the sidebar.

### Option B: Manual Installation

1. Download or clone this repository
2. Copy the `custom_components/fluora/` folder into your Home Assistant config directory:
   ```
   <config>/custom_components/fluora/
   ```
   The config directory is typically `/config/` on HA OS, or `~/.homeassistant/` on Core installs. You should end up with files like `<config>/custom_components/fluora/manifest.json`.
3. **Restart Home Assistant**

---

## Setup

1. Go to **Settings → Devices & Services**
2. Click **+ Add Integration** (bottom right)
3. Search for **Fluora**
4. The integration will broadcast a discovery message on your network:
   - If a device is found, select it from the list
   - If discovery fails, choose **Enter IP address manually** and type the device's IP
5. The integration will extract the device's control routes and show a confirmation screen with the serial number, IP, and number of routes found
6. Click **Submit** — done

Your Fluora will appear as a light entity: `light.fluora_<serial>` (e.g., `light.fluora_408702`).

> **Tip:** To find your Fluora's IP address, check your router's connected devices list or use the Fluora mobile app's device info screen.

---

## Usage

### Dashboard Control

Add the entity to any dashboard. The default light card gives you:

- **Toggle** — on / off
- **Brightness slider** — 0 to 100%
- **Color wheel** — pick any color (automatically switches to Manual mode + Solid Color)
- **Effects dropdown** — select Auto, any Scene, or any Animation

### Automations

```yaml
# Turn the plant red at sunset
automation:
  - alias: "Fluora red at sunset"
    trigger:
      - platform: sun
        event: sunset
    action:
      - service: light.turn_on
        target:
          entity_id: light.fluora_408702
        data:
          hs_color: [0, 100]
          brightness: 255
```

```yaml
# Party scene when someone comes home
automation:
  - alias: "Fluora party on arrival"
    trigger:
      - platform: state
        entity_id: person.ryan
        to: "home"
    action:
      - service: light.turn_on
        target:
          entity_id: light.fluora_408702
        data:
          effect: "Scene: Party"
```

```yaml
# Gentle wake-up light
automation:
  - alias: "Fluora morning glow"
    trigger:
      - platform: time
        at: "07:00:00"
    action:
      - service: light.turn_on
        target:
          entity_id: light.fluora_408702
        data:
          effect: "Scene: Awaken"
          brightness: 128
```

```yaml
# Cycle through animations every 30 minutes
automation:
  - alias: "Fluora animation cycle"
    trigger:
      - platform: time_pattern
        minutes: "/30"
    action:
      - service: light.turn_on
        target:
          entity_id: light.fluora_408702
        data:
          effect: >
            {{ ["Rainbow Swirl", "Twinkle", "Pulse", "Leaf Swirl", "Gradient"] | random }}
```

### Voice Commands

Once exposed to a voice assistant (Google Home, Alexa, or Siri via HomeKit Bridge), you can say:

- "Turn on the Fluora"
- "Turn off the plant"
- "Set the plant to blue"
- "Set the plant brightness to 50 percent"
- "Dim the Fluora to 20 percent"

> **Note:** Effect selection by voice depends on your voice assistant's support for light effects. You may need to create automations or scenes for specific effects and trigger those by name instead (e.g., "Activate party plant").

### Services

| Service | Description |
|---------|-------------|
| `fluora.sync_state` | Re-register with all configured Fluora devices. Call this if a device stops responding. |

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| Device not discovered | Make sure HA and the Fluora are on the same subnet. Try manual IP entry. |
| Commands not working | Close the Fluora mobile app — it takes exclusive control. Call `fluora.sync_state` to re-register. |
| State looks wrong | The integration uses shadow state. If someone else controlled the device (via the app), HA won't know. Send any command to re-sync. |
| Integration not showing up | Restart HA after installing. Check that `custom_components/fluora/manifest.json` exists. |
| Device stops responding after a while | The integration re-registers every 60 seconds. If it still fails, check that the device hasn't changed IP (consider assigning a static IP/DHCP reservation in your router). |
| Color changes have no effect | The device may be in Auto or Scene mode. Select an animation effect or use the color wheel (which auto-switches to Manual + Solid Color). |

---

## How It Works

This integration communicates directly with the Fluora device over your local network using [OSC (Open Sound Control)](https://opensoundcontrol.stanford.edu/) messages over UDP. No cloud services are involved.

| Component | Details |
|-----------|---------|
| **Protocol** | OSC over UDP |
| **Control port** | 6767 — sends commands to the device |
| **Discovery port** | 9090 — device discovery and state requests |
| **Receive port** | 12345 — receives responses from the device |
| **Registration** | Sends local IP as char codes via `/fluoraDiscovery`; re-registers every 60s |
| **State** | Optimistic shadow state (tracks what HA last sent, no polling) |
| **Routes** | Control parameters use randomized route strings unique to each device, extracted from the device's FlatBuffer state during setup |

### Entity Mapping

| HA Feature | Device Parameter | Value Range |
|------------|-----------------|-------------|
| `is_on` | `isDisplaying` | `true` / `false` |
| `brightness` | `brightness` | HA 0–255 mapped to device 0.0–1.0 |
| `hs_color` | mode-specific `hue` + `sat` | HA (0–360, 0–100) mapped to device (0.0–1.0, 0.0–1.0) |
| `effect` | `mode` + `activeSceneIndex` or `activeAnimMan` | Combined list of modes, scenes, and animations |

---

## Known Limitations

- **Fluora mobile app must be closed.** The device only accepts commands from one registered client at a time. The mobile app overrides the registration when opened.
- **Shadow state only.** If the device is controlled outside of HA (e.g., via the app), HA's state display will be stale until the next command is sent from HA.
- **Device-specific routes.** Each Fluora device uses randomized OSC route strings stored in firmware. Routes are extracted automatically during setup; default routes for serial `408702` are included as a fallback.
- **UDP is lossy.** Occasional dropped commands are possible, especially on congested Wi-Fi networks. The device does not acknowledge commands.
- **2.4 GHz Wi-Fi only.** The Fluora connects to 2.4 GHz networks. Your HA instance must be reachable on the same subnet.
- **Two animations are unmapped.** Indices 8 and 10 could not be visually identified during reverse engineering and are excluded from the effects list.

---

## Contributing

Contributions are welcome! If you have a Fluora device and want to help:

1. **Report bugs** — open an issue with your HA version, Fluora serial number, and a description of the problem
2. **Map unknown animations** — if you can identify animations 8 or 10, please let us know
3. **Test with different devices** — route extraction should work for any Fluora, but more devices tested means more confidence
4. **Submit PRs** — fork, branch, make your changes, and open a pull request

### Development Setup

```bash
git clone https://github.com/ryankalb/ha-fluora.git
cd ha-fluora
# Copy to your HA config for testing
cp -r custom_components/fluora /path/to/ha-config/custom_components/
```

---

## License

This project is licensed under the [MIT License](LICENSE).

---

## Disclaimer

This integration is an independent community project. It is not affiliated with, endorsed by, or supported by Fluora or its parent company. The protocol was reverse-engineered from the publicly available mobile app for interoperability purposes. Use at your own risk.
