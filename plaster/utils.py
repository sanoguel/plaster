# utils.py
import json
import shutil
import threading
from pathlib import Path
import os
import getpass
from datetime import datetime
import urllib.request
import urllib.error
from packaging.version import Version
from gi.repository import GLib

LOG_DIR = os.path.expanduser("~/.local/state/plaster")
LOG_FILE = os.path.join(LOG_DIR, "plaster.log")

UPDATE_CACHE_DIR = os.path.expanduser("~/.cache/plaster")
UPDATE_CACHE_FILE = os.path.join(UPDATE_CACHE_DIR, "update_status.json")

CURRENT_VERSION = "0.1.0-beta2"
GITHUB_REPO = "sanoguel/plaster"

def log_event(message):
    """Global logging utility[cite: 3]."""
    os.makedirs(LOG_DIR, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    user = getpass.getuser()
    with open(LOG_FILE, "a") as f:
        f.write(f"{timestamp},{user},{message}\n")

def _read_cache():
    if os.path.exists(UPDATE_CACHE_FILE):
        try:
            with open(UPDATE_CACHE_FILE, "r") as f:
                return json.load(f)
        except json.JSONDecodeError:
            pass
    return {"update_available": False, "latest_version": "", "release_url": ""}

def _write_cache(data):
    os.makedirs(UPDATE_CACHE_DIR, exist_ok=True)
    with open(UPDATE_CACHE_FILE, "w") as f:
        json.dump(data, f, indent=2)

def check_for_updates():
    """Queries GitHub API for the latest release, compares versions,
    writes status to cache, and logs the result."""
    api_url = f"https://api.github.com/repos/{GITHUB_REPO}/releases"

    try:
        req = urllib.request.Request(
            api_url,
            headers={"User-Agent": "Plaster-Update-Checker"}
        )
        with urllib.request.urlopen(req, timeout=5) as response:
            releases = json.loads(response.read().decode())
            if not releases:
                return False
            latest_release = releases[0]
            latest_tag = latest_release.get("tag_name", "").lstrip("v")
            release_url = latest_release.get("html_url", "")

            if not latest_tag:
                return False

            update_available = Version(latest_tag) > Version(CURRENT_VERSION)

            cache_data = {
                "update_available": update_available,
                "latest_version": latest_tag,
                "release_url": release_url
            }

            _write_cache(cache_data)

            # Log the explicit check results
            if update_available:
                log_event(f"Update available (v{latest_tag})")
            else:
                log_event("Plaster is up to date")

            return update_available

    except (urllib.error.URLError, json.JSONDecodeError, TimeoutError, ValueError):
        log_event("Failed to check for updates (network or parsing error)")
        return _read_cache().get("update_available", False)

def check_for_updates_in_background(on_complete_callback=None):
    """Spawns a daemon thread to check for updates on startup
    without blocking the GTK event loop[cite: 3]."""
    def worker():
        update_found = check_for_updates()
        if on_complete_callback:
            # Safely pass result back to main GTK thread
            GLib.idle_add(on_complete_callback, update_found)

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
