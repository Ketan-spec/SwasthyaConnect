"""
SwasthyaConnect — Portable Path Resolver
=========================================
Resolves read-only bundled assets (CSVs, fonts) and writable runtime data
(SQLite database, uploaded medical reports) seamlessly whether running from
source or inside a PyInstaller standalone executable / Docker container.
"""

import os
import sys
import shutil


def is_frozen() -> bool:
    """Returns True when running inside a PyInstaller bundle."""
    return bool(getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"))


def get_project_root() -> str:
    """Returns the repository root when running from source, or _MEIPASS when frozen."""
    if is_frozen():
        return sys._MEIPASS  # type: ignore[attr-defined]
    # src/utils/paths.py -> src/utils -> src -> project root
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def get_resource_path(*parts: str) -> str:
    """Returns the absolute path to a bundled read-only resource."""
    return os.path.join(get_project_root(), *parts)


def get_writable_data_dir() -> str:
    """
    Returns a writable directory for persistent runtime data (DB, uploads).
    - From source / Docker: <PROJECT_ROOT>/data
    - Frozen executable: ~/SwasthyaConnectData (seeded from bundled data/ on first run)
    """
    if not is_frozen():
        data_dir = os.path.join(get_project_root(), "data")
        os.makedirs(data_dir, exist_ok=True)
        os.makedirs(os.path.join(data_dir, "uploads"), exist_ok=True)
        return data_dir

    # Frozen standalone app: use user home directory so .app/.exe works even from /Applications
    user_data_dir = os.path.join(os.path.expanduser("~"), "SwasthyaConnectData")
    os.makedirs(user_data_dir, exist_ok=True)
    os.makedirs(os.path.join(user_data_dir, "uploads"), exist_ok=True)

    # Seed pre-populated database on first run if bundled
    target_db = os.path.join(user_data_dir, "swasthya_v1.db")
    bundled_db = get_resource_path("data", "swasthya_v1.db")
    if not os.path.exists(target_db) and os.path.exists(bundled_db):
        try:
            shutil.copy2(bundled_db, target_db)
        except Exception as e:
            print(f"[Paths] Warning: Could not seed database: {e}")

    return user_data_dir


def get_db_path() -> str:
    """Returns the writable SQLite database path."""
    return os.path.join(get_writable_data_dir(), "swasthya_v1.db")


def get_uploads_dir() -> str:
    """Returns the writable uploads directory path."""
    uploads = os.path.join(get_writable_data_dir(), "uploads")
    os.makedirs(uploads, exist_ok=True)
    return uploads

