"""Prayer-time astronomy, Hijri dates and time formatting.

Times are calculated locally (the PrayTimes algorithm used by most prayer-time
services, Aladhan included), so the plugin works offline and a method change
never needs the network. Every datetime here is a naive wall-clock time in the
*prayer place's* time zone; callers pass `now` in that same zone.
"""

import math
from datetime import date, datetime, timedelta

PRAYERS = ("Fajr", "Dhuhr", "Asr", "Maghrib", "Isha")

NAMES_AR = {
    "Fajr": "الفجر", "Sunrise": "الشروق", "Dhuhr": "الظهر", "Asr": "العصر",
    "Maghrib": "المغرب", "Isha": "العشاء", "Jumuah": "الجمعة",
}

# id: (label, fajr angle, isha angle or minutes after maghrib, isha is minutes)
# Ids follow Aladhan's method numbers so saved settings stay meaningful.
METHODS = {
    3: ("Muslim World League", 18.0, 17.0, False),
    2: ("ISNA (North America)", 15.0, 15.0, False),
    5: ("Egyptian General Authority", 19.5, 17.5, False),
    4: ("Umm Al-Qura, Makkah", 18.5, 90.0, True),
    1: ("University of Islamic Sciences, Karachi", 18.0, 18.0, False),
    13: ("Diyanet, Türkiye", 18.0, 17.0, False),
    8: ("Gulf Region", 19.5, 90.0, True),
    9: ("Kuwait", 18.0, 17.5, False),
    10: ("Qatar", 18.0, 90.0, True),
    11: ("Majlis Ugama Islam Singapura", 20.0, 18.0, False),
    17: ("JAKIM, Malaysia", 20.0, 18.0, False),
    20: ("KEMENAG, Indonesia", 20.0, 18.0, False),
    12: ("UOIF, France", 12.0, 12.0, False),
    14: ("Spiritual Administration, Russia", 16.0, 15.0, False),
    16: ("Dubai", 18.2, 18.2, False),
    18: ("Tunisia", 18.0, 18.0, False),
    19: ("Algeria", 18.0, 17.0, False),
    21: ("Morocco", 19.0, 17.0, False),
    23: ("Jordan", 18.0, 18.0, False),
}
METHOD_ORDER = [3, 2, 5, 4, 1, 13, 8, 9, 10, 11, 17, 20, 12, 14, 16, 18, 19, 21, 23]

HIJRI_MONTHS = ("Muharram", "Safar", "Rabi' al-Awwal", "Rabi' al-Thani", "Jumada al-Ula",
                "Jumada al-Akhirah", "Rajab", "Sha'ban", "Ramadan", "Shawwal",
                "Dhu al-Qi'dah", "Dhu al-Hijjah")
HIJRI_MONTHS_AR = ("محرم", "صفر", "ربيع الأول", "ربيع الآخر", "جمادى الأولى", "جمادى الآخرة",
                   "رجب", "شعبان", "رمضان", "شوال", "ذو القعدة", "ذو الحجة")
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December")
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


# Astronomy -----------------------------------------------------------------

def _dsin(d): return math.sin(math.radians(d))
def _dcos(d): return math.cos(math.radians(d))
def _dtan(d): return math.tan(math.radians(d))
def _darcsin(x): return math.degrees(math.asin(x))
def _darccos(x): return math.degrees(math.acos(x))
def _darctan2(y, x): return math.degrees(math.atan2(y, x))
def _darccot(x): return math.degrees(math.atan(1.0 / x))
def _fix(a, b): a = a - b * math.floor(a / b); return a + b if a < 0 else a
def _fixangle(a): return _fix(a, 360.0)
def _fixhour(h): return _fix(h, 24.0)


def _julian(year, month, day):
    if month <= 2:
        year -= 1
        month += 12
    a = math.floor(year / 100)
    b = 2 - a + math.floor(a / 4)
    return math.floor(365.25 * (year + 4716)) + math.floor(30.6001 * (month + 1)) + day + b - 1524.5


def _sun(jd):
    """(declination, equation of time) for a Julian date."""
    d = jd - 2451545.0
    g = _fixangle(357.529 + 0.98560028 * d)
    q = _fixangle(280.459 + 0.98564736 * d)
    l = _fixangle(q + 1.915 * _dsin(g) + 0.020 * _dsin(2 * g))
    e = 23.439 - 0.00000036 * d
    ra = _darctan2(_dcos(e) * _dsin(l), _dcos(l)) / 15.0
    eqt = q / 15.0 - _fixhour(ra)
    decl = _darcsin(_dsin(e) * _dsin(l))
    return decl, eqt


class _Calc:
    def __init__(self, lat, lon, jd):
        self.lat, self.lon, self.jd = lat, lon, jd

    def mid_day(self, t):
        return _fixhour(12 - _sun(self.jd + t)[1])

    def angle_time(self, angle, t, ccw=False):
        decl = _sun(self.jd + t)[0]
        noon = self.mid_day(t)
        x = (-_dsin(angle) - _dsin(decl) * _dsin(self.lat)) / (_dcos(decl) * _dcos(self.lat))
        if x < -1 or x > 1:
            return float("nan")  # the sun never reaches this angle today (high latitude)
        tt = _darccos(x) / 15.0
        return noon + (-tt if ccw else tt)

    def asr_time(self, factor, t):
        decl = _sun(self.jd + t)[0]
        angle = -_darccot(factor + _dtan(abs(self.lat - decl)))
        return self.angle_time(angle, t)


def calculate(day, lat, lon, utc_offset_hours, method=3, school=0, adjustments=None):
    """Prayer datetimes for `day` at (lat, lon) in a zone `utc_offset_hours` from UTC.

    Returns {"Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha"} -> datetime
    (minute precision). `adjustments` maps prayer -> minutes to add.
    """
    _label, fajr_angle, isha_val, isha_minutes = METHODS.get(method, METHODS[3])
    jd = _julian(day.year, day.month, day.day) - lon / (15.0 * 24.0)
    c = _Calc(lat, lon, jd)
    rise_angle = 0.833
    factor = 2 if school == 1 else 1

    # One refinement pass from the usual first guesses, as PrayTimes does.
    guess = {"Fajr": 5, "Sunrise": 6, "Dhuhr": 12, "Asr": 13, "Maghrib": 18, "Isha": 18}
    p = {k: v / 24.0 for k, v in guess.items()}
    t = {
        "Fajr": c.angle_time(fajr_angle, p["Fajr"], ccw=True),
        "Sunrise": c.angle_time(rise_angle, p["Sunrise"], ccw=True),
        "Dhuhr": c.mid_day(p["Dhuhr"]),
        "Asr": c.asr_time(factor, p["Asr"]),
        "Maghrib": c.angle_time(rise_angle, p["Maghrib"]),
        "Isha": float("nan") if isha_minutes else c.angle_time(isha_val, p["Isha"]),
    }
    for k in t:
        t[k] += utc_offset_hours - lon / 15.0

    # High latitudes: angle-based rule caps Fajr/Isha at a portion of the night.
    night = _fixhour(t["Sunrise"] - t["Maghrib"]) if not (math.isnan(t["Sunrise"]) or math.isnan(t["Maghrib"])) else None
    if night:
        fajr_cap = fajr_angle / 60.0 * night
        if math.isnan(t["Fajr"]) or _fixhour(t["Sunrise"] - t["Fajr"]) > fajr_cap:
            t["Fajr"] = t["Sunrise"] - fajr_cap
        if not isha_minutes:
            isha_cap = isha_val / 60.0 * night
            if math.isnan(t["Isha"]) or _fixhour(t["Isha"] - t["Maghrib"]) > isha_cap:
                t["Isha"] = t["Maghrib"] + isha_cap
    if isha_minutes and not math.isnan(t["Maghrib"]):
        t["Isha"] = t["Maghrib"] + isha_val / 60.0

    adjustments = adjustments or {}
    base = datetime(day.year, day.month, day.day)
    out = {}
    for name in ("Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha"):
        h = t[name]
        if h is None or math.isnan(h):
            continue
        minutes = math.floor(h * 60 + 0.5)  # round to the nearest minute
        dt = base + timedelta(minutes=minutes + int(adjustments.get(name, 0) or 0))
        out[name] = dt
    # Keep the day's order sane even with large adjustments.
    if "Isha" in out and "Maghrib" in out and out["Isha"] < out["Maghrib"]:
        out["Isha"] += timedelta(days=1)
    return out


# Schedule logic --------------------------------------------------------------

def next_prayer(now, today, tomorrow, yesterday=None):
    """The next of the five prayers after `now`: {"name", "dt", "start"} or None.

    "start" is when the interval leading to it began (the previous prayer, or
    yesterday's Isha before Fajr), so the caller can show progress.
    """
    prev = None
    for name in PRAYERS:
        dt = today.get(name)
        if dt is None:
            continue
        if dt > now:
            if prev is None:
                prev = (yesterday or {}).get("Isha") or (dt - timedelta(hours=8))
            return {"name": name, "dt": dt, "start": prev}
        prev = dt
    if "Fajr" in tomorrow:
        start = prev or (tomorrow["Fajr"] - timedelta(hours=8))
        return {"name": "Fajr", "dt": tomorrow["Fajr"], "start": start}
    return None


def current_prayer(now, today):
    """The obligatory prayer whose time is running (Fajr ends at sunrise)."""
    current = None
    for name in PRAYERS:
        dt = today.get(name)
        if dt and dt <= now:
            current = name
    if current == "Fajr" and today.get("Sunrise") and now >= today["Sunrise"]:
        return None
    return current


def progress(now, nxt):
    """0..1 through the wait for the next prayer."""
    if not nxt:
        return 0.0
    total = (nxt["dt"] - nxt["start"]).total_seconds()
    if total <= 0:
        return 0.0
    return max(0.0, min(1.0, (now - nxt["start"]).total_seconds() / total))


# Hijri ----------------------------------------------------------------------

def hijri_tabular(day):
    """Civil (tabular) Hijri date for a Gregorian date: (year, month, day).

    Used when the online Umm al-Qura date is unavailable; it can differ from the
    observed calendar by a day, which the Hijri adjustment setting corrects.
    """
    jd = day.toordinal() + 1721425  # JDN at noon
    l = jd - 1948440 + 10632
    n = (l - 1) // 10631
    l = l - 10631 * n + 354
    j = ((10985 - l) // 5316) * ((50 * l) // 17719) + (l // 5670) * ((43 * l) // 15238)
    l = l - ((30 - j) // 15) * ((17719 * j) // 50) - (j // 16) * ((15238 * j) // 43) + 29
    m = (24 * l) // 709
    d = l - (709 * m) // 24
    y = 30 * n + j - 30
    return y, m, d


def hijri_text(ymd, lang="en"):
    y, m, d = ymd
    if not (1 <= m <= 12):
        return ""
    months = HIJRI_MONTHS_AR if lang == "ar" else HIJRI_MONTHS
    return f"{d} {months[m - 1]} {y} AH" if lang != "ar" else f"{d} {months[m - 1]} {y} هـ"


# Formatting -----------------------------------------------------------------

def display_name(name, lang="en", day=None):
    """Prayer name for display; Dhuhr is Jumu'ah on Fridays."""
    key = "Jumuah" if name == "Dhuhr" and day is not None and day.weekday() == 4 else name
    if lang == "ar":
        return NAMES_AR.get(key, name)
    return "Jumu'ah" if key == "Jumuah" else name


def clock(dt, clock24=True):
    if dt is None:
        return "--:--"
    if clock24:
        return f"{dt.hour:02d}:{dt.minute:02d}"
    h = dt.hour % 12 or 12
    return f"{h}:{dt.minute:02d} {'AM' if dt.hour < 12 else 'PM'}"


def countdown(until, now, seconds=True):
    """'1h 05m 09s', '12m 30s', '45s' (or minute precision without seconds)."""
    secs = max(0, int((until - now).total_seconds()))
    h, rem = divmod(secs, 3600)
    m, s = divmod(rem, 60)
    if not seconds:
        if h:
            return f"{h}h {m:02d}m"
        return f"{m}m" if m else "<1m"
    if h:
        return f"{h}h {m:02d}m {s:02d}s"
    if m:
        return f"{m}m {s:02d}s"
    return f"{s}s"


def gregorian_text(day):
    return f"{WEEKDAYS[day.weekday()]}, {day.day} {MONTHS[day.month - 1]} {day.year}"


def parse_day(text):
    try:
        return date.fromisoformat(str(text))
    except (TypeError, ValueError):
        return None
