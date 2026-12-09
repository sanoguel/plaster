import os
import json
import random
import subprocess
import re
import time
import shutil
from datetime import datetime, timezone
from plaster.special_days import check_special_days
from plaster.seasons import get_astronomical_season
from plaster.daynight import get_day_night_status
from plaster.config import CONFIG_PATH, CACHE_PATH
from plaster.utils import log_event

def get_wallpaper_directory(mode="auto"):
    """Work out which wallpaper directory should be active right now.

    Auto mode walks special day, then month, then season, then the
    static/root directory, falling back to whatever GNOME already has set
    if nothing in config matches. Static mode skips straight to the
    configured static directory. Returns (directory_path, icon), where icon
    is the emoji the status window shows next to the current mode.
    """
    if not os.path.exists(CONFIG_PATH):
        return "/usr/share/backgrounds/gnome/"

    with open(CONFIG_PATH, 'r') as f:
        config = json.load(f)

    mapping = config.get("mapping", {})
    root = config.get("root_wallpaper_dir", "")

    is_static = False  # once true, we skip appending Day/Night to the path below
    target_dir = None
    modal = "🖼️"

    # special days override everything else, but only in auto mode
    if mode == "auto":
        special_wallpaper = check_special_days()
        if special_wallpaper:
            status = get_day_night_status()
            if os.path.isfile(special_wallpaper):
                return os.path.dirname(special_wallpaper), "🥳"
            elif os.path.isdir(special_wallpaper):
                special_wallpaper = os.path.join(special_wallpaper, status)
                return special_wallpaper, "🥳"

    if mode == "auto":
        month_name = datetime.now().strftime("%B")
        target_dir = mapping.get("months", {}).get(month_name)
        modal = "🗓️"
        log_event(f"Month value is: {month_name} and directory is {target_dir}")

    if not target_dir and mode == "auto":
        season_name = get_astronomical_season()
        target_dir = mapping.get("seasons", {}).get(season_name)
        # only true if the mapped folder name is literally "winter"/"spring"/etc
        # in lowercase — narrower than it looks, worth double-checking if the
        # season icon ever seems to not show up
        if target_dir in ("winter", "spring", "summer", "autumn"):
            match season_name:
                case "Winter":
                    modal = "❄️"
                case "Spring":
                    modal = "🌷"
                case "Summer":
                    modal = "🏖️"
                case "Autumn":
                    modal = "🍁"
        log_event(f"Season value is: {season_name} and directory is {target_dir} and modal is {modal}")

    if not target_dir:
        # nothing temporal matched, drop back to the static/root directory
        target_dir = mapping.get("static", config.get("static_wallpaper_dir", ""))
        is_static = True
        modal = "📁"

    if not target_dir:
        target_dir = get_system_default_wallpaper()
        modal = "G"
        return target_dir, modal

    full_path = os.path.join(root, target_dir)

    if not is_static:
        status = get_day_night_status()
        full_path = os.path.join(full_path, status)
    return full_path, modal

def apply_wallpaper(file_path):
    """Set the wallpaper via gsettings, then refresh the pywal palette and RGB lighting to match it."""
    uri = f"file://{file_path}"
    try:
        subprocess.run(["gsettings", "set", "org.gnome.desktop.background", "picture-uri", uri], check=True)
        subprocess.run(["gsettings", "set", "org.gnome.desktop.background", "picture-uri-dark", uri], check=True)
        subprocess.run(["wal", "-c"], check=True)
        subprocess.run(["wal", "-i", file_path], check=True)
        time.sleep(0.5)  # let wal finish writing colors.sh before we read it back in sync_rgb_colors
        sync_rgb_colors()
        log_event(f"Successfully set wallpaper to: {file_path}")
    except subprocess.CalledProcessError as e:
        log_event(f"Error setting wallpaper: {e}")

def resolve_and_update_cache(mode=None):
    """Pick a wallpaper, apply it, and write the resulting state to the cache.

    This is what the rotation timer and the tray's "Rotate Now" both call —
    the status window's UI is just a reflection of whatever this last wrote.
    """
    if not mode:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, 'r') as f:
                try:
                    config = json.load(f)
                    mode = config.get("mode", "auto")
                except:
                    mode = "auto"
        else:
            mode = "auto"

    config = {}
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, 'r') as f:
            try:
                config = json.load(f)
            except:
                pass

    path, modal = get_wallpaper_directory(mode=mode)
    current_time = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    status = get_day_night_status()
    if status == "Day":
        time_of_day = "🌞"
    elif status == "Night":
        time_of_day = "🌛"

    if not os.path.exists(path):
        return

    all_files = [f for f in os.listdir(path) if f.lower().endswith(('.jpg', '.png'))]
    if not all_files:
        return  # directory resolved but is empty — leave the current wallpaper alone

    selected_file = os.path.join(path, random.choice(all_files))
    apply_wallpaper(selected_file)
    log_event(f"Wallpaper rotated to: {selected_file}")

    data = {}
    if os.path.exists(CACHE_PATH):
        with open(CACHE_PATH, 'r') as f:
            try: data = json.load(f)
            except: pass

    # mirror the config values into the cache too, so the status window can
    # read everything it needs from one file
    data.update({
        "current_wallpaper": selected_file,
        "current_wallpaper_dir": path,
        "modal": modal,
        "time_of_day": time_of_day,
        "day_or_night": status,
        "season": get_astronomical_season(),
        "mode": mode,
        "change_interval_minutes": config.get("change_interval_minutes", 5),
        "root_wallpaper_dir": config.get("root_wallpaper_dir", ""),
        "static_wallpaper_dir": config.get("static_wallpaper_dir", ""),
        "location": config.get("location", {}),
        "mapping": config.get("mapping", {}),
        "openrgb_profile": "On" if is_rgb_lighting_enabled() else "Off",
        "last_updated": current_time
    })

    os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
    with open(CACHE_PATH, 'w') as f:
        json.dump(data, f, indent=4)

def is_rgb_lighting_enabled():
    """Read the RGB lighting toggle from config.json — on by default."""
    if not os.path.exists(CONFIG_PATH):
        return True
    with open(CONFIG_PATH, 'r') as f:
        try:
            config = json.load(f)
        except:
            return True
    return config.get("rgb_lighting_enabled", True)

# Colors per repeating LED pattern. Fans with 8 LEDs each show one full
# pattern per fan; a minimum of 8 colors is always sent.
RGB_PATTERN_LENGTH = 8
# Longest LED chain to cover. Colors past a device's real LED count are ignored.
RGB_MAX_LEDS = 240

def build_rgb_pattern(colors_sh, length=RGB_PATTERN_LENGTH):
    """Pick `length` distinct accent colors from a pywal colors.sh file.

    color0 is skipped: it's the wallpaper background, usually near-black,
    which looks like an unlit LED. Duplicates (pywal often repeats
    color1-6 as color9-14) are dropped. If the palette has fewer distinct
    colors than `length`, they are cycled to fill the pattern.
    """
    found = {}
    for idx, hexval in re.findall(r'color(\d+)=["\']#?([0-9a-fA-F]{6})["\']', colors_sh):
        found.setdefault(int(idx), hexval.lower())

    distinct = []
    for idx in sorted(i for i in found if i != 0):
        if found[idx] not in distinct:
            distinct.append(found[idx])

    if not distinct and 0 in found:
        distinct = [found[0]]
    if not distinct:
        return []

    length = max(length, 8)
    return [distinct[i % len(distinct)] for i in range(length)]

def get_openrgb_version(openrgb_bin):
    """Return the OpenRGB version string (e.g. '1.0'), or None if it can't be read."""
    try:
        result = subprocess.run([openrgb_bin, "--version"], capture_output=True, text=True, timeout=15)
        match = re.search(r'OpenRGB\s+([0-9][^\s,]*)', result.stdout)
        return match.group(1) if match else None
    except (subprocess.SubprocessError, OSError):
        return None

def turn_off_rgb_lighting():
    """Switch the RGB hardware off directly, independent of the wallpaper sync.

    Used when the user disables lighting from the tray — sync_rgb_colors()
    only runs as a side effect of applying a wallpaper, so without this the
    lights would just stay on their last color until the next rotation.
    """
    openrgb_bin = shutil.which("openrgb")
    if not openrgb_bin:
        log_event("OpenRGB not found on this system; nothing to turn off.")
        return
    try:
        result = subprocess.run([openrgb_bin, "--mode", "off"],
                                capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        log_event("OpenRGB timed out turning off RGB lighting")
        return
    except OSError as e:
        log_event(f"Failed to turn off RGB lighting: {e}")
        return
    output = (result.stdout + result.stderr).strip()
    if result.returncode != 0 or "Error" in output:
        log_event(f"Failed to turn off RGB lighting (exit {result.returncode}): {output}")
    else:
        log_event("RGB lighting turned off.")

def sync_rgb_colors():
    """Push an 8-color pattern from the pywal palette to OpenRGB.

    Skips quietly if OpenRGB isn't installed, or if the user has switched
    lighting off from the tray — otherwise the next rotation would turn it
    back on behind their back.
    """
    if not is_rgb_lighting_enabled():
        log_event("RGB lighting is disabled; skipping sync.")
        return
    # Resolve the binary from PATH instead of assuming /usr/bin
    openrgb_bin = shutil.which("openrgb")
    if not openrgb_bin:
        log_event("OpenRGB not found on this system; skipping RGB sync.")
        return
    colors_file = os.path.expanduser("~/.cache/wal/colors.sh")
    if not os.path.exists(colors_file):
        # can happen if this is called before wal has ever generated a
        # palette (fresh install, or resyncing before the first rotation)
        log_event("No pywal colors generated yet; nothing to sync to RGB.")
        return

    # 1. Read the file
    try:
        with open(colors_file, 'r') as f:
            content = f.read()
    except OSError as e:
        log_event(f"ERROR: Could not read {colors_file}: {e}")
        return

    # 2. Build the LED color pattern from the pywal palette
    pattern = build_rgb_pattern(content, RGB_PATTERN_LENGTH)
    if not pattern:
        log_event("ERROR: Could not locate any palette colors in ~/.cache/wal/colors.sh")
        return

    log_event(f"DEBUG: RGB pattern ({len(pattern)} colors): {','.join(pattern)}")

    # OpenRGB assigns the list LED by LED and repeats the LAST color for any
    # LEDs left over, so repeat the whole pattern to cover the longest chain.
    # Extra colors beyond the device's LED count are ignored.
    repeats = -(-RGB_MAX_LEDS // len(pattern))
    color_arg = ",".join(pattern * repeats)

    # OpenRGB 1.0 has a CLI bug where the color is written before the switch to
    # Direct mode is applied, so the color is often dropped. Fixed in 1.1.
    version = get_openrgb_version(openrgb_bin)
    log_event(f"OpenRGB binary: {openrgb_bin} (version {version or 'unknown'})")
    if version and re.match(r'^1\.0(\D|$)', version):
        log_event("WARNING: OpenRGB 1.0 can drop colors set from the command line. "
                  "Update to OpenRGB 1.1 or later.")

    # 3. Run with a timeout so a hung OpenRGB can't freeze rotation, and log its
    #    output: OpenRGB exits 0 even when a mode isn't found on a device.
    try:
        result = subprocess.run(
            [openrgb_bin, "--mode", "direct", "--color", color_arg],
            capture_output=True, text=True, timeout=60
        )
    except subprocess.TimeoutExpired:
        log_event("OpenRGB command timed out after 60 seconds")
        return
    except OSError as e:
        log_event(f"OpenRGB command could not be started: {e}")
        return

    output = (result.stdout + result.stderr).strip()
    if result.returncode != 0 or "Error" in output:
        log_event(f"OpenRGB command failed (exit {result.returncode}): {output}")
    else:
        log_event(f"OpenRGB successfully set to pattern {','.join(pattern)}")
        
def get_system_default_wallpaper():
    """Last-resort fallback: whatever GNOME already has set, or a system backgrounds directory."""
    try:
        result = subprocess.run(
            ["gsettings", "get", "org.gnome.desktop.background", "picture-uri"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True
        )
        uri = result.stdout.strip().strip("'").strip('"')
        if uri.startswith("file://"):
            file_path = uri[7:]
            if os.path.exists(file_path):
                return os.path.dirname(file_path)
    except Exception:
        pass

    for fallback in ["/usr/share/backgrounds/gnome", "/usr/share/backgrounds"]:
        if os.path.exists(fallback):
            return fallback

    return ""
