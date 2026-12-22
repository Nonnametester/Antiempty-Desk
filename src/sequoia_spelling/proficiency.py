"""FSRS-6 anchored 3-dimensional word mastery (Reading, Spelling, Listening/Speaking) & adaptive profile."""

from __future__ import annotations

import json
from functools import wraps
from contextvars import ContextVar
import math
import os
import re
import time
from typing import Any

if __package__:
    from . import desk_log as diag
    from . import data_store, deck_registry, i18n, languages
else:
    import desk_log as diag
    import data_store
    import deck_registry
    import i18n
    import languages

_DEFAULT_PROFICIENCY_PATH = os.path.join(os.path.dirname(__file__), "proficiency.json")
_PROFICIENCY_PATH = _DEFAULT_PROFICIENCY_PATH
_cache_path: str = ""
_cache_mtime: tuple[int, int, int, int] | None = None
_cache_data: dict[str, Any] | None = None

_IRREGULAR_PATTERNS: tuple[tuple[str, float], ...] = (
    (r"ough|augh|eigh", 0.22),
    (r"^(kn|gn|wr|ps|pn|rh)", 0.14),
    (r"(mb|mn|bt|pt|gm)$", 0.14),
    (r"bt|pt|gm|gn|sc[eiy]|ph|gh|ch", 0.08),
    (r"(gue|que)$|eau|ois|eur|y[bcdfghjklmnpqrstvwxz]e", 0.12),
    (r"(rr|cc|mm|nn|pp|ss|tt|ll|ff|gg)", 0.06),
)


def _empty_store() -> dict[str, Any]:
    return {
        "words": {},
        "phrases": {"count": 0, "good": 0, "ts": 0.0},
        "cal": {"r_to_l": 1.0, "r_to_s": 1.0, "s_to_l": 1.0},
        "last_advice": {"key": "", "ts": 0.0},
    }


def invalidate_profile_cache():
    global _cache_data, _cache_path, _cache_mtime
    _cache_data = None
    _cache_path = ""
    _cache_mtime = None


def _active_proficiency_path() -> str:
    return data_store.resolve_data_file("proficiency.json", _PROFICIENCY_PATH, _DEFAULT_PROFICIENCY_PATH)


class _UnreadableProfile(dict):
    """Allow display defaults without overwriting an unreadable profile."""


_transaction_path = ContextVar("mastery_path", default=None)


def _serialized_event(fn):
    @wraps(fn)
    def guarded(*args, **kwargs):
        path = _active_proficiency_path()
        with data_store.record_guard(path) as acquired:
            if acquired:
                token = _transaction_path.set(path)
                try:
                    return fn(*args, **kwargs)
                except Exception:
                    invalidate_profile_cache()
                    raise
                finally:
                    _transaction_path.reset(token)
        return _commit_observations(_UnreadableProfile())

    return guarded


def _validate_scores(record):
    for key in ("r", "s", "l", "ts_r", "ts_s", "ts_l", "attempt_at", "independent_at"):
        if key in record and not math.isfinite(float(record[key])):
            raise ValueError("invalid mastery value")
    for key in ("obs_r", "obs_s", "obs_l", "err_r", "err_s", "err_l"):
        if key in record:
            int(record[key])


def load_proficiency() -> dict[str, Any]:
    """Load persisted 3D word proficiency profile with mtime caching."""
    global _cache_path, _cache_mtime, _cache_data
    base = _empty_store()
    path = _transaction_path.get() or _active_proficiency_path()
    try:
        mtime = data_store._file_stamp(path)
        if mtime is None:
            invalidate_profile_cache()
            return base
        if _cache_data is not None and _cache_path == path and mtime == _cache_mtime:
            return _cache_data
        with open(path, "r", encoding="utf-8") as fh:
            raw = data_store.read_record_json(fh)
        if (not isinstance(raw, dict) or not isinstance(raw.get("words", {}), dict)
                or type(raw.get("version", 1)) is not int or raw.get("version", 1) != 1):
            diag.warn("mastery.invalid")
            return _UnreadableProfile(base)
        if isinstance(raw.get("words"), dict):
            words = raw["words"]
            if any(not isinstance(item, dict) for item in words.values()):
                base["words"] = {k:v for k,v in words.items() if isinstance(v,dict)}
                diag.warn("mastery.invalid")
                return _UnreadableProfile(base)
            for item in words.values():
                decks = item.get("decks", {})
                if not isinstance(decks, dict) or any(
                    not isinstance(d, dict) or not isinstance(d.get("cards", {}), dict)
                    or any(not isinstance(c, dict) for c in d.get("cards", {}).values())
                    for d in decks.values()
                ):
                    diag.warn("mastery.invalid")
                    return _UnreadableProfile(base)
                _validate_scores(item)
                for deck in decks.values():
                    _validate_scores(deck)
                    for card in deck.get("cards", {}).values():
                        _validate_scores(card)
            base["words"] = words
        if "version" in raw:
            base["version"] = raw["version"]
        # Optional evidence is validated separately so an old or malformed window
        # cannot invalidate the user's existing mastery records.
        for field in ("attempts", "language_cal", "task_history", "delayed"):
            values = raw.get(field)
            if not isinstance(values, dict):
                continue
            for lang, groups in values.items():
                if lang not in languages.SUPPORTED_LANGS or not isinstance(groups, dict):
                    continue
                if field == "language_cal":
                    clean = {key:val for key,val in groups.items() if key in base["cal"]
                             and isinstance(val,(float,int)) and .65 <= val <= 1.35}
                else:
                    valid = ("short","medium","long") if field in ("attempts","delayed") else ("blind","context","syllable")
                    clean = {key:dict([(w,b) for w,b in items.items() if isinstance(b,bool)][-64:])
                             for key,items in groups.items() if key in valid and isinstance(items,dict)}
                base.setdefault(field, {})[lang] = clean
        if isinstance(raw.get("phrases"), dict):
            int(raw["phrases"].get("count", 0))
            if not math.isfinite(float(raw["phrases"].get("good", 0))):
                raise ValueError("invalid phrase count")
            base["phrases"].update(raw["phrases"])
        if isinstance(raw.get("cal"), dict):
            for k in ("r_to_l", "r_to_s", "s_to_l"):
                if k in raw["cal"]:
                    try:
                        value = float(raw["cal"][k])
                    except (TypeError, ValueError, OverflowError):
                        continue
                    if .65 <= value <= 1.35:
                        base["cal"][k] = value
        if isinstance(raw.get("last_advice"), dict):
            base["last_advice"].update(raw["last_advice"])
        _cache_path = path
        _cache_mtime = mtime
        _cache_data = base
    except Exception:
        diag.warn("mastery.read")
        return _UnreadableProfile(base)
    return base


def save_proficiency(data: dict[str, Any]) -> bool:
    """Keep the last committed profile authoritative if saving fails."""
    global _cache_path, _cache_mtime, _cache_data
    if isinstance(data, _UnreadableProfile):
        return False
    try:
        path = _active_proficiency_path()
        if _transaction_path.get() not in (None, path):
            raise OSError("profile changed")
        data_store.write_record_json(path, data)
        _cache_path = path
        try:
            _cache_mtime = data_store._file_stamp(path)
        except OSError:
            invalidate_profile_cache()
            return True
        _cache_data = data
        return True
    except (OSError, TypeError, ValueError):
        diag.warn("mastery.write", error=True)
        _cache_data = None
        return False


def _commit_observations(data):
    if save_proficiency(data):
        return data
    # Reload after a failed write so an unsaved observation cannot affect the next task.
    if __package__:
        try:
            from . import _toast
            _toast(i18n.tr("record_write_error"), period=4500, kind="warn")
        except Exception:
            pass
    return load_proficiency()


def fsrs_retrievability(elapsed_days: float, stability: float, decay: float = 0.154) -> float:
    """Exact Anki FSRS-6 power-law forgetting curve: R(t) = (1 + factor * t / S)^(-decay)."""
    t = float(elapsed_days)
    if t <= 0.0:
        return 1.0
    s = max(0.25, float(stability))
    dec = max(0.05, min(0.8, float(decay or 0.154)))
    factor = (0.9 ** (-1.0 / dec)) - 1.0
    return max(0.0, min(1.0, (1.0 + factor * t / s) ** (-dec)))


def fsrs_maturity(
    stability: float,
    difficulty: float = 5.0,
    ivl: int = 0,
    lapses: int = 0,
) -> float:
    """Map FSRS-6 Stability, Difficulty, and Lapses onto a 0..100 baseline memory maturity (~83 at 21d)."""
    s = float(stability or 0.0)
    if s <= 0.0 and int(ivl or 0) > 0:
        s = float(ivl)
    if s <= 0.0:
        return 0.0
    base = 100.0 * (1.0 - math.exp(-s / 14.0))
    d_val = float(difficulty or 5.0)
    d_factor = max(0.70, min(1.06, 1.0 - 0.03 * max(0.0, d_val - 5.0)))
    l_factor = max(0.72, 1.0 - 0.04 * max(0, int(lapses or 0)))
    return max(0.0, min(100.0, base * d_factor * l_factor))


def analyze_word_traits(word: str, lang: str = "en") -> tuple[float, float]:
    """Return (ortho_regularity 0.35..0.95, length_complexity 0..1) from language-aware spelling rules."""
    clean = "".join(ch for ch in str(word or "").strip().lower() if ch.isalpha())
    if not clean:
        return 0.85, 0.0
    eff_lang = lang if lang in languages.SUPPORTED_LANGS else (languages.detect_text_language(word) or "en")
    if eff_lang == "en":
        reg = 0.90
        for pat, pen in _IRREGULAR_PATTERNS:
            if re.search(pat, clean):
                reg -= pen
        if len(clean) >= 9 and not re.search(r"(tion|sion|ment|ness|able|ible|less|ful|ing|ous|ity)$", clean):
            reg -= 0.06
    else:
        base_reg = float(languages.get_lang_meta(eff_lang).get("base_reg", 0.82))
        reg = base_reg
        if eff_lang == "fr" and re.search(r"(eaux|eux|oix|gn|ph|th|ç)", clean):
            reg -= 0.06
    ortho_regularity = max(0.35, min(0.95, round(reg, 3)))
    length_complexity = max(0.0, min(1.0, (len(clean) - 4) / 10.0))
    return ortho_regularity, length_complexity


def _extract_card_fsrs(card: Any) -> tuple[float, float, float, int, int, int]:
    """Extract (stability, difficulty, decay, lrt, ivl, lapses) from Anki Card object."""
    s, d, dec, lrt, ivl, lapses = 4.0, 5.0, 0.154, 0, 0, 0
    if card is None:
        return s, d, dec, lrt, ivl, lapses
    try:
        ivl = max(0, int(getattr(card, "ivl", 0) or 0))
        lapses = max(0, int(getattr(card, "lapses", 0) or 0))
        ms = getattr(card, "memory_state", None)
        if ms is not None:
            s = max(0.25, float(getattr(ms, "stability", s) or s))
            d = float(getattr(ms, "difficulty", d) or d)
            dec = float(getattr(ms, "decay", dec) or dec)
    except Exception:
        pass
    return s, d, dec, lrt, ivl, lapses


def _word_key(word: str, lang: str = "en") -> str:
    text = str(word or "").strip().lower()
    # Original unqualified records remain readable via the English compatibility path.
    return f"{lang}\x1f{text}" if text and lang in languages.SUPPORTED_LANGS and lang != "en" else text


def _deck_word_lang(col, did, word, cache):
    from types import SimpleNamespace
    script = languages.detect_script_or_lang(word)
    if script in ("ru", "ar", "ja", "ko"):
        return script
    if did not in cache:
        cache[did] = languages.resolve_card_language(col, card=SimpleNamespace(did=did), primary_text="")
    if script == "zh":
        return "ja" if cache[did] == "ja" else "zh"
    return cache[did] if cache[did] != "en" else (languages.detect_text_language(word) or "en")


def _calibration(data, lang):
    if lang == "en":
        return data.setdefault("cal", {})
    return data.setdefault("language_cal", {}).setdefault(lang, {})


def _band(word):
    n = sum(c.isalpha() for c in word)
    return "short" if n <= 5 else "medium" if n <= 8 else "long"


def _observe_attempt(data, lang, word, success, mode=None):
    # Bound each window and replace repeats so a drill cannot dominate the sample.
    key = word.strip().lower()
    def remember(field, group):
        window = data.setdefault(field, {}).setdefault(lang, {}).setdefault(group, {})
        window.pop(key, None)
        window[key] = bool(success)
        while len(window) > 64:
            window.pop(next(iter(window)))
    remember("attempts", _band(word))
    if mode in ("blind", "syllable", "context"):
        remember("task_history", mode)


def _deck_id(card):
    return str(getattr(card, "odid", 0) or getattr(card, "did", 0) or "")


def _local_record(rec, did):
    # Keep legacy evidence until the first explicitly scoped observation.
    scopes = (rec or {}).get("decks")
    if not did or not isinstance(scopes, dict) or not scopes:
        return rec
    item = scopes.get(str(did))
    return item if isinstance(item, dict) else {}


def _card_record(local, cid, *, create=False):
    """Store the first card inline. Keep legacy aggregates unassigned."""
    if not cid or not isinstance(local, dict):
        return local
    key = str(cid)
    if local.get("owner") == key:
        return local
    if not local and create:
        local.update(_ensure_word_rec({}, key))
        local["owner"] = key
        return local
    if create:
        return _ensure_word_rec({"words": local.setdefault("cards", {})}, key)
    if "cards" not in local and "owner" not in local:
        return local
    return local.get("cards", {}).get(key, {})


def _study_record(data, word, lang, card):
    local = _local_record(data["words"].get(_word_key(word, lang)), _deck_id(card))
    return _card_record(local, getattr(card, "id", None)) or {}


def pending_retry(rec, now):
    previous = rec.get("attempt_at", rec.get("independent_at"))
    return (isinstance(previous, (int, float)) and now - previous < 900
            and rec.get("retry_pending") is True)


def _track_confusion(rec, peer, independent, now):
    # Directed, bounded evidence. Only validated collection IDs are persisted.
    pairs = rec.get("confusions", {})
    if not isinstance(pairs, dict):
        pairs = {}
    if peer:
        key = str(peer)
        old = pairs.get(key, {})
        hits = old.get("hits", 0) if isinstance(old, dict) else 0
        pairs[key] = {"hits": hits + 1 if isinstance(hits, int) else 1, "at": now, "clean": 0}
    elif independent:
        for item in pairs.values():
            if isinstance(item, dict) and isinstance(item.get("clean"), int):
                item["clean"] += 1
    if pairs:
        rec["confusions"] = dict(sorted(
            ((k,v) for k,v in pairs.items() if isinstance(v,dict)
             and isinstance(v.get("at"), (int,float)) and isinstance(v.get("hits"), int)
             and isinstance(v.get("clean"), int) and v["clean"] < 2),
            key=lambda kv: kv[1]["at"])[-4:])


def _delayed_attempt(data, rec, lang, word, passed, now):
    # Only the first independent answer after a 20–48 h gap counts.
    prev = rec.get("independent_at")
    rec["independent_at"] = now
    if not isinstance(prev, (float,int)) or not 20*3600 <= now-prev <= 48*3600:
        return
    window = data.setdefault("delayed",{}).setdefault(lang,{}).setdefault(_band(word),{})
    key = word.strip().lower()
    window.pop(key,None)
    window[key] = bool(passed)
    while len(window)>64:
        window.pop(next(iter(window)))


def _retention_adjustment(data, lang, word):
    sample = data.get("delayed",{}).get(lang,{}).get(_band(word),{})
    if len(sample)<8:
        return 0.
    rate = (sum(sample.values())+2)/(len(sample)+4)
    return max(-.18,min(.04,(rate-.75)*.35))


def _task_ready(data, lang, mode):
    """Do not escalate on a handful of answers or punish one failed drill."""
    history = data.get("task_history", {}).get(lang, {}).get(mode, {})
    return len(history) < 8 or (sum(history.values())+2)/(len(history)+4) >= .55


def _first_task(data, lang, word, audio, cfg):
    return _first_decision(data, lang, word, audio, cfg)[0]


def _first_decision(data, lang, word, audio, cfg):
    """Only attribute a changed task to delayed recall if it crossed a mode boundary."""
    if cfg.get("_lighter"):
        return "shadow", "why_light"
    if cfg.get("smart_guided"):
        return "shadow", "why_new"
    window = data.get("attempts", {}).get(lang, {}).get(_band(word), {})
    if len(window) < 12:
        return "shadow", "why_sparse"
    regularity, length = analyze_word_traits(word, lang)
    base = (sum(window.values()) + 2) / (len(window) + 4)
    adjustment = _retention_adjustment(data, lang, word)
    penalty = max(0, .8 - regularity) * .35 + length * .08

    def select(confidence):
        if confidence >= .82 and audio and not cfg.get("smart_focus") and _task_ready(data, lang, "blind"):
            return "blind"
        if confidence >= .67:
            return "syllable" if audio else "off"
        return "shadow"

    mode = select(base + adjustment - penalty)
    if adjustment and mode != select(base - penalty):
        return mode, "why_delayed_help" if adjustment < 0 else "why_delayed_challenge"
    return mode, "why_new"


def _recall_counts(data, field):
    """Expose aggregates only, including zero successes. Do not join independent windows."""
    return {lang: {band: {"correct": sum(win.values()), "total": len(win)}
                   for band, win in groups.items() if win}
            for lang, groups in data.get(field, {}).items() if any(groups.values())}


def _ensure_word_rec(data: dict[str, Any], wkey: str) -> dict[str, Any]:
    words = data.setdefault("words", {})
    rec = words.get(wkey)
    if not isinstance(rec, dict):
        rec = {
            "r": 0.0,
            "s": 0.0,
            "l": 0.0,
            "obs_r": 0,
            "obs_s": 0,
            "obs_l": 0,
            "ts_r": 0.0,
            "ts_s": 0.0,
            "ts_l": 0.0,
            "err_r": 0,
            "err_s": 0,
            "err_l": 0,
        }
        words[wkey] = rec
    return rec


def _decayed_axis(rec: dict[str, Any], axis: str, now_ts: float, stability: float, decay: float) -> float:
    obs = int(rec.get(f"obs_{axis}", 0) or 0)
    if obs <= 0:
        return 0.0
    val = float(rec.get(axis, 0.0) or 0.0)
    last_ts = float(rec.get(f"ts_{axis}", 0.0) or 0.0)
    if last_ts <= 0.0 or now_ts <= last_ts:
        return max(0.0, min(100.0, val))
    elapsed_days = (now_ts - last_ts) / 86400.0
    ret = fsrs_retrievability(elapsed_days, max(4.0, float(stability)), decay)
    # Soft retention drift toward 35 baseline if unreviewed for a long time
    return max(0.0, min(100.0, val * (0.35 + 0.65 * ret)))


def _apply_axis_delta(
    rec: dict[str, Any],
    axis: str,
    delta: float,
    stability: float,
    decay: float,
    soft_cap: float = 100.0,
    now_ts: float | None = None,
    is_primary: bool = True,
) -> None:
    now = now_ts if now_ts is not None else time.time()
    obs_key = f"obs_{axis}"
    ts_key = f"ts_{axis}"
    err_key = f"err_{axis}"
    obs = int(rec.get(obs_key, 0) or 0)
    streak = int(rec.get(err_key, 0) or 0)
    eff_delta = float(delta)
    if is_primary:
        if eff_delta < 0:
            # Continuous escalation on repeated failures of the same skill axis
            eff_delta = eff_delta * (1.0 + 0.25 * min(4, streak))
            rec[err_key] = min(8, streak + 1)
        elif eff_delta > 0:
            rec[err_key] = max(0, streak - 1)
    if obs <= 0:
        # Anchor initial observation realistically to FSRS stability instead of a flat 48% midpoint
        # so brand-new words (~20-35%) clearly separate from consolidating (~55-75%) and mature (~80-96%) words.
        init_anchor = min(55.0, 18.0 + 0.45 * fsrs_maturity(stability))
        new_val = init_anchor + eff_delta
    else:
        cur = _decayed_axis(rec, axis, now, stability, decay)
        if eff_delta >= 0:
            new_val = cur + eff_delta * (1.0 - 0.25 * (cur / 100.0))
        else:
            new_val = cur + eff_delta
    # Copying can reinforce a weak skill, but should never clamp a stronger
    # independent spelling score down to the copy ceiling.
    ceiling = max(float(soft_cap), cur) if obs > 0 and eff_delta >= 0 else float(soft_cap)
    rec[axis] = round(max(0.0, min(ceiling, new_val)), 2)
    rec[obs_key] = obs + 1
    rec[ts_key] = round(now, 2)


def _calibrate_transfer(cal: dict[str, Any], rec: dict[str, Any], updated_axis: str, passed: bool) -> None:
    """Adapt cross-skill priors online when empirical test/review contradicts prior transfer."""
    step_up, step_dn = 0.03, 0.05
    if updated_axis == "l":
        if int(rec.get("obs_r", 0)) > 0 and float(rec.get("r", 0.0)) >= 65.0:
            v = float(cal.get("r_to_l", 1.0)) + (step_up if passed else -step_dn)
            cal["r_to_l"] = round(max(0.65, min(1.35, v)), 4)
        if int(rec.get("obs_s", 0)) > 0 and float(rec.get("s", 0.0)) >= 65.0:
            v = float(cal.get("s_to_l", 1.0)) + (step_up if passed else -step_dn)
            cal["s_to_l"] = round(max(0.65, min(1.35, v)), 4)
    elif updated_axis == "s":
        if int(rec.get("obs_r", 0)) > 0 and float(rec.get("r", 0.0)) >= 65.0:
            v = float(cal.get("r_to_s", 1.0)) + (step_up if passed else -step_dn)
            cal["r_to_s"] = round(max(0.65, min(1.35, v)), 4)


def _apply_study_to_record(
    data: dict[str, Any],
    word: str,
    mode: str,
    outcome: str | None = None,
    ease: int | None = None,
    card: Any = None,
    weight: float = 1.0,
    lang: str = "en",
) -> None:
    wkey = _word_key(word, lang)
    if not wkey:
        return
    w = max(0.1, float(weight))
    s, dec_d, dec, _lrt, ivl, _lps = _extract_card_fsrs(card)
    stab = max(s, float(ivl) if ivl > 0 else 4.0)
    rec = _ensure_word_rec(data, wkey)
    cal = _calibration(data, lang)
    now = time.time()

    # Assisted attempts reuse the existing copying ceiling. They cannot
    # lower a higher independent score or reach mastery by repetition.
    spelling_cap = 65.0 if outcome == "corrected" else 100.0
    ease_map_off = {4: 16.0, 3: 12.0, 2: 3.0, 1: -16.0}
    ease_map_listen = {4: 18.0, 3: 14.0, 2: 3.0, 1: -16.0}

    if mode == "off":
        delta = ease_map_off.get(int(ease or 3), 10.0) * w
        _apply_axis_delta(rec, "r", delta, stab, dec, now_ts=now)
    elif mode == "listen":
        delta = ease_map_listen.get(int(ease or 3), 10.0) * w
        _apply_axis_delta(rec, "l", delta, stab, dec, now_ts=now)
        _calibrate_transfer(cal, rec, "l", int(ease or 3) in (3, 4))
    elif mode == "syllable":
        sp_map = {"pass": 18.0, "corrected": 6.0, "fail": -14.0}
        sd = sp_map.get(str(outcome or "pass"), 6.0) * w
        _apply_axis_delta(rec, "s", sd, stab, dec, soft_cap=spelling_cap, now_ts=now)
        _apply_axis_delta(rec, "l", sd * 0.35, stab, dec, soft_cap=spelling_cap, now_ts=now, is_primary=False)
        if outcome != "corrected":
            _calibrate_transfer(cal, rec, "s", outcome == "pass")
    elif mode == "context":
        sd = {"pass":20.0, "corrected":6.0, "fail":-15.0}.get(str(outcome),0.0)*w
        _apply_axis_delta(rec, "s", sd, stab, dec, soft_cap=spelling_cap, now_ts=now)
        _apply_axis_delta(rec, "r", sd*0.3, stab, dec, soft_cap=spelling_cap, now_ts=now, is_primary=False)
    elif mode == "blind":
        sp_map = {"pass": 24.0, "corrected": 7.0, "fail": -16.0}
        sd = sp_map.get(str(outcome or "pass"), 7.0) * w
        _apply_axis_delta(rec, "s", sd, stab, dec, soft_cap=spelling_cap, now_ts=now)
        _apply_axis_delta(rec, "l", sd * 0.45, stab, dec, soft_cap=spelling_cap, now_ts=now, is_primary=False)
        if outcome != "corrected":
            _calibrate_transfer(cal, rec, "s", outcome == "pass")
    elif mode == "shadow":
        sp_map = {"pass": 12.0, "corrected": 5.0, "fail": -10.0}
        sd = sp_map.get(str(outcome or "pass"), 5.0) * w
        _apply_axis_delta(rec, "s", sd, stab, dec, soft_cap=65.0, now_ts=now)
        _apply_axis_delta(rec, "r", sd * 0.35, stab, dec, soft_cap=75.0, now_ts=now, is_primary=False)


@_serialized_event
def record_study_event(
    word: str,
    mode: str,
    outcome: str | None = None,
    ease: int | None = None,
    card: Any = None,
    weight: float = 1.0,
    error_kind: str = "",
    lang: str = "en",
    peer_id: int = 0,
) -> dict[str, Any]:
    data = load_proficiency()
    key = _word_key(word, lang)
    total = rec = _ensure_word_rec(data, key)
    did = _deck_id(card)
    if did:
        local = total.setdefault("decks", {}).setdefault(did, {})
        rec = _card_record(local, getattr(card, "id", None), create=True)
    now = time.time()
    spelling = mode in ("blind", "context", "syllable") and outcome in ("pass", "corrected", "fail")
    # After clock rollback re-anchor on this attempt, never promote it.
    retry = spelling and pending_retry(rec, now)
    credit = "corrected" if retry and outcome == "pass" else outcome
    for profile in ([data, {"words": {key: rec}}] if did else [data]):
        _apply_study_to_record(profile, word, mode=mode, outcome=credit, ease=ease,
                               card=card, weight=weight, lang=lang)
    rec["lang"] = lang
    if spelling:
        prior = rec.get("attempt_at")
        independent = outcome == "pass" and not retry and (
            not isinstance(prior, (int, float)) or now - prior >= 900)
        _track_confusion(rec, peer_id if error_kind == "confuse" else 0, independent, now)
        rec["short_retry"] = retry
        if not retry or outcome != "pass":
            _observe_attempt(data, lang, word, outcome == "pass", mode)
        rec["attempt_at"] = now
        rec["retry_pending"] = retry or outcome != "pass"
        _delayed_attempt(data, rec, lang, word, outcome=="pass", now)
    elif mode in ("shadow", "listen", "off"):
        # Seeing the answer breaks the independent interval, even after a restart.
        rec.pop("independent_at", None)
    if mode in ("blind","context","syllable","shadow") and outcome in ("pass","fail","corrected"):
        rec["last_attempt"] = ("copy" if mode == "shadow" else
                               "hint" if outcome == "corrected" and not error_kind else outcome)
    if error_kind in ("drop","add","swap","sub","listen","confuse"):
        rec["last_error"] = error_kind
    elif ((mode in ("blind","context","syllable") and not retry and outcome == "pass" and rec.get("last_error") != "listen")
          or (mode == "listen" and ease in (3,4) and rec.get("last_error") == "listen")):
        rec.pop("last_error",None)
    return _commit_observations(data)


@_serialized_event
def record_phrase_event(phrase: str, ease: int, weight: float = 1.0) -> dict[str, Any]:
    """Record daily spoken-phrase listening/comprehension fluency in real time."""
    if not str(phrase or "").strip():
        return load_proficiency()
    data = load_proficiency()
    ph = data.setdefault("phrases", {"count": 0, "good": 0, "ts": 0.0})
    w = max(0.25, float(weight))
    ph["count"] = int(ph.get("count", 0)) + 1
    if int(ease or 0) in (3, 4):
        ph["good"] = round(float(ph.get("good", 0)) + w, 2)
    ph["ts"] = round(time.time(), 2)
    return _commit_observations(data)


@_serialized_event
def record_quiz_batch(
    results: list[dict[str, Any]],
    is_exam: bool = False,
    col: Any = None,
) -> dict[str, Any]:
    """Update Reading, Spelling, or Listening strictly per question type after quiz/exam submission."""
    data = load_proficiency()
    w = 1.25 if is_exam else 1.0
    now = time.time()

    r_deltas = {"correct": 18.0, "wrong": -16.0, "skipped": -8.0, "trap_caught": 22.0, "trap_failed": -28.0}
    l_deltas = {"correct": 22.0, "wrong": -16.0, "skipped": -8.0, "trap_caught": 25.0, "trap_failed": -28.0}
    s_deltas = {"correct": 24.0, "wrong": -16.0, "skipped": -10.0}
    bd_s_deltas = {"correct": 22.0, "wrong": -14.0, "skipped": -10.0}
    bd_l_deltas = {"correct": 20.0, "wrong": -14.0, "skipped": -10.0}

    for r in results:
        it = r.get("item") or {}
        word = str(it.get("word") or r.get("word") or "").strip()
        lang = it.get("lang") or r.get("lang") or "en"
        cal = _calibration(data, lang)
        wkey = _word_key(word, lang)
        if not wkey:
            continue
        rec = _ensure_word_rec(data, wkey)
        qtype = str(r.get("qtype") or it.get("qtype") or "en_to_cn")
        out = str(r.get("outcome", "skipped"))
        rec["lang"] = lang
        if qtype in ("dictation", "cn_to_en", "blind_dict") and out in ("correct", "wrong"):
            _observe_attempt(data, lang, word, out == "correct")
        stab = max(4.0, float(it.get("ivl", 0) or 4.0))
        dec = 0.154

        did = ""
        if col is not None and int(it.get("cid", 0) or 0) > 0:
            try:
                c_obj = col.get_card(int(it["cid"]))
                did = _deck_id(c_obj)
                s_c, _, dec_c, _, ivl_c, _ = _extract_card_fsrs(c_obj)
                stab = max(stab, s_c, float(ivl_c))
                dec = dec_c
            except Exception:
                diag.warn("mastery.quiz_card")

        def apply_quiz_scores(rec, cal):
            # Quiz feedback is another exposure, even when it has no deck.
            rec.pop("independent_at", None)
            if qtype in ("en_to_cn", "choice"):
                d_r = r_deltas.get(out, -8.0) * w
                _apply_axis_delta(rec, "r", d_r, stab, dec, now_ts=now)
            elif qtype == "blind_choice":
                d_l = l_deltas.get(out, -8.0) * w
                _apply_axis_delta(rec, "l", d_l, stab, dec, now_ts=now)
                _calibrate_transfer(cal, rec, "l", out in ("correct", "trap_caught"))
            elif qtype in ("cn_to_en", "dictation"):
                d_s = s_deltas.get(out, -10.0) * w
                _apply_axis_delta(rec, "s", d_s, stab, dec, now_ts=now)
                _apply_axis_delta(rec, "r", d_s * 0.25, stab, dec, now_ts=now, is_primary=False)
                _calibrate_transfer(cal, rec, "s", out == "correct")
            elif qtype == "blind_dict":
                ds = bd_s_deltas.get(out, -10.0) * w
                dl = bd_l_deltas.get(out, -10.0) * w
                _apply_axis_delta(rec, "s", ds, stab, dec, now_ts=now)
                _apply_axis_delta(rec, "l", dl, stab, dec, now_ts=now)
                passed_bd = out == "correct"
                _calibrate_transfer(cal, rec, "s", passed_bd)
                _calibrate_transfer(cal, rec, "l", passed_bd)

        apply_quiz_scores(rec, cal)
        if did:
            # Mirror the observation in the source deck. Language calibration
            # and attempt windows are global and must only advance once.
            if not isinstance(rec.get("decks"), dict):
                rec["decks"] = {}
            local = _card_record(rec["decks"].setdefault(did, {}), it["cid"], create=True)
            local["lang"] = lang
            apply_quiz_scores(local, {})

    return _commit_observations(data)


def evaluate_word_mastery(
    word: str,
    rec: dict[str, Any] | None = None,
    fsrs_state: tuple[float, float, float, int, int, int] = (0.0, 5.0, 0.154, 0, 0, 0),
    cal: dict[str, float] | None = None,
    now_ts: float | None = None,
    lang: str = "en",
) -> dict[str, Any]:
    """Compute Reading, Spelling, Listening, and Composite Mastery with asymmetric FSRS-anchored inference."""
    now = now_ts if now_ts is not None else time.time()
    rec = rec or {}
    cal_map = cal or {"r_to_l": 1.0, "r_to_s": 1.0, "s_to_l": 1.0}
    s, d, dec, lrt, ivl, lapses = fsrs_state

    fsrs_mat = fsrs_maturity(s, d, ivl, lapses)
    if lrt > 0 and now > float(lrt) and s > 0.0:
        fsrs_ret = fsrs_retrievability((now - float(lrt)) / 86400.0, s, dec)
    else:
        fsrs_ret = 1.0
    fsrs_base = fsrs_mat * (0.40 + 0.60 * fsrs_ret)

    eff_s = max(4.0, float(s or 0.0), float(ivl or 0))
    obs_r = int(rec.get("obs_r", 0) or 0)
    obs_s = int(rec.get("obs_s", 0) or 0)
    obs_l = int(rec.get("obs_l", 0) or 0)
    err_r = int(rec.get("err_r", 0) or 0)
    err_s = int(rec.get("err_s", 0) or 0)
    err_l = int(rec.get("err_l", 0) or 0)
    r_dir = _decayed_axis(rec, "r", now, eff_s, dec)
    s_dir = _decayed_axis(rec, "s", now, eff_s, dec)
    l_dir = _decayed_axis(rec, "l", now, eff_s, dec)

    ortho_reg, len_cplx = analyze_word_traits(word, lang=lang)

    # Reading inference: production (Spelling) & Listening transfer upward cleanly
    r_cands = [fsrs_base * 0.95]
    if obs_s > 0:
        r_cands.append(min(100.0, 0.88 * s_dir + 6.0))
    if obs_l > 0:
        r_cands.append(min(100.0, (0.65 + 0.25 * ortho_reg) * l_dir))
    r_inf = max(r_cands)
    if err_r >= 2:
        r_inf *= max(0.45, 1.0 - 0.15 * (err_r - 1))

    # Spelling inference: Reading alone transfers weakly & depends heavily on orthographic regularity
    s_cands = [fsrs_base * (0.52 + 0.25 * ortho_reg)]
    if obs_r > 0:
        r_to_s_rate = max(0.18, (0.28 + 0.28 * ortho_reg - 0.12 * len_cplx) * float(cal_map.get("r_to_s", 1.0)))
        s_cands.append(min(100.0, r_to_s_rate * r_dir))
    if obs_l > 0:
        l_to_s_rate = max(0.25, 0.42 + 0.28 * ortho_reg - 0.10 * len_cplx)
        s_cands.append(min(100.0, l_to_s_rate * l_dir))
    s_inf = sum(s_cands) / len(s_cands) if len(s_cands) > 1 and obs_r > 0 and obs_l == 0 else max(s_cands)
    if err_s >= 2:
        s_inf *= max(0.45, 1.0 - 0.15 * (err_s - 1))

    # Listening inference: Spelling transfers moderate-high; Reading transfers with learner calibration
    l_cands = [fsrs_base * (0.62 + 0.20 * ortho_reg)]
    if obs_s > 0:
        s_to_l_rate = max(0.35, (0.55 + 0.25 * ortho_reg) * float(cal_map.get("s_to_l", 1.0)))
        l_cands.append(min(100.0, s_to_l_rate * s_dir))
    if obs_r > 0:
        r_to_l_rate = max(0.30, (0.38 + 0.30 * ortho_reg) * float(cal_map.get("r_to_l", 1.0)))
        l_cands.append(min(100.0, r_to_l_rate * r_dir))
    l_inf = max(l_cands)
    if err_l >= 2:
        l_inf *= max(0.45, 1.0 - 0.15 * (err_l - 1))

    # Smooth empirical vs prior blend (stronger FSRS anchor on first 1-2 reviews, empirical dominates at 4+)
    a_r = obs_r / (obs_r + 2.0)
    a_s = obs_s / (obs_s + 2.0)
    a_l = obs_l / (obs_l + 2.0)

    r_eff = max(0.0, min(100.0, a_r * r_dir + (1.0 - a_r) * r_inf))
    s_eff = max(0.0, min(100.0, a_s * s_dir + (1.0 - a_s) * s_inf))
    l_eff = max(0.0, min(100.0, a_l * l_dir + (1.0 - a_l) * l_inf))

    weak_axes: list[str] = []
    if err_r >= 2 or (obs_r >= 1 and round(r_eff) < 45):
        weak_axes.append("reading")
    if err_s >= 2 or (obs_s >= 1 and round(s_eff) < 45):
        weak_axes.append("spelling")
    if err_l >= 2 or (obs_l >= 1 and round(l_eff) < 45):
        weak_axes.append("listening")

    composite = round(0.75 * (0.35 * r_eff + 0.35 * s_eff + 0.30 * l_eff) + 0.25 * fsrs_mat)
    return {
        "word": word,
        "reading": round(r_eff),
        "spelling": round(s_eff),
        "listening": round(l_eff),
        "composite": max(0, min(100, composite)),
        "fsrs_maturity": round(fsrs_mat),
        "ortho_regularity": ortho_reg,
        "obs_r": obs_r,
        "obs_s": obs_s,
        "obs_l": obs_l,
        "err_r": err_r,
        "err_s": err_s,
        "err_l": err_l,
        "weak_axes": weak_axes,
    }


def _collect_studied_words_fsrs(col: Any) -> tuple[dict[str, tuple[str, tuple[float, float, float, int, int, int]]], int]:
    """Query all studied English Word notes (custom or Basic) and their best FSRS card state via SQL."""
    words_fsrs: dict[str, tuple[str, tuple[float, float, float, int, int, int]]] = {}
    phrase_studied = 0
    if col is None:
        return words_fsrs, phrase_studied
    try:
        word_ords, eng_ords, basic_ords = _get_model_field_maps(col)
        deck_langs = {}
        target_mids = set(word_ords.keys()) | set(basic_ords.keys())
        for ntid in target_mids:
            ord_i = word_ords[ntid] if ntid in word_ords else basic_ords[ntid]
            is_basic = ntid in basic_ords
            rows = col.db.all(
                """
                SELECT n.flds, c.ivl, c.lapses, c.data, case when c.odid>0 then c.odid else c.did end
                FROM cards c
                JOIN notes n ON n.id = c.nid
                WHERE n.mid = ? AND c.reps > 0
                """,
                int(ntid),
            )
            for flds_raw, ivl_raw, lapses_raw, data_raw, did in rows:
                parts = str(flds_raw or "").split("\x1f")
                if int(ord_i) >= len(parts):
                    continue
                word = deck_registry._strip_plain(parts[int(ord_i)])
                if is_basic:
                    study_base = i18n.ui_lang_to_base_lang()
                    ek_b = deck_registry.classify_text_as_english_kind(word)
                    w_lang = languages.detect_script_or_lang(word) if ek_b != "other" else None
                    if (ek_b != "word" or w_lang == study_base) and len(parts) > 1:
                        alt_ord = 1 if int(ord_i) == 0 else 0
                        alt_w = deck_registry._strip_plain(parts[alt_ord])
                        alt_ek = deck_registry.classify_text_as_english_kind(alt_w)
                        alt_lang = languages.detect_script_or_lang(alt_w) if alt_ek != "other" else None
                        if alt_ek == "word" and (ek_b != "word" or (alt_lang and alt_lang != study_base)):
                            word = alt_w
                            ek_b = alt_ek
                            w_lang = alt_lang
                    if ek_b != "word":
                        continue
                    if study_base == "zh" and w_lang == "zh" and len(parts) > 1:
                        alt_ord = 1 if int(ord_i) == 0 else 0
                        alt_w2 = deck_registry._strip_plain(parts[alt_ord])
                        if deck_registry.is_pure_cjk_meaning(word) and deck_registry.is_pure_cjk_meaning(alt_w2):
                            continue
                wkey = _word_key(word, _deck_word_lang(col, did, word, deck_langs))
                if not wkey or len(word) > 40:
                    continue
                s, d, dec, lrt = 0.0, 5.0, 0.154, 0
                if data_raw:
                    try:
                        jd = json.loads(data_raw)
                        if isinstance(jd, dict):
                            s = float(jd.get("s", 0.0) or 0.0)
                            d = float(jd.get("d", 5.0) or 5.0)
                            dec = float(jd.get("decay", 0.154) or 0.154)
                            lrt = int(jd.get("lrt", 0) or 0)
                    except Exception:
                        pass
                ivl_i = max(0, int(ivl_raw or 0))
                lps_i = max(0, int(lapses_raw or 0))
                prev = words_fsrs.get(wkey)
                cur_tuple = (s, d, dec, lrt, ivl_i, lps_i)
                if prev is None or (s, ivl_i) > (prev[1][0], prev[1][4]):
                    words_fsrs[wkey] = (word, cur_tuple)

        for ntid in eng_ords:
            cnt_row = col.db.first(
                "SELECT COUNT(DISTINCT n.id) FROM cards c JOIN notes n ON n.id = c.nid WHERE n.mid = ? AND c.reps > 0",
                int(ntid),
            )
            if cnt_row:
                phrase_studied += int(cnt_row[0] or 0)
    except Exception:
        pass
    return words_fsrs, phrase_studied


PLAN_TARGET_WORDS: dict[str, int] = {
    "survival": 1000,
    "fluent": 3000,
    "pro": 5500,
}

# Scenario & subfocus algorithmic profiles:
# weights = (reading, spelling, listening) summing to 1.0
PLAN_SCENARIO_PROFILES: dict[str, dict[str, Any]] = {
    "exam": {
        "weights": (0.30, 0.45, 0.25),
        "priority_skill": "spelling",
        "rec_mode": "syllable",
        "rec_retention": 0.90,
        "pro_retention": 0.93,
        "checkup_word_step": 40,
        "checkup_day_step": 7,
        "checkup_mode": "studied",
    },
    "work": {
        "weights": (0.40, 0.35, 0.25),
        "priority_skill": "reading",
        "rec_mode": "syllable",
        "rec_retention": 0.90,
        "pro_retention": 0.92,
        "checkup_word_step": 50,
        "checkup_day_step": 10,
        "checkup_mode": "studied",
    },
    "travel": {
        "weights": (0.25, 0.20, 0.55),
        "priority_skill": "listening",
        "rec_mode": "listen",
        "rec_retention": 0.85,
        "pro_retention": 0.90,
        "checkup_word_step": 60,
        "checkup_day_step": 10,
        "checkup_mode": "studied",
    },
    "social": {
        "weights": (0.25, 0.20, 0.55),
        "priority_skill": "listening",
        "rec_mode": "listen",
        "rec_retention": 0.85,
        "pro_retention": 0.90,
        "checkup_word_step": 60,
        "checkup_day_step": 12,
        "checkup_mode": "studied",
    },
    "hobby": {
        "weights": (0.45, 0.15, 0.40),
        "priority_skill": "reading",
        "rec_mode": "off",
        "rec_retention": 0.85,
        "pro_retention": 0.88,
        "checkup_word_step": 80,
        "checkup_day_step": 14,
        "checkup_mode": "studied",
    },
}

PLAN_SUBFOCUS_OVERRIDES: dict[str, dict[str, Any]] = {
    # Exam (language-specific test structures)
    "exam_cet": {"weights": (0.30, 0.45, 0.25), "priority_skill": "spelling", "rec_mode": "syllable", "rec_retention": 0.90},
    "exam_ielts": {"weights": (0.28, 0.37, 0.35), "priority_skill": "spelling", "rec_mode": "syllable", "rec_retention": 0.90},
    "exam_en_biz": {"weights": (0.32, 0.33, 0.35), "priority_skill": "listening", "rec_mode": "syllable", "rec_retention": 0.90},
    "exam_jlpt_n53": {"weights": (0.40, 0.20, 0.40), "priority_skill": "reading", "rec_mode": "shadow", "rec_retention": 0.90},
    "exam_jlpt_n21": {"weights": (0.40, 0.20, 0.40), "priority_skill": "reading", "rec_mode": "shadow", "rec_retention": 0.90},
    "exam_ja_eju": {"weights": (0.35, 0.30, 0.35), "priority_skill": "reading", "rec_mode": "syllable", "rec_retention": 0.90},
    "exam_topik_1": {"weights": (0.40, 0.20, 0.40), "priority_skill": "reading", "rec_mode": "shadow", "rec_retention": 0.90},
    "exam_topik_2": {"weights": (0.30, 0.35, 0.35), "priority_skill": "spelling", "rec_mode": "syllable", "rec_retention": 0.90},
    "exam_ko_uni": {"weights": (0.32, 0.38, 0.30), "priority_skill": "spelling", "rec_mode": "syllable", "rec_retention": 0.90},
    "exam_de_goethe": {"weights": (0.28, 0.37, 0.35), "priority_skill": "spelling", "rec_mode": "syllable", "rec_retention": 0.90},
    "exam_de_daf": {"weights": (0.28, 0.37, 0.35), "priority_skill": "spelling", "rec_mode": "syllable", "rec_retention": 0.90},
    "exam_de_uni": {"weights": (0.30, 0.42, 0.28), "priority_skill": "spelling", "rec_mode": "syllable", "rec_retention": 0.90},
    "exam_fr_delf": {"weights": (0.28, 0.37, 0.35), "priority_skill": "spelling", "rec_mode": "syllable", "rec_retention": 0.90},
    "exam_fr_tcf": {"weights": (0.35, 0.25, 0.40), "priority_skill": "listening", "rec_mode": "listen", "rec_retention": 0.90},
    "exam_fr_uni": {"weights": (0.30, 0.42, 0.28), "priority_skill": "spelling", "rec_mode": "syllable", "rec_retention": 0.90},
    "exam_es_dele": {"weights": (0.28, 0.37, 0.35), "priority_skill": "spelling", "rec_mode": "syllable", "rec_retention": 0.90},
    "exam_es_uni": {"weights": (0.30, 0.42, 0.28), "priority_skill": "spelling", "rec_mode": "syllable", "rec_retention": 0.90},
    "exam_ru_trki": {"weights": (0.28, 0.37, 0.35), "priority_skill": "spelling", "rec_mode": "syllable", "rec_retention": 0.90},
    "exam_ru_uni": {"weights": (0.32, 0.40, 0.28), "priority_skill": "spelling", "rec_mode": "syllable", "rec_retention": 0.90},
    "exam_zh_hsk_13": {"weights": (0.40, 0.25, 0.35), "priority_skill": "reading", "rec_mode": "shadow", "rec_retention": 0.90},
    "exam_zh_hsk_46": {"weights": (0.38, 0.27, 0.35), "priority_skill": "reading", "rec_mode": "shadow", "rec_retention": 0.90},
    "exam_zh_uni": {"weights": (0.40, 0.30, 0.30), "priority_skill": "reading", "rec_mode": "shadow", "rec_retention": 0.90},
    "exam_ar_cert": {"weights": (0.35, 0.30, 0.35), "priority_skill": "reading", "rec_mode": "syllable", "rec_retention": 0.90},
    "exam_ar_uni": {"weights": (0.35, 0.35, 0.30), "priority_skill": "reading", "rec_mode": "syllable", "rec_retention": 0.90},
    # Work & Academic
    "work_biz": {"weights": (0.35, 0.35, 0.30), "priority_skill": "reading", "rec_mode": "syllable", "rec_retention": 0.90},
    "work_trade": {"weights": (0.30, 0.30, 0.40), "priority_skill": "listening", "rec_mode": "listen", "rec_retention": 0.90},
    "work_tech": {"weights": (0.55, 0.25, 0.20), "priority_skill": "reading", "rec_mode": "off", "rec_retention": 0.90},
    "work_acad": {"weights": (0.50, 0.30, 0.20), "priority_skill": "reading", "rec_mode": "syllable", "rec_retention": 0.90},
    "work_interview": {"weights": (0.25, 0.25, 0.50), "priority_skill": "listening", "rec_mode": "listen", "rec_retention": 0.90},
    # Travel & Living Abroad
    "travel_basic": {"weights": (0.25, 0.15, 0.60), "priority_skill": "listening", "rec_mode": "listen", "rec_retention": 0.85},
    "travel_food": {"weights": (0.35, 0.15, 0.50), "priority_skill": "listening", "rec_mode": "listen", "rec_retention": 0.85},
    "travel_solo": {"weights": (0.45, 0.15, 0.40), "priority_skill": "reading", "rec_mode": "off", "rec_retention": 0.85},
    "travel_abroad": {"weights": (0.35, 0.25, 0.40), "priority_skill": "listening", "rec_mode": "syllable", "rec_retention": 0.90},
    # Social & Spoken
    "social_daily": {"weights": (0.25, 0.20, 0.55), "priority_skill": "listening", "rec_mode": "listen", "rec_retention": 0.85},
    "social_friends": {"weights": (0.30, 0.20, 0.50), "priority_skill": "listening", "rec_mode": "listen", "rec_retention": 0.85},
    "social_speak": {"weights": (0.20, 0.15, 0.65), "priority_skill": "listening", "rec_mode": "listen", "rec_retention": 0.90},
    "social_sns": {"weights": (0.45, 0.35, 0.20), "priority_skill": "reading", "rec_mode": "syllable", "rec_retention": 0.85},
    # Hobby & Media
    "hobby_media": {"weights": (0.35, 0.15, 0.50), "priority_skill": "listening", "rec_mode": "listen", "rec_retention": 0.85},
    "hobby_read": {"weights": (0.60, 0.15, 0.25), "priority_skill": "reading", "rec_mode": "off", "rec_retention": 0.85},
    "hobby_game": {"weights": (0.50, 0.15, 0.35), "priority_skill": "reading", "rec_mode": "off", "rec_retention": 0.85},
    "hobby_music": {"weights": (0.30, 0.15, 0.55), "priority_skill": "listening", "rec_mode": "listen", "rec_retention": 0.85},
}

# Empirical FSRS steady-state total daily minutes per 1 new word/day (initial learn + ongoing ~6-8x reviews)
_MODE_STEADY_MINS: dict[str, float] = {
    "off": 0.85,
    "listen": 1.10,
    "shadow": 1.25,
    "syllable": 1.45,
    "blind": 1.70,
    "context": 1.65,
}

_SCRIPT_EFFORT_MULT: dict[str, float] = {
    "en": 1.00,
    "de": 1.00,
    "fr": 1.00,
    "es": 1.00,
    "ru": 1.08,
    "ko": 1.08,
    "zh": 1.15,
    "ja": 1.15,
    "ar": 1.15,
}


def estimate_mins_per_daily_new(mode: str, retention: float = 0.90, target_lang: str = "en") -> float:
    """Estimate steady-state daily study minutes (learn + accumulated FSRS reviews) per 1 new word/day."""
    base_m = _MODE_STEADY_MINS.get(str(mode or "syllable").strip().lower(), 1.35)
    ret = float(retention or 0.90)
    if ret >= 0.92:
        ret_mult = 1.32
    elif ret <= 0.87:
        ret_mult = 0.78
    else:
        ret_mult = 1.00
    script_mult = _SCRIPT_EFFORT_MULT.get(str(target_lang or "en").strip().lower(), 1.00)
    return round(base_m * ret_mult * script_mult, 4)


def get_plan_profile(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Resolve the user's personal learning plan (including target exam/goal date) into concrete targets and weights."""
    import datetime

    c = cfg if isinstance(cfg, dict) else {}
    raw_tlang = str(c.get("plan_target_lang") or "en").strip().lower()
    target_lang = raw_tlang if raw_tlang in languages.SUPPORTED_LANGS else "en"
    raw_sc = str(c.get("plan_scenario") or "").strip().lower()
    raw_sub = str(c.get("plan_subfocus") or "").strip().lower()
    raw_lvl = str(c.get("plan_target_level") or "").strip().lower()
    raw_mins = c.get("plan_daily_mins")
    raw_date = str(c.get("cet4_exam_date") or "").strip()

    configured = bool(raw_sc or raw_lvl or raw_date or (raw_mins is not None and str(raw_mins).strip() != ""))
    scenario = raw_sc if raw_sc in PLAN_SCENARIO_PROFILES else "exam"
    target_level = raw_lvl if raw_lvl in PLAN_TARGET_WORDS else "fluent"
    try:
        daily_mins = max(5, min(120, int(raw_mins))) if raw_mins is not None else 20
    except Exception:
        daily_mins = 20

    base = dict(PLAN_SCENARIO_PROFILES[scenario])
    sub_ov = PLAN_SUBFOCUS_OVERRIDES.get(raw_sub)
    if sub_ov is None and raw_sub:
        sub_ov = PLAN_SUBFOCUS_OVERRIDES.get(f"{scenario}_{raw_sub}")
    if sub_ov:
        base.update(sub_ov)

    w_r, w_s, w_l = base["weights"]
    rec_mode = str(base["rec_mode"])
    target_words = PLAN_TARGET_WORDS[target_level]

    # Integrate valid future target date (using safe_today >= 2026-12-12 floor)
    days_left: int | None = None
    date_driven = False
    if raw_date:
        try:
            floor_d = datetime.date(2026, 12, 12)
            try:
                loc_today = datetime.date.today()
                base_today = loc_today if floor_d <= loc_today <= datetime.date(2100, 12, 31) else floor_d
            except Exception:
                base_today = floor_d
            m_d = re.match(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})$", raw_date)
            if m_d:
                td = datetime.date(int(m_d.group(1)), int(m_d.group(2)), int(m_d.group(3)))
                if td > base_today and (td - base_today).days <= 365 * 20:
                    days_left = (td - base_today).days
                    date_driven = True
        except Exception:
            pass

    rec_ret = float(base["pro_retention"] if target_level == "pro" else base["rec_retention"])
    # Horizon-aware retention tuning: tighter on short sprints (<=90d), calmer on long horizons (>=365d)
    if days_left is not None:
        if days_left <= 90 and rec_ret < 0.93:
            rec_ret = 0.93 if rec_ret >= 0.89 else 0.90
        elif days_left >= 365 and target_level != "pro" and rec_ret > 0.90:
            rec_ret = 0.90
    # Snap retention to standard deck-plan dropdown options (0.85 / 0.90 / 0.93)
    if rec_ret >= 0.92:
        rec_ret = 0.93
    elif rec_ret >= 0.88:
        rec_ret = 0.90
    else:
        rec_ret = 0.85

    mins_per_new = estimate_mins_per_daily_new(rec_mode, rec_ret, target_lang)
    sustainable_new = max(5, min(80, int(round(daily_mins / mins_per_new))))
    if date_driven and days_left is not None:
        target_new_per_day = max(5, min(80, int((target_words + days_left - 1) // days_left)))
    else:
        target_new_per_day = sustainable_new

    return {
        "configured": configured,
        "target_lang": target_lang,
        "scenario": scenario,
        "subfocus": raw_sub,
        "daily_mins": daily_mins,
        "target_level": target_level,
        "target_words": target_words,
        "mins_per_new": mins_per_new,
        "sustainable_new_per_day": sustainable_new,
        "target_new_per_day": target_new_per_day,
        "days_left": days_left,
        "date_driven": date_driven,
        "weights": {"reading": w_r, "spelling": w_s, "listening": w_l},
        "priority_skill": str(base["priority_skill"]),
        "rec_mode": rec_mode,
        "rec_retention": rec_ret,
        "checkup_word_step": int(base["checkup_word_step"]),
        "checkup_day_step": int(base["checkup_day_step"]),
        "checkup_mode": str(base["checkup_mode"]),
    }


def generate_adaptive_advice(
    profile: dict[str, Any],
    hstats: dict[str, Any] | None = None,
    checkup_nudge: dict[str, Any] | None = None,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Produce concise next-step advice ONLY when plan pace, skill bottleneck, or checkup signals require adjustment."""
    studied = int(profile.get("studied_words", 0))
    if studied <= 0:
        return {"needed": False, "key": "steady", "text": "", "action_label": "", "action_cmd": ""}

    hs = hstats or {}
    plan = profile.get("plan") if isinstance(profile.get("plan"), dict) else get_plan_profile(cfg)
    buffer_days = hs.get("buffer_days")
    core_unstudied = int(hs.get("core_unstudied", 0) or 0)
    core_new_day = max(1, int(hs.get("core_new_per_day", 20) or 20))
    cet4_days = max(1, int(hs.get("cet4_days_left", 180) or 180))

    if isinstance(buffer_days, int) and buffer_days < 14 and core_unstudied > 0:
        needed_per_day = max(core_new_day + 5, math.ceil(core_unstudied / max(7, cet4_days - 20)))
        return {
            "needed": True,
            "key": "pace_behind",
            "text": i18n.tr("adv_pace_behind", buf=max(0, buffer_days), rec=needed_per_day),
            "action_label": i18n.tr("step1_tight_btn"),
            "action_cmd": "sequoia:deck_plan",
        }

    r_pct = int(profile.get("reading_pct", 0))
    s_pct = int(profile.get("spelling_pct", 0))
    l_pct = int(profile.get("listening_pct", 0))
    bottleneck = profile.get("bottleneck")

    if studied >= 5 and bottleneck == "listening":
        phr_lbl = str(hs.get("phr_short") or i18n.tr("role_phr_default"))
        return {
            "needed": True,
            "key": "lag_listening",
            "text": i18n.tr("adv_lag_listen", l=l_pct, r=r_pct, phr=phr_lbl),
            "action_label": i18n.tr("adv_lag_listen_btn"),
            "action_cmd": "sequoia:guide:phrase_listen",
        }
    if studied >= 5 and bottleneck == "spelling":
        return {
            "needed": True,
            "key": "lag_spelling",
            "text": i18n.tr("adv_lag_spell", s=s_pct, r=r_pct),
            "action_label": i18n.tr("step3_spell_btn"),
            "action_cmd": "sequoia:guide:mistakes_blind",
        }
    if studied >= 5 and bottleneck == "reading":
        return {
            "needed": True,
            "key": "lag_reading",
            "text": i18n.tr("adv_lag_read", r=r_pct),
            "action_label": i18n.tr("adv_lag_read_btn"),
            "action_cmd": "sequoia:open_quiz:studied",
        }

    if plan.get("configured") and core_unstudied > 0 and hs.get("core_new_per_day") is not None:
        target_new = int(plan.get("target_new_per_day", 18) or 18)
        if abs(core_new_day - target_new) >= 8:
            if plan.get("date_driven") and isinstance(plan.get("days_left"), int):
                pace_txt = i18n.tr(
                    "adv_plan_pace_date",
                    days=int(plan["days_left"]),
                    rec=target_new,
                    cur=core_new_day,
                )
            else:
                pace_txt = i18n.tr(
                    "adv_plan_pace_sync",
                    mins=int(plan.get("daily_mins", 20) or 20),
                    rec=target_new,
                    cur=core_new_day,
                )
            return {
                "needed": True,
                "key": "plan_pace_mismatch",
                "text": pace_txt,
                "action_label": i18n.tr("adv_plan_pace_btn"),
                "action_cmd": "sequoia:deck_plan",
            }

    if isinstance(checkup_nudge, dict) and checkup_nudge.get("should_nudge"):
        latest_sc = checkup_nudge.get("latest_score")
        easy_pct = float(checkup_nudge.get("recent_easy_pct", 0.0) or 0.0)
        if (isinstance(latest_sc, int) and latest_sc < 70) or easy_pct >= 38.0:
            rec_m = str(checkup_nudge.get("recommended_mode") or "studied")
            return {
                "needed": True,
                "key": "verify_exam",
                "text": str(checkup_nudge.get("reason") or i18n.tr("adv_verify_exam")),
                "action_label": i18n.tr("step4_exam_btn"),
                "action_cmd": f"sequoia:open_exam:{rec_m}",
            }

    return {"needed": False, "key": "steady", "text": "", "action_label": "", "action_cmd": ""}


def generate_learner_summary(
    profile: dict[str, Any],
    hstats: dict[str, Any] | None = None,
    cfg: dict[str, Any] | None = None,
) -> str:
    """Produce a concise natural-language summary of the learner's current state once >= 5 words are studied."""
    studied = int(profile.get("studied_words", 0))
    if studied < 5:
        return ""

    comp = int(profile.get("composite_pct", 0))
    dims = {
        "reading": int(profile.get("reading_pct", 0)),
        "spelling": int(profile.get("spelling_pct", 0)),
        "listening": int(profile.get("listening_pct", 0)),
    }
    dim_labels = {
        "reading": i18n.tr("prof_read_s"),
        "spelling": i18n.tr("prof_spell_s"),
        "listening": i18n.tr("prof_listen_s"),
    }
    strong_k = max(dims, key=lambda k: dims[k])
    weak_k = min(dims, key=lambda k: dims[k])
    gap = dims[strong_k] - dims[weak_k]

    if gap >= 14:
        return i18n.tr(
            "prof_sum_gap",
            n=studied,
            comp=comp,
            strong=dim_labels[strong_k],
            sv=dims[strong_k],
            weak=dim_labels[weak_k],
            wv=dims[weak_k],
        )
    if gap >= 8:
        return i18n.tr(
            "prof_sum_mild",
            n=studied,
            comp=comp,
            strong=dim_labels[strong_k],
            sv=dims[strong_k],
            weak=dim_labels[weak_k],
            wv=dims[weak_k],
        )
    if comp >= 75:
        return i18n.tr("prof_sum_solid", n=studied, comp=comp)
    if comp >= 50:
        return i18n.tr("prof_sum_steady", n=studied, comp=comp)
    return i18n.tr("prof_sum_start", n=studied, comp=comp)


def compute_learner_profile(
    col: Any,
    hstats: dict[str, Any] | None = None,
    checkup_nudge: dict[str, Any] | None = None,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute global 3D proficiency, per-word weakness ranking, and plan-aware adaptive advice."""
    data = load_proficiency()
    stored_words = data.get("words") or {}
    cal = data.get("cal") or {"r_to_l": 1.0, "r_to_s": 1.0, "s_to_l": 1.0}
    plan = get_plan_profile(cfg)
    words_fsrs, db_phrase_studied = _collect_studied_words_fsrs(col)

    now = time.time()
    all_keys = set(words_fsrs.keys()) | set(stored_words.keys())
    plan_tlang = str(plan.get("target_lang") or "en")
    word_evals: list[dict[str, Any]] = []
    for wkey in all_keys:
        rec = stored_words.get(wkey)
        fsrs_info = words_fsrs.get(wkey)
        word_disp = fsrs_info[0] if fsrs_info is not None else wkey.split("\x1f", 1)[-1]
        fsrs_tuple = fsrs_info[1] if fsrs_info is not None else (0.0, 5.0, 0.154, 0, 0, 0)
        det_wlang = languages.detect_script_or_lang(word_disp)
        eff_wlang = det_wlang if det_wlang in ("ja", "ko", "ru", "zh", "ar") else plan_tlang
        if "\x1f" in wkey:
            eff_wlang = wkey.split("\x1f", 1)[0]
        elif rec and rec.get("lang"):
            eff_wlang = rec["lang"]
        ev = evaluate_word_mastery(word_disp, rec=rec, fsrs_state=fsrs_tuple, cal=_calibration(data, eff_wlang), now_ts=now, lang=eff_wlang)
        word_evals.append(ev)

    if not word_evals:
        empty_profile = {
            "recent_spelling": _recall_counts(data, "attempts"),
            "delayed_recall": _recall_counts(data, "delayed"),
            "studied_words": 0,
            "reading_pct": 0,
            "spelling_pct": 0,
            "listening_pct": 0,
            "composite_pct": 0,
            "bottleneck": None,
            "weak_words": [],
            "phrase_studied": db_phrase_studied,
            "cal": cal,
            "plan": plan,
            "summary": "",
        }
        empty_profile["advice"] = generate_adaptive_advice(empty_profile, hstats, checkup_nudge, cfg=cfg)
        return empty_profile

    n = len(word_evals)
    r_avg = sum(w["reading"] for w in word_evals) / n
    s_avg = sum(w["spelling"] for w in word_evals) / n
    l_avg = sum(w["listening"] for w in word_evals) / n

    phrase_good = float((data.get("phrases") or {}).get("good", 0) or 0) + (db_phrase_studied * 0.5)
    l_boost = min(12.0, phrase_good * 0.3)

    reading_pct = max(0, min(100, round(r_avg)))
    spelling_pct = max(0, min(100, round(s_avg)))
    listening_pct = max(0, min(100, round(l_avg + l_boost)))

    if plan.get("configured"):
        w_map = plan["weights"]
        w_r, w_s, w_l = float(w_map["reading"]), float(w_map["spelling"]), float(w_map["listening"])
    else:
        w_r, w_s, w_l = 0.35, 0.35, 0.30

    composite_pct = max(0, min(100, round(w_r * reading_pct + w_s * spelling_pct + w_l * listening_pct)))

    dims = {"reading": reading_pct, "spelling": spelling_pct, "listening": listening_pct}
    top_val = max(dims.values())
    gap = top_val - min(dims.values())
    bottleneck: str | None = None
    if n >= 5:
        prio = str(plan.get("priority_skill") or "")
        # Scenario-priority skill triggers tighter adaptive coaching when it lags by >= 8 pts
        if plan.get("configured") and prio in dims and dims[prio] < 82 and (top_val - dims[prio]) >= 8:
            bottleneck = prio
        elif gap >= 14:
            bottleneck = min(dims, key=lambda k: dims[k])

    word_evals.sort(
        key=lambda x: (
            w_r * x["reading"] + w_s * x["spelling"] + w_l * x["listening"],
            min(x["reading"], x["spelling"], x["listening"]),
            x["word"],
        )
    )
    profile = {
        "recent_spelling": _recall_counts(data, "attempts"),
        "delayed_recall": _recall_counts(data, "delayed"),
        "studied_words": n,
        "reading_pct": reading_pct,
        "spelling_pct": spelling_pct,
        "listening_pct": listening_pct,
        "composite_pct": composite_pct,
        "bottleneck": bottleneck,
        "weak_words": word_evals[:8],
        "phrase_studied": db_phrase_studied,
        "cal": dict(cal),
        "plan": plan,
    }
    profile["summary"] = generate_learner_summary(profile, hstats=hstats, cfg=cfg)
    profile["advice"] = generate_adaptive_advice(profile, hstats=hstats, checkup_nudge=checkup_nudge, cfg=cfg)
    return profile


_col_field_map_cache: dict[tuple, tuple[dict[int, int], dict[int, int], dict[int, int]]] = {}


def invalidate_field_map_cache() -> None:
    _col_field_map_cache.clear()


def _get_model_field_maps(col: Any) -> tuple[dict[int, int], dict[int, int], dict[int, int]]:
    """Cache (word_ntid->ord, phrase_ntid->ord, basic_ntid->ord) via adaptive deck_registry classification."""
    models = list(col.models.all())
    # Editing or reordering a field does not change the number of models.
    ckey = (id(col), tuple((m["id"], m.get("name"), m.get("type"),
                            tuple((f.get("name"), f.get("ord")) for f in m["flds"])) for m in models))
    cached = _col_field_map_cache.get(ckey)
    if cached is not None:
        return cached
    word_ords: dict[int, int] = {}
    eng_ords: dict[int, int] = {}
    basic_ords: dict[int, int] = {}
    try:
        for m in models:
            mid = int(m["id"])
            cls = deck_registry.classify_model(m)
            p_ord = (cls.get("ords") or {}).get("primary")
            if p_ord is None:
                continue
            if cls["kind"] == "word":
                word_ords[mid] = int(p_ord)
            elif cls["kind"] == "phrase":
                eng_ords[mid] = int(p_ord)
            elif cls["kind"] == "basic":
                basic_ords[mid] = int(p_ord)
        _col_field_map_cache.clear()
        _col_field_map_cache[ckey] = (word_ords, eng_ords, basic_ords)
    except Exception:
        diag.warn("mastery.fields")
    return word_ords, eng_ords, basic_ords


def choose_practice_mode(scores: dict[str, Any], audio: bool) -> str:
    """Select an existing renderer. No change to the user's mode or scheduling."""
    axes = ["spelling", "reading"] + (["listening"] if audio else [])
    if not any(scores.get("obs_" + k[0], 0) for k in axes):
        return "syllable" if audio else "shadow"
    weak = [k for k in axes if k in scores.get("weak_axes", ())]
    target = min(weak or axes, key=lambda k: scores[k])
    if target == "reading":
        return "off"
    if target == "listening":
        return "listen"
    if not audio and scores["spelling"] >= 65:
        return "off"  # Copy practice has a 65-point ceiling.
    if not audio or scores["spelling"] < 25:
        return "shadow"
    return "blind" if min(scores["listening"], scores["spelling"]) >= 60 else "syllable"


def practice_mode(word: str, card: Any, lang: str, audio: bool, *, mixed: bool = False, cfg: dict[str, Any] | None = None) -> str:
    return practice_decision(word, card, lang, audio, mixed=mixed, cfg=cfg)[0]


def practice_decision(word: str, card: Any, lang: str, audio: bool, *, mixed: bool = False, cfg: dict[str, Any] | None = None) -> tuple[str, str]:
    """Return the renderer and a localizable reason from the same decision."""
    # A new card must not inherit a homograph's difficulty on its first exposure.
    if (cfg and cfg.get("_introduce") and getattr(card, "type", None) == 0
            and getattr(card, "reps", None) == 0):
        return _first_decision(load_proficiency(), lang, word, audio, cfg)
    data = load_proficiency()
    try:
        reason = "why_plan"
        focus = bool(cfg and cfg.get("smart_focus"))
        mixed = mixed and not focus
        rec = _study_record(data, word, lang, card)
        stability, difficulty, decay, _, interval, lapses = _extract_card_fsrs(card)
        last = max(float(rec.get("ts_"+a,0) or 0) for a in "rsl")
        scores = evaluate_word_mastery(word, rec, (stability,difficulty,decay,last,interval,lapses),
                                       _calibration(data, lang), lang=lang)
        if cfg:
            context = cfg.get("_context_available",False)
            problem = rec.get("last_error")
            if cfg.get("_lighter"):
                return "shadow" if problem or scores["spelling"]<55 else "off", "why_light"
            if problem=="listen" and audio:
                return "listen", "why_listen"
            pairs = rec.get("confusions", {})
            if not problem and context and isinstance(pairs, dict) and any(isinstance(v, dict) and isinstance(v.get("hits"), int)
                               and v["hits"] >= 2 and v.get("clean") == 1
                               for v in pairs.values()):
                return "context", "why_confuse"
            if problem=="confuse":
                if context:
                    return "context", "why_confuse"
                # A sound alone may be ambiguous. Show the spelling if no cue is available.
                return "syllable" if audio else "shadow", "why_confuse"
            if problem in ("drop","add","swap","sub"):
                return "syllable" if audio else ("context" if context else "shadow"), "why_spell"
            if last and fsrs_retrievability(max(0,time.time()-last)/86400,stability,decay)<0.75:
                return "syllable" if audio else ("context" if context else "shadow"), "why_recall"
            if not focus and context and _task_ready(data, lang, "context") and (scores["obs_s"] and scores["spelling"]>=55 and
                             "listening" not in scores["weak_axes"] and
                             (int(getattr(card,"id",0))+int(getattr(card,"reps",0)))%3==0):
                return "context", "why_context"
        if cfg:
            profile = get_plan_profile(cfg)
            weights = profile["weights"]
            pref = {"blind":"spelling","syllable":"spelling","shadow":"spelling",
                    "listen":"listening","off":"reading"}.get(profile.get("rec_mode"))
            possible = ["spelling", "reading"] + (["listening"] if audio else [])
            weak = [k for k in possible if k in scores["weak_axes"]]
            if any(scores["obs_"+k[0]] for k in possible):
                def priority(k: str) -> float:
                    return (100 - scores[k]) * (0.75 + weights[k]) + 3 * (k == pref)
                best = max(weak or possible, key=priority)
                if mixed and not weak:
                    seed = int(getattr(card, "id", 0)) + int(getattr(card, "reps", 0))
                    close = [k for k in possible if priority(best) - priority(k) <= 8]
                    if len(close) > 1:
                        reason = "why_mixed"
                    best = close[seed % len(close)]
                scores["weak_axes"] = [best]
            elif not mixed:
                if pref == "reading":
                    return "off", "why_plan"
                if pref == "listening" and audio:
                    return "listen", "why_plan"
                if profile.get("rec_mode") == "shadow":
                    return "shadow", "why_plan"
        if mixed and not scores["weak_axes"]:
            # Vary fresh items and close scores only. Keep the same task on a redraw.
            seed = int(getattr(card, "id", 0)) + int(getattr(card, "reps", 0))
            if not any(scores.get(k) for k in ("obs_s", "obs_l", "obs_r")):
                choices = ("syllable", "shadow", "off") if audio else ("shadow", "off")
                return choices[seed % len(choices)], "why_plan"
            axes = ["reading", "spelling"] + (["listening"] if audio else [])
            low = min(scores[k] for k in axes)
            close = [k for k in axes if scores[k] <= low + 8]
            if len(close) > 1:
                reason = "why_mixed"
            scores["weak_axes"] = [close[seed % len(close)]]
        selected = choose_practice_mode(scores, audio)
        if selected == "blind" and not _task_ready(data, lang, "blind"):
            return "syllable", "why_support"
        return selected, reason
    except (KeyError, ValueError, TypeError, AttributeError, OverflowError):
        return "syllable" if audio else "shadow", "why_fallback"


def weak_practice_cards(col: Any, cids: list[int], limit: int) -> list[int]:
    """Rank observed weaknesses in the requested scope without loading individual cards."""
    import heapq
    words = load_proficiency()["words"]
    if not words or not cids or limit <= 0:
        return []
    strict, _, basic = _get_model_field_maps(col)
    ords = {**basic, **strict}
    ranked = {}
    deck_langs = {}
    for start in range(0, len(cids), 500):
        ids = ",".join(str(int(cid)) for cid in cids[start:start + 500])
        rows = col.db.all(
            "select c.id,n.mid,n.flds,case when c.odid>0 then c.odid else c.did end from cards c join notes n on c.nid=n.id "
            f"where c.id in ({ids}) order by c.id")
        for cid, mid, fields, did in rows:
            idx = ords.get(mid)
            if idx is None:
                continue
            parts = fields.split("\x1f", idx + 1)
            if idx >= len(parts):
                continue
            raw = parts[idx]
            key = _word_key(raw)
            if key not in words and any(ch in raw for ch in "<&[/\\\n"):
                key = _word_key(deck_registry._extract_primary_and_inline_ipa(raw)[0])
            text = key
            key = _word_key(text, _deck_word_lang(col, did, text, deck_langs))
            rec = _card_record(_local_record(words.get(key),did), cid)
            if not isinstance(rec, dict) or not 0 < len(text) <= 40:
                continue
            if mid in basic and deck_registry.classify_text_as_english_kind(text) != "word":
                continue
            try:
                observed = [k for k in "rsl" if int(rec.get("obs_" + k, 0)) > 0 and k in rec]
                weak = [(int(rec.get("err_" + k, 0)), float(rec[k])) for k in observed]
            except (ValueError, TypeError, OverflowError):
                continue
            eligible = [(-errors, score, cid) for errors, score in weak if errors >= 2 or score < 45]
            if eligible:
                # Compare all siblings, including those in later SQL batches.
                candidate = min(eligible)
                previous = ranked.get((did, key))
                if previous is None or candidate < previous:
                    ranked[did, key] = candidate
    return [row[2] for row in heapq.nsmallest(limit, ranked.values())]


def evaluate_card_or_note(col: Any, item_id: int, is_note: bool = False, *,
                          card_obj=None, note_obj=None, field_maps=None, profile=None,
                          prepared=None) -> dict[str, Any] | None:
    """Fast per-card / per-note 3D mastery lookup for Browser column & word detail popup."""
    if col is None or not item_id:
        return None
    try:
        word_ords, eng_ords, basic_ords = field_maps or _get_model_field_maps(col)
        row = None
        if prepared is not None:
            row, entry = prepared
        elif is_note:
            row = col.db.first(
                """
                SELECT n.mid, n.flds, COALESCE(c.ivl, 0), COALESCE(c.reps, 0), COALESCE(c.lapses, 0), COALESCE(c.data, ''), c.id
                FROM notes n
                LEFT JOIN cards c ON c.nid = n.id
                WHERE n.id = ?
                ORDER BY c.reps DESC, c.ivl DESC
                LIMIT 1
                """,
                int(item_id),
            )
            try:
                note_obj = col.get_note(int(item_id))
                card_obj = col.get_card(row[6]) if row and row[6] else None
            except Exception:
                pass
        else:
            row = col.db.first(
                """
                SELECT n.mid, n.flds, c.ivl, c.reps, c.lapses, c.data
                FROM cards c
                JOIN notes n ON n.id = c.nid
                WHERE c.id = ?
                """,
                int(item_id),
            )
            try:
                if card_obj is None:
                    card_obj = col.get_card(int(item_id))
            except Exception:
                pass
        if not row:
            return None
        mid = int(row[0] or 0)
        parts = str(row[1] or "").split("\x1f")
        ivl_i = max(0, int(row[2] or 0))
        reps_i = max(0, int(row[3] or 0))
        lps_i = max(0, int(row[4] or 0))
        data_raw = row[5]

        is_phrase = False
        text_val = ""
        if prepared is not None and mid in basic_ords:
            text_val = entry["word"]
            is_phrase = entry["is_phrase"]
        elif mid in word_ords and word_ords[mid] < len(parts):
            text_val = deck_registry._strip_plain(parts[word_ords[mid]])
        elif mid in eng_ords and eng_ords[mid] < len(parts):
            text_val = deck_registry._strip_plain(parts[eng_ords[mid]])
            is_phrase = True
        elif mid in basic_ords and basic_ords[mid] < len(parts):
            extracted_b = None
            try:
                n_for_b = note_obj if note_obj is not None else (card_obj.note() if card_obj is not None else None)
                if n_for_b is not None:
                    extracted_b = deck_registry.extract_note_fields(n_for_b)
            except Exception:
                extracted_b = None
            if extracted_b is not None:
                if extracted_b.get("kind") == "word":
                    text_val = str(extracted_b.get("word") or "").strip()
                elif extracted_b.get("kind") == "phrase":
                    text_val = str(extracted_b.get("english") or extracted_b.get("word") or "").strip()
                    is_phrase = True
            else:
                cand = deck_registry._strip_plain(parts[basic_ords[mid]])
                study_base = i18n.ui_lang_to_base_lang()
                ek = deck_registry.classify_text_as_english_kind(cand)
                c_lang = languages.detect_script_or_lang(cand) if ek != "other" else None
                if (ek == "other" or c_lang == study_base) and len(parts) > 1:
                    alt_ord = 1 if basic_ords[mid] == 0 else 0
                    alt_c = deck_registry._strip_plain(parts[alt_ord])
                    alt_ek = deck_registry.classify_text_as_english_kind(alt_c)
                    alt_lang = languages.detect_script_or_lang(alt_c) if alt_ek != "other" else None
                    if alt_ek in ("word", "phrase") and (ek == "other" or (alt_lang and alt_lang != study_base)):
                        cand, ek = alt_c, alt_ek
                if ek == "word":
                    text_val = cand
                elif ek == "phrase":
                    text_val = cand
                    is_phrase = True
        if not text_val:
            return None

        s, d, dec, lrt = 0.0, 5.0, 0.154, 0
        if data_raw:
            try:
                jd = json.loads(data_raw)
                if isinstance(jd, dict):
                    s = float(jd.get("s", 0.0) or 0.0)
                    d = float(jd.get("d", 5.0) or 5.0)
                    dec = float(jd.get("decay", 0.154) or 0.154)
                    lrt = int(jd.get("lrt", 0) or 0)
            except Exception:
                pass

        if is_phrase:
            mat = round(fsrs_maturity(s, d, ivl_i, lps_i)) if reps_i > 0 else 0
            return {
                "word": text_val,
                "is_studied": reps_i > 0,
                "is_phrase": True,
                "reading": mat,
                "spelling": 0,
                "listening": mat,
                "composite": mat,
                "fsrs_maturity": mat,
                "fsrs_s": round(s, 1),
                "fsrs_d": round(d, 1),
                "ivl": ivl_i,
                "lapses": lps_i,
                "obs_r": 0,
                "obs_s": 0,
                "obs_l": reps_i,
                "ortho_regularity": 1.0,
            }

        lang = (entry["lang"] if prepared is not None and text_val == entry["word"] else
                languages.resolve_card_language(col, card=card_obj, note=note_obj, primary_text=text_val))
        data = profile if profile is not None else load_proficiency()
        rec = _study_record(data, text_val, lang, card_obj)
        has_obs = bool(rec and (int(rec.get("obs_r", 0)) + int(rec.get("obs_s", 0)) + int(rec.get("obs_l", 0))) > 0)
        if reps_i <= 0 and not has_obs:
            reg, _ = analyze_word_traits(text_val, lang=lang)
            return {
                "word": text_val,
                "lang": lang,
                "is_studied": False,
                "is_phrase": False,
                "reading": 0,
                "spelling": 0,
                "listening": 0,
                "composite": 0,
                "fsrs_maturity": 0,
                "fsrs_s": 0.0,
                "fsrs_d": 5.0,
                "ivl": 0,
                "lapses": 0,
                "obs_r": 0,
                "obs_s": 0,
                "obs_l": 0,
                "ortho_regularity": reg,
            }

        cal = _calibration(data, lang)
        ev = evaluate_word_mastery(text_val, rec=rec, fsrs_state=(s, d, dec, lrt, ivl_i, lps_i), cal=cal, lang=lang)
        ev["lang"] = lang
        ev["is_studied"] = True
        ev["is_phrase"] = False
        ev["fsrs_s"] = round(s if s > 0 else float(ivl_i), 1)
        ev["fsrs_d"] = round(d, 1)
        ev["ivl"] = ivl_i
        ev["lapses"] = lps_i
        return ev
    except Exception:
        return None

