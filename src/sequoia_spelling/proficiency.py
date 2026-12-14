"""FSRS-6 anchored 3-dimensional word mastery (Reading, Spelling, Listening/Speaking) & adaptive profile."""

from __future__ import annotations

import json
import math
import os
import re
import time
from typing import Any

if __package__:
    from . import data_store, deck_registry, i18n, languages
else:
    import data_store
    import deck_registry
    import i18n
    import languages

_DEFAULT_PROFICIENCY_PATH = os.path.join(os.path.dirname(__file__), "proficiency.json")
_PROFICIENCY_PATH = _DEFAULT_PROFICIENCY_PATH
_cache_path: str = ""
_cache_mtime: float = -1.0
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


def _active_proficiency_path() -> str:
    return data_store.resolve_data_file("proficiency.json", _PROFICIENCY_PATH, _DEFAULT_PROFICIENCY_PATH)


def load_proficiency() -> dict[str, Any]:
    """Load persisted 3D word proficiency profile with mtime caching."""
    global _cache_path, _cache_mtime, _cache_data
    base = _empty_store()
    path = _active_proficiency_path()
    if not os.path.exists(path):
        _cache_path = path
        _cache_mtime = -1.0
        _cache_data = None
        return base
    try:
        mtime = float(os.path.getmtime(path))
        if _cache_data is not None and _cache_path == path and mtime == _cache_mtime:
            return _cache_data
        with open(path, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
        if not isinstance(raw, dict):
            return base
        if isinstance(raw.get("words"), dict):
            base["words"] = raw["words"]
        if isinstance(raw.get("phrases"), dict):
            base["phrases"].update(raw["phrases"])
        if isinstance(raw.get("cal"), dict):
            for k in ("r_to_l", "r_to_s", "s_to_l"):
                if k in raw["cal"]:
                    base["cal"][k] = float(raw["cal"][k])
        if isinstance(raw.get("last_advice"), dict):
            base["last_advice"].update(raw["last_advice"])
        _cache_path = path
        _cache_mtime = mtime
        _cache_data = base
    except Exception:
        pass
    return base


def save_proficiency(data: dict[str, Any]) -> None:
    """Persist 3D word proficiency profile cleanly and refresh mtime cache."""
    global _cache_path, _cache_mtime, _cache_data
    path = _active_proficiency_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp_path = f"{path}.tmp"
        with open(tmp_path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
        os.replace(tmp_path, path)
        _cache_path = path
        _cache_mtime = float(os.path.getmtime(path))
        _cache_data = data
    except Exception:
        pass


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
    base = 100.0 * (1.0 - math.exp(-s / 12.0))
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


def _word_key(word: str) -> str:
    return str(word or "").strip().lower()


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
        new_val = 48.0 + eff_delta
    else:
        cur = _decayed_axis(rec, axis, now, stability, decay)
        if eff_delta >= 0:
            new_val = cur + eff_delta * (1.0 - 0.35 * (cur / 100.0))
        else:
            new_val = cur + eff_delta
    rec[axis] = round(max(0.0, min(float(soft_cap), new_val)), 2)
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
) -> None:
    wkey = _word_key(word)
    if not wkey:
        return
    w = max(0.1, float(weight))
    s, dec_d, dec, _lrt, ivl, _lps = _extract_card_fsrs(card)
    stab = max(s, float(ivl) if ivl > 0 else 4.0)
    rec = _ensure_word_rec(data, wkey)
    cal = data.setdefault("cal", {"r_to_l": 1.0, "r_to_s": 1.0, "s_to_l": 1.0})
    now = time.time()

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
        _apply_axis_delta(rec, "s", sd, stab, dec, now_ts=now)
        _apply_axis_delta(rec, "l", sd * 0.35, stab, dec, now_ts=now, is_primary=False)
        _calibrate_transfer(cal, rec, "s", str(outcome) == "pass")
    elif mode == "blind":
        sp_map = {"pass": 24.0, "corrected": 7.0, "fail": -16.0}
        sd = sp_map.get(str(outcome or "pass"), 7.0) * w
        _apply_axis_delta(rec, "s", sd, stab, dec, now_ts=now)
        _apply_axis_delta(rec, "l", sd * 0.45, stab, dec, now_ts=now, is_primary=False)
        _calibrate_transfer(cal, rec, "s", str(outcome) == "pass")
    elif mode == "shadow":
        sp_map = {"pass": 12.0, "corrected": 5.0, "fail": -10.0}
        sd = sp_map.get(str(outcome or "pass"), 5.0) * w
        _apply_axis_delta(rec, "s", sd, stab, dec, soft_cap=65.0, now_ts=now)
        _apply_axis_delta(rec, "r", sd * 0.35, stab, dec, soft_cap=75.0, now_ts=now, is_primary=False)


def record_study_event(
    word: str,
    mode: str,
    outcome: str | None = None,
    ease: int | None = None,
    card: Any = None,
    weight: float = 1.0,
) -> dict[str, Any]:
    """Update exact reading/spelling/listening axis scores in real time from a review/practice event."""
    data = load_proficiency()
    _apply_study_to_record(data, word, mode=mode, outcome=outcome, ease=ease, card=card, weight=weight)
    save_proficiency(data)
    return data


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
    save_proficiency(data)
    return data


def record_quiz_batch(
    results: list[dict[str, Any]],
    is_exam: bool = False,
    col: Any = None,
) -> dict[str, Any]:
    """Update Reading, Spelling, or Listening strictly per question type after quiz/exam submission."""
    data = load_proficiency()
    w = 1.25 if is_exam else 1.0
    cal = data.setdefault("cal", {"r_to_l": 1.0, "r_to_s": 1.0, "s_to_l": 1.0})
    now = time.time()

    r_deltas = {"correct": 18.0, "wrong": -16.0, "skipped": -8.0, "trap_caught": 22.0, "trap_failed": -28.0}
    l_deltas = {"correct": 22.0, "wrong": -16.0, "skipped": -8.0, "trap_caught": 25.0, "trap_failed": -28.0}
    s_deltas = {"correct": 24.0, "wrong": -16.0, "skipped": -10.0}
    bd_s_deltas = {"correct": 22.0, "wrong": -14.0, "skipped": -10.0}
    bd_l_deltas = {"correct": 20.0, "wrong": -14.0, "skipped": -10.0}

    for r in results:
        it = r.get("item") or {}
        word = str(it.get("word") or r.get("word") or "").strip()
        wkey = _word_key(word)
        if not wkey:
            continue
        rec = _ensure_word_rec(data, wkey)
        qtype = str(r.get("qtype") or it.get("qtype") or "en_to_cn")
        out = str(r.get("outcome", "skipped"))
        stab = max(4.0, float(it.get("ivl", 0) or 4.0))
        dec = 0.154

        if col is not None and int(it.get("cid", 0) or 0) > 0:
            try:
                c_obj = col.get_card(int(it["cid"]))
                s_c, _, dec_c, _, ivl_c, _ = _extract_card_fsrs(c_obj)
                stab = max(stab, s_c, float(ivl_c))
                dec = dec_c
            except Exception:
                pass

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

    save_proficiency(data)
    return data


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

    # Smooth empirical vs prior blend
    a_r = obs_r / (obs_r + 1.5)
    a_s = obs_s / (obs_s + 1.5)
    a_l = obs_l / (obs_l + 1.5)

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

    composite = round(0.85 * (0.35 * r_eff + 0.35 * s_eff + 0.30 * l_eff) + 0.15 * fsrs_mat)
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
        target_mids = set(word_ords.keys()) | set(basic_ords.keys())
        for ntid in target_mids:
            ord_i = word_ords[ntid] if ntid in word_ords else basic_ords[ntid]
            is_basic = ntid in basic_ords
            rows = col.db.all(
                """
                SELECT n.flds, c.ivl, c.lapses, c.data
                FROM cards c
                JOIN notes n ON n.id = c.nid
                WHERE n.mid = ? AND c.reps > 0
                """,
                int(ntid),
            )
            for flds_raw, ivl_raw, lapses_raw, data_raw in rows:
                parts = str(flds_raw or "").split("\x1f")
                if int(ord_i) >= len(parts):
                    continue
                word = deck_registry._strip_plain(parts[int(ord_i)])
                if is_basic and deck_registry.classify_text_as_english_kind(word) != "word":
                    if deck_registry.is_pure_cjk_meaning(word) and len(parts) > 1:
                        alt_ord = 1 if int(ord_i) == 0 else 0
                        alt_w = deck_registry._strip_plain(parts[alt_ord])
                        if deck_registry.classify_text_as_english_kind(alt_w) == "word":
                            word = alt_w
                        else:
                            continue
                    else:
                        continue
                wkey = _word_key(word)
                if not wkey or len(wkey) > 40:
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


def generate_adaptive_advice(
    profile: dict[str, Any],
    hstats: dict[str, Any] | None = None,
    checkup_nudge: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Produce concise next-step advice ONLY when plan pace, skill bottleneck, or checkup signals require adjustment."""
    studied = int(profile.get("studied_words", 0))
    if studied <= 0:
        return {"needed": False, "key": "steady", "text": "", "action_label": "", "action_cmd": ""}

    hs = hstats or {}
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
            "action_cmd": "sequoia:open_settings",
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
) -> dict[str, Any]:
    """Compute global 3D proficiency, per-word weakness ranking, and plan-aware adaptive advice."""
    data = load_proficiency()
    stored_words = data.get("words") or {}
    cal = data.get("cal") or {"r_to_l": 1.0, "r_to_s": 1.0, "s_to_l": 1.0}
    words_fsrs, db_phrase_studied = _collect_studied_words_fsrs(col)

    now = time.time()
    all_keys = set(words_fsrs.keys()) | set(stored_words.keys())
    word_evals: list[dict[str, Any]] = []
    for wkey in all_keys:
        rec = stored_words.get(wkey)
        fsrs_info = words_fsrs.get(wkey)
        word_disp = fsrs_info[0] if fsrs_info is not None else wkey
        fsrs_tuple = fsrs_info[1] if fsrs_info is not None else (0.0, 5.0, 0.154, 0, 0, 0)
        ev = evaluate_word_mastery(word_disp, rec=rec, fsrs_state=fsrs_tuple, cal=cal, now_ts=now)
        word_evals.append(ev)

    if not word_evals:
        empty_profile = {
            "studied_words": 0,
            "reading_pct": 0,
            "spelling_pct": 0,
            "listening_pct": 0,
            "composite_pct": 0,
            "bottleneck": None,
            "weak_words": [],
            "phrase_studied": db_phrase_studied,
            "cal": cal,
            "summary": "",
        }
        empty_profile["advice"] = generate_adaptive_advice(empty_profile, hstats, checkup_nudge)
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
    composite_pct = max(0, min(100, round(0.35 * reading_pct + 0.35 * spelling_pct + 0.30 * listening_pct)))

    dims = {"reading": reading_pct, "spelling": spelling_pct, "listening": listening_pct}
    gap = max(dims.values()) - min(dims.values())
    bottleneck = min(dims, key=lambda k: dims[k]) if (n >= 5 and gap >= 14) else None

    word_evals.sort(key=lambda x: (x["composite"], min(x["reading"], x["spelling"], x["listening"]), x["word"]))
    profile = {
        "studied_words": n,
        "reading_pct": reading_pct,
        "spelling_pct": spelling_pct,
        "listening_pct": listening_pct,
        "composite_pct": composite_pct,
        "bottleneck": bottleneck,
        "weak_words": word_evals[:8],
        "phrase_studied": db_phrase_studied,
        "cal": dict(cal),
    }
    profile["summary"] = generate_learner_summary(profile, hstats=hstats)
    profile["advice"] = generate_adaptive_advice(profile, hstats=hstats, checkup_nudge=checkup_nudge)
    return profile


_col_field_map_cache: dict[tuple[int, int], tuple[dict[int, int], dict[int, int], dict[int, int]]] = {}


def invalidate_field_map_cache() -> None:
    _col_field_map_cache.clear()


def _get_model_field_maps(col: Any) -> tuple[dict[int, int], dict[int, int], dict[int, int]]:
    """Cache (word_ntid->ord, phrase_ntid->ord, basic_ntid->ord) via adaptive deck_registry classification."""
    models = list(col.models.all())
    ckey = (id(col), len(models))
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
        _col_field_map_cache[ckey] = (word_ords, eng_ords, basic_ords)
    except Exception:
        pass
    return word_ords, eng_ords, basic_ords


def evaluate_card_or_note(col: Any, item_id: int, is_note: bool = False) -> dict[str, Any] | None:
    """Fast per-card / per-note 3D mastery lookup for Browser column & word detail popup."""
    if col is None or not item_id:
        return None
    try:
        word_ords, eng_ords, basic_ords = _get_model_field_maps(col)
        row = None
        card_obj = None
        if is_note:
            row = col.db.first(
                """
                SELECT n.mid, n.flds, COALESCE(c.ivl, 0), COALESCE(c.reps, 0), COALESCE(c.lapses, 0), COALESCE(c.data, '')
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
                c_list = note_obj.cards()
                card_obj = c_list[0] if c_list else None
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
        if mid in word_ords and word_ords[mid] < len(parts):
            text_val = deck_registry._strip_plain(parts[word_ords[mid]])
        elif mid in eng_ords and eng_ords[mid] < len(parts):
            text_val = deck_registry._strip_plain(parts[eng_ords[mid]])
            is_phrase = True
        elif mid in basic_ords and basic_ords[mid] < len(parts):
            cand = deck_registry._strip_plain(parts[basic_ords[mid]])
            ek = deck_registry.classify_text_as_english_kind(cand)
            if ek == "other" and deck_registry.is_pure_cjk_meaning(cand) and len(parts) > 1:
                alt_ord = 1 if basic_ords[mid] == 0 else 0
                alt_c = deck_registry._strip_plain(parts[alt_ord])
                alt_ek = deck_registry.classify_text_as_english_kind(alt_c)
                if alt_ek in ("word", "phrase"):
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

        lang = languages.resolve_card_language(col, card=card_obj, primary_text=text_val)
        data = load_proficiency()
        rec = (data.get("words") or {}).get(_word_key(text_val))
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

        cal = data.get("cal") or {"r_to_l": 1.0, "r_to_s": 1.0, "s_to_l": 1.0}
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
