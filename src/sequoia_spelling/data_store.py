"""Profile-scoped user data storage decoupled from the addon code directory."""

from __future__ import annotations

import datetime
import hashlib
import html
import json
import os
import re
import shutil
import threading
import time
from typing import Any

ADDON_DIR = os.path.dirname(__file__)
_DEFAULT_STUDY_HISTORY_PATH = os.path.join(ADDON_DIR, "study_history.json")
_STUDY_HISTORY_PATH = _DEFAULT_STUDY_HISTORY_PATH
MAX_STUDY_HISTORY_ENTRIES = 2000
_HIST_LOCK = threading.RLock()
_HIST_MEM_PATH: str = ""
_HIST_MEM_MTIME: float = -1.0
_HIST_MEM_ENTRIES: list[dict[str, Any]] | None = None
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


def invalidate_study_history_cache_mem() -> None:
    """Reset in-memory study history cache (e.g., on profile switch or test isolation)."""
    global _HIST_MEM_PATH, _HIST_MEM_MTIME, _HIST_MEM_ENTRIES
    with _HIST_LOCK:
        _HIST_MEM_PATH = ""
        _HIST_MEM_MTIME = -1.0
        _HIST_MEM_ENTRIES = None


def _read_study_history_raw(mw_ref: Any = None) -> list[dict[str, Any]]:
    global _HIST_MEM_PATH, _HIST_MEM_MTIME, _HIST_MEM_ENTRIES
    path = _study_history_path(mw_ref)
    with _HIST_LOCK:
        if not os.path.isfile(path):
            _HIST_MEM_PATH = path
            _HIST_MEM_MTIME = -1.0
            _HIST_MEM_ENTRIES = []
            return []
        try:
            st = os.stat(path)
            sig = float(st.st_mtime_ns) + float(st.st_size) * 1e-9
            if _HIST_MEM_ENTRIES is not None and _HIST_MEM_PATH == path and _HIST_MEM_MTIME == sig:
                return [dict(e) for e in _HIST_MEM_ENTRIES]
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            entries = data.get("entries") if isinstance(data, dict) else (data if isinstance(data, list) else [])
            if isinstance(entries, list):
                cleaned = [dict(e) for e in entries if isinstance(e, dict) and str(e.get("word") or "").strip()]
                _HIST_MEM_PATH = path
                _HIST_MEM_MTIME = sig
                _HIST_MEM_ENTRIES = cleaned
                return [dict(e) for e in cleaned]
        except Exception:
            pass
        return []


def _write_study_history_raw(entries: list[dict[str, Any]], mw_ref: Any = None) -> None:
    global _HIST_MEM_PATH, _HIST_MEM_MTIME, _HIST_MEM_ENTRIES
    path = _study_history_path(mw_ref)
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    trimmed = entries[-MAX_STUDY_HISTORY_ENTRIES:]
    payload = {"version": 1, "entries": trimmed}
    tmp = f"{path}.tmp"
    with _HIST_LOCK:
        try:
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False, indent=2)
            os.replace(tmp, path)
            try:
                st = os.stat(path)
                _HIST_MEM_PATH = path
                _HIST_MEM_MTIME = float(st.st_mtime_ns) + float(st.st_size) * 1e-9
                _HIST_MEM_ENTRIES = [dict(e) for e in trimmed]
            except Exception:
                _HIST_MEM_ENTRIES = None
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


# ---------------------------------------------------------------------------
# Non-Destructive Local Gloss / Translation Cache (gloss_cache.json)
# ---------------------------------------------------------------------------
_GLOSS_CACHE_FILENAME = "gloss_cache.json"
_GLOSS_LOCK = threading.RLock()
_GLOSS_MEM_PATH: str = ""
_GLOSS_MEM_DATA: dict[str, dict[str, dict[str, str]]] = {}


def compute_gloss_hash(word: str, raw_meaning: str = "", raw_ex_en: str = "") -> str:
    """Return compact hash of source card text so cached glosses invalidate cleanly if note changes."""
    norm = "\x1f".join(
        re.sub(r"\s+", " ", str(x or "")).strip()
        for x in (word, raw_meaning, raw_ex_en)
    )
    return hashlib.sha1(norm.encode("utf-8")).hexdigest()[:10]


def _gloss_cache_path(mw_ref: Any = None) -> str:
    return os.path.join(get_data_dir(mw_ref), _GLOSS_CACHE_FILENAME)


def invalidate_gloss_cache_mem() -> None:
    """Reset in-memory gloss cache (e.g., on profile switch or test isolation)."""
    global _GLOSS_MEM_PATH, _GLOSS_MEM_DATA
    with _GLOSS_LOCK:
        _GLOSS_MEM_PATH = ""
        _GLOSS_MEM_DATA = {}


def _load_gloss_store_locked(mw_ref: Any = None) -> tuple[str, dict[str, dict[str, dict[str, str]]]]:
    global _GLOSS_MEM_PATH, _GLOSS_MEM_DATA
    path = _gloss_cache_path(mw_ref)
    if _GLOSS_MEM_PATH == path and _GLOSS_MEM_DATA is not None:
        return path, _GLOSS_MEM_DATA
    loaded: dict[str, dict[str, dict[str, str]]] = {}
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
            langs = raw.get("langs") if isinstance(raw, dict) else None
            if isinstance(langs, dict):
                for l_code, bucket in langs.items():
                    if not isinstance(bucket, dict):
                        continue
                    clean_b: dict[str, dict[str, str]] = {}
                    for k_id, rec in bucket.items():
                        if isinstance(rec, dict):
                            clean_b[str(k_id)] = {
                                "meaning": str(rec.get("meaning") or ""),
                                "example_tr": str(rec.get("example_tr") or ""),
                                "src_hash": str(rec.get("src_hash") or ""),
                            }
                    if clean_b:
                        loaded[str(l_code)] = clean_b
        except Exception:
            loaded = {}
    _GLOSS_MEM_PATH = path
    _GLOSS_MEM_DATA = loaded
    return path, _GLOSS_MEM_DATA


def _save_gloss_store_locked(path: str, data: dict[str, dict[str, dict[str, str]]]) -> bool:
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
    except Exception:
        pass
    payload = {"version": 1, "langs": data}
    tmp = f"{path}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, path)
    except Exception:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except Exception:
            pass
        return False
    return True


def get_cached_gloss(
    nid: int | str,
    study_lang: str,
    src_hash: str = "",
    mw_ref: Any = None,
) -> dict[str, str] | None:
    """Return cached localized gloss {'meaning', 'example_tr', 'src_hash'} for a note/key, or None."""
    key = str(nid or "").strip()
    l_code = str(study_lang or "").strip()
    if not key or not l_code:
        return None
    with _GLOSS_LOCK:
        _path, store = _load_gloss_store_locked(mw_ref)
        rec = (store.get(l_code) or {}).get(key)
        if not isinstance(rec, dict):
            return None
        if src_hash and rec.get("src_hash") and rec.get("src_hash") != src_hash:
            return None
        return dict(rec)


def get_cached_gloss_map(study_lang: str, mw_ref: Any = None) -> dict[str, dict[str, str]]:
    """Return shallow snapshot of all cached gloss entries for study_lang."""
    l_code = str(study_lang or "").strip()
    if not l_code:
        return {}
    with _GLOSS_LOCK:
        _path, store = _load_gloss_store_locked(mw_ref)
        bucket = store.get(l_code) or {}
        return {k: dict(v) for k, v in bucket.items()}


def set_cached_gloss_batch(
    study_lang: str,
    mapping: dict[int | str, dict[str, str]],
    mw_ref: Any = None,
) -> int:
    """Merge a batch of localized gloss entries into gloss_cache.json atomically."""
    l_code = str(study_lang or "").strip()
    if not l_code or not mapping:
        return 0
    with _GLOSS_LOCK:
        path, store = _load_gloss_store_locked(mw_ref)
        bucket = store.setdefault(l_code, {})
        previous = dict(bucket)
        wrote = 0
        for raw_k, rec in mapping.items():
            key = str(raw_k or "").strip()
            if not key or not isinstance(rec, dict):
                continue
            m_txt = str(rec.get("meaning") or "").strip()
            ex_txt = str(rec.get("example_tr") or "").strip()
            sh = str(rec.get("src_hash") or "").strip()
            if not m_txt and not ex_txt:
                continue
            prev = bucket.get(key) or {}
            bucket[key] = {
                "meaning": m_txt or str(prev.get("meaning") or ""),
                "example_tr": ex_txt or str(prev.get("example_tr") or ""),
                "src_hash": sh or str(prev.get("src_hash") or ""),
            }
            wrote += 1
        if wrote > 0 and not _save_gloss_store_locked(path, store):
            bucket.clear()
            bucket.update(previous)
            return 0
        return wrote


def clear_gloss_cache(study_lang: str | None = None, mw_ref: Any = None) -> None:
    """Clear cached localized glosses for one study_lang or all languages."""
    with _GLOSS_LOCK:
        path, store = _load_gloss_store_locked(mw_ref)
        if study_lang:
            store.pop(str(study_lang).strip(), None)
        else:
            store.clear()
        _save_gloss_store_locked(path, store)


# ---------------------------------------------------------------------------
# Persisted Runtime UI i18n Sync Cache (ui_i18n_cache.json)
# ---------------------------------------------------------------------------
_UI_I18N_CACHE_FILENAME = "ui_i18n_cache.json"
_UI_I18N_LOCK = threading.RLock()


def load_ui_i18n_cache(mw_ref: Any = None) -> dict[str, dict[str, str]]:
    """Load persisted runtime UI translation overrides {lang_code: {key: text}}."""
    path = os.path.join(get_data_dir(mw_ref), _UI_I18N_CACHE_FILENAME)
    if not os.path.isfile(path):
        return {}
    with _UI_I18N_LOCK:
        try:
            with open(path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
            langs = raw.get("langs") if isinstance(raw, dict) else None
            if not isinstance(langs, dict):
                return {}
            out: dict[str, dict[str, str]] = {}
            for l_code, entries in langs.items():
                if isinstance(entries, dict):
                    out[str(l_code)] = {str(k): str(v) for k, v in entries.items() if str(k) and str(v).strip()}
            return out
        except Exception:
            return {}


def save_ui_i18n_cache(lang_code: str, entries: dict[str, str], mw_ref: Any = None) -> int:
    """Merge translated UI strings for lang_code into ui_i18n_cache.json atomically."""
    l_code = str(lang_code or "").strip()
    if not l_code or not entries:
        return 0
    path = os.path.join(get_data_dir(mw_ref), _UI_I18N_CACHE_FILENAME)
    with _UI_I18N_LOCK:
        cur = load_ui_i18n_cache(mw_ref=mw_ref)
        bucket = cur.setdefault(l_code, {})
        wrote = 0
        for k, v in entries.items():
            ks = str(k or "").strip()
            vs = str(v or "").strip()
            if ks and vs:
                bucket[ks] = vs
                wrote += 1
        if wrote > 0:
            try:
                os.makedirs(os.path.dirname(path), exist_ok=True)
            except Exception:
                pass
            tmp = f"{path}.tmp"
            try:
                with open(tmp, "w", encoding="utf-8") as fh:
                    json.dump({"version": 1, "langs": cur}, fh, ensure_ascii=False, indent=2)
                os.replace(tmp, path)
            except Exception:
                try:
                    if os.path.exists(tmp):
                        os.remove(tmp)
                except Exception:
                    pass
        return wrote
