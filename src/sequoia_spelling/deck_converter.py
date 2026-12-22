"""Universal deck format auto-detector, converter, direct Anki importer, and .apkg/.csv exporter.

Supports zero-dependency pure-Python parsing for:
- Native Anki packages (.apkg / .colpkg) -> pass-through directly to Anki's importer
- Excel spreadsheets (.xlsx via OOXML ZIP + XML)
- Word documents (.docx tables & paragraphs via OOXML ZIP + XML)
- PDF documents (.pdf via pypdf/fitz when installed, plus built-in pure-Python FlateDecode text extractor)
- Markdown notes & Notion exports (.md / .markdown tables, bullet lists, headings)
- CSV / TSV / TXT wordlists (Excel CSV, Quizlet, MoMo/墨墨, Eudic/欧路, Shanbay/扇贝, tab/comma/semicolon/dash/colon)
- JSON wordlists (arrays of objects/pairs, key-value maps, Quizlet/Notion JSON)
- Youdao XML wordbooks (.xml <wordbook><item>...)
- ZIP media bundles (.zip containing a wordlist + audio/image files)
"""

from __future__ import annotations

from contextlib import contextmanager
import csv
import html
import io
import json
import os
import re
import shutil
import sqlite3
import tempfile
import unicodedata
import time
import xml.etree.ElementTree as ET
import zipfile
import zlib
from dataclasses import dataclass
from typing import Any, Callable

if __package__:
    from . import app_theme, deck_registry, i18n, languages
else:
    import app_theme
    import deck_registry
    import i18n
    import languages

try:
    from aqt.qt import (
        QAbstractItemView,
        QCheckBox,
        QDialog,
        QFileDialog,
        QFrame,
        QHBoxLayout,
        QHeaderView,
        QLabel,
        QLineEdit,
        QPushButton,
        Qt,
        QTableWidget,
        QTableWidgetItem,
        QVBoxLayout,
        QWidget,
        qconnect,
    )
except Exception:
    QDialog = object  # type: ignore[assignment,misc]
    qconnect = lambda sig, fn: None  # type: ignore[assignment]


ALL_SUPPORTED_EXTS: tuple[str, ...] = (
    ".apkg",
    ".colpkg",
    ".xlsx",
    ".csv",
    ".tsv",
    ".txt",
    ".md",
    ".markdown",
    ".docx",
    ".pdf",
    ".json",
    ".xml",
    ".zip",
)

AUDIO_EXTS: frozenset[str] = frozenset({".mp3", ".wav", ".m4a", ".ogg", ".oga", ".opus", ".flac", ".aac"})
IMAGE_EXTS: frozenset[str] = frozenset({".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp"})

FORMAT_LABELS: dict[str, str] = {
    "apkg": "Anki (.apkg)",
    "colpkg": "Anki (.colpkg)",
    "xlsx": "Excel (.xlsx)",
    "docx": "Word (.docx)",
    "pdf": "PDF (.pdf)",
    "markdown": "Markdown (.md)",
    "csv": "CSV",
    "tsv": "TSV",
    "txt": "TXT / Wordlist",
    "json": "JSON",
    "xml_youdao": "Youdao XML",
    "zip_bundle": "ZIP Media Bundle",
    "unknown": "Unknown",
}


@dataclass
class ConvertedEntry:
    word: str
    meaning: str = ""
    phonetic: str = ""
    example_en: str = ""
    example_cn: str = ""
    audio: str = ""
    image: str = ""
    tags: str = ""


@dataclass
class ConversionResult:
    source_path: str
    detected_format: str
    format_label: str
    deck_name: str
    entries: list[ConvertedEntry]
    media_files: dict[str, str]  # basename -> local readable path (may be temp path)
    temp_dir: str = ""
    error_key: str = ""
    error_detail: str = ""

    def cleanup(self) -> None:
        if self.temp_dir and os.path.isdir(self.temp_dir):
            try:
                shutil.rmtree(self.temp_dir, ignore_errors=True)
            except Exception:
                pass
            self.temp_dir = ""


# ---------------------------------------------------------------------------
# Encoding & Header Helpers
# ---------------------------------------------------------------------------

_DECODE_CANDIDATES: tuple[str, ...] = (
    "utf-8-sig",
    "utf-8",
    "utf-16",
    "gb18030",
    "big5",
    "shift_jis",
    "cp949",
    "cp1251",
    "cp1256",
    "cp1252",
    "latin-1",
)

_HEADER_WORD_TOKENS = frozenset(
    {
        "word", "term", "front", "question", "vocab", "vocabulary", "expression", "headword",
        "lemma", "phrase", "item", "english", "target", "spelling", "kanji", "kana",
        "wort", "vokabel", "mot", "palabra", "слово", "كلمة",
        "单词", "词条", "词汇", "正面", "问题", "词语", "英文", "外语", "原词", "生词",
        "單詞", "詞條", "詞彙", "問題", "詞語", "単語", "表現", "表", "단어", "앞면",
    }
)
_HEADER_MEANING_TOKENS = frozenset(
    {
        "meaning", "definition", "def", "back", "answer", "translation", "trans", "gloss",
        "chinese", "cn", "zh", "meaningcn", "meaning_cn", "explanation", "sense", "note",
        "bedeutung", "übersetzung", "sens", "traduction", "significado", "traducción", "значение", "перевод", "معنى",
        "释义", "中文", "意思", "翻译", "背面", "答案", "解释", "词义", "含义", "中文释义",
        "釋義", "翻譯", "解釋", "詞義", "意味", "訳", "裏", "뜻", "의미", "뒷면",
    }
)
_HEADER_PHONETIC_TOKENS = frozenset(
    {
        "phonetic", "ipa", "pronunciation", "pron", "phoneticus", "phonetic_us", "phoneticuk",
        "reading", "furigana", "pinyin", "romaji", "transcription",
        "音标", "发音", "注音", "拼音", "读音", "音標", "發音", "読み", "発音", "발음",
    }
)
_HEADER_EX_EN_TOKENS = frozenset(
    {
        "example", "exampleen", "example_en", "sentence", "context", "usage", "sample",
        "例句", "英文例句", "原文例句", "例文", "예문",
    }
)
_HEADER_EX_CN_TOKENS = frozenset(
    {
        "examplecn", "example_cn", "exampletr", "example_tr", "exampletranslation",
        "sentencecn", "sentence_cn", "例句翻译", "例句中文", "译文", "例文訳", "예문 번역",
    }
)
_HEADER_AUDIO_TOKENS = frozenset(
    {"audio", "sound", "mp3", "voice", "pronunciationaudio", "音频", "发音文件", "音訊", "音声", "오디오"}
)
_HEADER_IMAGE_TOKENS = frozenset(
    {"image", "img", "picture", "pic", "photo", "图片", "圖片", "画像", "이미지"}
)
_HEADER_TAG_TOKENS = frozenset({"tag", "tags", "category", "unit", "lesson", "group", "标签", "分類", "分类", "タグ", "태그"})
_HEADER_INDEX_TOKENS = frozenset({"id", "no", "no.", "#", "index", "num", "rank", "freq", "序号", "编号", "排名", "編號"})

_SOUND_TAG_RE = re.compile(r"\[sound:([^\]]+)\]", re.I)
_IMG_TAG_RE = re.compile(r'<img\b[^>]*\bsrc=["\']([^"\']+)["\'][^>]*>', re.I)
_INLINE_PHONETIC_RE = re.compile(r"(?:^|\s)(/[^/\n]{1,36}/|\[[^\[\]\n]{1,36}\])(?:\s|$)")
_MD_BOLD_RE = re.compile(r"\*\*([^*]+)\*\*|__([^_]+)__|`([^`]+)`")
_LEAD_NUM_RE = re.compile(r"^\s*(?:\d+[.)、．\s]+|[-*•·▪▸►]\s+)")


def _ratio_encodable(chars: list[str], enc: str) -> float:
    if not chars:
        return 0.0
    ok = 0
    for ch in chars:
        try:
            ch.encode(enc)
            ok += 1
        except Exception:
            pass
    return ok / float(len(chars))


def _score_legacy_decode(text: str, enc: str, active_langs: set[str]) -> float:
    """Score script coherence for a candidate legacy (non-UTF-8) text decoding."""
    non_ascii = [ch for ch in text if ord(ch) > 127][:2000]
    if not non_ascii:
        return 50.0
    n = float(len(non_ascii))
    cyr = arb = kana = hangul = cjk = lat = bad = 0
    hangul_chars: list[str] = []
    cjk_chars: list[str] = []
    for ch in non_ascii:
        cp = ord(ch)
        if 0x0410 <= cp <= 0x044F or cp in (0x0401, 0x0451):
            cyr += 1
        elif 0x0621 <= cp <= 0x064A or 0x0660 <= cp <= 0x0669 or cp in (0x060C, 0x061B, 0x061F):
            arb += 1
        elif 0x3040 <= cp <= 0x30FF:
            kana += 1
        elif 0xAC00 <= cp <= 0xD7A3:
            hangul += 1
            hangul_chars.append(ch)
        elif (0x4E00 <= cp <= 0x9FFF) or (0x3000 <= cp <= 0x303F) or (0xFF01 <= cp <= 0xFF5E):
            cjk += 1
            if 0x4E00 <= cp <= 0x9FFF:
                cjk_chars.append(ch)
        elif (0x00C0 <= cp <= 0x00D6) or (0x00D8 <= cp <= 0x00F6) or (0x00F8 <= cp <= 0x00FF):
            lat += 1
        elif (
            (0x007F <= cp <= 0x009F)
            or cp == 0xFFFD
            or (0xE000 <= cp <= 0xF8FF)
            or (0xFF65 <= cp <= 0xFF9F)
            or (0x2500 <= cp <= 0x25FF)
        ):
            bad += 1
    bad_pen = (bad / n) * 120.0
    # Detect non-ASCII chars embedded directly next to ASCII Latin letters (strong signal of CP1252 accented Latin, NEVER Russian/Arabic)
    adj_ascii = 0
    sampled_pos = 0
    tlen = len(text)
    for idx_c, ch in enumerate(text):
        if ord(ch) > 127:
            sampled_pos += 1
            prev_a = idx_c > 0 and ("A" <= text[idx_c - 1] <= "Z" or "a" <= text[idx_c - 1] <= "z")
            next_a = (idx_c + 1) < tlen and ("A" <= text[idx_c + 1] <= "Z" or "a" <= text[idx_c + 1] <= "z")
            if prev_a or next_a:
                adj_ascii += 1
            if sampled_pos >= 500:
                break
    adj_ratio = adj_ascii / float(max(1, sampled_pos))

    if enc == "cp1251":
        if cyr == 0:
            return -50.0
        cyr_lower = sum(1 for ch in non_ascii if (0x0430 <= ord(ch) <= 0x044F or ord(ch) == 0x0451))
        cyr_upper = cyr - cyr_lower
        # Real Russian prose/vocab is predominantly lowercase (or uniform); CP1256 Arabic bytes (0xC1-0xDF) decode to unnatural mostly-UPPERCASE Cyrillic
        upper_ratio = cyr_upper / float(max(1, cyr))
        case_pen = 35.0 if (cyr >= 4 and upper_ratio > 0.55) else 0.0
        mix_pen = 65.0 if adj_ratio > 0.35 else 0.0
        return (cyr / n) * 100.0 - bad_pen - case_pen - mix_pen + (10.0 if "ru" in active_langs else 0.0)
    if enc == "cp1256":
        if arb == 0:
            return -50.0
        mix_pen = 65.0 if adj_ratio > 0.35 else 0.0
        return (arb / n) * 100.0 - bad_pen - mix_pen + (10.0 if "ar" in active_langs else 0.0)
    if enc == "shift_jis":
        sc = ((kana * 1.35 + cjk * 0.75) / n) * 95.0 - bad_pen + (10.0 if "ja" in active_langs else 0.0)
        if kana == 0 and "ja" not in active_langs:
            sc -= 40.0
        return sc
    if enc == "cp949":
        if hangul == 0:
            return -50.0
        # Real Korean uses KS X 1001 standard Hangul (0xB0..0xC8, 0xA1..0xFE); random Big5/GB18030 bytes decode to obscure UHC Hangul
        ks_ok = 0
        sample_h = hangul_chars[:200]
        for ch in sample_h:
            try:
                b = ch.encode("cp949")
                if len(b) == 2 and 0xB0 <= b[0] <= 0xC8 and 0xA1 <= b[1] <= 0xFE:
                    ks_ok += 1
            except Exception:
                pass
        ks_ratio = ks_ok / float(max(1, len(sample_h)))
        sc = ((hangul * (0.2 + 0.85 * ks_ratio) + cjk * 0.25) / n) * 96.0 - bad_pen + (10.0 if "ko" in active_langs else 0.0)
        if ks_ratio < 0.75:
            sc -= 50.0
        return sc
    if enc == "gb18030":
        # Common Simplified Chinese chars are predominantly GB2312; random Big5/CP949 bytes decode to rare GBK-only hanzi
        gb_common = _ratio_encodable(cjk_chars[:200], "gb2312") if cjk_chars else 0.0
        # Check GB2312 level-1 (high-frequency simplified hanzi: lead byte 0xB0-0xD7)
        l1 = 0
        for ch in cjk_chars[:200]:
            try:
                b = ch.encode("gb2312")
                if len(b) == 2 and 0xB0 <= b[0] <= 0xD7:
                    l1 += 1
            except Exception:
                pass
        l1_ratio = l1 / float(max(1, len(cjk_chars[:200])))
        return (cjk / n) * (62.0 + 18.0 * gb_common + 18.0 * l1_ratio) - bad_pen + (6.0 if "zh_CN" in active_langs else 0.0)
    if enc == "big5":
        # Big5 common Traditional Chinese (lead byte 0xA4-0xC6)
        b5_l1 = 0
        for ch in cjk_chars[:200]:
            try:
                b = ch.encode("big5")
                if len(b) == 2 and 0xA4 <= b[0] <= 0xC6:
                    b5_l1 += 1
            except Exception:
                pass
        b5_ratio = b5_l1 / float(max(1, len(cjk_chars[:200])))
        return (cjk / n) * (60.0 + 36.0 * b5_ratio) - bad_pen + (10.0 if "zh_TW" in active_langs else 0.0)
    if enc == "cp1252":
        sc = (lat / n) * 92.0 - bad_pen + (6.0 if (active_langs & {"en", "de", "fr", "es"}) else 0.0)
        if lat == 0:
            sc -= 40.0
        return sc
    return -bad_pen


def _decode_bytes(raw: bytes) -> str:
    if not raw:
        return ""
    if raw.startswith(b"\xef\xbb\xbf"):
        try:
            return raw.decode("utf-8-sig")
        except Exception:
            pass
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return raw.decode("utf-16")
        except Exception:
            pass
    try:
        return raw.decode("utf-8")
    except Exception:
        pass

    active_langs: set[str] = set()
    try:
        ul = i18n.get_lang()
        sl = i18n.get_study_lang()
        active_langs.update({ul, sl, i18n.ui_lang_to_base_lang(ul), i18n.ui_lang_to_base_lang(sl)})
    except Exception:
        pass

    best_text: str | None = None
    best_score = -1e9
    for enc in ("gb18030", "big5", "shift_jis", "cp949", "cp1251", "cp1256", "cp1252"):
        try:
            txt = raw.decode(enc)
        except Exception:
            continue
        sc = _score_legacy_decode(txt, enc, active_langs)
        if sc > best_score:
            best_score = sc
            best_text = txt
    if best_text is not None:
        return best_text
    for enc in ("latin-1",):
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode("utf-8", errors="replace")


def _norm_header_token(s: str) -> str:
    t = re.sub(r"[\s_\-()（）\[\]【】:：]+", "", str(s or "").strip().lower())
    return t


def _clean_cell(val: str) -> str:
    t = str(val or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    t = re.sub(r"[ \t]+", " ", t)
    return t


def _strip_md_inline(s: str) -> str:
    t = str(s or "").strip()
    t = re.sub(r"!\[[^\]]*\]\(([^)]+)\)", r'<img src="\1">', t)
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
    t = _MD_BOLD_RE.sub(lambda m: m.group(1) or m.group(2) or m.group(3) or "", t)
    t = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"\1", t)
    return t.strip()


def _extract_media_refs(text: str) -> tuple[str, str]:
    """Return (first_audio_filename, first_image_filename) found in text."""
    aud = ""
    img = ""
    m_a = _SOUND_TAG_RE.search(text or "")
    if m_a:
        aud = m_a.group(1).strip()
    m_i = _IMG_TAG_RE.search(text or "")
    if m_i:
        img = m_i.group(1).strip()
    return aud, img


# ---------------------------------------------------------------------------
# Format Sniffing
# ---------------------------------------------------------------------------


def detect_file_format(file_path: str) -> str:
    """Detect deck file format using magic bytes + archive structure + extension."""
    if not file_path or not os.path.isfile(file_path):
        return "unknown"
    ext = os.path.splitext(file_path)[1].lower()
    try:
        with open(file_path, "rb") as f:
            head = f.read(4096)
    except Exception:
        return "unknown"

    if head.startswith(b"%PDF-"):
        return "pdf"

    # ZIP-based containers: .apkg, .colpkg, .xlsx, .docx, .zip
    if head.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")) or zipfile.is_zipfile(file_path):
        try:
            with zipfile.ZipFile(file_path, "r") as zf:
                names = set(zf.namelist())
                low_names = {n.lower() for n in names}
                if any(
                    k in low_names
                    for k in ("collection.anki2", "collection.anki21", "collection.anki21b", "meta")
                ):
                    return "colpkg" if ext == ".colpkg" else "apkg"
                if "xl/workbook.xml" in low_names or any(n.startswith("xl/worksheets/") for n in low_names):
                    return "xlsx"
                if "word/document.xml" in low_names:
                    return "docx"
                return "zip_bundle"
        except Exception:
            pass

    if ext in (".apkg", ".colpkg"):
        return ext.lstrip(".")

    # Text-based formats
    sample = _decode_bytes(head).lstrip()
    if ext == ".json" or (sample.startswith(("[", "{")) and ext not in (".md", ".txt", ".csv", ".tsv")):
        try:
            with open(file_path, "rb") as f:
                json.loads(_decode_bytes(f.read()))
            return "json"
        except Exception:
            pass

    if ext == ".xml" or sample.startswith(("<?xml", "<wordbook")):
        if "<wordbook" in sample.lower() or "<item>" in sample.lower():
            return "xml_youdao"

    if ext in (".md", ".markdown"):
        return "markdown"
    if ext == ".tsv":
        return "tsv"
    if ext == ".csv":
        return "csv"
    if ext == ".txt":
        return "txt"

    # Sniff Markdown vs TSV vs CSV vs TXT from content
    lines = [ln for ln in sample.splitlines() if ln.strip()][:20]
    if any(re.match(r"^\s*\|.*\|\s*$", ln) for ln in lines) and any(
        re.match(r"^\s*\|[\s:\-|]+\|\s*$", ln) for ln in lines
    ):
        return "markdown"
    if any(re.match(r"^\s*#{1,4}\s+\S", ln) for ln in lines):
        return "markdown"
    if lines and sum(1 for ln in lines if "\t" in ln) >= max(1, len(lines) // 2):
        return "tsv"
    if lines and sum(1 for ln in lines if "," in ln) >= max(1, len(lines) // 2):
        return "csv"
    if lines:
        return "txt"
    return "unknown"


def is_native_anki_package(file_path: str) -> bool:
    return detect_file_format(file_path) in ("apkg", "colpkg")


# ---------------------------------------------------------------------------
# Table-to-Entries Mapper (Shared by XLSX, CSV, TSV, DOCX Tables, MD Tables)
# ---------------------------------------------------------------------------


def _rows_to_entries(rows: list[list[str]]) -> list[ConvertedEntry]:
    cleaned_rows: list[list[str]] = []
    for row in rows:
        vals = [_clean_cell(c) for c in row]
        while vals and not vals[-1]:
            vals.pop()
        if any(vals):
            cleaned_rows.append(vals)
    if not cleaned_rows:
        return []

    # Detect header row & column roles
    col_map: dict[str, int] = {}
    start_idx = 0
    first = cleaned_rows[0]
    header_hits = 0
    candidate_map: dict[str, int] = {}
    index_cols: set[int] = set()
    for idx, cell in enumerate(first):
        tok = _norm_header_token(cell)
        if not tok:
            continue
        if tok in _HEADER_INDEX_TOKENS:
            index_cols.add(idx)
            header_hits += 1
        elif tok in _HEADER_WORD_TOKENS and "word" not in candidate_map:
            candidate_map["word"] = idx
            header_hits += 1
        elif tok in _HEADER_MEANING_TOKENS and "meaning" not in candidate_map:
            candidate_map["meaning"] = idx
            header_hits += 1
        elif tok in _HEADER_PHONETIC_TOKENS and "phonetic" not in candidate_map:
            candidate_map["phonetic"] = idx
            header_hits += 1
        elif tok in _HEADER_EX_EN_TOKENS and "example_en" not in candidate_map:
            candidate_map["example_en"] = idx
            header_hits += 1
        elif tok in _HEADER_EX_CN_TOKENS and "example_cn" not in candidate_map:
            candidate_map["example_cn"] = idx
            header_hits += 1
        elif tok in _HEADER_AUDIO_TOKENS and "audio" not in candidate_map:
            candidate_map["audio"] = idx
            header_hits += 1
        elif tok in _HEADER_IMAGE_TOKENS and "image" not in candidate_map:
            candidate_map["image"] = idx
            header_hits += 1
        elif tok in _HEADER_TAG_TOKENS and "tags" not in candidate_map:
            candidate_map["tags"] = idx
            header_hits += 1

    if header_hits >= 2 or (header_hits >= 1 and len(first) <= 2 and ("word" in candidate_map or "meaning" in candidate_map)):
        col_map = candidate_map
        start_idx = 1
    else:
        # Check if col 0 is pure row numbers (1, 2, 3...)
        sample_rows = cleaned_rows[: min(10, len(cleaned_rows))]
        if len(sample_rows) >= 2 and all(len(r) >= 3 and r[0].isdigit() for r in sample_rows):
            index_cols.add(0)

    data_rows = cleaned_rows[start_idx:]
    if not data_rows:
        return []

    # Fallback positional column mapping
    if "word" not in col_map:
        max_cols = max(len(r) for r in data_rows)
        usable_cols = [c for c in range(max_cols) if c not in index_cols]
        if not usable_cols:
            usable_cols = list(range(max_cols))
        if len(usable_cols) == 1:
            # Single-column table -> try line-splitting each cell!
            return _lines_to_entries([r[usable_cols[0]] for r in data_rows if len(r) > usable_cols[0]])
        col_map["word"] = usable_cols[0]
        if len(usable_cols) >= 2:
            # Check if col 1 looks like phonetics (/.../, [...]) and col 2 is meaning
            c1_vals = [r[usable_cols[1]] for r in data_rows[:12] if len(r) > usable_cols[1] and r[usable_cols[1]]]
            is_c1_phon = (
                len(usable_cols) >= 3
                and bool(c1_vals)
                and sum(1 for v in c1_vals if (v.startswith("/") and v.endswith("/")) or (v.startswith("[") and v.endswith("]")))
                >= max(1, len(c1_vals) * 2 // 3)
            )
            if is_c1_phon:
                col_map["phonetic"] = usable_cols[1]
                col_map["meaning"] = usable_cols[2]
                if len(usable_cols) >= 4:
                    col_map["example_en"] = usable_cols[3]
                if len(usable_cols) >= 5:
                    col_map["example_cn"] = usable_cols[4]
            else:
                col_map["meaning"] = usable_cols[1]
                if len(usable_cols) >= 3:
                    c2_vals = [r[usable_cols[2]] for r in data_rows[:12] if len(r) > usable_cols[2] and r[usable_cols[2]]]
                    is_c2_phon = bool(c2_vals) and sum(
                        1 for v in c2_vals if (v.startswith("/") and v.endswith("/")) or (v.startswith("[") and v.endswith("]"))
                    ) >= max(1, len(c2_vals) * 2 // 3)
                    if is_c2_phon:
                        col_map["phonetic"] = usable_cols[2]
                        if len(usable_cols) >= 4:
                            col_map["example_en"] = usable_cols[3]
                        if len(usable_cols) >= 5:
                            col_map["example_cn"] = usable_cols[4]
                    else:
                        col_map["example_en"] = usable_cols[2]
                        if len(usable_cols) >= 4:
                            col_map["example_cn"] = usable_cols[3]

    entries: list[ConvertedEntry] = []
    seen_words: set[tuple[str, str]] = set()
    for r in data_rows:
        def _get(role: str) -> str:
            ci = col_map.get(role)
            if ci is None or ci >= len(r):
                return ""
            return r[ci]

        word = _get("word")
        meaning = _get("meaning")
        phonetic = _get("phonetic")
        ex_en = _get("example_en")
        ex_cn = _get("example_cn")
        audio = _get("audio")
        image = _get("image")
        tags = _get("tags")

        # Extract inline [sound:...] / <img src=...> if present inside any field
        for cell in r:
            a_ref, i_ref = _extract_media_refs(cell)
            if a_ref and not audio:
                audio = a_ref
            if i_ref and not image:
                image = i_ref

        if audio and not audio.lower().startswith("[sound:"):
            if os.path.splitext(audio)[1].lower() in AUDIO_EXTS:
                audio = f"[sound:{os.path.basename(audio)}]"
        if image and not image.lower().startswith("<img"):
            if os.path.splitext(image)[1].lower() in IMAGE_EXTS:
                image = f'<img src="{html.escape(os.path.basename(image), quote=True)}">'

        word_clean = _SOUND_TAG_RE.sub("", word).strip()
        if not word_clean:
            continue
        # Extract inline phonetic embedded in word or meaning
        if not phonetic:
            pm = _INLINE_PHONETIC_RE.search(word_clean)
            if pm:
                phonetic = pm.group(1).strip()
                word_clean = (word_clean[: pm.start()] + " " + word_clean[pm.end() :]).strip()
        if not word_clean:
            continue
        dedup_k = (word_clean.lower(), meaning.lower())
        if dedup_k in seen_words:
            continue
        seen_words.add(dedup_k)
        entries.append(
            ConvertedEntry(
                word=word_clean,
                meaning=meaning,
                phonetic=phonetic,
                example_en=ex_en,
                example_cn=ex_cn,
                audio=audio,
                image=image,
                tags=tags,
            )
        )
    return entries


# ---------------------------------------------------------------------------
# Free-Text / Wordlist Line Parser (TXT, Quizlet, MoMo, Eudic, DOCX/PDF lines)
# ---------------------------------------------------------------------------

_LINE_SPLIT_RES: tuple[re.Pattern[str], ...] = (
    re.compile(r"\t+"),
    re.compile(r"\s+\|\s+"),
    re.compile(r"\s+[—–\-]{1,2}\s+"),
    re.compile(r"\s*[:：]\s+"),
    re.compile(r"\s*：\s*"),
    re.compile(r"\s*;\s+"),
    re.compile(r"\s{2,}"),
)

_LATIN_THEN_CJK_RE = re.compile(
    r"^([A-Za-zÀ-ÿА-яЁё][A-Za-zÀ-ÿА-яЁё0-9'\-.,\s]{0,60}?)\s+"
    r"((?:/[^/\n]{1,36}/|\[[^\[\]\n]{1,36}\])\s+)?"
    r"((?:[a-z]{1,4}\.\s*)?[\u3040-\u30FF\u3400-\u9FFF\uAC00-\uD7AF].+)$"
)


def _split_single_line(raw_line: str) -> ConvertedEntry | None:
    line = _clean_cell(raw_line)
    if not line or line.startswith(("#", "//", "<!--")):
        return None
    line = _LEAD_NUM_RE.sub("", line).strip()
    if not line:
        return None

    aud, img = _extract_media_refs(line)
    line_no_aud = _SOUND_TAG_RE.sub("", line).strip()
    if not line_no_aud:
        return None

    # 1. Explicit delimiter splits (Tab, |, " - ", ": ", "：", "  ")
    for pat in _LINE_SPLIT_RES:
        parts = [p.strip() for p in pat.split(line_no_aud) if p.strip()]
        if len(parts) >= 2:
            w = parts[0]
            phon = ""
            rest = parts[1:]
            if len(rest) >= 2 and (
                (rest[0].startswith("/") and rest[0].endswith("/"))
                or (rest[0].startswith("[") and rest[0].endswith("]"))
            ):
                phon = rest[0]
                rest = rest[1:]
            m = rest[0] if rest else ""
            ex_en = rest[1] if len(rest) >= 2 else ""
            ex_cn = rest[2] if len(rest) >= 3 else ""
            if not phon:
                pm = _INLINE_PHONETIC_RE.search(w)
                if pm:
                    phon = pm.group(1).strip()
                    w = (w[: pm.start()] + " " + w[pm.end() :]).strip()
            if w:
                return ConvertedEntry(
                    word=w,
                    meaning=m,
                    phonetic=phon,
                    example_en=ex_en,
                    example_cn=ex_cn,
                    audio=f"[sound:{aud}]" if aud else "",
                    image=f'<img src="{html.escape(img, quote=True)}">' if img else "",
                )

    # 2. Latin/Cyrillic word followed by optional /phonetic/ + CJK meaning (common in PDFs & Eudic/MoMo exports!)
    mc = _LATIN_THEN_CJK_RE.match(line_no_aud)
    if mc:
        w = mc.group(1).strip()
        phon = (mc.group(2) or "").strip()
        m = mc.group(3).strip()
        if w and m:
            return ConvertedEntry(
                word=w,
                meaning=m,
                phonetic=phon,
                audio=f"[sound:{aud}]" if aud else "",
                image=f'<img src="{html.escape(img, quote=True)}">' if img else "",
            )

    # 3. Single bare word (like MoMo/Eudic word-only list -> valid! Enricher can backfill meaning & audio!)
    if 1 <= len(line_no_aud) <= 60 and len(line_no_aud.split()) <= 5:
        if re.search(r"[A-Za-zÀ-ÿА-яЁё\u3040-\u30FF\u3400-\u9FFF\uAC00-\uD7AF\u0600-\u06FF]", line_no_aud):
            return ConvertedEntry(
                word=line_no_aud,
                meaning="",
                audio=f"[sound:{aud}]" if aud else "",
                image=f'<img src="{html.escape(img, quote=True)}">' if img else "",
            )
    return None


def _lines_to_entries(lines: list[str]) -> list[ConvertedEntry]:
    out: list[ConvertedEntry] = []
    seen: set[tuple[str, str]] = set()
    for ln in lines:
        ent = _split_single_line(ln)
        if ent is None or not ent.word:
            continue
        k = (ent.word.lower(), ent.meaning.lower())
        if k in seen:
            continue
        seen.add(k)
        out.append(ent)
    return out


# ---------------------------------------------------------------------------
# Format-Specific Parsers (Zero External Dependencies)
# ---------------------------------------------------------------------------


def _parse_csv_tsv(text: str, force_tab: bool = False) -> list[ConvertedEntry]:
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#separator:")]
    if not lines:
        return []
    sample = "\n".join(lines[:30])
    delim = "\t" if force_tab else ","
    if not force_tab:
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters="\t,;|")
            delim = dialect.delimiter
        except Exception:
            if sum(1 for ln in lines[:10] if "\t" in ln) >= max(1, min(len(lines), 10) // 2):
                delim = "\t"
            elif sum(1 for ln in lines[:10] if ";" in ln) > sum(1 for ln in lines[:10] if "," in ln):
                delim = ";"
    reader = csv.reader(io.StringIO("\n".join(lines)), delimiter=delim)
    rows = [list(r) for r in reader if any(c.strip() for c in r)]
    if not rows:
        return []
    # If every row has only 1 column, fall back to flexible line parser
    if max(len(r) for r in rows) <= 1:
        return _lines_to_entries([r[0] for r in rows if r])
    return _rows_to_entries(rows)


def _col_letters_to_idx(ref: str) -> int:
    col = 0
    for ch in ref:
        if ch.isalpha():
            col = col * 26 + (ord(ch.upper()) - ord("A") + 1)
        else:
            break
    return max(0, col - 1)


def _parse_xlsx(file_path: str) -> list[ConvertedEntry]:
    """Pure-Python OOXML .xlsx parser supporting sharedStrings, inlineStr, and sparse cell coords."""
    with zipfile.ZipFile(file_path, "r") as zf:
        names = zf.namelist()
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in names:
            ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in ss_root.iter():
                if si.tag.endswith("}si") or si.tag == "si":
                    parts: list[str] = []
                    for t_el in si.iter():
                        if t_el.tag.endswith("}t") or t_el.tag == "t":
                            if t_el.text:
                                parts.append(t_el.text)
                    shared_strings.append("".join(parts))

        sheet_files = sorted(
            [n for n in names if re.match(r"^xl/worksheets/sheet\d+\.xml$", n, re.I)],
            key=lambda n: int(re.search(r"(\d+)", os.path.basename(n)).group(1)),  # type: ignore[union-attr]
        )
        all_rows: list[list[str]] = []
        for sf in sheet_files:
            root = ET.fromstring(zf.read(sf))
            sheet_rows: list[list[str]] = []
            for row_el in root.iter():
                if not (row_el.tag.endswith("}row") or row_el.tag == "row"):
                    continue
                row_vals: dict[int, str] = {}
                cur_col = 0
                for c_el in row_el:
                    if not (c_el.tag.endswith("}c") or c_el.tag == "c"):
                        continue
                    ref = c_el.attrib.get("r", "")
                    col_idx = _col_letters_to_idx(ref) if ref else cur_col
                    cur_col = col_idx + 1
                    c_type = c_el.attrib.get("t", "")
                    val_txt = ""
                    if c_type == "s":
                        v_el = next((ch for ch in c_el if ch.tag.endswith("}v") or ch.tag == "v"), None)
                        if v_el is not None and v_el.text is not None:
                            try:
                                val_txt = shared_strings[int(v_el.text.strip())]
                            except Exception:
                                val_txt = v_el.text
                    elif c_type == "inlineStr":
                        parts_i = [
                            t_el.text
                            for t_el in c_el.iter()
                            if (t_el.tag.endswith("}t") or t_el.tag == "t") and t_el.text
                        ]
                        val_txt = "".join(parts_i)
                    else:
                        v_el = next((ch for ch in c_el if ch.tag.endswith("}v") or ch.tag == "v"), None)
                        if v_el is not None and v_el.text is not None:
                            val_txt = v_el.text
                    if val_txt.strip():
                        row_vals[col_idx] = val_txt.strip()
                if row_vals:
                    max_c = max(row_vals.keys())
                    sheet_rows.append([row_vals.get(i, "") for i in range(max_c + 1)])
            if sheet_rows:
                all_rows.extend(sheet_rows)
                break  # Primary non-empty sheet
    return _rows_to_entries(all_rows)


def _parse_docx(file_path: str) -> list[ConvertedEntry]:
    """Pure-Python OOXML .docx parser extracting both tables and paragraph lists."""
    with zipfile.ZipFile(file_path, "r") as zf:
        if "word/document.xml" not in zf.namelist():
            return []
        root = ET.fromstring(zf.read("word/document.xml"))

    table_rows: list[list[str]] = []
    for tbl in root.iter():
        if not (tbl.tag.endswith("}tbl") or tbl.tag == "tbl"):
            continue
        for tr in tbl:
            if not (tr.tag.endswith("}tr") or tr.tag == "tr"):
                continue
            cells: list[str] = []
            for tc in tr:
                if not (tc.tag.endswith("}tc") or tc.tag == "tc"):
                    continue
                t_parts = [
                    el.text
                    for el in tc.iter()
                    if (el.tag.endswith("}t") or el.tag == "t") and el.text
                ]
                cells.append("".join(t_parts).strip())
            if any(cells):
                table_rows.append(cells)

    entries_out: list[ConvertedEntry] = []
    seen_words: set[str] = set()
    if table_rows and max(len(r) for r in table_rows) >= 2:
        for e in _rows_to_entries(table_rows):
            k = e.word.strip().lower()
            if k and k not in seen_words:
                seen_words.add(k)
                entries_out.append(e)

    # Extract top-level paragraphs (direct children of w:body so we don't duplicate table cells)
    body = None
    for el in root.iter():
        if el.tag.endswith("}body") or el.tag == "body":
            body = el
            break
    para_nodes = [
        ch for ch in (body if body is not None else root)
        if ch.tag.endswith("}p") or ch.tag == "p"
    ]
    paras: list[str] = []
    for p_el in para_nodes:
        parts: list[str] = []
        for ch in p_el.iter():
            if ch.tag.endswith("}tab") or ch.tag == "tab":
                parts.append("\t")
            elif (ch.tag.endswith("}t") or ch.tag == "t") and ch.text:
                parts.append(ch.text)
        line = "".join(parts).strip()
        if line:
            paras.append(line)
    for e in _lines_to_entries(paras):
        k = e.word.strip().lower()
        if k and k not in seen_words:
            seen_words.add(k)
            entries_out.append(e)
    return entries_out


def _parse_markdown(text: str) -> list[ConvertedEntry]:
    """Parse Markdown tables (| A | B |), bullet lists (- **word**: meaning), and heading blocks."""
    lines = text.splitlines()
    table_rows: list[list[str]] = []
    non_table_lines: list[str] = []
    saw_gfm_sep = False
    for idx_ln, ln in enumerate(lines):
        s = ln.strip()
        if s.startswith("|") and s.endswith("|") and s.count("|") >= 3:
            if re.match(r"^\|[\s:\-|]+\|$", s):
                saw_gfm_sep = True
                continue
            cells = [_strip_md_inline(c) for c in s.strip("|").split("|")]
            if any(cells):
                table_rows.append(cells)
        else:
            non_table_lines.append(ln)

    merged: list[ConvertedEntry] = []
    seen_words: set[str] = set()
    if len(table_rows) >= 1 and max(len(r) for r in table_rows) >= 2:
        t_ents = _rows_to_entries(table_rows)
        # If GFM table had a header separator and row 0 wasn't recognized as a known header token, drop row 0
        if saw_gfm_sep and len(table_rows) >= 2 and len(t_ents) == len(table_rows):
            t_ents = t_ents[1:]
        for e in t_ents:
            k = e.word.strip().lower()
            if k and k not in seen_words:
                seen_words.add(k)
                merged.append(e)

    # Bullet / line items outside tables
    bullet_lines: list[str] = []
    for ln in non_table_lines:
        s = ln.strip()
        if not s or s.startswith("#") or re.match(r"^[-*_]{3,}$", s):
            continue
        bullet_lines.append(_strip_md_inline(s))
    line_entries = _lines_to_entries(bullet_lines)

    if merged:
        for e in line_entries:
            k = e.word.strip().lower()
            if k and k not in seen_words:
                seen_words.add(k)
                merged.append(e)
        return merged

    # Heading + body blocks (## Word \n meaning)
    heading_entries: list[ConvertedEntry] = []
    cur_h = ""
    cur_body: list[str] = []
    for ln in non_table_lines:
        m_h = re.match(r"^\s*#{1,4}\s+(.+)$", ln)
        if m_h:
            if cur_h and cur_body:
                heading_entries.append(
                    ConvertedEntry(word=_strip_md_inline(cur_h), meaning=_strip_md_inline(" ".join(cur_body)))
                )
            cur_h = m_h.group(1).strip()
            cur_body = []
        elif cur_h and ln.strip() and not ln.strip().startswith("---"):
            cur_body.append(ln.strip())
    if cur_h and cur_body:
        heading_entries.append(
            ConvertedEntry(word=_strip_md_inline(cur_h), meaning=_strip_md_inline(" ".join(cur_body)))
        )

    return line_entries if len(line_entries) >= len(heading_entries) else heading_entries


def _parse_json_entries(text: str) -> list[ConvertedEntry]:
    data = json.loads(text)
    if isinstance(data, dict):
        # Unwrap common wrapper keys like {"items": [...]}, {"cards": [...]}, {"words": [...]}
        for wk in ("items", "cards", "words", "entries", "data", "terms", "vocab"):
            if isinstance(data.get(wk), list):
                data = data[wk]
                break
        else:
            # Flat {word: meaning} dictionary
            rows = [[str(k), str(v)] for k, v in data.items() if str(k).strip()]
            return _rows_to_entries(rows)

    if not isinstance(data, list):
        return []
    if not data:
        return []
    if all(isinstance(x, (list, tuple)) for x in data[:10]):
        rows = [[str(c or "") for c in row] for row in data if isinstance(row, (list, tuple))]
        return _rows_to_entries(rows)
    if all(isinstance(x, str) for x in data[:10]):
        return _lines_to_entries([str(x) for x in data])

    entries: list[ConvertedEntry] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        low = {_norm_header_token(k): v for k, v in item.items()}

        def _pick(tokens: frozenset[str]) -> str:
            for tk in tokens:
                if tk in low and low[tk] is not None:
                    v = low[tk]
                    if isinstance(v, list):
                        return "; ".join(str(x) for x in v if x)
                    return str(v).strip()
            return ""

        w = _pick(_HEADER_WORD_TOKENS)
        m = _pick(_HEADER_MEANING_TOKENS)
        if not w:
            vals = [str(v).strip() for v in item.values() if isinstance(v, (str, int, float)) and str(v).strip()]
            if vals:
                w = vals[0]
                if not m and len(vals) >= 2:
                    m = vals[1]
        if not w:
            continue
        entries.append(
            ConvertedEntry(
                word=w,
                meaning=m,
                phonetic=_pick(_HEADER_PHONETIC_TOKENS),
                example_en=_pick(_HEADER_EX_EN_TOKENS),
                example_cn=_pick(_HEADER_EX_CN_TOKENS),
                audio=_pick(_HEADER_AUDIO_TOKENS),
                image=_pick(_HEADER_IMAGE_TOKENS),
                tags=_pick(_HEADER_TAG_TOKENS),
            )
        )
    return entries


def _parse_youdao_xml(text: str) -> list[ConvertedEntry]:
    root = ET.fromstring(text.strip())
    entries: list[ConvertedEntry] = []
    for item in root.iter():
        if not (item.tag.endswith("}item") or item.tag == "item"):
            continue
        w = ""
        m = ""
        phon = ""
        tags = ""
        for ch in item:
            t = ch.tag.split("}")[-1].lower()
            val = (ch.text or "").strip()
            if t == "word":
                w = val
            elif t in ("trans", "meaning", "definition"):
                m = val.replace("\n", " ; ")
            elif t == "phonetic":
                phon = val
            elif t == "tags":
                tags = val
        if w:
            entries.append(ConvertedEntry(word=w, meaning=m, phonetic=phon, tags=tags))
    return entries


def _unescape_pdf_literal(raw: bytes) -> str:
    out = bytearray()
    i = 0
    n = len(raw)
    while i < n:
        b = raw[i]
        if b == 92 and i + 1 < n:  # backslash
            nxt = raw[i + 1]
            esc_map = {110: 10, 114: 13, 116: 9, 98: 8, 102: 12, 40: 40, 41: 41, 92: 92}
            if nxt in esc_map:
                out.append(esc_map[nxt])
                i += 2
                continue
            if 48 <= nxt <= 55:
                oct_digits = raw[i + 1 : i + 4]
                m_oct = re.match(rb"[0-7]{1,3}", oct_digits)
                if m_oct:
                    out.append(int(m_oct.group(0), 8) & 0xFF)
                    i += 1 + len(m_oct.group(0))
                    continue
        out.append(b)
        i += 1
    if out.startswith(b"\xfe\xff"):
        return bytes(out).decode("utf-16-be", errors="ignore")
    return bytes(out).decode("utf-8", errors="ignore") or bytes(out).decode("latin-1", errors="ignore")


def _extract_pdf_text_builtin(raw_pdf: bytes) -> str:
    """Lightweight pure-Python PDF text extractor for uncompressed & FlateDecode text streams."""
    chunks: list[str] = []
    # Find all stream ... endstream blocks
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", raw_pdf, re.S):
        stream_data = m.group(1)
        decoded = stream_data
        try:
            decoded = zlib.decompress(stream_data)
        except Exception:
            pass
        if b"BT" not in decoded or b"ET" not in decoded:
            continue
        for bt in re.finditer(rb"BT(.*?)ET", decoded, re.S):
            blk = bt.group(1)
            line_parts: list[str] = []
            for tok in re.finditer(
                rb"\(((?:\\.|[^\\)])*)\)\s*(?:Tj|')|\[(.*?)\]\s*TJ|<([0-9A-Fa-f\s]+)>\s*Tj|(T\*|\bTd\b|\bTD\b|\bTm\b)",
                blk,
                re.S,
            ):
                if tok.group(1) is not None:
                    line_parts.append(_unescape_pdf_literal(tok.group(1)))
                elif tok.group(2) is not None:
                    for sub in re.finditer(rb"\(((?:\\.|[^\\)])*)\)|<([0-9A-Fa-f\s]+)>", tok.group(2), re.S):
                        if sub.group(1) is not None:
                            line_parts.append(_unescape_pdf_literal(sub.group(1)))
                        elif sub.group(2) is not None:
                            hx = re.sub(rb"\s+", b"", sub.group(2))
                            if len(hx) % 2 == 0:
                                hb = bytes.fromhex(hx.decode("ascii"))
                                if hb.startswith(b"\xfe\xff") or len(hb) % 2 == 0 and b"\x00" in hb:
                                    line_parts.append(hb.decode("utf-16-be", errors="ignore"))
                                else:
                                    line_parts.append(hb.decode("latin-1", errors="ignore"))
                elif tok.group(3) is not None:
                    hx = re.sub(rb"\s+", b"", tok.group(3))
                    if len(hx) % 2 == 0:
                        hb = bytes.fromhex(hx.decode("ascii"))
                        line_parts.append(hb.decode("utf-16-be" if b"\x00" in hb else "latin-1", errors="ignore"))
                elif tok.group(4) is not None:
                    if line_parts and not line_parts[-1].endswith("\n"):
                        line_parts.append("\n")
            if line_parts:
                chunks.append("".join(line_parts))
    return "\n".join(chunks)


def _parse_pdf(file_path: str) -> tuple[list[ConvertedEntry], bool]:
    """Parse PDF text into wordlist entries. Returns (entries, extracted_any_text)."""
    extracted = ""
    # Prefer installed PDF libraries if present (pymupdf / pypdf / pdfplumber)
    try:
        import fitz  # type: ignore[import-not-found]

        with fitz.open(file_path) as doc:
            extracted = "\n".join(page.get_text("text") for page in doc)
    except Exception:
        pass
    if not extracted.strip():
        try:
            import pypdf  # type: ignore[import-not-found]

            reader = pypdf.PdfReader(file_path)
            extracted = "\n".join((p.extract_text() or "") for p in reader.pages)
        except Exception:
            pass
    if not extracted.strip():
        with open(file_path, "rb") as f:
            extracted = _extract_pdf_text_builtin(f.read())

    lines = [ln.strip() for ln in extracted.splitlines() if ln.strip()]
    if not lines:
        return [], False
    return _lines_to_entries(lines), True


# ---------------------------------------------------------------------------
# Unified Parse & Auto-Convert Entry
# ---------------------------------------------------------------------------


def parse_deck_file(file_path: str) -> ConversionResult:
    """Auto-detect any supported deck file format and parse it into structured ConvertedEntry items."""
    stem = os.path.splitext(os.path.basename(file_path))[0].strip() or "Imported Deck"
    fmt = detect_file_format(file_path)
    fmt_lbl = FORMAT_LABELS.get(fmt, fmt.upper())

    if fmt == "unknown":
        return ConversionResult(
            source_path=file_path,
            detected_format="unknown",
            format_label=fmt_lbl,
            deck_name=stem,
            entries=[],
            media_files={},
            error_key="conv_err_unsupported",
        )

    if fmt in ("apkg", "colpkg"):
        return ConversionResult(
            source_path=file_path,
            detected_format=fmt,
            format_label=fmt_lbl,
            deck_name=stem,
            entries=[],
            media_files={},
        )

    media_files: dict[str, str] = {}
    temp_dir = ""
    entries: list[ConvertedEntry] = []

    try:
        if fmt == "zip_bundle":
            temp_dir = tempfile.mkdtemp(prefix="sq_zip_conv_")
            with zipfile.ZipFile(file_path, "r") as zf:
                for info in zf.infolist():
                    if info.is_dir():
                        continue
                    bn = os.path.basename(info.filename)
                    if not bn or bn.startswith(".") or "__MACOSX" in info.filename:
                        continue
                    dst = os.path.join(temp_dir, bn)
                    # Extraction flattens subdirectories. Do not silently replace an earlier file.
                    if os.path.exists(dst):
                        with zf.open(info, "r") as src_f, open(dst, "rb") as old:
                            while True:
                                block = src_f.read(65536)
                                if block != old.read(65536):
                                    raise MediaConflict()
                                if not block:
                                    break
                        continue
                    with zf.open(info, "r") as src_f, open(dst, "xb") as dst_f:
                        shutil.copyfileobj(src_f, dst_f)
            # Collect bundled media files + find primary deck file inside ZIP
            candidates: list[str] = []
            for fn in sorted(os.listdir(temp_dir)):
                fp = os.path.join(temp_dir, fn)
                ext_i = os.path.splitext(fn)[1].lower()
                if ext_i in AUDIO_EXTS or ext_i in IMAGE_EXTS:
                    media_files[fn] = fp
                elif ext_i in (".xlsx", ".csv", ".tsv", ".txt", ".md", ".markdown", ".docx", ".pdf", ".json", ".xml"):
                    candidates.append(fp)
            if not candidates:
                res = ConversionResult(
                    source_path=file_path,
                    detected_format=fmt,
                    format_label=fmt_lbl,
                    deck_name=stem,
                    entries=[],
                    media_files={},
                    temp_dir=temp_dir,
                    error_key="conv_err_no_entries",
                )
                return res
            sub_res = parse_deck_file(candidates[0])
            entries = sub_res.entries
            if sub_res.media_files:
                media_files.update(sub_res.media_files)
            fmt_lbl = f"ZIP ({sub_res.format_label})"
            if not entries:
                return ConversionResult(
                    source_path=file_path,
                    detected_format=fmt,
                    format_label=fmt_lbl,
                    deck_name=stem,
                    entries=[],
                    media_files=media_files,
                    temp_dir=temp_dir,
                    error_key=sub_res.error_key or "conv_err_no_entries",
                    error_detail=sub_res.error_detail,
                )
        elif fmt == "xlsx":
            entries = _parse_xlsx(file_path)
        elif fmt == "docx":
            entries = _parse_docx(file_path)
        elif fmt == "pdf":
            entries, had_text = _parse_pdf(file_path)
            if not entries:
                return ConversionResult(
                    source_path=file_path,
                    detected_format=fmt,
                    format_label=fmt_lbl,
                    deck_name=stem,
                    entries=[],
                    media_files={},
                    error_key="conv_err_pdf_scanned" if not had_text else "conv_err_no_entries",
                )
        else:
            with open(file_path, "rb") as f:
                raw_text = _decode_bytes(f.read())
            if fmt == "json":
                entries = _parse_json_entries(raw_text)
            elif fmt == "xml_youdao":
                entries = _parse_youdao_xml(raw_text)
            elif fmt == "markdown":
                entries = _parse_markdown(raw_text)
            elif fmt == "tsv":
                entries = _parse_csv_tsv(raw_text, force_tab=True)
            elif fmt == "csv":
                entries = _parse_csv_tsv(raw_text, force_tab=False)
            else:
                entries = _lines_to_entries(raw_text.splitlines())

        # Discover sibling media files referenced by [sound:...] or <img src=...>
        src_dir = os.path.dirname(os.path.abspath(file_path))
        for ent in entries:
            for ref in (ent.audio, ent.image):
                a_ref, i_ref = _extract_media_refs(ref)
                for fn in (a_ref, i_ref):
                    if (fn and fn not in media_files and os.path.basename(fn) == fn
                            and ":" not in fn and fn not in (".", "..")):
                        cand = os.path.join(src_dir, fn)
                        if os.path.isfile(cand):
                            media_files[fn] = cand

    except Exception as exc:
        if temp_dir and os.path.isdir(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)
        return ConversionResult(
            source_path=file_path,
            detected_format=fmt,
            format_label=fmt_lbl,
            deck_name=stem,
            entries=[],
            media_files={},
            error_key="conv_bundle_conflict" if isinstance(exc, MediaConflict) else "conv_err_parse_failed",
            error_detail="" if isinstance(exc, MediaConflict) else str(exc),
        )

    if not entries:
        if temp_dir and os.path.isdir(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)
        return ConversionResult(
            source_path=file_path,
            detected_format=fmt,
            format_label=fmt_lbl,
            deck_name=stem,
            entries=[],
            media_files={},
            error_key="conv_err_no_entries",
        )

    return ConversionResult(
        source_path=file_path,
        detected_format=fmt,
        format_label=fmt_lbl,
        deck_name=stem,
        entries=entries,
        media_files=media_files,
        temp_dir=temp_dir,
    )


# ---------------------------------------------------------------------------
# Direct Importer (into active Anki Collection) & .apkg / .csv Exporters
# ---------------------------------------------------------------------------

_CONVERTER_MODEL_NAME = "Antiempty Desk Vocab"
_CONVERTER_FIELDS = ("Word", "Phonetic", "MeaningCN", "ExampleEn", "ExampleCN", "Audio")
_CONVERTER_QFMT = '<div class="word">{{Word}}</div>{{#Phonetic}}<div class="phonetic">{{Phonetic}}</div>{{/Phonetic}}{{Audio}}'
_CONVERTER_AFMT = (
    '<div class="back-header"><div class="word">{{Word}}</div>'
    '{{#Phonetic}}<div class="phonetic">{{Phonetic}}</div>{{/Phonetic}}</div>'
    '<div class="section">{{MeaningCN}}</div>'
    '{{#ExampleEn}}<div class="ex-en">{{ExampleEn}}</div>{{/ExampleEn}}'
    '{{#ExampleCN}}<div class="ex-cn">{{ExampleCN}}</div>{{/ExampleCN}}'
    '{{Audio}}'
)
_CONVERTER_CSS = (
    ".card { font-family: 'Segoe UI Variable', 'Segoe UI', 'Microsoft YaHei UI', sans-serif; "
    "font-size: 16px; text-align: center; color: #1e293b; background: transparent; }\n"
    ".word { font-size: 30px; font-weight: 700; margin-bottom: 6px; }\n"
    ".phonetic { font-size: 14px; color: #64748b; margin-bottom: 10px; }\n"
    ".section { font-size: 18px; margin: 10px 0; line-height: 1.55; }\n"
    ".ex-en { font-size: 14px; color: #334155; margin-top: 8px; }\n"
    ".ex-cn { font-size: 13px; color: #64748b; margin-top: 3px; }\n"
)


def _ensure_converter_model(col: Any) -> dict[str, Any]:
    m = col.models.by_name(_CONVERTER_MODEL_NAME)
    if m is not None:
        return m
    m = col.models.new(_CONVERTER_MODEL_NAME)
    for fn in _CONVERTER_FIELDS:
        col.models.add_field(m, col.models.new_field(fn))
    t = col.models.new_template("Card 1")
    t["qfmt"] = _CONVERTER_QFMT
    t["afmt"] = _CONVERTER_AFMT
    col.models.add_template(m, t)
    m["css"] = _CONVERTER_CSS
    col.models.add(m)
    return m


def _apply_swap(entry: ConvertedEntry, swap_sides: bool) -> ConvertedEntry:
    if not swap_sides or not entry.meaning:
        return entry
    return ConvertedEntry(
        word=entry.meaning,
        meaning=entry.word,
        phonetic=entry.phonetic,
        example_en=entry.example_en,
        example_cn=entry.example_cn,
        audio=entry.audio,
        image=entry.image,
        tags=entry.tags,
    )


class MediaConflict(OSError):
    """Importing would bind a note to other media with the same name."""


def _same_media(first, second):
    if os.path.getsize(first) != os.path.getsize(second):
        return False
    with open(first, "rb") as left, open(second, "rb") as right:
        while True:
            chunk = left.read(65536)
            if chunk != right.read(65536):
                return False
            if not chunk:
                return True


def _repeated_rows(entries, swap_sides):
    """Count extra occurrences in this file. Preserve case and all import rows."""
    seen = set()
    repeats = 0
    for entry in entries:
        word = entry.meaning if swap_sides and entry.meaning else entry.word
        key = unicodedata.normalize("NFC", word.strip())
        if not key:
            continue
        if key in seen:
            repeats += 1
        else:
            seen.add(key)
    return repeats


def _copy_import_media(directory, files):
    """Publish each complete file before creating notes. Keep existing media."""
    if not directory or not os.path.isdir(directory):
        raise OSError("missing media directory")
    pending = []
    for name, source in files.items():
        target = os.path.join(directory, os.path.basename(name))
        if not source or not os.path.isfile(source) or not os.path.getsize(source):
            raise OSError("missing import media")
        if os.path.exists(target):
            if not os.path.isfile(target) or not _same_media(source, target):
                raise MediaConflict()
            continue
        pending.append((source, target))
    for source, target in pending:
        with tempfile.NamedTemporaryFile(dir=directory, delete=False, suffix=".tmp") as tmp:
            staging = tmp.name
        try:
            shutil.copy2(source, staging)
            if not _same_media(source, staging):
                raise OSError("incomplete import media")
            # Windows rename refuses an existing destination, even if a second
            # importer created it after the initial check.
            if os.name == "nt":
                os.rename(staging, target)
            else:
                os.link(staging, target)
        finally:
            try:
                os.unlink(staging)
            except FileNotFoundError:
                pass


def import_converted_entries_to_col(
    col: Any,
    entries: list[ConvertedEntry],
    deck_name: str,
    media_files: dict[str, str] | None = None,
    swap_sides: bool = False,
) -> tuple[int, int, int]:
    """Import ConvertedEntry list directly into Anki collection. Returns (deck_id, added, skipped)."""
    if col is None or not entries:
        return 0, 0, 0
    clean_deck = str(deck_name or "Imported Deck").strip() or "Imported Deck"
    if media_files:
        _copy_import_media(col.media.dir(), media_files)
    did = int(col.decks.id(clean_deck))
    model = _ensure_converter_model(col)
    model["did"] = did
    col.models.save(model)

    added = 0
    skipped = 0
    for raw_ent in entries:
        ent = _apply_swap(raw_ent, swap_sides)
        if not ent.word.strip():
            skipped += 1
            continue
        note = col.new_note(model)
        note["Word"] = ent.word.strip()
        note["Phonetic"] = ent.phonetic.strip()
        meaning_val = ent.meaning.strip()
        if ent.image and ent.image not in meaning_val:
            meaning_val = f"{meaning_val}<br>{ent.image}" if meaning_val else ent.image
        note["MeaningCN"] = meaning_val
        note["ExampleEn"] = ent.example_en.strip()
        note["ExampleCN"] = ent.example_cn.strip()
        note["Audio"] = ent.audio.strip()
        if ent.tags:
            for tg in re.split(r"[\s,;，；]+", ent.tags.strip()):
                if tg:
                    note.add_tag(tg)
        col.add_note(note, did)
        added += 1

    return did, added, skipped


@contextmanager
def _export_target(out_path):
    """Publish only after the encoder and the file have both closed successfully."""
    target = os.path.abspath(out_path)
    with tempfile.NamedTemporaryFile(dir=os.path.dirname(target), suffix=".tmp", delete=False) as tmp:
        staging = tmp.name
    try:
        yield staging
        os.replace(staging, target)
    finally:
        try:
            os.unlink(staging)
        except FileNotFoundError:
            pass


def export_entries_to_csv(
    entries: list[ConvertedEntry],
    out_path: str,
    swap_sides: bool = False,
) -> int:
    """Export ConvertedEntry items to a clean UTF-8 BOM CSV file."""
    count = 0
    with _export_target(out_path) as staging, open(staging, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["Word", "Meaning", "Phonetic", "Example", "ExampleTranslation", "Audio", "Tags"])
        for raw_ent in entries:
            ent = _apply_swap(raw_ent, swap_sides)
            if not ent.word.strip():
                continue
            m_val = ent.meaning.strip()
            if ent.image and ent.image not in m_val:
                m_val = f"{m_val} {ent.image}".strip()
            writer.writerow([ent.word.strip(), m_val, ent.phonetic.strip(), ent.example_en.strip(), ent.example_cn.strip(), ent.audio.strip(), ent.tags.strip()])
            count += 1
    return count


def export_entries_to_apkg(
    entries: list[ConvertedEntry],
    out_path: str,
    deck_name: str,
    media_files: dict[str, str] | None = None,
    swap_sides: bool = False,
) -> int:
    """Generate a 100% standard Anki .apkg archive in pure Python (sqlite3 + zipfile, zero external deps)."""
    clean_deck = str(deck_name or "Converted Deck").strip() or "Converted Deck"
    now_sec = int(time.time())
    now_ms = int(time.time() * 1000)
    did = now_ms + 101
    mid = now_ms + 202

    flds_meta = [
        {
            "name": fn,
            "ord": idx,
            "sticky": False,
            "rtl": False,
            "font": "Arial",
            "size": 20,
            "media": [],
        }
        for idx, fn in enumerate(_CONVERTER_FIELDS)
    ]
    models_json = {
        str(mid): {
            "id": mid,
            "name": _CONVERTER_MODEL_NAME,
            "type": 0,
            "mod": now_sec,
            "usn": -1,
            "sortf": 0,
            "did": did,
            "tmpls": [
                {
                    "name": "Card 1",
                    "ord": 0,
                    "qfmt": _CONVERTER_QFMT,
                    "afmt": _CONVERTER_AFMT,
                    "bqfmt": "",
                    "bafmt": "",
                    "did": None,
                    "bfont": "",
                    "bsize": 0,
                }
            ],
            "flds": flds_meta,
            "css": _CONVERTER_CSS,
            "latexPre": "",
            "latexPost": "",
            "latexsvg": False,
            "req": [[0, "all", [0]]],
        }
    }
    decks_json = {
        "1": {
            "id": 1,
            "mod": now_sec,
            "name": "Default",
            "usn": 0,
            "lrnToday": [0, 0],
            "revToday": [0, 0],
            "newToday": [0, 0],
            "timeToday": [0, 0],
            "collapsed": False,
            "desc": "",
            "dyn": 0,
            "conf": 1,
            "extendNew": 0,
            "extendRev": 0,
        },
        str(did): {
            "id": did,
            "mod": now_sec,
            "name": clean_deck,
            "usn": -1,
            "lrnToday": [0, 0],
            "revToday": [0, 0],
            "newToday": [0, 0],
            "timeToday": [0, 0],
            "collapsed": False,
            "desc": "",
            "dyn": 0,
            "conf": 1,
            "extendNew": 0,
            "extendRev": 0,
        },
    }
    dconf_json = {
        "1": {
            "id": 1,
            "mod": 0,
            "name": "Default",
            "usn": 0,
            "maxTaken": 60,
            "autoplay": True,
            "timer": 0,
            "replayq": True,
            "new": {"bury": False, "delays": [1, 10], "initialFactor": 2500, "ints": [1, 4, 0], "order": 1, "perDay": 20},
            "rev": {"bury": False, "ease4": 1.3, "ivlFct": 1, "maxIvl": 36500, "perDay": 200, "hardFactor": 1.2},
            "lapse": {"delays": [10], "leechAction": 1, "leechFails": 8, "minInt": 1, "mult": 0},
        }
    }
    conf_json = {
        "nextPos": 1,
        "estTimes": True,
        "activeDecks": [did],
        "sortType": "noteFld",
        "timeLim": 0,
        "sortBackwards": False,
        "addToCur": True,
        "curDeck": did,
        "newBury": True,
        "newSpread": 0,
        "dueCounts": True,
        "curModel": mid,
        "collapseTime": 1200,
    }

    tmp_dir = tempfile.mkdtemp(prefix="sq_apkg_build_")
    db_path = os.path.join(tmp_dir, "collection.anki2")
    written = 0
    con = None
    try:
        con = sqlite3.connect(db_path)
        cur = con.cursor()
        cur.executescript(
            """
            CREATE TABLE col (
                id integer primary key, crt integer not null, mod integer not null, scm integer not null,
                ver integer not null, dty integer not null, usn integer not null, ls integer not null,
                conf text not null, models text not null, decks text not null, dconf text not null, tags text not null
            );
            CREATE TABLE notes (
                id integer primary key, guid text not null, mid integer not null, mod integer not null,
                usn integer not null, tags text not null, flds text not null, sfld integer not null,
                csum integer not null, flags integer not null, data text not null
            );
            CREATE TABLE cards (
                id integer primary key, nid integer not null, did integer not null, ord integer not null,
                mod integer not null, usn integer not null, type integer not null, queue integer not null,
                due integer not null, ivl integer not null, factor integer not null, reps integer not null,
                lapses integer not null, left integer not null, odue integer not null, odid integer not null,
                flags integer not null, data text not null
            );
            CREATE TABLE revlog (
                id integer primary key, cid integer not null, usn integer not null, ease integer not null,
                ivl integer not null, lastIvl integer not null, factor integer not null, time integer not null,
                type integer not null
            );
            CREATE TABLE graves (usn integer not null, oid integer not null, type integer not null);
            """
        )
        cur.execute(
            "INSERT INTO col VALUES (1, ?, ?, ?, 11, 0, 0, 0, ?, ?, ?, ?, '{}')",
            (
                now_sec,
                now_ms,
                now_ms,
                json.dumps(conf_json, ensure_ascii=False),
                json.dumps(models_json, ensure_ascii=False),
                json.dumps(decks_json, ensure_ascii=False),
                json.dumps(dconf_json, ensure_ascii=False),
            ),
        )

        import hashlib

        for idx, raw_ent in enumerate(entries):
            ent = _apply_swap(raw_ent, swap_sides)
            w = ent.word.strip()
            if not w:
                continue
            nid = now_ms + 1000 + idx * 2
            cid = nid + 1
            guid = hashlib.sha1(f"{did}:{idx}:{w}".encode("utf-8")).hexdigest()[:10]
            m_val = ent.meaning.strip()
            if ent.image and ent.image not in m_val:
                m_val = f"{m_val}<br>{ent.image}" if m_val else ent.image
            flds = "\x1f".join(
                [w, ent.phonetic.strip(), m_val, ent.example_en.strip(), ent.example_cn.strip(), ent.audio.strip()]
            )
            csum = int(hashlib.sha1(w.encode("utf-8")).hexdigest()[:8], 16)
            tags_str = ""
            if ent.tags:
                tlist = [t for t in re.split(r"[\s,;，；]+", ent.tags.strip()) if t]
                if tlist:
                    tags_str = " " + " ".join(tlist) + " "
            cur.execute(
                "INSERT INTO notes VALUES (?, ?, ?, ?, -1, ?, ?, ?, ?, 0, '')",
                (nid, guid, mid, now_sec, tags_str, flds, w, csum),
            )
            cur.execute(
                "INSERT INTO cards VALUES (?, ?, ?, 0, ?, -1, 0, 0, ?, 0, 0, 0, 0, 0, 0, 0, 0, '')",
                (cid, nid, did, now_sec, idx + 1),
            )
            written += 1

        con.commit()
        con.close()
        con = None

        media_map: dict[str, str] = {}
        media_items: list[tuple[str, str]] = []
        if media_files:
            m_idx = 0
            for bn, src_p in media_files.items():
                if not src_p or not os.path.isfile(src_p) or not os.path.getsize(src_p):
                    raise OSError("missing export media")
                media_map[str(m_idx)] = os.path.basename(bn)
                media_items.append((str(m_idx), src_p))
                m_idx += 1

        with _export_target(out_path) as staging, zipfile.ZipFile(
                staging, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.write(db_path, "collection.anki2")
            zf.writestr("media", json.dumps(media_map, ensure_ascii=False))
            for arc_idx, src_p in media_items:
                zf.write(src_p, arc_idx)
    finally:
        if con is not None:
            con.close()
        shutil.rmtree(tmp_dir, ignore_errors=True)
    return written


# ---------------------------------------------------------------------------
# PyQt6 Deck Format Converter Dialog
# ---------------------------------------------------------------------------


def build_deck_converter_dialog(
    parent: Any = None,
    mw_ref: Any = None,
    initial_path: str = "",
    on_imported_cb: Callable[[set[int] | None], None] | None = None,
) -> QDialog:
    """Interactive universal deck format converter & preview dialog."""
    eff_parent = parent if isinstance(parent, QWidget) else (mw_ref if isinstance(mw_ref, QWidget) else None)
    dlg = QDialog(eff_parent)
    dlg.setWindowTitle(i18n.tr("conv_dlg_title"))
    scr = dlg.screen() if hasattr(dlg, "screen") else None
    ag = scr.availableGeometry() if scr is not None else None
    avail_w = int(ag.width()) if ag is not None else 1280
    avail_h = int(ag.height()) if ag is not None else 800
    dlg.setMinimumSize(min(600, max(480, avail_w - 80)), min(480, max(400, avail_h - 90)))
    dlg.resize(min(700, max(540, avail_w - 60)), min(575, max(460, avail_h - 70)))
    if i18n.is_rtl():
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app_theme.apply_dialog_theme(dlg)

    state: dict[str, Any] = {"result": None}

    root = QVBoxLayout(dlg)
    root.setContentsMargins(20, 18, 20, 16)
    root.setSpacing(12)

    title_lbl = QLabel(i18n.tr("conv_dlg_title"), dlg)
    title_lbl.setObjectName("sqDlgTitle")
    sub_lbl = QLabel(i18n.tr("conv_dlg_sub"), dlg)
    sub_lbl.setObjectName("sqDlgSub")
    sub_lbl.setWordWrap(True)
    root.addWidget(title_lbl)
    root.addWidget(sub_lbl)

    # Top picker + options card
    top_card = QFrame(dlg)
    top_card.setObjectName("sqCard")
    tc_lay = QVBoxLayout(top_card)
    tc_lay.setContentsMargins(14, 12, 14, 12)
    tc_lay.setSpacing(10)

    file_row = QHBoxLayout()
    file_row.setSpacing(8)
    path_edit = QLineEdit(dlg)
    path_edit.setReadOnly(True)
    path_edit.setPlaceholderText(i18n.tr("conv_path_ph"))
    pick_btn = QPushButton(app_theme.qt_text(i18n.tr("conv_btn_pick")), top_card)
    pick_btn.setObjectName("sqSoftBtn")
    file_row.addWidget(path_edit, 1)
    file_row.addWidget(pick_btn)
    tc_lay.addLayout(file_row)

    meta_row = QHBoxLayout()
    meta_row.setSpacing(10)
    deck_lbl = QLabel(i18n.tr("conv_deck_lbl"), top_card)
    deck_edit = QLineEdit(top_card)
    deck_edit.setPlaceholderText(i18n.tr("conv_deck_ph"))
    meta_row.addWidget(deck_lbl)
    meta_row.addWidget(deck_edit, 1)
    tc_lay.addLayout(meta_row)

    swap_cb = app_theme.make_wrap_checkbox(i18n.tr("conv_swap_cb"), top_card)
    tc_lay.addWidget(swap_cb)

    status_lbl = QLabel(i18n.tr("conv_status_idle"), top_card)
    status_lbl.setObjectName("sqDlgSub")
    status_lbl.setWordWrap(True)
    tc_lay.addWidget(status_lbl)
    root.addWidget(top_card)

    # Live preview table
    preview_tbl = QTableWidget(0, 4, dlg)
    preview_tbl.setHorizontalHeaderLabels(
        [
            i18n.tr("conv_col_word"),
            i18n.tr("conv_col_meaning"),
            i18n.tr("conv_col_phon"),
            i18n.tr("conv_col_ex"),
        ]
    )
    preview_tbl.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    preview_tbl.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    preview_tbl.setShowGrid(False)
    vh = preview_tbl.verticalHeader()
    if vh is not None:
        vh.setVisible(False)
        vh.setDefaultSectionSize(30)
    preview_tbl.setAlternatingRowColors(True)
    hh = preview_tbl.horizontalHeader()
    if hh is not None:
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
    root.addWidget(preview_tbl, 1)

    # Action buttons
    btn_row = QHBoxLayout()
    btn_row.setSpacing(8)
    export_csv_btn = QPushButton(app_theme.qt_text(i18n.tr("conv_btn_export_csv")), dlg)
    export_csv_btn.setObjectName("sqGhostBtn")
    export_csv_btn.setEnabled(False)
    export_apkg_btn = QPushButton(app_theme.qt_text(i18n.tr("conv_btn_export_apkg")), dlg)
    export_apkg_btn.setObjectName("sqSoftBtn")
    export_apkg_btn.setEnabled(False)
    import_now_btn = QPushButton(app_theme.qt_text(i18n.tr("conv_btn_import_now")), dlg)
    import_now_btn.setObjectName("sqPrimaryBtn")
    import_now_btn.setEnabled(False)
    close_btn = QPushButton(app_theme.qt_text(i18n.tr("common_close")), dlg)
    close_btn.setObjectName("sqGhostBtn")
    btn_row.addWidget(export_csv_btn)
    btn_row.addWidget(export_apkg_btn)
    btn_row.addStretch(1)
    btn_row.addWidget(close_btn)
    btn_row.addWidget(import_now_btn)
    root.addLayout(btn_row)

    def _clear_prev_result() -> None:
        old = state.get("result")
        if isinstance(old, ConversionResult):
            old.cleanup()
        state["result"] = None
        state.pop("preview_collection", None)
        state.pop("media_conflict", None)

    def _refresh_preview() -> None:
        res: ConversionResult | None = state.get("result")
        preview_tbl.setRowCount(0)
        if res is None or not res.entries:
            export_csv_btn.setEnabled(False)
            export_apkg_btn.setEnabled(False)
            import_now_btn.setEnabled(False)
            return
        swap = swap_cb.isChecked()
        repeated = _repeated_rows(res.entries, swap)
        status = i18n.tr("conv_status_ready", fmt=res.format_label, n=len(res.entries), m=len(res.media_files))
        if repeated:
            status += "\n" + i18n.tr("conv_repeated_rows", n=repeated)
        current = getattr(mw_ref, "col", None)
        stale = current is not state.get("preview_collection")
        if stale:
            status = i18n.tr("conv_collection_changed")
        elif state.get("media_conflict"):
            status = i18n.tr("conv_media_conflict")
        level = "err" if stale or state.get("media_conflict") else "ok"
        status_lbl.setStyleSheet(f"color: {app_theme.status_color(level)}; font-weight: 600;")
        status_lbl.setText(status)
        shown = res.entries[:40]
        preview_tbl.setRowCount(len(shown))
        for r_i, raw_e in enumerate(shown):
            e = _apply_swap(raw_e, swap)
            preview_tbl.setItem(r_i, 0, QTableWidgetItem(e.word))
            preview_tbl.setItem(r_i, 1, QTableWidgetItem(e.meaning))
            preview_tbl.setItem(r_i, 2, QTableWidgetItem(e.phonetic))
            ex_txt = e.example_en + (f" · {e.example_cn}" if e.example_cn else "")
            preview_tbl.setItem(r_i, 3, QTableWidgetItem(ex_txt))
        export_csv_btn.setEnabled(True)
        export_apkg_btn.setEnabled(True)
        import_now_btn.setEnabled(current is not None and not stale)

    def _load_file(fp: str) -> None:
        if not fp or not os.path.isfile(fp):
            return
        _clear_prev_result()
        path_edit.setText(fp)
        res = parse_deck_file(fp)
        if res.detected_format in ("apkg", "colpkg"):
            status_lbl.setStyleSheet(f"color: {app_theme.status_color('ok')}; font-weight: 600;")
            status_lbl.setText(i18n.tr("conv_already_apkg", fmt=res.format_label))
            _refresh_preview()
            return
        if res.error_key or not res.entries:
            status_lbl.setStyleSheet(f"color: {app_theme.status_color('err')}; font-weight: 600;")
            msg = i18n.tr(res.error_key or "conv_err_no_entries")
            if res.error_detail:
                msg = f"{msg} ({res.error_detail})"
            status_lbl.setText(msg)
            res.cleanup()
            _refresh_preview()
            return
        state["result"] = res
        state["preview_collection"] = getattr(mw_ref, "col", None)
        deck_edit.setText(res.deck_name)
        _refresh_preview()

    def _on_pick() -> None:
        flt = i18n.tr("conv_file_filter")
        fp, _ = QFileDialog.getOpenFileName(dlg, i18n.tr("conv_btn_pick"), "", flt)
        if fp:
            _load_file(fp)

    def _on_import_now() -> None:
        res: ConversionResult | None = state.get("result")
        cur_col = getattr(mw_ref, "col", None)
        if res is None or not res.entries:
            return
        if cur_col is None or cur_col is not state.get("preview_collection"):
            message = i18n.tr("conv_collection_changed")
            status_lbl.setStyleSheet(f"color: {app_theme.status_color('err')}; font-weight: 600;")
            status_lbl.setText(message)
            import_now_btn.setEnabled(False)
            app_theme.show_toast(message, period=5500, kind="warn", parent=dlg)
            return
        pre_nids: set[int] | None = None
        try:
            pre_nids = {int(r[0]) for r in cur_col.db.all("SELECT id FROM notes")}
        except Exception:
            pre_nids = None
        dname = deck_edit.text().strip() or res.deck_name
        try:
            _did, added, _skipped = import_converted_entries_to_col(
                cur_col,
                res.entries,
                dname,
                media_files=res.media_files,
                swap_sides=swap_cb.isChecked(),
            )
        except MediaConflict:
            state["media_conflict"] = True
            status_lbl.setStyleSheet(f"color: {app_theme.status_color('err')}; font-weight: 600;")
            status_lbl.setText(i18n.tr("conv_media_conflict"))
            return
        except OSError:
            app_theme.show_toast(i18n.tr("conv_import_io_error"), period=5500,
                                 kind="warn", parent=mw_ref or dlg)
            return
        app_theme.show_toast(
            i18n.tr("conv_import_ok", fmt=res.format_label, n=added, deck=dname),
            period=3400,
            kind="success",
            parent=mw_ref or dlg,
        )
        if callable(on_imported_cb):
            try:
                on_imported_cb(pre_nids)
            except Exception:
                pass
        dlg.accept()

    def _on_export_apkg() -> None:
        res: ConversionResult | None = state.get("result")
        if res is None or not res.entries:
            return
        dname = deck_edit.text().strip() or res.deck_name
        default_out = os.path.join(os.path.dirname(res.source_path), f"{dname}.apkg")
        out_p, _ = QFileDialog.getSaveFileName(dlg, i18n.tr("conv_btn_export_apkg"), default_out, "Anki Deck (*.apkg)")
        if not out_p:
            return
        if not out_p.lower().endswith(".apkg"):
            out_p += ".apkg"
        try:
            n = export_entries_to_apkg(res.entries, out_p, dname, media_files=res.media_files, swap_sides=swap_cb.isChecked())
        except (OSError, sqlite3.Error, csv.Error, UnicodeError, zipfile.LargeZipFile):
            app_theme.show_toast(i18n.tr("conv_export_failed"), period=5500, kind="warn", parent=dlg)
            return
        app_theme.show_toast(i18n.tr("conv_export_ok", n=n, path=os.path.basename(out_p)), period=3000, kind="success", parent=dlg)

    def _on_export_csv() -> None:
        res: ConversionResult | None = state.get("result")
        if res is None or not res.entries:
            return
        dname = deck_edit.text().strip() or res.deck_name
        default_out = os.path.join(os.path.dirname(res.source_path), f"{dname}.csv")
        out_p, _ = QFileDialog.getSaveFileName(dlg, i18n.tr("conv_btn_export_csv"), default_out, "CSV (*.csv)")
        if not out_p:
            return
        if not out_p.lower().endswith(".csv"):
            out_p += ".csv"
        try:
            n = export_entries_to_csv(res.entries, out_p, swap_sides=swap_cb.isChecked())
        except (OSError, sqlite3.Error, csv.Error, UnicodeError, zipfile.LargeZipFile):
            app_theme.show_toast(i18n.tr("conv_export_failed"), period=5500, kind="warn", parent=dlg)
            return
        app_theme.show_toast(i18n.tr("conv_export_ok", n=n, path=os.path.basename(out_p)), period=3000, kind="success", parent=dlg)

    qconnect(pick_btn.clicked, _on_pick)
    qconnect(swap_cb.toggled, lambda _c=False: _refresh_preview())
    qconnect(import_now_btn.clicked, _on_import_now)
    qconnect(export_apkg_btn.clicked, _on_export_apkg)
    qconnect(export_csv_btn.clicked, _on_export_csv)
    qconnect(close_btn.clicked, dlg.reject)
    qconnect(dlg.finished, lambda _r=0: _clear_prev_result())

    if initial_path and os.path.isfile(initial_path):
        _load_file(initial_path)

    dlg._sq_refs = {  # type: ignore[attr-defined]
        "path_edit": path_edit,
        "deck_edit": deck_edit,
        "swap_cb": swap_cb,
        "status_lbl": status_lbl,
        "preview_tbl": preview_tbl,
        "import_now_btn": import_now_btn,
        "export_apkg_btn": export_apkg_btn,
        "export_csv_btn": export_csv_btn,
        "load_file": _load_file,
        "state": state,
    }
    return dlg
