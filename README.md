# Fluora - Home Assistant Integration

Custom Home Assistant integration for the [Fluora LED houseplant](https://fluora.com), providing local network control via the reverse-engineered OSC protocol.

## Features

- **Power** on/off control
- **Brightness** slider (0-100%)
- **Color wheel** with full hue/saturation support
- **29 effects** including:
  - Auto mode
  - 5 scenes (Awaken, Bedtime, Focus, Chill, Party)
  - 27 manual animations (Twinkle, Rainbow Swirl, Pulse, Solid Color, and more)
- **Automations** — trigger any feature from HA automations
- **Voice control** via Google Home, Alexa, or Siri (via HomeKit bridge)
- **Multi-device support** — add multiple Fluora plants
- **Auto-discovery** — finds devices on your network automatically

## Installation

### HACS (Recommended)

1. Open HACS in Home Assistant
2. Click the three dots menu → **Custom repositories**
3. Add this repository URL with category **Integration**
4. Search for "Fluora" and install
5. Restart Home Assistant

### Manual

1. Copy the `custom_components/fluora` folder to your Home Assistant `config/custom_components/` directory
2. Restart Home Assistant

## Setup

1. Go to **Settings → Devices & Services → Add Integration**
2. Search for "Fluora"
3. The integration will discover your device automatically, or you can enter the IP address manually
4. Confirm the device and you're done

## Usage

### Dashboard

The Fluora appears as a light entity (`light.fluora_<serial>`) with:
- On/off toggle
- Brightness slider
- Color wheel (switches to Manual mode + Solid Color automatically)
- Effects dropdown with all modes, scenes, and animations

### Automations

```yaml
# Turn plant red at sunset
automation:
  - trigger:
      - platform: sun
        event: sunset
    action:
      - service: light.turn_on
        target:
          entity_id: light.fluora_408702
        data:
          hs_color: [0, 100]
          brightness: 255

# Party mode when motion detected
automation:
  - trigger:
      - platform: state
        entity_id: binary_sensor.living_room_motion
        to: "on"
    action:
      - service: light.turn_on
        target:
          entity_id: light.fluora_408702
        data:
          effect: "Scene: Party"
```

### Voice Commands

- "Turn on the plant"
- "Set the plant to blue"
- "Set the plant brightness to 50%"
- "Set the plant to Party mode" (via effect)

### Services

- `fluora.sync_state` — Re-register with all Fluora devices (useful if the device stops responding)

## Known Limitations

- **Close the Fluora mobile app** before using this integration. The app overrides the device registration and will prevent HA from controlling the plant.
- **Shadow state only** — the integration tracks what it last sent. If someone uses the Fluora app, HA's state display will be stale until the next command is sent.
- **Routes are device-specific** — the randomized OSC routes are stored in the device's firmware. Default routes for serial 408702 are included; other devices will have routes extracted automatically during setup.
- **UDP protocol** — commands are sent via UDP which is inherently lossy. Occasional dropped commands are possible on congested networks.
- **Animation indices 8 and 10** are unmapped (couldn't be visually identified during reverse engineering).

## Technical Details

- Protocol: OSC (Open Sound Control) over UDP
- Ports: 6767 (control), 9090 (discovery), 12345 (receive)
- Re-registration: every 60 seconds to maintain connection
- State management: optimistic shadow state (no polling)
