"""
Состояние приёма заказов (открыт/закрыт), хранится в state.json -
переживает перезапуск бота.
"""
import json
import os

STATE_FILE = "state.json"
_DEFAULT = {
    "closed": False,
    "reason": "",
    "closed_types": [],
}


def load():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, encoding="utf-8") as f:
                return {**_DEFAULT, **json.load(f)}
        except Exception:
            pass
    return dict(_DEFAULT)


def save(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def is_open(prefix=None):
    """Открыт ли приём заказов (в целом или для конкретной категории)."""
    s = load()
    if s["closed"]:
        return False
    if prefix and prefix in s["closed_types"]:
        return False
    return True
