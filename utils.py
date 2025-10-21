# utils.py — кэш (безопасные имена на Windows) + табличный вывод

from typing import Optional, Dict, Any, List
from pathlib import Path
import time, json, hashlib

CACHE_DIR = Path(".cache")
CACHE_DIR.mkdir(exist_ok=True)

def _safe_name(name: str) -> str:
    """Преобразует произвольный ключ в безопасное имя файла (без ':', кириллицы и т.п.)."""
    # Короткий SHA1-хеш ключа, чтобы имя файла было валидным на Windows
    return hashlib.sha1(name.encode("utf-8")).hexdigest()[:16] + ".json"

def _cache_path(name: str) -> Path:
    return CACHE_DIR / _safe_name(name)

def cache_get(name: str, ttl_seconds: int) -> Optional[dict]:
    p = _cache_path(name)
    if not p.exists():
        return None
    try:
        obj = json.loads(p.read_text(encoding="utf-8"))
        if time.time() - obj.get("_ts", 0) <= ttl_seconds:
            return obj.get("data")
    except Exception:
        return None
    return None

def cache_set(name: str, data: dict) -> None:
    p = _cache_path(name)
    try:
        p.write_text(json.dumps({"_ts": time.time(), "data": data}, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        print("Ошибка записи кэша:", e)

def format_table(rows: List[Dict[str, Any]], headers: List[str]) -> str:
    """Простой моноширинный табличный вывод для консоли/текстового виджета."""
    if not rows:
        return "—"
    widths = [len(h) for h in headers]
    for r in rows:
        for i, h in enumerate(headers):
            widths[i] = max(widths[i], len(str(r.get(h, ""))))
    line = "+-" + "-+-".join("-" * w for w in widths) + "-+"
    out = []
    out.append(line)
    out.append("| " + " | ".join(h.ljust(widths[i]) for i, h in enumerate(headers)) + " |")
    out.append(line)
    for r in rows:
        out.append("| " + " | ".join(str(r.get(h, "")).ljust(widths[i]) for i, h in enumerate(headers)) + " |")
    out.append(line)
    return "\n".join(out)
