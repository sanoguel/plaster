import json
import os
from pathlib import Path
from gi.repository import Gio
from plaster.utils import log_event

CONFIG_DIR = Path(os.path.expanduser("~/.config/plaster"))
CACHE_DIR = Path(os.path.expanduser("~/.cache/plaster"))
CONFIG_PATH = CONFIG_DIR / "config.json"
CACHE_PATH = CACHE_DIR / "plaster.json"

# Packaged installs (deb/rpm/AUR) ship assets under /usr/share; a git
# checkout keeps them next to the source instead, so fall back to that.
SYSTEM_ASSETS_DIR = Path("/usr/share/plaster/assets")
LOCAL_ASSETS_DIR = Path(__file__).resolve().parent.parent / 'assets'

if SYSTEM_ASSETS_DIR.exists():
    ASSETS_DIR = SYSTEM_ASSETS_DIR
else:
    ASSETS_DIR = LOCAL_ASSETS_DIR

def get_current_gnome_wallpaper():
    """Read whatever wallpaper GNOME currently has set, via gsettings."""
    try:
        settings = Gio.Settings.new("org.gnome.desktop.background")
        wallpaper = settings.get_string("picture-uri")
        return wallpaper.replace("file://", "")
    except Exception as e:
        log_event(f"Could not retrieve GNOME wallpaper: {e}")
        return None

def initialize_environment():
    """Create the config/cache directories and seed config.json on first run.

    Only writes config.json if it doesn't already exist, so calling this
    repeatedly is harmless — it won't stomp on a user's settings.
    """
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    if not CONFIG_PATH.exists():
        template_path = ASSETS_DIR / "plaster.json"

        if template_path.exists():
            with open(template_path, 'r') as f:
                config = json.load(f)

            # seed with whatever's already on screen, so the first run doesn't
            # look blank before the first rotation kicks in
            current_wallpaper = get_current_gnome_wallpaper()
            if current_wallpaper:
                config['wallpaper_dir'] = current_wallpaper

            with open(CONFIG_PATH, 'w') as f:
                json.dump(config, f, indent=4)

            log_event(f"Initialized new configuration at {CONFIG_PATH}")
        else:
            log_event(f"Warning: Template not found at {template_path}")

def load_config():
    """Load config.json, initializing it first if this is a fresh install."""
    if not CONFIG_PATH.exists():
        initialize_environment()

    try:
        with open(CONFIG_PATH, 'r') as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return {}

# Runs at import time so every entry point (main window, tray, settings
# dialog) can assume the config/cache directories already exist.
initialize_environment()
