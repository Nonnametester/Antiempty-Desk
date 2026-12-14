"""Multi-language detection, Unicode normalization, and deck/card routing for en, es, fr, de, ru."""

from __future__ import annotations

import html
import re
import unicodedata
from typing import Any

if __package__:
    from . import i18n
else:
    import i18n

SUPPORTED_LANGS: tuple[str, ...] = ("en", "es", "fr", "de", "ru")

LANG_META: dict[str, dict[str, Any]] = {
    "en": {
        "name": "英语",
        "short": "英",
        "tts_tl": "en-US",
        "special_chars": (),
        "base_reg": 0.68,
    },
    "es": {
        "name": "西班牙语",
        "short": "西",
        "tts_tl": "es-ES",
        "special_chars": ("á", "é", "í", "ó", "ú", "ü", "ñ"),
        "base_reg": 0.95,
    },
    "fr": {
        "name": "法语",
        "short": "法",
        "tts_tl": "fr-FR",
        "special_chars": ("é", "è", "ê", "ë", "à", "â", "ç", "î", "ï", "ô", "ù", "û", "œ"),
        "base_reg": 0.72,
    },
    "de": {
        "name": "德语",
        "short": "德",
        "tts_tl": "de-DE",
        "special_chars": ("ä", "ö", "ü", "ß"),
        "base_reg": 0.90,
    },
    "ru": {
        "name": "俄语",
        "short": "俄",
        "tts_tl": "ru-RU",
        "special_chars": ("а", "е", "ё", "и", "о", "у", "ы", "э", "ю", "я", "й", "ь", "ъ"),
        "base_reg": 0.86,
    },
}

_SOUND_RE = re.compile(r"\[sound:([^\]]+)\]")
_CYRILLIC_RE = re.compile(r"[\u0400-\u04FF]")
_LATIN_EXT_RE = re.compile(r"[A-Za-z\u00C0-\u024F]")

_HINT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("es", re.compile(r"(?:^|[^a-z])(spanish|espanol|español|dele|castellano)(?:[^a-z]|$)|西班牙|西语", re.I)),
    ("fr", re.compile(r"(?:^|[^a-z])(french|francais|français|delf|dalf|tcf)(?:[^a-z]|$)|法语|法文", re.I)),
    ("de", re.compile(r"(?:^|[^a-z])(german|deutsch|goethe|testdaf|daf)(?:[^a-z]|$)|德语|德文", re.I)),
    ("ru", re.compile(r"(?:^|[^a-z])(russian|russkiy|torfl|трки)(?:[^a-z]|$)|русск|俄语|俄文", re.I)),
    ("en", re.compile(r"(?:^|[^a-z])(english|cet4|cet6|ielts|toefl|gre)(?:[^a-z]|$)|英语|英文|四级|六级|雅思|托福|考研词", re.I)),
)

_ES_CHARS = frozenset("ñ¿¡áíóú")
_DE_CHARS = frozenset("äßö")
_FR_CHARS = frozenset("çœæàèêëîïôùû")
_RU_VOWELS = frozenset("аеёиоуыэюяАЕЁИОУЫЭЮЯ")

_DECK_LANG_CACHE: dict[tuple[int, int, str], str] = {}


def get_lang_meta(lang: str) -> dict[str, Any]:
    code = lang if lang in LANG_META else "en"
    meta = dict(LANG_META[code])
    meta["name"] = i18n.tr(f"study_lang_{code}")
    meta["short"] = i18n.tr(f"study_lang_{code}_short")
    return meta


def get_tts_tl(lang: str) -> str:
    return str(get_lang_meta(lang).get("tts_tl", "en-US"))


def get_special_chars(lang: str) -> tuple[str, ...]:
    return tuple(get_lang_meta(lang).get("special_chars") or ())


def _clean_plain(raw: str) -> str:
    txt = _SOUND_RE.sub("", str(raw or ""))
    txt = re.sub(r"<br\s*/?>", " ", txt, flags=re.I)
    txt = re.sub(r"<[^>]+>", "", txt)
    txt = html.unescape(txt)
    return re.sub(r"\s+", " ", txt).strip()


def _is_latin_or_cyrillic_letter(ch: str) -> bool:
    if not ch.isalpha():
        return False
    cp = ord(ch)
    return (
        (0x0041 <= cp <= 0x024F)
        or (0x0400 <= cp <= 0x04FF)
        or (0x1E00 <= cp <= 0x1EFF)
    )


def is_target_language_text(text: str) -> tuple[bool, str]:
    """Return (True, 'word'|'phrase') for supported Latin/Cyrillic study items, else (False, 'other')."""
    clean = _clean_plain(text)
    if not clean:
        return False, "other"
    # Strip trailing punctuation like ? ! . for classification check
    core = clean.strip("¿¡?!.,;:()\"'«»—–- ")
    if not core:
        return False, "other"

    letters = sum(1 for c in core if _is_latin_or_cyrillic_letter(c))
    if letters == 0:
        return False, "other"

    tokens = core.split()
    if len(tokens) <= 3 and len(core) <= 38:
        valid_word = True
        for tok in tokens:
            t_clean = tok.strip("'’-‐-")
            if not t_clean or not all(_is_latin_or_cyrillic_letter(c) or c in "'’-‐-" for c in t_clean):
                valid_word = False
                break
        if valid_word:
            return True, "word"

    if letters >= 4 and letters * 2 >= len(core.replace(" ", "")):
        return True, "phrase"
    return False, "other"


def detect_hint_language(name: str) -> str | None:
    """Detect language from deck, note-type, or field names if explicitly named."""
    txt = str(name or "").strip()
    if not txt:
        return None
    if _CYRILLIC_RE.search(txt):
        return "ru"
    for lang, pat in _HINT_PATTERNS:
        if pat.search(txt):
            return lang
    return None


def detect_text_language(text: str) -> str | None:
    """Detect language from a single word or sentence using Unicode script and orthography cues."""
    clean = _clean_plain(text)
    if not clean:
        return None
    if _CYRILLIC_RE.search(clean):
        return "ru"

    low = clean.lower()
    if any(ch in low for ch in ("ñ", "¿", "¡")):
        return "es"
    if any(ch in low for ch in ("ß", "ä", "ö")):
        return "de"
    if any(ch in low for ch in ("ç", "œ", "æ", "à", "è", "ê", "ë", "î", "ï", "ô", "ù", "û")):
        return "fr"
    if any(ch in low for ch in ("á", "í", "ó", "ú")):
        return "es"
    if "ü" in low:
        return "de"
    if "é" in low:
        # Distinguish common French -é/-ée vs Spanish -ción/-ión
        if re.search(r"(?:tion|é[es]?$|^être|^ét)", low):
            return "fr"
        return "es" if re.search(r"(?:ción|sión|ía$|^[gq]u)", low) else "fr"
    return None


def score_text_languages(texts: list[str]) -> str:
    """Score a batch of card texts to determine the dominant language of a deck."""
    scores = {k: 0.0 for k in SUPPORTED_LANGS}
    for raw in texts:
        clean = _clean_plain(raw)
        if not clean:
            continue
        if _CYRILLIC_RE.search(clean):
            scores["ru"] += 5.0
            continue
        low = clean.lower()
        explicit = detect_text_language(clean)
        if explicit:
            scores[explicit] += 3.0
        # Weak lexical suffixes for unaccented words in pure ASCII decks
        if re.search(r"\b(der|die|das|ein|eine|ich|und|ist|haben|sein|nicht|haus|baum|freund|buch|schon)\b", low) or low.endswith(("ung", "heit", "keit", "schaft", "chen")):
            scores["de"] += 1.0
        if re.search(r"\b(el|la|los|las|un|una|yo|hola|gracias|hablar|comer|vivir|amigo|casa|bueno|por favor)\b", low) or low.endswith(("ar", "er", "ir", "ción", "dad", "mente")):
            scores["es"] += 0.6
        if re.search(r"\b(le|la|les|un|une|bonjour|merci|avec|pour|dans|mais|oui|non|ami|maison|parler)\b", low) or low.endswith(("eux", "eau", "oir", "ment", "tion")):
            scores["fr"] += 0.6
        if re.search(r"\b(the|and|with|for|that|this|from|about|hello|have|word|study|time)\b", low):
            scores["en"] += 0.5

    best_lang = "en"
    best_score = 0.0
    for lang in ("ru", "es", "fr", "de"):
        if scores[lang] > best_score and scores[lang] >= 1.5:
            best_score = scores[lang]
            best_lang = lang
    return best_lang


def invalidate_deck_lang_cache() -> None:
    _DECK_LANG_CACHE.clear()


def detect_deck_language(col: Any, top_did: int, deck_name: str = "") -> str:
    """Detect the language of a deck from its name, note types, or sampled cards (cached)."""
    if col is None or not top_did:
        hint = detect_hint_language(deck_name)
        return hint or "en"

    d_name = deck_name
    if not d_name:
        try:
            d_obj = col.decks.get(int(top_did))
            if d_obj is not None:
                d_name = str(d_obj.get("name", ""))
        except Exception:
            d_name = ""

    ckey = (id(col), int(top_did), d_name)
    if ckey in _DECK_LANG_CACHE:
        return _DECK_LANG_CACHE[ckey]

    hint = detect_hint_language(d_name)
    if hint:
        _DECK_LANG_CACHE[ckey] = hint
        return hint

    samples: list[str] = []
    model_hints: dict[str, int] = {}
    try:
        child_ids = [int(top_did)] + [int(sid) for _, sid in col.decks.children(int(top_did))]
        ph = ",".join("?" for _ in child_ids)
        rows = col.db.all(
            f"SELECT n.mid, n.flds FROM cards c JOIN notes n ON c.nid = n.id WHERE (c.did IN ({ph}) OR c.odid IN ({ph})) LIMIT 28",
            *child_ids,
            *child_ids,
        )
        seen_mids: set[int] = set()
        for mid_r, flds_raw in rows:
            mid_i = int(mid_r or 0)
            if mid_i not in seen_mids:
                seen_mids.add(mid_i)
                m = col.models.get(mid_i)
                if m is not None:
                    mh = detect_hint_language(str(m.get("name", "")))
                    if mh:
                        model_hints[mh] = model_hints.get(mh, 0) + 1
                    for f in m.get("flds") or []:
                        fh = detect_hint_language(str(f.get("name", "")))
                        if fh:
                            model_hints[fh] = model_hints.get(fh, 0) + 1
            parts = str(flds_raw or "").split("\x1f")
            if parts:
                samples.append(parts[0])
                if len(parts) > 1:
                    samples.append(parts[1])
    except Exception:
        pass

    if model_hints:
        lang = max(model_hints.items(), key=lambda x: x[1])[0]
    else:
        lang = score_text_languages(samples[:28])
    _DECK_LANG_CACHE[ckey] = lang
    return lang


def resolve_card_language(
    col: Any,
    card: Any = None,
    note: Any = None,
    primary_text: str = "",
    deck_name: str = "",
) -> str:
    """Resolve effective language ('en'|'es'|'fr'|'de'|'ru') for any card/note."""
    if note is None and card is not None:
        try:
            note = card.note()
        except Exception:
            note = None

    if primary_text and _CYRILLIC_RE.search(primary_text):
        return "ru"

    # Strongest unambiguous markers in the word itself
    text_lang = detect_text_language(primary_text) if primary_text else None
    if text_lang == "ru":
        return "ru"

    # Deck context (handles pure-ASCII words inside Spanish/French/German decks accurately)
    if col is not None and card is not None:
        try:
            eff_did = int(getattr(card, "odid", 0) or 0) or int(getattr(card, "did", 0) or 0)
            if eff_did > 0:
                d_obj = col.decks.get(eff_did)
                d_full = str(d_obj.get("name", "")) if d_obj is not None else deck_name
                top_name = d_full.split("::", 1)[0]
                top_obj = col.decks.by_name(top_name) if top_name else d_obj
                top_did = int(top_obj["id"]) if top_obj is not None else eff_did
                d_lang = detect_deck_language(col, top_did, deck_name=top_name or d_full)
                if d_lang != "en":
                    return d_lang
                # If deck defaulted to 'en', still check text cues in case mixed-language deck
                if text_lang:
                    return text_lang
                return "en"
        except Exception:
            pass

    if deck_name:
        dh = detect_hint_language(deck_name)
        if dh:
            return dh

    if note is not None:
        try:
            model = note.note_type() if hasattr(note, "note_type") else None
            if isinstance(model, dict):
                mh = detect_hint_language(str(model.get("name", "")))
                if mh:
                    return mh
                for f in model.get("flds") or []:
                    fh = detect_hint_language(str(f.get("name", "")))
                    if fh:
                        return fh
        except Exception:
            pass

    if text_lang:
        return text_lang
    return "en"


def normalize_for_match(text: str, lang: str = "en", lenient: bool = True) -> str:
    """Normalize a typed answer or target word across en/es/fr/de/ru cleanly."""
    clean = _clean_plain(text).lower()
    if not clean:
        return ""
    if lenient:
        if lang == "ru":
            clean = clean.replace("ё", "е")
        else:
            clean = clean.replace("ß", "ss").replace("œ", "oe").replace("æ", "ae")
            decomposed = unicodedata.normalize("NFKD", clean)
            clean = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return "".join(ch for ch in clean if _is_latin_or_cyrillic_letter(ch))
