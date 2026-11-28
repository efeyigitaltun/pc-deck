"""Resolve bundled resources and per-user writable data paths."""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_DATA_DIRECTORY = "PCKontrolMerkezi"


def is_frozen() -> bool:
    """Return whether the application is running from a PyInstaller bundle."""
    return bool(getattr(sys, "frozen", False))


def project_root() -> Path:
    """Return the source project root during development."""
    return Path(__file__).resolve().parents[1]


def resource_path(*parts: str | Path) -> Path:
    """Resolve read-only files from the bundle or source tree."""
    if is_frozen():
        root = Path(sys._MEIPASS)
    else:
        root = project_root()
    return root.joinpath(*parts)


def user_data_directory() -> Path:
    """Return the writable data directory for this runtime mode."""
    if not is_frozen():
        return project_root() / "backend"

    app_data = os.environ.get("APPDATA")
    roaming_directory = (
        Path(app_data)
        if app_data
        else Path.home() / "AppData" / "Roaming"
    )
    return roaming_directory / APP_DATA_DIRECTORY


def data_file_path(filename: str | Path) -> Path:
    """Resolve a writable application data file without allowing path escape."""
    relative_path = Path(filename)
    if relative_path.is_absolute() or ".." in relative_path.parts:
        raise ValueError("Application data filename must be relative.")
    return user_data_directory() / relative_path
