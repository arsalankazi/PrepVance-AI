"""
utils/faculty_config.py

Loader + validator for config/faculty.json.
Exposes helpers used by routes and templates to resolve faculty metadata
without hardcoding names/photos in Python.
"""

import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "faculty.json"

_REQUIRED_KEYS = {"id", "name", "gender", "title", "photo"}


def _load_config():
    """Load and validate faculty.json. Raises RuntimeError on invalid config."""
    if not _CONFIG_PATH.exists():
        raise RuntimeError(f"Faculty config not found: {_CONFIG_PATH}")
    try:
        with open(_CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Faculty config is not valid JSON: {exc}")

    if not isinstance(data, dict) or not isinstance(data.get("faculty"), list):
        raise RuntimeError("Faculty config must contain a 'faculty' list.")

    for entry in data["faculty"]:
        if not isinstance(entry, dict):
            raise RuntimeError("Each faculty entry must be an object.")
        missing = _REQUIRED_KEYS - set(entry.keys())
        if missing:
            raise RuntimeError(f"Faculty entry missing keys: {missing}")
        if entry["gender"] not in ("male", "female"):
            raise RuntimeError(f"Invalid gender for faculty '{entry['id']}'.")

    return data


_CACHE = None


def get_faculty_config():
    """Return the cached faculty config dict."""
    global _CACHE
    if _CACHE is None:
        _CACHE = _load_config()
        logger.info(f"[FacultyConfig] Loaded {len(_CACHE['faculty'])} faculty members.")
    return _CACHE


def get_all_faculty():
    """Return the list of faculty entries."""
    return get_faculty_config().get("faculty", [])


def get_faculty_by_id(faculty_id):
    """Return the faculty dict for the given id, or None."""
    if not faculty_id:
        return None
    for entry in get_all_faculty():
        if entry["id"] == faculty_id:
            return entry
    return None


def get_faculty_ids():
    """Return the list of valid faculty ids."""
    return [entry["id"] for entry in get_all_faculty()]


def get_college_name():
    """Return the configured college name."""
    return get_faculty_config().get("college_name", "")