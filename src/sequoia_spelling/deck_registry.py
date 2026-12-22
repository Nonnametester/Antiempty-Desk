"""Adaptive deck-role resolution, rename-safe deck ID binding, and universal English card field extraction."""

from __future__ import annotations

import html
import re
from typing import Any, Callable

if __package__:
    from . import i18n, languages
else:
    import i18n
    import languages

DEFAULT_CORE_NAME = "01 四级真题核心词（1162词 · 先背这个）"
DEFAULT_VOCAB_NAME = "00 我的生词本（YouTube·美剧警报词）"
DEFAULT_PHRASE_NAME = "02 实用日常口语短语（5928条 · 听说提效）"
DEFAULT_ADV_NAME = "03 四级全量进阶词（补齐剩余词 · 背完01再开）"
FALLBACK_VOCAB_NAME = "我的生词本"
PREFERRED_NOTE_TYPE = "听读双效英语词卡"

_SOUND_RE = re.compile(r"\[sound:([^\]]+)\]")
_STYLE_SCRIPT_RE = re.compile(r"<(?:style|script)\b[^>]*>.*?</(?:style|script)>", re.I | re.S)
_TRAILING_IPA_RE = re.compile(r"\s*(?:/[^/\n]{2,40}/|\[[^\]\n]{2,40}\])\s*$")
_CLOZE_RE = re.compile(r"\{\{c\d+::", re.I)
_CJK_CHAR_RE = re.compile(r"[\u4e00-\u9fff]")
_JP_KO_SCRIPT_RE = re.compile(r"[\u3040-\u30FF\uAC00-\uD7AF]")
# Only exclude unsupported scripts / explicit Cloze-only non-language decks; all 9 supported languages (incl. zh/ja/ko/ar) are first-class!
_NON_TARGET_DECK_RE = re.compile(
    r"(?:^|[^a-z])(hebrew|thai|hindi|sanskrit)(?:[^a-z]|$)",
    re.I,
)
_EXPLICIT_ZH_DECK_RE = re.compile(
    r"(?:^|[^a-z])(hsk|chinese|mandarin|cantonese|hanzi|pinyin)(?:[^a-z]|$)|中文词汇|汉语|漢語|生字|拼音",
    re.I,
)
_GLOSS_POS_PREFIX_RE = re.compile(r"^(?:n|v|vt|vi|adj|adv|prep|conj|pron|num|art|int|aux|pl)\.\s*", re.I)
_WORD_TEXT_RE = re.compile(r"^[A-Za-z][A-Za-z0-9'\-]{0,34}(?:\s+[A-Za-z0-9'\-]{1,20}){0,2}$")
_EN_ALPHA_RE = re.compile(r"[A-Za-z]")


def is_pure_cjk_meaning(text: str) -> bool:
    """Return True if text is Chinese meaning (contains Hanzi, no Japanese kana or Korean Hangul)."""
    if not text:
        return False
    return bool(_CJK_CHAR_RE.search(text)) and not bool(_JP_KO_SCRIPT_RE.search(text))

_METADATA_FIELD_NAMES = frozenset({
    "id", "nid", "cid", "no", "num", "number", "index", "idx", "rank", "freq", "frequency",
    "sort", "sortorder", "order", "seq", "stars", "star", "level", "lesson", "unit", "chapter",
    "category", "deck", "tags", "tag", "source", "url", "link", "pos", "partofspeech", "gender",
    "image", "img", "pic", "picture", "photo", "media", "audio", "sound", "voice", "mp3",
    "phonetic", "phoneticus", "phoneticuk", "ipa", "transcription", "транскрипция",
    "序号", "编号", "排名", "频次", "词频", "星级", "等级", "分类", "来源", "词性", "图片", "音频", "发音", "音标",
})
_AUDIO_SUBSTRINGS = ("audio", "sound", "pronunc", "voice", "sonido", "voz", "aussprache", "mp3", "recording", "аудио", "音频", "发音")
_TRANSLATION_AUDIO = ("translation", "meaning", "definition", "译文", "释义", "翻译")
_EXAMPLE_AUDIO_SUBSTRINGS = ("example", "sentence", "例文", "예문", "مثال", "satz", "sent", "例句", "ejemplo", "frase", "oración", "oracion", "beispiel", "exemple", "пример")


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
    txt = _STYLE_SCRIPT_RE.sub(" ", str(raw or ""))
    txt = _SOUND_RE.sub("", txt)
    txt = re.sub(r"<br\s*/?>|</(?:div|p|li|tr)>", " ", txt, flags=re.I)
    txt = re.sub(r"<[^>]+>", "", txt)
    txt = html.unescape(txt)
    return re.sub(r"\s+", " ", txt).strip()


def _spoken_line(raw: str, lang: str) -> str:
    """Separate bilingual lines before plain-text extraction loses the boundary."""
    parts = re.split(r"<br\b[^>]*>|</(?:div|p|li|tr)>|\r?\n", raw or "", flags=re.I)
    lines = [_strip_plain(part) for part in parts]
    lines = [line for line in lines if line]
    if not lines:
        return ""
    if lang in ("en", "es", "de", "fr"):
        # Some decks put the translation immediately after the terminal punctuation.
        result = []
        for line in lines:
            line = re.split(r"(?<=[.!?…])\s*(?=[\u3400-\u9fff\u3040-\u30ff\uac00-\ud7af])", line)[0]
            if not re.search(r"[a-zA-ZÀ-ÿ]", line) or re.match(r"^[\u3400-\u9fff\u3040-\u30ff\uac00-\ud7af]", line):
                if result:
                    break
                continue
            result.append(line)
        return " ".join(result)
    return " ".join(line for line in lines if languages.detect_text_language(line) == lang) or lines[0]


def _extract_primary_and_inline_ipa(raw: str) -> tuple[str, str]:
    """Extract clean primary word/phrase text and any trailing inline /IPA/ from messy third-party APKG HTML."""
    txt = _STYLE_SCRIPT_RE.sub(" ", str(raw or ""))
    txt = _SOUND_RE.sub("", txt)
    txt = re.sub(r"<br\s*/?>|</(?:div|p|li|tr)>", "\n", txt, flags=re.I)
    txt = re.sub(r"<[^>]+>", "", txt)
    txt = html.unescape(txt)
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in txt.splitlines()]
    lines = [ln for ln in lines if ln]
    if not lines:
        return "", ""
    first = lines[0]
    inline_ipa = ""
    # If line 2 is a phonetic line like "/əˈbændən/" or "[ə'bændən]", capture it as phonetic fallback
    if len(lines) >= 2 and re.match(r"^[/\[].*[/\]]$", lines[1]) and len(lines[1]) <= 48:
        inline_ipa = lines[1].strip("/[] ")
    # Also strip trailing inline IPA on line 1 (e.g., "abandon /əˈbændən/")
    m_ipa = _TRAILING_IPA_RE.search(first)
    if m_ipa:
        if not inline_ipa:
            inline_ipa = m_ipa.group(0).strip().strip("/[] ")
        first = first[: m_ipa.start()].strip()
    return first, inline_ipa


def _extract_sound(raw: str) -> str:
    m = _SOUND_RE.search(str(raw or ""))
    return m.group(1).strip() if m else ""


def _extract_all_sounds(raw: str) -> list[str]:
    out: list[str] = []
    for m in _SOUND_RE.finditer(str(raw or "")):
        fn = m.group(1).strip()
        if fn and fn not in out:
            out.append(fn)
    return out


def classify_model(model: Any) -> dict[str, Any]:
    """Inspect an Anki note type and map semantic multi-language learning field roles safely."""
    if not isinstance(model, dict):
        return {"kind": "other", "fields": {}, "ords": {}}

    # Never hijack Cloze note types (model["type"] == 1): let Anki render Cloze natively
    if int(model.get("type", 0) or 0) == 1:
        return {"kind": "other", "fields": {}, "ords": {}}

    flds = list(model.get("flds") or [])
    by_low: dict[str, tuple[int, str]] = {}
    ordered: list[tuple[int, str]] = []
    ordered_low: list[tuple[int, str, str]] = []
    for idx, f in enumerate(flds):
        name = str(f.get("name", "")).strip()
        ord_i = int(f["ord"]) if str(f.get("ord", "")).isdecimal() else idx
        if name:
            low = re.sub(r"[\s_\-]+", "", name.lower())
            ordered.append((ord_i, name))
            ordered_low.append((ord_i, name, low))
            by_low.setdefault(low, (ord_i, name))

    def _pick(*candidates: str) -> tuple[int, str] | None:
        for c in candidates:
            hit = by_low.get(c)
            if hit is not None:
                return hit
        return None

    word_f = _pick(
        "word", "vocabulary", "vocab", "spelling", "headword", "term", "lemma", "vokabel", "target", "foreign", "l2",
        "spanish", "espanol", "español", "palabra", "palabraes", "palabraespañol", "término", "termino", "castellano", "sp", "es", "西班牙语", "西班牙文", "西语", "西文",
        "french", "francais", "français", "mot", "fr", "法语", "法文",
        "german", "deutsch", "wort", "de", "德语", "德文",
        "russian", "russkiy", "слово", "русский", "ru", "俄语", "俄文",
        "japanese", "nihongo", "kanji", "jp", "ja", "日本語", "日语", "日文", "単語",
        "korean", "hangul", "kr", "ko", "한국어", "韩语", "韓語", "韩文", "단어",
        "arabic", "ar", "العربية", "阿拉伯语", "阿拉伯文", "كلمة",
        "hanzi", "mandarin", "zh", "汉字", "漢字", "词语", "詞語",
        "单词", "词汇", "词条", "生词", "外语",
    )
    front_f = _pick("front", "正面", "文字", "question", "prompt", "vorderseite", "anverso", "recto", "лицо", "frage", "pregunta", "expression")
    back_f = _pick("back", "背面", "释义", "answer", "meaning", "rückseite", "reverso", "verso", "оборот", "antwort", "respuesta")
    # Note: "english"/"英语" is ONLY treated as a primary field if no foreign/word/front field precedes it!
    # Otherwise (e.g., Spanish | English or Front | English), "English" is the translation/meaning field!
    english_f = _pick("english", "eng", "英语", "英文")
    phrase_only_f = _pick(
        "phrase", "spoken", "sentence", "idiom", "frase", "satz", "предложение", "短语", "口语", "句子"
    )
    phrase_f = None
    if word_f is None:
        if phrase_only_f is not None:
            phrase_f = phrase_only_f
        elif english_f is not None and (front_f is None or english_f[0] <= front_f[0]):
            phrase_f = english_f

    meaning_cn_f = _pick(
        "meaningcn", "meaning", "cn", "chinese", "translation", "trans", "def", "definition",
        "traduction", "traducción", "traduccion", "definición", "definicion", "bedeutung", "significado", "перевод", "значение", "gloss", "explanation",
        "意味", "뜻", "المعنى", "中文", "中文释义", "释义", "翻译", "解释",
    ) or back_f

    meaning_en_f = _pick("meaningen", "endef", "engdef", "definitionen", "englishdef", "英英释义")
    phonetic_us_f = _pick(
        "phoneticus", "phonetic", "ipa", "usphonetic", "transcription", "транскрипция",
        "kana", "furigana", "reading", "romaji", "pinyin", "zhuyin", "yomi", "読み", "발음",
        "音标", "美音音标", "美音", "假名", "读音", "拼音", "注音",
    )
    phonetic_uk_f = _pick("phoneticuk", "ukphonetic", "英音音标", "英音")
    audio_f = _pick("wordaudio", "audioword", "wordsound", "soundword", "headwordaudio", "audioheadword", "单词音频", "单词发音", "audio", "audiopalabra", "palabraaudio", "sonido", "voz", "pronunciación", "pronunciacion", "audious", "audiouk", "pronunciation", "sound", "voice", "aussprache", "аудио", "音频", "发音")
    # A bilingual model may put translation audio first.
    hint = languages.detect_hint_language(word_f[1]) if word_f else None
    if hint:
        audio_f = _pick("audio"+hint, hint+"audio", "sound"+hint, hint+"sound") or audio_f
    if audio_f is None:
        # Broaden audio detection for third-party APKGs like WordAudio, Audio_ES, FrontSound, etc.
        for ord_i, nm, low in ordered_low:
            if not re.search(r"(?:^ex(?:audio|sound)|(?:audio|sound)ex$)", low) and any(tok in low for tok in _AUDIO_SUBSTRINGS) and not any(
                    tok in low for tok in _EXAMPLE_AUDIO_SUBSTRINGS + _TRANSLATION_AUDIO):
                audio_f = (ord_i, nm)
                break

    example_en_f = _pick("exampleen", "example", "sentenceen", "sentences", "ejemplo", "ejemploes", "frasedeejemplo", "oración", "oracion", "exemple", "beispiel", "пример", "例句", "英文例句")
    example_cn_f = _pick("examplecn", "sentencecn", "例句中文", "例句翻译")
    line_f = _pick("line", "context", "原句")
    tip_f = _pick("tip", "note", "notes", "解析", "提示")

    # Skip pure metadata/ID/number/media columns when choosing positional fallbacks
    _MEANING_ONLY_NAMES = frozenset({
        "meaningcn", "meaning", "cn", "chinese", "translation", "trans", "def", "definition",
        "traduction", "traducción", "traduccion", "definición", "definicion", "bedeutung", "significado", "перевод", "значение", "gloss", "explanation",
        "中文", "汉语", "中文释义", "释义", "翻译", "解释",
    })
    non_meta = [(ord_i, nm) for ord_i, nm, low in ordered_low if low not in _METADATA_FIELD_NAMES and not any(tok in low for tok in _AUDIO_SUBSTRINGS)]
    non_meta_target = [(ord_i, nm) for ord_i, nm, low in ordered_low if low not in _METADATA_FIELD_NAMES and low not in _MEANING_ONLY_NAMES and not any(tok in low for tok in _AUDIO_SUBSTRINGS)]

    if word_f is not None:
        kind = "word"
        primary_f = word_f
    elif phrase_f is not None:
        # Distinguish dedicated phrase decks (with Line/Scene/Phrase field) from single-word "English" field decks
        if phrase_only_f is not None or line_f is not None or _pick("scene") is not None:
            kind = "phrase"
        else:
            kind = "basic"
        primary_f = phrase_f
    elif front_f is not None and (meaning_cn_f is not None or len(ordered) >= 2):
        kind = "basic"
        primary_f = front_f
    elif non_meta_target and len(non_meta) >= 2:
        kind = "basic"
        primary_f = non_meta_target[0]
    elif len(non_meta) >= 2:
        kind = "basic"
        primary_f = non_meta[0]
    elif len(ordered) >= 2:
        kind = "basic"
        primary_f = ordered[0]
    else:
        kind = "other"
        primary_f = None

    # If meaning_cn_f is still missing (or collided with primary_f), allow English translation field or next non-metadata field!
    if meaning_cn_f is None or (primary_f is not None and meaning_cn_f[0] == primary_f[0]):
        if english_f is not None and (primary_f is None or english_f[0] != primary_f[0]):
            meaning_cn_f = english_f
        elif back_f is not None and (primary_f is None or back_f[0] != primary_f[0]):
            meaning_cn_f = back_f
        else:
            meaning_cn_f = None
            for cand in non_meta:
                if (primary_f is None or cand[0] != primary_f[0]) and cand not in (audio_f, example_en_f, example_cn_f, phonetic_us_f, phonetic_uk_f, line_f, tip_f):
                    meaning_cn_f = cand
                    break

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
    example_media = tuple(nm for _, nm, low in ordered_low
                          if any(token in low for token in _EXAMPLE_AUDIO_SUBSTRINGS)
                          or re.search(r"^(?:exaudio|exsound|audioex|soundex)$", low))
    # Regional recordings are alternatives, never substitute example/translation tracks.
    word_media = tuple(nm for _, nm, low in ordered_low if re.fullmatch(
        r"(?:(?:word|headword)?(?:audio|sound|pronunciation|voice)(?:us|uk|gb|am|br|american|british|[12])?"
        r"|(?:us|uk|gb|american|british)(?:audio|sound|pronunciation|voice)|(?:美音|英音)(?:音频|发音)?)", low))
    translation_media = tuple(nm for _, nm, low in ordered_low
                              if any(token in low for token in _TRANSLATION_AUDIO)
                              and any(token in low for token in _AUDIO_SUBSTRINGS))
    return {"kind": kind, "fields": fields, "ords": ords, "example_media": example_media,
            "translation_media": translation_media, "word_media": word_media}


def classify_text_as_english_kind(text: str) -> str:
    """Distinguish single target-language word vs phrase vs non-target content for Basic decks."""
    ok, kind = languages.is_target_language_text(text)
    return kind if ok else "other"


def extract_note_fields(
    note: Any,
    pre_model: dict[str, Any] | None = None,
    pre_cls: dict[str, Any] | None = None,
) -> dict[str, Any]:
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
        "audio_files": [],
        "example_en": "",
        "example_cn": "",
        "line": "",
        "is_strict_model": False,
    }
    if note is None:
        return empty
    if pre_model is not None:
        model = pre_model
    else:
        try:
            model = note.note_type() if hasattr(note, "note_type") else None
        except Exception:
            model = None

    if pre_cls is not None:
        cls = pre_cls
    else:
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
    if _CLOZE_RE.search(primary_raw):
        return empty
    primary_clean, inline_ipa = _extract_primary_and_inline_ipa(primary_raw)
    if not primary_clean:
        return empty

    audio_raw = _raw("audio")
    target_field = fmap.get("primary","")
    meaning_cn_raw = _raw("meaning_cn").strip()

    # Universal any-language-pair (L1 <-> L2) extraction across all 9 supported languages (en/es/fr/de/ru/zh/ja/ko/ar)
    text_kind = classify_text_as_english_kind(primary_clean)
    model_name_str = str(model.get("name", "")) if isinstance(model, dict) else ""
    study_base = i18n.ui_lang_to_base_lang()
    primary_lang = languages.detect_script_or_lang(primary_clean) if text_kind != "other" else None

    # Check if Front is in user's L1 (mother language) while Back/secondary holds a clean foreign L2 word/phrase!
    # Examples:
    #   - zh_CN user imports CN->ES Basic APKG (Front="一", Back="uno") -> swap to word="uno", meaning="一"
    #   - en_US user imports EN->JA Basic APKG (Front="eat", Back="食べる") -> swap to word="食べる", meaning="eat"
    #   - en_US user imports EN->ZH Basic APKG (Front="apple", Back="苹果") -> swap to word="苹果", meaning="apple"
    # Safeguard: never flip explicit target-word models (like CET4 Word/MeaningCN) unless primary is pure Chinese L1!
    can_try_swap = (
        text_kind == "other"
        or (
            primary_lang == study_base
            and (
                model_kind == "basic"
                or (study_base == "zh" and is_pure_cjk_meaning(primary_clean))
            )
        )
    )
    swapped = False
    if can_try_swap and not _NON_TARGET_DECK_RE.search(model_name_str):
        cand_raws: list[str] = []
        if meaning_cn_raw:
            cand_raws.append(meaning_cn_raw)
        back_raw = _raw("back").strip()
        if back_raw and back_raw not in cand_raws:
            cand_raws.append(back_raw)
        if hasattr(note, "fields"):
            for fval in list(note.fields or []):
                fs = str(fval or "").strip()
                if fs and fs != primary_raw.strip() and fs not in cand_raws:
                    cand_raws.append(fs)
        for c_raw in cand_raws:
            if _CLOZE_RE.search(c_raw):
                continue
            c_clean, c_ipa = _extract_primary_and_inline_ipa(c_raw)
            if not c_clean:
                continue
            # Do not mistake a POS-formatted dictionary gloss ("v. 放弃；抛弃") for a headword
            if _GLOSS_POS_PREFIX_RE.match(c_clean) or "；" in c_clean or ";" in c_clean:
                continue
            ck = classify_text_as_english_kind(c_clean)
            if ck not in ("word", "phrase"):
                continue
            c_lang = languages.detect_script_or_lang(c_clean)
            if c_lang and c_lang != study_base:
                meaning_cn_raw = primary_raw.strip()
                primary_clean = c_clean
                primary_lang = c_lang
                if c_ipa and not inline_ipa:
                    inline_ipa = c_ipa
                target_field = next((str(f["name"]) for f in (model or {}).get("flds",[])
                                     if f["name"] in note and str(note[f["name"]]).strip()==c_raw), "")
                primary_raw = c_raw
                text_kind = ck
                swapped = True
                break

    # Safeguard for monolingual Chinese Q&A knowledge flashcards (e.g. Math/History/Law when user's L1 is Chinese):
    # If user's study_lang is zh_* and BOTH sides are pure Hanzi (not swapped, and model isn't an explicit Chinese-vocab deck),
    # keep as "other" so non-language Q&A decks are never hijacked as spelling cards!
    if (
        not swapped
        and study_base == "zh"
        and primary_lang == "zh"
        and model_kind == "basic"
        and not _EXPLICIT_ZH_DECK_RE.search(model_name_str)
    ):
        back_plain = _strip_plain(meaning_cn_raw)
        back_lang = languages.detect_script_or_lang(back_plain) if back_plain else "zh"
        if not back_plain or back_lang == "zh":
            return empty

    if text_kind == "other":
        return empty

    resolved_kind = model_kind
    if model_kind == "basic":
        resolved_kind = text_kind
    elif model_kind == "word" and len(primary_clean) > 40:
        resolved_kind = "phrase"

    if resolved_kind == "word" and len(primary_clean) > 40:
        return empty

    # Only word audio counts. An example recording must not suppress missing-word repair.
    audio_files = list(dict.fromkeys(_extract_all_sounds(audio_raw)+_extract_all_sounds(primary_raw)))
    plain_file = audio_raw.strip()
    if re.fullmatch(r"[^/\\<>:\[\]]+\.(?:mp3|wav|ogg|opus|flac|m4a|aac|webm)",plain_file,re.I):
        audio_files.append(plain_file)
    for name in cls.get("word_media", ()):
        if name not in note or name == cls.get("fields", {}).get("audio"):
            continue
        raw = str(note[name] or "").strip()
        audio_files.extend(_extract_all_sounds(raw))
        if re.fullmatch(r"[^/\\<>:\[\]]+\.(?:mp3|wav|ogg|opus|flac|m4a|aac|webm)", raw, re.I):
            audio_files.append(raw)
    audio_files = list(dict.fromkeys(audio_files))
    # Basic decks often store one recording alongside the translation.
    if not audio_files and not audio_raw.strip():
        back_audio = _extract_all_sounds(meaning_cn_raw)
        if len(back_audio) == 1:
            audio_files = back_audio
    example_files = set()
    for name in (*cls.get("example_media", ()), *cls.get("translation_media", ())):
        if name in note:
            example_files.update(_extract_all_sounds(note[name]))
    # A Basic back may also embed the same recording as a dedicated
    # translation/example track. Do not infer word audio from that duplicate.
    if not audio_raw.strip() and not _extract_all_sounds(primary_raw):
        audio_files = [name for name in audio_files if name not in example_files]
    audio_file = audio_files[0] if audio_files else ""
    phon_us = _strip_plain(_raw("phonetic_us")) or inline_ipa
    return {
        "kind": resolved_kind,
        "word": primary_clean if resolved_kind == "word" else "",
        "english": primary_clean if resolved_kind == "phrase" else "",
        "meaning_cn": meaning_cn_raw,
        "meaning_en": _raw("meaning_en").strip(),
        "phonetic_us": phon_us,
        "phonetic_uk": _strip_plain(_raw("phonetic_uk")),
        "audio_raw": audio_raw.strip(),
        "target_field": target_field,
        "audio_file": audio_file,
        "audio_files": audio_files,
        "example_files": sorted(example_files.difference(audio_files)),
        "example_en": _strip_plain(_raw("example_en")),
        "example_cn": _strip_plain(_raw("example_cn")),
        "line": _strip_plain(_raw("line")),
        "line_raw": _raw("line"),
        "is_strict_model": model_kind in ("word", "phrase"),
    }


_cfg_getter: Callable[[], dict[str, Any]] | None = None


def set_cfg_getter(getter: Callable[[], dict[str, Any]] | None) -> None:
    """Wire live config getter so deck sorting honors user preferences automatically."""
    global _cfg_getter
    _cfg_getter = getter


def _effective_cfg(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    if isinstance(cfg, dict):
        return cfg
    if _cfg_getter is not None:
        try:
            res = _cfg_getter()
            if isinstance(res, dict):
                return res
        except Exception:
            pass
    return {}


def sort_decks(
    decks: list[dict[str, Any]],
    cfg: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Sort top-level deck dicts by target language (default), name, or user custom order."""
    if not decks:
        return []
    eff = _effective_cfg(cfg)
    mode = str(eff.get("deck_sort_mode") or "lang").strip().lower()
    if mode not in ("lang", "name", "custom"):
        mode = "lang"
    if mode == "name":
        return sorted(
            decks,
            key=lambda d: (str(d.get("name") or "").lower(), int(d.get("id") or 0)),
        )
    if mode == "custom":
        raw_custom = eff.get("deck_custom_order") or []
        custom_rank: dict[int, int] = {}
        for item in raw_custom:
            try:
                did_i = int(item)
            except Exception:
                continue
            if did_i > 0 and did_i not in custom_rank:
                custom_rank[did_i] = len(custom_rank)
        if custom_rank:
            return sorted(
                decks,
                key=lambda d: (
                    0 if int(d.get("id") or 0) in custom_rank else 1,
                    custom_rank.get(int(d.get("id") or 0), languages.get_lang_sort_rank(str(d.get("lang") or "en"))),
                    str(d.get("name") or "").lower(),
                    int(d.get("id") or 0),
                ),
            )
    return sorted(
        decks,
        key=lambda d: (
            languages.get_lang_sort_rank(str(d.get("lang") or "en")),
            str(d.get("name") or "").lower(),
            int(d.get("id") or 0),
        ),
    )


def list_top_decks_classified(col: Any, cfg: dict[str, Any] | None = None) -> list[dict[str, Any]]:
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
        if col.decks.is_filtered(did):
            continue
        top_name = name.split("::", 1)[0]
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
            if mk in ("basic", "word"):
                probe_key = (top_did, int(mid_r or 0))
                b_kind = basic_sample_kind.get(probe_key)
                if b_kind is None:
                    b_kind = _probe_basic_deck_kind(col, top_did, m_info)
                    basic_sample_kind[probe_key] = b_kind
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
    return sort_decks(out, cfg)


def _probe_basic_deck_kind(col: Any, top_did: int, model_info: dict[str, Any]) -> str:
    """Sample a few notes from a deck to distinguish vocab/phrase decks (all 9 languages, any L1<->L2) from Q&A decks."""
    ords = model_info.get("ords") or {}
    primary_ord = int(ords.get("primary", 0))
    fallback_ord = ords.get("meaning_cn") if ords.get("meaning_cn") is not None else ords.get("back")
    try:
        d_obj = col.decks.get(int(top_did))
        d_name = str(d_obj.get("name", "")) if d_obj is not None else ""
        if d_name and _NON_TARGET_DECK_RE.search(d_name):
            return "other"
        child_ids = [int(top_did)] + [int(sid) for _, sid in col.decks.children(int(top_did))]
        ph = ",".join("?" for _ in child_ids)
        rows = col.db.all(
            f"SELECT n.flds FROM cards c JOIN notes n ON c.nid = n.id WHERE (c.did IN ({ph}) OR c.odid IN ({ph})) LIMIT 12",
            *child_ids,
            *child_ids,
        )
        if not rows:
            return "other"
        study_base = i18n.ui_lang_to_base_lang()
        explicit_zh_deck = bool(_EXPLICIT_ZH_DECK_RE.search(d_name))
        counts = {"word": 0, "phrase": 0, "other": 0}
        for (flds_raw,) in rows:
            parts = str(flds_raw or "").split("\x1f")
            txt = parts[primary_ord] if primary_ord < len(parts) else ""
            clean_p, _ = _extract_primary_and_inline_ipa(txt)
            k = classify_text_as_english_kind(clean_p)
            p_lang = languages.detect_script_or_lang(clean_p) if k != "other" else None
            b_txt = parts[int(fallback_ord)] if (fallback_ord is not None and int(fallback_ord) < len(parts)) else ""
            clean_b, _ = _extract_primary_and_inline_ipa(b_txt) if b_txt else ("", "")
            b_lang = languages.detect_script_or_lang(clean_b) if clean_b else None

            if (k == "other" or p_lang == study_base) and clean_b:
                kb = classify_text_as_english_kind(clean_b)
                if kb in ("word", "phrase") and b_lang and b_lang != study_base and not _GLOSS_POS_PREFIX_RE.match(clean_b):
                    k = kb
                elif (
                    study_base == "zh"
                    and p_lang == "zh"
                    and (not b_lang or b_lang == "zh")
                    and not explicit_zh_deck
                ):
                    k = "other"
            counts[k] += 1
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
        if not name or col.decks.is_filtered(int(did)):
            return None
        return d
    except Exception:
        return None


def resolve_roles(col: Any, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Resolve core/vocab/phrase/adv deck roles cleanly by bound ID first, then smart auto-detection."""
    decks = list_top_decks_classified(col, cfg=cfg)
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


def has_existing_word(col: Any, word: str) -> bool:
    """Return True if *word* already exists in Word/Front or any collection note type's primary/first field."""
    w = str(word or "").strip()
    if col is None or not w:
        return False
    field_names: list[str] = ["Word", "Front"]
    seen_low: set[str] = {"word", "front"}
    try:
        models_mgr = getattr(col, "models", None)
        all_models = list(models_mgr.all()) if (models_mgr is not None and hasattr(models_mgr, "all")) else []
        for m in all_models:
            cands: list[str] = []
            cls = classify_model(m)
            prim = str((cls.get("fields") or {}).get("primary") or "").strip()
            if prim:
                cands.append(prim)
            flds = m.get("flds") or []
            if flds and isinstance(flds[0], dict):
                f0 = str(flds[0].get("name") or "").strip()
                if f0:
                    cands.append(f0)
            for fn in cands:
                low = fn.lower()
                if low not in seen_low:
                    seen_low.add(low)
                    field_names.append(fn)
    except Exception:
        pass

    esc_w = languages.escape_anki_search_val(w)
    for fn in field_names:
        safe_fn = fn.replace("\\", "\\\\").replace(" ", "\\ ").replace(":", "\\:")
        try:
            if col.find_notes(f'{safe_fn}:"{esc_w}"'):
                return True
        except Exception:
            continue
    return False
