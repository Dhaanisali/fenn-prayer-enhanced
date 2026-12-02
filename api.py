"""Network services. Standard library only; every call has a timeout and raises
ApiError with a message that can be shown to the user.

- City search:        Open-Meteo geocoding (no key)
- Approximate place:  GeoJS IP geolocation (no key)
- UTC offset:         Open-Meteo forecast metadata (Fenn's Python has no time
                      zone database, so offsets come from here)
- Hijri date:         Aladhan Gregorian -> Hijri (Umm al-Qura); optional
"""

import json
import socket
import urllib.error
import urllib.parse
import urllib.request

USER_AGENT = "Fenn-Prayer-Companion/3.2"
TIMEOUT = 10


class ApiError(Exception):
    pass


def _get_json(url, timeout=TIMEOUT):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise ApiError(f"The service answered with an error ({exc.code}). Try again later.") from exc
    except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, OSError) as exc:
        raise ApiError("No internet connection, or the service is unreachable.") from exc
    except ValueError as exc:
        raise ApiError("The service sent an unexpected response.") from exc


def search_places(query, limit=8):
    query = (query or "").strip()
    if len(query) < 2:
        return []
    url = "https://geocoding-api.open-meteo.com/v1/search?" + urllib.parse.urlencode(
        {"name": query, "count": limit, "language": "en", "format": "json"})
    payload = _get_json(url)
    out = []
    for x in payload.get("results") or []:
        try:
            out.append({
                "name": x.get("name") or "",
                "region": x.get("admin1") or "",
                "country": x.get("country") or "",
                "cc": x.get("country_code") or "",
                "lat": float(x["latitude"]),
                "lon": float(x["longitude"]),
                "tz": x.get("timezone") or "",
            })
        except (KeyError, TypeError, ValueError):
            continue
    return out


def place_from_ip():
    payload = _get_json("https://get.geojs.io/v1/ip/geo.json")
    try:
        lat, lon = float(payload.get("latitude")), float(payload.get("longitude"))
    except (TypeError, ValueError):
        raise ApiError("Automatic location is unavailable. Search for your city instead.")
    return {
        "name": payload.get("city") or payload.get("region") or "Approximate location",
        "region": payload.get("region") or "",
        "country": payload.get("country") or "",
        "cc": payload.get("country_code") or "",
        "lat": lat,
        "lon": lon,
        "tz": payload.get("timezone") or "",
    }


def utc_offset(lat, lon):
    """Current UTC offset in seconds at a coordinate (includes daylight saving)."""
    url = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(
        {"latitude": round(lat, 4), "longitude": round(lon, 4), "timezone": "auto",
         "forecast_days": 1, "current": "is_day"})
    payload = _get_json(url)
    off = payload.get("utc_offset_seconds")
    if not isinstance(off, (int, float)):
        raise ApiError("Could not determine the city's time zone.")
    return int(off)


def hijri(day):
    """(year, month, day) of the Umm al-Qura Hijri date for a Gregorian date."""
    payload = _get_json("https://api.aladhan.com/v1/gToH/" + day.strftime("%d-%m-%Y"))
    try:
        h = payload["data"]["hijri"]
        return int(h["year"]), int(h["month"]["number"]), int(h["day"])
    except (KeyError, TypeError, ValueError):
        raise ApiError("Hijri date unavailable.")


def place_line(place):
    if not place:
        return "No city selected"
    bits = [place.get("name"), place.get("region"), place.get("country")]
    return ", ".join(dict.fromkeys(b for b in bits if b))
