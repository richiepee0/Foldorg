from __future__ import annotations

import json
import os
from pathlib import Path

DEFAULT_SETTINGS = {
    "duplicate_detection": True,
    "taxonomy": True,
    "ai_model": "gpt-6.2-sol",
    "dark_theme": False,
}


def app_data_directory() -> Path:
    if os.name == "nt":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        directory = Path(base) / "Foldorg"
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
        directory = Path(base) / "Foldorg"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


class SettingsStore:
    def __init__(self) -> None:
        self.directory = app_data_directory()
        self.settings_path = self.directory / "settings.json"
        self.undo_path = self.directory / "undo_state.json"

    def load(self) -> dict:
        if not self.settings_path.exists():
            return DEFAULT_SETTINGS.copy()
        try:
            data = json.loads(self.settings_path.read_text(encoding="utf-8"))
            return {
                "duplicate_detection": bool(data.get("duplicate_detection", True)),
                "taxonomy": bool(data.get("taxonomy", True)),
                "ai_model": str(data.get("ai_model") or DEFAULT_SETTINGS["ai_model"]),
                "dark_theme": bool(data.get("dark_theme", False)),
            }
        except (OSError, json.JSONDecodeError, AttributeError):
            return DEFAULT_SETTINGS.copy()

    def save(self, settings: dict) -> None:
        data = {
            "duplicate_detection": bool(settings.get("duplicate_detection", False)),
            "taxonomy": bool(settings.get("taxonomy", False)),
            "ai_model": str(settings.get("ai_model") or DEFAULT_SETTINGS["ai_model"]),
            "dark_theme": bool(settings.get("dark_theme", False)),
        }
        self.directory.mkdir(parents=True, exist_ok=True)
        temporary = self.settings_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")
        temporary.replace(self.settings_path)
