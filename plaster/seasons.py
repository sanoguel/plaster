from datetime import datetime

def get_astronomical_season():
    """Return the current Northern Hemisphere season.

    Uses the usual equinox/solstice dates rather than a lookup table.
    Southern Hemisphere users will get the opposite season — swap the
    return values here if that's ever worth supporting properly.
    """
    now = datetime.now()
    md = now.month * 100 + now.day  # e.g. July 14th becomes 714, easy to range-check

    if 321 <= md <= 620:
        return "Spring"
    elif 621 <= md <= 922:
        return "Summer"
    elif 923 <= md <= 1220:
        return "Autumn"
    else:
        return "Winter"
