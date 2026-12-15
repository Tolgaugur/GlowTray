"""Settings, stored in config.json in the data folder: %APPDATA%\\Glowtray for the portable exe, the package's
LocalState folder for the Microsoft Store (MSIX) version (see appmodel.data_dir)."""
import copy
import json
import logging
import os
import shutil
import threading
import uuid

import appmodel

log = logging.getLogger("glowtray.config")

_APPDATA = os.environ.get("APPDATA", os.path.expanduser("~"))
APP_DIR = appmodel.data_dir()
PORTABLE_DIR = appmodel.portable_data_dir()
LEGACY_DIR = os.path.join(_APPDATA, "HueKontrol")  # settings folder used before the rename
CONFIG_PATH = os.path.join(APP_DIR, "config.json")
LOG_PATH = os.path.join(APP_DIR, "glowtray.log")


def new_id():
    return uuid.uuid4().hex[:10]


DEFAULTS = {
    "device": {"address": "", "name": ""},
    "connection": {"mode": "share", "idle_seconds": 20},
    "theme": "system",
    "autostart": False,
    "hotkeys": {"toggle": "Ctrl+Alt+L", "panel": "Ctrl+Alt+H", "bri_up": "", "bri_down": ""},
    "location": {"city": "", "lat": None, "lon": None},  # unset until the user picks one
    "scenes": [
        {"id": "s_read", "name": "Read", "on": True, "bri": 100, "mode": "ct", "ct": 4000},
        {"id": "s_relax", "name": "Relax", "on": True, "bri": 55, "mode": "ct", "ct": 2700},
        {"id": "s_focus", "name": "Focus", "on": True, "bri": 100, "mode": "ct", "ct": 5500},
        {"id": "s_night", "name": "Night", "on": True, "bri": 8, "mode": "ct", "ct": 2200},
        {"id": "s_movie", "name": "Movie", "on": True, "bri": 18, "mode": "xy", "color": "#4b3cff"},
        {"id": "s_sunset", "name": "Sunset", "on": True, "bri": 70, "mode": "xy", "color": "#ff7a2f"},
    ],
    "rules": [
        {
            "id": "r_sunset", "name": "Turn on at sunset", "enabled": False,
            "trigger": {"type": "sun", "event": "sunset", "offset": -15, "days": [0, 1, 2, 3, 4, 5, 6]},
            "conditions": [{"type": "locked", "value": False}],
            "action": {"type": "scene", "scene": "s_relax"},
        },
        {
            "id": "r_wake", "name": "Wake-up light", "enabled": False,
            "trigger": {"type": "time", "time": "07:30", "days": [0, 1, 2, 3, 4]},
            "conditions": [],
            "action": {"type": "fade", "to": 100, "minutes": 15, "from_low": True, "kelvin": 4000},
        },
        {
            "id": "r_lock", "name": "Turn off when PC locks", "enabled": False,
            "trigger": {"type": "lock"},
            "conditions": [{"type": "light", "value": "on"}],
            "action": {"type": "off"},
        },
    ],
    "screen": {"monitor": "", "follow_bri": True, "min_bri": 5, "max_bri": 100},
    "stats": {"watts": 9, "price": 0},
    "timer_action": "off",
    "first_run": True,
}


def _merge(base, override):
    out = copy.deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def drop_removed(data):
    """Remove the settings of features that no longer exist (the screen color temperature sync, removed after 1.4.0):
    its settings key and the automation rules whose action was to switch it. Returns the cleaned data."""
    data = dict(data)
    data.pop("flux", None)
    rules = data.get("rules")
    if isinstance(rules, list):
        kept = [r for r in rules if not (isinstance(r, dict) and (r.get("action") or {}).get("type") == "flux")]
        if len(kept) != len(rules):
            log.info("removed %d rule(s) for a feature that no longer exists", len(rules) - len(kept))
        data["rules"] = kept
    return data


def migration_sources(app_dir=None, portable_dir=None, legacy_dir=None):
    """Folders to copy settings from when app_dir has no config.json yet, most recent first.

    The Store version starts from the portable exe's settings, if there are any; both start from the pre-rename
    (HueKontrol) folder. Files are only copied, never moved or deleted, so the portable exe keeps working as before."""
    app_dir = os.path.normcase(os.path.abspath(app_dir or APP_DIR))
    out = []
    for d in (portable_dir or PORTABLE_DIR, legacy_dir or LEGACY_DIR):
        if os.path.normcase(os.path.abspath(d)) != app_dir and d not in out:
            out.append(d)
    return out


def _migrate_legacy(app_dir=None, sources=None):
    """Carry over settings and stats on first start: from the portable exe's folder (Store version only) or from the
    pre-rename folder. Returns the folder they were copied from, or None."""
    app_dir = app_dir or APP_DIR
    # The log file may already have created app_dir, so check for the config file itself
    if os.path.exists(os.path.join(app_dir, "config.json")):
        return None
    for src_dir in (migration_sources(app_dir) if sources is None else sources):
        names = [n for n in ("config.json", "stats.json") if os.path.isfile(os.path.join(src_dir, n))]
        if not names:
            continue
        os.makedirs(app_dir, exist_ok=True)
        for name in names:
            try:
                shutil.copy2(os.path.join(src_dir, name), os.path.join(app_dir, name))
            except OSError:
                log.exception("could not copy %s", name)
        log.info("copied %s from %s", " and ".join(names), src_dir)
        return src_dir
    return None


class Config:
    def __init__(self):
        self._lock = threading.RLock()
        _migrate_legacy()
        os.makedirs(APP_DIR, exist_ok=True)
        data = {}
        try:
            with open(CONFIG_PATH, encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                raise ValueError("config root is not an object")
        except FileNotFoundError:
            pass
        except Exception:
            # Back up the corrupt file and continue with defaults
            data = {}
            try:
                os.replace(CONFIG_PATH, CONFIG_PATH + ".corrupt")
            except OSError:
                pass
        self.data = _merge(DEFAULTS, drop_removed(data))
        self.save()

    def get(self):
        with self._lock:
            return copy.deepcopy(self.data)

    def update(self, patch):
        with self._lock:
            self.data = _merge(self.data, patch)
            self.save()
            return self.get()

    def set(self, key, value):
        with self._lock:
            self.data[key] = value
            self.save()

    def save(self):
        with self._lock:
            tmp = CONFIG_PATH + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, CONFIG_PATH)
