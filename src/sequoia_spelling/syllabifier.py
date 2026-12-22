"""Pure-Python multi-language syllabifier (Knuth-Liang en_US + native es, fr, de, ru rules)."""

from __future__ import annotations

import os
import unicodedata
import re
from functools import lru_cache

if __package__:
    from . import languages
else:
    import languages

_DIC_PATH = os.path.join(os.path.dirname(__file__), "hyph_en_US.dic")

_DIGRAPH_PAIRS = frozenset({"th", "sh", "ch", "ph", "wh", "ck", "ng", "qu", "gh", "wr", "kn"})
_SUFFIXES = (
    "tion",
    "sion",
    "ment",
    "ness",
    "able",
    "ible",
    "ing",
    "ful",
    "less",
    "ous",
    "ive",
    "ize",
    "ise",
    "ary",
    "ery",
    "ory",
)
_VOWELS = frozenset("aeiouy")

_ES_VOWELS = frozenset("aeiouáéíóúü")
_ES_STRONG = frozenset("aeoáéóíú")
_ES_ONSETS = frozenset({"bl", "br", "cl", "cr", "dr", "fl", "fr", "gl", "gr", "pl", "pr", "tr", "ch", "ll", "rr", "qu", "gu"})

_FR_VOWELS = frozenset("aeiouyàâéèêëîïôùûüœæ")
_FR_ONSETS = frozenset({"bl", "br", "cl", "cr", "dr", "fl", "fr", "gl", "gr", "pl", "pr", "tr", "vr", "ch", "ph", "gn", "th", "qu", "gu"})

_DE_VOWELS = frozenset("aeiouyäöü")
_DE_PREFIXES = ("unbe", "ver", "vor", "zer", "ent", "emp", "miss", "über", "unter", "durch", "be", "ge", "er")
_DE_SUFFIXES = ("schaft", "heit", "keit", "chen", "lein", "lich", "isch", "ung", "bar", "sam", "los", "ig")
_DE_ONSETS = frozenset({"bl", "br", "cl", "cr", "dr", "fl", "fr", "gl", "gr", "kl", "kn", "kr", "pf", "pl", "pr", "sp", "st", "tr", "ch", "ph", "th", "qu"})

_RU_VOWELS = frozenset("аеёиоуыэюя")
_RU_SONORANTS = frozenset("рлмнй")
_RU_KEEP_PREV = frozenset("ьъй")


@lru_cache(maxsize=1)
def _load_patterns() -> dict[str, tuple[int, ...]]:
    """Parse hyph_en_US.dic into Knuth-Liang pattern dictionary."""
    patterns: dict[str, tuple[int, ...]] = {}
    if not os.path.exists(_DIC_PATH):
        return patterns

    with open(_DIC_PATH, "r", encoding="utf-8") as fh:
        for raw_line in fh:
            line = raw_line.strip()
            if (
                not line
                or line.startswith("%")
                or line.startswith("#")
                or line in ("UTF-8", "ISO8859-1")
                or line.startswith(("LEFTHYPHENMIN", "RIGHTHYPHENMIN", "COMPOUND"))
            ):
                continue
            if "/" in line:
                line = line.split("/", 1)[0]
            if not line:
                continue

            chars: list[str] = []
            nums: list[int] = [0]
            for ch in line:
                if ch.isdigit():
                    nums[-1] = int(ch)
                else:
                    chars.append(ch)
                    nums.append(0)
            key = "".join(chars)
            if key:
                patterns[key] = tuple(nums)
    return patterns


def _liang_splits(word_lower: str, left_min: int = 2, right_min: int = 2) -> list[int]:
    """Compute valid split indices inside word_lower using Liang's algorithm."""
    patterns = _load_patterns()
    if not patterns:
        return []

    work = f".{word_lower}."
    work_len = len(work)
    points = [0] * (work_len + 1)

    for i in range(work_len):
        for j in range(i + 1, work_len + 1):
            pat = patterns.get(work[i:j])
            if pat is not None:
                for k, val in enumerate(pat):
                    if val > points[i + k]:
                        points[i + k] = val

    # points index p corresponds to boundary before work[p], i.e. before word_lower[p - 1]
    splits: list[int] = []
    n = len(word_lower)
    for idx in range(left_min, n - right_min + 1):
        if points[idx + 1] % 2 == 1:
            splits.append(idx)
    return splits


def _vowel_cluster_fallback(word: str) -> list[str]:
    """Conservative fallback split for 5+ letter words not split by strict hyphenation."""
    low = word.lower()
    n = len(low)
    if n < 5:
        return [word]

    # Check explicit productive suffix split first
    for suf in _SUFFIXES:
        if low.endswith(suf) and n - len(suf) >= 3:
            stem = word[: n - len(suf)]
            tail = word[n - len(suf) :]
            sub = hyphenate_single(stem, allow_fallback=True) if len(stem) >= 5 else [stem]
            return sub + [tail]

    # Find vowel clusters, ignoring a lone silent trailing 'e' (unless C+le)
    clusters: list[tuple[int, int]] = []
    i = 0
    while i < n:
        if low[i] in _VOWELS:
            start = i
            while i < n and low[i] in _VOWELS:
                i += 1
            clusters.append((start, i))
        else:
            i += 1

    if len(clusters) >= 2:
        last_start, last_end = clusters[-1]
        is_silent_e = (
            last_end == n
            and last_end - last_start == 1
            and low[last_start] == "e"
            and not (last_start >= 2 and low[last_start - 1] == "l" and low[last_start - 2] not in _VOWELS)
        )
        if is_silent_e:
            clusters.pop()

    if len(clusters) < 2:
        return [word]

    # Split between first two sounded vowel nuclei
    _, end1 = clusters[0]
    start2, _ = clusters[1]
    gap = start2 - end1
    if gap == 0:
        return [word]
    if gap == 1:
        # e.g. w-a-t-e-r -> wa-ter, unless consonant + 'h'/'r' etc., or keep short first syllable
        split_at = end1 + 1 if end1 == 1 else end1
    else:
        # Preserve common consonant digraphs together
        mid = end1 + gap // 2
        if gap >= 2 and low[mid - 1 : mid + 1] in _DIGRAPH_PAIRS:
            mid = mid + 1 if mid - 1 >= end1 and (mid + 1) <= start2 else end1
        split_at = mid

    if 2 <= split_at <= n - 2:
        return [word[:split_at], word[split_at:]]
    return [word]


def _splits_to_parts(word: str, splits: list[int]) -> list[str]:
    if not splits:
        return [word]
    parts: list[str] = []
    prev = 0
    for idx in sorted(set(i for i in splits if 0 < i < len(word))):
        if idx > prev:
            parts.append(word[prev:idx])
            prev = idx
    if prev < len(word):
        parts.append(word[prev:])
    return parts or [word]


def _syllabify_spanish(word: str) -> list[str]:
    low = word.lower()
    n = len(low)
    if n <= 2:
        return [word]

    # Build vowel nuclei ignoring silent 'u' in gue/gui/que/qui
    nuclei: list[tuple[int, int]] = []
    i = 0
    while i < n:
        ch = low[i]
        is_silent_u = (
            ch == "u"
            and i >= 1
            and low[i - 1] in ("q", "g")
            and i + 1 < n
            and low[i + 1] in ("e", "i", "é", "í")
        )
        if ch in _ES_VOWELS and not is_silent_u:
            start = i
            i += 1
            while i < n and low[i] in _ES_VOWELS:
                prev_ch = low[i - 1]
                cur_ch = low[i]
                # Hiatus when two strong vowels (or accented í/ú) meet
                if (prev_ch in _ES_STRONG and cur_ch in _ES_STRONG) or cur_ch in ("í", "ú") or prev_ch in ("í", "ú"):
                    break
                i += 1
            nuclei.append((start, i))
        else:
            i += 1

    if len(nuclei) <= 1:
        return [word]

    splits: list[int] = []
    for k in range(len(nuclei) - 1):
        _, e1 = nuclei[k]
        s2, _ = nuclei[k + 1]
        gap = s2 - e1
        if gap == 0 or gap == 1:
            splits.append(e1)
        elif gap == 2:
            c2 = low[e1:s2]
            splits.append(e1 if c2 in _ES_ONSETS else e1 + 1)
        else:
            c_last2 = low[s2 - 2 : s2]
            splits.append(s2 - 2 if c_last2 in _ES_ONSETS else s2 - 1)
    return _splits_to_parts(word, splits)


def _syllabify_french(word: str) -> list[str]:
    low = word.lower()
    n = len(low)
    if n <= 3:
        return [word]

    nuclei: list[tuple[int, int]] = []
    i = 0
    while i < n:
        if low[i] in _FR_VOWELS:
            start = i
            while i < n and low[i] in _FR_VOWELS:
                # Break hiatus around accented é/è/ê + vowel if not digraph
                if i > start and low[i] in ("é", "è", "ê", "à"):
                    break
                i += 1
            nuclei.append((start, i))
        else:
            i += 1

    # Absorb mute trailing -e / -es / -ent into previous syllable coda
    if len(nuclei) >= 2:
        ls, le = nuclei[-1]
        tail = low[ls:]
        if tail in ("e", "es", "ent") and (le - ls == 1):
            nuclei.pop()

    if len(nuclei) <= 1:
        return [word]

    splits: list[int] = []
    for k in range(len(nuclei) - 1):
        _, e1 = nuclei[k]
        s2, _ = nuclei[k + 1]
        gap = s2 - e1
        if gap <= 1:
            splits.append(e1)
        elif gap == 2:
            c2 = low[e1:s2]
            splits.append(e1 if c2 in _FR_ONSETS else e1 + 1)
        else:
            c_last2 = low[s2 - 2 : s2]
            splits.append(s2 - 2 if c_last2 in _FR_ONSETS else s2 - 1)
    return _splits_to_parts(word, splits)


def _syllabify_german(word: str) -> list[str]:
    low = word.lower()
    n = len(low)
    if n <= 3:
        return [word]

    for pref in _DE_PREFIXES:
        if low.startswith(pref) and n - len(pref) >= 3:
            return [word[: len(pref)]] + _syllabify_german(word[len(pref) :])

    for suf in _DE_SUFFIXES:
        if low.endswith(suf) and n - len(suf) >= 3:
            return _syllabify_german(word[: n - len(suf)]) + [word[n - len(suf) :]]

    nuclei: list[tuple[int, int]] = []
    i = 0
    while i < n:
        if low[i] in _DE_VOWELS:
            start = i
            i += 1
            while i < n and low[i] in _DE_VOWELS and low[i - 1 : i + 1] in ("ei", "ai", "au", "äu", "eu", "ie", "aa", "ee", "oo"):
                i += 1
            nuclei.append((start, i))
        else:
            i += 1

    if len(nuclei) <= 1:
        return [word]

    splits: list[int] = []
    for k in range(len(nuclei) - 1):
        _, e1 = nuclei[k]
        s2, _ = nuclei[k + 1]
        gap = s2 - e1
        if gap <= 1:
            splits.append(e1)
        elif gap == 2:
            c2 = low[e1:s2]
            if c2 in ("ch", "ck", "ph", "th", "qu"):
                splits.append(e1)
            else:
                splits.append(e1 if c2 in _DE_ONSETS else e1 + 1)
        else:
            if low[s2 - 3 : s2] == "sch":
                splits.append(s2 - 3 if s2 - 3 > e1 else e1)
            elif low[e1 : e1 + 3] == "sch":
                splits.append(e1 + 3 if e1 + 3 < s2 else e1 + 1)
            else:
                c_last2 = low[s2 - 2 : s2]
                splits.append(s2 - 2 if c_last2 in _DE_ONSETS else s2 - 1)
    return _splits_to_parts(word, splits)


def _syllabify_russian(word: str) -> list[str]:
    low = word.lower()
    n = len(low)
    vowels = [i for i, ch in enumerate(low) if ch in _RU_VOWELS]
    if len(vowels) <= 1:
        return [word]

    splits: list[int] = []
    for k in range(len(vowels) - 1):
        v1 = vowels[k]
        v2 = vowels[k + 1]
        cur = v1 + 1
        while cur < v2 and low[cur] in _RU_KEEP_PREV:
            cur += 1
        gap = v2 - cur
        if gap <= 1:
            splits.append(cur)
        elif gap >= 2:
            if low[cur] in _RU_SONORANTS and low[cur + 1] not in _RU_KEEP_PREV:
                splits.append(cur + 1)
            elif gap >= 3:
                splits.append(cur + 1)
            else:
                splits.append(cur)
    return _splits_to_parts(word, splits)


_JA_SMALL_KANA = frozenset("ゃゅょぁぃぅぇぉっャュョァィゥェォッー")
_AR_LONG_VOWELS = frozenset("اويى")


def _syllabify_east_asian(word: str, lang: str) -> list[str]:
    """Split zh/ja/ko into natural character/mora/Hangul-block syllables."""
    if not word:
        return [word]
    if lang == "ja":
        parts: list[str] = []
        for ch in word:
            if parts and ch in _JA_SMALL_KANA:
                parts[-1] += ch
            else:
                parts.append(ch)
        return parts
    # Chinese Hanzi & Korean Hangul blocks are each 1 natural syllable
    return list(word)


def _syllabify_arabic(word: str) -> list[str]:
    """Keep short Arabic words whole, or gently split longer words after long vowels."""
    if len(word) <= 4:
        return [word]
    splits: list[int] = []
    for i in range(1, len(word) - 2):
        if word[i] in _AR_LONG_VOWELS and (not splits or i + 1 - splits[-1] >= 2):
            splits.append(i + 1)
    return _splits_to_parts(word, splits) if splits else [word]


def hyphenate_single(
    word: str,
    left_min: int = 2,
    right_min: int = 2,
    allow_fallback: bool = True,
    lang: str = "en",
) -> list[str]:
    """Split a single word into syllables across all 9 supported languages, preserving original casing."""
    if not word:
        return [word]
    eff_lang = lang
    if eff_lang == "en":
        hint = languages.detect_text_language(word)
        if hint:
            eff_lang = hint

    if eff_lang in ("zh", "ja", "ko"):
        return _syllabify_east_asian(word, eff_lang)
    if eff_lang == "ar":
        return _syllabify_arabic(word)
    if eff_lang == "es":
        return _syllabify_spanish(word)
    if eff_lang == "fr":
        return _syllabify_french(word)
    if eff_lang == "de":
        return _syllabify_german(word)
    if eff_lang == "ru":
        return _syllabify_russian(word)

    if len(word) <= 3:
        return [word]

    splits = _liang_splits(word.lower(), left_min=left_min, right_min=right_min)
    if not splits:
        return _vowel_cluster_fallback(word) if allow_fallback else [word]

    parts: list[str] = []
    prev = 0
    for idx in splits:
        parts.append(word[prev:idx])
        prev = idx
    parts.append(word[prev:])
    return parts


def syllabify(phrase: str, lang: str = "en") -> list[dict]:
    """Break a word or short phrase into syllable/separator tokens for UI rendering.

    Returns a list of dicts:
      {"text": str, "is_sep": bool}
    """
    phrase = unicodedata.normalize("NFC", phrase or "")
    if lang == "ar":
        # Keep the vocalized prompt intact in CFG.word. Only base letters need tiles.
        phrase = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", phrase)
    tokens = re.findall(r"[^\W\d_]+|[\W\d_]+", (phrase or "").strip())
    result: list[dict] = []
    for tok in tokens:
        if tok.isalpha():
            for syl in hyphenate_single(tok, lang=lang):
                result.append({"text": syl, "is_sep": False})
        else:
            result.append({"text": tok, "is_sep": True})
    return result


def syllable_display(phrase: str, lang: str = "en") -> str:
    """Return a clean human-readable syllable breakdown string like 'en · vi · ron · ment'."""
    parts = syllabify(phrase, lang=lang)
    out: list[str] = []
    for p in parts:
        if p["is_sep"]:
            if p["text"].strip():
                out.append(p["text"].strip())
        else:
            out.append(p["text"])
    return " · ".join(out)
