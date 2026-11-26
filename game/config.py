"""Settings for the PawPilots floor game.

Everything here can be tuned during the dog trial (milestone M2). Values the
owner changes while playing (theme, difficulty, play area) are saved to
settings.json next to this package, so the projector setup is remembered.
"""

import json
from pathlib import Path

# Logical render size. The game always draws at this size and pygame scales it
# to whatever the projector reports, so the same code runs on a laptop and a Pi.
LOGICAL_SIZE = (1280, 720)
FPS = 60

# Colour themes. Dogs are dichromats: they see blue and yellow well and red
# poorly, so blue and amber come first. Red is kept because the owner asked for it.
THEMES = {
    "blue": (60, 150, 255),
    "amber": (255, 170, 30),
    "red": (255, 45, 35),
}
THEME_ORDER = ["blue", "amber", "red"]

# Difficulty 1 (gentle) to 5 (fast). Speeds are in logical pixels per second;
# on a ~1 m wide projection, 300 px/s is roughly 25 cm/s.
DIFFICULTY = {
    1: dict(squirrels=1, holes=5, peek=(2.5, 4.0), hidden=(1.5, 3.0), run_chance=0.25, run_speed=170, rise=0.45),
    2: dict(squirrels=1, holes=6, peek=(1.8, 3.0), hidden=(1.0, 2.5), run_chance=0.35, run_speed=230, rise=0.35),
    3: dict(squirrels=2, holes=7, peek=(1.2, 2.5), hidden=(0.8, 2.0), run_chance=0.45, run_speed=290, rise=0.30),
    4: dict(squirrels=2, holes=8, peek=(0.9, 1.8), hidden=(0.6, 1.5), run_chance=0.55, run_speed=360, rise=0.25),
    5: dict(squirrels=3, holes=9, peek=(0.7, 1.4), hidden=(0.4, 1.2), run_chance=0.60, run_speed=440, rise=0.20),
}

FINALE_SECONDS = 6.0

DEFAULTS = {
    "theme": "blue",
    "difficulty": 2,
    # Play area inside the projected image, in logical pixels: x, y, w, h.
    # Shrink or move it with the arrow keys so it fits the floor you have.
    "play_area": [80, 60, 1120, 600],
    # Welfare: short sessions, then a forced rest so the dog doesn't fixate on light.
    "session_minutes": 12,
    "cooldown_minutes": 20,
}

SETTINGS_PATH = Path(__file__).resolve().parent.parent / "settings.json"


def load_settings():
    settings = dict(DEFAULTS)
    try:
        with open(SETTINGS_PATH, encoding="utf-8") as f:
            saved = json.load(f)
        settings.update({k: v for k, v in saved.items() if k in DEFAULTS})
    except (OSError, ValueError):
        pass
    if settings["theme"] not in THEMES:
        settings["theme"] = DEFAULTS["theme"]
    settings["difficulty"] = min(5, max(1, int(settings["difficulty"])))
    return settings


def save_settings(settings):
    try:
        with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
            json.dump(settings, f, indent=2)
    except OSError:
        pass  # Read-only filesystem etc.: the game still works, it just forgets.
