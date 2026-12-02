"""Settings, saved places and a small cache in the plugin's data folder.

Everything goes through Fenn's plugin storage (FENN_DATA_DIR, via the official
helper's atomic JSON save). Loading never trusts the files: unknown keys are
dropped and bad values fall back to defaults.

Earlier versions tracked prayers in prayer_log.json. This version neither
reads nor writes that file, so any existing records stay on disk unchanged.
"""

from times import METHODS, PRAYERS

SETTINGS = "settings"
CACHE = "cache"

ADJUST_KEYS = PRAYERS
REMIND_OPTIONS = [0, 5, 10, 15, 30]
MAX_SAVED = 8

DEFAULTS = {
    "version": 3,
    "auto": True,             # use approximate location from the internet connection
    "auto_place": None,       # last place found automatically
    "place": None,            # the manually selected place
    "places": [],             # saved places, newest first
    "method": 3,
    "school": 0,              # 0 standard (Shafi'i, Maliki, Hanbali), 1 Hanafi
    "adjust": {k: 0 for k in ADJUST_KEYS},
    "hijri_adjust": 0,
    "clock24": False,
    "names": "en",
    "show_sunrise": True,
    "seconds": True,          # live seconds in the dashboard countdown
    "alerts": True,
    "remind": 10,             # minutes before a prayer (0: off)
    "at_time": True,          # remind when a prayer time begins
    "open_on_alert": False,   # also open the notch on the plugin's page
    "taskbar": True,          # countdown widget pinned above the Windows taskbar
    "notch": True,            # next prayer ring in the top notch pill
    "notch_pulse": True,      # pulse the notch pill when a prayer time begins
}


def _num(v, lo, hi, default, cast=float):
    try:
        v = cast(v)
    except (TypeError, ValueError):
        return default
    if v != v or v < lo or v > hi:  # NaN or out of range
        return default
    return v


def clean_place(p):
    """A validated place dict, or None."""
    if not isinstance(p, dict):
        return None
    lat = _num(p.get("lat"), -90, 90, None)
    lon = _num(p.get("lon"), -180, 180, None)
    if lat is None or lon is None:
        return None
    out = {
        "name": str(p.get("name") or "Unnamed place")[:60],
        "region": str(p.get("region") or "")[:60],
        "country": str(p.get("country") or "")[:60],
        "cc": str(p.get("cc") or "")[:3],
        "lat": round(lat, 4),
        "lon": round(lon, 4),
        "tz": str(p.get("tz") or "")[:64],
    }
    off = p.get("offset")
    if isinstance(off, (int, float)) and -14 * 3600 <= off <= 14 * 3600:
        out["offset"] = int(off)
        out["offset_day"] = str(p.get("offset_day") or "")[:10]
    return out


def same_place(a, b):
    return bool(a and b and abs(a["lat"] - b["lat"]) < 0.01 and abs(a["lon"] - b["lon"]) < 0.01)


def clean_settings(raw):
    s = dict(DEFAULTS)
    s["adjust"] = dict(DEFAULTS["adjust"])
    if not isinstance(raw, dict):
        return s
    for key in ("auto", "clock24", "show_sunrise", "seconds", "alerts", "at_time", "open_on_alert", "taskbar",
                "notch", "notch_pulse"):
        if isinstance(raw.get(key), bool):
            s[key] = raw[key]
    if raw.get("method") in METHODS:
        s["method"] = raw["method"]
    s["school"] = 1 if raw.get("school") == 1 else 0
    s["names"] = "ar" if raw.get("names") == "ar" else "en"
    if raw.get("remind") in REMIND_OPTIONS:
        s["remind"] = raw["remind"]
    s["hijri_adjust"] = int(_num(raw.get("hijri_adjust"), -2, 2, 0, int))
    adj = raw.get("adjust") if isinstance(raw.get("adjust"), dict) else {}
    for k in ADJUST_KEYS:
        s["adjust"][k] = int(_num(adj.get(k), -30, 30, 0, int))
    s["auto_place"] = clean_place(raw.get("auto_place"))
    s["place"] = clean_place(raw.get("place"))
    places = []
    for p in raw.get("places") or []:
        p = clean_place(p)
        if p and not any(same_place(p, q) for q in places):
            places.append(p)
    s["places"] = places[:MAX_SAVED]
    return s


OLD_DATA_DIR = "prayer"   # the plugin's id (and data folder) up to 3.2.0


def migrate_old_data(data_dir):
    """Copies settings and saved places from the old plugin id's data folder.

    Fenn keeps each plugin's data in plugin-data/<id>. The id changed from
    "prayer" to "prayer-enhanced", so on the first run under the new id the
    old files are copied over (never moved or changed) so nothing is lost.
    Returns True when files were copied.
    """
    import os
    import shutil
    old = os.path.join(os.path.dirname(os.path.normpath(data_dir)), OLD_DATA_DIR)
    if os.path.normcase(os.path.abspath(old)) == os.path.normcase(os.path.abspath(data_dir)):
        return False
    if os.path.exists(os.path.join(data_dir, SETTINGS + ".json")):
        return False
    if not os.path.isfile(os.path.join(old, SETTINGS + ".json")):
        return False
    copied = False
    for name in (SETTINGS, CACHE):
        src = os.path.join(old, name + ".json")
        if os.path.isfile(src):
            try:
                shutil.copy2(src, os.path.join(data_dir, name + ".json"))
                copied = True
            except OSError:
                pass
    return copied


class Store:
    def __init__(self, app):
        self.app = app
        self.data_dir = app.data_dir
        if migrate_old_data(self.data_dir):
            app.log("settings carried over from the previous plugin id", "info")
        self.settings = clean_settings(app.load(SETTINGS, {}))
        cache = app.load(CACHE, {})
        self.cache = cache if isinstance(cache, dict) else {}

    def save_settings(self):
        self._safe_save(SETTINGS, self.settings)

    def save_cache(self):
        self._safe_save(CACHE, self.cache)

    def _safe_save(self, name, value):
        try:
            self.app.save(name, value)
        except OSError as exc:
            self.app.log(f"could not save {name}: {exc}", "error")

    # Places

    def remember_place(self, place):
        places = [p for p in self.settings["places"] if not same_place(p, place)]
        places.insert(0, place)
        self.settings["places"] = places[:MAX_SAVED]

    def forget_place(self, index):
        places = self.settings["places"]
        if 0 <= index < len(places):
            gone = places.pop(index)
            if same_place(gone, self.settings.get("place")) and not self.settings["auto"]:
                self.settings["place"] = places[0] if places else None
                if not places:
                    self.settings["auto"] = True
            return gone
        return None
