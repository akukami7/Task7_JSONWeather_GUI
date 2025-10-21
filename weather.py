
from typing import Optional, Dict, Any, Tuple
import requests, math
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

UA = "task7-weather-cli/1.0 (+edu)"

def make_session(timeout: int = 15) -> requests.Session:
    s = requests.Session()
    retries = Retry(total=3, backoff_factor=0.5, status_forcelist=[429,500,502,503,504])
    s.mount("https://", HTTPAdapter(max_retries=retries))
    s.headers.update({"User-Agent": UA})
    s.request = _with_timeout(s.request, timeout)  # inject default timeout
    return s

def _with_timeout(request_func, timeout):
    def wrapped(method, url, **kwargs):
        kwargs.setdefault("timeout", timeout)
        return request_func(method, url, **kwargs)
    return wrapped

def geocode_city(session: requests.Session, city: str, lang: str="ru") -> Tuple[float,float,Dict[str,Any]]:
    # 1) Open-Meteo geocoding (no key)
    try:
        r = session.get("https://geocoding-api.open-meteo.com/v1/search",
                        params={"name": city, "count": 1, "language": lang, "format": "json"})
        r.raise_for_status()
        j = r.json()
        if j.get("results"):
            res = j["results"][0]
            lat, lon = float(res["latitude"]), float(res["longitude"])
            meta = {"name": res.get("name"), "country": res.get("country"), "admin1": res.get("admin1")}
            return lat, lon, meta
    except Exception:
        pass
    # 2) Fallback Nominatim
    r = session.get("https://nominatim.openstreetmap.org/search",
                    params={"q": city, "format": "json", "limit": 1},
                    headers={"User-Agent": UA})
    r.raise_for_status()
    data = r.json()
    if not data:
        raise ValueError("Город не найден")
    return float(data[0]["lat"]), float(data[0]["lon"]), {"name": city}

def fetch_weather(session: requests.Session, lat: float, lon: float, days: int=7, lang: str="ru",
                  units: str="c", wind_unit: str="kmh", hourly: bool=False, timezone: str="auto") -> Dict[str,Any]:
    params = {
        "latitude": lat,
        "longitude": lon,
        "current_weather": "true",
        "daily": "weathercode,temperature_2m_max,temperature_2m_min,precipitation_sum,sunrise,sunset",
        "timezone": timezone,
        "temperature_unit": "celsius" if units.lower()=="c" else "fahrenheit",
        "windspeed_unit": "kmh" if wind_unit=="kmh" else "ms",
        "language": lang,
    }
    if hourly:
        params["hourly"] = "temperature_2m,relative_humidity_2m,precipitation,weathercode,windspeed_10m"
    # open-meteo caps forecast horizon; "forecast_days" accepted for some endpoints
    params["forecast_days"] = max(1, min(16, int(days)))
    r = session.get("https://api.open-meteo.com/v1/forecast", params=params)
    r.raise_for_status()
    return r.json()

def code_to_emoji(code: int) -> str:
    # Minimal mapping
    mapping = {
        0:"☀️", 1:"🌤️", 2:"⛅", 3:"☁️", 45:"🌫️", 48:"🌫️",
        51:"🌦️",53:"🌦️",55:"🌧️",56:"🌧️",57:"🌧️",
        61:"🌧️",63:"🌧️",65:"🌧️",66:"🌧️",67:"🌧️",
        71:"🌨️",73:"🌨️",75:"❄️",77:"❄️",
        80:"🌦️",81:"🌧️",82:"⛈️",85:"🌨️",86:"❄️",
        95:"⛈️",96:"⛈️",99:"⛈️"
    }
    return mapping.get(int(code), "🌡️")
