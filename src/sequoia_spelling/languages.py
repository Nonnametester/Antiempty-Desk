"""Multi-language detection, Unicode normalization, and deck/card routing for en, es, fr, de, ru."""

from __future__ import annotations

import html
import re
import unicodedata
from typing import Any, Callable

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
# Strict standard Russian Cyrillic letters ONLY (excludes U+04D8/U+04D9 Cyrillic schwa "ә" used as IPA in English dictionaries!)
_CYRILLIC_RE = re.compile(r"[\u0410-\u044F\u0401\u0451]")
_LATIN_EXT_RE = re.compile(r"[A-Za-z\u00C0-\u024F]")
_RU_STRESS_RE = re.compile(r"[\u0301\u0300]")
_STYLE_SCRIPT_RE = re.compile(r"<(?:style|script)\b[^>]*>.*?</(?:style|script)>", re.I | re.S)
_IPA_SEG_RE = re.compile(r"(?:/[^/\n]{2,48}/|\[[^\]\n]{2,48}\])")

_HINT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("es", re.compile(r"(?:^|[^a-z])(spanish|espanol|español|dele|castellano|castilian|spain|palabra)(?:[^a-z]|$)|西班牙|西语|西文", re.I)),
    ("fr", re.compile(r"(?:^|[^a-z])(french|francais|français|delf|dalf|tcf|tef)(?:[^a-z]|$)|法语|法文", re.I)),
    ("de", re.compile(r"(?:^|[^a-z])(german|deutsch|goethe|testdaf|daf|vokabel)(?:[^a-z]|$)|德语|德文", re.I)),
    ("ru", re.compile(r"(?:^|[^a-z])(russian|russkiy|torfl|трки)(?:[^a-z]|$)|русск|俄语|俄文", re.I)),
    ("en", re.compile(r"(?:^|[^a-z])(english|cet4|cet6|ielts|toefl|gre|gmat|sat|collins|oxford|longman|cambridge|merriam|toeic)(?:[^a-z]|$)|英语|英文|四级|六级|雅思|托福|考研|柯林斯|牛津|朗文|专四|专八", re.I)),
)

_ES_STOP_RE = re.compile(
    r"\b(?:el|la|los|las|un|una|unos|unas|yo|tú|él|ella|nosotros|ustedes|ellos|hola|adiós|gracias|por\s+favor|"
    r"bueno|buena|buenos|buenas|hablar|comer|vivir|hacer|tener|estar|poder|querer|saber|decir|venir|ver|dar|"
    r"amigo|amiga|casa|tiempo|vida|mundo|gente|mujer|hombre|niño|niña|agua|libro|perro|gato|trabajo|ciudad|"
    r"comida|escuela|dinero|noche|día|año|siempre|nunca|mucho|mucha|poco|nuevo|nueva|viejo|grande|pequeño|"
    r"feliz|triste|muy|pero|para|como|todo|toda|todos|con|sin|sobre|entre|hasta|desde|donde|cuando|porque|"
    r"también|ahora|aquí|allí|hoy|mañana|ayer|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez)\b",
    re.I,
)
_FR_STOP_RE = re.compile(
    r"\b(?:le|la|les|un|une|des|du|au|aux|je|tu|il|elle|nous|vous|ils|elles|bonjour|bonsoir|merci|salut|"
    r"avec|pour|dans|mais|oui|non|ami|amie|maison|parler|manger|vivre|faire|avoir|être|aller|pouvoir|vouloir|"
    r"savoir|dire|voir|venir|prendre|donner|tout|toute|tous|très|aussi|bien|mal|sans|chez|entre|sous|sur|"
    r"toujours|jamais|beaucoup|petit|petite|grand|grande|nouveau|nouvelle|vieux|femme|homme|enfant|eau|livre|"
    r"chien|chat|travail|ville|école|argent|nuit|jour|année|maintenant|ici|aujourd'hui|demain|hier)\b",
    re.I,
)
_DE_STOP_RE = re.compile(
    r"\b(?:der|die|das|den|dem|des|ein|eine|einen|einem|einer|ich|du|er|sie|es|wir|ihr|und|oder|aber|nicht|"
    r"kein|keine|ist|sind|war|haben|sein|werden|können|müssen|wollen|sollen|gehen|kommen|machen|sehen|geben|"
    r"sprechen|essen|trinken|leben|arbeiten|lernen|mit|von|zu|auf|für|aus|bei|nach|über|unter|vor|hinter|"
    r"auch|noch|schon|sehr|immer|nie|hier|dort|heute|morgen|gestern|haus|baum|freund|buch|wasser|hund|katze|"
    r"stadt|schule|geld|nacht|tag|jahr|zeit|mensch|frau|mann|kind|gut|schlecht|groß|klein|neu|alt)\b",
    re.I,
)
_EN_STOP_RE = re.compile(
    r"\b(?:the|and|of|to|in|is|that|for|it|with|as|was|on|are|be|this|have|from|by|not|but|what|all|were|"
    r"we|when|your|can|said|there|use|an|each|which|she|do|how|their|if|will|up|other|about|out|many|then|"
    r"them|these|so|some|her|would|make|like|him|into|time|has|look|two|more|write|go|see|number|way|could|"
    r"people|my|than|first|water|been|call|who|its|now|find|long|down|day|did|get|come|made|may|part|hello|"
    r"good|new|work|life|world|year|after|again|always|never|because|before|between|both|during|every|great|"
    r"house|know|learn|little|much|must|need|only|over|place|right|same|should|small|still|study|such|take|"
    r"think|through|under|very|want|where|while|without|word|abandon|ability|able|about|above|accept|access|"
    r"account|achieve|across|action|active|actual|actually|address|admit|adult|advance|advice|affect|afford)\b",
    re.I,
)

_DECK_LANG_CACHE: dict[tuple[int, int, str], str] = {}
_deck_lang_override_getter: Callable[[], dict[str, str]] | None = None


def set_deck_lang_override_getter(getter: Callable[[], dict[str, str]] | None) -> None:
    """Wire per-deck manual language override map ({deck_id_str: lang_code}) from config."""
    global _deck_lang_override_getter
    _deck_lang_override_getter = getter


def get_deck_lang_override(top_did: int) -> str | None:
    """Return user's explicit language override for a deck ID, or None for auto-detect."""
    if not top_did or _deck_lang_override_getter is None:
        return None
    try:
        mapping = _deck_lang_override_getter()
        if isinstance(mapping, dict):
            val = str(mapping.get(str(int(top_did))) or "").strip().lower()
            if val in SUPPORTED_LANGS:
                return val
    except Exception:
        pass
    return None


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
    txt = _STYLE_SCRIPT_RE.sub(" ", str(raw or ""))
    txt = _SOUND_RE.sub("", txt)
    txt = re.sub(r"<br\s*/?>|</(?:div|p|li|tr)>", " ", txt, flags=re.I)
    txt = re.sub(r"<[^>]+>", "", txt)
    txt = html.unescape(txt)
    if _CYRILLIC_RE.search(txt):
        txt = _RU_STRESS_RE.sub("", txt)
    return re.sub(r"\s+", " ", txt).strip()


def _is_latin_or_cyrillic_letter(ch: str) -> bool:
    if not ch.isalpha():
        return False
    cp = ord(ch)
    return (
        (0x0041 <= cp <= 0x024F)
        or (0x0410 <= cp <= 0x044F)
        or cp in (0x0401, 0x0451)
        or (0x1E00 <= cp <= 0x1EFF)
    )


def is_target_language_text(text: str) -> tuple[bool, str]:
    """Return (True, 'word'|'phrase') for supported Latin/Cyrillic study items, else (False, 'other')."""
    clean = _clean_plain(text)
    if not clean:
        return False, "other"
    # Reject Anki Cloze markup or LaTeX math
    if "{{c" in clean.lower() or "\\(" in clean or "\\[" in clean:
        return False, "other"
    # Strip trailing/leading punctuation like ? ! . for classification check
    core = clean.strip("¿¡?!.,;:()\"'«»—–- ")
    if not core:
        return False, "other"

    letters = sum(1 for c in core if _is_latin_or_cyrillic_letter(c))
    if letters == 0:
        return False, "other"
    # Reject mixed non-target scripts (e.g., Japanese/Korean/Chinese sentences with 1 Latin token)
    non_space = len(core.replace(" ", ""))
    if non_space > 0 and letters * 2 < non_space:
        return False, "other"

    tokens = core.split()
    if len(tokens) <= 3 and len(core) <= 38:
        valid_word = True
        for tok in tokens:
            t_clean = tok.strip("'’-‐-/.")
            if not t_clean or not all(_is_latin_or_cyrillic_letter(c) or c in "'’-‐-" for c in t_clean):
                valid_word = False
                break
        if valid_word:
            # If it clearly ends with sentence punctuation like "Relax." / "I'm in.", treat as phrase
            if clean[-1] in ".?!":
                return True, "phrase"
            return True, "word"

    if letters >= 4 and letters * 2 >= non_space:
        return True, "phrase"
    return False, "other"


def detect_hint_language(name: str, allow_bilingual: bool = False) -> str | None:
    """Detect language from deck, note-type, or primary field name if UNAMBIGUOUSLY named."""
    txt = str(name or "").strip()
    if not txt:
        return None
    matches: list[str] = []
    if _CYRILLIC_RE.search(txt):
        matches.append("ru")
    for lang, pat in _HINT_PATTERNS:
        if lang not in matches and pat.search(txt):
            matches.append(lang)
    if not matches:
        return None
    # Bilingual names like "Spanish - English" or "English for Russian Speakers" are ambiguous:
    # defer to actual primary-field text analysis instead of picking blindly!
    if len(matches) > 1 and not allow_bilingual:
        return None
    return matches[0]


def detect_text_language(text: str) -> str | None:
    """Detect language from a single word or sentence using Unicode script and orthography cues."""
    clean = _IPA_SEG_RE.sub(" ", _clean_plain(text)).strip()
    if not clean:
        return None
    if _CYRILLIC_RE.search(clean):
        return "ru"

    low = clean.lower()
    if any(ch in low for ch in ("ñ", "¿", "¡")):
        return "es"
    if any(ch in low for ch in ("ß", "ä", "ö")):
        return "de"
    # Note: 'æ' is excluded here because English IPA phonetics heavily use 'æ' (e.g. /bænd/)
    if any(ch in low for ch in ("ç", "œ", "à", "è", "ê", "ë", "î", "ï", "ô", "ù", "û")):
        return "fr"
    if any(ch in low for ch in ("á", "í", "ó", "ú")):
        return "es"
    if "ü" in low:
        return "es" if re.search(r"[gq]ü[ei]", low) else "de"
    if "é" in low:
        if re.search(r"(?:tion|é[es]?$|^être|^ét|ment$)", low):
            return "fr"
        return "es" if re.search(r"(?:ción|sión|ía$|^[gq]u|és$)", low) else "fr"
    return None


def score_text_languages(texts: list[str]) -> str:
    """Score a batch of primary-field card texts to determine the dominant language of a deck."""
    scores = {k: 0.0 for k in SUPPORTED_LANGS}
    total_valid = 0
    cap_noun_hits = 0

    for raw in texts:
        clean = _IPA_SEG_RE.sub(" ", _clean_plain(raw)).strip()
        if not clean:
            continue
        total_valid += 1
        if _CYRILLIC_RE.search(clean):
            scores["ru"] += 6.0
            continue

        low = clean.lower()
        explicit = detect_text_language(clean)
        if explicit:
            scores[explicit] += 4.0

        # Lexical function-word & high-frequency vocabulary cues
        es_hits = len(_ES_STOP_RE.findall(low))
        fr_hits = len(_FR_STOP_RE.findall(low))
        de_hits = len(_DE_STOP_RE.findall(low))
        en_hits = len(_EN_STOP_RE.findall(low))

        if es_hits:
            scores["es"] += min(3.0, es_hits * 1.2)
        if fr_hits:
            scores["fr"] += min(3.0, fr_hits * 1.2)
        if de_hits:
            scores["de"] += min(3.0, de_hits * 1.2)
        if en_hits:
            scores["en"] += min(3.0, en_hits * 1.2)

        # Language-distinctive morphological suffixes (carefully chosen to avoid English false positives!)
        tokens = [t.strip("¿¡?!.,;:()\"'«»—–- ") for t in low.split()]
        for tok in tokens:
            if len(tok) < 4:
                continue
            if tok.endswith(("ción", "sión", "mente", "dad", "tad", "eza", "anza", "encia", "ancia", "ando", "iendo", "ado", "ido", "oso", "osa", "ero", "era", "ito", "ita", "arse", "erse", "irse")):
                scores["es"] += 0.9
            elif tok.endswith(("ar", "ir")) and not tok.endswith(("ear", "air", "oir", "war", "car", "bar", "far", "jar", "tar", "star", "scar", "sir", "fir", "stir", "pair", "hair", "fair", "chair", "stair", "their")) and len(tok) >= 5:
                scores["es"] += 0.35
            if tok.endswith(("eux", "euse", "eau", "eaux", "oir", "oire", "ette", "ique", "iste", "aison", "oyer", "uyer")):
                scores["fr"] += 0.8
            if tok.endswith(("ung", "heit", "keit", "schaft", "chen", "lein", "lich", "isch", "ieren", "zeug", "werk", "platz")):
                scores["de"] += 1.0
            if tok.endswith(("ing", "ness", "ful", "less", "ship", "hood", "ward", "wise", "ght", "ough", "tion", "sion", "able", "ible", "ously", "ily", "ment", "ity", "ed")) and not explicit:
                scores["en"] += 0.7

        # German capitalized-noun signal (e.g., "der Apfel", "Haus", "Schule")
        if re.match(r"^(?:der|die|das|ein|eine)\s+[A-ZÄÖÜ]", clean):
            scores["de"] += 2.5
        elif len(clean.split()) == 1 and clean[0].isupper() and len(clean) >= 4 and clean[1:].islower():
            cap_noun_hits += 1

    # Pure single-word German decks often capitalize nouns without articles
    if total_valid >= 6 and cap_noun_hits * 2 >= total_valid and scores["de"] >= 1.0:
        scores["de"] += 2.0

    # Pick winning language: Russian wins immediately if Cyrillic dominates;
    # otherwise non-English must beat English with a clear margin.
    if scores["ru"] >= 4.0 and scores["ru"] > max(scores["en"], scores["es"], scores["fr"], scores["de"]):
        return "ru"

    best_non_en = max(("es", "fr", "de"), key=lambda k: scores[k])
    if scores[best_non_en] >= 2.0 and scores[best_non_en] > scores["en"] * 1.15:
        return best_non_en
    return "en"


def invalidate_deck_lang_cache() -> None:
    _DECK_LANG_CACHE.clear()


def _resolve_primary_field_ord_for_model(model: dict[str, Any] | None) -> tuple[int, str, int | None]:
    """Return (primary_ord, primary_field_name, fallback_ord) for a model without circular import issues."""
    if not isinstance(model, dict):
        return 0, "", None
    try:
        if __package__:
            from . import deck_registry as _dr
        else:
            import deck_registry as _dr
        cls = _dr.classify_model(model)
        ords = cls.get("ords") or {}
        p_ord = ords.get("primary")
        p_name = (cls.get("fields") or {}).get("primary") or ""
        fb_ord = ords.get("meaning_cn") if ords.get("meaning_cn") is not None else ords.get("back")
        if p_ord is not None:
            return int(p_ord), str(p_name), (int(fb_ord) if fb_ord is not None else None)
    except Exception:
        pass
    flds = list(model.get("flds") or [])
    if flds:
        fb = int(flds[1].get("ord", 1)) if len(flds) >= 2 else None
        return int(flds[0].get("ord", 0)), str(flds[0].get("name", "")), fb
    return 0, "", None


def detect_deck_language(col: Any, top_did: int, deck_name: str = "") -> str:
    """Detect the language of a deck from manual override, unambiguous deck name, or sampled PRIMARY fields."""
    override = get_deck_lang_override(top_did)
    if override:
        return override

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

    # Step 1: Unambiguous deck name hint (bilingual names like "Spanish-English" return None and inspect card text!)
    hint = detect_hint_language(d_name)
    if hint:
        _DECK_LANG_CACHE[ckey] = hint
        return hint

    # Step 2: Sample ONLY the PRIMARY study field of cards (never Phonetic/Translation fields!)
    samples: list[str] = []
    primary_field_hints: dict[str, int] = {}
    model_name_hints: dict[str, int] = {}
    try:
        child_ids = [int(top_did)] + [int(sid) for _, sid in col.decks.children(int(top_did))]
        ph = ",".join("?" for _ in child_ids)
        rows = col.db.all(
            f"SELECT n.mid, n.flds FROM cards c JOIN notes n ON c.nid = n.id WHERE (c.did IN ({ph}) OR c.odid IN ({ph})) LIMIT 60",
            *child_ids,
            *child_ids,
        )
        mid_primary: dict[int, tuple[int, str, int | None]] = {}
        for mid_r, flds_raw in rows:
            mid_i = int(mid_r or 0)
            if mid_i not in mid_primary:
                m = col.models.get(mid_i)
                p_ord, p_name, fb_ord = _resolve_primary_field_ord_for_model(m)
                mid_primary[mid_i] = (p_ord, p_name, fb_ord)
                if m is not None:
                    mh = detect_hint_language(str(m.get("name", "")))
                    if mh:
                        model_name_hints[mh] = model_name_hints.get(mh, 0) + 1
                    # ONLY check hint on the PRIMARY study field name (NEVER translation/meaning fields!)
                    fh = detect_hint_language(p_name)
                    if fh:
                        primary_field_hints[fh] = primary_field_hints.get(fh, 0) + 1
            p_ord, _pn, fb_ord = mid_primary[mid_i]
            parts = str(flds_raw or "").split("\x1f")
            if 0 <= p_ord < len(parts) and parts[p_ord].strip():
                p_txt = _clean_plain(parts[p_ord])
                ok_p, _ = is_target_language_text(p_txt)
                if ok_p:
                    samples.append(parts[p_ord])
                elif (
                    re.search(r"[\u4e00-\u9fff]", p_txt)
                    and not re.search(r"[\u3040-\u30FF\uAC00-\uD7AF]", p_txt)
                ):
                    # Chinese-to-Foreign deck (e.g., Front="一" / Back="uno", or 3+ field decks): scan fallback & remaining fields!
                    cand_ords: list[int] = []
                    if fb_ord is not None and 0 <= fb_ord < len(parts):
                        cand_ords.append(fb_ord)
                    for idx_o in range(len(parts)):
                        if idx_o != p_ord and idx_o not in cand_ords:
                            cand_ords.append(idx_o)
                    for c_ord in cand_ords:
                        fb_txt = _clean_plain(parts[c_ord])
                        ok_fb, _ = is_target_language_text(fb_txt)
                        if ok_fb:
                            samples.append(parts[c_ord])
                            break
    except Exception:
        pass

    text_lang = score_text_languages(samples[:60]) if samples else "en"

    # Combine primary-field name hint, model name hint, and text scoring safely:
    # - Cyrillic text ALWAYS wins ("ru").
    # - Explicit single-language primary field name (e.g., field 0 is literally named "Spanish" or "Deutsch")
    #   takes priority for Latin decks (handles unaccented short words accurately).
    # - Otherwise text analysis takes priority over generic model names, falling back to model name hint if text defaulted to 'en'.
    if text_lang == "ru":
        lang = "ru"
    elif primary_field_hints:
        lang = max(primary_field_hints.items(), key=lambda x: x[1])[0]
    elif text_lang != "en":
        lang = text_lang
    elif model_name_hints:
        lang = max(model_name_hints.items(), key=lambda x: x[1])[0]
    else:
        lang = "en"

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

    # Deck context first (honors manual deck override and handles pure-ASCII words inside es/fr/de decks accurately)
    text_lang = detect_text_language(primary_text) if primary_text else None
    if col is not None and card is not None:
        try:
            eff_did = int(getattr(card, "odid", 0) or 0) or int(getattr(card, "did", 0) or 0)
            if eff_did > 0:
                d_obj = col.decks.get(eff_did)
                d_full = str(d_obj.get("name", "")) if d_obj is not None else deck_name
                top_name = d_full.split("::", 1)[0]
                top_obj = col.decks.by_name(top_name) if top_name else d_obj
                top_did = int(top_obj["id"]) if top_obj is not None else eff_did
                override = get_deck_lang_override(top_did)
                if override:
                    return override
                d_lang = detect_deck_language(col, top_did, deck_name=top_name or d_full)
                if d_lang != "en":
                    return d_lang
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
                _p_ord, p_name, _fb = _resolve_primary_field_ord_for_model(model)
                fh = detect_hint_language(p_name)
                if fh:
                    return fh
                mh = detect_hint_language(str(model.get("name", "")))
                if mh:
                    return mh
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
    if lang == "ru":
        # Always strip Russian combining stress marks (U+0301) while keeping й (U+0439) intact
        clean = _RU_STRESS_RE.sub("", clean)
        if lenient:
            clean = clean.replace("ё", "е")
    elif lenient:
        clean = clean.replace("ß", "ss").replace("œ", "oe").replace("æ", "ae")
        decomposed = unicodedata.normalize("NFKD", clean)
        clean = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return "".join(ch for ch in clean if _is_latin_or_cyrillic_letter(ch))
