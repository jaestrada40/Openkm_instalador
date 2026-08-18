"""Guarda y carga la configuracion del usuario."""
import json
import os
import base64

CONFIG_FILE = os.path.join(os.path.expanduser("~"), ".openkm_desktop.json")


def _encode(text: str) -> str:
    """Codificacion simple para no guardar en texto plano."""
    return base64.b64encode(text.encode()).decode()


def _decode(text: str) -> str:
    try:
        return base64.b64decode(text.encode()).decode()
    except Exception:
        return ""


def load_config() -> dict:
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r") as f:
                data = json.load(f)
            # Decodificar password si existe
            if data.get("password_saved"):
                data["password"] = _decode(data.get("password_enc", ""))
            else:
                data["password"] = ""
            return data
        except Exception:
            pass
    return {"server": "http://172.17.25.144:8080/OpenKM", "username": "", "password": "", "password_saved": False}


def save_config(server: str, username: str, password: str = "", save_password: bool = False):
    data = {
        "server": server,
        "username": username,
        "password_saved": save_password,
        "password_enc": _encode(password) if save_password else ""
    }
    with open(CONFIG_FILE, "w") as f:
        json.dump(data, f)
