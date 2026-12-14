"""Profile-scoped user data storage decoupled from the addon code directory."""

from __future__ import annotations

import datetime
import html
import json
import os
import re
import shutil
import time
from typing import Any

ADDON_DIR = os.path.dirname(__file__)
_DEFAULT_STUDY_HISTORY_PATH = os.path.join(ADDON_DIR, "study_history.json")
_STUDY_HISTORY_PATH = _DEFAULT_STUDY_HISTORY_PATH
MAX_STUDY_HISTORY_ENTRIES = 2000
_TAG_RE = re.compile(r"<[^>]+>")
_SOUND_RE = re.compile(r"\[sound:[^\]]+\]", re.IGNORECASE)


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


def _clean_hist_text(raw: str, max_len: int = 120) -> str:
    txt = _SOUND_RE.sub("", str(raw or ""))
    txt = _TAG_RE.sub(" ", txt)
    txt = html.unescape(txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    if len(txt) > max_len:
        return txt[: max_len - 1].rstrip() + "…"
    return txt


def _study_history_path(mw_ref: Any = None) -> str:
    return resolve_data_file(
        "study_history.json",
        _STUDY_HISTORY_PATH,
        _DEFAULT_STUDY_HISTORY_PATH,
        mw_ref=mw_ref,
    )


def _read_study_history_raw(mw_ref: Any = None) -> list[dict[str, Any]]:
    path = _study_history_path(mw_ref)
    if not os.path.isfile(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        entries = data.get("entries") if isinstance(data, dict) else (data if isinstance(data, list) else [])
        if isinstance(entries, list):
            return [e for e in entries if isinstance(e, dict) and str(e.get("word") or "").strip()]
    except Exception:
        pass
    return []


def _write_study_history_raw(entries: list[dict[str, Any]], mw_ref: Any = None) -> None:
    path = _study_history_path(mw_ref)
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    trimmed = entries[-MAX_STUDY_HISTORY_ENTRIES:]
    payload = {"version": 1, "entries": trimmed}
    tmp = f"{path}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except Exception:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except Exception:
            pass


def load_study_history(limit: int = 0, mw_ref: Any = None) -> list[dict[str, Any]]:
    """Load persistent local study history in newest-first order."""
    raw = _read_study_history_raw(mw_ref)
    rev = list(reversed(raw))
    if limit and limit > 0:
        return rev[: int(limit)]
    return rev


def record_study_history(
    word: str,
    meaning: str = "",
    mode: str = "syllable",
    outcome: str = "good",
    lang: str = "en",
    deck: str = "",
    cid: int = 0,
    mw_ref: Any = None,
) -> dict[str, Any] | None:
    """Append one studied/reviewed word or phrase immediately to local study_history.json."""
    clean_w = _clean_hist_text(word, max_len=120)
    if not clean_w:
        return None
    clean_m = _clean_hist_text(meaning, max_len=90)
    clean_d = _clean_hist_text(deck, max_len=48)
    now_ts = time.time()
    now_dt = datetime.datetime.fromtimestamp(now_ts)
    eff_mode = str(mode or "syllable").strip().lower()
    eff_out = str(outcome or "good").strip().lower()
    eff_lang = str(lang or "en").strip().lower()[:5] or "en"

    entries = _read_study_history_raw(mw_ref)
    if entries:
        last = entries[-1]
        if (
            str(last.get("word") or "").strip().lower() == clean_w.lower()
            and str(last.get("mode") or "") == eff_mode
            and abs(now_ts - float(last.get("ts") or 0.0)) < 3.0
        ):
            return last

    rec: dict[str, Any] = {
        "ts": round(now_ts, 2),
        "date": now_dt.strftime("%Y-%m-%d"),
        "time": now_dt.strftime("%H:%M"),
        "word": clean_w,
        "meaning": clean_m,
        "lang": eff_lang,
        "mode": eff_mode,
        "outcome": eff_out,
        "deck": clean_d,
        "cid": int(cid or 0),
    }
    entries.append(rec)
    _write_study_history_raw(entries, mw_ref=mw_ref)
    return rec


def clear_study_history(mw_ref: Any = None) -> None:
    """Clear all local study history entries."""
    _write_study_history_raw([], mw_ref=mw_ref)
