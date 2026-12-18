"""Natural multi-language TTS playback (en/es/fr/de/ru) with local MP3 cache."""

from __future__ import annotations

import hashlib
import html
import os
import re
import threading
import time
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
_YOUDAO_LE = {"en": "eng", "es": "es", "fr": "fr", "de": "de", "ru": "ru", "zh": "zh", "ja": "jap", "ko": "ko", "ar": "ar"}
_BAIDU_LAN = {"en": "en", "es": "spa", "fr": "fra", "de": "de", "ru": "ru", "zh": "zh", "ja": "jp", "ko": "kor", "ar": "ara"}
_HOST_COOLDOWN_UNTIL: dict[str, float] = {}
_HOST_COOLDOWN_SEC = 300.0


def _host_key(url: str) -> str:
    try:
        return urllib.parse.urlsplit(url).netloc.lower()
    except Exception:
        return ""


def _is_host_cooling_down(url: str) -> bool:
    hk = _host_key(url)
    return bool(hk and _HOST_COOLDOWN_UNTIL.get(hk, 0.0) > time.monotonic())


def _mark_host_failed(url: str) -> None:
    hk = _host_key(url)
    if hk:
        _HOST_COOLDOWN_UNTIL[hk] = time.monotonic() + _HOST_COOLDOWN_SEC


def _clean_sentence(text: str) -> str:
    txt = re.sub(r"\[(?:anki|sound):[^\]]+\]", "", text or "", flags=re.I)
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = html.unescape(txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    if len(txt) > 180:
        cut = txt[:180].rsplit(" ", 1)[0]
        txt = cut or txt[:180]
    return txt


def build_tts_urls(clean_text: str, lang: str = "en") -> list[str]:
    """Return ordered studio-grade TTS/pronunciation MP3 URLs for the target language."""
    eff_lang = lang if lang in languages.SUPPORTED_LANGS else "en"
    q = urllib.parse.quote(clean_text)
    tl = languages.get_tts_tl(eff_lang)
    le = _YOUDAO_LE.get(eff_lang, eff_lang)
    bd_lan = _BAIDU_LAN.get(eff_lang, "en")

    google_primary = f"https://translate.googleapis.com/translate_tts?client=gtx&ie=UTF-8&tl={urllib.parse.quote(tl)}&q={q}"
    google_alt = f"https://translate.google.com/translate_tts?client=tw-ob&ie=UTF-8&tl={urllib.parse.quote(tl)}&q={q}"
    youdao_cn = (
        f"https://dict.youdao.com/dictvoice?audio={q}&type=2"
        if eff_lang == "en"
        else f"https://dict.youdao.com/dictvoice?audio={q}&le={urllib.parse.quote(le)}"
    )
    baidu_cn = f"https://fanyi.baidu.com/gettts?lan={urllib.parse.quote(bd_lan)}&text={q}&spd=3&source=web"
    # Prefer domestic routes for Spanish. Keep alternate providers for regional failures.
    if eff_lang == "es":
        return [youdao_cn, baidu_cn, google_primary, google_alt]
    # For single/two-word English headwords, Youdao dictvoice type=2 serves real studio dictionary audio
    if eff_lang == "en" and 1 <= len(clean_text.split()) <= 2 and len(clean_text) <= 32:
        return [youdao_cn, google_primary, google_alt, baidu_cn]
    return [google_primary, google_alt, youdao_cn, baidu_cn]


def _is_valid_mp3_bytes(data: bytes) -> bool:
    """Verify downloaded audio bytes are actual MPEG/ID3 audio (reject HTML error pages/garbage)."""
    if not data or len(data) <= 500:
        return False
    if data[:3] == b"ID3":
        return True
    # Standard MPEG frame sync (11 set bits: 0xFF 0xE0..0xFF)
    if data[0] == 0xFF and (data[1] & 0xE0) == 0xE0:
        return True
    return False


def _is_valid_cached_mp3(path: str) -> bool:
    if not os.path.exists(path):
        return False
    try:
        if os.path.getsize(path) <= 500:
            return False
        with open(path, "rb") as fh:
            head = fh.read(4)
        return len(head) >= 3 and (head[:3] == b"ID3" or (head[0] == 0xFF and (head[1] & 0xE0) == 0xE0))
    except Exception:
        return False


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
    if _is_valid_cached_mp3(out_path):
        return out_path
    legacy_path = os.path.join(_CACHE_DIR, fname)
    if target_dir != _CACHE_DIR and _is_valid_cached_mp3(legacy_path):
        return legacy_path

    urls = build_tts_urls(clean, lang=eff_lang)
    # Try active hosts first, then cooling-down hosts as last resort
    ordered_urls = [u for u in urls if not _is_host_cooling_down(u)] + [u for u in urls if _is_host_cooling_down(u)]
    for url in ordered_urls:
        try:
            eff_to = min(timeout, 2.8) if "google" in _host_key(url) else timeout
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
            )
            with urllib.request.urlopen(req, timeout=eff_to) as resp:
                ct = str(resp.headers.get("Content-Type") or "").lower()
                if ct and ("text/" in ct or "html" in ct or "json" in ct):
                    continue
                data = resp.read(8 * 1024 * 1024 + 1)
                if len(data) > 8 * 1024 * 1024:
                    continue
            if _is_valid_mp3_bytes(data):
                tmp_path = f"{out_path}.tmp"
                with open(tmp_path, "wb") as fh:
                    fh.write(data)
                os.replace(tmp_path, out_path)
                return out_path
        except Exception:
            _mark_host_failed(url)
            continue
    return None


def _is_valid_audio_header(data: bytes) -> bool:
    """Validate common audio binary headers (MP3, OGG/Opus, WAV, FLAC, M4A/MP4, WebM, AAC)."""
    if not data or len(data) < 12:
        return False
    head_l = data[:16].lstrip().lower()
    if head_l.startswith((b"<html", b"<!doctype", b"<?xml", b"{", b"[")):
        return False
    if data[:3] == b"ID3" or (data[0] == 0xFF and (data[1] & 0xE0) == 0xE0):
        return True
    if data[:4] in (b"OggS", b"fLaC", b"ADIF"):
        return True
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return True
    if data[4:8] == b"ftyp":
        return True
    if data[:4] == b"\x1a\x45\xdf\xa3":
        return True
    return False


def is_valid_local_audio(path: str) -> bool:
    """Return True if local audio file exists, is non-trivial, and has a valid audio header."""
    if not path or not os.path.isfile(path):
        return False
    try:
        if os.path.getsize(path) <= 300:
            return False
        with open(path, "rb") as fh:
            head = fh.read(32)
        return _is_valid_audio_header(head)
    except Exception:
        return False


def _play_winmm_mci_async(path: str) -> bool:
    """Windows zero-dependency MCI audio fallback for .mp3/.wav if Anki's mpv.exe failed to launch."""
    if os.name != "nt" or not os.path.isfile(path):
        return False
    ext = os.path.splitext(path)[1].lower()
    if ext not in (".mp3", ".wav"):
        return False

    def _mci_worker() -> None:
        try:
            import ctypes

            winmm = ctypes.windll.winmm
            alias = f"sq_{abs(hash(path)) % 100000}_{int(time.time() * 1000) % 10000}"
            abs_p = os.path.abspath(path).replace('"', "")
            winmm.mciSendStringW("close all", None, 0, 0)
            rc = winmm.mciSendStringW(f'open "{abs_p}" type mpegvideo alias {alias}', None, 0, 0)
            if rc != 0 and ext == ".wav":
                rc = winmm.mciSendStringW(f'open "{abs_p}" type waveaudio alias {alias}', None, 0, 0)
            if rc == 0:
                winmm.mciSendStringW(f"play {alias} wait", None, 0, 0)
                winmm.mciSendStringW(f"close {alias}", None, 0, 0)
        except Exception:
            pass

    threading.Thread(target=_mci_worker, daemon=True).start()
    return True


def play_file_safe(path: str) -> bool:
    """Play a verified local audio file via Anki av_player, with Windows MCI fallback if mpv is unavailable."""
    if not is_valid_local_audio(path):
        return False
    try:
        import aqt.sound as aqt_sound

        av_player = getattr(aqt_sound, "av_player", None)
        players = list(getattr(av_player, "players", ()) or ()) if av_player is not None else []
        has_mpv = any("mpv" in type(p).__name__.lower() for p in players)
        broken_win_no_mpv = (os.name == "nt") and bool(players) and (not has_mpv)
        if av_player is not None and not broken_win_no_mpv:
            av_player.play_file(path)
            return True
        # Windows without active MPV (Anki fell back to unbundled mplayer -> silence): use built-in MCI!
        if os.name == "nt" and _play_winmm_mci_async(path):
            return True
        if av_player is not None:
            av_player.play_file(path)
            return True
    except Exception:
        if os.name == "nt":
            return _play_winmm_mci_async(path)
    return False


def play_local_or_tts(
    mw_ref: Any,
    file_path: str = "",
    fallback_text: str = "",
    lang: str = "en",
) -> bool:
    """Play verified local audio file if valid, otherwise automatically fall back to natural multi-source TTS."""
    if file_path and play_file_safe(file_path):
        return True
    if fallback_text and mw_ref is not None:
        speak_sentence_async(mw_ref, fallback_text, lang=lang)
        return True
    return False


def speak_sentence_async(mw_ref: Any, text: str, lang: str = "en") -> None:
    """Play cached natural audio immediately or fetch in background thread."""
    clean = _clean_sentence(text)
    if not clean or mw_ref is None:
        return

    eff_lang = lang if lang in languages.SUPPORTED_LANGS else "en"

    target_dir = data_store.resolve_cache_dir(mw_ref, legacy_cache_dir=_CACHE_DIR)
    key = hashlib.sha1(clean.lower().encode("utf-8")).hexdigest()[:16]
    fname = f"{eff_lang}_{key}.mp3"
    cached = os.path.join(target_dir, fname)
    if _is_valid_cached_mp3(cached):
        play_file_safe(cached)
        return
    legacy_cached = os.path.join(_CACHE_DIR, fname)
    if target_dir != _CACHE_DIR and _is_valid_cached_mp3(legacy_cached):
        play_file_safe(legacy_cached)
        return

    origin = getattr(mw_ref, "col", None)
    reviewer = getattr(mw_ref, "reviewer", None)
    question = getattr(reviewer, "card", None) if getattr(mw_ref, "state", "") == "review" else None

    def _worker() -> None:
        mp3 = fetch_sentence_mp3(clean, cache_dir=target_dir, lang=eff_lang)

        def _on_main() -> None:
            if getattr(mw_ref, "col", None) is not origin:
                return
            if question is not None and (getattr(mw_ref, "state", "") != "review"
                    or getattr(getattr(mw_ref, "reviewer", None), "card", None) is not question):
                return
            if mp3:
                play_file_safe(mp3)
            else:
                app_theme.show_toast(i18n.tr("tts_offline_msg"), period=1800, kind="warn")

        try:
            taskman = getattr(mw_ref, "taskman", None)
            if taskman is not None and hasattr(taskman, "run_on_main"):
                taskman.run_on_main(_on_main)
        except Exception:
            pass

    threading.Thread(target=_worker, daemon=True).start()
