"""Local diagnostics. Fixed event IDs only, never messages, paths or tracebacks."""
from __future__ import annotations

import json
import os
import sys
import threading
import time
from functools import wraps
from pathlib import Path

_LIMIT = 1024 * 1024
_LOCK = threading.Lock()
_session = None
_worker = threading.local()
_last = {}
_EVENTS = frozenset("""
audio.cache_read audio.cache_write audio.decoder audio.directory audio.dispatch
audio.download_cache audio.invalid audio.mci audio.play audio.unavailable backup.dispatch
backup.invalid backup.operation backup.worker browser.mastery browser.mistakes
browser.preferences browser.update_note enrich.add_note enrich.callback enrich.commit
enrich.dispatch enrich.manual enrich.sources enrich.worker enrich.write gloss.directory
gloss.read gloss.write history.read history.record history.source history.write mastery.fields
mastery.invalid mastery.quiz_card mastery.read mastery.write profile.roles quiz.invalid
quiz.write retry.read retry.remove retry.write review.after_grade review.history review.result
review.submit review.tag scan.decks scan.dispatch scan.fields scan.models scan.notes scan.worker
schedule.before_grade schedule.lookup schedule.weight settings.read settings.write stats.read stats.vocab
stats.write storage.directory storage.legacy storage.profile storage.publish
translations.directory translations.read translations.write
""".split())


def open_profile(host):
    """Called only from the profile-open hook. No fallback to shared storage."""
    global _session
    close_profile()
    try:
        folder = Path(host.pm.profileFolder())
        if folder.is_absolute() and folder.is_dir():
            with _LOCK:
                _session = (folder / "sequoia_data" / "logs" / "desk.jsonl", object())
    except Exception:
        return


def close_profile(*_args):
    global _session
    with _LOCK:
        _session = None
        _last.clear()


def bound(fn):
    """A late worker can never log into the next profile, even on reopening."""
    origin = getattr(_worker, "origin", _session)

    @wraps(fn)
    def call(*args, **kwargs):
        previous = getattr(_worker, "origin", None)
        inherited = hasattr(_worker, "origin")
        _worker.origin = origin
        try:
            return fn(*args, **kwargs)
        finally:
            if inherited:
                _worker.origin = previous
            else:
                del _worker.origin
    return call


def warn(event, *, error=False):
    try:
        session = _session
        if session is None or event not in _EVENTS:
            return
        if getattr(_worker, "origin", session) is not session:
            return
        exc = sys.exception()
        # No dynamic exception labels or arguments from user templates.
        kind = next((t.__name__ for t in (PermissionError, FileNotFoundError, OSError,
                    ValueError, TypeError, KeyError, RuntimeError, Exception)
                     if isinstance(exc, t)), "invalid")
        now = time.monotonic()
        with _LOCK:
            if session is not _session:
                return
            key = event, kind
            if now - _last.get(key, -10.0) < 5:
                return
            _last[key] = now
            record = dict(utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                          level="error" if error else "warn", event=event, kind=kind)
            line = (json.dumps(record, separators=(",", ":")) + "\n").encode("ascii")
            path = session[0]
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists() and path.stat().st_size + len(line) > _LIMIT:
                os.replace(path, path.with_suffix(".jsonl.1"))
            with path.open("ab") as out:
                out.write(line)
    except Exception:
        # Logging is best effort, including during shutdown or disk exhaustion.
        return
