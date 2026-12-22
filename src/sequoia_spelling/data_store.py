"""Profile-scoped user data storage decoupled from the addon code directory."""

from __future__ import annotations

if __package__:
    from . import desk_log as diag
else:
    import desk_log as diag

from contextlib import contextmanager
import math
import datetime
import hashlib
import html
import json
import os
import re
import shutil
import tempfile
import threading
import time
from typing import Any

try:
    import orjson
except ImportError:
    orjson = None


if os.name == "nt":
    import ctypes
    from ctypes import wintypes
    _kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    _kernel.CreateFileW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                    ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
    _kernel.CreateFileW.restype = wintypes.HANDLE
    _kernel.GetFileInformationByHandleEx.argtypes = (wintypes.HANDLE, ctypes.c_int,
                                                     ctypes.c_void_p, wintypes.DWORD)
    _kernel.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
    _kernel.CreateMutexW.restype = wintypes.HANDLE
    _kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    _kernel.WaitForSingleObject.restype = wintypes.DWORD
    _kernel.ReleaseMutex.argtypes = _kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
else:
    _local_guards = tuple(threading.RLock() for _ in range(64))


@contextmanager
def record_guard(path):
    """Serialize cooperating writers per file in this Windows session. No lock files."""
    key = os.path.normcase(os.path.abspath(path))
    if os.name != "nt":
        with _local_guards[hash(key) % len(_local_guards)]:
            yield True
        return
    name = "Local\\AntiemptyDesk-" + hashlib.sha256(os.fsencode(key)).hexdigest()
    handle = _kernel.CreateMutexW(None, False, name)
    acquired = False
    try:
        # WAIT_ABANDONED also transfers ownership. Always validate the JSON on read.
        acquired = bool(handle) and _kernel.WaitForSingleObject(handle, 200) in (0, 128)
        if not acquired:
            diag.warn("storage.publish", error=True)
        yield acquired
    finally:
        if handle:
            if acquired:
                _kernel.ReleaseMutex(handle)
            _kernel.CloseHandle(handle)


def _finite_float(token):
    value = float(token)
    if not math.isfinite(value):
        raise ValueError("non-finite number")
    return value


def read_record_json(fh):
    return json.load(fh, parse_constant=_finite_float, parse_float=_finite_float)


def write_record_json(path, payload):
    """Keep the existing JSON schema and publish only complete files."""
    try:
        encoded = orjson.dumps(payload) if orjson is not None else None
    except TypeError:
        encoded = None
    if encoded is None:
        encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    parent = os.path.dirname(os.path.abspath(path))
    if not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    temp = tempfile.NamedTemporaryFile(dir=parent, suffix=".tmp", delete=False)
    try:
        with temp:
            temp.write(encoded)
        # Windows readers can briefly deny rename. Retry only sharing/access
        # conflicts, keeping the same complete temporary file.
        for attempt in range(3):
            try:
                os.replace(temp.name, path)
                break
            except PermissionError as exc:
                if attempt == 2 or getattr(exc, "winerror", None) not in (5, 32, 33):
                    raise
                time.sleep(.005 * (attempt + 1))
    except OSError:
        diag.warn("storage.publish", error=True)
        try:
            os.unlink(temp.name)
        except FileNotFoundError:
            pass
        raise


ADDON_DIR = os.path.dirname(__file__)
_DEFAULT_STUDY_HISTORY_PATH = os.path.join(ADDON_DIR, "study_history.json")
_STUDY_HISTORY_PATH = _DEFAULT_STUDY_HISTORY_PATH
MAX_STUDY_HISTORY_ENTRIES = 2000
_HIST_LOCK = threading.RLock()
_HIST_MEM_PATH: str = ""
_HIST_MEM_MTIME: tuple[int, int, int, int] | None = None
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
                # A temporarily unwritable profile must never redirect writes to the shared add-on.
                try:
                    if not os.path.isdir(data_dir):
                        os.makedirs(data_dir, exist_ok=True)
                except OSError:
                    diag.warn("storage.directory")
                return data_dir
        except Exception:
            diag.warn("storage.profile")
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
        if parent and not os.path.isdir(parent):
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
            diag.warn("storage.legacy")
            return target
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
        _HIST_MEM_MTIME = None
        _HIST_MEM_ENTRIES = None


def _file_stamp(path):
    try:
        st = os.stat(path)
    except FileNotFoundError:
        return None
    changed = st.st_ctime_ns
    if os.name == "nt":
        # Windows st_ctime is creation time. FILE_BASIC_INFO.ChangeTime also
        # changes on in-place restores that preserve size and LastWriteTime.
        # FILE_READ_ATTRIBUTES, share read/write/delete, OPEN_EXISTING.
        handle = _kernel.CreateFileW(os.fspath(path), 0x80, 7, None, 3, 0, None)
        if handle != ctypes.c_void_p(-1).value:
            try:
                basic = (ctypes.c_int64 * 5)()
                if _kernel.GetFileInformationByHandleEx(handle, 0, basic, ctypes.sizeof(basic)):
                    changed = basic[3]
            finally:
                _kernel.CloseHandle(handle)
    return st.st_ino, st.st_mtime_ns, st.st_size, changed


def _read_study_history_raw(mw_ref: Any = None, *, strict=False, limit=0, path=None) -> list[dict[str, Any]]:
    global _HIST_MEM_PATH, _HIST_MEM_MTIME, _HIST_MEM_ENTRIES
    path = path or _study_history_path(mw_ref)
    with _HIST_LOCK:
        try:
            sig = _file_stamp(path)
            if sig is None:
                invalidate_study_history_cache_mem()
                return []
            if _HIST_MEM_ENTRIES is not None and _HIST_MEM_PATH == path and _HIST_MEM_MTIME == sig:
                if strict:
                    return _HIST_MEM_ENTRIES[:]
                rows = _HIST_MEM_ENTRIES[-limit:] if limit > 0 else _HIST_MEM_ENTRIES
                return [dict(e) for e in rows]
            with open(path, "r", encoding="utf-8") as fh:
                data = read_record_json(fh)
            if isinstance(data, dict):
                version = data.get("version", 1)
                if type(version) is not int or version != 1:
                    raise ValueError("Unsupported study history version")
            entries = data.get("entries") if isinstance(data, dict) else data
            if isinstance(entries, list):
                cleaned = [dict(e) for e in entries if isinstance(e, dict) and isinstance(e.get("word"), str) and e["word"].strip()]
                if len(cleaned) != len(entries):
                    # Display intact rows, but never cache a lossy projection for a later write.
                    if strict:
                        raise ValueError("Malformed history entry")
                    return cleaned[-limit:] if limit > 0 else cleaned
                _HIST_MEM_PATH = path
                _HIST_MEM_MTIME = sig
                _HIST_MEM_ENTRIES = cleaned
                rows = cleaned[-limit:] if limit > 0 else cleaned
                return [dict(e) for e in rows]
            raise ValueError("Invalid study history")
        except Exception:
            diag.warn("history.read")
            if strict:
                raise
        return []


def _write_study_history_raw(entries: list[dict[str, Any]], mw_ref: Any = None, *, path=None) -> bool:
    global _HIST_MEM_PATH, _HIST_MEM_MTIME, _HIST_MEM_ENTRIES
    with _HIST_LOCK:
        try:
            path = path or _study_history_path(mw_ref)
            trimmed = entries[-MAX_STUDY_HISTORY_ENTRIES:]
            write_record_json(path, {"version": 1, "entries": trimmed})
            _HIST_MEM_ENTRIES = None
            _HIST_MEM_PATH = path
            try:
                _HIST_MEM_MTIME = _file_stamp(path)
            except OSError:
                invalidate_study_history_cache_mem()
                return True  # replacement has already succeeded
            # Append takes a shallow list snapshot under _HIST_LOCK. Cached rows
            # stay private and immutable. Public reads and append results are copies.
            _HIST_MEM_ENTRIES = trimmed
            return True
        except (OSError, ValueError, TypeError):
            diag.warn("history.write", error=True)
            return False


def load_study_history(limit: int = 0, mw_ref: Any = None) -> list[dict[str, Any]]:
    """Copy only the requested tail, newest first."""
    raw = _read_study_history_raw(mw_ref, limit=max(0, int(limit or 0)))
    raw.reverse()
    return raw


def history_snapshot(mw_ref=None):
    """Pair visible rows with the file revision they came from. None means read-only."""
    path = _study_history_path(mw_ref)
    with _HIST_LOCK:
        try:
            rows = _read_study_history_raw(path=path, strict=True)
            revision = (path, _HIST_MEM_MTIME)
            return [dict(row) for row in reversed(rows)], revision
        except (OSError, TypeError, ValueError, RecursionError):
            return list(reversed(_read_study_history_raw(path=path))), None


def history_category(row):
    """Classify recorded submissions, never infer unaided recall from a rating."""
    outcome = row.get("outcome")
    if outcome not in ("pass", "corrected"):
        return None
    mode = row.get("mode")
    if mode == "shadow":
        return "shadow"
    return outcome if mode in ("blind", "syllable", "context") else None


def correction_counts(rows, now):
    """Count submitted recall attempts only, excluding ratings and copy practice."""
    counts = [[0, 0], [0, 0]]
    for row in rows:
        if history_category(row) not in ("pass", "corrected"):
            continue
        try:
            age = now - float(row["ts"])
        except (KeyError, ValueError, TypeError, OverflowError):
            continue
        for days, pair in zip((7, 30), counts):
            if 0 <= age < days * 86400:
                pair[0] += row["outcome"] == "corrected"
                pair[1] += 1
    return counts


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
    path = _study_history_path(mw_ref)
    with record_guard(path) as acquired, _HIST_LOCK:
        if not acquired:
            return None
        try:
            entries = _read_study_history_raw(mw_ref, strict=True, path=path)
        except (OSError, ValueError, TypeError, RecursionError):
            return None
        if entries:
            last = entries[-1]
            try:
                recent = abs(now_ts - float(last.get("ts") or 0)) < 3.0
            except (ValueError, TypeError, OverflowError):
                recent = False
            if recent and all(last.get(k) == rec[k] for k in ("word", "mode", "lang", "cid", "deck", "outcome")):
                return dict(last)
        entries.append(rec)
        return dict(rec) if _write_study_history_raw(entries, mw_ref=mw_ref, path=path) else None


def clear_study_history(mw_ref: Any = None, *, expected=None) -> bool:
    """A stale window must never erase records it did not load."""
    path = _study_history_path(mw_ref)
    with record_guard(path) as acquired:
        if not acquired:
            return False
        try:
            if expected is None:
                _read_study_history_raw(path=path, strict=True)
            elif expected != (path, _file_stamp(path)):
                return False
        except (OSError, TypeError, ValueError, RecursionError):
            return False
        return _write_study_history_raw([], mw_ref=mw_ref, path=path)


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


_GLOSS_STAMP = None


def _read_translation_buckets(path):
    """Only absence means an empty cache. Leave damaged/newer files untouched."""
    try:
        fh = open(path, "rb")
    except FileNotFoundError:
        return {}
    with fh:
        raw = read_record_json(fh)
    if not isinstance(raw, dict) or type(raw.get("version", 1)) is not int or raw.get("version", 1) != 1:
        raise ValueError("unsupported translation cache")
    langs = raw.get("langs")
    if not isinstance(langs, dict) or not all(isinstance(b, dict) for b in langs.values()):
        raise ValueError("invalid translation buckets")
    return langs


def invalidate_gloss_cache_mem() -> None:
    """Reset in-memory gloss cache (e.g., on profile switch or test isolation)."""
    global _GLOSS_MEM_PATH, _GLOSS_MEM_DATA, _GLOSS_STAMP
    with _GLOSS_LOCK:
        _GLOSS_MEM_PATH = ""
        _GLOSS_MEM_DATA = {}
        _GLOSS_STAMP = None


def _load_gloss_store_locked(mw_ref: Any = None, *, writing=False, path=None):
    global _GLOSS_MEM_PATH, _GLOSS_MEM_DATA, _GLOSS_STAMP
    path = path or _gloss_cache_path(mw_ref)
    # Keep hot lookups free of stat calls. Recheck before merging after a restore.
    if not writing and _GLOSS_MEM_PATH == path:
        return path, _GLOSS_MEM_DATA
    try:
        stamp = _file_stamp(path)
        if _GLOSS_MEM_PATH == path and stamp == _GLOSS_STAMP:
            return path, _GLOSS_MEM_DATA
        loaded = _read_translation_buckets(path)
        for bucket in loaded.values():
            for rec in bucket.values():
                if not isinstance(rec, dict):
                    raise ValueError("invalid gloss record")
                for key in ("meaning", "example_tr", "src_hash"):
                    value = rec.get(key)
                    if value is None:
                        rec[key] = ""
                    elif not isinstance(value, str):
                        raise ValueError("invalid gloss field")
    except Exception:
        diag.warn("gloss.read")
        invalidate_gloss_cache_mem()
        return path, None if writing else {}
    _GLOSS_MEM_PATH, _GLOSS_MEM_DATA, _GLOSS_STAMP = path, loaded, stamp
    return path, loaded


def _save_gloss_store_locked(path: str, data: dict[str, dict[str, dict[str, str]]]) -> bool:
    global _GLOSS_STAMP
    try:
        if _file_stamp(path) != _GLOSS_STAMP:
            raise OSError("gloss changed during merge")
        write_record_json(path, {"version": 1, "langs": data})
    except Exception:
        diag.warn("gloss.write", error=True)
        return False
    try:
        _GLOSS_STAMP = _file_stamp(path)
    except OSError:
        invalidate_gloss_cache_mem()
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
    path = _gloss_cache_path(mw_ref)
    with record_guard(path) as acquired, _GLOSS_LOCK:
        if not acquired:
            return 0
        path, store = _load_gloss_store_locked(mw_ref, writing=True, path=path)
        if store is None:
            return 0
        bucket = store.get(l_code, {})
        changes = {}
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
            prev = changes.get(key) or bucket.get(key) or {}
            if sh and sh != prev.get("src_hash"):
                # A partial update must not relabel an old translation as fresh.
                prev = {}
            changes[key] = {
                "meaning": m_txt or str(prev.get("meaning") or ""),
                "example_tr": ex_txt or str(prev.get("example_tr") or ""),
                "src_hash": sh or str(prev.get("src_hash") or ""),
            }
            wrote += 1
        if not changes:
            return 0
        # Keep only the original records touched by this batch, including aliases.
        previous = {k: bucket.get(k) for k in changes}
        existed = l_code in store
        store[l_code] = bucket
        bucket.update(changes)
        if not _save_gloss_store_locked(path, store):
            for k, old in previous.items():
                if old is None:
                    bucket.pop(k, None)
                else:
                    bucket[k] = old
            if not existed:
                del store[l_code]
            return 0
        return wrote


def clear_gloss_cache(study_lang: str | None = None, mw_ref: Any = None) -> None:
    """Clear cached localized glosses for one study_lang or all languages."""
    path = _gloss_cache_path(mw_ref)
    with record_guard(path) as acquired, _GLOSS_LOCK:
        if not acquired:
            return
        path, store = _load_gloss_store_locked(mw_ref, writing=True, path=path)
        if store is None:
            return
        remaining = dict(store) if study_lang else {}
        if study_lang:
            remaining.pop(str(study_lang).strip(), None)
        if _save_gloss_store_locked(path, remaining):
            store.clear()
            store.update(remaining)


# ---------------------------------------------------------------------------
# Persisted Runtime UI i18n Sync Cache (ui_i18n_cache.json)
# ---------------------------------------------------------------------------
_UI_I18N_CACHE_FILENAME = "ui_i18n_cache.json"
_UI_I18N_LOCK = threading.RLock()


def load_ui_i18n_cache(mw_ref: Any = None) -> dict[str, dict[str, str]]:
    """Load persisted runtime UI translation overrides {lang_code: {key: text}}."""
    path = os.path.join(get_data_dir(mw_ref), _UI_I18N_CACHE_FILENAME)
    with _UI_I18N_LOCK:
        try:
            return _read_ui_overrides(path)
        except Exception:
            diag.warn("translations.read")
            return {}


def _read_ui_overrides(path):
    langs = _read_translation_buckets(path)
    for entries in langs.values():
        if not all(isinstance(v, str) for v in entries.values()):
            raise ValueError("invalid translation entry")
    return {lang: {k: v for k, v in entries.items() if k and v.strip()}
            for lang, entries in langs.items()}


def save_ui_i18n_cache(lang_code: str, entries: dict[str, str], mw_ref: Any = None) -> int:
    """Report only entries actually published."""
    l_code = str(lang_code or "").strip()
    if not l_code or not entries:
        return 0
    path = os.path.join(get_data_dir(mw_ref), _UI_I18N_CACHE_FILENAME)
    with record_guard(path) as acquired, _UI_I18N_LOCK:
        if not acquired:
            return 0
        try:
            cur = _read_ui_overrides(path)
        except Exception:
            diag.warn("translations.read")
            return 0
        bucket = cur.setdefault(l_code, {})
        wrote = 0
        for k, v in entries.items():
            ks = str(k or "").strip()
            vs = str(v or "").strip()
            if ks and vs:
                bucket[ks] = vs
                wrote += 1
        if wrote:
            try:
                write_record_json(path, {"version": 1, "langs": cur})
            except Exception:
                diag.warn("translations.write", error=True)
                return 0
        return wrote
