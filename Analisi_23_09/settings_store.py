# settings_store.py
import json
from pathlib import Path
from threading import RLock


_SETTINGS_PATH = Path.home() / ".analisi_23_09_settings.json"
_LOCK = RLock()

_DEFAULTS = {
    "default_brand": "",
    "default_model": "",
    "default_location": "",
    "default_soc_low": 20,
    "default_soc_high": 95,
    "default_cells_pb": 12,
    "default_vnom_pb": 24.0,
    "default_cells_mb": 6,
    "default_vnom_mb": 12.0,
    "include_time": True,
}

_cache = None  # lazy


def _load():
    global _cache
    with _LOCK:
        if _cache is not None:
            return _cache
        if _SETTINGS_PATH.exists():
            try:
                _cache = json.loads(_SETTINGS_PATH.read_text(encoding="utf-8"))
            except Exception:
                _cache = {}
        else:
            _cache = {}
        for k, v in _DEFAULTS.items():
            _cache.setdefault(k, v)
        return _cache


def _save(data: dict):
    with _LOCK:
        _SETTINGS_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def get(key: str, default=None):
    data = _load()
    return data.get(key, _DEFAULTS.get(key, default))


def set(key: str, value):
    data = _load()
    data[key] = value
    _save(data)


def set_many(mapping: dict):
    data = _load()
    data.update(mapping)
    _save(data)


def get_all() -> dict:
    return dict(_load())
# --- helper per gestione data/ora in base alle impostazioni globali ---

def ts_format() -> str:
    """Formato timestamp corrente in base a include_time."""
    return "%Y-%m-%d %H:%M:%S" if get("include_time", True) else "%Y-%m-%d"

def now_string() -> str:
    """Ritorna ora corrente già formattata secondo ts_format()."""
    from datetime import datetime as _dt
    return _dt.now().strftime(ts_format())

def parse_input_datetime(s: str) -> str:
    """
    Valida/normalizza l'input:
    - se include_time=True accetta 'YYYY-MM-DD HH:MM:SS' oppure solo 'YYYY-MM-DD' (-> '... 00:00:00')
    - se include_time=False accetta entrambe e restituisce solo 'YYYY-MM-DD'
    """
    from datetime import datetime as _dt
    s = (s or "").strip()
    want_time = bool(get("include_time", True))

    # prova full ts
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            dt = _dt.strptime(s, fmt)
            break
        except Exception:
            dt = None
    if dt is None:
        raise ValueError("Formato data/ora non valido. Usa 'YYYY-MM-DD' o 'YYYY-MM-DD HH:MM:SS'.")

    if want_time:
        # se l'utente ha dato solo la data, metti 00:00:00
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    else:
        # forziamo solo la data
        return dt.strftime("%Y-%m-%d")
