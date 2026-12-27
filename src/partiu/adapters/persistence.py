"""Persistence adapters: user settings (JSON) and filesystem paths.

All mutable data lives under a per-user directory so the packaged application
bundle can remain read-only. Resolved with the standard library only.

- macOS:   ``~/Library/Application Support/partiu``
- Windows: ``%APPDATA%\\partiu``
- Linux:   ``~/.local/share/partiu``
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from .. import APP_NAME


def get_data_dir() -> Path:
    """Return (and create) the per-user data directory."""
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    elif sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
    else:
        base = Path.home() / ".local" / "share"

    data_dir = base / APP_NAME
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


EDITION_STANDARD = "standard"
EDITION_PROFESSIONAL = "professional"
EDITION_FILE = "edition.txt"


def get_database_file(
    data_dir: Path | None = None, edition: str = EDITION_STANDARD
) -> Path:
    """Return the path of the SQLite database file for an edition.

    Each edition keeps its own database so the professional data starts empty.
    """
    data_dir = data_dir or get_data_dir()
    if edition == EDITION_PROFESSIONAL:
        return data_dir / "partiu-professional.db"
    return data_dir / "partiu.db"


def get_edition(app_dir: Path | None = None) -> str:
    """Return the edition written next to the executable by the installer.

    Falls back to ``standard`` when the file is missing or unrecognised, so
    builds that never went through the installer keep the default behaviour.
    """
    app_dir = app_dir or Path(sys.executable).resolve().parent
    try:
        value = (app_dir / EDITION_FILE).read_text(encoding="utf-8").strip().lower()
    except OSError:
        return EDITION_STANDARD
    if value == EDITION_PROFESSIONAL:
        return EDITION_PROFESSIONAL
    return EDITION_STANDARD


class UserSettings:
    """Persist small UI preferences as JSON in the user data directory."""

    def __init__(self, data_dir: Path | None = None):
        self.data_dir = data_dir or get_data_dir()
        self.path = self.data_dir / "settings.json"
        self._data: dict = {}
        self.load()

    def load(self) -> None:
        if self.path.exists():
            try:
                self._data = json.loads(self.path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                self._data = {}
        else:
            self._data = {}

    def save(self) -> None:
        self.path.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
        # Settings may contain an API key; keep the file private on POSIX.
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass

    def get(self, key: str, default=None):
        return self._data.get(key, default)

    def set(self, key: str, value) -> None:
        self._data[key] = value
        self.save()
