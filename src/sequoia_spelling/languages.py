"""Multi-language detection, Unicode normalization, and deck/card routing for 9 languages (en, de, fr, ru, zh, ja, ko, es, ar)."""

from __future__ import annotations

import functools
import html
import re
import unicodedata
from typing import Any, Callable

if __package__:
    from . import i18n
else:
    import i18n

SUPPORTED_LANGS: tuple[str, ...] = ("en", "de", "fr", "ru", "zh", "ja", "ko", "es", "ar")
LANG_SORT_RANK: dict[str, int] = {lc: idx for idx, lc in enumerate(SUPPORTED_LANGS)}


def get_lang_sort_rank(lang: str | None) -> int:
    """Return canonical target-language sort rank (en -> de -> fr -> ru -> zh -> ja -> ko -> es -> ar)."""
    return LANG_SORT_RANK.get(str(lang or "").strip().lower(), len(SUPPORTED_LANGS))


LANG_META: dict[str, dict[str, Any]] = {
    "en": {
        "name": "英语",
        "short": "英",
        "tts_tl": "en-US",
        "special_chars": (),
        "base_reg": 0.68,
    },
    "de": {
        "name": "德语",
        "short": "德",
        "tts_tl": "de-DE",
        "special_chars": ("ä", "ö", "ü", "ß"),
        "base_reg": 0.90,
    },
    "fr": {
        "name": "法语",
        "short": "法",
        "tts_tl": "fr-FR",
        "special_chars": ("é", "è", "ê", "ë", "à", "â", "ç", "î", "ï", "ô", "ù", "û", "œ"),
        "base_reg": 0.72,
    },
    "ru": {
        "name": "俄语",
        "short": "俄",
        "tts_tl": "ru-RU",
        "special_chars": ("а", "е", "ё", "и", "о", "у", "ы", "э", "ю", "я", "й", "ь", "ъ"),
        "base_reg": 0.86,
    },
    "zh": {
        "name": "中文",
        "short": "中",
        "tts_tl": "zh-CN",
        "special_chars": (),
        "base_reg": 0.80,
    },
    "ja": {
        "name": "日语",
        "short": "日",
        "tts_tl": "ja",
        "special_chars": (),
        "base_reg": 0.82,
    },
    "ko": {
        "name": "韩语",
        "short": "韩",
        "tts_tl": "ko",
        "special_chars": (),
        "base_reg": 0.88,
    },
    "es": {
        "name": "西班牙语",
        "short": "西",
        "tts_tl": "es-ES",
        "special_chars": ("á", "é", "í", "ó", "ú", "ü", "ñ"),
        "base_reg": 0.95,
    },
    "ar": {
        "name": "阿拉伯语",
        "short": "阿",
        "tts_tl": "ar",
        "special_chars": ("أ", "إ", "آ", "ة", "ى", "ئ", "ؤ", "ء"),
        "base_reg": 0.84,
    },
}

_SOUND_RE = re.compile(r"\[sound:([^\]]+)\]")
# Strict standard Russian Cyrillic letters ONLY (excludes U+04D8/U+04D9 Cyrillic schwa "ә" used as IPA in English dictionaries!)
_CYRILLIC_RE = re.compile(r"[\u0410-\u044F\u0401\u0451]")
_LATIN_EXT_RE = re.compile(r"[A-Za-z\u00C0-\u024F]")
_KANA_RE = re.compile(r"[\u3040-\u309F\u30A0-\u30FF]")
_HANGUL_RE = re.compile(r"[\uAC00-\uD7AF\u1100-\u11FF\u3130-\u318F]")
_HANZI_RE = re.compile(r"[\u4E00-\u9FFF]")
_ARABIC_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F]")
_ARABIC_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")
_RU_STRESS_RE = re.compile(r"[\u0301\u0300]")
_STYLE_SCRIPT_RE = re.compile(r"<(?:style|script)\b[^>]*>.*?</(?:style|script)>", re.I | re.S)
_IPA_SEG_RE = re.compile(r"(?:/[^/\n]{2,48}/|\[[^\]\n]{2,48}\])")

_HINT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("es", re.compile(r"(?:^|[^a-z])(spanish|espanol|español|dele|castellano|castilian|spain|palabra)(?:[^a-z]|$)|西班牙|西语|西文", re.I)),
    ("fr", re.compile(r"(?:^|[^a-z])(french|francais|français|delf|dalf|tcf|tef)(?:[^a-z]|$)|法语|法文", re.I)),
    ("de", re.compile(r"(?:^|[^a-z])(german|deutsch|goethe|testdaf|daf|vokabel)(?:[^a-z]|$)|德语|德文", re.I)),
    ("ru", re.compile(r"(?:^|[^a-z])(russian|russkiy|torfl|трки)(?:[^a-z]|$)|русск|俄语|俄文", re.I)),
    ("ja", re.compile(r"(?:^|[^a-z])(japanese|nihongo|jlpt|kanji|hiragana|katakana|kana)(?:[^a-z]|$)|日语|日文|日本语|日本語", re.I)),
    ("ko", re.compile(r"(?:^|[^a-z])(korean|hangul|topik)(?:[^a-z]|$)|韩语|韓語|韩文|韓文|朝鲜语|한국어", re.I)),
    ("zh", re.compile(r"(?:^|[^a-z])(chinese|mandarin|cantonese|hsk|hanzi|pinyin)(?:[^a-z]|$)|汉语|漢語|普通话|中文词汇", re.I)),
    ("ar", re.compile(r"(?:^|[^a-z])(arabic|arabisch|arabe)(?:[^a-z]|$)|阿拉伯语|阿拉伯文|العربية", re.I)),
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


def _is_supported_letter(ch: str) -> bool:
    if not ch.isalpha():
        return False
    cp = ord(ch)
    return (
        (0x0041 <= cp <= 0x024F)  # Latin & Extended
        or (0x0410 <= cp <= 0x044F)  # Russian Cyrillic
        or cp in (0x0401, 0x0451)
        or (0x1E00 <= cp <= 0x1EFF)  # Latin Extended Additional
        or (0x3040 <= cp <= 0x309F)  # Hiragana
        or (0x30A0 <= cp <= 0x30FF)  # Katakana
        or (0x4E00 <= cp <= 0x9FFF)  # CJK Unified Ideographs
        or (0x3400 <= cp <= 0x4DBF)  # CJK Extension A
        or (0xAC00 <= cp <= 0xD7AF)  # Hangul Syllables
        or (0x1100 <= cp <= 0x11FF)  # Hangul Jamo
        or (0x3130 <= cp <= 0x318F)  # Hangul Compat Jamo
        or (0x0600 <= cp <= 0x06FF)  # Arabic
        or (0x0750 <= cp <= 0x077F)  # Arabic Supplement
    )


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
    """Return (True, 'word'|'phrase') for any of the 9 supported languages (en/es/fr/de/ru/zh/ja/ko/ar)."""
    clean = _clean_plain(text)
    if not clean:
        return False, "other"
    # Reject Anki Cloze markup or LaTeX math
    if "{{c" in clean.lower() or "\\(" in clean or "\\[" in clean or "\\frac" in clean or "$$" in clean:
        return False, "other"
    # Strip trailing/leading punctuation like ? ! . 。 ？ ！ for classification check
    core = clean.strip("¿¡?!.,;:()\"'«»—–- 。？！，；：（）「」『』【】、")
    if not core:
        return False, "other"

    # Strip Arabic diacritics before counting letters so vocalized Arabic counts accurately
    core_no_diac = _ARABIC_DIACRITICS_RE.sub("", core)
    letters = sum(1 for c in core_no_diac if _is_supported_letter(c))
    if letters == 0:
        return False, "other"
    non_space = len(core_no_diac.replace(" ", ""))
    if non_space > 0 and letters * 2 < non_space:
        return False, "other"

    has_cjk_jp = bool(_KANA_RE.search(core) or _HANZI_RE.search(core))
    has_ko = bool(_HANGUL_RE.search(core))
    has_ar = bool(_ARABIC_RE.search(core))

    if has_cjk_jp and not has_ko and not has_ar:
        if len(core) > 120:
            return False, "other"
        if clean[-1] in ".?!。？！" or len(core) > 10:
            return True, "phrase"
        return True, "word"

    if has_ko or has_ar:
        tokens = core.split()
        if len(tokens) <= 3 and len(core) <= 38 and clean[-1] not in ".?!؟。？！":
            return True, "word"
        if letters >= 2 and len(core) <= 140:
            return True, "phrase"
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


@functools.lru_cache(maxsize=512)
def detect_hint_language(name: str, allow_bilingual: bool = False) -> str | None:
    """Detect language from deck, note-type, or primary field name if UNAMBIGUOUSLY named."""
    txt = str(name or "").strip()
    if not txt:
        return None
    role = {"wort":"de", "mot":"fr", "palabraes":"es", "término":"es",
            "単語":"ja", "слово":"ru"}.get(txt.lower())
    if role:
        return role
    if re.fullmatch(r"es(?:[-_](?:es|mx|ar|us|cl|co|pe))?",txt,re.I):
        return "es"
    matches: list[str] = []
    if _CYRILLIC_RE.search(txt):
        matches.append("ru")
    if _KANA_RE.search(txt):
        matches.append("ja")
    if _HANGUL_RE.search(txt):
        matches.append("ko")
    if _ARABIC_RE.search(txt):
        matches.append("ar")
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
    if _KANA_RE.search(clean):
        return "ja"
    if _HANGUL_RE.search(clean):
        return "ko"
    if _ARABIC_RE.search(clean):
        return "ar"
    if _CYRILLIC_RE.search(clean):
        return "ru"
    if _HANZI_RE.search(clean) and not _LATIN_EXT_RE.search(clean):
        return "zh"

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


def detect_script_or_lang(text: str) -> str | None:
    """Detect language code including pure-ASCII Latin fallback ('en') when script is clear."""
    clean = _IPA_SEG_RE.sub(" ", _clean_plain(text)).strip()
    if not clean:
        return None
    explicit = detect_text_language(clean)
    if explicit:
        return explicit
    if _HANZI_RE.search(clean):
        return "zh"
    if _LATIN_EXT_RE.search(clean):
        scored = score_text_languages([clean])
        return scored
    return None


_POS_PREFIX_RE = re.compile(r"\b(?:n|v|vt|vi|adj|adv|prep|conj|pron|num|art|int|aux|pl)\.\s*", re.I)

# Unambiguous Mainland Simplified multi-character terms whose individual Hanzi also exist in Big5
# (e.g. 苹/后/里/发/干/台/面/只/松/谷/划/复/准/冲/范), so zh_TW scanning catches them reliably.
_ZH_SIMP_ONLY_PHRASES: tuple[str, ...] = (
    "苹果", "头发", "以后", "后面", "里面", "公里", "软件", "硬件", "信息",
    "默认", "文件", "登录", "台风", "阳台", "干燥", "干净", "干脆", "只是",
    "只有", "一只", "手表", "面临", "面条", "面包", "谷物", "松树", "放松",
    "轻松", "刮风", "划船", "计划", "复制", "复习", "复杂", "准许", "标准",
    "冲突", "冲浪", "范例", "范围",
)


@functools.lru_cache(maxsize=4096)
def _classify_hanzi_script(ch: str) -> str:
    """Classify a single CJK ideograph as 'simp' (GB2312-only), 'trad' (Big5-only), or 'both'."""
    in_gb = False
    in_big5 = False
    try:
        ch.encode("gb2312")
        in_gb = True
    except UnicodeEncodeError:
        pass
    try:
        ch.encode("big5")
        in_big5 = True
    except UnicodeEncodeError:
        pass
    if in_gb and not in_big5:
        return "simp"
    if in_big5 and not in_gb:
        return "trad"
    return "both"


def detect_zh_script_variant(text: str) -> str:
    """Detect whether Chinese text is 'zh_CN', 'zh_TW', or 'neutral' (shared characters only)."""
    clean = _clean_plain(text)
    if not clean or not _HANZI_RE.search(clean):
        return "neutral"
    simp_hits = 0
    trad_hits = 0
    for ch in clean:
        if "\u4e00" <= ch <= "\u9fff":
            kind = _classify_hanzi_script(ch)
            if kind == "simp":
                simp_hits += 1
            elif kind == "trad":
                trad_hits += 1
    if simp_hits == 0 and any(tok in clean for tok in _ZH_SIMP_ONLY_PHRASES):
        simp_hits += 1
    if simp_hits > 0 and trad_hits == 0:
        return "zh_CN"
    if trad_hits > 0 and simp_hits == 0:
        return "zh_TW"
    if simp_hits > trad_hits:
        return "zh_CN"
    if trad_hits > simp_hits:
        return "zh_TW"
    return "neutral"


def text_matches_study_lang(text: str, study_lang: str | None = None) -> bool:
    """Return True if gloss/meaning text already appears to be written in the target study_lang (L1)."""
    clean = _clean_plain(text)
    if not clean:
        return True
    eff_study = i18n.normalize_lang(study_lang) if study_lang is not None else i18n.get_study_lang()
    base = i18n.ui_lang_to_base_lang(eff_study)
    stripped = _POS_PREFIX_RE.sub(" ", clean).strip()
    if not stripped:
        return True

    has_kana = bool(_KANA_RE.search(stripped))
    has_hangul = bool(_HANGUL_RE.search(stripped))
    has_hanzi = bool(_HANZI_RE.search(stripped))
    has_cyr = bool(_CYRILLIC_RE.search(stripped))
    has_ar = bool(_ARABIC_RE.search(stripped))
    has_latin = bool(_LATIN_EXT_RE.search(stripped))

    if base == "zh":
        if not has_hanzi or has_kana or has_hangul:
            return False
        zh_var = detect_zh_script_variant(stripped)
        if eff_study == "zh_TW" and zh_var == "zh_CN":
            return False
        if eff_study == "zh_CN" and zh_var == "zh_TW":
            return False
        return True
    if base == "ja":
        # Require Hiragana/Katakana so pure-Hanzi Chinese glosses (e.g. "放弃，抛弃") are NOT misclassified as Japanese
        return has_kana
    if base == "ko":
        return has_hangul
    if base == "ru":
        return has_cyr
    if base == "ar":
        return has_ar

    # Latin-script mother tongues (en, de, fr, es): must not contain CJK/Cyrillic/Arabic
    if has_hanzi or has_kana or has_hangul or has_cyr or has_ar:
        return False
    if not has_latin:
        return True
    det = detect_text_language(stripped)
    if det == base:
        return True
    if det is not None and det != base:
        return False
    if base == "en":
        return True
    # For de/fr/es without explicit diacritics, check lexical score vs English
    scored = score_text_languages([stripped])
    if scored == base:
        return True
    # Short 1-2 word ambiguous Latin glosses (e.g. "Haus", "livre") without English stopwords -> check English stopwords
    if len(_EN_STOP_RE.findall(stripped.lower())) >= 1:
        return False
    return scored == base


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
        if _KANA_RE.search(clean):
            scores["ja"] += 7.0
            continue
        if _HANGUL_RE.search(clean):
            scores["ko"] += 7.0
            continue
        if _ARABIC_RE.search(clean):
            scores["ar"] += 7.0
            continue
        if _CYRILLIC_RE.search(clean):
            scores["ru"] += 6.0
            continue
        if _HANZI_RE.search(clean) and not _LATIN_EXT_RE.search(clean):
            scores["zh"] += 5.0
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

    # Pick winning language: unambiguous non-Latin scripts win immediately when dominant;
    # note: Japanese decks often have mixed Kanji-only cards alongside Kana cards, so Kana boosts 'ja' over 'zh'.
    if scores["ja"] >= 6.0 and scores["ja"] >= scores["ko"] and scores["ja"] >= scores["ar"] and scores["ja"] >= scores["ru"]:
        return "ja"
    if scores["ko"] >= 6.0 and scores["ko"] > max(scores["ja"], scores["zh"], scores["en"], scores["ru"], scores["ar"]):
        return "ko"
    if scores["ar"] >= 6.0 and scores["ar"] > max(scores["ja"], scores["ko"], scores["zh"], scores["en"], scores["ru"]):
        return "ar"
    if scores["ru"] >= 4.0 and scores["ru"] > max(scores["en"], scores["es"], scores["fr"], scores["de"], scores["zh"], scores["ja"], scores["ko"], scores["ar"]):
        return "ru"
    if scores["zh"] >= 5.0 and scores["zh"] > max(scores["en"], scores["es"], scores["fr"], scores["de"], scores["ja"], scores["ko"], scores["ar"], scores["ru"]):
        return "zh"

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
            study_base = i18n.ui_lang_to_base_lang()
            if 0 <= p_ord < len(parts) and parts[p_ord].strip():
                p_txt = _clean_plain(parts[p_ord])
                ok_p, _ = is_target_language_text(p_txt)
                p_lang = detect_script_or_lang(p_txt) if ok_p else None
                # If Front is in user's L1 (e.g., Front="一"/zh & Back="uno"/es, or Front="apple"/en & Back="苹果"/zh),
                # check whether Back/secondary holds a foreign L2 target word so reversed L1->L2 decks detect L2 cleanly!
                swapped_sample = ""
                if (not ok_p or p_lang == study_base) and len(parts) >= 2:
                    cand_ords: list[int] = []
                    if fb_ord is not None and 0 <= fb_ord < len(parts):
                        cand_ords.append(fb_ord)
                    for idx_o in range(len(parts)):
                        if idx_o != p_ord and idx_o not in cand_ords:
                            cand_ords.append(idx_o)
                    for c_ord in cand_ords:
                        fb_txt = _clean_plain(parts[c_ord])
                        ok_fb, fb_kind = is_target_language_text(fb_txt)
                        if ok_fb and fb_kind == "word":
                            fb_lang = detect_script_or_lang(fb_txt)
                            if fb_lang and fb_lang != study_base and not _POS_PREFIX_RE.match(fb_txt):
                                swapped_sample = parts[c_ord]
                                break
                if swapped_sample:
                    samples.append(swapped_sample)
                elif ok_p:
                    samples.append(parts[p_ord])
    except Exception:
        pass

    text_lang = score_text_languages(samples[:60]) if samples else "en"

    # Combine primary-field name hint, model name hint, and text scoring safely:
    # - Unambiguous non-Latin script text ALWAYS wins (ja, ko, ar, ru, zh).
    # - Explicit single-language primary field name (e.g., field 0 is literally named "Spanish" or "Deutsch")
    #   takes priority for Latin decks (handles unaccented short words accurately).
    # - Otherwise text analysis takes priority over generic model names, falling back to model name hint if text defaulted to 'en'.
    if text_lang in ("ja", "ko", "ar", "ru", "zh"):
        lang = text_lang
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


def _deck_or_field_language(col, eff_did, deck_name, note):
    """Only context, never the language inferred from the current word."""
    d_obj = col.decks.get(eff_did)
    d_full = str(d_obj.get("name", "")) if d_obj is not None else deck_name
    top_name = d_full.split("::", 1)[0]
    top_obj = col.decks.by_name(top_name) if top_name else d_obj
    top_did = int(top_obj["id"]) if top_obj is not None else eff_did
    override = get_deck_lang_override(top_did)
    if override:
        return override
    d_lang = detect_deck_language(col, top_did, deck_name=top_name or d_full)
    child_hint = detect_hint_language(d_full.split("::")[-1]) if "::" in d_full else None
    if not child_hint and d_lang != "en":
        return d_lang
    if child_hint:
        return child_hint
    if note is not None and hasattr(note,"note_type"):
        _, field_name, _ = _resolve_primary_field_ord_for_model(note.note_type())
        field_hint = detect_hint_language(field_name)
        if field_hint:
            return field_hint
    return None


def resolve_card_language(
    col: Any,
    card: Any = None,
    note: Any = None,
    primary_text: str = "",
    deck_name: str = "",
    *, _batch_hints=None,
) -> str:
    """Resolve effective language ('en'|'es'|'fr'|'de'|'ru') for any card/note."""
    if note is None and card is not None:
        try:
            note = card.note()
        except Exception:
            note = None

    if primary_text:
        if _KANA_RE.search(primary_text):
            return "ja"
        if _HANGUL_RE.search(primary_text):
            return "ko"
        if _ARABIC_RE.search(primary_text):
            return "ar"
        if _CYRILLIC_RE.search(primary_text):
            return "ru"
        if _HANZI_RE.search(primary_text) and not _LATIN_EXT_RE.search(primary_text):
            # Could be Chinese or Kanji-only Japanese — check deck context if available
            if deck_name and detect_hint_language(deck_name) == "ja":
                return "ja"
            if col is not None and card is not None:
                try:
                    eff_did = int(getattr(card, "odid", 0) or 0) or int(getattr(card, "did", 0) or 0)
                    if eff_did > 0:
                        d_obj = col.decks.get(eff_did)
                        d_full = str(d_obj.get("name", "")) if d_obj is not None else deck_name
                        top_name = d_full.split("::", 1)[0]
                        top_obj = col.decks.by_name(top_name) if top_name else d_obj
                        top_did = int(top_obj["id"]) if top_obj is not None else eff_did
                        if detect_deck_language(col, top_did, deck_name=top_name or d_full) == "ja":
                            return "ja"
                except Exception:
                    pass
            return "zh"

    # Deck context first (honors manual deck override and handles pure-ASCII words inside es/fr/de decks accurately)
    text_lang = detect_text_language(primary_text) if primary_text else None
    if col is not None and card is not None:
        try:
            eff_did = int(getattr(card, "odid", 0) or 0) or int(getattr(card, "did", 0) or 0)
            if eff_did > 0:
                if _batch_hints is not None and getattr(note, "mid", None):
                    key = (eff_did, note.mid)
                    if key not in _batch_hints:
                        _batch_hints[key] = _deck_or_field_language(col, eff_did, deck_name, note)
                    hint = _batch_hints[key]
                else:
                    hint = _deck_or_field_language(col, eff_did, deck_name, note)
                return hint or text_lang or "en"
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
    """Normalize a typed answer or target word across all 9 supported languages cleanly."""
    clean = unicodedata.normalize("NFKC", _clean_plain(text)).lower()
    if not clean:
        return ""
    if lang == "ru":
        # Always strip Russian combining stress marks (U+0301) while keeping й (U+0439) intact
        clean = _RU_STRESS_RE.sub("", clean)
        if lenient:
            clean = clean.replace("ё", "е")
    elif lang == "ar":
        clean = _ARABIC_DIACRITICS_RE.sub("", clean)
        if lenient:
            clean = (
                clean.replace("أ", "ا")
                .replace("إ", "ا")
                .replace("آ", "ا")
                .replace("ة", "ه")
                .replace("ى", "ي")
            )
    elif lang in ("zh", "ja", "ko"):
        # Preserve exact CJK / Kana / Hangul characters (NFKC already normalized full-width forms)
        pass
    elif lenient:
        clean = clean.replace("ß", "ss").replace("œ", "oe").replace("æ", "ae")
        decomposed = unicodedata.normalize("NFKD", clean)
        clean = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return "".join(ch for ch in clean if _is_supported_letter(ch))


def escape_anki_search_val(val: str) -> str:
    """Escape backslashes and double-quotes for safe Anki quoted search clauses."""
    return str(val or "").replace("\\", "\\\\").replace('"', '\\"')


def format_tag_search(tag: str) -> str:
    """Return a safe Anki `tag:` search clause, quoting when special characters or whitespace exist."""
    clean = str(tag or "").strip()
    if not clean:
        return ""
    if any(ch.isspace() or ch in '"\\():-*_' for ch in clean):
        return f'tag:"{escape_anki_search_val(clean)}"'
    return f"tag:{clean}"
