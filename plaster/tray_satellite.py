"""
Runs as its own process, spawned by main.py, so the tray icon keeps working
even while the main window is hidden or closed. Talks to the main process
over a plain TCP socket on localhost (see main.py's listen_for_tray) rather
than D-Bus — simpler for something that only sends a handful of one-word
commands (SHOW_WINDOW, ROTATE_NOW, TOGGLE_RGB, QUIT_APP).
"""
import pystray
from PIL import Image
import socket
import os
import shutil
import dbus
import time
from plaster.config import ASSETS_DIR, load_config
from dbus.mainloop.glib import DBusGMainLoop
from plaster.utils import log_event

# Cached locally so the checkbox can flip the instant you click it, rather
# than waiting on a round trip to the main process and back. main.py is the
# one that actually owns and persists this value; if it ever disagrees with
# us (main process not running, write failed) this just falls back into sync
# next time the tray restarts.
_rgb_state = {"enabled": True}

def get_thumbnail(file_path):
    """Load and resize the tray icon, falling back to a solid square if the file's missing or broken."""
    try:
        img = Image.open(file_path)
        img = img.resize((64, 64), Image.Resampling.LANCZOS)
        return img
    except Exception as e:
        log_event(f"Error loading thumbnail for {file_path}: {e}")
        return Image.new('RGB', (64, 64), color=(73, 109, 137))

def send_command(command):
    """Fire a command at the main process's listener and don't wait around for a reply."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.connect(('localhost', 65432))
            s.sendall(command.encode())
    except:
        pass

def handle_sleep_signal(active):
    # logind's PrepareForSleep fires twice: active=True right before suspend,
    # active=False right after resume. We only care about the second one.
    if not active:
        log_event("System resumed from sleep! Triggering wallpaper/RGB rotation...")
        time.sleep(5)  # give networking a moment to reconnect before we hit the sunrise/sunset API
        send_command('ROTATE_NOW')

def setup_sleep_listener():
    """Watch systemd-logind over the system bus so we can rotate right after resume."""
    DBusGMainLoop(set_as_default=True)
    bus = dbus.SystemBus()

    bus.add_signal_receiver(
        handle_sleep_signal,
        signal_name='PrepareForSleep',
        dbus_interface='org.freedesktop.login1.Manager',
        bus_name='org.freedesktop.login1'
    )

def run_tray():
    image = get_thumbnail(os.path.join(ASSETS_DIR, 'plaster.png'))

    try:
        _rgb_state["enabled"] = load_config().get("rgb_lighting_enabled", True)
    except Exception as e:
        log_event(f"Could not read RGB state on tray startup, defaulting to on: {e}")

    def on_show(icon, item):
        send_command('SHOW_WINDOW')

    def on_rotate(icon, item):
        send_command('ROTATE_NOW')

    def on_toggle_rgb(icon, item):
        _rgb_state["enabled"] = not _rgb_state["enabled"]
        send_command('TOGGLE_RGB')
        icon.update_menu()

    def on_quit(icon, item):
        send_command('QUIT_APP')
        icon.stop()

    menu_items = [
        pystray.MenuItem("Show Plaster", on_show),
        pystray.MenuItem("Rotate Wallpaper", on_rotate),
    ]

    # only worth offering if there's actual hardware for it to control
    if shutil.which("openrgb"):
        menu_items.append(
            pystray.MenuItem("RGB Lighting", on_toggle_rgb, checked=lambda item: _rgb_state["enabled"])
        )

    menu_items.append(pystray.Menu.SEPARATOR)
    menu_items.append(pystray.MenuItem("Quit", on_quit))

    menu = pystray.Menu(*menu_items)

    try:
        setup_sleep_listener()
    except Exception as e:
        # not every environment has a system bus available (containers, some
        # minimal setups) — the tray still works fine without resume detection
        log_event(f"Warning: Could not setup sleep listener: {e}")

    icon = pystray.Icon("Plaster", image, "Plaster", menu)
    icon.run()

if __name__ == "__main__":
    run_tray()
