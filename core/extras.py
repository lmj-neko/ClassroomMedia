# core/extras.py — 天气获取与名言管理
import datetime
import json
import os
import random
import threading
import time
import urllib.request

from core.jsonstore import read_json
from core.paths import data_root

# ================= 名言功能 =================
def get_random_quote() -> str:
    """获取随机名言（无按天缓存）"""
    quotes_file = os.path.join(data_root(), "quotes.json")
    pool = []
    if os.path.exists(quotes_file):
        try:
            with open(quotes_file, "r", encoding="utf-8") as f:
                pool = json.load(f)
        except Exception:
            pass
    
    if not pool or not isinstance(pool, list) or len(pool) == 0:
        pool = ["路漫漫其修远兮，吾将上下而求索。"]

    return random.choice(pool)

# ================= 天气功能 =================
_weather_cache = {"text": "", "ts": 0}
_weather_thread = None

def get_weather_text() -> str:
    return _weather_cache.get("text", "")

def start_weather_thread():
    global _weather_thread
    if _weather_thread is not None and _weather_thread.is_alive():
        return
    _weather_thread = threading.Thread(target=_weather_loop, daemon=True, name="weather-loop")
    _weather_thread.start()

def _weather_loop():
    while True:
        try:
            _update_weather()
        except Exception:
            pass
        time.sleep(2700) # 45分钟

def _update_weather():
    cfg = read_json("config.json")
    api_key = cfg.get("weather_api_key", "").strip()
    city = cfg.get("weather_city", "101010100").strip() # 默认北京
    
    if not api_key:
        _weather_cache["text"] = ""
        return

    url = f"https://devapi.qweather.com/v7/weather/now?location={city}&key={api_key}"
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode('utf-8'))
        if data.get("code") == "200":
            now = data.get("now", {})
            temp = now.get("temp", "")
            text = now.get("text", "")
            if text and temp:
                _weather_cache["text"] = f"今日天气：{text} {temp}℃"
                _weather_cache["ts"] = time.time()
    except Exception:
        pass