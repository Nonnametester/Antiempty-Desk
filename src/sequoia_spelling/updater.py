"""Reversible official-update guard, remote OTA manifest & local .zip updater for Antiempty Desk."""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import tempfile
import shutil
import threading
import urllib.request
import zipfile
from typing import Any, Callable

from aqt.qt import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    Qt,
    qconnect,
)

if __package__:
    from . import app_theme, i18n
else:
    import app_theme
    import i18n

ADDON_DIR = os.path.dirname(__file__)

_ALLOWED_SUFFIXES = (".py", ".dic", ".png", ".ico")
_ALLOWED_EXACT = frozenset({"manifest.json", "config.json", "CHANGELOG.txt"})
_PROTECTED_NAMES = frozenset(
    {
        "meta.json",
        "stats.json",
        "proficiency.json",
        "quiz_history.json",
        "study_history.json",
        "gloss_cache.json",
        "ui_i18n_cache.json",
        "custom_copy.json",
    }
)


def parse_version(version_str: str) -> tuple[int, ...]:
    """Parse semantic version string like 'v1.2.3' into an integer tuple."""
    nums = [int(x) for x in re.findall(r"\d+", str(version_str or ""))]
    return tuple(nums) if nums else (0,)


def get_local_changelog(addon_dir: str | None = None) -> str:
    """Read editable release notes from CHANGELOG.txt (or optional manifest.json['changelog'])."""
    base = addon_dir or ADDON_DIR
    cl_path = os.path.join(base, "CHANGELOG.txt")
    try:
        if os.path.isfile(cl_path):
            with open(cl_path, "r", encoding="utf-8") as fh:
                txt = fh.read().strip()
            if txt:
                return txt
    except Exception:
        pass
    m_path = os.path.join(base, "manifest.json")
    try:
        with open(m_path, "r", encoding="utf-8") as fh:
            txt = str(json.load(fh).get("changelog") or "").strip()
        if txt:
            return txt
    except Exception:
        pass
    return ""


def get_local_version(addon_dir: str | None = None) -> str:
    """Return local version from manifest.json (defaults to '1.0.0')."""
    base = addon_dir or ADDON_DIR
    m_path = os.path.join(base, "manifest.json")
    try:
        with open(m_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        ver = str(data.get("version") or "").strip()
        if ver:
            return ver
    except Exception:
        pass
    return "1.0.0"


def _is_official_blocked(get_cfg_fn: Callable[[], dict[str, Any]]) -> bool:
    try:
        cfg = get_cfg_fn()
        return bool(cfg.get("block_official_updates", True))
    except Exception:
        return True


def install_official_update_guard(get_cfg_fn: Callable[[], dict[str, Any]]) -> None:
    """Reversibly silence Anki official app & add-on update prompts when block_official_updates=True."""
    try:
        import aqt.update as aqt_update

        if not getattr(aqt_update, "_sq_guard_installed", False):
            orig_check = aqt_update.check_for_update

            def _guarded_check(*args: Any, **kwargs: Any) -> Any:
                if _is_official_blocked(get_cfg_fn):
                    return None
                return orig_check(*args, **kwargs)

            aqt_update.check_for_update = _guarded_check
            aqt_update._sq_guard_installed = True  # type: ignore[attr-defined]
    except Exception:
        pass

    try:
        import aqt.addons as aqt_addons

        if not getattr(aqt_addons, "_sq_guard_installed", False):
            orig_addons_check = aqt_addons.check_and_prompt_for_updates

            def _guarded_addons_check(*args: Any, **kwargs: Any) -> Any:
                if _is_official_blocked(get_cfg_fn):
                    return None
                return orig_addons_check(*args, **kwargs)

            aqt_addons.check_and_prompt_for_updates = _guarded_addons_check
            aqt_addons._sq_guard_installed = True  # type: ignore[attr-defined]
    except Exception:
        pass

    try:
        from aqt.main import AnkiQt

        if not getattr(AnkiQt, "_sq_update_guard_installed", False):
            orig_setup = AnkiQt.setup_auto_update
            orig_maybe = AnkiQt.maybe_check_for_addon_updates

            def _guarded_setup(self_qt: Any, *args: Any, **kwargs: Any) -> Any:
                if _is_official_blocked(get_cfg_fn):
                    return None
                return orig_setup(self_qt, *args, **kwargs)

            def _guarded_maybe(self_qt: Any, *args: Any, **kwargs: Any) -> Any:
                if _is_official_blocked(get_cfg_fn):
                    return None
                return orig_maybe(self_qt, *args, **kwargs)

            AnkiQt.setup_auto_update = _guarded_setup  # type: ignore[method-assign]
            AnkiQt.maybe_check_for_addon_updates = _guarded_maybe  # type: ignore[method-assign]
            AnkiQt._sq_update_guard_installed = True  # type: ignore[attr-defined]
    except Exception:
        pass


def sync_official_update_policy(
    mw_ref: Any,
    block_official: bool,
    addons_root: str | None = None,
) -> None:
    """Persist official update policy in pm.meta['updates'] and bundled FSRS Helper meta.json."""
    if mw_ref is not None:
        pm = getattr(mw_ref, "pm", None)
        meta = getattr(pm, "meta", None) if pm is not None else None
        if isinstance(meta, dict):
            meta["updates"] = not block_official

    root = addons_root or os.path.dirname(ADDON_DIR)
    helper_meta = os.path.join(root, "759844606", "meta.json")
    if os.path.isfile(helper_meta):
        try:
            with open(helper_meta, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                desired = not block_official
                if data.get("update_enabled") is not desired:
                    data["update_enabled"] = desired
                    tmp = f"{helper_meta}.tmp"
                    with open(tmp, "w", encoding="utf-8") as fh:
                        json.dump(data, fh, ensure_ascii=False)
                    os.replace(tmp, helper_meta)
        except Exception:
            pass


DEFAULT_UPDATE_MANIFEST_URL = (
    "https://github.com/Nonnametester/Antiempty-Desk/releases/latest/download/version.json"
)
_GITHUB_MIRROR_PREFIXES: tuple[str, ...] = (
    "https://gh-proxy.com/",
    "https://gh-proxy.org/",
    "https://hk.gh-proxy.com/",
    "https://ghfast.top/",
)


def expand_candidate_urls(url: str) -> list[str]:
    """Expand URL with priority: user custom URL -> official GitHub -> China-direct mirrors."""
    clean = str(url or "").strip() or DEFAULT_UPDATE_MANIFEST_URL
    if clean.startswith("file://"):
        return [clean]
    if not (clean.startswith("https://") or clean.startswith("http://")):
        return []

    gh_canonical = ""
    for marker in ("https://github.com/", "https://raw.githubusercontent.com/"):
        idx = clean.find(marker)
        if idx >= 0:
            gh_canonical = clean[idx:]
            break
    if not gh_canonical:
        if clean.lower().endswith(".json"):
            cands_alt = [clean, DEFAULT_UPDATE_MANIFEST_URL]
            for pfx in _GITHUB_MIRROR_PREFIXES:
                m_url = pfx + DEFAULT_UPDATE_MANIFEST_URL
                if m_url not in cands_alt:
                    cands_alt.append(m_url)
            return cands_alt
        return [clean]

    cands: list[str] = []
    # 1. If user explicitly entered a custom mirror/URL different from canonical, try it first;
    #    always try official GitHub BEFORE falling back to built-in China-direct mirrors.
    if clean == gh_canonical:
        cands.append(gh_canonical)
    else:
        cands.append(clean)
        if gh_canonical not in cands:
            cands.append(gh_canonical)
    for pfx in _GITHUB_MIRROR_PREFIXES:
        m_url = pfx + gh_canonical
        if m_url not in cands:
            cands.append(m_url)
    return cands


def resolve_effective_update_url(cfg: dict[str, Any] | None = None, override_url: str | None = None) -> str:
    """Return user's custom update URL if configured, otherwise the built-in official GitHub URL."""
    raw = override_url if override_url is not None else str((cfg or {}).get("update_manifest_url") or "")
    return raw.strip() or DEFAULT_UPDATE_MANIFEST_URL


def fetch_update_manifest(manifest_url: str, timeout: float = 6.0) -> dict[str, Any] | None:
    """Fetch remote version.json manifest safely with automatic multi-mirror fallback."""
    cands = expand_candidate_urls(manifest_url)
    if not cands:
        return None
    for cand_url in cands:
        try:
            req = urllib.request.Request(
                cand_url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AntiemptyDesk/1.0"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8")
            data = json.loads(raw)
            if isinstance(data, dict) and str(data.get("version") or "").strip():
                data["_source_url"] = cand_url
                return data
        except Exception:
            continue
    return None


def check_for_updates_async(
    mw_ref: Any,
    manifest_url: str,
    on_result_cb: Callable[[dict[str, Any] | None], None],
    addon_dir: str | None = None,
) -> None:
    """Silently check remote version.json in a background thread and notify main thread."""
    url = str(manifest_url or "").strip()
    if not url:
        return

    local_ver = get_local_version(addon_dir)

    def _worker() -> None:
        manifest = fetch_update_manifest(url)
        update_info: dict[str, Any] | None = None
        if manifest is not None:
            remote_ver = str(manifest.get("version") or "").strip()
            if parse_version(remote_ver) > parse_version(local_ver):
                update_info = manifest

        def _on_main() -> None:
            on_result_cb(update_info)

        taskman = getattr(mw_ref, "taskman", None) if mw_ref is not None else None
        if taskman is not None and hasattr(taskman, "run_on_main"):
            taskman.run_on_main(_on_main)
        else:
            _on_main()

    threading.Thread(target=_worker, daemon=True).start()


def _is_safe_rel_path(rel: str) -> bool:
    if not rel or rel.startswith("/") or rel.startswith("\\"):
        return False
    if re.match(r"^[A-Za-z]:", rel):
        return False
    norm = rel.replace("\\", "/")
    parts = [p for p in norm.split("/") if p]
    if not parts or any(p in (".", "..") for p in parts):
        return False
    return True


def _is_allowed_update_file(rel: str) -> bool:
    norm = rel.replace("\\", "/")
    base = norm.split("/")[-1]
    if base in _PROTECTED_NAMES or "_tts_cache" in norm or "__pycache__" in norm:
        return False
    if norm in _ALLOWED_EXACT:
        return True
    return norm.endswith(_ALLOWED_SUFFIXES)


_update_lock = threading.Lock()


def apply_update_zip(
    zip_bytes: bytes,
    expected_sha256: str = "",
    addon_dir: str | None = None,
) -> tuple[bool, str]:
    with _update_lock:
        try:
            return _apply_update(zip_bytes, expected_sha256, addon_dir)
        except Exception as exc:
            return False, i18n.tr("upd_err_read", err=str(exc))


def _install_checked(target: str, files: list[tuple[str, bytes]]) -> None:
    """Stage on the same volume. Restore already replaced files on a write failure."""
    folder = tempfile.mkdtemp(prefix=".sq-update-", dir=target)
    done: list[tuple[str, str | None]] = []
    keep = False
    try:
        prepared = []
        for idx, (name, content) in enumerate(sorted(files, key=lambda entry: entry[0] == "manifest.json")):
            dest = os.path.join(target, name)
            src = os.path.join(folder, str(idx))
            with open(src, "wb") as out:
                out.write(content)
            old = shutil.copy2(dest, src + ".old") if os.path.exists(dest) else None
            prepared.append((src, dest, old))
        for src, dest, old in prepared:
            os.replace(src, dest)
            done.append((dest, old))
    except Exception:
        for dest, old in reversed(done):
            try:
                if old is None:
                    os.unlink(dest)
                else:
                    os.replace(old, dest)
            except OSError:
                keep = True
        if keep:
            raise OSError(f"Recovery files: {folder}")
        raise
    finally:
        if not keep:
            shutil.rmtree(folder, ignore_errors=True)


def _apply_update(
    zip_bytes: bytes,
    expected_sha256: str = "",
    addon_dir: str | None = None,
) -> tuple[bool, str]:
    """Verify SHA256, validate syntax of all Python files, and atomically update plugin code only."""
    target_dir = addon_dir or ADDON_DIR
    if not zip_bytes:
        return False, i18n.tr("upd_err_empty")

    exp_hash = str(expected_sha256 or "").strip().lower()
    if exp_hash:
        actual_hash = hashlib.sha256(zip_bytes).hexdigest().lower()
        if actual_hash != exp_hash:
            return False, i18n.tr("upd_err_sha")

    try:
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes), "r")
    except Exception as exc:
        return False, i18n.tr("upd_err_zip", err=exc)

    with zf:
        raw_entries: list[tuple[str, bytes]] = []
        seen: set[str] = set()
        for info in zf.infolist():
            if info.is_dir():
                continue
            raw_name = info.filename.replace("\\", "/")
            if raw_name.startswith("./"):
                raw_name = raw_name[2:]
            if not _is_safe_rel_path(raw_name):
                return False, i18n.tr("upd_err_unsafe", p=info.filename)
            if raw_name.casefold() in seen or ":" in raw_name:
                return False, i18n.tr("upd_err_unsafe", p=raw_name)
            seen.add(raw_name.casefold())
            if _is_allowed_update_file(raw_name.rsplit("/", 1)[-1]):
                raw_entries.append((raw_name, zf.read(info)))

        if not raw_entries:
            return False, i18n.tr("upd_err_no_files")

        # Strip single top-level wrapper folder (e.g. sequoia_spelling/) if all entries share it
        first_segs = {name.split("/", 1)[0] for name, _ in raw_entries if "/" in name}
        all_have_slash = all("/" in name for name, _ in raw_entries)
        strip_prefix = ""
        if all_have_slash and len(first_segs) == 1:
            strip_prefix = next(iter(first_segs)) + "/"

        staged: list[tuple[str, bytes]] = []
        for raw_name, content in raw_entries:
            rel = raw_name[len(strip_prefix) :] if strip_prefix else raw_name
            if "/" in rel or not _is_safe_rel_path(rel):
                return False, i18n.tr("upd_err_unsafe", p=rel)
            if not _is_allowed_update_file(rel):
                continue
            if rel.endswith(".py"):
                try:
                    compile(content.decode("utf-8"), rel, "exec")
                except Exception as exc:
                    return False, i18n.tr("upd_err_syntax", f=rel, err=exc)
            if rel in {"manifest.json", "config.json"}:
                obj = json.loads(content.decode("utf-8-sig"))
                if not isinstance(obj, dict) or (rel == "manifest.json" and not obj.get("version")):
                    return False, i18n.tr("upd_err_read", err=rel)
            staged.append((rel, content))

        if not staged:
            return False, i18n.tr("upd_err_no_code")

        _install_checked(target_dir, staged)

    new_ver = get_local_version(target_dir)
    return True, i18n.tr("upd_ok_applied", v=new_ver, n=len(staged))


def download_and_apply_update(
    manifest: dict[str, Any],
    timeout: float = 20.0,
    addon_dir: str | None = None,
) -> tuple[bool, str]:
    """Download remote update zip listed in manifest (with multi-mirror fallback & SHA-256 verification) and apply safely."""
    url = str(manifest.get("download_url") or manifest.get("url") or "").strip()
    if not url:
        return False, i18n.tr("upd_err_no_url")
    sha = str(manifest.get("sha256") or "").strip().lower()

    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        return False, i18n.tr("upd_err_sha")

    # Resolve relative download_url (e.g. "update_v1.0.1.zip") against the manifest's actual source URL
    src_url = str(manifest.get("_source_url") or "").strip()
    if src_url and not (url.startswith("https://") or url.startswith("http://") or url.startswith("file://")):
        base_dir = src_url.rsplit("/", 1)[0]
        url = f"{base_dir}/{url.lstrip('/')}"

    raw_urls: list[str] = [url]
    extra = manifest.get("fallback_urls")
    if isinstance(extra, list):
        for u in extra:
            us = str(u or "").strip()
            if us and us not in raw_urls:
                raw_urls.append(us)

    cand_urls: list[str] = []
    for u in raw_urls:
        for cu in expand_candidate_urls(u):
            if cu not in cand_urls:
                cand_urls.append(cu)
    if not cand_urls:
        return False, i18n.tr("upd_err_no_url")

    last_err: Exception | str = "network error"
    for cand_url in cand_urls:
        try:
            req = urllib.request.Request(
                cand_url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AntiemptyDesk/1.0"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
            if not data:
                last_err = "empty response"
                continue
            if sha and hashlib.sha256(data).hexdigest().lower() != sha:
                last_err = "sha256 mismatch from mirror"
                continue
            return apply_update_zip(data, expected_sha256=sha, addon_dir=addon_dir)
        except Exception as exc:
            last_err = exc
            continue
    return False, i18n.tr("upd_err_dl", err=last_err)


def build_update_dialog(
    parent: Any,
    cfg: dict[str, Any],
    pending_update: dict[str, Any] | None = None,
    mw_ref: Any = None,
    override_url: str | None = None,
) -> QDialog:
    """Build native Light/Dark OTA + local .zip updater dialog with clear status and Toast feedback."""
    dlg = QDialog(parent)
    dlg.setWindowTitle(i18n.tr("upd_win_title"))
    dlg.setMinimumWidth(560)
    if i18n.is_rtl():
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app_theme.apply_dialog_theme(dlg)

    root = QVBoxLayout(dlg)
    root.setContentsMargins(20, 18, 20, 16)
    root.setSpacing(12)

    local_ver = get_local_version()
    title_lbl = QLabel(i18n.tr("upd_title"), dlg)
    title_lbl.setObjectName("sqDlgTitle")
    root.addWidget(title_lbl)

    card = QFrame(dlg)
    card.setObjectName("sqCard")
    c_lay = QVBoxLayout(card)
    c_lay.setContentsMargins(16, 14, 16, 14)
    c_lay.setSpacing(10)

    ver_lbl = QLabel(i18n.tr("upd_local_ver", v=local_ver), card)
    ver_lbl.setObjectName("sqSecTitle")
    c_lay.addWidget(ver_lbl)

    status_lbl = QLabel("", card)
    status_lbl.setObjectName("sqDlgSub")
    status_lbl.setWordWrap(True)
    c_lay.addWidget(status_lbl)

    notes_edit = QTextEdit(card)
    notes_edit.setReadOnly(True)
    notes_edit.setMinimumHeight(240)
    notes_edit.setMaximumHeight(320)
    c_lay.addWidget(notes_edit)
    root.addWidget(card)

    btn_row = QHBoxLayout()
    btn_row.setSpacing(8)
    check_btn = QPushButton(app_theme.qt_text(i18n.tr("upd_btn_check")), dlg)
    check_btn.setObjectName("sqPrimaryBtn")
    apply_btn = QPushButton(app_theme.qt_text(i18n.tr("upd_btn_apply")), dlg)
    apply_btn.setObjectName("sqPrimaryBtn")
    local_zip_btn = QPushButton(app_theme.qt_text(i18n.tr("upd_btn_local")), dlg)
    local_zip_btn.setObjectName("sqSoftBtn")
    close_btn = QPushButton(app_theme.qt_text(i18n.tr("common_close")), dlg)
    close_btn.setObjectName("sqGhostBtn")
    for b in (check_btn, apply_btn, local_zip_btn, close_btn):
        b.setAutoDefault(False)
        b.setDefault(False)
    btn_row.addWidget(check_btn)
    btn_row.addWidget(apply_btn)
    btn_row.addWidget(local_zip_btn)
    btn_row.addStretch(1)
    btn_row.addWidget(close_btn)
    root.addLayout(btn_row)

    state: dict[str, Any] = {"manifest": pending_update, "last_kind": "muted", "closed": False}
    qconnect(dlg.finished, lambda _r=0: state.__setitem__("closed", True))
    url_configured = (
        override_url if override_url is not None else str(cfg.get("update_manifest_url") or "")
    ).strip()

    def _set_status(msg: str, kind: str = "muted") -> None:
        state["last_kind"] = kind
        weight = "600" if kind in ("ok", "warn", "err", "accent") else "500"
        status_lbl.setStyleSheet(f"color: {app_theme.status_color(kind)}; font-size: 12.5px; font-weight: {weight};")
        status_lbl.setText(msg)

    def _render_state(custom_msg: str | None = None, custom_kind: str = "muted") -> None:
        m = state.get("manifest")
        if m:
            r_ver = str(m.get("version") or "").strip()
            has_dl = bool(str(m.get("download_url") or m.get("url") or "").strip())
            _set_status(custom_msg or i18n.tr("upd_found", r=r_ver), custom_kind if custom_msg else "ok")
            notes = str(
                m.get("changelog")
                or m.get("notes")
                or get_local_changelog()
                or i18n.get_software_intro_text()
            ).strip()
            notes_edit.setPlainText(notes)
            apply_btn.setVisible(has_dl)
            apply_btn.setEnabled(has_dl)
            check_btn.setObjectName("sqGhostBtn")
        else:
            if custom_msg:
                _set_status(custom_msg, custom_kind)
            elif not url_configured:
                _set_status(i18n.tr("upd_no_url"), "muted")
            else:
                _set_status(i18n.tr("upd_is_latest", v=local_ver), "ok")
            notes_edit.setPlainText(get_local_changelog() or i18n.get_software_intro_text())
            apply_btn.setVisible(False)
            apply_btn.setEnabled(False)
            check_btn.setObjectName("sqPrimaryBtn")
        st = check_btn.style()
        if st is not None:
            st.unpolish(check_btn)
            st.polish(check_btn)

    def _run_on_ui(fn: Callable[[], None]) -> None:
        tm = getattr(mw_ref, "taskman", None) if mw_ref is not None else None
        if tm is not None and hasattr(tm, "run_on_main"):
            tm.run_on_main(fn)
        else:
            fn()

    def _on_check() -> None:
        eff_url = url_configured or DEFAULT_UPDATE_MANIFEST_URL
        check_btn.setEnabled(False)
        _set_status(i18n.tr("upd_checking"), "accent")

        def _bg() -> None:
            m = fetch_update_manifest(eff_url)
            found: dict[str, Any] | None = None
            kind = "err"
            msg = i18n.tr("upd_net_err")
            if m is not None:
                r_ver = str(m.get("version") or "").strip()
                if parse_version(r_ver) > parse_version(local_ver):
                    found = m
                    kind = "ok"
                    msg = i18n.tr("upd_found", r=r_ver)
                else:
                    kind = "ok"
                    msg = i18n.tr("upd_is_latest_remote", v=local_ver, r=r_ver)

            def _done() -> None:
                if state.get("closed"):
                    return
                try:
                    check_btn.setEnabled(True)
                    state["manifest"] = found
                    _render_state(msg, kind)
                    toast_kind = "success" if kind == "ok" else "warn"
                    app_theme.show_toast(msg, period=2600, kind=toast_kind, parent=dlg)
                except RuntimeError:
                    return

            _run_on_ui(_done)

        threading.Thread(target=_bg, daemon=True).start()

    def _on_apply() -> None:
        m = state.get("manifest")
        if not m:
            return
        apply_btn.setEnabled(False)
        check_btn.setEnabled(False)
        local_zip_btn.setEnabled(False)
        _set_status(i18n.tr("upd_downloading"), "accent")

        def _bg() -> None:
            ok, msg = download_and_apply_update(m)

            def _done() -> None:
                if state.get("closed"):
                    return
                try:
                    check_btn.setEnabled(True)
                    local_zip_btn.setEnabled(True)
                    if ok:
                        ver_lbl.setText(i18n.tr("upd_local_ver", v=get_local_version()))
                        notes_edit.setPlainText(get_local_changelog() or i18n.get_software_intro_text())
                        _set_status(msg, "ok")
                        app_theme.show_toast(msg, period=3000, kind="success", parent=dlg)
                    else:
                        apply_btn.setEnabled(True)
                        _set_status(msg, "err")
                        app_theme.show_toast(msg, period=2600, kind="warn", parent=dlg)
                except RuntimeError:
                    return

            _run_on_ui(_done)

        threading.Thread(target=_bg, daemon=True).start()

    def _install_local_zip_path(zip_path: str) -> tuple[bool, str]:
        if not zip_path or not os.path.isfile(zip_path):
            return False, i18n.tr("upd_err_missing")
        try:
            with open(zip_path, "rb") as fh:
                raw_bytes = fh.read()
        except Exception as exc:
            msg = i18n.tr("upd_err_read", err=exc)
            _set_status(msg, "err")
            app_theme.show_toast(msg, period=2600, kind="warn", parent=dlg)
            return False, msg
        ok, msg = apply_update_zip(raw_bytes)
        if ok:
            ver_lbl.setText(i18n.tr("upd_local_ver", v=get_local_version()))
            notes_edit.setPlainText(get_local_changelog() or i18n.get_software_intro_text())
            _set_status(msg, "ok")
            app_theme.show_toast(msg, period=3000, kind="success", parent=dlg)
        else:
            _set_status(msg, "err")
            app_theme.show_toast(msg, period=2600, kind="warn", parent=dlg)
        return ok, msg

    def _on_pick_local_zip() -> None:
        zip_path, _ = QFileDialog.getOpenFileName(
            dlg,
            i18n.tr("upd_pick_zip"),
            "",
            "Update Package (*.zip)",
        )
        if zip_path:
            _install_local_zip_path(zip_path)

    qconnect(check_btn.clicked, _on_check)
    qconnect(apply_btn.clicked, _on_apply)
    qconnect(local_zip_btn.clicked, _on_pick_local_zip)
    qconnect(close_btn.clicked, dlg.accept)
    _render_state()

    dlg._sq_updater = {  # type: ignore[attr-defined]
        "ver_lbl": ver_lbl,
        "status_lbl": status_lbl,
        "notes_edit": notes_edit,
        "check_btn": check_btn,
        "apply_btn": apply_btn,
        "local_zip_btn": local_zip_btn,
        "state": state,
        "url_configured": url_configured,
        "install_local_zip": _install_local_zip_path,
    }
    return dlg
