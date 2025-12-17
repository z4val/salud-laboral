import os
import json

def _path():
    return os.path.join(os.path.dirname(__file__), ".session_store.json")

def save_user(sid, user):
    p = _path()
    data = {}
    if os.path.exists(p):
        try:
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            data = {}
    data[sid] = user
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f)

def load_user(sid):
    p = _path()
    if not os.path.exists(p):
        return None
    try:
        with open(p, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get(sid)
    except Exception:
        return None

def delete_sid(sid):
    p = _path()
    if not os.path.exists(p):
        return False
    try:
        with open(p, "r", encoding="utf-8") as f:
            data = json.load(f)
        if sid in data:
            del data[sid]
            with open(p, "w", encoding="utf-8") as f:
                json.dump(data, f)
        return True
    except Exception:
        return False
