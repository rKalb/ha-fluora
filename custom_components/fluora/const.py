"""Constants for the Fluora integration."""

DOMAIN = "fluora"

# --- Network Ports ---
PORT_CONTROL = 6767
PORT_DISCOVERY = 9090
PORT_RECEIVE = 12345

# --- Platform ---
PLATFORM_IOS = 0

# --- Modes ---
MODE_AUTO = 0
MODE_SCENE = 1
MODE_MANUAL = 2

MODE_NAMES = {0: "Auto", 1: "Scene", 2: "Manual"}

# --- Scenes ---
SCENES = ["Awaken", "Bedtime", "Focus", "Chill", "Party"]

# --- Animations (manual mode, activeAnimMan index -> name) ---
ANIM_SOLID = 21

ANIMATIONS = {
    0: "Twinkle",
    1: "Leaf Swirl",
    2: "Mirage",
    3: "Rainbow",
    4: "Rainbow Bloom",
    5: "Rainbow Swirl",
    6: "Snakes",
    7: "Hue Cycle",
    9: "Hue Cycle 2",
    11: "Gradient",
    12: "Hue EQ",
    13: "Boom Clap",
    14: "Stem EQ",
    15: "Leaf EQ",
    16: "Leaf Fade",
    17: "Stem Fade",
    18: "Sweep",
    19: "Pulse",
    20: "Lamp",
    21: "Solid Color",
    22: "Star Spangled Banner",
    23: "Star Spangled Sparkle",
    24: "Halloween Fade",
    25: "Halloween Twinkle",
    26: "Holiday Fade",
    27: "Holiday Ripple",
    28: "Holiday Twinkle",
}

# Animations to expose in effects list (skip duplicates and unknowns)
ANIMATION_EFFECTS = {
    idx: name for idx, name in ANIMATIONS.items()
    if name not in ("Hue Cycle 2",)
}

# --- Default routes for serial 408702 ---
DEFAULT_ROUTES = {
    "/SyYOTiXjQBjW": "isDisplaying",
    "/Uv7aMFw5P2lX": "brightness",
    "/iwaaMkVzOfUM": "mode",
    "/EpUwZA1GSPjO": "activeSceneIndex",
    "/tdKT8tb9mXaK": "activeAnimMan",
    "/ThWnxs65l0sj": "manualHue",
    "/y687U4Zgymsj": "manualSat",
    "/R025qh1bH2sj": "density",
    "/pH8TnD3bH2sj": "attack",
    "/R0VTy83bH2sj": "decay",
    "/qez1V83bH2sj": "color",
    "/iwaaMNQyT9lM": "reboot",
    "/eqaaMNQCOb5u": "resetWiFi",
    "/gxa8MgG6ufyj": "nickname",
    "/8t9eQOPPozkS": "utcOffset",
    "/YOdTLUdiXY6v": "usesDaylightSavings",
    "/SnfzIfTkTa8z": "checkForUpdate",
    "/qX9KIfYcORMt": "executeUpdate",
    "/VTdhMIS3p6FT": "highlight",
    "/HwBeGOxYN5Sp": "attackGlobal",
    "/HwBeJeS0ufSp": "gain",
    "/HwBeogt1MBDp": "release",
    "/HwBeiitcOaSp": "filter",
}

# Mode-specific palette routes
DEFAULT_PALETTE_ROUTES = {
    "manual": {"hue": "/ThWnxs65l0sj", "sat": "/y687U4Zgymsj"},
    "auto": {"hue": "/oRw2AnwFSSEb", "sat": "/UH9E69aUREEb"},
    "scene": {"hue": "/iYz48VRikSID", "sat": "/i8pEz2dM1erD"},
}

# --- Re-registration interval ---
REREGISTER_INTERVAL = 60  # seconds

# --- Config entry keys ---
CONF_DEVICE_IP = "device_ip"
CONF_SERIAL = "serial_number"
CONF_ROUTES = "routes"
CONF_PALETTE_ROUTES = "palette_routes"
