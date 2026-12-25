import csv
import json
import math
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import StringIO
from zoneinfo import ZoneInfo

import requests

MACAU_TZ = ZoneInfo("Asia/Macau")
SMG_XML_URL = "https://xml.smg.gov.mo/c_actualweather.xml"
HENGQIN_JSON_URL = "https://cdn.dsmg.gov.mo/uploads/weather/zh-MO/hengqinActualWeather.json"
ZHUHAI_AWS_URL = "https://weather.zhuhai.gov.cn/aws/real-time"
HKO_TEMP_CSV_URL = "https://data.weather.gov.hk/weatherAPI/hko_data/regional-weather/latest_1min_temperature.csv"
HKO_WIND_CSV_URL = "https://data.weather.gov.hk/weatherAPI/hko_data/regional-weather/latest_10min_wind.csv"
HKO_WIND_UNIT_IS_MS = False

# ==========================================================
# 香港 1 分鐘氣溫站座標（與 HKO 氣溫 CSV 行序對應）
# ==========================================================
HK_TEMP_LAT = [
    22.309, 22.201, 22.263, 22.2705, 22.302, 22.278, 22.3047, 22.3703,
    22.3119, 22.335, 22.3186, 22.4689, 22.2586, 22.4028, 22.2911, 22.3756,
    22.4025, 22.3358, 22.2817, 22.4361, 22.5019, 22.2142, 22.5286, 22.4835,
    22.4753, 22.4106, 22.4483, 22.3578, 22.2642, 22.3158, 22.3442, 22.3836,
    22.3756, 22.3858, 22.1822, 22.4667, 22.2478, 22.3394, 22.4408,
]
HK_TEMP_LON = [
    113.922, 114.0267, 114.2998, 114.1836, 114.1743, 114.162, 114.2172,
    114.3125, 114.1728, 114.1847, 114.2247, 113.9836, 113.9128, 114.3231,
    114.0433, 114.2744, 114.21, 114.1369, 114.2361, 114.0847, 114.1111,
    114.2186, 114.1567, 114.1174, 114.2375, 114.1244, 114.1772, 114.2178,
    114.155, 114.2556, 114.11, 114.1078, 114.1267, 113.9642, 114.3033,
    114.0089, 114.1736, 114.2053, 114.0183,
]

# ==========================================================
# 香港 10 分鐘風速站座標
# ==========================================================
HK_WIND_STATION_COORDS = {
    "Central Pier": (22.2889, 114.1558),
    "Chek Lap Kok": (22.309, 113.922),
    "Cheung Chau": (22.2011, 114.0267),
    "Cheung Chau Beach": (22.2108, 114.0292),
    "Green Island": (22.285, 114.1128),
    "Hong Kong Observatory": (22.3019, 114.1742),
    "Kai Tak": (22.3097, 114.2133),
    "King's Park": (22.3119, 114.1728),
    "Lamma Island": (22.2261, 114.1086),
    "Lau Fau Shan": (22.4689, 113.9836),
    "Lung Kwu Tan": (22.2586, 113.9128),
    "Ngong Ping": (22.2542, 113.9833),
    "Peng Chau": (22.285, 114.0433),
    "Sai Kung": (22.3756, 114.2744),
    "Sha Chau": (22.3458, 113.8911),
    "Sha Tin": (22.4025, 114.21),
    "Sham Shui Po": (22.33, 114.162),
    "Shek Kong": (22.4361, 114.0847),
    "Star Ferry": (22.2944, 114.1686),
    "Ta Kwu Ling": (22.5286, 114.1567),
    "Tai Mei Tuk": (22.4753, 114.2375),
    "Tai Po": (22.4397, 114.1839),
    "Tap Mun": (22.4714, 114.3606),
    "Tseung Kwan O": (22.3158, 114.2556),
    "Tsing Yi": (22.3467, 114.0864),
    "Tuen Mun": (22.3906, 113.9767),
    "Waglan Island": (22.1822, 114.3033),
    "Wetland Park": (22.4667, 114.0089),
    "Wong Chuk Hang": (22.2478, 114.1736),
}

HK_WIND_FALLBACK_LAT = [
    22.2889, 22.309, 22.2011, 22.2108, 22.285, 22.2142, 22.3097, 22.3119,
    22.2261, 22.4689, 22.2586, 22.2944, 22.2911, 22.3756, 22.3458, 22.4025,
    22.4361, 22.1975, 22.2931, 22.5286, 22.4753, 22.4397, 22.4714, 22.3578,
    22.3158, 22.3467, 22.3906, 22.1822, 22.4667, 22.2478,
]
HK_WIND_FALLBACK_LON = [
    114.1558, 113.922, 114.0267, 114.0292, 114.1128, 114.2186, 114.2133,
    114.1728, 114.1086, 113.9836, 113.9128, 114.1997, 114.0433, 114.2744,
    113.8911, 114.21, 114.0847, 114.2119, 114.1686, 114.1567, 114.2375,
    114.1839, 114.3606, 114.2178, 114.2556, 114.0864, 113.9767, 114.3033,
    114.0089, 114.1736,
]

MACAU_COORDS = {
    "紀念孫中山公園": (22.216088, 113.544967),
    "黑沙環": (22.207104, 113.560261),
    "大炮臺": (22.196739, 113.542226),
    "外港碼頭": (22.196783, 113.558233),
    "媽閣": (22.185970, 113.530564),
    "大潭山": (22.158936, 113.568968),
    "東亞運大馬路": (22.155145, 113.542488),
    "澳門大學": (22.131157, 113.546909),
    "九澳": (22.134651, 113.580201),
    "路環": (22.117241, 113.551101),
    "友誼大橋北": (22.190346, 113.563335),
    "友誼大橋南": (22.180513, 113.563346),
    "澳門大橋北": (22.188002, 113.573184),
    "澳門大橋南": (22.173380, 113.573100),
    "嘉樂庇總督大橋": (22.179965, 113.545396),
    "西灣大橋": (22.175653, 113.534625),
    "蓮花大橋": (22.139996, 113.549312),
}

MACAU_BRIDGE_SET = {
    "友誼大橋北", "友誼大橋南", "澳門大橋北", "澳門大橋南",
    "嘉樂庇總督大橋", "西灣大橋", "蓮花大橋",
}

HENGQIN_SET = {
    "橫琴東", "橫琴大橋", "芒洲濕地公園", "二井灣",
    "中心溝", "橫琴西", "長灣隧道南",
}

DIR_MAP = {
    "N": 0.0, "NNE": 22.5, "NE": 45.0, "ENE": 67.5,
    "E": 90.0, "ESE": 112.5, "SE": 135.0, "SSE": 157.5,
    "S": 180.0, "SSW": 202.5, "SW": 225.0, "WSW": 247.5,
    "W": 270.0, "WNW": 292.5, "NW": 315.0, "NNW": 337.5,
    "NORTH": 0.0, "NORTH-NORTHEAST": 22.5, "NORTHEAST": 45.0,
    "EAST-NORTHEAST": 67.5, "EAST": 90.0, "EAST-SOUTHEAST": 112.5,
    "SOUTHEAST": 135.0, "SOUTH-SOUTHEAST": 157.5, "SOUTH": 180.0,
    "SOUTH-SOUTHWEST": 202.5, "SOUTHWEST": 225.0, "WEST-SOUTHWEST": 247.5,
    "WEST": 270.0, "WEST-NORTHWEST": 292.5, "NORTHWEST": 315.0,
    "NORTH-NORTHWEST": 337.5,
}


def clean_num(v, max_valid=900.0):
    try:
        n = float(v)
        if math.isnan(n) or math.isinf(n) or n >= max_valid or n >= 9990.0:
            return None
        return n
    except (ValueError, TypeError):
        return None


def parse_wind_deg(raw):
    if raw is None:
        return None
    s = str(raw).strip().upper()
    if not s or s in {"CALM", "VRB", "-"}:
        return None
    n = clean_num(s, max_valid=361.0)
    if n is not None:
        return n % 360.0
    s_norm = re.sub(r"\s+", "-", s)
    return DIR_MAP.get(s_norm) or DIR_MAP.get(s)


def clean_name(s):
    return (
        s.replace("纪", "紀").replace("孙", "孫").replace("园", "園")
        .replace("台", "臺").replace("妈", "媽").replace("阁", "閣")
        .replace("东", "東").replace("运", "運").replace("学", "學")
        .replace("莲", "蓮").replace("桥", "橋")
        .replace("市政", "").replace("氣象站", "").replace("站", "")
        .strip()
    )


def _format_obs_time(raw):
    if raw is None:
        return ""
    s = str(raw).strip()
    if not s:
        return ""
    m = re.match(r"^(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})", s)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)} {m.group(4)}:{m.group(5)}"
    m2 = re.match(r"^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2})", s)
    if m2:
        return f"{m2.group(1)} {m2.group(2)}"
    return s[:16]


def _xml_val(parent, tag):
    if parent is None:
        return None
    for sub in ("dValue", "Value"):
        el = parent.find(f".//{tag}//{sub}")
        if el is not None and el.text:
            v = clean_num(el.text.strip())
            if v is not None:
                return v
    el = parent.find(f".//{tag}")
    if el is not None and el.text:
        return clean_num(el.text.strip())
    return None


def _pick_first(row, keys):
    for k in keys:
        if k in row and row[k] is not None and row[k] != "":
            return row[k]
    return None


def _fetch_hk_temp_stations():
    r = requests.get(HKO_TEMP_CSV_URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
    r.raise_for_status()
    rows = list(csv.DictReader(StringIO(r.text)))
    if not rows:
        return [], ""

    keys = list(rows[0].keys())
    dt_col = next((c for c in keys if "date" in c.lower() or "time" in c.lower()), None)
    temp_col = next((c for c in keys if "temperature" in c.lower() or "氣溫" in c), None)
    name_col = next((c for c in keys if "station" in c.lower()), None)

    obs_time = _format_obs_time(rows[0].get(dt_col)) if dt_col else ""
    stations = []
    if not temp_col:
        return [], obs_time

    for idx, row in enumerate(rows):
        if idx >= len(HK_TEMP_LAT) or idx >= len(HK_TEMP_LON):
            break
        raw_name = row.get(name_col) if name_col else None
        name = (raw_name or f"香港_{idx + 1:02d}").strip() or f"香港_{idx + 1:02d}"
        stations.append({
            "source": "香港",
            "name": name,
            "lat": HK_TEMP_LAT[idx],
            "lon": HK_TEMP_LON[idx],
            "is_bridge": False,
            "type": "station",
            "temp": clean_num(row.get(temp_col)),
            "wind_speed": None,
            "wind_kt": None,
            "wind_dir": None,
            "wind_deg": None,
        })
    return stations, obs_time


def _fetch_hk_wind_stations():
    r = requests.get(HKO_WIND_CSV_URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
    r.raise_for_status()
    rows = list(csv.DictReader(StringIO(r.text)))
    if not rows:
        return [], ""

    keys = list(rows[0].keys())
    station_col = "Automatic Weather Station" if "Automatic Weather Station" in keys else None
    wind_col = (
        "10-Minute Mean Speed(km/hour)"
        if "10-Minute Mean Speed(km/hour)" in keys
        else next((c for c in keys if "speed" in c.lower() or "wind" in c.lower()), None)
    )
    dir_col = (
        "10-Minute Mean Wind Direction(Compass points)"
        if "10-Minute Mean Wind Direction(Compass points)" in keys
        else next((c for c in keys if "direction" in c.lower() or "dir" in c.lower()), None)
    )
    dt_col = "Date time" if "Date time" in keys else next((c for c in keys if "time" in c.lower()), None)

    obs_time = _format_obs_time(rows[0].get(dt_col)) if dt_col else ""
    if not wind_col:
        return [], obs_time

    stations = []
    for idx, row in enumerate(rows):
        w_val = clean_num(row.get(wind_col))
        if w_val is None:
            continue
        if HKO_WIND_UNIT_IS_MS:
            w_val *= 3.6

        raw_name = str(row.get(station_col, "")).strip() if station_col else ""
        coord = HK_WIND_STATION_COORDS.get(raw_name)
        if coord is not None:
            lat, lon = coord
            label = raw_name
        else:
            if idx >= len(HK_WIND_FALLBACK_LAT) or idx >= len(HK_WIND_FALLBACK_LON):
                continue
            lat, lon = HK_WIND_FALLBACK_LAT[idx], HK_WIND_FALLBACK_LON[idx]
            label = raw_name or f"香港風站_{idx + 1:02d}"

        raw_dir = row.get(dir_col) if dir_col else None
        w_deg = parse_wind_deg(raw_dir)
        stations.append({
            "source": "香港",
            "name": label,
            "lat": lat,
            "lon": lon,
            "is_bridge": False,
            "type": "station",
            "temp": None,
            "wind_speed": round(w_val, 1),
            "wind_kt": round(w_val / 1.852, 2),
            "wind_dir": str(raw_dir).strip() if raw_dir is not None else None,
            "wind_deg": w_deg,
        })
    return stations, obs_time


def _merge_hk_stations(temp_stations, wind_stations):
    merged = [dict(s) for s in temp_stations]
    unmatched_wind = []
    for w in wind_stations:
        best_idx = None
        best_dist = None
        for i, t in enumerate(merged):
            if t.get("wind_speed") is not None:
                continue
            d = abs(t["lat"] - w["lat"]) + abs(t["lon"] - w["lon"])
            if d <= 0.03 and (best_dist is None or d < best_dist):
                best_dist = d
                best_idx = i
        if best_idx is not None:
            t = merged[best_idx]
            t["wind_speed"] = w["wind_speed"]
            t["wind_kt"] = w["wind_kt"]
            t["wind_dir"] = w["wind_dir"]
            t["wind_deg"] = w["wind_deg"]
            if (not t.get("name")) or str(t["name"]).startswith("香港_"):
                t["name"] = w["name"]
        else:
            unmatched_wind.append(w)
    merged.extend(unmatched_wind)
    return merged


def collect_temps():
    stations = []
    errors = []
    counts = {"澳門": 0, "橫琴": 0, "珠海": 0, "香港": 0}
    update_time = datetime.now(MACAU_TZ).strftime("%Y-%m-%d %H:%M")

    # 1. 澳門 SMG XML
    try:
        r = requests.get(SMG_XML_URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        r.raise_for_status()
        root = ET.fromstring(r.content)
        pub = root.findtext(".//SysPubdate")
        if pub:
            update_time = pub.strip()

        matched = {}
        for st in root.findall(".//WeatherReport/station"):
            raw = clean_name(st.findtext("stationname") or "")
            if not raw:
                continue
            temp = _xml_val(st, "Temperature")
            wspd = _xml_val(st, "WindSpeed")
            wdir_raw = None
            for el in st.iter():
                t = el.tag.split("}")[-1].lower()
                if "direction" in t or t == "dir":
                    wdir_raw = (el.text or "").strip() or (el.findtext(".//Value") or "").strip()
                    if wdir_raw:
                        break
            for k in MACAU_COORDS:
                ck = clean_name(k)
                if ck in raw or raw in ck:
                    matched[k] = {
                        "temp": temp,
                        "wind_speed": wspd,
                        "wind_dir": wdir_raw,
                        "wind_deg": parse_wind_deg(wdir_raw),
                    }
        for name, (lat, lon) in MACAU_COORDS.items():
            if name in matched:
                d = matched[name]
                ws = d["wind_speed"]
                is_bridge = name in MACAU_BRIDGE_SET
                stations.append({
                    "source": "澳門",
                    "name": name,
                    "lat": lat,
                    "lon": lon,
                    "is_bridge": is_bridge,
                    "type": "bridge" if is_bridge else "station",
                    "temp": None if is_bridge else d["temp"],
                    "wind_speed": ws,
                    "wind_kt": round(ws / 1.852, 2) if ws is not None else None,
                    "wind_dir": d["wind_dir"],
                    "wind_deg": d["wind_deg"],
                })
                counts["澳門"] += 1
    except Exception as e:
        errors.append(f"澳門:{e}")

    # 2. 橫琴 JSON
    try:
        r = requests.get(HENGQIN_JSON_URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        r.raise_for_status()
        block = r.json().get("hengqinActualWeather", {})
        for s in block.get("stations", []):
            name = (s.get("name") or "").strip()
            if name not in HENGQIN_SET:
                continue
            lat = clean_num(s.get("latitude"))
            lon = clean_num(s.get("longitude"))
            temp = clean_num(
                s.get("temperatureDetailValueDecimal")
                if s.get("temperatureDetailValueDecimal") is not None
                else s.get("temperatureDecimal")
            )
            ws = clean_num(
                s.get("windSpeedDecimal")
                if s.get("windSpeedDecimal") is not None
                else s.get("windSpeed")
            )
            wdir_raw = s.get("windDirectionText") or s.get("windDirection")
            if lat is not None and lon is not None:
                stations.append({
                    "source": "橫琴",
                    "name": name,
                    "lat": lat,
                    "lon": lon,
                    "is_bridge": False,
                    "type": "station",
                    "temp": temp,
                    "wind_speed": ws,
                    "wind_kt": round(ws / 1.852, 2) if ws is not None else None,
                    "wind_dir": wdir_raw,
                    "wind_deg": parse_wind_deg(wdir_raw),
                })
                counts["橫琴"] += 1
    except Exception as e:
        errors.append(f"橫琴:{e}")

    # 3. 珠海 AWS
    try:
        r = requests.get(ZHUHAI_AWS_URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
        r.raise_for_status()
        res = r.json().get("result", {})
        dt = clean_num(res.get("dt"), max_valid=1e15)
        if dt and dt > 0:
            update_time = datetime.fromtimestamp(
                dt / 1000 if dt > 1e12 else dt, tz=MACAU_TZ
            ).strftime("%Y-%m-%d %H:%M")
        for row in res.get("data", []):
            lat = clean_num(_pick_first(row, ("lat", "latitude")))
            lon = clean_num(_pick_first(row, ("lng", "lon", "longitude")))
            temp = clean_num(_pick_first(row, ("temp", "temperature")))
            ws_ms = clean_num(_pick_first(row, ("ws10min", "wind", "wind_speed", "windSpeed", "ws", "avg_wind")))
            ws = round(ws_ms * 3.6, 1) if ws_ms is not None else None
            wdir_raw = _pick_first(row, ("wd10min", "wind_dir", "windDir", "wind_direction", "windDirection", "dir", "wd"))
            if lat is not None and lon is not None:
                stations.append({
                    "source": "珠海",
                    "name": (row.get("name") or "").strip(),
                    "lat": lat,
                    "lon": lon,
                    "is_bridge": False,
                    "type": "station",
                    "temp": temp,
                    "wind_speed": ws,
                    "wind_kt": round(ws / 1.852, 2) if ws is not None else None,
                    "wind_dir": wdir_raw,
                    "wind_deg": parse_wind_deg(wdir_raw),
                })
                counts["珠海"] += 1
    except Exception as e:
        errors.append(f"珠海:{e}")

    # 4. 香港 HKO（氣溫 + 風速合併）
    try:
        hk_temp, hk_temp_time = _fetch_hk_temp_stations()
        hk_wind, hk_wind_time = _fetch_hk_wind_stations()
        hk_all = _merge_hk_stations(hk_temp, hk_wind)
        stations.extend(hk_all)
        counts["香港"] = len(hk_all)
        hk_times = [t for t in (hk_temp_time, hk_wind_time) if t]
        if hk_times:
            update_time = max(hk_times)
    except Exception as e:
        errors.append(f"香港:{e}")

    prio = {"澳門": 0, "橫琴": 1, "珠海": 2, "香港": 3}
    stations.sort(key=lambda x: prio.get(x["source"], 9))
    dedup = []
    for s in stations:
        if any(
            k["source"] != s["source"]
            and abs(k["lat"] - s["lat"]) < 0.003
            and abs(k["lon"] - s["lon"]) < 0.003
            for k in dedup
        ):
            continue
        dedup.append(s)

    return {
        "update_time": update_time,
        "counts": counts,
        "errors": errors,
        "stations": dedup,
    }


class Handler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/api/temps"):
            payload = json.dumps(collect_temps(), ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        super().do_GET()


if __name__ == "__main__":
    print("Serving at http://127.0.0.1:8000")
    ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()