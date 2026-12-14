"""Profile-scoped user data storage decoupled from the addon code directory."""

from __future__ import annotations

import os
import shutil
from typing import Any

ADDON_DIR = os.path.dirname(__file__)


def get_data_dir(mw_ref: Any = None) -> str:
    """Return <data>/<Profile>/sequoia_data when a profile is loaded, else ADDON_DIR."""
    ref = mw_ref
    if ref is None:
        try:
            from aqt import mw as aqt_mw

            ref = aqt_mw
        except Exception:
            ref = None

    pm = getattr(ref, "pm", None) if ref is not None else None
    pf_fn = getattr(pm, "profileFolder", None) if pm is not None else None
    if callable(pf_fn):
        try:
            folder = str(pf_fn() or "").strip()
            if folder:
                data_dir = os.path.join(folder, "sequoia_data")
                os.makedirs(data_dir, exist_ok=True)
                return data_dir
        except Exception:
            pass
    return ADDON_DIR


def resolve_data_file(
    filename: str,
    current_path: str,
    default_legacy_path: str,
    mw_ref: Any = None,
) -> str:
    """Resolve user JSON path with test-override preservation and one-time migration."""
    try:
        cur_abs = os.path.normcase(os.path.abspath(current_path))
        def_abs = os.path.normcase(os.path.abspath(default_legacy_path))
    except Exception:
        cur_abs = str(current_path)
        def_abs = str(default_legacy_path)

    # Preserve test or caller overrides when module-level _*_PATH is redirected
    if cur_abs != def_abs:
        parent = os.path.dirname(current_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        return current_path

    data_dir = get_data_dir(mw_ref)
    target = os.path.join(data_dir, filename)
    try:
        tgt_abs = os.path.normcase(os.path.abspath(target))
    except Exception:
        tgt_abs = target

    if tgt_abs != def_abs and not os.path.exists(target) and os.path.exists(default_legacy_path):
        try:
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copy2(default_legacy_path, target)
        except Exception:
            return default_legacy_path
    return target


def resolve_cache_dir(mw_ref: Any = None, legacy_cache_dir: str | None = None) -> str:
    """Return profile-scoped TTS cache dir so plugin code updates never wipe audio cache."""
    data_dir = get_data_dir(mw_ref)
    try:
        in_addon = os.path.normcase(os.path.abspath(data_dir)) == os.path.normcase(os.path.abspath(ADDON_DIR))
    except Exception:
        in_addon = False

    if in_addon and legacy_cache_dir:
        cache_dir = legacy_cache_dir
    else:
        cache_dir = os.path.join(data_dir, "_tts_cache")
    os.makedirs(cache_dir, exist_ok=True)
    return cache_dir
