# Not wired into the app yet — this is a starting point for pulling location
# straight from GNOME's own location service (GWeather) instead of relying on
# the external sunrisesunset.io lookup that daynight.py uses today. Nothing
# imports this module, so it has no effect on the running app as it stands.
import gi
gi.require_version('GWeather', '4.0')
from gi.repository import GWeather

info = GWeather.Info.new()
location = info.get_location()

if location:
    print(f"Detected Location: {location.get_name()}")
    sunrise, sunset = location.get_sun_times()
    print(f"Sunrise: {sunrise.format('%H:%M:%S')}")
    print(f"Sunset: {sunset.format('%H:%M:%S')}")
else:
    print("No location configured in GNOME settings.")
