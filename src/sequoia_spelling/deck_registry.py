"""Adaptive deck-role resolution, rename-safe deck ID binding, and universal English card field extraction."""

from __future__ import annotations

import html
import re
from typing import Any, Callable

if __package__:
    from . import languages
else:
    import languages

DEFAULT_CORE_NAME = "01 四级真题核心词（1162词 · 先背这个）"
DEFAULT_VOCAB_NAME = "00 我的生词本（YouTube·美剧警报词）"
DEFAULT_PHRASE_NAME = "02 实用日常口语短语（5928条 · 听说提效）"
DEFAULT_ADV_NAME = "03 四级全量进阶词（补齐剩余词 · 背完01再开）"
FALLBACK_VOCAB_NAME = "我的生词本"
PREFERRED_NOTE_TYPE = "听读双效英语词卡"

_TEMP_DECK_NAMES = frozenset(
    {
        "🎮 自由练习（不改FSRS进度）",
        "🔥 拼写错词回炉（不改FSRS进度）",
        "⏩ 提前复习（低权重计入进度）",
    }
)

_SOUND_RE = re.compile(r"\[sound:([^\]]+)\]")
_WORD_TEXT_RE = re.compile(r"^[A-Za-z][A-Za-z0-9'\-]{0,34}(?:\s+[A-Za-z0-9'\-]{1,20}){0,2}$")
_EN_ALPHA_RE = re.compile(r"[A-Za-z]")


def short_deck_label(name: str) -> str:
    """Strip parenthetical suffixes for compact Hero & filter-bar labels."""
    clean = re.sub(r"[（(][^（）()]*[）)]\s*$", "", (name or "").strip()).strip()
    return clean or (name or "").strip()


def get_goal_meta(cfg: dict[str, Any] | None) -> tuple[str, str]:
    """Return (goal_name, exam_date_str) from config cleanly; empty values stay empty."""
    if not isinstance(cfg, dict):
        return "", ""
    goal_name = str(cfg.get("goal_name") or "").strip()
    raw_date = cfg.get("cet4_exam_date", "")
    exam_date = "" if raw_date is None else str(raw_date).strip()
    return goal_name, exam_date


def _strip_plain(raw: str) -> str:
    txt = _SOUND_RE.sub("", str(raw or ""))
    txt = re.sub(r"<br\s*/?>", " ", txt, flags=re.I)
    txt = re.sub(r"<[^>]+>", "", txt)
    txt = html.unescape(txt)
    return re.sub(r"\s+", " ", txt).strip()


def _extract_sound(raw: str) -> str:
    m = _SOUND_RE.search(str(raw or ""))
    return m.group(1).strip() if m else ""


def classify_model(model: Any) -> dict[str, Any]:
    """Inspect an Anki note type and map semantic English learning field roles."""
    if not isinstance(model, dict):
        return {"kind": "other", "fields": {}, "ords": {}}

    flds = list(model.get("flds") or [])
    by_low: dict[str, tuple[int, str]] = {}
    ordered: list[tuple[int, str]] = []
    for idx, f in enumerate(flds):
        name = str(f.get("name", "")).strip()
        ord_i = int(f.get("ord", idx))
        if name:
            ordered.append((ord_i, name))
            low = re.sub(r"[\s_\-]+", "", name.lower())
            by_low.setdefault(low, (ord_i, name))

    def _pick(*candidates: str) -> tuple[int, str] | None:
        for c in candidates:
            hit = by_low.get(c)
            if hit is not None:
                return hit
        return None

    word_f = _pick(
        "word", "vocabulary", "vocab", "spelling", "headword", "term",
        "spanish", "espanol", "español", "palabra",
        "french", "francais", "français", "mot",
        "german", "deutsch", "wort",
        "russian", "russkiy", "слово", "русский",
        "单词", "词汇",
    )
    phrase_f = None if word_f is not None else _pick(
        "english", "phrase", "expression", "spoken", "sentence", "idiom", "frase", "satz", "предложение", "短语", "口语", "句子"
    )
    front_f = _pick("front", "正面", "文字", "question", "prompt", "vorderseite", "anverso", "recto", "лицо")
    back_f = _pick("back", "背面", "释义", "answer", "meaning", "rückseite", "reverso", "verso", "оборот")
    meaning_cn_f = _pick(
        "meaningcn", "meaning", "cn", "chinese", "translation", "trans", "def", "definition",
        "traduction", "bedeutung", "significado", "перевод", "значение",
        "中文", "中文释义", "释义",
    ) or back_f
    meaning_en_f = _pick("meaningen", "endef", "engdef", "definitionen", "englishdef", "英英释义")
    phonetic_us_f = _pick("phoneticus", "phonetic", "ipa", "usphonetic", "transcription", "транскрипция", "音标", "美音音标", "美音")
    phonetic_uk_f = _pick("phoneticuk", "ukphonetic", "英音音标", "英音")
    audio_f = _pick("audio", "audious", "audiouk", "pronunciation", "sound", "voice", "aussprache", "аудио", "音频", "发音")
    example_en_f = _pick("exampleen", "example", "sentenceen", "sentences", "例句", "英文例句")
    example_cn_f = _pick("examplecn", "sentencecn", "例句中文", "例句翻译")
    line_f = _pick("line", "context", "原句")
    tip_f = _pick("tip", "note", "notes", "解析")

    if word_f is not None:
        kind = "word"
        primary_f = word_f
    elif phrase_f is not None:
        kind = "phrase"
        primary_f = phrase_f
    elif front_f is not None and (meaning_cn_f is not None or len(ordered) >= 2):
        kind = "basic"
        primary_f = front_f
        if meaning_cn_f is None and len(ordered) >= 2:
            meaning_cn_f = ordered[1]
    elif len(ordered) >= 2:
        kind = "basic"
        primary_f = ordered[0]
        if meaning_cn_f is None:
            meaning_cn_f = ordered[1]
    else:
        kind = "other"
        primary_f = None

    spec_map = {
        "primary": primary_f,
        "word": word_f,
        "phrase": phrase_f,
        "front": front_f,
        "back": back_f,
        "meaning_cn": meaning_cn_f,
        "meaning_en": meaning_en_f,
        "phonetic_us": phonetic_us_f,
        "phonetic_uk": phonetic_uk_f,
        "audio": audio_f,
        "example_en": example_en_f,
        "example_cn": example_cn_f,
        "line": line_f,
        "tip": tip_f,
    }
    fields: dict[str, str] = {}
    ords: dict[str, int] = {}
    for k, val in spec_map.items():
        if val is not None:
            ords[k] = val[0]
            fields[k] = val[1]
    return {"kind": kind, "fields": fields, "ords": ords}


def classify_text_as_english_kind(text: str) -> str:
    """Distinguish single target-language word vs phrase vs non-target content for Basic decks."""
    ok, kind = languages.is_target_language_text(text)
    return kind if ok else "other"


def extract_note_fields(note: Any) -> dict[str, Any]:
    """Extract normalized word/phrase/meaning/phonetic/audio fields from any supported note."""
    empty: dict[str, Any] = {
        "kind": "other",
        "word": "",
        "english": "",
        "meaning_cn": "",
        "meaning_en": "",
        "phonetic_us": "",
        "phonetic_uk": "",
        "audio_raw": "",
        "audio_file": "",
        "example_en": "",
        "example_cn": "",
        "line": "",
        "is_strict_model": False,
    }
    if note is None:
        return empty
    try:
        model = note.note_type() if hasattr(note, "note_type") else None
    except Exception:
        model = None

    cls = classify_model(model) if model is not None else {"kind": "other", "fields": {}, "ords": {}}
    fmap = cls.get("fields") or {}
    model_kind = str(cls.get("kind") or "other")

    def _raw(role: str) -> str:
        fn = fmap.get(role)
        if fn and fn in note:
            return str(note[fn] or "")
        return ""

    if model_kind == "other":
        # Fallback for mock/legacy notes lacking note_type()
        if "Word" in note:
            model_kind = "word"
            fmap = {"primary": "Word", "meaning_cn": "MeaningCN" if "MeaningCN" in note else "", "phonetic_us": "PhoneticUS" if "PhoneticUS" in note else "", "audio": "Audio" if "Audio" in note else "", "example_en": "ExampleEn" if "ExampleEn" in note else ""}
        elif "English" in note:
            model_kind = "phrase"
            fmap = {"primary": "English", "meaning_cn": "Meaning" if "Meaning" in note else "", "line": "Line" if "Line" in note else ""}
        else:
            return empty

    primary_raw = _raw("primary")
    primary_clean = _strip_plain(primary_raw)
    if not primary_clean:
        return empty

    audio_raw = _raw("audio")
    audio_file = _extract_sound(audio_raw) or _extract_sound(primary_raw)

    resolved_kind = model_kind
    if model_kind == "basic":
        resolved_kind = classify_text_as_english_kind(primary_clean)
        if resolved_kind == "other":
            return empty

    if resolved_kind == "word" and len(primary_clean) > 40:
        return empty

    return {
        "kind": resolved_kind,
        "word": primary_clean if resolved_kind == "word" else "",
        "english": primary_clean if resolved_kind == "phrase" else "",
        "meaning_cn": _raw("meaning_cn").strip(),
        "meaning_en": _raw("meaning_en").strip(),
        "phonetic_us": _strip_plain(_raw("phonetic_us")),
        "phonetic_uk": _strip_plain(_raw("phonetic_uk")),
        "audio_raw": audio_raw.strip(),
        "audio_file": audio_file,
        "example_en": _strip_plain(_raw("example_en")),
        "example_cn": _strip_plain(_raw("example_cn")),
        "line": _strip_plain(_raw("line")),
        "is_strict_model": model_kind in ("word", "phrase"),
    }


def list_top_decks_classified(col: Any) -> list[dict[str, Any]]:
    """List top-level regular decks with card counts, studied counts, and inferred content kind."""
    if col is None:
        return []

    top_by_id: dict[int, dict[str, Any]] = {}
    did_to_top: dict[int, int] = {}

    all_decks = list(col.decks.all())
    by_name = {str(d.get("name", "")): d for d in all_decks}

    for d in all_decks:
        did = int(d["id"])
        name = str(d.get("name", ""))
        if name in _TEMP_DECK_NAMES or col.decks.is_filtered(did):
            continue
        top_name = name.split("::", 1)[0]
        if top_name in _TEMP_DECK_NAMES:
            continue
        top_obj = by_name.get(top_name, d)
        top_did = int(top_obj["id"])
        did_to_top[did] = top_did
        if "::" not in name and top_did not in top_by_id:
            top_by_id[top_did] = {
                "id": top_did,
                "name": name,
                "short_name": short_deck_label(name),
                "count": 0,
                "studied": 0,
                "word_cnt": 0,
                "phrase_cnt": 0,
                "basic_cnt": 0,
                "other_cnt": 0,
                "kind": "other",
            }

    model_cls: dict[int, dict[str, Any]] = {}
    try:
        for m in col.models.all():
            model_cls[int(m["id"])] = classify_model(m)
    except Exception:
        pass

    basic_sample_kind: dict[int, str] = {}
    try:
        rows = col.db.all(
            """
            SELECT c.did, c.odid, n.mid, COUNT(*), COALESCE(SUM(CASE WHEN c.type != 0 THEN 1 ELSE 0 END), 0)
            FROM cards c
            JOIN notes n ON c.nid = n.id
            GROUP BY c.did, c.odid, n.mid
            """
        )
        for did_r, odid_r, mid_r, cnt_r, stud_r in rows:
            eff_did = int(odid_r or 0) if int(odid_r or 0) > 0 else int(did_r or 0)
            top_did = did_to_top.get(eff_did)
            if top_did is None or top_did not in top_by_id:
                continue
            entry = top_by_id[top_did]
            cnt_i = int(cnt_r or 0)
            stud_i = int(stud_r or 0)
            entry["count"] += cnt_i
            entry["studied"] += stud_i
            m_info = model_cls.get(int(mid_r or 0), {"kind": "other"})
            mk = m_info["kind"]
            if mk == "basic":
                b_kind = basic_sample_kind.get(top_did)
                if b_kind is None:
                    b_kind = _probe_basic_deck_kind(col, top_did, m_info)
                    basic_sample_kind[top_did] = b_kind
                mk = b_kind
            if mk == "word":
                entry["word_cnt"] += cnt_i
            elif mk == "phrase":
                entry["phrase_cnt"] += cnt_i
            else:
                entry["other_cnt"] += cnt_i
    except Exception:
        pass

    out: list[dict[str, Any]] = []
    for entry in top_by_id.values():
        if entry["count"] <= 0:
            continue
        if entry["word_cnt"] > 0 and entry["word_cnt"] >= entry["phrase_cnt"]:
            entry["kind"] = "word"
        elif entry["phrase_cnt"] > 0:
            entry["kind"] = "phrase"
        else:
            entry["kind"] = "other"
        entry["lang"] = languages.detect_deck_language(col, int(entry["id"]), deck_name=str(entry["name"]))
        out.append(entry)
    out.sort(key=lambda x: x["name"])
    return out


def _probe_basic_deck_kind(col: Any, top_did: int, model_info: dict[str, Any]) -> str:
    """Sample a few notes from a Basic Front/Back deck to distinguish English vocab from non-vocab decks."""
    primary_ord = (model_info.get("ords") or {}).get("primary", 0)
    try:
        child_ids = [int(top_did)] + [int(sid) for _, sid in col.decks.children(int(top_did))]
        ph = ",".join("?" for _ in child_ids)
        rows = col.db.all(
            f"SELECT n.flds FROM cards c JOIN notes n ON c.nid = n.id WHERE (c.did IN ({ph}) OR c.odid IN ({ph})) LIMIT 12",
            *child_ids,
            *child_ids,
        )
        if not rows:
            return "other"
        counts = {"word": 0, "phrase": 0, "other": 0}
        for (flds_raw,) in rows:
            parts = str(flds_raw or "").split("\x1f")
            txt = parts[primary_ord] if primary_ord < len(parts) else ""
            counts[classify_text_as_english_kind(txt)] += 1
        if counts["word"] > 0 and counts["word"] * 2 >= len(rows):
            return "word"
        if counts["phrase"] > 0 and counts["phrase"] * 2 >= len(rows):
            return "phrase"
    except Exception:
        pass
    return "other"


def _is_valid_regular_deck(col: Any, did: int) -> dict[str, Any] | None:
    if col is None or not did:
        return None
    try:
        d = col.decks.get(int(did))
        if d is None:
            return None
        name = str(d.get("name", ""))
        if not name or name in _TEMP_DECK_NAMES or col.decks.is_filtered(int(did)):
            return None
        return d
    except Exception:
        return None


def resolve_roles(col: Any, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Resolve core/vocab/phrase/adv deck roles cleanly by bound ID first, then smart auto-detection."""
    decks = list_top_decks_classified(col)
    by_id = {int(d["id"]): d for d in decks}
    word_decks = [d for d in decks if d["kind"] == "word"]
    phrase_decks = [d for d in decks if d["kind"] == "phrase"]

    def _bound_id(cfg_key: str) -> int:
        if not isinstance(cfg, dict):
            return 0
        try:
            did = int(cfg.get(cfg_key) or 0)
        except Exception:
            return 0
        if did in by_id:
            return did
        d_obj = _is_valid_regular_deck(col, did)
        if d_obj is not None and int(did) != 1:
            return did
        return 0

    vocab_did = _bound_id("vocab_deck_id")
    phrase_did = _bound_id("phrase_deck_id")
    core_did = _bound_id("core_deck_id")
    adv_did = _bound_id("adv_deck_id")

    # Auto-detect vocab deck ONLY when its name signals vocab/生词 (so main decks aren't hijacked)
    if not vocab_did:
        for d in word_decks or decks:
            nm = d["name"].lower()
            if d["id"] not in (core_did, phrase_did, adv_did) and (
                "生词" in nm or "vocab" in nm or "notebook" in nm or nm.startswith("00")
            ):
                vocab_did = int(d["id"])
                break

    # Auto-detect phrase deck (phrase-typed decks first, then name hints)
    if not phrase_did:
        for d in phrase_decks:
            if d["id"] not in (core_did, vocab_did, adv_did):
                phrase_did = int(d["id"])
                break
    if not phrase_did:
        for d in decks:
            nm = d["name"].lower()
            if d["id"] not in (core_did, vocab_did, adv_did) and (
                "口语" in nm or "短语" in nm or "phrase" in nm or "spoken" in nm or nm.startswith("02")
            ):
                phrase_did = int(d["id"])
                break

    # Auto-detect core word deck (name signal -> highest-studied word deck -> first word deck -> first deck)
    if not core_did:
        word_cands = [d for d in word_decks if d["id"] not in (vocab_did, phrase_did, adv_did)]
        for d in word_cands:
            nm = d["name"].lower()
            if "核心" in nm or "core" in nm or "真题" in nm or nm.startswith("01"):
                core_did = int(d["id"])
                break
        if not core_did and word_cands:
            studied_cands = [d for d in word_cands if d["studied"] > 0]
            pick_pool = studied_cands if studied_cands else word_cands
            core_did = int(pick_pool[0]["id"])
        if not core_did:
            non_phrase = [d for d in decks if d["id"] not in (vocab_did, phrase_did, adv_did)]
            if non_phrase:
                core_did = int(non_phrase[0]["id"])
            elif decks:
                core_did = int(decks[0]["id"])

    # Auto-detect advanced/secondary word deck
    if not adv_did:
        adv_cands = [d for d in word_decks if d["id"] not in (core_did, vocab_did, phrase_did)]
        for d in adv_cands:
            nm = d["name"].lower()
            if "进阶" in nm or "全量" in nm or "拓展" in nm or "adv" in nm or nm.startswith("03"):
                adv_did = int(d["id"])
                break
        if not adv_did and adv_cands:
            adv_did = int(adv_cands[0]["id"])

    def _info(did: int) -> tuple[str, str]:
        if not did:
            return "", ""
        if did in by_id:
            return str(by_id[did]["name"]), str(by_id[did]["short_name"])
        d_obj = _is_valid_regular_deck(col, did)
        if d_obj is not None:
            nm = str(d_obj["name"])
            return nm, short_deck_label(nm)
        return "", ""

    core_name, core_short = _info(core_did)
    vocab_name, vocab_short = _info(vocab_did)
    phrase_name, phrase_short = _info(phrase_did)
    adv_name, adv_short = _info(adv_did)

    word_dids: list[int] = []
    seen_wd: set[int] = set()
    for d_id in [core_did, adv_did, vocab_did] + [int(d["id"]) for d in word_decks]:
        if d_id and d_id not in seen_wd and d_id != phrase_did:
            seen_wd.add(d_id)
            word_dids.append(d_id)
    if not word_dids and decks:
        word_dids = [int(d["id"]) for d in decks if int(d["id"]) != phrase_did] or [int(decks[0]["id"])]

    resolved_word_decks: list[dict[str, Any]] = []
    for d_id in word_dids:
        if d_id in by_id:
            resolved_word_decks.append(by_id[d_id])
        else:
            nm, snm = _info(d_id)
            if nm:
                resolved_word_decks.append({"id": d_id, "name": nm, "short_name": snm, "kind": "word", "count": 0, "studied": 0})

    return {
        "core_did": core_did,
        "core_name": core_name,
        "core_short": core_short,
        "vocab_did": vocab_did,
        "vocab_name": vocab_name,
        "vocab_short": vocab_short,
        "phrase_did": phrase_did,
        "phrase_name": phrase_name,
        "phrase_short": phrase_short,
        "adv_did": adv_did,
        "adv_name": adv_name,
        "adv_short": adv_short,
        "word_dids": word_dids,
        "word_decks": resolved_word_decks,
        "phrase_decks": phrase_decks,
        "all_decks": decks,
    }


def ensure_role_ids_bound(
    col: Any,
    get_cfg_fn: Callable[[], dict[str, Any]],
    save_cfg_fn: Callable[[dict[str, Any]], None],
) -> dict[str, Any]:
    """Resolve roles and persist auto-detected numeric deck IDs so deck renames never lose bindings."""
    cfg = get_cfg_fn()
    roles = resolve_roles(col, cfg)
    if col is None:
        return roles

    mapping = (
        ("core_deck_id", "core_did"),
        ("vocab_deck_id", "vocab_did"),
        ("phrase_deck_id", "phrase_did"),
        ("adv_deck_id", "adv_did"),
    )
    changed = False
    for cfg_key, role_key in mapping:
        cur_val = int(cfg.get(cfg_key) or 0)
        resolved_val = int(roles.get(role_key) or 0)
        if cur_val <= 0 and resolved_val > 0:
            cfg[cfg_key] = resolved_val
            changed = True
        elif cur_val > 0 and _is_valid_regular_deck(col, cur_val) is None:
            cfg[cfg_key] = resolved_val
            changed = True
    if changed:
        save_cfg_fn(cfg)
    return roles


def find_vocab_note_model(col: Any) -> tuple[Any, dict[str, Any]]:
    """Pick best available note type for adding English vocabulary words (adaptive fallback)."""
    empty_cls = {"kind": "other", "fields": {}, "ords": {}}
    if col is None:
        return None, empty_cls
    try:
        pref = col.models.by_name(PREFERRED_NOTE_TYPE)
        if pref is not None:
            return pref, classify_model(pref)

        models = list(col.models.all())
        word_cands: list[tuple[int, Any, dict[str, Any]]] = []
        basic_cands: list[tuple[int, Any, dict[str, Any]]] = []
        for m in models:
            cls = classify_model(m)
            flds = cls.get("fields") or {}
            if cls["kind"] == "word" and flds.get("primary") and flds.get("meaning_cn"):
                score = len(flds)
                word_cands.append((score, m, cls))
            elif cls["kind"] == "basic" and flds.get("primary") and flds.get("meaning_cn"):
                score = len(flds)
                if "basic" in str(m.get("name", "")).lower() or "基础" in str(m.get("name", "")):
                    score += 5
                basic_cands.append((score, m, cls))
        if word_cands:
            word_cands.sort(key=lambda x: x[0], reverse=True)
            _, best_m, best_cls = word_cands[0]
            return best_m, best_cls
        if basic_cands:
            basic_cands.sort(key=lambda x: x[0], reverse=True)
            _, best_m, best_cls = basic_cands[0]
            return best_m, best_cls
    except Exception:
        pass
    return None, empty_cls
