"""Natural multi-language TTS playback (en/es/fr/de/ru) with local MP3 cache."""

from __future__ import annotations

import hashlib
import html
import os
import re
import threading
import urllib.parse
import urllib.request
from typing import Any

if __package__:
    from . import app_theme, data_store, i18n, languages
else:
    import app_theme
    import data_store
    import i18n
    import languages

_CACHE_DIR = os.path.join(os.path.dirname(__file__), "_tts_cache")
_YOUDAO_LE = {"en": "eng", "es": "es", "fr": "fr", "de": "de", "ru": "ru"}


def _clean_sentence(text: str) -> str:
    txt = re.sub(r"\[anki:[^\]]+\]", "", text or "")
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = html.unescape(txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    if len(txt) > 180:
        cut = txt[:180].rsplit(" ", 1)[0]
        txt = cut or txt[:180]
    return txt


def build_tts_urls(clean_text: str, lang: str = "en") -> list[str]:
    """Return ordered TTS MP3 URLs: Youdao (China direct) first, Google Translate fallback."""
    eff_lang = lang if lang in languages.SUPPORTED_LANGS else "en"
    q = urllib.parse.quote(clean_text)
    if eff_lang == "en":
        primary = f"https://dict.youdao.com/dictvoice?audio={q}&type=2"
    else:
        le = _YOUDAO_LE.get(eff_lang, eff_lang)
        primary = f"https://dict.youdao.com/dictvoice?audio={q}&le={urllib.parse.quote(le)}"
    tl = languages.get_tts_tl(eff_lang)
    fallback = f"https://translate.googleapis.com/translate_tts?client=gtx&ie=UTF-8&tl={urllib.parse.quote(tl)}&q={q}"
    return [primary, fallback]


def fetch_sentence_mp3(
    text: str,
    cache_dir: str | None = None,
    timeout: float = 5.0,
    lang: str = "en",
) -> str | None:
    """Download or retrieve cached natural MP3 for an en/es/fr/de/ru word or sentence."""
    clean = _clean_sentence(text)
    if not clean:
        return None
    eff_lang = lang if lang in languages.SUPPORTED_LANGS else "en"
    target_dir = cache_dir if cache_dir else data_store.resolve_cache_dir(legacy_cache_dir=_CACHE_DIR)
    os.makedirs(target_dir, exist_ok=True)
    key = hashlib.sha1(clean.lower().encode("utf-8")).hexdigest()[:16]
    fname = f"{eff_lang}_{key}.mp3"
    out_path = os.path.join(target_dir, fname)
    if os.path.exists(out_path) and os.path.getsize(out_path) > 500:
        return out_path
    legacy_path = os.path.join(_CACHE_DIR, fname)
    if target_dir != _CACHE_DIR and os.path.exists(legacy_path) and os.path.getsize(legacy_path) > 500:
        return legacy_path

    for url in build_tts_urls(clean, lang=eff_lang):
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
            if len(data) > 500:
                tmp_path = f"{out_path}.tmp"
                with open(tmp_path, "wb") as fh:
                    fh.write(data)
                os.replace(tmp_path, out_path)
                return out_path
        except Exception:
            continue
    return None


def speak_sentence_async(mw_ref: Any, text: str, lang: str = "en") -> None:
    """Play cached natural audio immediately or fetch in background thread."""
    clean = _clean_sentence(text)
    if not clean or mw_ref is None:
        return

    eff_lang = lang if lang in languages.SUPPORTED_LANGS else "en"
    try:
        from aqt.sound import av_player
    except Exception:
        return

    target_dir = data_store.resolve_cache_dir(mw_ref, legacy_cache_dir=_CACHE_DIR)
    key = hashlib.sha1(clean.lower().encode("utf-8")).hexdigest()[:16]
    fname = f"{eff_lang}_{key}.mp3"
    cached = os.path.join(target_dir, fname)
    if os.path.exists(cached) and os.path.getsize(cached) > 500:
        av_player.play_file(cached)
        return
    legacy_cached = os.path.join(_CACHE_DIR, fname)
    if target_dir != _CACHE_DIR and os.path.exists(legacy_cached) and os.path.getsize(legacy_cached) > 500:
        av_player.play_file(legacy_cached)
        return

    def _worker() -> None:
        mp3 = fetch_sentence_mp3(clean, cache_dir=target_dir, lang=eff_lang)

        def _on_main() -> None:
            if mp3:
                av_player.play_file(mp3)
            else:
                app_theme.show_toast(i18n.tr("tts_offline_msg"), period=1800, kind="warn")

        try:
            taskman = getattr(mw_ref, "taskman", None)
            if taskman is not None and hasattr(taskman, "run_on_main"):
                taskman.run_on_main(_on_main)
        except Exception:
            pass

    threading.Thread(target=_worker, daemon=True).start()
