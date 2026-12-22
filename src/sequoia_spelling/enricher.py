"""Smart background card enrichment: language-safe missing-field backfill & human-first pronunciation."""

from __future__ import annotations

import hashlib
import html
import json
import os
import queue
import re
import threading
import time
import urllib.parse
import urllib.request
from typing import Any, Callable

if __package__:
    from . import desk_log as diag
    from . import app_theme, data_store, deck_health, deck_registry, i18n, languages, quick_add, tts_player
else:
    import desk_log as diag
    import app_theme
    import data_store
    import deck_registry
    import deck_health
    import i18n
    import languages
    import quick_add
    import tts_player

_SOUND_RE = re.compile(r"\[sound:([^\]]+)\]", re.IGNORECASE)
_STYLE_SCRIPT_RE = re.compile(r"<(?:style|script)\b[^>]*>.*?</(?:style|script)>", re.I | re.S)
_TAG_RE = re.compile(r"<[^>]+>")

MAX_IMPORT_ENRICH_BATCH = 200
_BATCH_PACE_SEC = 0.12

# Strict per-language Wikimedia Commons / Lingua Libre native human audio filename filters (all 9 languages)
_WIKI_AUDIO_PATTERNS: dict[str, re.Pattern[str]] = {
    "en": re.compile(r"^(?:File:)?(?:En-us-|En-uk-|En-au-|En-ca-|LL-Q1860\s*\(eng\)-).+\.(?:ogg|mp3|wav)$", re.I),
    "es": re.compile(r"^(?:File:)?(?:Es-|LL-Q1321\s*\(spa\)-).+\.(?:ogg|mp3|wav)$", re.I),
    "fr": re.compile(r"^(?:File:)?(?:Fr-|LL-Q150\s*\(fra\)-).+\.(?:ogg|mp3|wav)$", re.I),
    "de": re.compile(r"^(?:File:)?(?:De-|LL-Q188\s*\(deu\)-).+\.(?:ogg|mp3|wav)$", re.I),
    "ru": re.compile(r"^(?:File:)?(?:Ru-|LL-Q7737\s*\(rus\)-).+\.(?:ogg|mp3|wav)$", re.I),
    "zh": re.compile(r"^(?:File:)?(?:Zh-|LL-Q9192\s*\(cmn\)-|LL-Q7850\s*\(zho\)-).+\.(?:ogg|mp3|wav)$", re.I),
    "ja": re.compile(r"^(?:File:)?(?:Ja-|LL-Q5287\s*\(jpn\)-).+\.(?:ogg|mp3|wav)$", re.I),
    "ko": re.compile(r"^(?:File:)?(?:Ko-|LL-Q9176\s*\(kor\)-).+\.(?:ogg|mp3|wav)$", re.I),
    "ar": re.compile(r"^(?:File:)?(?:Ar-|LL-Q13955\s*\(ara\)-).+\.(?:ogg|mp3|wav)$", re.I),
}

_TATOEBA_ISO3: dict[str, str] = {
    "en": "eng",
    "es": "spa",
    "fr": "fra",
    "de": "deu",
    "ru": "rus",
    "zh": "cmn",
    "ja": "jpn",
    "ko": "kor",
    "ar": "ara",
    "zh_CN": "cmn",
    "zh_TW": "cmn",
    "en_US": "eng",
    "de_DE": "deu",
    "fr_FR": "fra",
    "ru_RU": "rus",
    "ja_JP": "jpn",
    "ko_KR": "kor",
    "es_ES": "spa",
    "ar_SA": "ara",
}

_MIXED_NOTEBOOK_HINTS = (
    "生词本",
    "生詞本",
    "default",
    "系统默认",
    "系統預設",
    "默认",
    "預設",
    "vocab",
    "notebook",
    "inbox",
)


def _strip_plain(raw: str) -> str:
    txt = _STYLE_SCRIPT_RE.sub(" ", str(raw or ""))
    txt = _SOUND_RE.sub("", txt)
    txt = _TAG_RE.sub(" ", txt)
    txt = html.unescape(txt)
    return re.sub(r"\s+", " ", txt).strip()


def detect_audio_format(data: bytes) -> str:
    """Validate audio binary bytes and return extension ('.mp3'/'.ogg'/'.wav'/'.flac'/'.m4a'/'.webm'/'.aac') or ''."""
    if not data or len(data) <= 300:
        return ""
    head = data[:16]
    # Reject HTML/XML/JSON error pages explicitly
    head_l = head.lstrip().lower()
    if head_l.startswith((b"<html", b"<!doctype", b"<?xml", b"{", b"[")):
        return ""
    if head[:3] == b"ID3" or (head[0] == 0xFF and (head[1] & 0xE0) == 0xE0):
        return ".mp3"
    if head[:4] == b"OggS":
        return ".ogg"
    if head[:4] == b"RIFF" and len(head) >= 12 and head[8:12] == b"WAVE":
        return ".wav"
    if head[:4] == b"fLaC":
        return ".flac"
    if len(head) >= 8 and head[4:8] == b"ftyp":
        return ".m4a"
    if head[:4] == b"\x1a\x45\xdf\xa3":
        return ".webm"
    if head[:4] == b"ADIF":
        return ".aac"
    return ""


def is_valid_audio_file(path: str) -> bool:
    """Return True if local media file exists and starts with a valid audio header."""
    return tts_player.is_valid_local_audio(path)


def _http_get_json(url: str, timeout: float = 2.8) -> Any:
    if tts_player._is_host_cooling_down(url):
        return None
    try:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "AntiemptyDesk/1.0 (https://github.com/Nonnametester/Antiempty-Desk)",
                "Accept": "application/json",
            },
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        tts_player._mark_host_failed(url)
        return None


def _http_get_audio(url: str, timeout: float = 4.0) -> tuple[bytes, str]:
    if not url:
        return b"", ""
    try:
        hk = tts_player._host_key(url)
        ua = (
            "AntiemptyDesk/1.0 (https://github.com/Nonnametester/Antiempty-Desk)"
            if ("wikimedia.org" in hk or "wiktionary.org" in hk)
            else "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AntiemptyDesk/1.0"
        )
        req = urllib.request.Request(url, headers={"User-Agent": ua})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            ct = str(resp.headers.get("Content-Type") or "").lower()
            if ct and ("text/" in ct or "html" in ct or "json" in ct):
                return b"", ""
            declared = resp.headers.get("Content-Length")
            data = resp.read(8 * 1024 * 1024 + 1)
            if len(data) > 8 * 1024 * 1024:
                return b"", ""
    except Exception:
        tts_player._mark_host_failed(url)
        return b"", ""
    ext = detect_audio_format(data)
    if ext and tts_player.valid_download(data, ext, declared):
        tts_player._HOST_COOLDOWN_UNTIL.pop(hk, None)
        return data, ext
    return b"", ""


def _is_headword_for_human_audio(clean: str) -> bool:
    """Human dictionary studio audio applies to single words / short 2-word headwords."""
    if not clean or len(clean) > 32:
        return False
    tokens = clean.split()
    return 1 <= len(tokens) <= 2


_AMATEUR_AUDIO_MARKERS = (
    "wikimedia.org",
    "wiktionary.org",
    "/ll-q",
    "lingua_libre",
    "lingualibre",
)
_CAMBRIDGE_MP3_RE = re.compile(r"(/media/english/(?:us|uk)_pron/[^\"'\s<>]+\.mp3)", re.I)
_DUDEN_MP3_RE = re.compile(r"(https://cdn\.duden\.de/_media_/audio/[^\"'\s<>]+\.mp3)", re.I)
_DWDS_MP3_RE = re.compile(r"(https://www\.dwds\.de/audio/[^\"'\s<>]+\.mp3)", re.I)


def _is_amateur_audio_url(url: str) -> bool:
    """Reject crowd-sourced volunteer/bedroom recordings (Wikimedia Commons / Lingua Libre)."""
    low = str(url or "").strip().lower()
    return any(tok in low for tok in _AMATEUR_AUDIO_MARKERS)


def _http_get_text(url: str, timeout: float = 3.2) -> str:
    if tts_player._is_host_cooling_down(url):
        return ""
    try:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
                "Accept-Language": "en-US,en;q=0.9",
            },
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read(262144).decode("utf-8", errors="ignore")
    except Exception:
        tts_player._mark_host_failed(url)
        return ""


def _fetch_cambridge_en_audio_urls(word: str, timeout: float = 3.0) -> list[str]:
    """Fetch studio-recorded US/UK pronunciation MP3s from Cambridge Dictionary."""
    slug = re.sub(r"[^a-z0-9\-]+", "-", word.strip().lower()).strip("-")
    if not slug:
        return []
    html_txt = _http_get_text(f"https://dictionary.cambridge.org/dictionary/english/{urllib.parse.quote(slug)}", timeout=timeout)
    if not html_txt:
        return []
    us_urls: list[str] = []
    uk_urls: list[str] = []
    for rel in _CAMBRIDGE_MP3_RE.findall(html_txt):
        full = f"https://dictionary.cambridge.org{rel}"
        low = rel.lower()
        if "/us_pron/" in low:
            if full not in us_urls:
                us_urls.append(full)
        elif "/uk_pron/" in low:
            if full not in uk_urls:
                uk_urls.append(full)
    return (us_urls + uk_urls)[:3]


def _fetch_duden_de_audio_urls(word: str, timeout: float = 3.0) -> list[str]:
    """Fetch studio-recorded German pronunciation MP3s from Duden."""
    clean = word.strip()
    if not clean or " " in clean:
        return []
    # Duden uses ae/oe/ue/ss in URL slugs
    def _duden_slug(tok: str) -> str:
        s = (
            tok.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
            .replace("Ä", "Ae").replace("Ö", "Oe").replace("Ü", "Ue")
            .replace("ß", "ss")
        )
        return re.sub(r"[^A-Za-z0-9_]+", "_", s).strip("_")

    cands = [_duden_slug(clean)]
    cap = _duden_slug(clean[:1].upper() + clean[1:])
    if cap and cap not in cands:
        cands.append(cap)
    for slug in cands:
        if not slug:
            continue
        html_txt = _http_get_text(f"https://www.duden.de/rechtschreibung/{urllib.parse.quote(slug)}", timeout=timeout)
        if not html_txt:
            continue
        hits: list[str] = []
        for u in _DUDEN_MP3_RE.findall(html_txt):
            if u not in hits:
                hits.append(u)
        if hits:
            return hits[:2]
    return []


def _fetch_dwds_de_audio_urls(word: str, timeout: float = 3.0) -> list[str]:
    """Fetch studio-recorded German pronunciation MP3s from DWDS (BBAW)."""
    clean = word.strip()
    if not clean or " " in clean:
        return []
    html_txt = _http_get_text(f"https://www.dwds.de/wb/{urllib.parse.quote(clean)}", timeout=timeout)
    if not html_txt:
        return []
    hits: list[str] = []
    for u in _DWDS_MP3_RE.findall(html_txt):
        if u not in hits:
            hits.append(u)
    return hits[:2]


def fetch_studio_human_audio_urls(word: str, lang: str = "en", timeout: float = 3.0) -> list[str]:
    """Fetch authoritative studio-recorded dictionary human pronunciation MP3s (Cambridge EN / Duden & DWDS DE)."""
    clean = word.strip()
    eff_lang = lang if lang in languages.SUPPORTED_LANGS else "en"
    if not _is_headword_for_human_audio(clean):
        return []
    if eff_lang == "en":
        urls = _fetch_cambridge_en_audio_urls(clean, timeout=timeout)
        # Always include Youdao Studio Dictionary US/UK voice as fast reliable studio fallback for EN headwords
        q = urllib.parse.quote(clean)
        for yd_u in (
            f"https://dict.youdao.com/dictvoice?audio={q}&type=2",
            f"https://dict.youdao.com/dictvoice?audio={q}&type=1",
        ):
            if yd_u not in urls:
                urls.append(yd_u)
        return urls
    if eff_lang == "de":
        urls = _fetch_duden_de_audio_urls(clean, timeout=timeout)
        if not urls:
            urls = _fetch_dwds_de_audio_urls(clean, timeout=timeout)
        return urls
    return []


def fetch_wikimedia_human_audio_urls(word: str, lang: str = "en", timeout: float = 2.6) -> list[str]:
    """Query Wiktionary / Wikimedia Commons for strict language-matched native human recordings."""
    clean = word.strip()
    eff_lang = lang if lang in languages.SUPPORTED_LANGS else "en"
    if not _is_headword_for_human_audio(clean):
        return []
    pat = _WIKI_AUDIO_PATTERNS.get(eff_lang)
    if pat is None:
        return []

    # Try English Wiktionary (covers all 5 languages well), plus native Wiktionary for non-EN
    wiki_hosts = ["en.wiktionary.org"]
    if eff_lang != "en":
        wiki_hosts.insert(0, f"{eff_lang}.wiktionary.org")

    matched_titles: list[str] = []
    for host in wiki_hosts:
        api_u = (
            f"https://{host}/w/api.php?action=query&titles={urllib.parse.quote(clean)}"
            "&prop=images&imlimit=30&format=json"
        )
        data = _http_get_json(api_u, timeout=timeout)
        if not isinstance(data, dict):
            continue
        pages = ((data.get("query") or {}).get("pages")) or {}
        if not isinstance(pages, dict):
            continue
        for p_obj in pages.values():
            if not isinstance(p_obj, dict):
                continue
            for img in p_obj.get("images") or []:
                t = str(img.get("title") or "").strip()
                if t and pat.match(t) and t not in matched_titles:
                    matched_titles.append(t)
        if matched_titles:
            break

    if not matched_titles:
        return []

    # Prioritize US/standard recordings and MP3 over OGG when both exist
    def _rank(title: str) -> tuple[int, int, str]:
        tl = title.lower()
        pref_reg = 0 if ("en-us-" in tl or "ll-q" in tl) else 1
        pref_ext = 0 if tl.endswith(".mp3") else (1 if tl.endswith(".ogg") else 2)
        return (pref_reg, pref_ext, tl)

    matched_titles.sort(key=_rank)
    pick_titles = matched_titles[:3]
    info_u = (
        "https://commons.wikimedia.org/w/api.php?action=query"
        f"&titles={urllib.parse.quote('|'.join(pick_titles))}"
        "&prop=imageinfo&iiprop=url&format=json"
    )
    info_data = _http_get_json(info_u, timeout=timeout)
    if not isinstance(info_data, dict):
        return []
    urls: list[str] = []
    pages = ((info_data.get("query") or {}).get("pages")) or {}
    for p_obj in pages.values() if isinstance(pages, dict) else ():
        if not isinstance(p_obj, dict):
            continue
        ii = p_obj.get("imageinfo") or []
        if ii and isinstance(ii[0], dict):
            u = str(ii[0].get("url") or "").strip()
            if u.startswith("https://") and u not in urls:
                urls.append(u)
    return urls


def _safe_media_stem(word: str, lang: str = "en") -> str:
    slug = re.sub(r"[^\w\-]+", "_", word.strip().lower()).strip("_") or "word"
    if len(slug) > 48 or slug != word.strip().lower():
        import hashlib

        slug = f"{slug[:32]}_{hashlib.sha1(word.strip().lower().encode('utf-8')).hexdigest()[:8]}"
    prefix = "us" if lang == "en" else lang
    return f"{prefix}_{slug}"


def _alternate_audio(stem, ext):
    # Next to an unreadable third-party file, use a stable, separate repair name.
    key = hashlib.sha256(stem.encode("utf8")).hexdigest()[:12]
    return f"{stem}_repair_{key}{ext}"


def _cached_audio_tag(media_dir, stem):
    if not media_dir:
        return ""
    for ext_chk in (".mp3", ".ogg", ".wav", ".opus", ".flac", ".m4a", ".webm", ".aac"):
        cand_path = os.path.join(media_dir, stem + ext_chk)
        if not os.path.lexists(cand_path):
            continue
        if is_valid_audio_file(cand_path):
            return f"[sound:{stem}{ext_chk}]"
        alternate = _alternate_audio(stem, ext_chk)
        if is_valid_audio_file(os.path.join(media_dir, alternate)):
            return f"[sound:{alternate}]"
    return ""


def download_best_audio(
    word: str,
    media_dir: str,
    lang: str = "en",
    human_urls: list[str] | None = None,
    timeout_sec: float = 4.0,
) -> tuple[str, str]:
    """Download best pronunciation into media_dir: Tier 1 Real Human Native -> Tier 2 Natural TTS.

    Returns (audio_tag '[sound:...]', source_tier 'existing'|'human'|'tts'|'').
    """
    clean = word.strip()
    eff_lang = lang if lang in languages.SUPPORTED_LANGS else "en"
    if not clean or not media_dir or not os.path.isdir(media_dir):
        return "", ""

    stem = _safe_media_stem(clean, eff_lang)
    with tts_player._download_lock(os.path.join(media_dir, stem)):
        try:
            return _download_word(clean, media_dir, eff_lang, stem, human_urls, timeout_sec)
        except OSError:
            # A local decoder or temp-file failure must not penalize the host.
            return "", ""


def _download_word(clean, media_dir, eff_lang, stem, human_urls, timeout_sec):
    cached = _cached_audio_tag(media_dir, stem)
    if cached:
        return cached, "existing"

    # Tier 1: Authoritative Studio Human Recordings (Cambridge EN / Duden & DWDS DE / Studio Dictionary CDN)
    # Explicitly exclude amateur volunteer Wikimedia Commons / Lingua Libre home recordings.
    tier1_urls: list[str] = []
    for u in human_urls or ():
        u_s = str(u or "").strip()
        if u_s.startswith("//"):
            u_s = "https:" + u_s
        if u_s.startswith(("https://", "http://")) and not _is_amateur_audio_url(u_s) and u_s not in tier1_urls:
            tier1_urls.append(u_s)

    write_failed = False

    def publish(data, ext, tier):
        nonlocal write_failed
        fname = stem + ext
        if os.path.lexists(os.path.join(media_dir, fname)):
            fname = _alternate_audio(stem, ext)
        try:
            tts_player._store_audio(os.path.join(media_dir, fname), data, exclusive=True)
            return f"[sound:{fname}]", tier
        except FileExistsError:
            write_failed = True
            tag = _cached_audio_tag(media_dir, stem)
            return (tag, "existing") if tag else ("", "")
        except OSError:
            write_failed = True
            # Another network request cannot fix a local media write failure.
            return "", ""

    def _try_download_human(urls_in: list[str]) -> tuple[str, str]:
        for u in urls_in:
            if _is_amateur_audio_url(u) or tts_player._is_host_cooling_down(u):
                continue
            data, ext = _http_get_audio(u, timeout=min(timeout_sec, 3.2))
            if data and ext:
                return publish(data, ext, "human")
        return "", ""

    if _is_headword_for_human_audio(clean):
        studio_urls = [
            u
            for u in fetch_studio_human_audio_urls(clean, lang=eff_lang, timeout=min(timeout_sec, 3.0))
            if u not in tier1_urls
        ]
        # Prefer Cambridge / Duden / DWDS studio recordings first, then vetted dictionaryapi studio URLs
        if studio_urls:
            tag_s, tier_s = _try_download_human(studio_urls)
            if tag_s or write_failed:
                return tag_s, tier_s

    if tier1_urls:
        tag_h, tier_h = _try_download_human(tier1_urls)
        if tag_h or write_failed:
            return tag_h, tier_h

    # Tier 2: Natural Multi-Source Online TTS (Foreign Google TTS -> China-direct Youdao / Baidu)
    tts_urls = tts_player.build_tts_urls(clean, lang=eff_lang)
    ordered_tts = [u for u in tts_urls if not tts_player._is_host_cooling_down(u)] + [
        u for u in tts_urls if tts_player._is_host_cooling_down(u)
    ]
    for u in ordered_tts:
        eff_to = min(timeout_sec, 2.8) if "google" in tts_player._host_key(u) else timeout_sec
        data, ext = _http_get_audio(u, timeout=eff_to)
        if data and ext:
            return publish(data, ext, "tts")

    return "", ""


def _fetch_tatoeba_example(
    word: str,
    src_lang: str,
    target_ui_lang: str,
    timeout: float = 2.6,
) -> tuple[str, str]:
    """Fetch an authentic native example sentence + translation via Tatoeba public API."""
    src_iso = _TATOEBA_ISO3.get(src_lang, "eng")
    tgt_iso = _TATOEBA_ISO3.get(target_ui_lang, "cmn")
    if src_iso == tgt_iso:
        tgt_iso = "eng" if src_iso != "eng" else "cmn"
    u = (
        "https://tatoeba.org/en/api_v0/search"
        f"?from={src_iso}&to={tgt_iso}&query={urllib.parse.quote(word)}"
        "&orphans=no&unapproved=no&sort=relevance&limit=5"
    )
    data = _http_get_json(u, timeout=timeout)
    if not isinstance(data, dict):
        return "", ""
    results = data.get("results") or []
    word_re = re.compile(rf"(?<!\w){re.escape(word.strip())}(?!\w)", re.I)
    fallback_pair: tuple[str, str] = ("", "")
    for item in results:
        if not isinstance(item, dict):
            continue
        txt = str(item.get("text") or "").strip()
        if not txt or len(txt) > 120 or len(txt) < len(word) + 2:
            continue
        tr_txt = ""
        for tr_group in item.get("translations") or []:
            if isinstance(tr_group, list):
                for tr_item in tr_group:
                    if isinstance(tr_item, dict) and tr_item.get("text"):
                        tr_txt = str(tr_item["text"]).strip()
                        break
            if tr_txt:
                break
        if word_re.search(txt):
            return txt, tr_txt
        if not fallback_pair[0]:
            fallback_pair = (txt, tr_txt)
    return fallback_pair


def _fetch_youdao_bilingual_example(word: str, timeout: float = 3.2) -> tuple[str, str]:
    """China-direct bilingual example sentence + Chinese translation via Youdao JSON API."""
    u = f"https://dict.youdao.com/jsonapi_s?doctype=json&q={urllib.parse.quote(word)}&le=en"
    jd = _http_get_json(u, timeout=timeout)
    if not isinstance(jd, dict):
        return "", ""
    blng = ((jd.get("blng_sents_part") or {}).get("sentence-pair")) or []
    if blng and isinstance(blng[0], dict):
        ex_en = str(blng[0].get("sentence") or "").strip()
        ex_cn = str(blng[0].get("sentence-translation") or "").strip()
        return ex_en, ex_cn
    return "", ""


def lookup_rich_entry(
    word: str,
    lang: str = "en",
    need_gaps: set[str] | None = None,
    timeout: float = 3.5,
    study_lang: str | None = None,
) -> dict[str, Any]:
    """Fetch missing translation, phonetic, EN definition, bilingual example & human audio URLs (follows Study Language L1)."""
    clean = word.strip()
    eff_lang = lang if lang in languages.SUPPORTED_LANGS else "en"
    gaps = set(need_gaps) if need_gaps is not None else {"meaning", "phonetic", "meaning_en", "example_en", "example_cn", "audio"}
    out: dict[str, Any] = {
        "meaning_cn": "",
        "phonetic_us": "",
        "meaning_en": "",
        "example_en": "",
        "example_cn": "",
        "human_audio_urls": [],
    }
    if not clean:
        return out

    eff_study = i18n.normalize_lang(study_lang) if study_lang is not None else i18n.get_study_lang()
    target_tl = quick_add._UI_TO_GTX_TL.get(eff_study, "zh-CN")
    study_base = i18n.ui_lang_to_base_lang(eff_study)
    is_zh_l1 = target_tl.startswith("zh")
    foreign_to = min(timeout, 2.8)

    # 1. If English word & we need phonetic/def/example/audio, query Free Dictionary API once
    #    so we grab real human studio MP3 URLs + IPA + EN def + example in a single HTTP request!
    if eff_lang == "en" and _is_headword_for_human_audio(clean) and (gaps & {"phonetic", "meaning_en", "example_en", "audio", "meaning"}):
        f_url = f"https://api.dictionaryapi.dev/api/v2/entries/en/{urllib.parse.quote(clean)}"
        f_data = _http_get_json(f_url, timeout=foreign_to)
        if isinstance(f_data, list) and f_data:
            item = f_data[0]
            phon = str(item.get("phonetic") or "").strip()
            aud_us: list[str] = []
            aud_uk: list[str] = []
            aud_other: list[str] = []
            for p_obj in item.get("phonetics") or []:
                if not isinstance(p_obj, dict):
                    continue
                if not phon and p_obj.get("text"):
                    phon = str(p_obj["text"]).strip()
                au = str(p_obj.get("audio") or "").strip()
                if au:
                    if au.startswith("//"):
                        au = "https:" + au
                    if _is_amateur_audio_url(au):
                        continue
                    low_au = au.lower()
                    if "-us" in low_au or "_us" in low_au:
                        aud_us.append(au)
                    elif "-uk" in low_au or "_uk" in low_au:
                        aud_uk.append(au)
                    else:
                        aud_other.append(au)
            out["human_audio_urls"] = aud_us + aud_uk + aud_other
            if phon:
                out["phonetic_us"] = phon.strip("/")
            for m_obj in item.get("meanings") or []:
                if not isinstance(m_obj, dict):
                    continue
                pos = str(m_obj.get("partOfSpeech") or "").strip()
                defs = m_obj.get("definitions") or []
                if defs and not out["meaning_en"]:
                    d0 = str(defs[0].get("definition") or "").strip()
                    if d0:
                        out["meaning_en"] = f"{pos}. {d0}" if pos else d0
                for d_obj in defs:
                    ex = str(d_obj.get("example") or "").strip()
                    if ex and not out["example_en"]:
                        out["example_en"] = ex
                        break
                if out["meaning_en"] and out["example_en"]:
                    break
            if study_base == "en" and out["meaning_en"] and not out["meaning_cn"]:
                out["meaning_cn"] = out["meaning_en"]

    # 2. Fill missing meaning / phonetic / EN def / example via multi-source quick_add.lookup_word_online
    need_dict_text = bool(gaps & {"meaning", "phonetic", "meaning_en", "example_en"})
    if need_dict_text and (
        ("meaning" in gaps and not out["meaning_cn"])
        or ("phonetic" in gaps and not out["phonetic_us"] and eff_lang == "en")
        or ("example_en" in gaps and not out["example_en"])
        or ("meaning_en" in gaps and not out["meaning_en"] and eff_lang == "en")
    ):
        info = quick_add.lookup_word_online(clean, timeout=timeout, lang=eff_lang, study_lang=eff_study)
        for k in ("meaning_cn", "phonetic_us", "meaning_en", "example_en"):
            if not out[k] and info.get(k):
                out[k] = str(info[k]).strip()

    # 3. Fill missing example sentence & matching bilingual translation (never pair mismatched sentences!)
    if "example_en" in gaps and not out["example_en"]:
        if eff_lang == "en" and is_zh_l1:
            yd_ex_en, yd_ex_cn = _fetch_youdao_bilingual_example(clean, timeout=timeout)
            if yd_ex_en:
                out["example_en"] = yd_ex_en
                if "example_cn" in gaps and not out["example_cn"] and yd_ex_cn:
                    out["example_cn"] = yd_ex_cn
        if not out["example_en"]:
            t_ex, t_tr = _fetch_tatoeba_example(clean, eff_lang, eff_study, timeout=foreign_to)
            if t_ex:
                out["example_en"] = t_ex
                if "example_cn" in gaps and not out["example_cn"] and t_tr:
                    out["example_cn"] = t_tr
    if "example_cn" in gaps and out["example_en"] and not out["example_cn"] and study_base != eff_lang:
        ex_tr = quick_add._fetch_gtx_gloss(out["example_en"], eff_lang, target_tl, timeout=foreign_to)
        if not ex_tr:
            ex_tr = quick_add._fetch_mymemory_gloss(out["example_en"], eff_lang, target_tl, timeout=foreign_to)
        if ex_tr:
            out["example_cn"] = ex_tr

    return out


def _lookup_plan_text(plan, gaps, study_lang, media_dir=""):
    """Translate an existing sentence independently of other missing fields."""
    word = plan["word"].strip()
    lang = plan.get("lang") or "en"
    existing = plan.get("existing_ex_en") if "example_cn" in gaps else ""
    wanted = gaps - {"example_en", "example_cn"} if existing else gaps
    if wanted == {"audio"} and lang == "en" and _cached_audio_tag(media_dir, _safe_media_stem(word, lang)):
        return {}
    result = {}
    if wanted - {"audio"} or (lang == "en" and "audio" in wanted and _is_headword_for_human_audio(word)):
        result = lookup_rich_entry(word, lang=lang, need_gaps=wanted, timeout=3.5, study_lang=study_lang)
    if existing:
        result.pop("example_cn", None)
        if i18n.ui_lang_to_base_lang(study_lang) != lang:
            target = quick_add._UI_TO_GTX_TL.get(study_lang, "zh-CN")
            result["example_cn"] = (quick_add._fetch_gtx_gloss(existing, lang, target, timeout=2.8)
                                    or quick_add._fetch_mymemory_gloss(existing, lang, target, timeout=2.8))
    return result


def localize_note_gloss(
    word: str,
    raw_meaning: str = "",
    raw_ex_en: str = "",
    card_lang: str = "en",
    study_lang: str | None = None,
    timeout: float = 3.2,
) -> tuple[str, str]:
    """Translate a card's gloss & example into the user's Study Language (L1) for non-destructive local cache."""
    clean_w = str(word or "").strip()
    clean_m = _strip_plain(raw_meaning)
    clean_ex = _strip_plain(raw_ex_en)
    eff_study = i18n.normalize_lang(study_lang) if study_lang is not None else i18n.get_study_lang()
    target_tl = quick_add._UI_TO_GTX_TL.get(eff_study, "zh-CN")
    study_base = i18n.ui_lang_to_base_lang(eff_study)
    eff_card = card_lang if card_lang in languages.SUPPORTED_LANGS else "en"
    foreign_to = min(timeout, 2.8)

    loc_meaning = ""
    loc_ex = ""

    if clean_m and not languages.text_matches_study_lang(clean_m, eff_study):
        if eff_card == study_base:
            # Monolingual mode (e.g. en_US user localizing a CN-glossed English deck -> authoritative EN definition first!)
            info = quick_add.lookup_word_online(clean_w, timeout=timeout, lang=eff_card, study_lang=eff_study)
            loc_meaning = str(info.get("meaning_cn") or info.get("meaning_en") or "").strip()
        if not loc_meaning:
            src_tl = "auto"
            if study_base == "zh" and languages.detect_script_or_lang(clean_m) == "zh":
                src_tl = "zh-CN" if eff_study == "zh_TW" else "zh-TW"
            loc_meaning = quick_add._fetch_gtx_gloss(clean_m, src_tl, target_tl, timeout=foreign_to)
            if not loc_meaning:
                if src_tl in ("zh-CN", "zh-TW"):
                    mm_src = src_tl
                else:
                    src_guess = languages.detect_script_or_lang(clean_m) or ("zh-CN" if deck_registry.is_pure_cjk_meaning(clean_m) else "en")
                    mm_src = "zh-CN" if src_guess == "zh" else src_guess
                if mm_src != target_tl:
                    loc_meaning = quick_add._fetch_mymemory_gloss(clean_m, mm_src, target_tl, timeout=foreign_to)
        if not loc_meaning and clean_w:
            info = quick_add.lookup_word_online(clean_w, timeout=timeout, lang=eff_card, study_lang=eff_study)
            loc_meaning = str(info.get("meaning_cn") or "").strip()
    elif not clean_m and clean_w:
        info = quick_add.lookup_word_online(clean_w, timeout=timeout, lang=eff_card, study_lang=eff_study)
        loc_meaning = str(info.get("meaning_cn") or "").strip()

    if clean_ex and eff_card != study_base:
        loc_ex = quick_add._fetch_gtx_gloss(clean_ex, eff_card, target_tl, timeout=foreign_to)
        if not loc_ex:
            loc_ex = quick_add._fetch_mymemory_gloss(clean_ex, eff_card, target_tl, timeout=foreign_to)

    return loc_meaning.strip(), loc_ex.strip()


def detect_decks_needing_localization(
    col: Any,
    study_lang: str | None = None,
    sample_limit: int = 60,
    mw_ref: Any = None,
) -> int:
    """Fast (<15ms) check estimating how many cards have glosses not in study_lang and not yet cached."""
    if col is None:
        return 0
    eff_study = i18n.normalize_lang(study_lang) if study_lang is not None else i18n.get_study_lang()
    try:
        total_notes = int(col.db.scalar("SELECT COUNT(*) FROM notes") or 0)
        if total_notes <= 0:
            return 0
        step = max(1, total_notes // max(1, int(sample_limit)))
        rows = col.db.all(
            "SELECT id, mid, flds FROM notes WHERE (rowid % ?) = 0 LIMIT ?",
            step,
            int(sample_limit),
        )
        if not rows:
            rows = col.db.all("SELECT id, mid, flds FROM notes LIMIT ?", int(sample_limit))
    except Exception:
        return 0

    model_map: dict[int, tuple[dict[str, Any], dict[str, Any], dict[str, int]]] = {}
    try:
        for m in col.models.all():
            mid_i = int(m["id"])
            fidx = {str(f.get("name", "")): int(f.get("ord", i)) for i, f in enumerate(m.get("flds") or [])}
            model_map[mid_i] = (m, deck_registry.classify_model(m), fidx)
    except Exception:
        return 0

    cached_map = data_store.get_cached_gloss_map(eff_study, mw_ref=mw_ref)
    checked = 0
    mismatched = 0
    for nid_r, mid_r, flds_r in rows:
        m_entry = model_map.get(int(mid_r or 0))
        if m_entry is None:
            continue
        model, cls, fidx = m_entry
        if not isinstance(model, dict) or int(model.get("type", 0) or 0) == 1:
            continue
        note = _LightNote(int(nid_r), int(mid_r), str(flds_r or "").split("\x1f"), model, fidx)
        fields = deck_registry.extract_note_fields(note, pre_model=model, pre_cls=cls)
        word = str(fields.get("word") or fields.get("english") or "").strip()
        if not word or fields.get("kind") == "other":
            continue
        checked += 1
        raw_m = _strip_plain(str(fields.get("meaning_cn") or ""))
        if not raw_m:
            continue
        if languages.text_matches_study_lang(raw_m, eff_study):
            continue
        sh = data_store.compute_gloss_hash(word, raw_m, str(fields.get("example_en") or ""))
        rec = cached_map.get(str(int(nid_r)))
        if rec and rec.get("meaning") and (not rec.get("src_hash") or rec.get("src_hash") == sh):
            continue
        mismatched += 1

    if mismatched == 0 or checked == 0:
        return 0
    if total_notes <= len(rows):
        return mismatched
    return max(mismatched, int(round(total_notes * (mismatched / float(len(rows))))))


_AUDIO_VALID_CACHE: dict[tuple[str, int, int], bool] = {}
_AUDIO_CACHE_LOCK = threading.Lock()


class _LightNote:
    """Lightweight duck-typed note built from bulk SQL rows (20-50x faster than col.get_note())."""

    __slots__ = ("id", "mid", "fields", "_model", "_fidx")

    def __init__(
        self,
        nid: int,
        mid: int,
        fields: list[str],
        model: dict[str, Any],
        fidx: dict[str, int],
    ) -> None:
        self.id = nid
        self.mid = mid
        self.fields = fields
        self._model = model
        self._fidx = fidx

    def note_type(self) -> dict[str, Any]:
        return self._model

    def __contains__(self, key: str) -> bool:
        return key in self._fidx

    def __getitem__(self, key: str) -> str:
        idx = self._fidx[key]
        return self.fields[idx] if 0 <= idx < len(self.fields) else ""


def _scan_media_dir_stats(media_dir: str, cancelled=None) -> dict[str, tuple[int, int]]:
    """Single-pass os.scandir over collection.media -> {filename: (size, mtime_ns)}."""
    out: dict[str, tuple[int, int]] = {}
    if not media_dir or not os.path.isdir(media_dir):
        return out
    try:
        with os.scandir(media_dir) as it:
            for entry in it:
                if cancelled and cancelled():
                    return {}
                try:
                    if not entry.is_file(follow_symlinks=True):
                        continue
                    st = entry.stat(follow_symlinks=True)
                    out[os.path.normcase(entry.name)] = (int(st.st_size), int(st.st_mtime_ns))
                except OSError:
                    continue
    except OSError:
        pass
    return out


def _is_valid_audio_cached(
    media_dir: str,
    fname: str,
    media_stats: dict[str, tuple[int, int]] | None = None,
) -> bool:
    """Validate audio file with (path, size, mtime_ns) memoization and zero redundant disk I/O."""
    if not media_dir:
        return True
    if not fname or os.path.basename(fname) != fname or ":" in fname:
        return False
    full_path = os.path.join(media_dir, fname)
    if media_stats is not None:
        st = media_stats.get(os.path.normcase(fname)) or media_stats.get(fname)
        if st is None:
            return False
        size_b, mtime_ns = st
        if size_b <= 300:
            return False
        key = (full_path, size_b, mtime_ns)
        with _AUDIO_CACHE_LOCK:
            cached = _AUDIO_VALID_CACHE.get(key)
        if cached is not None:
            return cached
        ok = is_valid_audio_file(full_path)
        with _AUDIO_CACHE_LOCK:
            if len(_AUDIO_VALID_CACHE) > 25000:
                _AUDIO_VALID_CACHE.clear()
            _AUDIO_VALID_CACHE[key] = ok
        return ok
    return is_valid_audio_file(full_path)


def detect_note_language(
    col: Any,
    note: Any,
    top_did: int = 0,
    deck_name: str = "",
    explicit_lang: str | None = None,
    deck_lang_cache: dict[int, str] | None = None,
    pre_fields: dict[str, Any] | None = None,
    pre_deck_lang: str | None = None,
    override: str | None = None,
) -> str | None:
    """Smart, conservative language detector for enrichment (returns None for Cloze and unsupported cards)."""
    try:
        model = note.note_type()
    except Exception:
        return None
    if not isinstance(model, dict) or int(model.get("type", 0) or 0) == 1:
        return None

    # Exclude unsupported language decks.
    if deck_name and deck_registry._NON_TARGET_DECK_RE.search(deck_name):
        return None

    fields = pre_fields if pre_fields is not None else deck_registry.extract_note_fields(note, pre_model=model)
    word = str(fields.get("word") or fields.get("english") or "").strip()
    if not word or fields.get("kind") == "other":
        return None
    ok_target, _ = languages.is_target_language_text(word)
    if not ok_target:
        return None

    # 1. Explicit per-deck override always wins (unless text is unmistakable Cyrillic Russian)
    if top_did:
        ov = languages.get_deck_lang_override(top_did) if override is None else override
        if ov in languages.SUPPORTED_LANGS:
            return ov

    text_cue = languages.detect_text_language(word)

    # 2. Explicit caller language (e.g., user chose language in Quick Add)
    if explicit_lang in languages.SUPPORTED_LANGS:
        # Guard against obvious script mismatch (e.g., Cyrillic typed while combo is English)
        if text_cue == "ru" and explicit_lang != "ru":
            return "ru"
        if explicit_lang == "ru" and text_cue in ("es", "fr", "de"):
            return text_cue
        return explicit_lang

    # 3. Unmistakable Cyrillic script is always Russian
    if text_cue == "ru":
        return "ru"

    # 4. Deck-level consensus (prevents ASCII Spanish/French/German words like "casa"/"table" misdetecting as EN!)
    deck_lang = pre_deck_lang if pre_deck_lang in languages.SUPPORTED_LANGS else "en"
    if pre_deck_lang is None and col is not None and top_did:
        if deck_lang_cache is not None and top_did in deck_lang_cache:
            deck_lang = deck_lang_cache[top_did]
        else:
            deck_lang = languages.detect_deck_language(col, top_did, deck_name)
            if deck_lang_cache is not None:
                deck_lang_cache[top_did] = deck_lang

    if text_cue in ("ja", "ko", "ar"):
        return text_cue
    child = languages.detect_hint_language(deck_name.split("::")[-1]) if "::" in deck_name else None
    if child:
        return child
    if text_cue == "zh":
        return "ja" if deck_lang == "ja" else "zh"
    if deck_lang=="en":
        hint = languages.detect_hint_language(deck_name) or languages.detect_hint_language(fields.get("target_field",""))
        if hint and hint!="en":
            return hint

    # 5. For mixed-language notebooks (e.g. "我的生词本" / "Default"), trust clear per-word cues
    low_dname = str(deck_name or "").lower()
    is_mixed_nb = any(tok in low_dname for tok in _MIXED_NOTEBOOK_HINTS)
    if is_mixed_nb and text_cue in languages.SUPPORTED_LANGS:
        return text_cue

    # For dedicated foreign decks, trust deck consensus unless the word has an unambiguous foreign script cue
    if deck_lang != "en":
        return deck_lang
    if text_cue in ("es", "fr", "de"):
        # Only override an English deck if the word has strong non-English characters (ñ/¿/¡/ß/ä/ö/ç/œ)
        w_low = word.lower()
        if any(ch in w_low for ch in ("ñ", "¿", "¡", "ß", "ä", "ö", "ç", "œ")):
            return text_cue
    return deck_lang


def inspect_note_gaps(
    note: Any,
    model: dict[str, Any],
    cls: dict[str, Any],
    media_dir: str = "",
    media_stats: dict[str, tuple[int, int]] | None = None,
    pre_fields: dict[str, Any] | None = None,
    include_localize: bool = False,
    study_lang: str | None = None,
    gloss_cache_map: dict[str, dict[str, str]] | None = None,
) -> dict[str, Any] | None:
    """Inspect a note and return its enrichment/localization plan, or None if complete/unsupported."""
    if not isinstance(model, dict) or int(model.get("type", 0) or 0) == 1:
        return None
    fields = (
        pre_fields
        if pre_fields is not None
        else deck_registry.extract_note_fields(note, pre_model=model, pre_cls=cls)
    )
    word = str(fields.get("word") or fields.get("english") or "").strip()
    if not word or fields.get("kind") == "other":
        return None
    ok_target, entry_kind = languages.is_target_language_text(word)
    if not ok_target:
        return None

    fmap = cls.get("fields") or {}
    is_custom_rich = str(model.get("name", "")) == quick_add.NOTE_TYPE_NAME
    gaps: set[str] = set()

    # Check meaning / translation field (respecting reversed L1->L2 cards)
    meaning_val = str(fields.get("meaning_cn") or "").strip()
    meaning_plain = _strip_plain(meaning_val)
    meaning_field = fmap.get("meaning_cn") or fmap.get("back") or ""
    if meaning_field and meaning_field in note:
        raw_m = _strip_plain(note[meaning_field])
        if not meaning_plain and not raw_m:
            gaps.add("meaning")

    # Check phonetic field (only if model has a dedicated phonetic field AND item is a short word)
    ph_field = fmap.get("phonetic_us") or ""
    if ph_field and ph_field in note and entry_kind == "word":
        if not _strip_plain(note[ph_field]) and not str(fields.get("phonetic_us") or "").strip():
            gaps.add("phonetic")

    # Check English definition field (only if model has a dedicated MeaningEn field AND short word)
    men_field = fmap.get("meaning_en") or ""
    if men_field and men_field in note and entry_kind == "word":
        if not _strip_plain(note[men_field]):
            gaps.add("meaning_en")

    # Check example sentence & translation fields (only if model actually has those fields)
    ex_en_field = fmap.get("example_en") or ""
    existing_ex_en = ""
    if ex_en_field and ex_en_field in note:
        existing_ex_en = _strip_plain(note[ex_en_field])
        if not existing_ex_en and entry_kind == "word":
            gaps.add("example_en")

    ex_cn_field = fmap.get("example_cn") or ""
    if ex_cn_field and ex_cn_field in note:
        if not _strip_plain(note[ex_cn_field]):
            if existing_ex_en or "example_en" in gaps:
                gaps.add("example_cn")

    # Check audio: dedicated audio field OR inline [sound:...] on primary field for simple models
    au_field = fmap.get("audio") or ""
    w_field = fields.get("target_field") or fmap.get("word") or fmap.get("primary") or ""
    if au_field and au_field in note and str(note[au_field]).strip() and not _SOUND_RE.search(str(note[au_field])):
        # Preserve textual pronunciation, URLs and third-party media markup.
        au_field = ""
    can_attach_audio = bool((au_field and au_field in note) or (w_field and w_field in note))
    if can_attach_audio and not any(_is_valid_audio_cached(media_dir, f, media_stats=media_stats)
                                    for f in fields.get("audio_files", ()) if f):
        gaps.add("audio")

    # Optional non-destructive L1 localization check (writes to gloss_cache.json, never overwrites original note!)
    nid_int = int(getattr(note, "id", 0) or 0)
    src_hash = ""
    if include_localize:
        eff_study = i18n.normalize_lang(study_lang) if study_lang is not None else i18n.get_study_lang()
        src_hash = data_store.compute_gloss_hash(word, meaning_plain, existing_ex_en)
        cached_rec = (gloss_cache_map or {}).get(str(nid_int)) if nid_int > 0 else None
        cache_fresh = bool(
            cached_rec
            and cached_rec.get("meaning")
            and (not cached_rec.get("src_hash") or cached_rec.get("src_hash") == src_hash)
        )
        if not cache_fresh and meaning_plain and not languages.text_matches_study_lang(meaning_plain, eff_study):
            gaps.add("localize")

    if not gaps:
        return None

    return {
        "nid": nid_int,
        "word": word,
        "entry_kind": entry_kind,
        "gaps": gaps,
        "existing_ex_en": existing_ex_en,
        "raw_meaning": meaning_plain,
        "src_hash": src_hash,
        "is_custom_rich": is_custom_rich,
        "fmap": {
            "word": w_field,
            "meaning": meaning_field,
            "phonetic": ph_field,
            "meaning_en": men_field,
            "example_en": ex_en_field,
            "example_cn": ex_cn_field,
            "audio": au_field,
        },
    }


def apply_enrichment_to_note(
    note: Any,
    plan: dict[str, Any],
    enriched: dict[str, Any],
    audio_tag: str = "",
) -> bool:
    """Safely write ONLY missing fields back into an Anki note without overwriting existing content."""
    fmap = plan.get("fmap") or {}
    gaps = set(plan.get("gaps") or ())
    is_custom_rich = bool(plan.get("is_custom_rich"))
    changed = False

    m_field = fmap.get("meaning") or ""
    if "meaning" in gaps and m_field and m_field in note and not _strip_plain(note[m_field]):
        m_val = str(enriched.get("meaning_cn") or "").strip()
        if m_val:
            note[m_field] = quick_add._format_meaning_html(m_val) if is_custom_rich else html.escape(m_val)
            changed = True

    ph_field = fmap.get("phonetic") or ""
    if "phonetic" in gaps and ph_field and ph_field in note and not _strip_plain(note[ph_field]):
        ph_val = str(enriched.get("phonetic_us") or "").strip().strip("/")
        if ph_val:
            note[ph_field] = ph_val
            changed = True

    men_field = fmap.get("meaning_en") or ""
    if "meaning_en" in gaps and men_field and men_field in note and not _strip_plain(note[men_field]):
        men_val = str(enriched.get("meaning_en") or "").strip()
        if men_val:
            note[men_field] = f"<div>{html.escape(men_val)}</div>" if is_custom_rich else html.escape(men_val)
            changed = True

    ex_en_field = fmap.get("example_en") or ""
    if "example_en" in gaps and ex_en_field and ex_en_field in note and not _strip_plain(note[ex_en_field]):
        ex_en_val = str(enriched.get("example_en") or "").strip()
        if ex_en_val:
            note[ex_en_field] = ex_en_val
            changed = True

    ex_cn_field = fmap.get("example_cn") or ""
    if "example_cn" in gaps and ex_cn_field and ex_cn_field in note and not _strip_plain(note[ex_cn_field]):
        ex_cn_val = str(enriched.get("example_cn") or "").strip()
        if ex_cn_val:
            note[ex_cn_field] = ex_cn_val
            changed = True

    if "audio" in gaps and audio_tag:
        au_field = fmap.get("audio") or ""
        w_field = fmap.get("word") or ""
        if au_field and au_field in note:
            cur_au = str(note[au_field] or "").strip()
            # Replace empty or broken [sound:...] with verified local audio
            if not cur_au or _SOUND_RE.search(cur_au):
                note[au_field] = _SOUND_RE.sub(lambda _: audio_tag, cur_au, count=1) if cur_au else audio_tag
                changed = True
        elif w_field and w_field in note:
            cur_w = str(note[w_field] or "")
            if _SOUND_RE.search(cur_w):
                # Existing [sound:...] on this field was broken/missing (since 'audio' is in gaps): replace it cleanly!
                note[w_field] = _SOUND_RE.sub(audio_tag, cur_w, count=1)
                changed = True
            else:
                note[w_field] = f"{cur_w.rstrip()} {audio_tag}"
                changed = True

    return changed


# ---------------------------------------------------------------------------
# Background Non-Blocking Enrichment Worker Queue
# ---------------------------------------------------------------------------
_job_queue: queue.PriorityQueue[tuple[int, int, dict[str, Any]]] = queue.PriorityQueue()
_job_seq = 0
_job_lock = threading.Lock()
_worker_thread: threading.Thread | None = None
_stop_event = threading.Event()


def stop_background_workers() -> None:
    """Retire this generation. Never clear an event held by an old worker."""
    global _stop_event, _job_queue, _worker_thread
    with _job_lock:
        _stop_event.set()
        old = _job_queue
        _job_queue = queue.PriorityQueue()
        _stop_event = threading.Event()
        _worker_thread = None
    while True:
        try:
            old.get_nowait()
            old.task_done()
        except queue.Empty:
            break


def _enqueue(job) -> None:
    global _worker_thread
    with _job_lock:
        if _worker_thread is None or not _worker_thread.is_alive():
            _worker_thread = threading.Thread(target=diag.bound(_worker_loop), args=(_job_queue, _stop_event),
                                              name="AntiemptyEnricher", daemon=True)
            _worker_thread.start()
        _job_queue.put(job)


def _worker_loop(jobs, stopped) -> None:
    while not stopped.is_set():
        try:
            _prio, _seq, batch = jobs.get(timeout=1.0)
        except queue.Empty:
            continue
        try:
            if not stopped.is_set():
                _process_batch(batch, stopped)
        except Exception:
            diag.warn("enrich.worker", error=True)
        finally:
            jobs.task_done()


def _process_batch(batch: dict[str, Any], stopped=None) -> None:
    stopped = stopped if stopped is not None else _stop_event
    mw_ref = batch.get("mw_ref")
    media_dir = str(batch.get("media_dir") or "")
    items: list[dict[str, Any]] = list(batch.get("items") or ())
    is_import = bool(batch.get("is_import"))
    on_done_cb = batch.get("on_done_cb")
    if mw_ref is None or not items:
        return
    taskman = getattr(mw_ref, "taskman", None)
    if taskman is None or not hasattr(taskman, "run_on_main"):
        return

    pending_updates: list[tuple[dict[str, Any], dict[str, Any], str]] = []
    updated_count = 0
    human_count = 0
    committed = 0
    failed_audio = 0
    consecutive_audio = 0

    def _flush_updates(updates: list[tuple[dict[str, Any], dict[str, Any], str]], final_info: tuple[int, int, str] | None = None) -> None:
        cur_col = getattr(mw_ref, "col", None)
        if stopped.is_set() or cur_col is None or cur_col is not batch.get("collection"):
            return
        nonlocal committed
        wrote = 0
        try:
            sources = _source_decks(cur_col, [p["nid"] for p, _, _ in updates if "_decks" in p])
        except Exception:
            diag.warn("enrich.sources")
            sources = {}
        for plan, enriched, au_tag in updates:
            nid = int(plan.get("nid") or 0)
            if nid <= 0:
                continue
            try:
                note = cur_col.get_note(nid)
                if (note.mid, "\x1f".join(note.fields)) != plan.get("_source"):
                    continue
                if "_decks" in plan and plan["_decks"] != sources.get(nid):
                    continue
                if "_columns" in plan and plan["_columns"] != tuple(note.keys()):
                    continue
                if apply_enrichment_to_note(note, plan, enriched, audio_tag=au_tag):
                    cur_col.update_note(note)
                    wrote += 1
            except Exception:
                diag.warn("enrich.write", error=True)
                continue
        committed += wrote
        if final_info is not None:
            _, tot_human, single_word = final_info
            tot_done = committed
            tot_human = min(committed, tot_human)
            if failed_audio and not stopped.is_set():
                app_theme.show_toast(i18n.tr("audio_incomplete",n=failed_audio),period=5500,kind="warning")
            elif not tot_done and not stopped.is_set():
                app_theme.show_toast(i18n.tr("enr_failed"),period=4000,kind="warning")
            if tot_done > 0:
                if is_import and not failed_audio:
                    app_theme.show_toast(
                        i18n.tr("enr_done_batch", n=tot_done, h=tot_human),
                        period=3000,
                        kind="success",
                    )
                elif single_word and not failed_audio:
                    app_theme.show_toast(
                        i18n.tr("enr_done_one", w=single_word),
                        period=2200,
                        kind="success",
                    )
                if callable(on_done_cb):
                    try:
                        on_done_cb()
                    except Exception:
                        diag.warn("enrich.callback")
        elif wrote > 0 and callable(on_done_cb) and not is_import:
            try:
                on_done_cb()
            except Exception:
                diag.warn("enrich.callback")

    for idx, plan in enumerate(items):
        if stopped.is_set() or getattr(mw_ref, "col", None) is not batch.get("collection"):
            break
        word = str(plan.get("word") or "").strip()
        eff_lang = str(plan.get("lang") or "en")
        gaps: set[str] = set(plan.get("gaps") or ())
        if not word or not gaps:
            continue

        enriched = _lookup_plan_text(plan, gaps, i18n.get_study_lang(), media_dir)

        audio_tag = ""
        audio_tier = ""
        if mw_ref.col is not batch.get("collection") or stopped.is_set():
            break
        if "audio" in gaps and media_dir:
            audio_tag, audio_tier = download_best_audio(
                word,
                media_dir,
                lang=eff_lang,
                human_urls=list(enriched.get("human_audio_urls") or ()),
                timeout_sec=4.0,
            )

        has_any_payload = bool(
            audio_tag
            or any(str(enriched.get(k) or "").strip() for k in ("meaning_cn", "phonetic_us", "meaning_en", "example_en", "example_cn"))
        )
        if has_any_payload:
            pending_updates.append((plan, enriched, audio_tag))
            updated_count += 1
            if audio_tier == "human":
                human_count += 1

        if len(pending_updates) >= 5:
            chunk = list(pending_updates)
            pending_updates.clear()
            try:
                taskman.run_on_main(lambda c=chunk: _flush_updates(c, None))
            except Exception:
                diag.warn("enrich.dispatch", error=True)

        if "audio" in gaps:
            if not audio_tag:
                failed_audio+=1
                consecutive_audio+=1
            else:
                consecutive_audio=0
            if consecutive_audio>=3:
                failed_audio+=sum("audio" in row.get("gaps",()) for row in items[idx+1:])
                break
        if is_import and idx + 1 < len(items):
            stopped.wait(_BATCH_PACE_SEC)

    single_w = str(items[0].get("word") or "") if len(items) == 1 else ""
    final_chunk = list(pending_updates)
    pending_updates.clear()
    try:
        taskman.run_on_main(
            lambda c=final_chunk, u=updated_count, h=human_count, sw=single_w: _flush_updates(c, (u, h, sw))
        )
    except Exception:
        diag.warn("enrich.dispatch", error=True)


def enqueue_note_for_enrichment(
    mw_ref: Any,
    nid: int,
    explicit_lang: str | None = None,
    on_done_cb: Callable[[], None] | None = None,
) -> bool:
    """Inspect one newly added note on main thread and queue missing-field backfill in background."""
    if mw_ref is None or getattr(mw_ref, "col", None) is None or not nid:
        return False
    col = mw_ref.col
    try:
        note = col.get_note(int(nid))
        model = note.note_type()
        media_dir = col.media.dir() or ""
    except Exception:
        return False
    cls = deck_registry.classify_model(model)
    plan = inspect_note_gaps(note, model, cls, media_dir=media_dir)
    if plan is None:
        return False

    top_did = 0
    deck_name = ""
    try:
        cids = note.card_ids()
        if cids:
            card = col.get_card(int(cids[0]))
            did = int(getattr(card, "odid", 0) or getattr(card, "did", 0) or 0)
            d_obj = col.decks.get(did)
            if d_obj:
                deck_name = str(d_obj.get("name") or "")
                top_name = deck_name.split("::", 1)[0]
                top_obj = col.decks.by_name(top_name)
                top_did = int(top_obj["id"]) if top_obj else did
    except Exception:
        pass

    eff_lang = detect_note_language(col, note, top_did=top_did, deck_name=deck_name, explicit_lang=explicit_lang)
    if not eff_lang:
        return False
    plan["lang"] = eff_lang
    plan["_decks"] = _source_decks(col, [nid]).get(nid, [])
    plan["_columns"] = tuple(note.keys())
    plan["_source"] = (note.mid, "\x1f".join(note.fields))

    global _job_seq
    with _job_lock:
        _job_seq += 1
        seq = _job_seq
    _enqueue(
        (
            1,  # High priority for single manually added words
            seq,
            {
                "mw_ref": mw_ref,
                "collection": col,
                "media_dir": media_dir,
                "items": [plan],
                "is_import": False,
                "on_done_cb": on_done_cb,
            },
        )
    )
    return True


def _build_scan_snapshot(
    col: Any,
    nids: list[int],
    media_dir: str,
) -> dict[str, Any]:
    """Fast main-thread bulk SQL snapshot (~10-20ms for 10k notes) with zero col references in output."""
    snap: dict[str, Any] = {
        "total_notes": len(nids),
        "media_dir": media_dir,
        "note_rows": [],
        "nid_deck_map": {},
        "sources": {},
        "model_map": {},
        "deck_lang_map": {},
        "media_stats": None,
    }
    if col is None or not nids:
        return snap

    nid_deck_map: dict[int, tuple[int, str]] = {}
    top_id_by_name: dict[str, int] = {}
    deck_name_by_id: dict[int, str] = {}
    try:
        for d in col.decks.all():
            did_i = int(d["id"])
            dn = str(d.get("name") or "")
            deck_name_by_id[did_i] = dn
            if "::" not in dn:
                top_id_by_name[dn] = did_i
    except Exception:
        diag.warn("scan.decks")

    model_map: dict[int, tuple[dict[str, Any], dict[str, Any], dict[str, int]]] = {}
    try:
        for m in col.models.all():
            mid_i = int(m["id"])
            fidx = {str(f.get("name") or ""): idx for idx, f in enumerate(m.get("flds") or [])}
            model_map[mid_i] = (m, deck_registry.classify_model(m), fidx)
    except Exception:
        diag.warn("scan.models")

    note_rows_by_id: dict[int, tuple[int, int, str]] = {}
    seen_top_decks: dict[int, str] = {}
    try:
        for i in range(0, len(nids), 500):
            chunk = [int(x) for x in nids[i : i + 500]]
            ph = ",".join("?" for _ in chunk)
            c_rows = col.db.all(
                f"SELECT DISTINCT nid, CASE WHEN odid > 0 THEN odid ELSE did END FROM cards WHERE nid IN ({ph})",
                *chunk,
            )
            for nid_r, did_r in c_rows:
                nid_i = int(nid_r)
                snap["sources"].setdefault(nid_i, []).append(int(did_r))
                if nid_i in nid_deck_map:
                    continue
                dn = deck_name_by_id.get(int(did_r), "")
                top_n = dn.split("::", 1)[0]
                top_d = top_id_by_name.get(top_n, int(did_r))
                nid_deck_map[nid_i] = (top_d, dn)
                if top_d and top_d not in seen_top_decks:
                    seen_top_decks[top_d] = top_n or dn
            n_rows = col.db.all(
                f"SELECT id, mid, flds FROM notes WHERE id IN ({ph})",
                *chunk,
            )
            for nid_r, mid_r, flds_r in n_rows:
                note_rows_by_id[int(nid_r)] = (int(nid_r), int(mid_r), str(flds_r or ""))
    except Exception:
        diag.warn("scan.notes")

    # Preserve input nid ordering deterministically
    ordered_rows = [note_rows_by_id[int(nid)] for nid in nids if int(nid) in note_rows_by_id]

    # Pre-resolve deck-level consensus languages once per deck (so background thread never touches col!)
    deck_lang_map: dict[int, str] = {}
    for top_d, top_n in seen_top_decks.items():
        try:
            deck_lang_map[top_d] = languages.detect_deck_language(col, top_d, top_n)
        except Exception:
            deck_lang_map[top_d] = "en"

    snap["note_rows"] = ordered_rows
    snap["nid_deck_map"] = nid_deck_map
    snap["model_map"] = model_map
    snap["deck_lang_map"] = deck_lang_map
    snap["overrides"] = {did: languages.get_deck_lang_override(did) or "" for did in seen_top_decks}
    return snap


def _evaluate_scan_snapshot(
    snapshot: dict[str, Any],
    max_items: int = 0,
    include_audio: bool = True,
    include_text: bool = True,
    include_localize: bool = False,
    study_lang: str | None = None,
    gloss_cache_map: dict[str, dict[str, str]] | None = None,
    report=None,
    cancelled=None,
    progress=None,
    repairs=None,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Pure-Python, thread-safe gap evaluator operating on a pre-extracted bulk SQL snapshot."""
    note_rows: list[tuple[int, int, str]] = snapshot.get("note_rows") or []
    stats = {
        "total_notes": int(snapshot.get("total_notes", len(note_rows))),
        "need_enrich": 0,
        "missing_audio": 0,
        "missing_meaning": 0,
        "missing_example": 0,
        "need_localize": 0,
    }
    if not note_rows:
        return [], stats

    media_dir = str(snapshot.get("media_dir") or "")
    media_stats = snapshot.get("media_stats")
    if media_stats is None and media_dir and len(note_rows) > 150:
        media_stats = _scan_media_dir_stats(media_dir, cancelled)
        if cancelled and cancelled():
            return [], stats
        snapshot["media_stats"] = media_stats

    eff_study = i18n.normalize_lang(study_lang) if study_lang is not None else i18n.get_study_lang()
    g_map = gloss_cache_map if gloss_cache_map is not None else (data_store.get_cached_gloss_map(eff_study) if include_localize else {})

    model_map: dict[int, tuple[dict[str, Any], dict[str, Any], dict[str, int]]] = snapshot.get("model_map") or {}
    nid_deck_map: dict[int, tuple[int, str]] = snapshot.get("nid_deck_map") or {}
    deck_lang_map: dict[int, str] = snapshot.get("deck_lang_map") or {}
    plans: list[dict[str, Any]] = []

    templates = {}
    for index, (nid, mid, flds_raw) in enumerate(note_rows):
        if cancelled and cancelled():
            break
        if index and index % 160 == 0 and threading.current_thread() is not threading.main_thread():
            time.sleep(0.001)  # let Qt callbacks acquire the GIL during CPU-bound scans
        if progress and index % 250 == 0:
            progress(index, len(note_rows))
        def issue(key, label="", lang=""):
            if report is not None:
                report.setdefault(key, []).append((nid, label, lang))
        if max_items > 0 and len(plans) >= max_items:
            break
        m_entry = model_map.get(mid)
        if m_entry is None:
            issue("fields")
            continue
        model, cls, fidx = m_entry
        if not isinstance(model, dict) or int(model.get("type", 0) or 0) == 1:
            issue("fields", model.get("name","") if isinstance(model,dict) else "")
            continue
        try:
            note = _LightNote(nid, mid, flds_raw.split("\x1f"), model, fidx)
            fields = deck_registry.extract_note_fields(note, pre_model=model, pre_cls=cls)
            top_did, dname = nid_deck_map.get(nid, (0, ""))
            override = snapshot.get("overrides", {}).get(top_did, "")
            eff_lang = detect_note_language(
                None, note, override=override,
                top_did=top_did,
                deck_name=dname,
                pre_fields=fields,
                pre_deck_lang=deck_lang_map.get(top_did, "en"),
            )
            word = fields.get("word") or fields.get("english")
            if not word or fields.get("kind") == "other":
                issue("fields", model.get("name", ""))
                continue
            if not eff_lang or (not override and deck_health.conflict(dname, fields, eff_lang)):
                issue("language", word, eff_lang)
                continue
            plan = inspect_note_gaps(
                note,
                model,
                cls,
                media_dir=media_dir,
                media_stats=media_stats,
                pre_fields=fields,
                include_localize=include_localize,
                study_lang=eff_study,
                gloss_cache_map=g_map,
            )
            if report is not None:
                if (plan or {}).get("gaps", set()) & {"audio"}:
                    issue("invalid" if fields.get("audio_files") else "missing", word, eff_lang)
                elif fields.get("audio_files"):
                    if mid not in templates:
                        templates[mid] = deck_health.referenced_fields(model)
                    if not deck_health.referenced(note, fields, templates[mid]):
                        issue("template", word, eff_lang)
            if plan is None:
                continue
            gaps = set(plan.get("gaps") or ())
            plan.update(lang=eff_lang, _source=(mid, flds_raw),
                        _decks=sorted(snapshot.get("sources", {}).get(nid, [])),
                        _columns=tuple(fidx))
            if repairs is not None and "audio" in gaps:
                # Share the scan row. The category action narrows it to audio at launch.
                repairs[nid] = plan
            if not include_audio:
                gaps.discard("audio")
            if not include_text:
                gaps.difference_update({"meaning", "phonetic", "meaning_en", "example_en", "example_cn"})
            if not include_localize:
                gaps.discard("localize")
            if not gaps:
                continue
            plan["gaps"] = gaps

            plans.append(plan)
            stats["need_enrich"] += 1
            if "audio" in gaps:
                stats["missing_audio"] += 1
            if "meaning" in gaps:
                stats["missing_meaning"] += 1
            if gaps & {"example_en", "example_cn"}:
                stats["missing_example"] += 1
            if "localize" in gaps:
                stats["need_localize"] += 1
        except Exception:
            diag.warn("scan.fields")
            issue("fields")
            continue

    return plans, stats


def _collect_plans_for_nids(
    col: Any,
    nids: list[int],
    media_dir: str,
    max_items: int = 0,
    include_audio: bool = True,
    include_text: bool = True,
    include_localize: bool = False,
    study_lang: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Inspect a list of note IDs using bulk SQL + scandir cache and return (enrichment_plans, stats_dict)."""
    if col is None or not nids:
        return [], {
            "total_notes": len(nids or ()),
            "need_enrich": 0,
            "missing_audio": 0,
            "missing_meaning": 0,
            "missing_example": 0,
            "need_localize": 0,
        }
    snap = _build_scan_snapshot(col, nids, media_dir=media_dir)
    return _evaluate_scan_snapshot(
        snap,
        max_items=max_items,
        include_audio=include_audio,
        include_text=include_text,
        include_localize=include_localize,
        study_lang=study_lang,
    )


def enqueue_imported_notes_diff(
    mw_ref: Any,
    pre_nids: set[int] | list[int],
    on_done_cb: Callable[[], None] | None = None,
    max_items: int = MAX_IMPORT_ENRICH_BATCH,
) -> int:
    """Scan ALL newly imported notes via set-diff (catches historical APKG note IDs!) and backfill in background."""
    if mw_ref is None or getattr(mw_ref, "col", None) is None:
        return 0
    col = mw_ref.col
    prev_set = {int(x) for x in (pre_nids or ())}
    try:
        all_now = [int(r[0]) for r in col.db.all("SELECT id FROM notes ORDER BY id ASC")]
    except Exception:
        return 0
    new_nids = [nid for nid in all_now if nid not in prev_set]
    if not new_nids:
        return 0

    try:
        media_dir = col.media.dir() or ""
    except Exception:
        media_dir = ""

    plans, _stats = _collect_plans_for_nids(col, new_nids, media_dir=media_dir, max_items=max_items)
    if not plans:
        return 0

    app_theme.show_toast(
        i18n.tr("enr_start_batch", n=len(plans)),
        period=2800,
        kind="info",
    )
    global _job_seq
    with _job_lock:
        _job_seq += 1
        seq = _job_seq
    _enqueue(
        (
            5,  # Normal background priority for bulk imports
            seq,
            {
                "mw_ref": mw_ref,
                "collection": col,
                "media_dir": media_dir,
                "items": plans,
                "is_import": True,
                "on_done_cb": on_done_cb,
            },
        )
    )
    return len(plans)


def enqueue_imported_notes_after_id(
    mw_ref: Any,
    pre_max_nid: int,
    on_done_cb: Callable[[], None] | None = None,
    max_items: int = MAX_IMPORT_ENRICH_BATCH,
) -> int:
    """Backward-compatible wrapper: scan notes with id > pre_max_nid and backfill in background."""
    if mw_ref is None or getattr(mw_ref, "col", None) is None:
        return 0
    col = mw_ref.col
    try:
        new_nids = [int(r[0]) for r in col.db.all("SELECT id FROM notes WHERE id > ? ORDER BY id ASC", int(pre_max_nid))]
    except Exception:
        return 0
    if not new_nids:
        return 0
    try:
        media_dir = col.media.dir() or ""
    except Exception:
        media_dir = ""
    plans, _stats = _collect_plans_for_nids(col, new_nids, media_dir=media_dir, max_items=max_items)
    if not plans:
        return 0
    app_theme.show_toast(
        i18n.tr("enr_start_batch", n=len(plans)),
        period=2800,
        kind="info",
    )
    global _job_seq
    with _job_lock:
        _job_seq += 1
        seq = _job_seq
    _enqueue(
        (
            5,
            seq,
            {
                "mw_ref": mw_ref,
                "collection": col,
                "media_dir": media_dir,
                "items": plans,
                "is_import": True,
                "on_done_cb": on_done_cb,
            },
        )
    )
    return len(plans)


def _query_deck_nids(col: Any, top_did: int = 0) -> list[int]:
    """Return sorted distinct note IDs belonging to one top-level deck (or all regular decks when top_did == 0)."""
    if col is None:
        return []
    target_dids: list[int] = []
    if int(top_did or 0) > 0:
        target_dids = [int(top_did)] + [int(sid) for _, sid in col.decks.children(int(top_did))]
    else:
        for d in deck_registry.list_top_decks_classified(col):
            d_id = int(d["id"])
            target_dids.append(d_id)
            target_dids.extend(int(sid) for _, sid in col.decks.children(d_id))
    if not target_dids:
        return []
    try:
        ph = ",".join("?" for _ in target_dids)
        rows = col.db.all(
            f"SELECT DISTINCT nid FROM cards WHERE (did IN ({ph}) OR odid IN ({ph})) ORDER BY nid ASC",
            *target_dids,
            *target_dids,
        )
        return [int(r[0]) for r in rows]
    except Exception:
        return []


def scan_deck_enrichment_plans(
    col: Any,
    top_did: int = 0,
    include_audio: bool = True,
    include_text: bool = True,
    include_localize: bool = False,
    study_lang: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Scan one top-level deck (or all regular decks when top_did == 0) for missing audio/fields & L1 localization."""
    empty_stats = {"total_notes": 0, "need_enrich": 0, "missing_audio": 0, "missing_meaning": 0, "missing_example": 0, "need_localize": 0}
    if col is None:
        return [], empty_stats
    try:
        media_dir = col.media.dir() or ""
    except Exception:
        media_dir = ""

    nids = _query_deck_nids(col, top_did=top_did)
    if not nids:
        return [], empty_stats

    return _collect_plans_for_nids(
        col,
        nids,
        media_dir=media_dir,
        max_items=0,
        include_audio=include_audio,
        include_text=include_text,
        include_localize=include_localize,
        study_lang=study_lang,
    )


def _source_decks(col, ids):
    result = {}
    for offset in range(0, len(ids), 500):
        chunk = ",".join(str(int(i)) for i in ids[offset:offset+500])
        for nid, did in col.db.all(
            "select distinct nid,case when odid>0 then odid else did end from cards "
            f"where nid in ({chunk}) order by 1,2"
        ):
            result.setdefault(nid, []).append(did)
    return result


def _stage_manual(col, plans, pending, gloss):
    """Work on detached copies, then validate again after the modal preview."""
    by_id = {int(p["nid"]):(rich, tag) for p,rich,tag in pending}
    notes, lines, originals = [], [], {}
    sources = _source_decks(col, [p["nid"] for p in plans if p["nid"] in by_id or p["nid"] in gloss])
    for plan in plans:
        nid = int(plan["nid"])
        if nid not in by_id and nid not in gloss:
            continue
        nt = col.get_note(nid)
        if (nt.mid, "\x1f".join(nt.fields)) != plan["_source"]:
            raise ValueError("stale scan")
        before = dict(nt.items())
        if (plan.get("_decks", sources.get(nid)) != sources.get(nid)
                or plan.get("_columns", tuple(before)) != tuple(before)):
            raise ValueError("changed deck or model")
        originals[nid] = (nt.mid, before, list(nt.tags), sources.get(nid))
        changes = []
        if nid in by_id:
            rich, tag = by_id[nid]
            if apply_enrichment_to_note(nt,plan,rich,audio_tag=tag):
                for key,val in nt.items():
                    if val != before[key]:
                        kind=next((name for name,target in plan.get("fmap",{}).items() if target==key),key)
                        row=_row(plan,key,_strip_plain(before[key]) or before[key],_strip_plain(val) or val)
                        row["field"]=_field_label("audio" if tag and tag in val else kind)
                        changes.append(row)
                if changes:
                    notes.append(nt)
        if nid in gloss:
            for k,v in gloss[nid].items():
                if k in ("meaning","example_tr") and v:
                    row=_row(plan,k,"",v,True)
                    row["field"]="↳ "+_field_label("meaning" if k=="meaning" else "example_cn")
                    changes.append(row)
        if changes:
            lines.extend(changes)
    return notes, lines, originals


def _commit_manual(col, notes, originals):
    ids=list(originals)
    sources = _source_decks(col, ids)
    columns = {}
    for start in range(0,len(ids),400):
        batch=ids[start:start+400]
        rows=col.db.all("select id,mid,flds,tags from notes where id in ("+",".join(str(int(i)) for i in batch)+")")
        if len(rows)!=len(batch):
            raise ValueError("removed during preview")
        for nid,mid,fields,tags in rows:
            old_mid,old_fields,old_tags,old_decks=originals[nid]
            if mid not in columns:
                columns[mid] = tuple(f["name"] for f in col.models.get(mid)["flds"])
            if old_decks != sources.get(nid) or columns[mid] != tuple(old_fields):
                raise ValueError("changed deck or model during preview")
            if (mid,fields,tags.split())!=(old_mid,"\x1f".join(old_fields.values()),old_tags):
                raise ValueError("changed during preview")
    if notes:
        col.update_notes(notes)  # one undoable collection operation


def _field_label(key):
    name = {"meaning":"qa_lbl_mean","phonetic":"qa_lbl_phon","meaning_en":"qa_lbl_en_def",
            "example_en":"qa_lbl_ex","example_cn":"qa_lbl_ex_tr","audio":"fill_audio",
            "localize":"enr_opt_localize"}.get(key)
    return i18n.tr(name,lname=i18n.get_lang_display_name(i18n.get_study_lang())).rstrip(" *") if name else key


def _preview_manual(parent, lines, picking=False):
    from aqt.qt import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QLineEdit,
                        QComboBox,QTableWidget,QTableWidgetItem,QHeaderView,Qt,QAbstractItemView)
    win=QDialog(parent)
    if i18n.is_rtl():
        win.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    title=i18n.tr("fill_pick" if picking else "enr_preview")
    win.setWindowTitle(title)
    app_theme.apply_dialog_theme(win)
    win.resize(900,600)
    layout=QVBoxLayout(win)
    head=QLabel(title,win)
    head.setObjectName("sqDlgTitle")
    layout.addWidget(head)
    bar=QHBoxLayout()
    layout.addLayout(bar)
    search=QLineEdit(win)
    search.setPlaceholderText(i18n.tr("health_filter"))
    bar.addWidget(search,1)
    combo=app_theme.tune_combo(QComboBox(win),min_chars=6)
    combo.addItem(i18n.tr("fill_field"),"")
    for field in sorted({r["field"] for r in lines}):
        combo.addItem(field,field)
    bar.addWidget(combo)
    headers=[i18n.tr("qa_lbl_word").rstrip(" *"),i18n.tr("fill_field")]
    if not picking:
        headers.extend([i18n.tr("fill_before"),i18n.tr("fill_after")])
    table=QTableWidget(0,len(headers),win)
    table.setHorizontalHeaderLabels(headers)
    table.verticalHeader().hide()
    table.verticalHeader().setDefaultSectionSize(40)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setAlternatingRowColors(True)
    table.setShowGrid(False)
    ink = "#e3edff" if app_theme.is_night_mode() else "#17365f"
    table.setStyleSheet("QTableWidget::indicator {width:16px;height:16px;} "
                        "QTableWidget::item:selected {background:rgba(50,125,250,0.16);color:"+ink+";}")
    layout.addWidget(table,1)
    detail=QLabel(win)
    detail.setTextFormat(Qt.TextFormat.PlainText)
    detail.setWordWrap(True)
    detail.setMaximumHeight(84)
    detail.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    layout.addWidget(detail)
    foot=QHBoxLayout()
    layout.addLayout(foot)
    count=QLabel(win)
    page=QLabel(win)
    count.setObjectName("sqDlgSub")
    def button(row,key,fn,primary=False):
        b=QPushButton(app_theme.qt_text(i18n.tr(key)),win)
        b.setAutoDefault(False)
        b.setObjectName("sqPrimaryBtn" if primary else "sqGhostBtn")
        b.clicked.connect(fn)
        row.addWidget(b)
        return b
    matches=[]
    offset=0
    chosen=set(range(len(lines)))
    def update_count():
        label = i18n.tr("fill_selected", n=len(chosen))
        if len(matches) != len(lines):
            label += f"  ·  {sum(k in chosen for k in matches)} / {len(matches)}"
        count.setText(label)
        save.setEnabled(bool(chosen))
    def show_detail(row,*_):
        if 0<=row<len(matches)-offset:
            r=lines[matches[offset+row]]
            detail.setText(f'{r["word"]}  ·  {r["field"]}  ·  #{r["nid"]}   '+r.get("before","")+"  →  "+r.get("after","") if not picking else f'{r["word"]}  ·  #{r["nid"]}')
            detail.setToolTip("<qt>"+html.escape(detail.text())+"</qt>")
    def draw(delta=0):
        nonlocal offset
        offset=max(0,offset+delta)
        table.blockSignals(True)
        table.clearContents()
        visible=matches[offset:offset+50]
        table.setRowCount(len(visible))
        for j,k in enumerate(visible):
            r=lines[k]
            for col,key in enumerate(("word","field","before","after")[:len(headers)]):
                item=QTableWidgetItem(r[key] or "—")
                item.setToolTip(html.escape(r[key]))
                if col==0:
                    item.setCheckState(Qt.CheckState.Checked if k in chosen else Qt.CheckState.Unchecked)
                table.setItem(j,col,item)
        table.blockSignals(False)
        detail.clear()
        detail.setToolTip("")
        if visible:
            table.setCurrentCell(0,0)
            show_detail(0)
        page.setText(f"{offset//50+1} / {max(1,(len(matches)+49)//50)}")
        prev.setEnabled(offset>0)
        nxt.setEnabled(offset+50<len(matches))
        update_count()
    def refresh(*_):
        nonlocal offset
        offset=0
        q=search.text().strip().casefold()
        field=combo.currentData()
        matches[:]=[k for k,r in enumerate(lines) if (not field or r["field"]==field)
                    and (not q or q in r["search"])]
        draw()
    def toggle(item):
        if item.column()==0:
            k=matches[offset+item.row()]
            (chosen.add if item.checkState()==Qt.CheckState.Checked else chosen.discard)(k)
            update_count()
    def bulk(on):
        (chosen.update if on else chosen.difference_update)(matches)
        draw()
    button(bar,"fill_all",lambda:bulk(True))
    button(bar,"fill_none",lambda:bulk(False))
    prev=button(foot,"common_back",lambda:draw(-50))
    foot.addWidget(page)
    nxt=button(foot,"common_next",lambda:draw(50))
    foot.addStretch()
    foot.addWidget(count)
    button(foot,"common_cancel",win.reject)
    save=button(foot,"common_ok" if picking else "common_save",win.accept,True)
    table.itemChanged.connect(toggle)
    table.currentCellChanged.connect(show_detail)
    search.textChanged.connect(refresh)
    combo.currentIndexChanged.connect(refresh)
    app_theme._polish_input_controls(win,app_theme.is_night_mode())
    refresh()
    try:
        if not win.exec() or not chosen:
            return False
        for k,r in enumerate(lines):
            r["keep"]=k in chosen
        return True
    finally:
        win.deleteLater()


def _row(plan,key,before="",after="",cache=False):
    word=plan["word"]
    nid=plan["nid"]
    return dict(nid=nid,word=word,key=key,field=_field_label(key),before=before,after=after,
                search=f'{word} {plan.get("lang","")} {nid} {after}'.casefold(),cache=cache,keep=True)


def _selected_changes(notes,lines,originals,gloss):
    by_id={n.id:n for n in notes}
    saved=set()
    for row in lines:
        nid=row["nid"]
        key=row["key"]
        if row["keep"]:
            saved.add(nid)
        elif row["cache"]:
            gloss[nid].pop(key,None)
        else:
            by_id[nid][key]=originals[nid][1][key]
    for nid in list(gloss):
        if not (gloss[nid].get("meaning") or gloss[nid].get("example_tr")):
            del gloss[nid]
    return [n for n in notes if dict(n.items())!=originals[n.id][1]],saved


_MANUAL_STALL_SECONDS = 30


def _retry_path(mw_ref, col):
    # Never fall back to shared plugin storage. A different collection needs a fresh scan.
    try:
        folder = mw_ref.pm.profileFolder()
        if folder and os.path.samefile(folder, os.path.dirname(col.path)):
            return os.path.join(folder, "sequoia_data", "enrich_retry.json")
    except (AttributeError, TypeError, OSError):
        pass
    return ""


def _source_digest(plan):
    raw = json.dumps([plan["_source"], plan.get("fmap"), plan.get("lang"),
                      plan.get("_decks"), plan.get("_columns")],
                     ensure_ascii=False, sort_keys=True).encode("utf8")
    return hashlib.sha256(raw).hexdigest()


_retry_guard = threading.Lock()
_retry_owners = {}


def _retry_stamp(path):
    try:
        stat = os.stat(path)
        return stat.st_ino, stat.st_mtime_ns, stat.st_size
    except OSError:
        return None


def _drop_checkpoint(path, token, stamp):
    with _retry_guard:
        owner = _retry_owners.get(path)
        if token is not None:
            if owner is not token:
                return
            _retry_owners.pop(path, None)
        if not stamp or stamp != _retry_stamp(path):
            return
        try:
            _retry_owners.pop(path, None)
            os.unlink(path)
        except OSError:
            diag.warn("retry.remove")


def _save_retry(path, scope, plans, current=lambda: True, state=None):
    if not path:
        return
    try:
        rows = {str(p["nid"]): [_source_digest(p), sorted(p["gaps"])] for p in plans}
        staging = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
        try:
            data_store.write_record_json(staging, {"scope": scope, "rows": rows})
            with _retry_guard:
                if current():
                    os.replace(staging, path)
                    if state is not None:
                        state["stamp"] = _retry_stamp(path)
        finally:
            try:
                os.unlink(staging)
            except OSError:
                pass
    except (OSError, ValueError, TypeError, KeyError):
        diag.warn("retry.write", error=True)
        # Failure of optional recovery must not block the live preview.
        return


def _load_retry(path, scope, plans):
    if not path:
        return {}
    try:
        with open(path, encoding="utf8") as fh:
            record = json.load(fh)
        if not isinstance(record, dict) or record.get("scope") != scope:
            return {}
        rows = record.get("rows")
        if not isinstance(rows, dict):
            return {}
        selected = {}
        for p in plans:
            entry = rows.get(str(p["nid"]))
            if (isinstance(entry, list) and len(entry) == 2 and isinstance(entry[1], list)
                    and all(isinstance(k, str) for k in entry[1]) and entry[0] == _source_digest(p)):
                gaps = set(entry[1]).intersection(p["gaps"])
                if gaps:
                    selected[p["nid"]] = gaps
        return selected
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        diag.warn("retry.read")
        return {}


def build_manual_enrich_dialog(
    parent: Any,
    mw_ref: Any,
    initial_did: int = 0,
    on_done_cb: Callable[[], None] | None = None,
    default_localize: bool = False,
) -> Any:
    """Interactive Light/Dark dialog to manually scan, backfill audio/info, and localize glosses to L1 cache."""
    from aqt.qt import (
        QCheckBox,
        QComboBox,
        QDialog,
        QFrame,
        QHBoxLayout,
        QLabel,
        QProgressBar,
        QPushButton,
        QVBoxLayout,
        Qt,
        qconnect,
    )

    dlg = QDialog(parent)
    dlg.setWindowTitle(i18n.tr("enr_dlg_title"))
    dlg.setMinimumWidth(560)
    if i18n.is_rtl():
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app_theme.apply_dialog_theme(dlg)

    root = QVBoxLayout(dlg)
    root.setContentsMargins(20, 18, 20, 16)
    root.setSpacing(12)

    title_lbl = QLabel(i18n.tr("enr_dlg_title"), dlg)
    title_lbl.setObjectName("sqDlgTitle")
    root.addWidget(title_lbl)

    sub_lbl = QLabel(i18n.tr("enr_dlg_sub"), dlg)
    sub_lbl.setObjectName("sqDlgSub")
    sub_lbl.setWordWrap(True)
    root.addWidget(sub_lbl)

    card = QFrame(dlg)
    card.setObjectName("sqCard")
    c_lay = QVBoxLayout(card)
    c_lay.setContentsMargins(16, 14, 16, 14)
    c_lay.setSpacing(10)

    scope_row = QHBoxLayout()
    scope_row.setSpacing(8)
    scope_lbl = QLabel(i18n.tr("enr_dlg_scope"), card)
    scope_combo = app_theme.tune_combo(QComboBox(card), min_chars=12)
    scope_combo.addItem(i18n.tr("enr_dlg_all_decks"), 0)

    col = getattr(mw_ref, "col", None) if mw_ref is not None else None
    decks = deck_registry.list_top_decks_classified(col) if col is not None else []
    for d in decks:
        did_i = int(d["id"])
        d_name = str(d.get("name") or "")
        cnt = int(d.get("count") or 0)
        if cnt <= 0:
            continue
        lang_code = languages.detect_deck_language(col, did_i, d_name)
        lang_nm = str(languages.get_lang_meta(lang_code).get("name") or lang_code)
        scope_combo.addItem(f"{d_name}（{cnt} · {lang_nm}）", did_i)

    if int(initial_did or 0) > 0:
        idx_init = scope_combo.findData(int(initial_did))
        if idx_init < 0 and col is not None:
            try:
                d_obj = col.decks.get(int(initial_did))
                if d_obj:
                    top_n = str(d_obj.get("name") or "").split("::", 1)[0]
                    top_obj = col.decks.by_name(top_n)
                    if top_obj:
                        idx_init = scope_combo.findData(int(top_obj["id"]))
            except Exception:
                pass
        if idx_init >= 0:
            scope_combo.setCurrentIndex(idx_init)

    for i in range(scope_combo.count()):
        full = scope_combo.itemText(i)
        scope_combo.setItemData(i, full, Qt.ItemDataRole.ToolTipRole)
        if scope_combo.fontMetrics().horizontalAdvance(full) > 330:
            scope_combo.setItemText(i, scope_combo.fontMetrics().elidedText(full, Qt.TextElideMode.ElideMiddle, 330))
    scope_combo.setToolTip(scope_combo.currentData(Qt.ItemDataRole.ToolTipRole) or "")
    scope_combo.currentIndexChanged.connect(lambda _: scope_combo.setToolTip(scope_combo.currentData(Qt.ItemDataRole.ToolTipRole) or ""))
    scope_row.addWidget(scope_lbl)
    scope_row.addWidget(scope_combo, 1)
    c_lay.addLayout(scope_row)

    cb_audio = app_theme.make_wrap_checkbox(i18n.tr("enr_opt_audio"), card, checked=True)
    c_lay.addWidget(cb_audio)

    cb_text = app_theme.make_wrap_checkbox(i18n.tr("enr_opt_text"), card, checked=True)
    c_lay.addWidget(cb_text)

    cur_study_lang = i18n.get_study_lang()
    cb_localize = app_theme.make_wrap_checkbox(
        i18n.tr("enr_opt_localize", lname=i18n.get_lang_display_name(cur_study_lang)),
        card,
        checked=bool(default_localize),
    )
    c_lay.addWidget(cb_localize)

    start_hint = QLabel(i18n.tr("enr_scope"),card)
    start_hint.setWordWrap(True)
    start_hint.setObjectName("sqDlgSub")
    c_lay.addWidget(start_hint)
    scan_lbl = QLabel("", card)
    scan_lbl.setWordWrap(True)
    scan_lbl.setObjectName("sqDlgSub")
    c_lay.addWidget(scan_lbl)
    health = QPushButton(card)
    health.setObjectName("sqGhostBtn")
    health.setAutoDefault(False)
    health.hide()
    c_lay.addWidget(health, 0, Qt.AlignmentFlag.AlignLeading)

    pbar = QProgressBar(card)
    pbar.setMinimum(0)
    pbar.setMaximum(100)
    pbar.setValue(0)
    pbar.setTextVisible(False)
    pbar.setVisible(False)
    c_lay.addWidget(pbar)

    prog_lbl = QLabel("", card)
    prog_lbl.setTextFormat(Qt.TextFormat.PlainText)
    prog_lbl.setWordWrap(True)
    prog_lbl.setVisible(False)
    c_lay.addWidget(prog_lbl)

    root.addWidget(card)

    btn_row = QHBoxLayout()
    btn_row.setSpacing(8)
    rescan_btn = QPushButton(app_theme.qt_text(i18n.tr("enr_btn_rescan")), dlg)
    rescan_btn.setObjectName("sqGhostBtn")
    stop_btn = QPushButton(app_theme.qt_text(i18n.tr("enr_btn_stop")), dlg)
    stop_btn.setObjectName("sqSoftBtn")
    stop_btn.setVisible(False)
    start_btn = QPushButton(app_theme.qt_text(i18n.tr("enr_btn_start")), dlg)
    start_btn.setObjectName("sqPrimaryBtn")
    close_btn = QPushButton(app_theme.qt_text(i18n.tr("common_close")), dlg)
    close_btn.setObjectName("sqGhostBtn")

    choose_btn=QPushButton(i18n.tr("fill_pick"),dlg)
    choose_btn.setObjectName("sqSoftBtn")
    c_lay.insertWidget(c_lay.indexOf(pbar),choose_btn)
    btn_row.addWidget(rescan_btn)
    btn_row.addStretch(1)
    btn_row.addWidget(stop_btn)
    btn_row.addWidget(start_btn)
    btn_row.addWidget(close_btn)
    root.addLayout(btn_row)

    state: dict[str, Any] = {
        "plans": [],
        "running": False,
        "cancel_ev": threading.Event(),
        "closed": False,
        "scan_gen": 0,
        "snap_cache": {},
    }

    generation_stop = _stop_event
    retry_path = _retry_path(mw_ref, col)
    collection_key = str(getattr(col, "crt", "")) if retry_path else ""
    resume_btn = QPushButton(i18n.tr("fill_retry"), dlg)
    resume_btn.setObjectName("sqSoftBtn")
    resume_btn.hide()
    c_lay.insertWidget(c_lay.indexOf(pbar), resume_btn)

    def _scope():
        return [collection_key, int(scope_combo.currentData() or 0), i18n.get_study_lang(),
                cb_audio.isChecked(), cb_text.isChecked(), cb_localize.isChecked()]

    def _discard_retry():
        if retry_path and not generation_stop.is_set() and mw_ref.col is col:
            _drop_checkpoint(retry_path, state.get("checkpoint"), state.get("stamp"))
            state["checkpoint"] = None
        resume_btn.hide()

    def _details():
        generation = state["scan_gen"]
        ids = deck_health.details(dlg, state["report"])
        if ids and generation == state["scan_gen"] and not state["closed"]:
            _start_manual_run(ids)

    health.clicked.connect(_details)

    def _apply_scan_result(plans, stats, report, restored=None):
        if state["closed"] or getattr(mw_ref, "col", None) is not col:
            return
        stop_btn.hide()
        failed = [row for key in ("invalid", "missing") for row in report.get(key, ())
                  if row[0] in state.get("failed", set())]
        count = sum(map(len, report.values()))
        if failed:
            report["failed"] = failed
        state["report"] = report
        health.setText(f'{i18n.tr("health_title")} · {count}')
        health.setVisible(bool(count))
        health.setEnabled(True)
        state["plans"] = plans
        if restored is None:
            state["stamp"] = _retry_stamp(retry_path)
            restored = {} if state.get("finished") else _load_retry(retry_path, _scope(), plans)
        state["resume"] = restored
        resume_btn.setVisible(bool(state["resume"]))
        choose_btn.setEnabled(bool(plans))
        retry=state.get("retry_scope",{})
        state["retry_scope"]={p["nid"]:set(p["gaps"]) & retry[p["nid"]] for p in plans
                              if p["nid"] in retry and set(p["gaps"]) & retry[p["nid"]]}
        for nid in state["repairs"]:
            if "audio" in retry.get(nid,()):
                state["retry_scope"].setdefault(nid,set()).add("audio")
        if state.get("finished"):
            start_btn.setText(i18n.tr(("fill_retry" if state["retry_scope"] else "fill_more") if plans or state["retry_scope"] else "fill_done"))
        else:
            start_btn.setText(i18n.tr("enr_btn_start"))
        try:
            if stats["need_enrich"] > 0:
                loc_n = int(stats.get("need_localize", 0))
                if loc_n > 0 or cb_localize.isChecked():
                    scan_lbl.setText(
                        i18n.tr(
                            "enr_scan_summary_loc",
                            total=stats["total_notes"],
                            need=stats["need_enrich"],
                            aud=stats["missing_audio"],
                            mean=stats["missing_meaning"],
                            ex=stats["missing_example"],
                            loc=loc_n,
                        )
                    )
                else:
                    scan_lbl.setText(
                        i18n.tr(
                            "enr_scan_summary",
                            total=stats["total_notes"],
                            need=stats["need_enrich"],
                            aud=stats["missing_audio"],
                            mean=stats["missing_meaning"],
                            ex=stats["missing_example"],
                        )
                    )
                scan_lbl.setText(scan_lbl.text()+"\n"+i18n.tr("enr_more",
                    ipa=sum("phonetic" in row["gaps"] for row in plans),
                    orig=sum("meaning_en" in row["gaps"] for row in plans)))
                start_btn.setEnabled(not state["running"])
            elif int(stats.get("total_notes", 0)) <= 0:
                scan_lbl.setText(i18n.tr("enr_scan_empty"))
                start_btn.setEnabled(False)
            else:
                scan_lbl.setText(i18n.tr("health_scanned", n=stats["total_notes"]))
                start_btn.setEnabled(bool(state["retry_scope"]))
        except RuntimeError:
            pass

    def _run_scan(force_refresh: bool = False, preserve=False) -> None:
        if state["running"]:
            return
        cur_col = getattr(mw_ref, "col", None) if mw_ref is not None else None
        if state["closed"] or cur_col is not col or col is None:
            return
        if not preserve:
            state["failed"]=set()
            state["finished"]=False
            state["retry_scope"]={}
            prog_lbl.hide()
            pbar.hide()
        resume_btn.hide()
        choose_btn.setEnabled(False)
        state["plans"] = []
        health.hide()
        start_btn.setEnabled(False)
        report = {}
        repairs = {}
        state["repairs"] = repairs
        sel_did = int(scope_combo.currentData() or 0)
        inc_a = cb_audio.isChecked()
        inc_t = cb_text.isChecked()
        inc_l = cb_localize.isChecked()
        eff_study = i18n.get_study_lang()
        g_map = data_store.get_cached_gloss_map(eff_study, mw_ref=mw_ref) if inc_l else {}
        state["scan_gen"] = int(state["scan_gen"]) + 1
        my_gen = state["scan_gen"]

        if force_refresh:
            state["snap_cache"].clear()

        snap = state["snap_cache"].get(sel_did)
        if snap is None:
            try:
                media_dir = cur_col.media.dir() or ""
            except Exception:
                media_dir = ""
            nids = _query_deck_nids(cur_col, top_did=sel_did)
            snap = _build_scan_snapshot(cur_col, nids, media_dir=media_dir)
            state["snap_cache"] = {sel_did: snap}

        note_count = len(snap.get("note_rows") or ())
        taskman = getattr(mw_ref, "taskman", None) if mw_ref is not None else None
        # Offload larger deck scans to background thread so UI opens & switches instantaneously
        if taskman is not None and hasattr(taskman, "run_on_main") and note_count > 150:
            stop_btn.setEnabled(True)
            stop_btn.show()
            scan_lbl.setText(i18n.tr("enr_scanning"))
            def stale():
                return state["closed"] or state["scan_gen"] != my_gen or getattr(mw_ref,"col",None) is not col

            def progress(index, total):
                taskman.run_on_main(lambda: None if stale() else scan_lbl.setText(
                    f'{i18n.tr("enr_scanning")} {index} / {total}'))
            start_btn.setEnabled(False)

            scan_scope = _scope()
            restore = not state.get("finished")

            def _bg_scan(
                s_obj: dict[str, Any] = snap,
                g_id: int = my_gen,
                ia: bool = inc_a,
                it: bool = inc_t,
                il: bool = inc_l,
                sl: str = eff_study,
                gm: dict[str, dict[str, str]] = g_map,
            ) -> None:
                pl, st = _evaluate_scan_snapshot(
                    s_obj,
                    max_items=0,
                    include_audio=ia,
                    include_text=it,
                    include_localize=il,
                    study_lang=sl,
                    gloss_cache_map=gm, report=report, repairs=repairs, cancelled=stale, progress=progress,
                )

                stamp = _retry_stamp(retry_path)
                restored = _load_retry(retry_path, scan_scope, pl) if restore and not stale() else {}

                def _deliver() -> None:
                    if state["closed"] or state["scan_gen"] != g_id:
                        return
                    state["stamp"] = stamp
                    _apply_scan_result(pl, st, report, restored)

                try:
                    taskman.run_on_main(_deliver)
                except Exception:
                    diag.warn("scan.dispatch", error=True)

            def guarded_scan():
                try:
                    _bg_scan()
                except Exception:
                    diag.warn("scan.worker", error=True)
                    def failed_scan():
                        if not stale():
                            stop_btn.hide()
                            scan_lbl.setText(i18n.tr("enr_failed"))
                    taskman.run_on_main(failed_scan)
            threading.Thread(target=diag.bound(guarded_scan), name="AntiemptyDeckScanner", daemon=True).start()
            return

        plans, stats = _evaluate_scan_snapshot(
            snap,
            max_items=0,
            include_audio=inc_a,
            include_text=inc_t,
            include_localize=inc_l,
            study_lang=eff_study,
            gloss_cache_map=g_map, report=report, repairs=repairs,
        )
        _apply_scan_result(plans, stats, report)

    def _set_running_ui(active: bool) -> None:
        choose_btn.setEnabled(not active and bool(state["plans"]))
        health.setEnabled(not active)
        state["running"] = active
        scope_combo.setEnabled(not active)
        cb_audio.setEnabled(not active)
        cb_text.setEnabled(not active)
        cb_localize.setEnabled(not active)
        rescan_btn.setEnabled(not active)
        start_btn.setVisible(not active)
        stop_btn.setVisible(active)
        stop_btn.setEnabled(active)

    def resume():
        gen = state["scan_gen"]
        selected = state.get("resume", {})
        rows = [_row(p, k) for p in state["plans"] for k in sorted(selected.get(p["nid"], ()))]
        if not rows or state["running"] or generation_stop.is_set() or mw_ref.col is not col:
            return
        if not _preview_manual(dlg, rows, True):
            if not state["closed"] and gen == state["scan_gen"]:
                _discard_retry()
            return
        if gen == state["scan_gen"] and not state["closed"] and mw_ref.col is col:
            confirmed = {}
            for row in rows:
                if row["keep"]:
                    confirmed.setdefault(row["nid"], set()).add(row["key"])
            if confirmed:
                _start_manual_run(confirmed)

    resume_btn.clicked.connect(resume)

    def choose():
        gen=state["scan_gen"]
        rows=[_row(p,k) for p in state["plans"] for k in sorted(p["gaps"])]
        if rows and _preview_manual(dlg,rows,True) and gen==state["scan_gen"] and not state["closed"]:
            selected={}
            for row in rows:
                if row["keep"]:
                    selected.setdefault(row["nid"],set()).add(row["key"])
            _start_manual_run(selected)
    choose_btn.clicked.connect(choose)

    def _start_manual_run(ids=None) -> None:
        if generation_stop.is_set() or state["closed"]:
            return
        plans = list(state.get("plans") or ())
        if not isinstance(ids,(dict,set)) and state.get("retry_scope"):
            ids=state["retry_scope"]
        if isinstance(ids,dict):
            plans=[dict(p,gaps=ids[p["nid"]]) for p in plans if p["nid"] in ids]
            included={r["nid"] for r in plans}
            plans.extend(dict(p,gaps={"audio"}) for nid,p in state["repairs"].items()
                         if "audio" in ids.get(nid,()) and nid not in included)
        if isinstance(ids, set):
            plans = [dict(plan, gaps={"audio"}) for nid, plan in state["repairs"].items() if nid in ids]
        cur_col = getattr(mw_ref, "col", None) if mw_ref is not None else None
        if not plans or cur_col is None or cur_col is not col or state["running"]:
            _run_scan(True)
            return
        media_dir = ""
        try:
            media_dir = cur_col.media.dir() or ""
        except Exception:
            media_dir = ""

        by_nid={p["nid"]:p for p in plans}
        state["retry_scope"]={p["nid"]:set(p["gaps"]) for p in plans}
        state["finished"]=True
        prog_lbl.setStyleSheet("")
        cancel_ev = threading.Event()
        state["cancel_ev"] = cancel_ev
        _set_running_ui(True)
        total = len(plans)
        pbar.setMaximum(max(1, total))
        pbar.setValue(0)
        pbar.setVisible(True)
        prog_lbl.setVisible(True)

        taskman = getattr(mw_ref, "taskman", None)

        if not callable(getattr(taskman,"run_on_main",None)):
            _set_running_ui(False)
            prog_lbl.setText(i18n.tr("enr_failed"))
            return
        _post_main = taskman.run_on_main

        from aqt.qt import QTimer
        heartbeat = time.monotonic()
        eff_study_run = i18n.get_study_lang()
        resume_btn.hide()
        checkpoint_scope = _scope()
        with _retry_guard:
            state["checkpoint"] = cancel_ev
            if retry_path:
                _retry_owners[retry_path] = cancel_ev
                state["stamp"] = None

        def still_selected():
            return (_retry_owners.get(retry_path) is cancel_ev
                    and state.get("checkpoint") is cancel_ev and not generation_stop.is_set())

        previous=state.get("watchdog")
        if previous is not None:
            previous.stop()
            previous.deleteLater()
        watchdog = state["watchdog"] = QTimer(dlg)
        def current():
            return not state["closed"] and state["cancel_ev"] is cancel_ev and state["running"]
        def check_timeout():
            if not current():
                watchdog.stop()
            elif cancel_ev.is_set() or time.monotonic()-heartbeat >= _MANUAL_STALL_SECONDS:
                stopped = cancel_ev.is_set()
                cancel_ev.set()
                watchdog.stop()
                _set_running_ui(False)
                pbar.hide()
                start_btn.setText(i18n.tr("fill_retry"))
                prog_lbl.setText(i18n.tr("enr_prog_stopped",upd=0) if stopped else i18n.tr("enr_timeout"))
                start_btn.setEnabled(mw_ref.col is cur_col)
        watchdog.timeout.connect(check_timeout)
        watchdog.start(500)

        def _failed():
            if current():
                watchdog.stop()
                _set_running_ui(False)
                pbar.hide()
                start_btn.setText(i18n.tr("fill_retry"))
                prog_lbl.setText(i18n.tr("enr_failed"))
                start_btn.setEnabled(mw_ref.col is cur_col)

        def _worker() -> None:
            _save_retry(retry_path, checkpoint_scope, plans, still_selected, state)
            pending: list[tuple[dict[str, Any], dict[str, Any], str]] = []
            pending_gloss: dict[int, dict[str, str]] = {}
            last_progress = 0.0
            missing_audio = 0
            failures = set()
            nonlocal heartbeat
            consecutive = 0

            for idx, plan in enumerate(plans):
                if cancel_ev.is_set() or generation_stop.is_set() or mw_ref.col is not cur_col:
                    break
                word = str(plan.get("word") or "").strip()
                eff_lang = str(plan.get("lang") or "en")
                gaps: set[str] = set(plan.get("gaps") or ())
                note_gaps = gaps - {"localize"}
                lang_nm = str(languages.get_lang_meta(eff_lang).get("name") or eff_lang)

                heartbeat = time.monotonic()
                def _upd_prog(cur_i: int = idx, w_s: str = word, l_s: str = lang_nm) -> None:
                    if not current():
                        return
                    try:
                        pbar.setValue(cur_i)
                        prog_lbl.setText(i18n.tr("enr_prog_working", cur=cur_i+1, tot=total, w=w_s, lname=l_s))
                    except RuntimeError:
                        pass

                if idx == 0 or idx + 1 == total or heartbeat - last_progress >= 0.05:
                    _post_main(_upd_prog)
                    last_progress = heartbeat

                enriched = _lookup_plan_text(plan, note_gaps, eff_study_run, media_dir)

                audio_tag = ""
                audio_tier = ""
                if cancel_ev.is_set() or generation_stop.is_set() or mw_ref.col is not cur_col:
                    break
                if "audio" in note_gaps and media_dir:
                    audio_tag, audio_tier = download_best_audio(
                        word,
                        media_dir,
                        lang=eff_lang,
                        human_urls=list(enriched.get("human_audio_urls") or ()),
                        timeout_sec=4.0,
                    )

                if "audio" in note_gaps and not audio_tag:
                    failures.add(plan["nid"])
                    missing_audio += 1
                did_note_payload = bool(
                    audio_tag
                    or any(str(enriched.get(k) or "").strip() for k in ("meaning_cn", "phonetic_us", "meaning_en", "example_en", "example_cn"))
                )
                if did_note_payload and note_gaps:
                    pending.append((plan, enriched, audio_tag))

                if "localize" in gaps:
                    loc_m, loc_ex = localize_note_gloss(
                        word=word,
                        raw_meaning=str(plan.get("raw_meaning") or ""),
                        raw_ex_en=str(plan.get("existing_ex_en") or ""),
                        card_lang=eff_lang,
                        study_lang=eff_study_run,
                        timeout=3.2,
                    )
                    nid_i = int(plan.get("nid") or 0)
                    if nid_i > 0 and (loc_m or loc_ex):
                        pending_gloss[nid_i] = {
                            "meaning": loc_m,
                            "example_tr": loc_ex,
                            "src_hash": str(plan.get("src_hash") or ""),
                        }

                # Missing dictionary entries alone do not imply a network failure.
                if "audio" in gaps:
                    consecutive = 0 if audio_tag else consecutive + 1
                if consecutive >= 3:
                    missing_audio += sum("audio" in p["gaps"] for p in plans[idx+1:])
                    break
                local_hit = gaps == {"audio"} and audio_tier == "existing"
                if not local_hit and idx + 1 < total and not cancel_ev.is_set():
                    cancel_ev.wait(0.08)

            staged_notes,staged_lines,staged_originals=[],[],{}
            pending_map={p["nid"]:(p,r,tag) for p,r,tag in pending}
            def _finish_main(offset=0):
                if not current():
                    return
                watchdog.stop()
                defer=False
                try:
                    if mw_ref.col is not cur_col:
                        _failed()
                        return
                    if cancel_ev.is_set() or generation_stop.is_set():
                        prog_lbl.setText(i18n.tr("enr_prog_stopped",upd=0))
                        return
                    state["failed"] = failures
                    chunk=plans[offset:offset+64]
                    batch=[pending_map[p["nid"]] for p in chunk if p["nid"] in pending_map]
                    ns,ls,osrc=_stage_manual(cur_col,chunk,batch,pending_gloss)
                    staged_notes.extend(ns)
                    staged_lines.extend(ls)
                    staged_originals.update(osrc)
                    if offset+64<len(plans):
                        prog_lbl.setText(i18n.tr("enr_preview")+f"  {offset+64} / {total}")
                        defer=True
                        QTimer.singleShot(1,lambda:_finish_main(offset+64))
                        return
                    stop_btn.setEnabled(False)
                    notes,lines,originals=staged_notes,staged_lines,staged_originals
                    if lines and not _preview_manual(dlg,lines):
                        _discard_retry()
                        prog_lbl.setText(i18n.tr("enr_prog_stopped",upd=0))
                        return
                    if state["closed"] or cancel_ev.is_set() or generation_stop.is_set() or mw_ref.col is not cur_col:
                        return
                    notes,saved=_selected_changes(notes,lines,originals,pending_gloss)
                    prog_lbl.setText(i18n.tr("fill_saving"))
                    prog_lbl.repaint()
                    _commit_manual(cur_col,notes,{k:originals[k] for k in saved})
                    cache_failed=False
                    if pending_gloss:
                        cache_failed=data_store.set_cached_gloss_batch(eff_study_run,pending_gloss,mw_ref=mw_ref)!=len(pending_gloss)
                        if cache_failed:
                            saved={n.id for n in notes}
                    pbar.setValue(idx+1)
                    state["finished"]=True
                    for row in lines:
                        if not row["keep"]:
                            plan=by_nid.get(row["nid"])
                            if plan:
                                key="localize" if row["cache"] else next((k for k,v in plan.get("fmap",{}).items() if v==row["key"]),row["key"])
                                state["retry_scope"][row["nid"]].discard("audio" if key=="word" else key)
                    # Carry only untouched, unresolved items. A partial write changes
                    # the source digest and must be reviewed from a fresh scan.
                    remaining = [dict(p, gaps=state["retry_scope"][p["nid"]]) for p in plans
                                 if p["nid"] not in saved and state["retry_scope"].get(p["nid"])]
                    if remaining:
                        if len(remaining) < total or any(not row["keep"] for row in lines):
                            if len(remaining) > 150 and retry_path:
                                threading.Thread(target=diag.bound(_save_retry), name="AntiemptyRetry",
                                                 args=(retry_path, checkpoint_scope, remaining, still_selected, state),
                                                 daemon=True).start()
                            else:
                                _save_retry(retry_path, checkpoint_scope, remaining, still_selected, state)
                    else:
                        _discard_retry()
                    declined={r["nid"] for r in lines if not r["keep"]}-saved
                    message=i18n.tr("fill_result",n=len(saved),s=len(declined),f=total-len(saved)-len(declined))
                    pbar.hide()
                    if cache_failed:
                        message += "\n"+i18n.tr("enr_failed")
                    if missing_audio:
                        message += "\n"+i18n.tr("audio_incomplete",n=missing_audio)
                    if consecutive >= 3:
                        message += "\n"+i18n.tr("enr_timeout")
                    prog_lbl.setText(message)
                    tint="45,160,118" if saved and not missing_audio and not cache_failed and consecutive<3 else "218,146,45"
                    prog_lbl.setStyleSheet("font-weight: 600; padding: 10px; border-radius: 6px; background: rgba("+tint+",0.15);")
                    if saved and callable(on_done_cb):
                        QTimer.singleShot(0,on_done_cb)
                except Exception:
                    diag.warn("enrich.commit", error=True)
                    _failed()
                finally:
                    if not defer and not state["closed"]:
                        pbar.hide()
                        _set_running_ui(False)
                        if mw_ref.col is cur_col:
                            _run_scan(force_refresh=True,preserve=True)
            _post_main(_finish_main)

        def _guarded_worker():
            try:
                _worker()
            except Exception:
                diag.warn("enrich.manual")
                _post_main(_failed)
        threading.Thread(target=diag.bound(_guarded_worker), name="AntiemptyManualEnricher", daemon=True).start()

    def _stop_manual_run() -> None:
        if not state["running"]:
            state["scan_gen"] += 1
            stop_btn.hide()
            scan_lbl.setText(i18n.tr("enr_prog_stopped", upd=0))
            return
        _discard_retry()
        state["cancel_ev"].set()
        stop_btn.setEnabled(False)

    def _on_dialog_finished(_res: int = 0) -> None:
        state["closed"] = True
        state["cancel_ev"].set()

    qconnect(scope_combo.currentIndexChanged, lambda _i: _run_scan(False))
    qconnect(cb_audio.stateChanged, lambda _s: _run_scan(False))
    qconnect(cb_text.stateChanged, lambda _s: _run_scan(False))
    qconnect(cb_localize.stateChanged, lambda _s: _run_scan(False))
    qconnect(rescan_btn.clicked, lambda: _run_scan(True))
    qconnect(start_btn.clicked, _start_manual_run)
    qconnect(stop_btn.clicked, _stop_manual_run)
    qconnect(close_btn.clicked, dlg.accept)
    qconnect(dlg.finished, _on_dialog_finished)

    _run_scan()
    app_theme._polish_input_controls(dlg, app_theme.is_night_mode())
    dlg._sq_refs = {  # type: ignore[attr-defined]
        "resume_btn": resume_btn,
        "choose_btn": choose_btn,
        "scope_combo": scope_combo,
        "cb_audio": cb_audio,
        "cb_text": cb_text,
        "cb_localize": cb_localize,
        "health": health,
        "scan_lbl": scan_lbl,
        "start_btn": start_btn,
        "stop_btn": stop_btn,
        "rescan_btn": rescan_btn,
        "pbar": pbar,
        "prog_lbl": prog_lbl,
    }
    return dlg
