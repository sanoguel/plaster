# utils.py
import json
import threading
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

CURRENT_VERSION = "0.1.0-beta3"  # bump this alongside pyproject.toml on release
GITHUB_REPO = "sanoguel/plaster"

def log_event(message):
    """Append a timestamped line to plaster.log. Shared by every module."""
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
    """Compare CURRENT_VERSION against the newest GitHub release tag.

    Writes the result to the update cache either way, so the UI has
    something to show even when this particular check fails.
    """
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

            if update_available:
                log_event(f"Update available (v{latest_tag})")
            else:
                log_event("Plaster is up to date")

            return update_available

    except (urllib.error.URLError, json.JSONDecodeError, TimeoutError, ValueError):
        # offline, rate-limited, or GitHub hiccuped — fall back to whatever
        # we last knew instead of surfacing an error to the user
        log_event("Failed to check for updates (network or parsing error)")
        return _read_cache().get("update_available", False)

def check_for_updates_in_background(on_complete_callback=None):
    """Run check_for_updates() on a worker thread and hand the result back
    to the caller via GLib.idle_add, so GTK widgets stay safe to touch."""
    def worker():
        update_found = check_for_updates()
        if on_complete_callback:
            GLib.idle_add(on_complete_callback, update_found)

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
