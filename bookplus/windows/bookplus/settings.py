"""Настройки лежат в %APPDATA%\\BookPlus\\settings.json (на других системах — ~/.bookplus)."""
import json, os, secrets
from pathlib import Path

DEFAULTS = {
    "theme": "fluent",          # fluent | aero
    "server_on": True,
    "server_port": 8765,
    "server_code": "",          # код подключения для iPad и телефона
    "send_covers": True,
    "ozon_client_id": "", "ozon_api_key": "", "wb_token": "",
    "flip_sheet_url": "",
    "demo": True,               # тестовые данные, пока не подключены площадки
    "workplace": "Офис",        # Офис | Касса | Склад | Товаровед | Фото
    "ui_scale": 100,            # размер интерфейса, %
    "google_file": "",          # файл доступа сервисного аккаунта Google
    "telegram_token": "", "telegram_chat": "",
    "ollama_url": "http://127.0.0.1:11434", "ollama_model": "",
    "site_url": "", "site_folder": "",
    "sotnya_start": 16601, "sotnya_size": 100,
}


def data_dir() -> Path:
    base = os.environ.get("BOOKPLUS_HOME")
    if base:
        p = Path(base)
    elif os.name == "nt":
        p = Path(os.environ.get("APPDATA", str(Path.home()))) / "BookPlus"
    else:
        p = Path.home() / ".bookplus"
    p.mkdir(parents=True, exist_ok=True)
    return p


class Settings:
    def __init__(self, path: Path | None = None):
        self.path = path or data_dir() / "settings.json"
        self.values = dict(DEFAULTS)
        try:
            self.values.update(json.loads(self.path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
        if not self.values.get("server_code"):
            self.values["server_code"] = "".join(secrets.choice("0123456789") for _ in range(4))
            self.save()

    def __getitem__(self, key):
        return self.values[key]

    def set(self, key, value):
        self.values[key] = value
        self.save()

    def save(self):
        self.path.write_text(json.dumps(self.values, ensure_ascii=False, indent=1), encoding="utf-8")
