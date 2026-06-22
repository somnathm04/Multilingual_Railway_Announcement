"""
utils/helpers.py — Common utility functions
"""

import json
import os
from datetime import datetime


def load_json(path: str) -> dict | list:
    """Safely load a JSON file. Returns empty dict on failure."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        print(f"[helpers] Failed to load JSON from {path}: {e}")
        return {}


def save_json(data: dict, path: str) -> bool:
    """Save a dict as JSON. Returns True on success."""
    try:
        ensure_dir(os.path.dirname(path))
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        print(f"[helpers] Failed to save JSON to {path}: {e}")
        return False


def ensure_dir(path: str) -> None:
    """Create directory (and parents) if it doesn't exist."""
    if path:
        os.makedirs(path, exist_ok=True)


def timestamp() -> str:
    """Return current timestamp string suitable for filenames."""
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def safe_filename(name: str) -> str:
    """Sanitize a string for use as a filename."""
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in name)
