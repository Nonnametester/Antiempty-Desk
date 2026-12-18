"""Syllable Spelling Trainer (音节拼写训练) add-on for Anki 26.11."""

from __future__ import annotations

import datetime
import html
import json
import os
import re
import sys
import threading
import urllib.parse
import weakref
import webbrowser
from typing import Any

from aqt import dialogs, gui_hooks, mw
from aqt.qt import (
    QAction,
    QActionGroup,
    QApplication,
    QButtonGroup,
    QCheckBox,
    QColor,
    QComboBox,
    QCursor,
    QDesktopServices,
    QDialog,
    QFileDialog,
    QFont,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QIcon,
    QKeySequence,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPainter,
    QPixmap,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QRectF,
    QScrollArea,
    QSize,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QTabWidget,
    QTextBrowser,
    QTimer,
    QUrl,
    QVBoxLayout,
    QWidget,
    Qt,
    qconnect,
)

if __package__:
    from . import (
        app_theme,
        browser_ui,
        data_store,
        deck_converter,
        deck_registry,
        enricher,
        free_practice,
        heatmap,
        i18n,
        languages,
        proficiency,
        quick_add,
        self_test,
        syllabifier,
        tray,
        tts_player,
        updater,
        web_assets,
    )
else:
    import app_theme
    import browser_ui
    import data_store
    import deck_converter
    import deck_registry
    import enricher
    import free_practice
    import heatmap
    import i18n
    import languages
    import proficiency
    import quick_add
    import self_test
    import syllabifier
    import tray
    import tts_player
    import updater
    import web_assets

DEFAULT_CONFIG: dict[str, Any] = {
    "mode": "syllable",
    "smart_enabled": True,
    "smart_guided": False,
    "smart_focus": False,
    "smart_explore": False,
    "smart_single_group": False,
    "show_meaning_hint": True,
    "require_correction": True,
    "auto_flip_on_pass": True,
    "spelling_grade": True,
    "sound_effects": True,
    "auto_tag_mistakes": True,
    "auto_clear_mastered_mistake": True,
    "mistake_tag": "拼写易错",
    "show_syllables_on_back": True,
    "early_review_weight": 0.5,
    "show_home_heatmap": True,
    "lenient_accents": True,
    "goal_name": "",
    "cet4_exam_date": "",
    "core_deck_id": 0,
    "vocab_deck_id": 0,
    "phrase_deck_id": 0,
    "adv_deck_id": 0,
    "hide_menubar": True,
    "close_action": "exit",
    "fold_back_details": True,
    "direct_study_on_deck_click": True,
    "block_official_updates": True,
    "auto_check_updates": True,
    "update_manifest_url": "",
    "show_cloud_sync": True,
    "auto_sync_on_startup": False,
    "sync_server_url": "",
    "ui_theme": "follow",
    "ui_lang": "zh_CN",
    "study_lang": "",
    "user_display_name": "",
    "onboarding_done": True,
    "plan_target_lang": "en",
    "plan_scenario": "exam",
    "plan_subfocus": "cet",
    "plan_daily_mins": 20,
    "plan_target_level": "fluent",
    "browser_mix_word_phrase_sentence": False,
    "deck_lang_overrides": {},
    "deck_sort_mode": "lang",
    "deck_custom_order": [],
    "auto_enrich_cards": True,
}

UI_INTERFACE_LANGS: tuple[tuple[str, str], ...] = i18n.UI_INTERFACE_LANGS

_MODE_LABELS = {
    "syllable": "音节拼写",
    "blind": "纯盲拼听写（进阶）",
    "context": "语境填空",
    "shadow": "看词音节跟打（入门）",
    "listen": "纯盲听辨词（只听声音）",
    "off": "关闭（极速听读）",
}


def _mode_opt_label(mode_key: str, lang: str | None = None) -> str:
    return i18n.tr("smart_title" if mode_key == "smart" else f"mode_{mode_key}_opt", lang=lang)

_DEFAULT_STATS_PATH = os.path.join(os.path.dirname(__file__), "stats.json")
_STATS_PATH = _DEFAULT_STATS_PATH
ANKIWEB_REGISTER_URL = "https://ankiweb.net/account/register"

_ALL_MODES = ("syllable", "blind", "context", "shadow", "listen", "off")
_pending_update_info: dict[str, Any] | None = None
_update_checked_this_session: bool = False
_orig_on_prefs: Any = None
_prefs_hooked: bool = False


def _empty_daily_by_mode() -> dict[str, dict[str, Any]]:
    return {m: {"total": 0, "first_try_pass": 0, "corrected": 0, "words": []} for m in _ALL_MODES}


def _empty_all_by_mode() -> dict[str, dict[str, Any]]:
    return {m: {"total": 0, "first_try_pass": 0, "corrected": 0, "words": []} for m in _ALL_MODES}


_session_stats: dict[str, Any] = {
    "date": datetime.date.today().isoformat(),
    "total": 0,
    "first_try_pass": 0,
    "corrected": 0,
    "mistakes": 0,
    "today_by_mode": _empty_daily_by_mode(),
    "by_mode": _empty_all_by_mode(),
}
_last_card_result: dict[int, str] = {}
_review_modes: dict[int, str] = {}
# Counts only for the live prompt. A redraw must not erase a revealed answer.
_spelling_help: dict[int, int] = {}


if __package__:
    from .study_round import PracticeRound
else:
    from study_round import PracticeRound

_round = PracticeRound()

# Every redraw owns its own messages, even when the same card is shown twice.
_question_epoch = 0
_live_question: tuple[int, int] | None = None
_mistake_epoch = 0
_pending_ahead_snapshot: dict[int, tuple[int, float]] = {}
_picker_state: dict[str, Any] = {"deck_id": 0, "open": False}
_mode_actions: dict[str, QAction] = {}
_toggle_actions: dict[str, QAction] = {}
_tools_menu: QMenu | None = None
_menu_label_bindings: list[tuple[Any, str]] = []


def _toast(msg: str, period: int = 2000, kind: str = "info") -> None:
    app_theme.show_toast(msg, period=period, kind=kind, parent=mw)


def _normalize_by_mode(raw: Any) -> dict[str, dict[str, Any]]:
    out = _empty_all_by_mode()
    if not isinstance(raw, dict):
        return out
    for m in _ALL_MODES:
        src = raw.get(m)
        if not isinstance(src, dict):
            continue
        words_raw = src.get("words")
        words: list[str] = []
        seen: set[str] = set()
        if isinstance(words_raw, list):
            for w in words_raw:
                ws = str(w).strip().lower()
                if ws and ws not in seen:
                    seen.add(ws)
                    words.append(ws)
                    if len(words) >= 8000:
                        break
        out[m] = {
            "total": int(src.get("total", 0)),
            "first_try_pass": int(src.get("first_try_pass", 0)),
            "corrected": int(src.get("corrected", 0)),
            "words": words,
        }
    return out


def _normalize_today_by_mode(raw: Any) -> dict[str, dict[str, Any]]:
    out = _empty_daily_by_mode()
    if not isinstance(raw, dict):
        return out
    for m in _ALL_MODES:
        src = raw.get(m)
        if not isinstance(src, dict):
            continue
        words_raw = src.get("words")
        words: list[str] = []
        seen: set[str] = set()
        if isinstance(words_raw, list):
            for w in words_raw:
                ws = str(w).strip().lower()
                if ws and ws not in seen:
                    seen.add(ws)
                    words.append(ws)
                    if len(words) >= 8000:
                        break
        out[m] = {
            "total": int(src.get("total", 0)),
            "first_try_pass": int(src.get("first_try_pass", 0)),
            "corrected": int(src.get("corrected", 0)),
            "words": words,
        }
    return out


def _active_stats_path() -> str:
    return data_store.resolve_data_file("stats.json", _STATS_PATH, _DEFAULT_STATS_PATH, mw)


def _load_stats() -> None:
    today = datetime.date.today().isoformat()
    by_mode = _empty_all_by_mode()
    stats_path = _active_stats_path()
    if os.path.exists(stats_path):
        try:
            with open(stats_path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                by_mode = _normalize_by_mode(data.get("by_mode"))
                if data.get("date") == today:
                    for k in ("total", "first_try_pass", "corrected", "mistakes"):
                        _session_stats[k] = int(data.get(k, 0))
                    _session_stats["date"] = today
                    _session_stats["today_by_mode"] = _normalize_today_by_mode(data.get("today_by_mode"))
                    _session_stats["by_mode"] = by_mode
                    return
        except Exception:
            pass
    _session_stats.update(
        {
            "date": today,
            "total": 0,
            "first_try_pass": 0,
            "corrected": 0,
            "mistakes": 0,
            "today_by_mode": _empty_daily_by_mode(),
            "by_mode": by_mode,
        }
    )


def _save_stats() -> None:
    stats_path = _active_stats_path()
    try:
        os.makedirs(os.path.dirname(stats_path), exist_ok=True)
        tmp_path = f"{stats_path}.tmp"
        with open(tmp_path, "w", encoding="utf-8") as fh:
            json.dump(_session_stats, fh, ensure_ascii=False)
        os.replace(tmp_path, stats_path)
    except Exception:
        pass


def _reset_stats_if_new_day() -> None:
    today = datetime.date.today().isoformat()
    if _session_stats["date"] != today:
        by_mode = _normalize_by_mode(_session_stats.get("by_mode"))
        _session_stats.update(
            {
                "date": today,
                "total": 0,
                "first_try_pass": 0,
                "corrected": 0,
                "mistakes": 0,
                "today_by_mode": _empty_daily_by_mode(),
                "by_mode": by_mode,
            }
        )
        _save_stats()


def _record_mode_progress(
    mode: str,
    word: str,
    passed_first_try: bool,
    is_corrected: bool = False,
) -> None:
    if mode not in _ALL_MODES:
        return
    _reset_stats_if_new_day()
    norm_w = (word or "").strip().lower()
    today_bm = _session_stats.setdefault("today_by_mode", _empty_daily_by_mode())
    t_entry = today_bm.setdefault(mode, {"total": 0, "first_try_pass": 0, "corrected": 0, "words": []})
    t_entry["total"] = int(t_entry.get("total", 0)) + 1
    if passed_first_try:
        t_entry["first_try_pass"] = int(t_entry.get("first_try_pass", 0)) + 1
    elif is_corrected:
        t_entry["corrected"] = int(t_entry.get("corrected", 0)) + 1
    if norm_w:
        t_words = t_entry.setdefault("words", [])
        if norm_w not in t_words and len(t_words) < 8000:
            t_words.append(norm_w)

    all_bm = _session_stats.setdefault("by_mode", _empty_all_by_mode())
    a_entry = all_bm.setdefault(mode, {"total": 0, "first_try_pass": 0, "corrected": 0, "words": []})
    a_entry["total"] = int(a_entry.get("total", 0)) + 1
    if passed_first_try:
        a_entry["first_try_pass"] = int(a_entry.get("first_try_pass", 0)) + 1
    elif is_corrected:
        a_entry["corrected"] = int(a_entry.get("corrected", 0)) + 1

    if norm_w:
        words_list = a_entry.setdefault("words", [])
        if norm_w not in words_list and len(words_list) < 8000:
            words_list.append(norm_w)
    _save_stats()


def _get_mode_progress_summary() -> dict[str, dict[str, Any]]:
    _reset_stats_if_new_day()
    all_bm = _normalize_by_mode(_session_stats.get("by_mode"))
    today_bm = _normalize_today_by_mode(_session_stats.get("today_by_mode"))
    summary: dict[str, dict[str, Any]] = {}
    for m in _ALL_MODES:
        a = all_bm[m]
        t = today_bm[m]
        tot = int(a.get("total", 0))
        acc = round(100 * int(a.get("first_try_pass", 0)) / tot) if tot > 0 else None
        uniq = max(len(a.get("words") or []), 1 if tot > 0 else 0)
        t_words = t.get("words") or []
        t_tot = int(t.get("total", 0))
        today_uniq = len(t_words) if t_words else min(uniq, t_tot)
        summary[m] = {
            "unique": uniq,
            "total": tot,
            "today": min(uniq, today_uniq),
            "acc": acc,
        }
    return summary


_load_stats()


def get_cfg() -> dict[str, Any]:
    cfg = dict(DEFAULT_CONFIG)
    if mw is not None and getattr(mw, "addonManager", None) is not None:
        user_cfg = mw.addonManager.getConfig(__name__)
        if isinstance(user_cfg, dict):
            cfg.update(user_cfg)
    return cfg


def save_cfg(cfg: dict[str, Any]) -> None:
    if mw is not None and getattr(mw, "addonManager", None) is not None:
        mw.addonManager.writeConfig(__name__, cfg)
    _sync_menu_checks(cfg)


def _sync_menu_checks(cfg: dict[str, Any]) -> None:
    mode = "smart" if cfg.get("smart_enabled", True) else cfg.get("mode", "syllable")
    if mode in _mode_actions:
        _mode_actions[mode].setChecked(True)
    for key, act in _toggle_actions.items():
        act.setChecked(bool(cfg.get(key, DEFAULT_CONFIG.get(key, False))))


def _refresh_active_view() -> None:
    if mw is None:
        return
    state = getattr(mw, "state", None)
    if (
        state == "review"
        and getattr(mw, "reviewer", None) is not None
        and getattr(mw.reviewer, "state", None) == "question"
    ):
        mw.reviewer._showQuestion()
    elif state == "overview" and getattr(mw, "overview", None) is not None:
        mw.overview.refresh()
        try:
            if getattr(mw.overview, "bottom", None) is not None and hasattr(mw.overview.bottom, "draw"):
                mw.overview.bottom.draw()
        except Exception:
            pass
    elif state == "deckBrowser" and getattr(mw, "deckBrowser", None) is not None:
        mw.deckBrowser.refresh()
        try:
            if getattr(mw.deckBrowser, "bottom", None) is not None and hasattr(mw.deckBrowser.bottom, "draw"):
                mw.deckBrowser.bottom.draw()
        except Exception:
            pass


def _set_mode(mode: str, notify: bool = False, refresh: bool = True) -> None:
    # Reviewer controls affect this run only. Homepage and Settings own the default.
    if refresh and getattr(mw, "state", None) == "review":
        card = getattr(getattr(mw, "reviewer", None), "card", None)
        if card is None or mode not in ("smart", *_ALL_MODES):
            return
        regular = not mw.col.decks.is_filtered(card.did)
        if mode == "smart":
            free_practice.set_smart_deck(card.did, regular=regular)
        else:
            free_practice.set_smart_deck()
            free_practice.set_session_mode(-1 if regular else card.did, mode)
        if not regular:
            _remember_session(card.did)
        _refresh_active_view()
        return
    if mode == "smart":
        cfg = get_cfg()
        cfg["smart_enabled"] = True
        save_cfg(cfg)
        if getattr(mw, "state", None) == "review":
            card = getattr(getattr(mw, "reviewer", None), "card", None)
            if card is not None:
                free_practice.set_smart_deck(card.did, regular=not mw.col.decks.is_filtered(card.did))
                if getattr(card, "odid", 0):
                    _remember_session(card.did)
        if refresh:
            _refresh_active_view()
        return
    if mode not in _MODE_LABELS:
        return
    cfg = get_cfg()
    free_practice.set_smart_deck()
    cfg["mode"] = mode
    cfg["smart_enabled"] = False
    save_cfg(cfg)
    if getattr(mw, "state", None) == "review":
        card = getattr(getattr(mw, "reviewer", None), "card", None)
        if card and getattr(card, "odid", 0):
            _remember_session(card.did)
    if notify:
        meta = app_theme.get_mode_meta(mode)
        name = meta.get("name", _mode_opt_label(mode))
        desc = meta.get("desc", "")
        msg = f"{i18n.tr('toast_mode_switched', name=name)} · {desc}" if desc else i18n.tr("toast_mode_switched", name=name)
        _toast(msg, period=2200, kind="info")
    if refresh:
        _refresh_active_view()


def _toggle_mode_hotkey() -> None:
    cfg = get_cfg()
    card = getattr(getattr(mw, "reviewer", None), "card", None)
    current = _review_modes.get(getattr(card, "id", None), cfg.get("mode", "syllable"))
    new_mode = "off" if current != "off" else "syllable"
    _set_mode(new_mode, notify=True)


def _toggle_bool_setting(key: str) -> None:
    cfg = get_cfg()
    cfg[key] = not bool(cfg.get(key, DEFAULT_CONFIG.get(key, False)))
    save_cfg(cfg)
    if key in ("show_meaning_hint", "require_correction", "auto_flip_on_pass"):
        _refresh_active_view()


def _start_mistake_drill(tag: str) -> None:
    if mw is None or getattr(mw, "col", None) is None:
        return
    if free_practice.pending_count(mw.col):
        _toast(i18n.tr("practice_pending"), kind="info")
        return
    did, cnt = free_practice.start_mistake_drill(mw.col, tag)
    if cnt <= 0:
        _toast(i18n.tr("err_empty_toast"), period=2200, kind="success")
        return
    _start_configured_extra(did)


def _focus_vocabulary_search() -> None:
    if mw is None or getattr(mw, "col", None) is None:
        return
    browser = dialogs.open("Browser", mw)
    combo = getattr(getattr(browser, "form", None), "searchEdit", None)
    if combo is None:
        return

    def focus() -> None:
        try:
            edit = combo.lineEdit() if hasattr(combo, "lineEdit") else combo
            if edit is not None:
                edit.setFocus()
                edit.selectAll()
        except RuntimeError:
            pass  # Browser closed before the next event loop turn.

    QTimer.singleShot(0, focus)


def _open_browser_mistakes(tag: str) -> None:
    if mw is None:
        return
    browser = dialogs.open("Browser", mw)
    if browser is not None and hasattr(browser, "search_for"):
        browser.search_for(languages.format_tag_search(tag))


def _build_mistake_dialog(card_count: int, tag: str, parent: Any = None) -> tuple[QDialog, dict[str, str]]:
    dlg = QDialog(parent or mw)
    dlg.setWindowTitle(i18n.tr("err_title"))
    dlg.setMinimumWidth(420)
    if i18n.is_rtl():
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app_theme.apply_dialog_theme(dlg)

    root = QVBoxLayout(dlg)
    root.setContentsMargins(16, 16, 16, 14)
    root.setSpacing(12)

    head = QHBoxLayout()
    title_lbl = QLabel(i18n.tr("err_title"), dlg)
    title_lbl.setObjectName("sqDlgTitle")
    badge = QLabel(i18n.tr("err_cnt_badge", n=int(card_count)), dlg)
    badge.setObjectName("sqPillBadge")
    head.addWidget(title_lbl)
    head.addStretch(1)
    head.addWidget(badge)
    root.addLayout(head)

    card = QFrame(dlg)
    card.setObjectName("sqCard")
    c_layout = QVBoxLayout(card)
    c_layout.setContentsMargins(14, 12, 14, 12)
    desc = QLabel(
        i18n.tr("err_desc", n=int(card_count), tag=tag),
        card,
    )
    desc.setWordWrap(True)
    c_layout.addWidget(desc)
    root.addWidget(card)

    choice = {"action": ""}
    btn_row = QHBoxLayout()
    browse_btn = QPushButton(app_theme.qt_text(i18n.tr("err_btn_browse")), dlg)
    browse_btn.setObjectName("sqGhostBtn")
    cancel_btn = QPushButton(i18n.tr("common_cancel"), dlg)
    cancel_btn.setObjectName("sqGhostBtn")
    drill_btn = QPushButton(i18n.tr("err_btn_drill"), dlg)
    drill_btn.setObjectName("sqPrimaryBtn")
    drill_btn.setDefault(True)

    qconnect(browse_btn.clicked, lambda: (choice.__setitem__("action", "browse"), dlg.accept()))
    qconnect(cancel_btn.clicked, dlg.reject)
    qconnect(drill_btn.clicked, lambda: (choice.__setitem__("action", "drill"), dlg.accept()))

    btn_row.addWidget(browse_btn)
    btn_row.addStretch(1)
    btn_row.addWidget(cancel_btn)
    btn_row.addWidget(drill_btn)
    root.addLayout(btn_row)
    return dlg, choice


def _count_mistake_cards(col_override: Any = None) -> int:
    col = col_override if col_override is not None else (getattr(mw, "col", None) if mw is not None else None)
    if col is None:
        return 0
    tag = (get_cfg().get("mistake_tag") or "拼写易错").strip()
    if not tag:
        return 0
    try:
        return len(col.find_cards(languages.format_tag_search(tag)))
    except Exception:
        return 0


def _open_mistake_book_from_dialog(
    dlg: QDialog,
    accept_on_open: bool = True,
    col_override: Any = None,
) -> None:
    if _count_mistake_cards(col_override) <= 0:
        app_theme.show_toast(i18n.tr("err_empty_toast"), period=1800, kind="success", parent=dlg)
        return
    col = col_override if col_override is not None else (getattr(mw, "col", None) if mw is not None else None)
    if col is None:
        return
    cfg = get_cfg()
    tag = (cfg.get("mistake_tag") or "拼写易错").strip()
    card_ids = col.find_cards(languages.format_tag_search(tag)) if tag else []
    if not card_ids:
        app_theme.show_toast(i18n.tr("err_empty_toast"), period=1800, kind="success", parent=dlg)
        return
    m_dlg, choice = _build_mistake_dialog(len(card_ids), tag, parent=dlg)
    if not app_theme.exec_once(m_dlg):
        return
    if choice["action"] == "browse":
        _open_browser_mistakes(tag)
    elif choice["action"] == "drill":
        if accept_on_open:
            dlg.accept()
        else:
            dlg.reject()
        _start_mistake_drill(tag)


def _open_mistake_book() -> None:
    if mw is None or getattr(mw, "col", None) is None:
        return
    cfg = get_cfg()
    tag = (cfg.get("mistake_tag") or "拼写易错").strip()
    card_ids = mw.col.find_cards(languages.format_tag_search(tag)) if tag else []
    if not card_ids:
        _toast(i18n.tr("err_empty_toast"), period=2200, kind="success")
        return

    dlg, choice = _build_mistake_dialog(len(card_ids), tag, parent=mw)
    if app_theme.exec_once(dlg):
        if choice["action"] == "drill":
            _start_mistake_drill(tag)
        elif choice["action"] == "browse":
            _open_browser_mistakes(tag)


def _build_stats_dialog(parent: Any = None) -> QDialog:
    _reset_stats_if_new_day()
    total = _session_stats["total"]
    first = _session_stats["first_try_pass"]
    corr = _session_stats["corrected"]
    mistakes = _session_stats["mistakes"]
    acc = f"{round(100 * first / total)}%" if total > 0 else i18n.tr("ov_na")
    cfg = get_cfg()
    tag = (cfg.get("mistake_tag") or "拼写易错").strip()
    mode_lbl = i18n.tr("smart_title") if cfg.get("smart_enabled", True) else _mode_opt_label(cfg.get("mode", "syllable"))

    dlg = QDialog(parent or mw)
    dlg.setWindowTitle(i18n.tr("today_stats_win"))
    dlg.setMinimumWidth(420)
    if i18n.is_rtl():
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app_theme.apply_dialog_theme(dlg)

    root = QVBoxLayout(dlg)
    root.setContentsMargins(16, 16, 16, 14)
    root.setSpacing(12)

    title_lbl = QLabel(i18n.tr("today_stats_hdr"), dlg)
    title_lbl.setObjectName("sqDlgTitle")
    sub_lbl = QLabel(i18n.tr("today_stats_sub", date=_session_stats["date"], mode=mode_lbl), dlg)
    sub_lbl.setObjectName("sqDlgSub")
    root.addWidget(title_lbl)
    root.addWidget(sub_lbl)

    grid = QGridLayout()
    grid.setSpacing(10)
    tiles = [
        (i18n.tr("today_stats_done"), i18n.tr("ov_val_words", n=total)),
        (i18n.tr("today_stats_pass"), i18n.tr("ov_val_words", n=first)),
        (i18n.tr("ov_kpi_acc"), acc),
        (i18n.tr("today_stats_corr", tag=tag), f"{corr} / {mistakes}"),
    ]
    for idx, (lbl_txt, val_txt) in enumerate(tiles):
        tile = QFrame(dlg)
        tile.setObjectName("sqStatTile")
        tl = QVBoxLayout(tile)
        tl.setContentsMargins(14, 12, 14, 12)
        tl.setSpacing(4)
        v_lbl = QLabel(val_txt, tile)
        v_lbl.setObjectName("sqStatVal")
        k_lbl = QLabel(lbl_txt, tile)
        k_lbl.setObjectName("sqStatLbl")
        tl.addWidget(v_lbl)
        tl.addWidget(k_lbl)
        grid.addWidget(tile, idx // 2, idx % 2)
    root.addLayout(grid)

    m_cnt = _count_mistake_cards()
    btn_row = QHBoxLayout()
    mistake_btn = QPushButton(
        i18n.tr("set_mistake_book_n", n=m_cnt) if m_cnt > 0 else i18n.tr("set_mistake_book"),
        dlg,
    )
    mistake_btn.setObjectName("sqSoftBtn")
    ok_btn = QPushButton(i18n.tr("today_stats_ok"), dlg)
    ok_btn.setObjectName("sqPrimaryBtn")
    ok_btn.setDefault(True)
    qconnect(mistake_btn.clicked, lambda: _open_mistake_book_from_dialog(dlg, accept_on_open=True))
    qconnect(ok_btn.clicked, dlg.accept)
    btn_row.addWidget(mistake_btn)
    btn_row.addStretch(1)
    btn_row.addWidget(ok_btn)
    root.addLayout(btn_row)
    return dlg


def _show_stats_dialog() -> None:
    dlg = _build_stats_dialog(parent=mw)
    dlg.exec()


_overview_stats_dlg: QDialog | None = None
_settings_dlg: QDialog | None = None
_fsrs_helper_dlg: QDialog | None = None
_deck_converter_dlg: QDialog | None = None


def _show_tool_window(slot: str, dlg: QDialog) -> None:
    """A finished dialog is no longer reusable. Hiding to the tray is reversible."""
    globals()[slot] = dlg

    def release(*_args: Any) -> None:
        if globals().get(slot) is dlg:
            globals()[slot] = None
        dlg.deleteLater()

    qconnect(dlg.finished, release)
    dlg.setModal(False)
    dlg.show()
    dlg.raise_()
    dlg.activateWindow()


def _close_modeless_dialogs(*_args: Any) -> None:
    """Safely close any open non-modal top-level tool dialogs (e.g., on profile unload)."""
    global _overview_stats_dlg, _settings_dlg, _fsrs_helper_dlg, _deck_converter_dlg
    try:
        enricher.stop_background_workers()
    except Exception:
        pass
    for attr_name in ("_deck_converter_dlg", "_fsrs_helper_dlg", "_settings_dlg", "_overview_stats_dlg"):
        dlg_obj = globals().get(attr_name)
        globals()[attr_name] = None
        if dlg_obj is not None:
            try:
                dlg_obj.close()
            except Exception:
                pass


def _on_sync_did_finish(*_args: Any, **_kwargs: Any) -> None:
    """Refresh Settings sync status row when a sync completes while Settings is open."""
    if _settings_dlg is None:
        return
    try:
        sq = getattr(_settings_dlg, "_sq_settings", None)
        if isinstance(sq, dict) and callable(sq.get("refresh_sync_row")):
            sq["refresh_sync_row"]()
    except Exception:
        pass


class _MiniBarChartWidget(QWidget):
    """Lightweight Light/Dark-aware native rounded bar chart for overview Detailed Charts tab."""

    def __init__(
        self,
        items: list[tuple[str, int]],
        accent_hex: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._items = items
        self._accent_hex = accent_hex
        self.setMinimumHeight(136)

    def paintEvent(self, event: Any) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        night = app_theme.is_night_mode()
        track_col = QColor("#2e3035" if night else "#eef2f6")
        base_col = QColor("#3a3d44" if night else "#e2e8f0")
        txt_col = QColor("#9599a3" if night else "#64748b")
        val_col = QColor("#eceef1" if night else "#334155")
        bar_col = QColor(self._accent_hex)

        w = float(self.width())
        h = float(self.height())
        n = max(1, len(self._items))
        pad_x = 6.0
        top_pad = 18.0
        bot_pad = 22.0
        usable_w = max(40.0, w - pad_x * 2.0)
        usable_h = max(30.0, h - top_pad - bot_pad)
        max_v = max([int(v) for _lbl, v in self._items] + [1])

        painter.setPen(base_col)
        base_y = top_pad + usable_h
        painter.drawLine(int(pad_x), int(base_y), int(w - pad_x), int(base_y))

        slot_w = usable_w / n
        bar_w = max(8.0, min(26.0, slot_w * 0.56))
        f_lbl = QFont(self.font())
        f_lbl.setPixelSize(10)
        f_val = QFont(self.font())
        f_val.setPixelSize(10)
        f_val.setBold(True)

        for idx, (lbl, val) in enumerate(self._items):
            cx = pad_x + (idx + 0.5) * slot_w
            bx = cx - bar_w / 2.0
            # Subtle background slot track
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(track_col)
            painter.drawRoundedRect(QRectF(bx, top_pad, bar_w, usable_h - 1.0), 4.0, 4.0)

            iv = max(0, int(val))
            if iv > 0:
                bh = max(6.0, (iv / max_v) * (usable_h - 4.0))
                by = base_y - bh - 1.0
                painter.setBrush(bar_col)
                painter.drawRoundedRect(QRectF(bx, by, bar_w, bh), 4.0, 4.0)
                painter.setPen(val_col)
                painter.setFont(f_val)
                painter.drawText(
                    QRectF(cx - slot_w / 2.0, by - 16.0, slot_w, 14.0),
                    Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom,
                    str(iv),
                )

            if n <= 10 or idx % 2 == 0 or idx == n - 1:
                painter.setPen(txt_col)
                painter.setFont(f_lbl)
                painter.drawText(
                    QRectF(cx - slot_w / 2.0, base_y + 3.0, slot_w, 16.0),
                    Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                    str(lbl),
                )
        painter.end()


def _stats_label(text: str) -> str:
    return text.replace("牌组", "词库").replace("牌組", "詞庫")


def _stats_practice_name(col: Any, text: str) -> str:
    # Only shorten the built-in filtered deck. Keep user names and search keys intact.
    if text == free_practice.FREE_DECK_NAME and free_practice._temporary_id(col, text):
        return text.partition("（")[0]
    return text


def _style_stats_chooser(win: Any) -> None:
    chooser = getattr(win, "deck_chooser", None)
    if chooser is None or getattr(chooser, "_sq_label", False):
        return
    from aqt.studydeck import StudyDeck
    chooser.deckLabel.setText(_stats_label(chooser.deckLabel.text()))
    chooser.deck.setToolTip(_stats_label(chooser.deck.toolTip()))
    update = chooser._update_button_label

    def refresh():
        update()
        btn = chooser.deck
        if not sip.isdeleted(btn):
            text = btn.text()
            display = _stats_practice_name(chooser.mw.col, text)
            if display != text:
                btn.setText(display)

    from PyQt6 import sip
    chooser._update_button_label = refresh
    chooser._sq_label = True
    chooser._widget.setProperty("sqStatsPicker", True)
    refresh()
    original = StudyDeck.redraw
    if getattr(original, "_sq_stats", False):
        return

    def redraw(dialog, *args, **kwargs):
        result = original(dialog, *args, **kwargs)
        parent = dialog.parentWidget()
        if parent is not None and parent.property("sqStatsPicker"):
            dialog.setWindowTitle(_stats_label(dialog.windowTitle()))
            # StudyDeck.accept resolves the original name by row, never by the label.
            for row, name in enumerate(dialog.names):
                if name == free_practice.FREE_DECK_NAME:
                    dialog.form.list.item(row).setText(_stats_practice_name(dialog.mw.col, name))
                    break
        return result

    redraw._sq_stats = True
    StudyDeck.redraw = redraw


_STATS_TERMS = """
(() => {
  if (window.__sqStatsTerms) return;
  const rename = () => {
    for (const el of document.querySelectorAll('.range-box label, .range-box button')) {
      const label = el.textContent.trim();
      if (label !== '牌组' && label !== '牌組') continue;
      const nodes = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
      for (let n; (n = nodes.nextNode());)
        if (n.data.trim() === label) n.data = n.data.replace(label, label === '牌组' ? '词库' : '詞庫');
    }
  };
  window.__sqStatsTerms = new MutationObserver(rename);
  window.__sqStatsTerms.observe(document.documentElement,{subtree:true,childList:true,characterData:true});
  rename();
})();
"""


def _inject_stats_web_css(web: Any) -> None:
    """Inject Antiempty Desk Light/Dark styles directly into Anki's SvelteKit graphs WebView."""
    if web is None or not hasattr(web, "eval"):
        return
    css_json = json.dumps(app_theme.get_stats_web_raw_css())
    js = (
        "(function(){"
        "var id='sequoia-stats-web-css';"
        "var el=document.getElementById(id);"
        "if(!el){el=document.createElement('style');el.id=id;}"
        f"el.textContent={css_json};"
        "if(document.head){document.head.appendChild(el);}"
        "})();"
    )
    try:
        web.eval(js + _STATS_TERMS)
    except Exception:
        pass


def _on_stats_dialog_will_show(st_win: Any) -> None:
    """Apply cohesive Light/Dark Qt frame, background, and SvelteKit CSS to Anki's stats window."""
    if st_win is None:
        return
    try:
        night = app_theme.is_night_mode()
        app_theme.apply_dialog_theme(st_win)
        if hasattr(st_win, "setWindowTitle"):
            st_win.setWindowTitle(i18n.tr("stats_native_btn"))
        _style_stats_chooser(st_win)
        form = getattr(st_win, "form", None)
        web = getattr(form, "web", None) if form is not None else getattr(st_win, "web", None)
        if web is not None:
            app_theme.tint_webview(web, night)
            app_theme.inject_webview_user_css(web, "sequoia-stats-web-css", app_theme.get_stats_web_raw_css())
            if not getattr(web, "_sq_stats_css_hooked", False) and hasattr(web, "loadFinished"):
                web._sq_stats_css_hooked = True  # type: ignore[attr-defined]
                web.loadFinished.connect(lambda _ok=True, w=web: _inject_stats_web_css(w))
            _inject_stats_web_css(web)
            if not (hasattr(st_win, "isVisible") and st_win.isVisible()):
                app_theme.arm_window_first_paint_reveal(st_win, web, timeout_ms=650)
    except Exception:
        pass


def _open_raw_stats_window() -> None:
    """Open Anki's advanced stats window independently without closing the learning dashboard."""
    if mw is None or not hasattr(mw, "onStats"):
        return
    mw.onStats()
    try:
        for key in ("NewDeckStats", "DeckStats"):
            entry = dialogs._dialogs.get(key)
            if entry and len(entry) > 1 and entry[1] is not None:
                st_win = entry[1]
                _on_stats_dialog_will_show(st_win)
                st_win.raise_()
                st_win.activateWindow()
                break
    except Exception:
        pass


def _compute_card_mastery_pct(card: Any, is_mistake: bool = False) -> int:
    """Compute intuitive 0..100 mastery percentage from FSRS stability / Anki interval."""
    if card is None:
        return 0
    c_type = int(getattr(card, "type", 0) or 0)
    if c_type == 0:
        return 0
    ivl = int(getattr(card, "ivl", 0) or 0)
    lapses = int(getattr(card, "lapses", 0) or 0)
    stab = 0.0
    try:
        ms = getattr(card, "memory_state", None)
        if ms is not None and getattr(ms, "stability", None) is not None:
            stab = float(ms.stability or 0.0)
    except Exception:
        stab = 0.0
    eff_days = max(stab, float(ivl))
    if c_type in (1, 3):
        base = 28.0 + min(18.0, eff_days * 10.0)
    elif eff_days >= 60.0:
        base = 96.0 + min(4.0, (eff_days - 60.0) / 30.0)
    elif eff_days >= 21.0:
        base = 82.0 + (eff_days - 21.0) / 39.0 * 14.0
    elif eff_days >= 5.0:
        base = 56.0 + (eff_days - 5.0) / 16.0 * 26.0
    else:
        base = 35.0 + max(0.0, eff_days) / 5.0 * 21.0
    penalty = min(28.0, lapses * 6.0) + (10.0 if is_mistake else 0.0)
    return max(5, min(100, int(round(base - penalty))))


def _collect_vocab_book_entries(col: Any, cfg: dict[str, Any], *,
                                pending: list[int] | None = None,
                                seen_nids: set[int] | None = None) -> dict[str, Any]:
    """Collect saved words from Vocab Book deck + marked/vocab-tagged cards with mastery metrics."""
    empty = {
        "items": [],
        "total": 0,
        "mature": 0,
        "learning": 0,
        "new_cnt": 0,
        "lapse_cnt": 0,
        "avg_mastery": 0,
    }
    if col is None:
        return empty
    roles = deck_registry.resolve_roles(col, cfg)
    vocab_did = int(roles.get("vocab_did") or 0)

    cand_cids: list[int] = []
    seen_cids: set[int] = set()

    if vocab_did > 0:
        try:
            child_ids = [vocab_did] + [int(sub_id) for _, sub_id in col.decks.children(vocab_did)]
            placeholders = ",".join("?" for _ in child_ids)
            rows = col.db.all(
                f"""
                SELECT c.id
                FROM cards c
                WHERE c.did IN ({placeholders}) OR c.odid IN ({placeholders})
                ORDER BY c.nid DESC, c.ord ASC
                """,
                *child_ids,
                *child_ids,
            )
            for r in rows:
                cid = int(r[0])
                if cid not in seen_cids:
                    seen_cids.add(cid)
                    cand_cids.append(cid)
        except Exception:
            pass

    # Also include user-marked / explicitly tagged vocab entries across all decks
    for tag_q in ("tag:marked", "tag:生词", "tag:生詞", "tag:vocab", "tag:收藏"):
        try:
            for cid in col.find_cards(tag_q):
                cid_i = int(cid)
                if cid_i not in seen_cids:
                    seen_cids.add(cid_i)
                    cand_cids.append(cid_i)
        except Exception:
            pass

    if not cand_cids:
        return empty

    study_lang = i18n.get_study_lang()
    gloss_map = data_store.get_cached_gloss_map(study_lang, mw_ref=mw)
    mistake_tag = str(cfg.get("mistake_tag", "拼写易错") or "拼写易错").strip()
    if seen_nids is None:
        seen_nids = set()
    if pending is not None:
        pending.extend(cand_cids[500:])
        cand_cids = cand_cids[:500]
    return _vocab_batch(col, cand_cids, seen_nids, gloss_map, mistake_tag)


def _vocab_batch(col: Any, cids: list[int], seen_nids: set[int],
                 gloss_map: dict[str, Any], mistake_tag: str) -> dict[str, Any]:
    deck_name_cache: dict[int, str] = {}
    items: list[dict[str, Any]] = []
    mature_n = learning_n = new_n = lapse_n = mastery_sum = 0
    for cid in cids:
        try:
            card = col.get_card(cid)
            note = card.note()
        except Exception:
            continue
        nid = int(note.id)
        if nid in seen_nids:
            continue
        seen_nids.add(nid)

        eff_did = int(getattr(card, "odid", 0) or getattr(card, "did", 0) or 0)
        if eff_did not in deck_name_cache:
            d_obj = col.decks.get(eff_did)
            deck_name_cache[eff_did] = (
                free_practice.short_deck_label(str(d_obj.get("name") or ""))
                if d_obj is not None
                else ""
            )
        d_short = deck_name_cache[eff_did]
        d_lang = languages.detect_deck_language(col, eff_did, deck_name=d_short) if eff_did else "en"
        entry = _extract_quick_word_entry(col, cid, d_lang, gloss_map, mistake_tag, card=card, note=note)
        if entry is None:
            continue
        is_mistake = entry["state"] == "lapse"
        ev_vb = proficiency.evaluate_card_or_note(col, cid, is_note=False)
        if isinstance(ev_vb, dict) and ev_vb.get("is_studied"):
            mpct = int(ev_vb.get("composite", 0))
        elif isinstance(ev_vb, dict) and not ev_vb.get("is_studied"):
            mpct = 0
        else:
            mpct = _compute_card_mastery_pct(card, is_mistake=is_mistake)
        entry["mastery_pct"] = mpct
        entry["deck"] = d_short
        items.append(entry)

        mastery_sum += mpct
        if entry["state"] == "mature":
            mature_n += 1
        elif entry["state"] == "new":
            new_n += 1
        elif entry["state"] == "lapse":
            lapse_n += 1
            learning_n += 1
        else:
            learning_n += 1

    tot = len(items)
    avg_m = int(round(mastery_sum / tot)) if tot > 0 else 0
    return {
        "items": items,
        "total": tot,
        "mature": mature_n,
        "learning": learning_n,
        "new_cnt": new_n,
        "lapse_cnt": lapse_n,
        "avg_mastery": avg_m,
    }


def _build_overview_stats_dialog(
    parent: Any = None,
    col_override: Any = None,
    initial_tab: int = 0,
) -> QDialog:
    """Build cohesive collection-wide learning dashboard with Overview, Charts, History & Vocab Book tabs."""
    _reset_stats_if_new_day()
    cfg = get_cfg()
    goal_name, exam_date_str = deck_registry.get_goal_meta(cfg)
    col = col_override if col_override is not None else (getattr(mw, "col", None) if mw is not None else None)
    hstats = heatmap.compute_study_stats(col, exam_date_str, cfg=cfg)
    charts_data = heatmap.compute_detailed_charts_data(col, cfg=cfg)
    total_sp = int(_session_stats["total"])
    first_sp = int(_session_stats["first_try_pass"])
    acc_txt = f"{round(100 * first_sp / total_sp)}%" if total_sp > 0 else i18n.tr("ov_na")
    mode_lbl = i18n.tr("smart_title") if cfg.get("smart_enabled", True) else _mode_opt_label(cfg.get("mode", "syllable"))
    mode_summary = _get_mode_progress_summary()

    raw_parent = parent or mw
    eff_parent = raw_parent if isinstance(raw_parent, QWidget) else None
    dlg = QDialog(eff_parent)
    dlg.setWindowTitle(i18n.tr("stats_title"))
    dlg.setMinimumSize(620, 580)
    dlg.resize(680, 680)
    if i18n.is_rtl():
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app_theme.apply_dialog_theme(dlg)

    root = QVBoxLayout(dlg)
    root.setContentsMargins(16, 15, 16, 14)
    root.setSpacing(10)

    head = QHBoxLayout()
    title_lbl = QLabel(i18n.tr("stats_title"), dlg)
    title_lbl.setObjectName("sqDlgTitle")
    badge_txt = (
        i18n.tr("ov_badge_exam", goal=(goal_name or i18n.tr("heat_goal_default")), d=int(hstats.get("cet4_days_left", 0)))
        if hstats.get("has_exam_date")
        else (goal_name or i18n.tr("heat_goal_default"))
    )
    cet_badge = QLabel(badge_txt, dlg)
    cet_badge.setObjectName("sqPillBadge")
    head.addWidget(title_lbl)
    head.addStretch(1)
    head.addWidget(cet_badge)
    root.addLayout(head)

    sub_lbl = QLabel(
        i18n.tr(
            "ov_sub_line",
            days=int(hstats.get("total_active_days", 0)),
            words=int(hstats.get("total_unique_words", 0)),
            revs=int(hstats.get("total_reviews", 0)),
            hrs=hstats.get("total_hours", 0.0),
            mode=mode_lbl,
        ),
        dlg,
    )
    sub_lbl.setObjectName("sqDlgSub")
    root.addWidget(sub_lbl)

    tabs = QTabWidget(dlg)
    tabs.setObjectName("sqFlatTabs")
    if tabs.tabBar() is not None:
        tabs.tabBar().setDrawBase(False)

    # ==========================================================
    # Tab 1: 学习总览
    # ==========================================================
    tab1_scroll = app_theme.make_vscroll_area(dlg)
    tab1_inner = QWidget(tab1_scroll)
    t1_lay = QVBoxLayout(tab1_inner)
    t1_lay.setContentsMargins(2, 10, 2, 4)
    t1_lay.setSpacing(10)

    kpi_row = QHBoxLayout()
    kpi_row.setSpacing(8)
    kpis = [
        (i18n.tr("ov_kpi_today"), i18n.tr("ov_val_words", n=int(hstats.get("today_words", 0)))),
        (i18n.tr("ov_kpi_time"), i18n.tr("ov_val_min", m=hstats.get("today_minutes", 0.0))),
        (i18n.tr("ov_kpi_streak"), i18n.tr("ov_val_days", d=int(hstats.get("streak", 0)))),
        (i18n.tr("ov_kpi_acc"), acc_txt),
    ]
    for lbl_txt, val_txt in kpis:
        tile = QFrame(tab1_inner)
        tile.setObjectName("sqStatTile")
        tl = QVBoxLayout(tile)
        tl.setContentsMargins(12, 10, 12, 10)
        tl.setSpacing(3)
        v_lbl = QLabel(val_txt, tile)
        v_lbl.setObjectName("sqStatVal")
        k_lbl = QLabel(lbl_txt, tile)
        k_lbl.setObjectName("sqStatLbl")
        tl.addWidget(v_lbl)
        tl.addWidget(k_lbl)
        kpi_row.addWidget(tile, 1)
    t1_lay.addLayout(kpi_row)

    _ov_tag = (cfg.get("mistake_tag") or "拼写易错").strip() or "拼写易错"
    _ov_nudge = self_test.compute_checkup_nudge(col, _ov_tag, cfg=cfg) if col is not None else None
    lp = proficiency.compute_learner_profile(col, hstats=hstats, checkup_nudge=_ov_nudge, cfg=cfg)
    if int(lp.get("studied_words", 0)) > 0:
        prof_card = QFrame(tab1_inner)
        prof_card.setObjectName("sqCard")
        pf_lay = QVBoxLayout(prof_card)
        pf_lay.setContentsMargins(14, 11, 14, 11)
        pf_lay.setSpacing(7)
        pf_head = QHBoxLayout()
        pf_title = QLabel(i18n.tr("ov_3d_title"), prof_card)
        pf_title.setObjectName("sqSecTitle")
        pf_sub = QLabel(i18n.tr("ov_3d_cover", n=int(lp["studied_words"])), prof_card)
        pf_sub.setObjectName("sqDlgSub")
        pf_head.addWidget(pf_title)
        pf_head.addStretch(1)
        pf_head.addWidget(pf_sub)
        pf_lay.addLayout(pf_head)

        pf_grid = QGridLayout()
        pf_grid.setHorizontalSpacing(12)
        pf_grid.setVerticalSpacing(6)
        dim_specs = (
            (i18n.tr("prof_comp"), int(lp.get("composite_pct", 0))),
            (i18n.tr("prof_read"), int(lp.get("reading_pct", 0))),
            (i18n.tr("prof_spell"), int(lp.get("spelling_pct", 0))),
            (i18n.tr("prof_listen"), int(lp.get("listening_pct", 0))),
        )
        for d_idx, (d_lbl, d_val) in enumerate(dim_specs):
            cell_w = QVBoxLayout()
            cell_w.setSpacing(3)
            r_top = QHBoxLayout()
            dl = QLabel(d_lbl, prof_card)
            dv = QLabel(f"{d_val}%", prof_card)
            dv.setObjectName("sqSecTitle")
            r_top.addWidget(dl)
            r_top.addStretch(1)
            r_top.addWidget(dv)
            pb = QProgressBar(prof_card)
            pb.setRange(0, 100)
            pb.setValue(d_val)
            pb.setTextVisible(False)
            pb.setMaximumHeight(6)
            cell_w.addLayout(r_top)
            cell_w.addWidget(pb)
            pf_grid.addLayout(cell_w, d_idx // 2, d_idx % 2)
        pf_lay.addLayout(pf_grid)

        weak_list = list(lp.get("weak_words") or [])[:4]
        if weak_list:
            weak_str = "  ·  ".join(
                f"{w['word']} ({i18n.tr('ov_3d_obs_fmt', r=w['reading'], s=w['spelling'], l=w['listening'])})"
                for w in weak_list
            )
            wk_lbl = QLabel(f"{i18n.tr('ov_3d_weak')}{weak_str}", prof_card)
            wk_lbl.setObjectName("sqDlgSub")
            wk_lbl.setWordWrap(True)
            pf_lay.addWidget(wk_lbl)

        summary_txt = str(lp.get("summary") or "").strip()
        if summary_txt:
            sum_lbl = QLabel(summary_txt, prof_card)
            sum_lbl.setObjectName("sqDlgSub")
            sum_lbl.setWordWrap(True)
            pf_lay.addWidget(sum_lbl)

        adv = lp.get("advice") or {}
        if adv.get("needed") and adv.get("text"):
            adv_lbl = QLabel(f"{i18n.tr('ov_3d_advice')}{adv['text']}", prof_card)
            adv_lbl.setWordWrap(True)
            adv_lbl.setStyleSheet("font-size: 12px; font-weight: 600;")
            pf_lay.addWidget(adv_lbl)
        t1_lay.addWidget(prof_card)

    mode_card = QFrame(tab1_inner)
    mode_card.setObjectName("sqCard")
    mc_lay = QVBoxLayout(mode_card)
    mc_lay.setContentsMargins(14, 11, 14, 11)
    mc_lay.setSpacing(7)
    mc_title = QLabel(i18n.tr("ov_mode_title"), mode_card)
    mc_title.setObjectName("sqSecTitle")
    mc_lay.addWidget(mc_title)

    mode_grid = QGridLayout()
    mode_grid.setHorizontalSpacing(10)
    mode_grid.setVerticalSpacing(6)
    for idx, m in enumerate(_ALL_MODES):
        ms = mode_summary.get(m, {})
        meta = app_theme.get_mode_meta(m)
        m_name = meta.get("name", m)
        uniq = int(ms.get("unique", 0))
        today_m = int(ms.get("today", 0))
        acc_m = ms.get("acc")
        if acc_m is not None:
            acc_lbl = i18n.tr("ov_mode_fam") if m in ("listen", "off") else i18n.tr("ov_mode_first")
            detail_txt = i18n.tr("ov_mode_row_acc", u=uniq, t=today_m, lbl=acc_lbl, acc=acc_m)
        else:
            detail_txt = i18n.tr("ov_mode_row", u=uniq, t=today_m)
        row_lbl = QLabel(
            f"<b>{m_name}</b>: {detail_txt}",
            mode_card,
        )
        mode_grid.addWidget(row_lbl, idx // 2, idx % 2)
    mc_lay.addLayout(mode_grid)
    t1_lay.addWidget(mode_card)

    prog_card = QFrame(tab1_inner)
    prog_card.setObjectName("sqCard")
    pc_layout = QVBoxLayout(prog_card)
    pc_layout.setContentsMargins(14, 12, 14, 12)
    pc_layout.setSpacing(9)
    pc_title = QLabel(i18n.tr("ov_decks_title"), prog_card)
    pc_title.setObjectName("sqSecTitle")
    pc_layout.addWidget(pc_title)

    decks = free_practice.list_practice_decks(col) if col is not None else []
    if not decks:
        empty_lbl = QLabel(i18n.tr("ov_decks_empty"), prog_card)
        empty_lbl.setObjectName("sqDlgSub")
        pc_layout.addWidget(empty_lbl)
    else:
        for d in decks:
            studied, total, _ = free_practice.get_deck_progress(col, int(d["id"]))
            pct = round(100 * studied / max(1, total)) if total > 0 else 0
            row_w = QVBoxLayout()
            row_w.setSpacing(4)
            txt_row = QHBoxLayout()
            name_lbl = QLabel(free_practice.short_deck_label(d["name"]), prog_card)
            cnt_lbl = QLabel(i18n.tr("ov_deck_stat", s=studied, t=total, p=pct), prog_card)
            cnt_lbl.setObjectName("sqDlgSub")
            txt_row.addWidget(name_lbl)
            txt_row.addStretch(1)
            txt_row.addWidget(cnt_lbl)
            pbar = QProgressBar(prog_card)
            pbar.setRange(0, max(1, total))
            pbar.setValue(studied)
            pbar.setTextVisible(False)
            row_w.addLayout(txt_row)
            row_w.addWidget(pbar)
            pc_layout.addLayout(row_w)
    t1_lay.addWidget(prog_card)

    # Compact Vocab Book summary card on Overview tab (1-click jump to Vocab Book tab)
    vb_pending: list[int] = []
    vb_seen: set[int] = set()
    vb_data = _collect_vocab_book_entries(col, cfg, pending=vb_pending, seen_nids=vb_seen)
    vb_ov_card = QFrame(tab1_inner)
    vb_ov_card.setObjectName("sqCard")
    vb_ov_lay = QHBoxLayout(vb_ov_card)
    vb_ov_lay.setContentsMargins(14, 11, 14, 11)
    vb_ov_lay.setSpacing(10)
    vb_ov_left = QVBoxLayout()
    vb_ov_left.setSpacing(3)
    vb_ov_t = QLabel(i18n.tr("vb_ov_card_title"), vb_ov_card)
    vb_ov_t.setObjectName("sqSecTitle")
    vb_ov_s = QLabel(
        i18n.tr(
            "vb_ov_card_stat",
            tot=int(vb_data["total"]),
            mat=int(vb_data["mature"]),
            pct=int(vb_data["avg_mastery"]),
        ),
        vb_ov_card,
    )
    vb_ov_s.setObjectName("sqDlgSub")
    vb_ov_s.setWordWrap(True)
    vb_ov_left.addWidget(vb_ov_t)
    vb_ov_left.addWidget(vb_ov_s)
    vb_ov_btn = QPushButton(app_theme.qt_text(i18n.tr("vb_ov_card_btn")), vb_ov_card)
    vb_ov_btn.setObjectName("sqSoftBtn")
    vb_ov_lay.addLayout(vb_ov_left, 1)
    vb_ov_lay.addWidget(vb_ov_btn)
    t1_lay.addWidget(vb_ov_card)

    t1_lay.addStretch(1)
    tab1_scroll.setWidget(tab1_inner)
    tabs.addTab(tab1_scroll, app_theme.qt_text(i18n.tr("stats_tab_ov")))

    # ==========================================================
    # Tab 2: 详细图表 (主题统一的原生矢量图表，无需跳转割裂窗口)
    # ==========================================================
    tab2_scroll = app_theme.make_vscroll_area(dlg)
    tab2_inner = QWidget(tab2_scroll)
    t2_lay = QVBoxLayout(tab2_inner)
    t2_lay.setContentsMargins(2, 10, 2, 4)
    t2_lay.setSpacing(10)

    night = app_theme.is_night_mode()
    c_accent = "#f0a33b" if night else "#2563eb"
    c_green = "#6ea586" if night else "#16a34a"

    # Chart 1: 14-day review forecast
    fc_card = QFrame(tab2_inner)
    fc_card.setObjectName("sqCard")
    fc_lay = QVBoxLayout(fc_card)
    fc_lay.setContentsMargins(14, 11, 14, 11)
    fc_lay.setSpacing(6)
    fc_head = QHBoxLayout()
    fc_title = QLabel(i18n.tr("ov_fc14_title"), fc_card)
    fc_title.setObjectName("sqSecTitle")
    fc_meta = QLabel(
        i18n.tr("ov_fc14_sub", tot=int(charts_data["forecast_total_14"]), avg=charts_data["forecast_avg_14"]),
        fc_card,
    )
    fc_meta.setObjectName("sqDlgSub")
    fc_head.addWidget(fc_title)
    fc_head.addStretch(1)
    fc_head.addWidget(fc_meta)
    fc_lay.addLayout(fc_head)
    fc_items = [(x["label"], int(x["count"])) for x in charts_data["forecast_14"]]
    fc_lay.addWidget(_MiniBarChartWidget(fc_items, c_accent, fc_card))
    t2_lay.addWidget(fc_card)

    # Chart 2: Recent 14-day learning trend
    tr_card = QFrame(tab2_inner)
    tr_card.setObjectName("sqCard")
    tr_lay = QVBoxLayout(tr_card)
    tr_lay.setContentsMargins(14, 11, 14, 11)
    tr_lay.setSpacing(6)
    tr_head = QHBoxLayout()
    tr_title = QLabel(i18n.tr("ov_tr14_title"), tr_card)
    tr_title.setObjectName("sqSecTitle")
    tr_meta = QLabel(
        i18n.tr("ov_tr14_sub", act=int(charts_data["recent_active_days"]), tot=int(charts_data["recent_total_words"])),
        tr_card,
    )
    tr_meta.setObjectName("sqDlgSub")
    tr_head.addWidget(tr_title)
    tr_head.addStretch(1)
    tr_head.addWidget(tr_meta)
    tr_lay.addLayout(tr_head)
    tr_items = [(x["label"], int(x["words"])) for x in charts_data["recent_14"]]
    tr_lay.addWidget(_MiniBarChartWidget(tr_items, c_green, tr_card))
    t2_lay.addWidget(tr_card)

    # Card 3: Maturity distribution
    mat = charts_data["maturity"]
    mat_total = max(1, int(mat.get("total", 0)))
    mat_card = QFrame(tab2_inner)
    mat_card.setObjectName("sqCard")
    mat_lay = QVBoxLayout(mat_card)
    mat_lay.setContentsMargins(14, 11, 14, 11)
    mat_lay.setSpacing(7)
    mat_head = QHBoxLayout()
    mat_title = QLabel(i18n.tr("ov_stage_title"), mat_card)
    mat_title.setObjectName("sqSecTitle")
    mat_tot_lbl = QLabel(i18n.tr("ov_stage_sub", tot=int(mat.get("total", 0))), mat_card)
    mat_tot_lbl.setObjectName("sqDlgSub")
    mat_head.addWidget(mat_title)
    mat_head.addStretch(1)
    mat_head.addWidget(mat_tot_lbl)
    mat_lay.addLayout(mat_head)

    mat_grid = QGridLayout()
    mat_grid.setHorizontalSpacing(14)
    mat_grid.setVerticalSpacing(6)
    for m_i, (m_lbl, m_key) in enumerate(
        (
            (i18n.tr("ov_stage_new"), "new"),
            (i18n.tr("ov_stage_learn"), "learn"),
            (i18n.tr("ov_stage_young"), "young"),
            (i18n.tr("ov_stage_mature"), "mature"),
        )
    ):
        cnt_m = int(mat.get(m_key, 0))
        pct_m = round(100 * cnt_m / mat_total) if int(mat.get("total", 0)) > 0 else 0
        cell = QVBoxLayout()
        cell.setSpacing(3)
        r_m = QHBoxLayout()
        ml = QLabel(m_lbl, mat_card)
        mv = QLabel(f"{cnt_m} ({pct_m}%)", mat_card)
        mv.setObjectName("sqDlgSub")
        r_m.addWidget(ml)
        r_m.addStretch(1)
        r_m.addWidget(mv)
        mpb = QProgressBar(mat_card)
        mpb.setRange(0, 100)
        mpb.setValue(pct_m)
        mpb.setTextVisible(False)
        mpb.setMaximumHeight(6)
        cell.addLayout(r_m)
        cell.addWidget(mpb)
        mat_grid.addLayout(cell, m_i // 2, m_i % 2)
    mat_lay.addLayout(mat_grid)
    t2_lay.addWidget(mat_card)

    # Card 4: Recent Quiz / Exam history
    qz_card = QFrame(tab2_inner)
    qz_card.setObjectName("sqCard")
    qz_lay = QVBoxLayout(qz_card)
    qz_lay.setContentsMargins(14, 11, 14, 11)
    qz_lay.setSpacing(5)
    qz_title = QLabel(i18n.tr("ov_hist_title"), qz_card)
    qz_title.setObjectName("sqSecTitle")
    qz_lay.addWidget(qz_title)
    hist_recs = list(reversed(self_test.load_quiz_history()))[:5]
    if not hist_recs:
        q_empty = QLabel(i18n.tr("ov_hist_empty"), qz_card)
        q_empty.setObjectName("sqDlgSub")
        q_empty.setWordWrap(True)
        qz_lay.addWidget(q_empty)
    else:
        for rec in hist_recs:
            kind_txt = i18n.tr("home_exam") if rec.get("is_exam") else self_test.get_mode_label(str(rec.get("mode", "")))
            row_h = QHBoxLayout()
            l_txt = QLabel(f"{rec.get('date', '')} · {kind_txt}", qz_card)
            if rec.get("est_vocab"):
                r_str = i18n.tr(
                    "ov_hist_row_vocab",
                    v=int(rec.get("est_vocab", 0)),
                    c=int(rec.get("correct", 0)),
                    t=int(rec.get("total", 0)),
                )
            else:
                r_str = i18n.tr(
                    "ov_hist_row_score",
                    s=int(rec.get("score", 0)),
                    g=rec.get("grade", ""),
                    c=int(rec.get("correct", 0)),
                    t=int(rec.get("total", 0)),
                )
            r_txt = QLabel(r_str, qz_card)
            r_txt.setObjectName("sqSecTitle")
            row_h.addWidget(l_txt)
            row_h.addStretch(1)
            row_h.addWidget(r_txt)
            qz_lay.addLayout(row_h)
    t2_lay.addWidget(qz_card)
    t2_lay.addStretch(1)
    tab2_scroll.setWidget(tab2_inner)
    tabs.addTab(tab2_scroll, i18n.tr("stats_tab_charts"))

    # ==========================================================
    # Tab 3: 实时本地学习历史 (Real-time Local Study History)
    # ==========================================================
    tab3 = QWidget(dlg)
    t3_lay = QVBoxLayout(tab3)
    t3_lay.setContentsMargins(4, 10, 4, 4)
    t3_lay.setSpacing(8)

    hist_top = QHBoxLayout()
    hist_top.setSpacing(8)
    hist_search = QLineEdit(tab3)
    hist_search.setClearButtonEnabled(True)
    hist_search.setPlaceholderText(i18n.tr("hist_search_ph"))
    hist_spk_btn = app_theme.speech_button(tab3)
    hist_clear_btn = QPushButton(i18n.tr("hist_clear_btn"), tab3)
    hist_clear_btn.setObjectName("sqGhostBtn")
    hist_top.addWidget(hist_search, 1)
    hist_top.addWidget(hist_spk_btn)
    hist_top.addWidget(hist_clear_btn)
    t3_lay.addLayout(hist_top)

    hist_sub_lbl = QLabel("", tab3)
    hist_sub_lbl.setObjectName("sqDlgSub")
    hist_sub_lbl.setWordWrap(True)
    t3_lay.addWidget(hist_sub_lbl)

    hist_card = QFrame(tab3)
    hist_card.setObjectName("sqCard")
    hc_lay = QVBoxLayout(hist_card)
    hc_lay.setContentsMargins(6, 6, 6, 6)
    hist_list = QListWidget(hist_card)
    hist_list.setFrameShape(QFrame.Shape.NoFrame)
    hist_list.setStyleSheet("background: transparent; border: none;")
    hist_list.setSpacing(2)
    hist_list.setWordWrap(False)
    hc_lay.addWidget(hist_list)
    t3_lay.addWidget(hist_card, 1)

    _HIST_OUT_LABELS = {
        "pass": "hist_out_pass",
        "mastered": "hist_out_pass",
        "corrected": "hist_out_corr",
        "again": "hist_out_again",
        "hard": "hist_out_hard",
        "good": "hist_out_good",
        "easy": "hist_out_easy",
        "quiz_ok": "hist_out_quiz_ok",
        "quiz_err": "hist_out_quiz_err",
    }
    _hist_all: list[dict[str, Any]] = data_store.load_study_history(limit=500, mw_ref=mw)

    def _populate_hist_list(filter_txt: str = "") -> None:
        with app_theme.batch_render(hist_list):
            _render_history(filter_txt)

    def _render_history(filter_txt: str) -> None:
        q = str(filter_txt or "").strip().casefold()
        hist_list.clear()
        today_s = datetime.date.today().isoformat()
        shown = 0
        for rec in _hist_all:
            w = str(rec.get("word") or "").strip()
            m = str(rec.get("meaning") or "").strip()
            dk = str(rec.get("deck") or "").strip()
            if q and q not in w.casefold() and q not in m.casefold() and q not in dk.casefold():
                continue
            dt_s = str(rec.get("date") or "")
            tm_s = str(rec.get("time") or "")
            t_str = tm_s if dt_s == today_s else (f"{dt_s[5:]} {tm_s}".strip() if len(dt_s) >= 10 else tm_s)
            out_k = _HIST_OUT_LABELS.get(str(rec.get("outcome") or "good"), "hist_out_good")
            out_lbl = i18n.tr(out_k)
            m_key = str(rec.get("mode") or "")
            if m_key in ("quiz", "exam"):
                m_lbl = i18n.tr("home_exam") if m_key == "exam" else i18n.tr("quiz_practice_btn")
            else:
                m_lbl = app_theme.get_mode_meta(m_key).get("name", m_key) if m_key else ""
            meta_tag = f"[{m_lbl} · {out_lbl}]" if m_lbl else f"[{out_lbl}]"
            line_txt = f"{t_str}   {w}   —   {m}   {meta_tag}" if m else f"{t_str}   {w}   {meta_tag}"
            it_w = QListWidgetItem(line_txt, hist_list)
            it_w.setToolTip("<qt>" + html.escape(line_txt) + "</qt>")
            it_w.setData(Qt.ItemDataRole.UserRole, rec)
            it_w.setSizeHint(QSize(0, 32))
            shown += 1
        if shown == 0:
            empty_it = QListWidgetItem(i18n.tr("filter_no_results" if q else "hist_empty"), hist_list)
            empty_it.setFlags(Qt.ItemFlag.NoItemFlags)
        hist_spk_btn.setEnabled(shown > 0)
        if shown:
            hist_list.setCurrentRow(0)
        hist_sub_lbl.setText(i18n.tr("hist_count_sub", n=len(_hist_all), shown=shown))

    def _speak_selected_hist() -> None:
        cur_it = hist_list.currentItem()
        if cur_it is None:
            return
        rec = cur_it.data(Qt.ItemDataRole.UserRole)
        if isinstance(rec, dict) and rec.get("word") and mw is not None:
            tts_player.speak_sentence_async(mw, str(rec["word"]), lang=str(rec.get("lang") or "en"))

    def _open_selected_hist(item_w: QListWidgetItem) -> None:
        rec = item_w.data(Qt.ItemDataRole.UserRole)
        if not isinstance(rec, dict):
            return
        cid_val = int(rec.get("cid") or 0)
        if cid_val > 0 and col is not None:
            try:
                card_obj = col.get_card(cid_val)
                m_tag = str(get_cfg().get("mistake_tag", "拼写易错") or "拼写易错")
                wd = browser_ui.build_word_detail_dialog(
                    col,
                    card=card_obj,
                    parent=dlg,
                    mistake_tag=m_tag,
                )
                if wd is not None:
                    app_theme.exec_once(wd)
                    return
            except Exception:
                pass
        if rec.get("word") and mw is not None:
            tts_player.speak_sentence_async(mw, str(rec["word"]), lang=str(rec.get("lang") or "en"))

    def _on_clear_hist() -> None:
        data_store.clear_study_history(mw_ref=mw)
        _hist_all.clear()
        _populate_hist_list(hist_search.text())
        app_theme.show_toast(i18n.tr("hist_cleared_toast"), period=1800, kind="info", parent=dlg)
        if col_override is None:
            _refresh_active_view()

    qconnect(hist_search.textChanged, _populate_hist_list)
    qconnect(hist_spk_btn.clicked, _speak_selected_hist)
    qconnect(hist_list.itemActivated, _open_selected_hist)
    qconnect(hist_clear_btn.clicked, _on_clear_hist)
    _populate_hist_list("")
    tabs.addTab(tab3, i18n.tr("hist_tab_title"))

    # ==========================================================
    # Tab 4: 生词本 (Vocab Book & Mastery Tracker)
    # ==========================================================
    tab4 = QWidget(dlg)
    t4_lay = QVBoxLayout(tab4)
    t4_lay.setContentsMargins(4, 10, 4, 4)
    t4_lay.setSpacing(8)

    vb_kpi_row = QHBoxLayout()
    vb_kpi_row.setSpacing(8)
    vb_kpi_val_lbls: dict[str, QLabel] = {}
    for k_id, k_tr in (
        ("total", "vb_kpi_total"),
        ("mature", "vb_kpi_mature"),
        ("learning", "vb_kpi_learn"),
        ("avg_mastery", "vb_kpi_mastery"),
    ):
        k_card = QFrame(tab4)
        k_card.setObjectName("sqCard")
        k_l = QVBoxLayout(k_card)
        k_l.setContentsMargins(10, 8, 10, 8)
        k_l.setSpacing(2)
        v_lbl = QLabel("0", k_card)
        v_lbl.setObjectName("sqStatVal")
        l_lbl = QLabel(i18n.tr(k_tr), k_card)
        l_lbl.setObjectName("sqStatLbl")
        l_lbl.setWordWrap(True)
        k_l.addWidget(v_lbl)
        k_l.addWidget(l_lbl)
        vb_kpi_row.addWidget(k_card, 1)
        vb_kpi_val_lbls[k_id] = v_lbl
    t4_lay.addLayout(vb_kpi_row)

    vb_top = QHBoxLayout()
    vb_top.setSpacing(8)
    vb_search = QLineEdit(tab4)
    vb_search.setClearButtonEnabled(True)
    vb_search.setPlaceholderText(i18n.tr("vb_search_ph"))
    vb_filter = app_theme.tune_combo(QComboBox(tab4), min_chars=8)
    for fk, ftr in (
        ("all", "vb_filter_all"),
        ("new", "vb_filter_new"),
        ("learn", "vb_filter_learn"),
        ("mature", "vb_filter_mature"),
        ("lapse", "vb_filter_lapse"),
    ):
        vb_filter.addItem(i18n.tr(ftr), fk)
    vb_spk_btn = app_theme.speech_button(tab4)
    vb_add_btn = QPushButton(app_theme.qt_text(i18n.tr("vb_btn_add")), tab4)
    vb_add_btn.setObjectName("sqSoftBtn")
    vb_study_btn = QPushButton(app_theme.qt_text(i18n.tr("vb_btn_study")), tab4)
    vb_study_btn.setObjectName("sqPrimaryBtn")
    vb_top.addWidget(vb_search, 1)
    vb_top.addWidget(vb_filter)
    vb_top.addWidget(vb_spk_btn)
    vb_top.addWidget(vb_add_btn)
    vb_top.addWidget(vb_study_btn)
    t4_lay.addLayout(vb_top)

    vb_sub_lbl = QLabel("", tab4)
    vb_sub_lbl.setObjectName("sqDlgSub")
    vb_sub_lbl.setWordWrap(True)
    t4_lay.addWidget(vb_sub_lbl)

    vb_list_card = QFrame(tab4)
    vb_list_card.setObjectName("sqCard")
    vbl_lay = QVBoxLayout(vb_list_card)
    vbl_lay.setContentsMargins(6, 6, 6, 6)
    vb_list = QListWidget(vb_list_card)
    vb_list.setFrameShape(QFrame.Shape.NoFrame)
    vb_list.setStyleSheet("background: transparent; border: none;")
    vb_list.setSpacing(2)
    vb_list.setWordWrap(False)
    vbl_lay.addWidget(vb_list)
    t4_lay.addWidget(vb_list_card, 1)

    _vb_state_labels = {
        "new": i18n.tr("fin_state_new"),
        "learn": i18n.tr("fin_state_learn"),
        "mature": i18n.tr("fin_state_mature"),
        "lapse": i18n.tr("fin_state_lapse"),
    }
    vb_store: dict[str, Any] = dict(vb_data)

    def _sync_vb_kpis() -> None:
        vb_kpi_val_lbls["total"].setText(str(int(vb_store.get("total", 0))))
        vb_kpi_val_lbls["mature"].setText(str(int(vb_store.get("mature", 0))))
        vb_kpi_val_lbls["learning"].setText(str(int(vb_store.get("learning", 0))))
        vb_kpi_val_lbls["avg_mastery"].setText(f"{int(vb_store.get('avg_mastery', 0))}%")
        vb_ov_s.setText(
            i18n.tr(
                "vb_ov_card_stat",
                tot=int(vb_store.get("total", 0)),
                mat=int(vb_store.get("mature", 0)),
                pct=int(vb_store.get("avg_mastery", 0)),
            )
        )

    def _populate_vb_list() -> None:
        with app_theme.batch_render(vb_list):
            _render_vocabulary()

    def _render_vocabulary() -> None:
        q = str(vb_search.text() or "").strip().casefold()
        st_f = str(vb_filter.currentData() or "all")
        vb_list.clear()
        items = list(vb_store.get("items") or [])
        shown = 0
        for rec in items:
            if st_f != "all" and rec.get("state") != st_f:
                continue
            w = str(rec.get("word") or "")
            ph = str(rec.get("phon") or "")
            gl = str(rec.get("gloss") or "")
            dk = str(rec.get("deck") or "")
            if q and q not in w.casefold() and q not in gl.casefold() and q not in ph.casefold() and q not in dk.casefold():
                continue
            st_lbl = _vb_state_labels.get(str(rec.get("state") or "new"), str(rec.get("state") or ""))
            mpct = int(rec.get("mastery_pct", 0))
            ph_part = f"  {ph}" if ph else ""
            gl_part = f"  —  {gl}" if gl else ""
            dk_part = f"  ({dk})" if dk else ""
            line = f"{w}{ph_part}{gl_part}   [{st_lbl} · {mpct}%]{dk_part}"
            it_w = QListWidgetItem(line, vb_list)
            it_w.setToolTip("<qt>" + html.escape(line) + "</qt>")
            it_w.setData(Qt.ItemDataRole.UserRole, rec)
            it_w.setSizeHint(QSize(0, 34))
            shown += 1
        if shown == 0:
            empty_it = QListWidgetItem(i18n.tr("filter_no_results" if q or st_f != "all" else "vb_empty"), vb_list)
            empty_it.setFlags(Qt.ItemFlag.NoItemFlags)
        vb_sub_lbl.setText(i18n.tr("vb_count_sub", tot=len(items), shown=shown))
        if vb_pending:
            vb_sub_lbl.setText(vb_sub_lbl.text() + " …")
        vb_study_btn.setEnabled(shown > 0 and not vb_pending)
        vb_spk_btn.setEnabled(shown > 0)
        if shown:
            vb_list.setCurrentRow(0)

    # Continue past the old 500-card cap in bounded batches on the collection's GUI thread.
    vb_gloss = data_store.get_cached_gloss_map(i18n.get_study_lang(), mw_ref=mw) if vb_pending else {}
    vb_timer = QTimer(dlg)
    vb_timer.setInterval(20)
    qconnect(dlg.finished, lambda *_: vb_timer.stop())

    def _extend_vocab() -> None:
        if not vb_pending or (col_override is None and getattr(mw, "col", None) is not col):
            vb_timer.stop()
            return
        try:
            batch = _vocab_batch(col, vb_pending[:80], vb_seen, vb_gloss,
                                 str(cfg.get("mistake_tag") or "拼写易错").strip())
            del vb_pending[:80]
            vb_store["items"].extend(batch["items"])
            for key in ("total", "mature", "learning", "new_cnt", "lapse_cnt"):
                vb_store[key] += batch[key]
            if not vb_pending:
                vb_timer.stop()
                vb_gloss.clear()
                vb_store["avg_mastery"] = round(sum(x["mastery_pct"] for x in vb_store["items"]) /
                                                max(1, vb_store["total"]))
                _sync_vb_kpis()
                _populate_vb_list()
        except Exception:
            vb_timer.stop()
            vb_gloss.clear()
            vb_pending.clear()
            _populate_vb_list()
            import traceback
            traceback.print_exc()

    qconnect(vb_timer.timeout, _extend_vocab)

    def _reload_vb_data() -> None:
        vb_timer.stop()
        vb_pending.clear()
        vb_seen.clear()
        vb_gloss.clear()
        fresh = _collect_vocab_book_entries(col, get_cfg(), pending=vb_pending, seen_nids=vb_seen)
        if vb_pending:
            vb_gloss.update(data_store.get_cached_gloss_map(i18n.get_study_lang(), mw_ref=mw))
            vb_timer.start()
        vb_store.clear()
        vb_store.update(fresh)
        _sync_vb_kpis()
        _populate_vb_list()

    def _speak_selected_vb() -> None:
        cur_it = vb_list.currentItem()
        if cur_it is None:
            return
        rec = cur_it.data(Qt.ItemDataRole.UserRole)
        if isinstance(rec, dict) and rec.get("word") and mw is not None:
            tts_player.speak_sentence_async(mw, str(rec["word"]), lang=str(rec.get("lang") or "en"))

    def _open_selected_vb(item_w: QListWidgetItem) -> None:
        rec = item_w.data(Qt.ItemDataRole.UserRole)
        if not isinstance(rec, dict):
            return
        cid_val = int(rec.get("cid") or 0)
        if cid_val > 0 and col is not None:
            try:
                card_obj = col.get_card(cid_val)
                m_tag = str(get_cfg().get("mistake_tag", "拼写易错") or "拼写易错")
                wd = browser_ui.build_word_detail_dialog(
                    col,
                    card=card_obj,
                    parent=dlg,
                    mistake_tag=m_tag,
                    on_changed_cb=_reload_vb_data,
                )
                if wd is not None:
                    app_theme.exec_once(wd)
                    return
            except Exception:
                pass
        if rec.get("word") and mw is not None:
            tts_player.speak_sentence_async(mw, str(rec["word"]), lang=str(rec.get("lang") or "en"))

    def _on_vb_quick_add() -> None:
        def _after_add() -> None:
            _reload_vb_data()
            if col_override is None:
                _refresh_active_view()

        quick_add.open_quick_add_dialog(on_saved_cb=_after_add, cfg=get_cfg())

    def _on_vb_study() -> None:
        if col is None:
            return
        items = [vb_list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(vb_list.count())]
        cids = [int(x["cid"]) for x in items if x and int(x.get("cid") or 0) > 0][:60]
        if not cids or col_override is not None:
            return
        filtered = bool(vb_search.text().strip()) or vb_filter.currentData() not in (None, "all")
        roles_now = deck_registry.resolve_roles(col, get_cfg())
        v_did = int(roles_now.get("vocab_did") or 0)
        if v_did > 0 and not filtered:
            # If the vocab deck has due cards today, study it directly; otherwise start a non-rescheduling drill
            try:
                tree = col.sched.deck_due_tree()
                due_n = 0
                for node in getattr(tree, "children", []):
                    if int(node.deck_id) == v_did:
                        due_n = int(node.new_count) + int(node.learn_count) + int(node.review_count)
                        break
                if due_n > 0:
                    dlg.accept()
                    if get_cfg().get("smart_enabled", True):
                        free_practice.set_smart_deck(v_did, regular=True)
                    _start_deck_review(v_did)
                    return
            except Exception:
                pass
        if free_practice.pending_count(col):
            app_theme.show_toast(i18n.tr("practice_pending"), kind="info", parent=dlg)
            return
        did_flt, cnt_flt = free_practice.start_group_practice(col, cids, reschedule=False)
        if cnt_flt > 0:
            dlg.accept()
            _start_configured_extra(did_flt, mixed=True)
        else:
            app_theme.show_toast(i18n.tr("toast_group_empty"), kind="info", parent=dlg)

    qconnect(vb_search.textChanged, lambda _t: _populate_vb_list())
    qconnect(vb_filter.currentIndexChanged, lambda _i: _populate_vb_list())
    qconnect(vb_spk_btn.clicked, _speak_selected_vb)
    qconnect(vb_list.itemActivated, _open_selected_vb)
    qconnect(vb_add_btn.clicked, _on_vb_quick_add)
    qconnect(vb_study_btn.clicked, _on_vb_study)
    _sync_vb_kpis()
    _populate_vb_list()
    if vb_pending:
        vb_timer.start()
    vb_tab_idx = tabs.addTab(tab4, app_theme.qt_text(i18n.tr("stats_tab_vocab")))
    qconnect(vb_ov_btn.clicked, lambda: tabs.setCurrentIndex(vb_tab_idx))

    if 0 <= int(initial_tab) < tabs.count():
        tabs.setCurrentIndex(int(initial_tab))

    root.addWidget(tabs, 1)

    m_cnt = _count_mistake_cards(col)
    btn_row = QHBoxLayout()
    btn_row.setSpacing(10)
    native_btn = QPushButton(i18n.tr("stats_native_btn"), dlg)
    native_btn.setObjectName("sqGhostBtn")
    native_btn.setToolTip(i18n.tr("ov_native_tip"))
    mistake_btn = QPushButton(i18n.tr("set_mistake_book_n", n=m_cnt) if m_cnt > 0 else i18n.tr("set_mistake_book"), dlg)
    mistake_btn.setObjectName("sqSoftBtn")
    close_btn = QPushButton(app_theme.qt_text(i18n.tr("common_close")), dlg)
    close_btn.setObjectName("sqGhostBtn")
    close_btn.setDefault(True)

    qconnect(native_btn.clicked, _open_raw_stats_window)
    qconnect(mistake_btn.clicked, lambda: _open_mistake_book_from_dialog(dlg, accept_on_open=True, col_override=col))
    qconnect(close_btn.clicked, dlg.accept)

    btn_row.addWidget(native_btn)
    btn_row.addWidget(mistake_btn)
    btn_row.addStretch(1)
    btn_row.addWidget(close_btn)
    root.addLayout(btn_row)
    app_theme._polish_input_controls(dlg, app_theme.is_night_mode())
    dlg._sq_overview = {  # type: ignore[attr-defined]
        "tabs": tabs,
        "mistake_btn": mistake_btn,
        "native_btn": native_btn,
        "close_btn": close_btn,
        "hist_list": hist_list,
        "hist_search": hist_search,
        "hist_clear_btn": hist_clear_btn,
        "vocab_list": vb_list,
        "vocab_search": vb_search,
        "vocab_filter": vb_filter,
        "vocab_add_btn": vb_add_btn,
        "vocab_study_btn": vb_study_btn,
        "vocab_ov_btn": vb_ov_btn,
        "vocab_store": vb_store,
    }
    return dlg


def _show_overview_stats_dialog(initial_tab: int = 0) -> None:
    global _overview_stats_dlg
    if _overview_stats_dlg is not None:
        try:
            _overview_stats_dlg.close()
        except Exception:
            pass
        _overview_stats_dlg = None
    dlg = _build_overview_stats_dialog(parent=mw, initial_tab=initial_tab)
    _show_tool_window("_overview_stats_dlg", dlg)


def _get_fsrs_helper_module() -> Any:
    """Return the loaded FSRS Helper add-on module (759844606) if available."""
    return sys.modules.get("759844606")


def _build_fsrs_helper_dialog(parent: Any = None) -> QDialog:
    """Build a unified Light/Dark dialog consolidating FSRS Helper tools."""
    fsrs_mod = _get_fsrs_helper_module()
    cfg_obj = getattr(fsrs_mod, "config", None) if fsrs_mod is not None else None
    days_count = int(getattr(cfg_obj, "days_to_reschedule", 7) or 7) if cfg_obj is not None else 7

    dlg = QDialog(parent or mw)
    dlg.setWindowTitle(i18n.tr("tool_fsrs"))
    dlg.setMinimumWidth(480)
    if i18n.is_rtl():
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app_theme.apply_dialog_theme(dlg)

    root = QVBoxLayout(dlg)
    root.setContentsMargins(18, 16, 18, 14)
    root.setSpacing(10)

    title_lbl = QLabel(i18n.tr("tool_fsrs"), dlg)
    title_lbl.setObjectName("sqDlgTitle")
    sub_lbl = QLabel(i18n.tr("fsrs_sub"), dlg)
    sub_lbl.setObjectName("sqDlgSub")
    sub_lbl.setWordWrap(True)
    root.addWidget(title_lbl)
    root.addWidget(sub_lbl)

    action_btns: dict[str, QPushButton] = {}

    def _run_fsrs_action(attr_name: str, label: str) -> None:
        mod = _get_fsrs_helper_module()
        fn = getattr(mod, attr_name, None) if mod is not None else None
        if not callable(fn):
            _toast(i18n.tr("fsrs_missing", name=label), period=2400, kind="info")
            return
        try:
            fn(None)
        except Exception as exc:
            _toast(i18n.tr("fsrs_op_fail", err=exc), period=2600, kind="error")

    sched_card = QFrame(dlg)
    sched_card.setObjectName("sqCard")
    sc_lay = QVBoxLayout(sched_card)
    sc_lay.setContentsMargins(14, 12, 14, 12)
    sc_lay.setSpacing(8)
    sc_title = QLabel(i18n.tr("fsrs_sec_batch"), sched_card)
    sc_title.setObjectName("sqSecTitle")
    sc_lay.addWidget(sc_title)

    sched_grid = QGridLayout()
    sched_grid.setHorizontalSpacing(8)
    sched_grid.setVerticalSpacing(6)
    sched_specs = [
        (i18n.tr("fsrs_btn_resched_all"), "reschedule"),
        (i18n.tr("fsrs_btn_resched_rec", d=days_count), "reschedule_recent"),
        (i18n.tr("fsrs_btn_free_days"), "schedule_break"),
        (i18n.tr("fsrs_btn_postpone"), "postpone"),
        (i18n.tr("fsrs_btn_advance"), "advance"),
        (i18n.tr("fsrs_btn_flatten"), "flatten"),
        (i18n.tr("fsrs_btn_disperse"), "disperse_siblings"),
        (i18n.tr("fsrs_btn_easy_days"), "easy_days"),
    ]
    for idx, (lbl, attr_name) in enumerate(sched_specs):
        btn = QPushButton(lbl, sched_card)
        btn.setObjectName("sqGhostBtn")
        btn.setEnabled(callable(getattr(fsrs_mod, attr_name, None)) if fsrs_mod is not None else False)
        qconnect(btn.clicked, lambda _=False, a=attr_name, t=lbl: _run_fsrs_action(a, t))
        sched_grid.addWidget(btn, idx // 2, idx % 2)
        action_btns[lbl] = btn
    sc_lay.addLayout(sched_grid)
    root.addWidget(sched_card)

    fix_card = QFrame(dlg)
    fix_card.setObjectName("sqCard")
    fx_lay = QVBoxLayout(fix_card)
    fx_lay.setContentsMargins(14, 12, 14, 12)
    fx_lay.setSpacing(8)
    fx_title = QLabel(i18n.tr("fsrs_sec_fix"), fix_card)
    fx_title.setObjectName("sqSecTitle")
    fx_lay.addWidget(fx_title)

    fix_grid = QGridLayout()
    fix_grid.setHorizontalSpacing(8)
    fix_grid.setVerticalSpacing(6)
    fix_specs = [
        (i18n.tr("fsrs_btn_fix_hard"), "remedy_hard_misuse"),
        (i18n.tr("fsrs_btn_undo_hard"), "undo_remedy"),
        (i18n.tr("fsrs_btn_del_red"), "clear_manual_rescheduling"),
        (i18n.tr("fsrs_btn_clear_custom"), "clear_custom_data"),
    ]
    for idx, (lbl, attr_name) in enumerate(fix_specs):
        btn = QPushButton(lbl, fix_card)
        btn.setObjectName("sqGhostBtn")
        btn.setEnabled(callable(getattr(fsrs_mod, attr_name, None)) if fsrs_mod is not None else False)
        qconnect(btn.clicked, lambda _=False, a=attr_name, t=lbl: _run_fsrs_action(a, t))
        fix_grid.addWidget(btn, idx // 2, idx % 2)
        action_btns[lbl] = btn
    fx_lay.addLayout(fix_grid)
    root.addWidget(fix_card)

    opt_card = QFrame(dlg)
    opt_card.setObjectName("sqCard")
    op_lay = QVBoxLayout(opt_card)
    op_lay.setContentsMargins(14, 12, 14, 12)
    op_lay.setSpacing(6)
    op_title = QLabel(i18n.tr("fsrs_sec_auto"), opt_card)
    op_title.setObjectName("sqSecTitle")
    op_lay.addWidget(op_title)

    cbs: dict[str, QCheckBox] = {}
    opt_specs = [
        ("auto_reschedule_after_sync", i18n.tr("fsrs_chk_sync")),
        ("auto_disperse_when_review", i18n.tr("fsrs_chk_disperse")),
        ("show_true_retention", i18n.tr("fsrs_chk_true_ret")),
        ("display_memory_state", i18n.tr("fsrs_chk_dsr")),
    ]
    for cfg_key, lbl in opt_specs:
        cb = app_theme.make_wrap_checkbox(lbl, opt_card)
        cb.setEnabled(cfg_obj is not None)
        if cfg_obj is not None:
            cb.setChecked(bool(getattr(cfg_obj, cfg_key, False)))

            def _on_opt_toggled(checked: bool, key: str = cfg_key) -> None:
                mod = _get_fsrs_helper_module()
                c_obj = getattr(mod, "config", None) if mod is not None else None
                if c_obj is None:
                    return
                try:
                    setattr(c_obj, key, bool(checked))
                    adj = getattr(mod, "adjust_menu", None)
                    if callable(adj):
                        adj()
                except Exception:
                    pass

            qconnect(cb.toggled, _on_opt_toggled)
        op_lay.addWidget(cb)
        cbs[cfg_key] = cb
    root.addWidget(opt_card)

    btn_row = QHBoxLayout()
    btn_row.addStretch(1)
    close_btn = QPushButton(app_theme.qt_text(i18n.tr("common_close")), dlg)
    close_btn.setObjectName("sqGhostBtn")
    close_btn.setDefault(True)
    qconnect(close_btn.clicked, dlg.accept)
    btn_row.addWidget(close_btn)
    root.addLayout(btn_row)

    dlg._sq_fsrs_helper = {  # type: ignore[attr-defined]
        "action_btns": action_btns,
        "cbs": cbs,
        "close_btn": close_btn,
    }
    return dlg


def _open_fsrs_helper_dialog(parent: Any = None) -> None:
    global _fsrs_helper_dlg
    if _get_fsrs_helper_module() is None:
        _toast(i18n.tr("fsrs_addon_missing"), period=2400, kind="info")
        return
    if _fsrs_helper_dlg is not None:
        try:
            if _fsrs_helper_dlg.isVisible():
                _fsrs_helper_dlg.raise_()
                _fsrs_helper_dlg.activateWindow()
                return
            _fsrs_helper_dlg.close()
        except Exception:
            pass
        _fsrs_helper_dlg = None
    dlg = _build_fsrs_helper_dialog(parent=mw or parent)
    _show_tool_window("_fsrs_helper_dlg", dlg)


# Name, localized support and contribution keys, featured status.
_CONTRIBUTORS = (
    ("TeCyad", "individual_support", "contribution_work", True),
)


def _contributors_dialog(parent):
    win = QDialog(parent)
    win.setWindowTitle(i18n.tr("contributors"))
    if i18n.is_rtl():
        win.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app_theme.apply_dialog_theme(win)
    layout = QVBoxLayout(win)
    layout.setContentsMargins(14, 12, 14, 12)
    layout.setSpacing(10)
    card = QFrame(win)
    card.setObjectName("sqCard")
    body = QVBoxLayout(card)
    body.setContentsMargins(14, 10, 14, 10)
    body.setSpacing(4)
    body.setAlignment(Qt.AlignmentFlag.AlignTop)
    for index, (person, support_key, work_key, featured) in enumerate(_CONTRIBUTORS):
        if index:
            body.addSpacing(6)
            rule = QFrame(card)
            rule.setFrameShape(QFrame.Shape.HLine)
            body.addWidget(rule)
            body.addSpacing(6)
        header = QHBoxLayout()
        name = QLabel(person, card)
        name.setTextFormat(Qt.TextFormat.PlainText)
        name.setWordWrap(True)
        name.setObjectName("sqDlgTitle" if featured else "sqSecTitle")
        header.addWidget(name, 1)
        if support_key:
            support = QLabel(i18n.tr(support_key), card)
            support.setObjectName("sqDlgSub")
            support.setWordWrap(support.sizeHint().width() > 245)
            header.addWidget(support)
        body.addLayout(header)
        if work_key:
            parts = i18n.tr(work_key).splitlines()
            description = " · ".join(parts)
            if featured and len(parts) > 2:
                description = parts[0] + "\n" + " · ".join(parts[1:])
            work = QLabel(description, card)
            work.setTextFormat(Qt.TextFormat.PlainText)
            work.setWordWrap(True)
            body.addWidget(work)
    width = min(470, max(360, parent.width()-32))
    card.ensurePolished()
    height = body.heightForWidth(width-32)+6
    if height > 340:
        scroll = app_theme.make_vscroll_area(win)
        scroll.setWidget(card)
        layout.addWidget(scroll)
    else:
        layout.addWidget(card)
    close = QPushButton(app_theme.qt_text(i18n.tr("common_close")), win)
    close.setObjectName("sqSoftBtn")
    close.clicked.connect(win.accept)
    layout.addWidget(close, 0, Qt.AlignmentFlag.AlignTrailing)
    win.resize(width, min(height,340)+34+close.sizeHint().height())
    return win


def _build_settings_dialog(parent: Any = None) -> tuple[QDialog, dict[str, QRadioButton], dict[str, QCheckBox]]:
    cfg = get_cfg()
    col = getattr(mw, "col", None) if mw is not None else None
    dlg = QDialog(parent or mw)
    dlg.setWindowTitle(i18n.tr("set_win_title"))
    dlg.setMinimumSize(580, 480)
    dlg.resize(680, 620)
    if i18n.is_rtl():
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app_theme.apply_dialog_theme(dlg)

    root = QVBoxLayout(dlg)
    root.setContentsMargins(20, 18, 20, 16)
    root.setSpacing(12)

    title_lbl = QLabel(i18n.tr("set_title"), dlg)
    title_lbl.setObjectName("sqDlgTitle")
    root.addWidget(title_lbl)

    tabs = QTabWidget(dlg)
    tabs.setObjectName("sqFlatTabs")
    if tabs.tabBar() is not None:
        tabs.tabBar().setDrawBase(False)

    # ---- Tab 1: Training Mode & Preferences ----
    is_cjk_ui = i18n.get_lang() in ("zh_CN", "zh_TW", "ja_JP", "ko_KR")
    tab_train_scroll = app_theme.make_vscroll_area(dlg)
    tab_train = QWidget(tab_train_scroll)
    t1_lay = QVBoxLayout(tab_train)
    t1_lay.setContentsMargins(2, 6, 8, 6)
    t1_lay.setSpacing(12)

    mode_card = QFrame(tab_train)
    mode_card.setObjectName("sqCard")
    mc_layout = QVBoxLayout(mode_card)
    mc_layout.setContentsMargins(16, 14, 16, 14)
    mc_layout.setSpacing(10)
    mc_title = QLabel(i18n.tr("set_mode_sec"), mode_card)
    mc_title.setObjectName("sqSecTitle")
    mc_layout.addWidget(mc_title)

    mode_grid = QGridLayout()
    mode_grid.setHorizontalSpacing(18)
    mode_grid.setVerticalSpacing(8)
    mode_grid.setColumnStretch(0, 1)
    mode_grid.setColumnStretch(1, 1)
    mode_group = QButtonGroup(mode_card)
    radios: dict[str, Any] = {}
    mode_keys = ("smart", "syllable", "blind", "context", "shadow", "listen", "off")
    for idx, key in enumerate(mode_keys):
        rb = app_theme.make_wrap_radio(
            i18n.tr("smart_title") if key == "smart" else _mode_opt_label(key),
            mode_card,
            group=mode_group,
            checked=(("smart" if cfg.get("smart_enabled", True) else cfg.get("mode", "syllable")) == key),
        )
        mode_grid.addWidget(rb, idx // 2, idx % 2)
        radios[key] = rb
    mc_layout.addLayout(mode_grid)
    t1_lay.addWidget(mode_card)

    opt_card = QFrame(tab_train)
    opt_card.setObjectName("sqCard")
    oc_layout = QVBoxLayout(opt_card)
    oc_layout.setContentsMargins(16, 14, 16, 14)
    oc_layout.setSpacing(10)
    oc_title = QLabel(i18n.tr("set_pref_sec"), opt_card)
    oc_title.setObjectName("sqSecTitle")
    oc_layout.addWidget(oc_title)

    opt_cols = 2 if is_cjk_ui else 1
    opt_grid = QGridLayout()
    opt_grid.setHorizontalSpacing(18)
    opt_grid.setVerticalSpacing(7)
    for col_i in range(opt_cols):
        opt_grid.setColumnStretch(col_i, 1)
    checks: dict[str, Any] = {}
    smart_grid = QGridLayout()
    smart_grid.setHorizontalSpacing(18)
    smart_grid.setVerticalSpacing(6)
    for column in range(opt_cols):
        smart_grid.setColumnStretch(column, 1)
    mc_layout.addLayout(smart_grid)
    for index, key in enumerate(("smart_guided", "smart_focus", "smart_single_group", "smart_explore")):
        check = app_theme.make_wrap_checkbox(i18n.tr(key), mode_card, checked=bool(cfg.get(key, False)))
        check.setVisible(radios["smart"].isChecked())
        radios["smart"].toggled.connect(check.setVisible)
        smart_grid.addWidget(check, index // opt_cols, index % opt_cols)
        checks[key] = check
    checks["smart_single_group"].toggled.connect(checks["smart_explore"].setDisabled)
    checks["smart_explore"].setDisabled(checks["smart_single_group"].isChecked())
    opt_items = [
        ("show_meaning_hint", i18n.tr("set_opt_meaning")),
        ("lenient_accents", i18n.tr("set_opt_accents")),
        ("require_correction", i18n.tr("set_opt_correct")),
        ("auto_flip_on_pass", i18n.tr("set_opt_flip")),
        ("spelling_grade", i18n.tr("set_spelling_grade")),
        ("show_syllables_on_back", i18n.tr("set_opt_syl_back")),
        ("fold_back_details", i18n.tr("set_opt_fold_back")),
        ("auto_tag_mistakes", i18n.tr("set_opt_tag_err")),
        ("auto_clear_mastered_mistake", i18n.tr("set_opt_clear_err")),
        ("sound_effects", i18n.tr("set_opt_sound")),
    ]
    for idx, (key, label) in enumerate(opt_items):
        cb = app_theme.make_wrap_checkbox(
            label,
            opt_card,
            checked=bool(cfg.get(key, DEFAULT_CONFIG.get(key, False))),
        )
        opt_grid.addWidget(cb, idx // opt_cols, idx % opt_cols)
        checks[key] = cb
    oc_layout.addLayout(opt_grid)
    t1_lay.addWidget(opt_card)

    weight_card = QFrame(tab_train)
    weight_card.setObjectName("sqCard")
    wc_layout = QVBoxLayout(weight_card)
    wc_layout.setContentsMargins(16, 14, 16, 14)
    wc_layout.setSpacing(10)
    wc_title = QLabel(i18n.tr("set_weight_sec"), weight_card)
    wc_title.setObjectName("sqSecTitle")
    wc_title.setWordWrap(True)
    wc_layout.addWidget(wc_title)

    weight_row = QHBoxLayout()
    weight_row.setSpacing(10)
    weight_row.addWidget(QLabel(i18n.tr("set_weight_lbl"), weight_card))
    weight_combo = app_theme.tune_combo(QComboBox(weight_card), min_chars=12)
    cur_w = float(cfg.get("early_review_weight", 0.5))
    w_idx = 1
    for idx, (wv, wlbl) in enumerate(free_practice.get_early_weight_choices()):
        weight_combo.addItem(wlbl, wv)
        if abs(wv - cur_w) < 0.05:
            w_idx = idx
    weight_combo.setCurrentIndex(w_idx)
    weight_row.addWidget(weight_combo, 1)
    wc_layout.addLayout(weight_row)
    t1_lay.addWidget(weight_card)
    t1_lay.addStretch(1)
    tab_train_scroll.setWidget(tab_train)
    tabs.addTab(tab_train_scroll, app_theme.qt_text(i18n.tr("set_tab_train")))

    # ---- Tab 2: Learning Goal & Rename-Safe Deck Bindings ----
    tab_goal_scroll = app_theme.make_vscroll_area(dlg)
    tab_goal = QWidget(tab_goal_scroll)
    t2_lay = QVBoxLayout(tab_goal)
    t2_lay.setContentsMargins(2, 6, 8, 6)
    t2_lay.setSpacing(12)

    goal_card = QFrame(tab_goal)
    goal_card.setObjectName("sqCard")
    gc_lay = QVBoxLayout(goal_card)
    gc_lay.setContentsMargins(16, 14, 16, 14)
    gc_lay.setSpacing(10)
    gc_title = QLabel(i18n.tr("set_goal_sec"), goal_card)
    gc_title.setObjectName("sqSecTitle")
    gc_title.setWordWrap(True)
    gc_lay.addWidget(gc_title)

    g_form = QFormLayout()
    g_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
    g_form.setHorizontalSpacing(14)
    g_form.setVerticalSpacing(10)

    set_plan_tlang_combo = app_theme.tune_combo(QComboBox(goal_card), min_chars=12)
    cur_plan_tlang = _resolve_default_plan_target_lang(cfg, col)
    for tl_k in _PLAN_TARGET_LANGS:
        set_plan_tlang_combo.addItem(i18n.tr(f"study_lang_{tl_k}"), tl_k)
    set_plan_tlang_combo.setCurrentIndex(max(0, set_plan_tlang_combo.findData(cur_plan_tlang)))

    set_plan_sc_combo = app_theme.tune_combo(QComboBox(goal_card), min_chars=12)
    cur_plan_sc = str(cfg.get("plan_scenario") or "exam").strip().lower()
    if cur_plan_sc not in _ONB_PLAN_SCENARIO_MAP:
        cur_plan_sc = "exam"
    for sc_k, sc_tr, _, _ in _ONB_PLAN_SCENARIOS:
        set_plan_sc_combo.addItem(i18n.tr(sc_tr), sc_k)
    set_plan_sc_combo.setCurrentIndex(max(0, set_plan_sc_combo.findData(cur_plan_sc)))

    set_plan_sub_combo = app_theme.tune_combo(QComboBox(goal_card), min_chars=12)
    cur_plan_sub = str(cfg.get("plan_subfocus") or "").strip().lower()

    def _populate_set_subfocus(
        sc_k: str,
        tlang_k: str | None = None,
        keep_sub: str | None = None,
    ) -> None:
        eff_tl = str(tlang_k if tlang_k is not None else (set_plan_tlang_combo.currentData() or "en"))
        subs = _get_plan_subfocus_options(sc_k, eff_tl)
        tgt = keep_sub if keep_sub is not None else str(set_plan_sub_combo.currentData() or "")
        set_plan_sub_combo.blockSignals(True)
        set_plan_sub_combo.clear()
        for sub_k, sub_tr in subs:
            set_plan_sub_combo.addItem(i18n.tr(sub_tr), sub_k)
        set_plan_sub_combo.setCurrentIndex(max(0, set_plan_sub_combo.findData(tgt)))
        set_plan_sub_combo.blockSignals(False)

    _populate_set_subfocus(cur_plan_sc, cur_plan_tlang, keep_sub=cur_plan_sub)

    set_plan_mins_combo = app_theme.tune_combo(QComboBox(goal_card), min_chars=12)
    try:
        cur_plan_mins = int(cfg.get("plan_daily_mins") or 20)
    except Exception:
        cur_plan_mins = 20
    for m_val, m_tr in _ONB_PLAN_MINS:
        set_plan_mins_combo.addItem(i18n.tr(m_tr), m_val)
    set_plan_mins_combo.setCurrentIndex(max(0, set_plan_mins_combo.findData(cur_plan_mins)))

    set_plan_lvl_combo = app_theme.tune_combo(QComboBox(goal_card), min_chars=12)
    cur_plan_lvl = str(cfg.get("plan_target_level") or "fluent").strip().lower()
    if cur_plan_lvl not in proficiency.PLAN_TARGET_WORDS:
        cur_plan_lvl = "fluent"
    for l_k, l_tr, _ in _ONB_PLAN_LEVELS:
        set_plan_lvl_combo.addItem(i18n.tr(l_tr), l_k)
    set_plan_lvl_combo.setCurrentIndex(max(0, set_plan_lvl_combo.findData(cur_plan_lvl)))

    g_name, g_date = deck_registry.get_goal_meta(cfg)
    goal_name_edit = QLineEdit(g_name, goal_card)
    goal_name_edit.setMinimumWidth(0)
    goal_name_edit.setPlaceholderText(_plan_goal_placeholder(cur_plan_tlang))

    set_date_row = QHBoxLayout()
    set_date_row.setSpacing(6)
    exam_date_edit = app_theme.create_date_input(g_date, goal_card)
    exam_date_edit.setPlaceholderText(i18n.tr("set_date_ph"))
    set_pick_date_btn = QPushButton(app_theme.qt_text(i18n.tr("plan_pick_date_btn")), goal_card)
    set_pick_date_btn.setObjectName("sqGhostBtn")
    set_auto_date_btn = QPushButton(app_theme.qt_text(i18n.tr("onb_plan_auto_date")), goal_card)
    set_auto_date_btn.setObjectName("sqSoftBtn")
    set_date_row.addWidget(exam_date_edit, 1)
    set_date_row.addWidget(set_pick_date_btn)
    set_date_row.addWidget(set_auto_date_btn)

    g_form.addRow(i18n.tr("onb_plan_tlang_lbl"), set_plan_tlang_combo)
    g_form.addRow(i18n.tr("onb_plan_scene_lbl"), set_plan_sc_combo)
    g_form.addRow(i18n.tr("onb_plan_sub_lbl"), set_plan_sub_combo)
    g_form.addRow(i18n.tr("onb_plan_mins_lbl"), set_plan_mins_combo)
    g_form.addRow(i18n.tr("onb_plan_level_lbl"), set_plan_lvl_combo)
    g_form.addRow(i18n.tr("set_goal_name"), goal_name_edit)
    g_form.addRow(i18n.tr("set_goal_date"), set_date_row)
    gc_lay.addLayout(g_form)

    set_date_err_lbl = QLabel("", goal_card)
    set_date_err_lbl.setObjectName("sqFieldErr")
    set_date_err_lbl.setWordWrap(True)
    set_date_err_lbl.setVisible(False)
    gc_lay.addWidget(set_date_err_lbl)

    def _refresh_set_date_state(commit: bool = False) -> str:
        raw_t = exam_date_edit.text().strip()
        d_st, _d_obj, d_iso = _parse_target_date(raw_t)
        if not commit:
            # Never show red errors mid-typing; clear stale errors while user edits
            exam_date_edit.setInvalid(False)
            set_date_err_lbl.setVisible(False)
            return d_st
        is_bad = d_st in ("invalid", "past", "too_far")
        exam_date_edit.setInvalid(is_bad)
        if d_st == "ok" and d_iso:
            exam_date_edit.normalize_digits()
        if d_st == "past":
            set_date_err_lbl.setText(i18n.tr("plan_date_past_toast"))
            set_date_err_lbl.setVisible(True)
        elif d_st == "too_far":
            set_date_err_lbl.setText(i18n.tr("plan_date_far_toast"))
            set_date_err_lbl.setVisible(True)
        elif d_st == "invalid":
            set_date_err_lbl.setText(i18n.tr("set_date_err"))
            set_date_err_lbl.setVisible(True)
        else:
            set_date_err_lbl.setVisible(False)
        return d_st

    def _on_set_auto_date() -> None:
        _, _, _, rec_d = _compute_onboarding_plan_evaluation(
            str(set_plan_sc_combo.currentData() or "exam"),
            int(set_plan_mins_combo.currentData() or 20),
            str(set_plan_lvl_combo.currentData() or "fluent"),
            "",
            i18n.get_lang(),
            subfocus=str(set_plan_sub_combo.currentData() or ""),
            target_lang=str(set_plan_tlang_combo.currentData() or "en"),
        )
        exam_date_edit.setText(rec_d.isoformat())
        _refresh_set_date_state(commit=True)

    def _on_set_pick_date() -> None:
        d_st, d_obj, _ = _parse_target_date(exam_date_edit.text().strip())
        _, _, _, rec_d = _compute_onboarding_plan_evaluation(
            str(set_plan_sc_combo.currentData() or "exam"),
            int(set_plan_mins_combo.currentData() or 20),
            str(set_plan_lvl_combo.currentData() or "fluent"),
            "",
            i18n.get_lang(),
            subfocus=str(set_plan_sub_combo.currentData() or ""),
            target_lang=str(set_plan_tlang_combo.currentData() or "en"),
        )
        act, picked_iso = app_theme.pick_future_date(
            dlg,
            current_date=d_obj if d_st == "ok" else None,
            default_date=rec_d,
            lang=i18n.get_lang(),
        )
        if act == "pick":
            exam_date_edit.setText(picked_iso)
        elif act == "clear":
            exam_date_edit.setText("")
        _refresh_set_date_state(commit=True)

    def _on_set_tlang_changed(_i: int = 0) -> None:
        tl = str(set_plan_tlang_combo.currentData() or "en")
        sc = str(set_plan_sc_combo.currentData() or "exam")
        _populate_set_subfocus(sc, tl, keep_sub=None)
        goal_name_edit.setPlaceholderText(_plan_goal_placeholder(tl))

    def _on_set_sc_changed(_i: int = 0) -> None:
        _populate_set_subfocus(
            str(set_plan_sc_combo.currentData() or "exam"),
            str(set_plan_tlang_combo.currentData() or "en"),
            keep_sub=None,
        )

    qconnect(set_plan_tlang_combo.currentIndexChanged, _on_set_tlang_changed)
    qconnect(set_plan_sc_combo.currentIndexChanged, _on_set_sc_changed)
    qconnect(exam_date_edit.textChanged, lambda _t="": _refresh_set_date_state(commit=False))
    qconnect(exam_date_edit.editingFinished, lambda: _refresh_set_date_state(commit=True))
    qconnect(set_pick_date_btn.clicked, _on_set_pick_date)
    qconnect(set_auto_date_btn.clicked, _on_set_auto_date)
    _refresh_set_date_state(commit=True)
    t2_lay.addWidget(goal_card)

    bind_card = QFrame(tab_goal)
    bind_card.setObjectName("sqCard")
    bc_lay = QVBoxLayout(bind_card)
    bc_lay.setContentsMargins(16, 14, 16, 14)
    bc_lay.setSpacing(10)
    bc_title = QLabel(i18n.tr("set_bind_sec"), bind_card)
    bc_title.setObjectName("sqSecTitle")
    bc_title.setWordWrap(True)
    bc_lay.addWidget(bc_title)

    roles = deck_registry.resolve_roles(col, cfg) if col is not None else {"all_decks": []}
    all_decks = list(roles.get("all_decks") or [])
    b_form = QFormLayout()
    b_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
    b_form.setHorizontalSpacing(14)
    b_form.setVerticalSpacing(10)
    role_specs = (
        ("core_deck_id", i18n.tr("set_role_core"), "core_short"),
        ("vocab_deck_id", i18n.tr("set_role_vocab"), "vocab_short"),
        ("phrase_deck_id", i18n.tr("set_role_phrase"), "phrase_short"),
        ("adv_deck_id", i18n.tr("set_role_adv"), "adv_short"),
    )
    role_combos: dict[str, QComboBox] = {}
    for cfg_k, lbl_txt, auto_k in role_specs:
        cb = app_theme.tune_combo(QComboBox(bind_card), min_chars=12)
        auto_hint = str(roles.get(auto_k) or "")
        cb.addItem(
            i18n.tr("set_auto_detect", name=auto_hint) if auto_hint else i18n.tr("set_auto_detect_none"),
            0,
        )
        saved_did = int(cfg.get(cfg_k) or 0)
        sel_idx = 0
        for d in all_decks:
            d_id = int(d["id"])
            cb.addItem(f"{d['short_name']}  ({int(d['count'])})", d_id)
            if saved_did and d_id == saved_did:
                sel_idx = cb.count() - 1
        cb.setCurrentIndex(sel_idx)
        b_form.addRow(lbl_txt, cb)
        role_combos[cfg_k] = cb
    bc_lay.addLayout(b_form)
    t2_lay.addWidget(bind_card)

    sort_card = QFrame(tab_goal)
    sort_card.setObjectName("sqCard")
    sc_lay = QVBoxLayout(sort_card)
    sc_lay.setContentsMargins(16, 14, 16, 14)
    sc_lay.setSpacing(10)
    sc_title = QLabel(i18n.tr("set_deck_sort_sec"), sort_card)
    sc_title.setObjectName("sqSecTitle")
    sc_title.setWordWrap(True)
    sc_lay.addWidget(sc_title)

    sort_form = QFormLayout()
    sort_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
    sort_form.setHorizontalSpacing(14)
    sort_form.setVerticalSpacing(9)
    deck_sort_combo = app_theme.tune_combo(QComboBox(sort_card), min_chars=12)
    deck_sort_combo.addItem(i18n.tr("set_deck_sort_lang"), "lang")
    deck_sort_combo.addItem(i18n.tr("set_deck_sort_name"), "name")
    deck_sort_combo.addItem(i18n.tr("set_deck_sort_custom"), "custom")
    cur_sort_mode = str(cfg.get("deck_sort_mode") or "lang").strip().lower()
    if cur_sort_mode not in ("lang", "name", "custom"):
        cur_sort_mode = "lang"
    ds_idx = deck_sort_combo.findData(cur_sort_mode)
    deck_sort_combo.setCurrentIndex(max(0, ds_idx))
    sort_form.addRow(i18n.tr("set_deck_sort_lbl"), deck_sort_combo)
    sc_lay.addLayout(sort_form)

    sort_hint = QLabel(i18n.tr("set_deck_sort_hint"), sort_card)
    sort_hint.setObjectName("sqDlgSub")
    sort_hint.setWordWrap(True)
    sc_lay.addWidget(sort_hint)

    custom_sort_box = QWidget(sort_card)
    cs_row = QHBoxLayout(custom_sort_box)
    cs_row.setContentsMargins(0, 2, 0, 0)
    cs_row.setSpacing(8)
    deck_custom_list = QListWidget(custom_sort_box)
    deck_custom_list.setMinimumHeight(112)
    deck_custom_list.setMaximumHeight(168)
    deck_custom_list.setSelectionMode(QListWidget.SelectionMode.SingleSelection)

    def _populate_custom_sort_list(decks_ordered: list[dict[str, Any]]) -> None:
        deck_custom_list.clear()
        if not decks_ordered:
            empty_it = QListWidgetItem(i18n.tr("set_deck_sort_empty"))
            empty_it.setFlags(Qt.ItemFlag.NoItemFlags)
            deck_custom_list.addItem(empty_it)
            return
        multi_l = len({str(d.get("lang") or "en") for d in decks_ordered}) > 1
        for d in decks_ordered:
            d_lang = str(d.get("lang") or "en")
            l_short = languages.get_lang_meta(d_lang)["short"]
            prefix = f"[{l_short}] " if (multi_l or d_lang != "en") else ""
            it = QListWidgetItem(f"{prefix}{d['short_name']}  ({int(d.get('count') or 0)})")
            it.setData(Qt.ItemDataRole.UserRole, int(d["id"]))
            deck_custom_list.addItem(it)
        deck_custom_list.setCurrentRow(0)

    _initial_custom_decks = deck_registry.sort_decks(
        list(all_decks),
        {"deck_sort_mode": "custom", "deck_custom_order": list(cfg.get("deck_custom_order") or [])},
    )
    _populate_custom_sort_list(_initial_custom_decks)
    cs_row.addWidget(deck_custom_list, 1)

    cs_btn_col = QVBoxLayout()
    cs_btn_col.setSpacing(6)
    deck_sort_up_btn = QPushButton(app_theme.qt_text(i18n.tr("set_deck_sort_up")), custom_sort_box)
    deck_sort_up_btn.setObjectName("sqGhostBtn")
    deck_sort_down_btn = QPushButton(app_theme.qt_text(i18n.tr("set_deck_sort_down")), custom_sort_box)
    deck_sort_down_btn.setObjectName("sqGhostBtn")
    deck_sort_reset_btn = QPushButton(app_theme.qt_text(i18n.tr("set_deck_sort_reset")), custom_sort_box)
    deck_sort_reset_btn.setObjectName("sqGhostBtn")
    cs_btn_col.addWidget(deck_sort_up_btn)
    cs_btn_col.addWidget(deck_sort_down_btn)
    cs_btn_col.addWidget(deck_sort_reset_btn)
    cs_btn_col.addStretch(1)
    cs_row.addLayout(cs_btn_col)

    def _move_custom_deck(delta: int) -> None:
        if not all_decks:
            return
        row = deck_custom_list.currentRow()
        nxt = row + delta
        if row < 0 or nxt < 0 or nxt >= deck_custom_list.count():
            return
        it = deck_custom_list.takeItem(row)
        deck_custom_list.insertItem(nxt, it)
        deck_custom_list.setCurrentRow(nxt)

    def _reset_custom_order_by_lang() -> None:
        _populate_custom_sort_list(deck_registry.sort_decks(list(all_decks), {"deck_sort_mode": "lang"}))

    def _sync_custom_sort_vis(_i: int = 0) -> None:
        is_c = str(deck_sort_combo.currentData() or "lang") == "custom"
        custom_sort_box.setVisible(is_c)
        has_d = bool(all_decks)
        deck_sort_up_btn.setEnabled(has_d)
        deck_sort_down_btn.setEnabled(has_d)
        deck_sort_reset_btn.setEnabled(has_d)

    qconnect(deck_sort_up_btn.clicked, lambda: _move_custom_deck(-1))
    qconnect(deck_sort_down_btn.clicked, lambda: _move_custom_deck(1))
    qconnect(deck_sort_reset_btn.clicked, _reset_custom_order_by_lang)
    qconnect(deck_sort_combo.currentIndexChanged, _sync_custom_sort_vis)
    _sync_custom_sort_vis()
    sc_lay.addWidget(custom_sort_box)
    t2_lay.addWidget(sort_card)
    t2_lay.addStretch(1)
    tab_goal_scroll.setWidget(tab_goal)
    tabs.addTab(tab_goal_scroll, app_theme.qt_text(i18n.tr("set_tab_goal")))

    # ---- Tab 3: System, Updates, Sync Interface, Maintenance & AGPLv3 About ----
    tab_sys_scroll = app_theme.make_vscroll_area(dlg)
    tab_sys = QWidget(tab_sys_scroll)
    t3_lay = QVBoxLayout(tab_sys)
    t3_lay.setContentsMargins(2, 6, 8, 6)
    t3_lay.setSpacing(12)

    # 3.1 Appearance & OTA Updates
    appearance_card = QFrame(tab_sys)
    appearance_card.setObjectName("sqCard")
    appearance_lay = QVBoxLayout(appearance_card)
    appearance_lay.setContentsMargins(16, 14, 16, 14)
    appearance_lay.setSpacing(10)
    appearance_title = QLabel(i18n.tr("appearance_language"), appearance_card)
    appearance_title.setObjectName("sqSecTitle")
    appearance_title.setWordWrap(True)
    appearance_lay.addWidget(appearance_title)

    app_form = QFormLayout()
    app_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
    app_form.setHorizontalSpacing(14)
    app_form.setVerticalSpacing(9)
    theme_combo = app_theme.tune_combo(QComboBox(appearance_card), min_chars=10)
    theme_combo.addItem(i18n.tr("set_theme_follow"), "follow")
    theme_combo.addItem(i18n.tr("set_theme_light"), "light")
    theme_combo.addItem(i18n.tr("set_theme_dark"), "dark")
    cur_theme_key = str(cfg.get("ui_theme") or "follow").strip().lower()
    if cur_theme_key not in ("follow", "light", "dark"):
        cur_theme_key = "follow"
    t_idx = theme_combo.findData(cur_theme_key)
    theme_combo.setCurrentIndex(max(0, t_idx))
    app_form.addRow(i18n.tr("set_theme_lbl"), theme_combo)
    checks["show_home_heatmap"] = app_theme.make_wrap_checkbox(
        i18n.tr("set_opt_heatmap"), appearance_card, checked=bool(cfg.get("show_home_heatmap", True)))
    app_form.addRow("", checks["show_home_heatmap"])

    lang_combo = app_theme.tune_combo(QComboBox(appearance_card), min_chars=10)
    for l_code, l_label in UI_INTERFACE_LANGS:
        lang_combo.addItem(l_label, l_code)
    cur_ui_lang = _get_current_interface_lang()
    l_idx = lang_combo.findData(cur_ui_lang)
    lang_combo.setCurrentIndex(max(0, l_idx))
    app_form.addRow(i18n.tr("set_lang_lbl"), lang_combo)

    study_lang_combo = app_theme.tune_combo(QComboBox(appearance_card), min_chars=10)
    for l_code, l_label in UI_INTERFACE_LANGS:
        study_lang_combo.addItem(l_label, l_code)
    cur_study_lang = _get_current_study_lang()
    sl_idx = study_lang_combo.findData(cur_study_lang)
    study_lang_combo.setCurrentIndex(max(0, sl_idx))
    study_lang_combo.setToolTip(i18n.tr("set_study_lang_tip"))
    # Follow the UI only while the learner has not chosen a separate gloss language.
    linked = cur_study_lang == cur_ui_lang
    def _detach_study_language(_idx):
        nonlocal linked
        linked = False
    qconnect(study_lang_combo.activated, _detach_study_language)
    qconnect(lang_combo.currentIndexChanged,
             lambda idx: study_lang_combo.setCurrentIndex(idx) if linked and idx >= 0 else None)
    app_form.addRow(i18n.tr("set_study_lang_lbl"), study_lang_combo)
    appearance_lay.addLayout(app_form)

    study_lang_hint = QLabel(i18n.tr("set_study_lang_tip"), appearance_card)
    study_lang_hint.setObjectName("sqDlgSub")
    study_lang_hint.setWordWrap(True)
    appearance_lay.addWidget(study_lang_hint)
    auto_enrich_cb = app_theme.make_wrap_checkbox(
        i18n.tr("set_auto_enrich"),
        appearance_card,
        checked=bool(cfg.get("auto_enrich_cards", True)),
    )
    appearance_lay.addWidget(auto_enrich_cb)

    enrich_act_row = QHBoxLayout()
    enrich_act_row.setContentsMargins(0, 0, 0, 2)
    manual_enrich_btn = QPushButton(app_theme.qt_text(i18n.tr("set_manual_enrich_btn")), appearance_card)
    manual_enrich_btn.setObjectName("sqSoftBtn")
    qconnect(manual_enrich_btn.clicked, lambda: _open_manual_enrich_dialog(parent=dlg))
    enrich_act_row.addWidget(manual_enrich_btn)
    enrich_act_row.addStretch(1)
    appearance_lay.addLayout(enrich_act_row)
    t3_lay.addWidget(appearance_card)

    ota_card = QFrame(tab_sys)
    ota_card.setObjectName("sqCard")
    ota_lay = QVBoxLayout(ota_card)
    ota_lay.setContentsMargins(16, 14, 16, 14)
    ota_lay.setSpacing(10)
    update_title = QLabel(i18n.tr("version_updates"), ota_card)
    update_title.setObjectName("sqSecTitle")
    ota_lay.addWidget(update_title)

    u_form = QFormLayout()
    u_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
    u_form.setHorizontalSpacing(14)
    u_form.setVerticalSpacing(9)
    update_url_edit = QLineEdit(str(cfg.get("update_manifest_url") or ""), ota_card)
    update_url_edit.setMinimumWidth(0)
    update_url_edit.setPlaceholderText(i18n.tr("set_upd_url_ph"))

    local_ver = updater.get_local_version()
    ver_row = QHBoxLayout()
    ver_row.setSpacing(10)
    local_ver_lbl = QLabel(i18n.tr("set_cur_ver", v=local_ver), ota_card)
    local_ver_lbl.setWordWrap(True)
    open_upd_btn = QPushButton(app_theme.qt_text(i18n.tr("set_btn_upd")), ota_card)
    open_upd_btn.setObjectName("sqSoftBtn")
    qconnect(open_upd_btn.clicked, lambda: _open_update_dialog(dlg, override_url=update_url_edit.text().strip()))
    ver_row.addWidget(local_ver_lbl, 1)
    ver_row.addWidget(open_upd_btn)
    ota_lay.addLayout(ver_row)

    auto_update_cb = app_theme.make_wrap_checkbox(
        i18n.tr("set_auto_chk_upd"),
        ota_card,
        checked=bool(cfg.get("auto_check_updates", True)),
    )
    ota_lay.addWidget(auto_update_cb)

    u_form.addRow(i18n.tr("set_upd_url_lbl"), update_url_edit)
    ota_lay.addLayout(u_form)
    t3_lay.addWidget(ota_card)

    # 3.2 Local-First Policy & Cloud Sync Interface (Option A)
    pol_card = QFrame(tab_sys)
    pol_card.setObjectName("sqCard")
    pol_lay = QVBoxLayout(pol_card)
    pol_lay.setContentsMargins(16, 14, 16, 14)
    pol_lay.setSpacing(8)
    pol_title = QLabel(i18n.tr("set_pol_sec"), pol_card)
    pol_title.setObjectName("sqSecTitle")
    pol_title.setWordWrap(True)
    pol_lay.addWidget(pol_title)

    block_official_cb = app_theme.make_wrap_checkbox(
        i18n.tr("set_block_off"),
        pol_card,
        checked=bool(cfg.get("block_official_updates", True)),
    )
    pol_lay.addWidget(block_official_cb)

    show_cloud_sync_cb = app_theme.make_wrap_checkbox(
        i18n.tr("set_show_sync"),
        pol_card,
        checked=bool(cfg.get("show_cloud_sync", True)),
    )
    pol_lay.addWidget(show_cloud_sync_cb)

    auto_sync_cb = app_theme.make_wrap_checkbox(
        i18n.tr("set_auto_sync"),
        pol_card,
        checked=bool(cfg.get("auto_sync_on_startup", False)),
    )
    pol_lay.addWidget(auto_sync_cb)

    cur_sync_url = str(cfg.get("sync_server_url") or "")
    try:
        pm_obj = getattr(mw, "pm", None) if mw is not None else None
        if pm_obj is not None and hasattr(pm_obj, "custom_sync_url"):
            pm_url = str(pm_obj.custom_sync_url() or "").strip()
            if pm_url:
                cur_sync_url = pm_url
    except Exception:
        pass
    sync_form = QFormLayout()
    sync_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
    sync_form.setHorizontalSpacing(14)
    sync_form.setVerticalSpacing(9)
    sync_url_edit = QLineEdit(cur_sync_url, pol_card)
    sync_url_edit.setMinimumWidth(0)
    sync_url_edit.setPlaceholderText(i18n.tr("set_sync_url_ph"))
    sync_form.addRow(i18n.tr("set_sync_url_lbl"), sync_url_edit)
    pol_lay.addLayout(sync_form)

    sync_status_lbl = QLabel("", pol_card)
    sync_status_lbl.setObjectName("sqDlgSub")
    sync_status_lbl.setWordWrap(True)
    pol_lay.addWidget(sync_status_lbl)

    sync_act_row = QHBoxLayout()
    sync_act_row.setSpacing(8)
    sync_action_btn = QPushButton(app_theme.qt_text(i18n.tr("set_sync_do_login")), pol_card)
    sync_action_btn.setObjectName("sqSoftBtn")
    sync_register_btn = QPushButton(app_theme.qt_text(i18n.tr("set_sync_do_reg")), pol_card)
    sync_register_btn.setObjectName("sqGhostBtn")
    sync_logout_btn = QPushButton(app_theme.qt_text(i18n.tr("set_sync_do_logout")), pol_card)
    sync_logout_btn.setObjectName("sqGhostBtn")
    sync_act_row.addWidget(sync_action_btn)
    sync_act_row.addWidget(sync_register_btn)
    sync_act_row.addWidget(sync_logout_btn)
    sync_act_row.addStretch(1)
    pol_lay.addLayout(sync_act_row)

    def _refresh_sync_account_row() -> None:
        logged_in, uname = _get_sync_account_status()
        if logged_in:
            sync_status_lbl.setText(
                i18n.tr("set_sync_logged_in", uname=uname) if uname else i18n.tr("set_sync_logged_in_noname")
            )
            sync_action_btn.setText(i18n.tr("set_sync_do_sync"))
        else:
            sync_status_lbl.setText(i18n.tr("set_sync_logged_out"))
            sync_action_btn.setText(i18n.tr("set_sync_do_login"))
        sync_register_btn.setVisible(not logged_in)
        sync_register_btn.setEnabled(not logged_in)
        sync_logout_btn.setVisible(logged_in)
        sync_logout_btn.setEnabled(logged_in)

    _refresh_sync_account_row()
    t3_lay.addWidget(pol_card)

    # 3.3 Import/Backup & Maintenance Tools
    tools_card = QFrame(tab_sys)
    tools_card.setObjectName("sqCard")
    tl_lay = QVBoxLayout(tools_card)
    tl_lay.setContentsMargins(16, 14, 16, 14)
    tl_lay.setSpacing(10)
    tl_title = QLabel(i18n.tr("set_tools_sec"), tools_card)
    tl_title.setObjectName("sqSecTitle")
    tl_lay.addWidget(tl_title)

    def _run_tool_keep_open(fn_callable: Any) -> None:
        try:
            fn_callable()
        except Exception:
            pass

    def _switch_profile_and_close() -> None:
        _open_profile_manager_dialog(parent=dlg)

    def _open_reopen_onboarding() -> None:
        prev_lang_before = _get_current_interface_lang()
        wiz = _build_onboarding_wizard(parent=dlg, reopen_mode=True)
        if app_theme.exec_once(wiz):
            new_cfg_onb = get_cfg()
            new_lang_after = _get_current_interface_lang()
            try:
                _sync_all_main_ui()
                tb_obj = getattr(mw, "toolbar", None)
                if tb_obj is not None and hasattr(tb_obj, "draw"):
                    tb_obj.draw()
                _refresh_active_view()
            except Exception:
                pass
            if new_lang_after != prev_lang_before:
                dlg.close()
                QTimer.singleShot(30, _open_settings_dialog)
                return
            try:
                t_i = theme_combo.findData(str(new_cfg_onb.get("ui_theme") or "follow"))
                if t_i >= 0:
                    theme_combo.setCurrentIndex(t_i)
                l_i = lang_combo.findData(new_lang_after)
                if l_i >= 0:
                    lang_combo.setCurrentIndex(l_i)
                sl_after = str(new_cfg_onb.get("study_lang") or new_lang_after)
                sl_i = study_lang_combo.findData(sl_after)
                if sl_i >= 0:
                    study_lang_combo.setCurrentIndex(sl_i)
                goal_name_edit.setText(str(new_cfg_onb.get("goal_name") or ""))
                exam_date_edit.setText(str(new_cfg_onb.get("cet4_exam_date") or ""))
                tl_after = _resolve_default_plan_target_lang(new_cfg_onb, col)
                tl_i = set_plan_tlang_combo.findData(tl_after)
                if tl_i >= 0:
                    set_plan_tlang_combo.blockSignals(True)
                    set_plan_tlang_combo.setCurrentIndex(tl_i)
                    set_plan_tlang_combo.blockSignals(False)
                sc_after = str(new_cfg_onb.get("plan_scenario") or "exam")
                sc_i = set_plan_sc_combo.findData(sc_after)
                if sc_i >= 0:
                    set_plan_sc_combo.blockSignals(True)
                    set_plan_sc_combo.setCurrentIndex(sc_i)
                    set_plan_sc_combo.blockSignals(False)
                _populate_set_subfocus(sc_after, tl_after, keep_sub=str(new_cfg_onb.get("plan_subfocus") or ""))
                goal_name_edit.setPlaceholderText(_plan_goal_placeholder(tl_after))
                mi_after = set_plan_mins_combo.findData(int(new_cfg_onb.get("plan_daily_mins") or 20))
                if mi_after >= 0:
                    set_plan_mins_combo.setCurrentIndex(mi_after)
                li_after = set_plan_lvl_combo.findData(str(new_cfg_onb.get("plan_target_level") or "fluent"))
                if li_after >= 0:
                    set_plan_lvl_combo.setCurrentIndex(li_after)
                m_k = "smart" if new_cfg_onb.get("smart_enabled", True) else str(new_cfg_onb.get("mode") or "syllable")
                if m_k in radios:
                    radios[m_k].setChecked(True)
                app_theme.apply_dialog_theme(dlg)
            except RuntimeError:
                pass

    tools_grid = QGridLayout()
    tools_grid.setHorizontalSpacing(8)
    tools_grid.setVerticalSpacing(8)
    tool_specs = [
        (i18n.tr("tool_import"), lambda: _run_tool_keep_open(lambda: mw.onImport() if mw and hasattr(mw, "onImport") else None)),
        (i18n.tr("tool_converter"), lambda: _run_tool_keep_open(lambda: _open_deck_converter_dialog(parent=dlg))),
        (i18n.tr("tool_export"), lambda: _run_tool_keep_open(lambda: mw.onExport() if mw and hasattr(mw, "onExport") else None)),
        (i18n.tr("snap_title"), lambda: _open_backup_center(dlg)),
        (i18n.tr("tool_open_data"), _open_data_folder),
        (i18n.tr("tool_fsrs"), lambda: _open_fsrs_helper_dialog(dlg)),
        (i18n.tr("tool_check_db"), lambda: _run_tool_keep_open(lambda: mw.onCheckDB() if mw and hasattr(mw, "onCheckDB") else None)),
        (i18n.tr("tool_check_media"), lambda: _run_tool_keep_open(lambda: mw.on_check_media_db() if mw and hasattr(mw, "on_check_media_db") else None)),
        (i18n.tr("tool_note_types"), lambda: _run_tool_keep_open(lambda: mw.onNoteTypes() if mw and hasattr(mw, "onNoteTypes") else None)),
        (i18n.tr("tool_switch_profile"), _switch_profile_and_close),
        (i18n.tr("tool_engine_prefs"), lambda: _run_tool_keep_open(lambda: _open_native_engine_prefs(parent=dlg))),
        (i18n.tr("tool_onboarding"), _open_reopen_onboarding),
    ]
    tool_btns: dict[str, QPushButton] = {}
    for idx, (lbl, handler) in enumerate(tool_specs):
        tb = QPushButton(app_theme.qt_text(lbl), tools_card)
        tb.setObjectName("sqGhostBtn")
        tb.setMinimumWidth(0)
        tb.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        qconnect(tb.clicked, handler)
        tb.setToolTip(lbl)
        tool_btns[lbl] = tb
    longest = max(btn.sizeHint().width() for btn in tool_btns.values())
    tool_cols = 3 if longest <= 155 else 2 if longest <= 235 else 1
    for idx, tb in enumerate(tool_btns.values()):
        tools_grid.addWidget(tb, idx // tool_cols, idx % tool_cols)
    for col_idx in range(tool_cols):
        tools_grid.setColumnStretch(col_idx, 1)
    tl_lay.addLayout(tools_grid)

    show_menubar_cb = app_theme.make_wrap_checkbox(
        i18n.tr("set_show_menubar"),
        tools_card,
        checked=not bool(cfg.get("hide_menubar", True)),
    )
    tl_lay.addWidget(show_menubar_cb)
    close_act_row = QHBoxLayout()
    close_act_row.setSpacing(10)
    close_act_lbl = QLabel(i18n.tr("set_close_action_lbl"), tools_card)
    close_act_lbl.setObjectName("sqDlgSub")
    close_action_combo = app_theme.tune_combo(QComboBox(tools_card), min_chars=14)
    close_action_combo.addItem(i18n.tr("set_close_action_exit"), "exit")
    close_action_combo.addItem(i18n.tr("set_close_action_tray"), "tray")
    close_action_combo.setCurrentIndex(
        max(0, close_action_combo.findData(tray.normalize_policy(cfg.get("close_action"))))
    )
    close_act_row.addWidget(close_act_lbl)
    close_act_row.addWidget(close_action_combo, 1)
    tl_lay.addLayout(close_act_row)
    t3_lay.addWidget(tools_card)

    # 3.4 Data Directory (AGPLv3 attribution now lives in Tab 4: About)
    about_card = QFrame(tab_sys)
    about_card.setObjectName("sqCard")
    ab_lay = QVBoxLayout(about_card)
    ab_lay.setContentsMargins(16, 11, 16, 11)
    ab_lay.setSpacing(4)
    data_dir_path = data_store.get_data_dir(mw)
    data_dir_lbl = QLabel(i18n.tr("set_data_dir_lbl", path=data_dir_path), about_card)
    data_dir_lbl.setObjectName("sqDlgSub")
    data_dir_lbl.setWordWrap(True)
    ab_lay.addWidget(data_dir_lbl)
    t3_lay.addWidget(about_card)
    t3_lay.addStretch(1)

    tab_sys_scroll.setWidget(tab_sys)
    tabs.addTab(tab_sys_scroll, app_theme.qt_text(i18n.tr("set_tab_sys")))

    # ================================================================
    # Tab 4: 关于与支持 (About Antiempty Desk + Adaptive Regional Support)
    # ================================================================
    tab_about_scroll = app_theme.make_vscroll_area(dlg)
    tab_about = QWidget(tab_about_scroll)
    tab_about.setObjectName("sqTabPage")
    t4_lay = QVBoxLayout(tab_about)
    t4_lay.setContentsMargins(6, 6, 8, 8)
    t4_lay.setSpacing(10)

    is_night_now = app_theme.is_night_mode()
    KOFI_URL = "https://ko-fi.com/tecyad"
    AFDIAN_URL = "https://ifdian.net/a/TeCyad"

    def _open_ext_url(url: str) -> None:
        try:
            QDesktopServices.openUrl(QUrl(url))
        except Exception:
            pass

    def _prefer_cn_payment() -> bool:
        """Prioritize domestic CN payment (WeChat/Alipay/Afdian) for zh_CN or CN-locale zh_TW; Ko-fi first otherwise."""
        cur_ui = i18n.get_lang()
        if cur_ui == "zh_CN":
            return True
        if cur_ui == "zh_TW":
            try:
                from aqt.qt import QLocale

                sys_loc = str(QLocale.system().name() or "").lower()
                if sys_loc.endswith("_cn") or sys_loc == "zh_cn":
                    return True
            except Exception:
                pass
            return False
        return False

    prefer_cn_pay = _prefer_cn_payment()

    # 4.1 Software Introduction Card (compact, balanced proportions)
    about_intro_card = QFrame(tab_about)
    about_intro_card.setObjectName("sqCard")
    ai_lay = QVBoxLayout(about_intro_card)
    ai_lay.setContentsMargins(16, 13, 16, 13)
    ai_lay.setSpacing(8)

    ai_head = QHBoxLayout()
    ai_head.setSpacing(7)
    ai_title = QLabel(i18n.tr("set_about_title"), about_intro_card)
    ai_title.setObjectName("sqSecTitle")
    ai_head.addWidget(ai_title)

    ver_pill = QLabel(f"v{updater.get_local_version()}", about_intro_card)
    ver_pill.setFixedHeight(22)
    ver_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
    ver_pill.setStyleSheet(
        "QLabel { font-size: 11px; font-weight: 700; padding: 0 8px; border-radius: 6px; "
        + (
            "background: rgba(214, 152, 78, 0.16); color: #e5b578; border: 1px solid rgba(214, 152, 78, 0.30); }"
            if is_night_now
            else "background: #eff6ff; color: #2563eb; border: 1px solid #bfdbfe; }"
        )
    )
    ai_head.addWidget(ver_pill)

    lic_pill = QLabel("AGPL-3.0", about_intro_card)
    lic_pill.setFixedHeight(22)
    lic_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lic_pill.setStyleSheet(
        "QLabel { font-size: 11px; font-weight: 600; padding: 0 8px; border-radius: 6px; "
        + (
            "background: rgba(148, 163, 184, 0.12); color: #9aa3b2; border: 1px solid rgba(148, 163, 184, 0.22); }"
            if is_night_now
            else "background: #f1f5f9; color: #475569; border: 1px solid #e2e8f0; }"
        )
    )
    ai_head.addWidget(lic_pill)
    ai_head.addStretch(1)

    gh_btn = QPushButton(app_theme.qt_text(i18n.tr("set_about_github_btn")), about_intro_card)
    gh_btn.setObjectName("sqGhostBtn")
    gh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
    qconnect(gh_btn.clicked, lambda: _open_ext_url(i18n.GITHUB_REPO_URL))
    if ai_head.sizeHint().width() + gh_btn.sizeHint().width() > 466:
        ai_lay.addLayout(ai_head)
        ai_lay.addWidget(gh_btn, 0, Qt.AlignmentFlag.AlignLeading)
    else:
        ai_head.addWidget(gh_btn)
        ai_lay.addLayout(ai_head)

    p1_color = "#dce1e8" if is_night_now else "#1e293b"
    p2_color = "#9aa3b2" if is_night_now else "#64748b"
    about_body = QLabel(
        f'<p style="margin:0 0 6px 0; line-height:1.62; color:{p1_color}; font-size:12.5px;">'
        f'{html.escape(i18n.tr("set_about_p1"))}</p>'
        f'<p style="margin:0; line-height:1.55; color:{p2_color}; font-size:11.8px;">'
        f'{html.escape(i18n.tr("set_about_p2"))}</p>',
        about_intro_card,
    )
    about_body.setTextFormat(Qt.TextFormat.RichText)
    about_body.setWordWrap(True)
    ai_lay.addWidget(about_body)
    t4_lay.addWidget(about_intro_card)

    # 4.2 Buy the Author a Coffee (Region-aware ordering: CN -> WeChat/Alipay first; Intl -> Ko-fi first)
    donate_card = QFrame(tab_about)
    donate_card.setObjectName("sqCard")
    dn_lay = QVBoxLayout(donate_card)
    dn_lay.setContentsMargins(16, 13, 16, 13)
    dn_lay.setSpacing(10)

    dn_head = QHBoxLayout()
    dn_head.setSpacing(8)
    dn_title = QLabel(i18n.tr("set_donate_title"), donate_card)
    dn_title.setObjectName("sqSecTitle")
    dn_title.setWordWrap(True)
    dn_head.addWidget(dn_title, 1)
    contributors = QPushButton(app_theme.qt_text(i18n.tr("contributors")), donate_card)
    contributors.setObjectName("sqGhostBtn")
    contributors.setAutoDefault(False)

    def _show_contributors():
        app_theme.exec_once(_contributors_dialog(dlg))

    contributors.clicked.connect(_show_contributors)
    dn_head.addWidget(contributors)
    dn_lay.addLayout(dn_head)

    dn_sub = QLabel(i18n.tr("set_donate_sub"), donate_card)
    dn_sub.setObjectName("sqDlgSub")
    dn_sub.setWordWrap(True)
    dn_lay.addWidget(dn_sub)

    addon_root_dir = os.path.dirname(os.path.abspath(__file__))

    def _build_qr_column(
        img_name: str,
        brand_label: str,
        scan_hint: str,
        brand: str,
        qr_px: int = 140,
    ) -> QFrame:
        box = QFrame(donate_card)
        box.setObjectName("sqPaymentCard")
        box.setProperty("brand", brand)
        bl = QVBoxLayout(box)
        bl.setContentsMargins(14, 12, 14, 12)
        bl.setSpacing(8)
        title_layout = QHBoxLayout()
        title_layout.setSpacing(6)
        dot = QFrame(box)
        dot.setFixedSize(6, 6)
        dot.setObjectName("sqPaymentDot")
        badge = QLabel(brand_label, box)
        badge.setObjectName("sqPaymentName")
        badge.setWordWrap(True)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_layout.addStretch()
        title_layout.addWidget(dot)
        title_layout.addWidget(badge)
        title_layout.addStretch()
        bl.addLayout(title_layout)

        wrap_sz = qr_px + 12
        qr_wrap = QFrame(box)
        qr_wrap.setFixedSize(wrap_sz, wrap_sz)
        qr_wrap.setObjectName("sqCodePaper")
        wl = QVBoxLayout(qr_wrap)
        wl.setContentsMargins(5, 5, 5, 5)
        wl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        qr_lbl = QLabel(qr_wrap)
        qr_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        qr_lbl.setStyleSheet("QLabel { background: transparent; border: none; }")
        qr_path = os.path.join(addon_root_dir, img_name)
        if os.path.isfile(qr_path):
            pm = QPixmap(qr_path)
            if not pm.isNull():
                scaled = pm.scaled(
                    qr_px,
                    qr_px,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                qr_lbl.setPixmap(scaled)
        wl.addWidget(qr_lbl)
        bl.addWidget(qr_wrap, 0, Qt.AlignmentFlag.AlignHCenter)

        hint_lbl = QLabel(scan_hint, box)
        hint_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint_lbl.setWordWrap(True)
        hint_lbl.setObjectName("sqDlgSub")
        bl.addWidget(hint_lbl)
        return box

    def _build_cn_qr_row(qr_px: int = 140) -> QWidget:
        holder = QWidget(donate_card)
        hl = QHBoxLayout(holder)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(12)
        wx_card = _build_qr_column(
            "donate_wechat.png",
            i18n.tr("set_donate_wechat"),
            i18n.tr("set_donate_wechat_hint"),
            brand="wechat",
            qr_px=qr_px,
        )
        ali_card = _build_qr_column(
            "donate_alipay.png",
            i18n.tr("set_donate_alipay"),
            i18n.tr("set_donate_alipay_hint"),
            brand="alipay",
            qr_px=qr_px,
        )
        hl.addWidget(wx_card, 1)
        hl.addWidget(ali_card, 1)
        return holder

    def _build_intl_hero_card() -> QFrame:
        kofi_box = QFrame(donate_card)
        kofi_box.setStyleSheet(
            "QFrame { "
            + (
                "background: rgba(214, 152, 78, 0.12); border: 1.5px solid rgba(214, 152, 78, 0.55); "
                if is_night_now
                else "background: rgba(37, 99, 235, 0.07); border: 1.5px solid rgba(37, 99, 235, 0.42); "
            )
            + "border-radius: 12px; }"
        )
        kl = QVBoxLayout(kofi_box)
        kl.setContentsMargins(14, 12, 14, 12)
        kl.setSpacing(8)

        k_desc = QLabel(i18n.tr("set_donate_kofi_desc"), kofi_box)
        k_desc.setWordWrap(True)
        k_desc.setStyleSheet(
            f"QLabel {{ background: transparent; border: none; "
            f"color: {'#e8ecf2' if is_night_now else '#1e293b'}; font-size: 12.8px; font-weight: 600; }}"
        )
        kl.addWidget(k_desc)

        k_btn_row = QHBoxLayout()
        k_btn_row.setSpacing(10)
        kofi_btn = QPushButton(app_theme.qt_text(i18n.tr("set_donate_kofi_btn")), kofi_box)
        kofi_btn.setObjectName("sqPrimaryBtn")
        kofi_btn.setMinimumHeight(38)
        kofi_btn.setMinimumWidth(190)
        kofi_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        qconnect(kofi_btn.clicked, lambda: _open_ext_url(KOFI_URL))

        afd_btn = QPushButton(app_theme.qt_text(i18n.tr("set_donate_afdian_btn")), kofi_box)
        afd_btn.setObjectName("sqGhostBtn")
        afd_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        qconnect(afd_btn.clicked, lambda: _open_ext_url(AFDIAN_URL))

        k_btn_row.addWidget(kofi_btn)
        k_btn_row.addWidget(afd_btn)
        k_btn_row.addStretch(1)
        kl.addLayout(k_btn_row)
        return kofi_box

    if prefer_cn_pay:
        # Domestic users: WeChat & Alipay QR cards prominently above the fold; Afdian + Ko-fi neatly below
        dn_lay.addWidget(_build_cn_qr_row(qr_px=140))

        more_row = QHBoxLayout()
        more_row.setSpacing(8)
        more_lbl = QLabel(i18n.tr("set_donate_more_cn"), donate_card)
        more_lbl.setObjectName("sqDlgSub")
        more_lbl.setWordWrap(True)
        dn_lay.addWidget(more_lbl)
        afd_btn = QPushButton(app_theme.qt_text(i18n.tr("set_donate_afdian_btn")), donate_card)
        afd_btn.setObjectName("sqSoftBtn")
        afd_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        qconnect(afd_btn.clicked, lambda: _open_ext_url(AFDIAN_URL))

        kofi_btn = QPushButton(app_theme.qt_text(i18n.tr("set_donate_kofi_btn")), donate_card)
        kofi_btn.setObjectName("sqGhostBtn")
        kofi_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        qconnect(kofi_btn.clicked, lambda: _open_ext_url(KOFI_URL))

        more_row.addWidget(afd_btn)
        more_row.addWidget(kofi_btn)
        more_row.addStretch(1)
        dn_lay.addLayout(more_row)
    else:
        # International users: Ko-fi (PayPal/Cards/Apple Pay) + Afdian prominently first; WeChat & Alipay below
        dn_lay.addWidget(_build_intl_hero_card())

        cn_sec_lbl = QLabel(i18n.tr("set_donate_more_intl"), donate_card)
        cn_sec_lbl.setObjectName("sqDlgSub")
        cn_sec_lbl.setWordWrap(True)
        dn_lay.addWidget(cn_sec_lbl)
        dn_lay.addWidget(_build_cn_qr_row(qr_px=126))

    dn_quote = QLabel(i18n.tr("set_donate_quote"), donate_card)
    dn_quote.setObjectName("sqDlgSub")
    dn_quote.setAlignment(Qt.AlignmentFlag.AlignCenter)
    dn_quote.setWordWrap(True)
    dn_quote.setStyleSheet(
        f"QLabel {{ font-size: 12px; font-style: italic; padding-top: 2px; "
        f"color: {'#9aa3b2' if is_night_now else '#64748b'}; }}"
    )
    dn_lay.addWidget(dn_quote)
    t4_lay.addWidget(donate_card)
    t4_lay.addStretch(1)

    tab_about_scroll.setWidget(tab_about)
    tabs.addTab(tab_about_scroll, app_theme.qt_text(i18n.tr("set_tab_about")))

    root.addWidget(tabs, 1)

    btn_row = QHBoxLayout()
    btn_row.setSpacing(10)
    cancel_btn = QPushButton(i18n.tr("common_cancel"), dlg)
    cancel_btn.setObjectName("sqGhostBtn")
    qconnect(cancel_btn.clicked, dlg.reject)
    save_btn = QPushButton(i18n.tr("common_save"), dlg)
    save_btn.setObjectName("sqPrimaryBtn")
    save_btn.setDefault(True)
    btn_row.addStretch(1)
    btn_row.addWidget(cancel_btn)
    btn_row.addWidget(save_btn)
    root.addLayout(btn_row)

    def _on_sync_action() -> None:
        _sync_custom_sync_server(sync_url_edit.text().strip())
        logged_in, _uname = _get_sync_account_status()
        if logged_in:
            if mw is not None and hasattr(mw, "onSync"):
                _run_tool_keep_open(mw.onSync)
                _refresh_sync_account_row()
        else:
            login_dlg = _build_sync_login_dialog(parent=dlg, on_logged_in=_refresh_sync_account_row)
            app_theme.exec_once(login_dlg)

    def _on_logout_clicked() -> None:
        if _logout_sync_account():
            _refresh_sync_account_row()
            app_theme.show_toast(i18n.tr("sync_logout_toast"), period=2200, kind="info", parent=dlg)

    qconnect(sync_action_btn.clicked, _on_sync_action)
    qconnect(sync_register_btn.clicked, _open_anki_register_page)
    qconnect(sync_logout_btn.clicked, _on_logout_clicked)

    def _on_save() -> None:
        raw_date = exam_date_edit.text().strip()
        d_st, _d_obj, norm_date = _parse_target_date(raw_date)
        if d_st in ("invalid", "past", "too_far"):
            _refresh_set_date_state(commit=True)
            tabs.setCurrentIndex(1)
            exam_date_edit.setFocus()
            err_k = (
                "plan_date_past_toast"
                if d_st == "past"
                else ("plan_date_far_toast" if d_st == "too_far" else "set_date_err")
            )
            app_theme.show_toast(i18n.tr(err_k), period=2600, kind="warn", parent=dlg)
            return
        if norm_date:
            exam_date_edit.normalize_digits()
        new_cfg = get_cfg()
        previous = dict(new_cfg)
        prev_ui_theme = str(new_cfg.get("ui_theme") or "follow")
        for k, rb in radios.items():
            if rb.isChecked():
                new_cfg["smart_enabled"] = k == "smart"
                if k != "smart":
                    new_cfg["mode"] = k
                break
        for k, cb in checks.items():
            new_cfg[k] = cb.isChecked()
        new_cfg["early_review_weight"] = float(weight_combo.currentData() or 0.5)
        new_cfg["plan_target_lang"] = str(set_plan_tlang_combo.currentData() or "en")
        new_cfg["plan_scenario"] = str(set_plan_sc_combo.currentData() or "exam")
        new_cfg["plan_subfocus"] = str(set_plan_sub_combo.currentData() or "")
        new_cfg["plan_daily_mins"] = int(set_plan_mins_combo.currentData() or 20)
        new_cfg["plan_target_level"] = str(set_plan_lvl_combo.currentData() or "fluent")
        new_cfg["goal_name"] = goal_name_edit.text().strip()
        new_cfg["cet4_exam_date"] = norm_date
        for cfg_k, rcb in role_combos.items():
            new_cfg[cfg_k] = int(rcb.currentData() or 0)
        new_cfg["deck_sort_mode"] = str(deck_sort_combo.currentData() or "lang")
        if new_cfg["deck_sort_mode"] == "custom" and all_decks:
            ordered_ids: list[int] = []
            for idx_i in range(deck_custom_list.count()):
                it_i = deck_custom_list.item(idx_i)
                did_v = it_i.data(Qt.ItemDataRole.UserRole) if it_i is not None else None
                if did_v:
                    ordered_ids.append(int(did_v))
            new_cfg["deck_custom_order"] = ordered_ids
        new_cfg["auto_check_updates"] = auto_update_cb.isChecked()
        new_cfg["auto_enrich_cards"] = auto_enrich_cb.isChecked()
        new_cfg["update_manifest_url"] = update_url_edit.text().strip()
        new_cfg["block_official_updates"] = block_official_cb.isChecked()
        new_cfg["show_cloud_sync"] = show_cloud_sync_cb.isChecked()
        new_cfg["auto_sync_on_startup"] = auto_sync_cb.isChecked()
        new_cfg["sync_server_url"] = sync_url_edit.text().strip()
        new_cfg["hide_menubar"] = not show_menubar_cb.isChecked()
        new_cfg["close_action"] = tray.normalize_policy(close_action_combo.currentData())
        new_cfg["ui_theme"] = str(theme_combo.currentData() or "follow")
        prev_ui_lang = _get_current_interface_lang()
        prev_study_lang = _get_current_study_lang()
        new_cfg["ui_lang"] = str(lang_combo.currentData() or "zh_CN")
        new_cfg["study_lang"] = str(study_lang_combo.currentData() or new_cfg["ui_lang"])
        changed = {key for key in new_cfg if previous.get(key) != new_cfg[key]}
        if new_cfg["study_lang"] == prev_study_lang:
            changed.discard("study_lang")
        if not changed:
            dlg.accept()
            return
        save_cfg(new_cfg)
        if changed.intersection({"mode", "smart_enabled"}):
            free_practice.set_smart_deck()
            if getattr(mw, "state", None) == "review":
                current = getattr(mw.reviewer, "card", None)
                if current and new_cfg.get("smart_enabled"):
                    free_practice.set_smart_deck(current.did, regular=not mw.col.decks.is_filtered(current.did))
                if current and getattr(current, "odid", 0):
                    _remember_session(current.did)
        i18n.set_study_lang(new_cfg["study_lang"])
        if "block_official_updates" in changed:
            updater.sync_official_update_policy(mw, bool(new_cfg["block_official_updates"]))
        if "sync_server_url" in changed:
            _sync_custom_sync_server(new_cfg["sync_server_url"])
        if "auto_sync_on_startup" in changed:
            _sync_auto_sync_policy(bool(new_cfg["auto_sync_on_startup"]))
        try:
            # Avoid repainting the outgoing dialog during a global style change.
            if str(new_cfg["ui_theme"]) != str(prev_ui_theme):
                dlg.hide()
        except Exception:
            pass
        chrome_before = _chrome_revision
        if "ui_theme" in changed:
            _apply_theme_choice(new_cfg["ui_theme"])
        ui_changed = new_cfg["ui_lang"] != prev_ui_lang
        study_changed = new_cfg["study_lang"] != prev_study_lang
        if ui_changed:
            _apply_interface_lang(new_cfg["ui_lang"], notify_if_changed=True)
        if study_changed or ui_changed:
            languages.invalidate_deck_lang_cache()
        dlg.accept()
        if ui_changed or "close_action" in changed:
            tray.refresh()
        if changed <= {"close_action", "auto_check_updates", "auto_enrich_cards",
                       "update_manifest_url", "block_official_updates", "auto_sync_on_startup",
                       "sync_server_url"}:
            return
        if changed == {"ui_theme"} and _chrome_revision != chrome_before:
            # The host already repainted its WebViews. Preserve focus and entered text.
            return
        if _chrome_revision == chrome_before or ui_changed:
            _apply_main_chrome()
        try:
            tb_obj = getattr(mw, "toolbar", None)
            if tb_obj is not None and hasattr(tb_obj, "draw"):
                tb_obj.draw()
        except Exception:
            pass
        # Theme hooks recolor the existing reviewer. Rebuilding a question erases partial input.
        if (getattr(mw, "state", None) != "review" or ui_changed or study_changed
                or changed.intersection({"mode", "smart_enabled", "show_meaning_hint", "require_correction", "auto_flip_on_pass",
                                         "sound_effects", "show_syllables_on_back", "lenient_accents", "fold_back_details"})):
            _refresh_active_view()
        if study_changed or ui_changed:
            _maybe_schedule_localize_prompt(col, new_cfg["study_lang"])

    qconnect(save_btn.clicked, _on_save)
    app_theme._polish_input_controls(dlg, app_theme.is_night_mode())
    dlg._sq_settings = {  # type: ignore[attr-defined]
        "tabs": tabs,
        "contributors": contributors,
        "goal_name_edit": goal_name_edit,
        "exam_date_edit": exam_date_edit,
        "plan_target_lang_combo": set_plan_tlang_combo,
        "plan_scenario_combo": set_plan_sc_combo,
        "plan_subfocus_combo": set_plan_sub_combo,
        "plan_mins_combo": set_plan_mins_combo,
        "plan_level_combo": set_plan_lvl_combo,
        "role_combos": role_combos,
        "deck_sort_combo": deck_sort_combo,
        "deck_custom_list": deck_custom_list,
        "deck_sort_up_btn": deck_sort_up_btn,
        "deck_sort_down_btn": deck_sort_down_btn,
        "deck_sort_reset_btn": deck_sort_reset_btn,
        "weight_combo": weight_combo,
        "theme_combo": theme_combo,
        "lang_combo": lang_combo,
        "study_lang_combo": study_lang_combo,
        "block_official_cb": block_official_cb,
        "show_cloud_sync_cb": show_cloud_sync_cb,
        "auto_sync_cb": auto_sync_cb,
        "sync_status_lbl": sync_status_lbl,
        "sync_action_btn": sync_action_btn,
        "manual_sync_btn": sync_action_btn,
        "sync_register_btn": sync_register_btn,
        "sync_logout_btn": sync_logout_btn,
        "refresh_sync_row": _refresh_sync_account_row,
        "sync_url_edit": sync_url_edit,
        "show_menubar_cb": show_menubar_cb,
        "close_action_combo": close_action_combo,
        "auto_update_cb": auto_update_cb,
        "auto_enrich_cb": auto_enrich_cb,
        "manual_enrich_btn": manual_enrich_btn,
        "update_url_edit": update_url_edit,
        "tool_btns": tool_btns,
        "save_btn": save_btn,
        "on_save": _on_save,
    }
    return dlg, radios, checks


def _restrict_anki_interface_langs() -> None:
    """Restrict Anki's built-in language list to the exact 10 curated interface languages in order."""
    try:
        import anki.lang

        anki.lang.langs[:] = [(label, code) for code, label in UI_INTERFACE_LANGS]
    except Exception:
        pass


def _get_current_interface_lang() -> str:
    """Return active interface language code normalized to UI_INTERFACE_LANGS."""
    raw = ""
    pm = getattr(mw, "pm", None) if mw is not None else None
    if pm is not None:
        try:
            meta = getattr(pm, "meta", None)
            if isinstance(meta, dict):
                raw = str(meta.get("defaultLang") or "").strip()
        except Exception:
            pass
    if not raw:
        raw = str(get_cfg().get("ui_lang") or "zh_CN").strip()
    return i18n.normalize_lang(raw)


def _get_current_study_lang() -> str:
    """Return active study/gloss mother language (L1), defaulting to current interface language."""
    raw = str(get_cfg().get("study_lang") or "").strip()
    if raw:
        return i18n.normalize_lang(raw)
    return _get_current_interface_lang()


def _on_i18n_sync_done(n_synced: int) -> None:
    if n_synced > 0:
        try:
            _refresh_menu_labels()
            _sync_all_main_ui()
            _refresh_active_view()
            _toast(i18n.tr("i18n_sync_done", n=n_synced), period=2600, kind="info")
        except Exception:
            pass


def _build_localize_prompt_dialog(
    mismatch_count: int,
    study_lang: str,
    parent: Any = None,
) -> QDialog:
    """Themed prompt offering to translate non-L1 decks into local gloss_cache.json."""
    dlg = QDialog(parent or mw)
    dlg.setWindowTitle(i18n.tr("enr_loc_prompt_title"))
    dlg.setMinimumWidth(440)
    dlg.setMaximumWidth(540)
    if i18n.is_rtl():
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app_theme.apply_dialog_theme(dlg)

    lay = QVBoxLayout(dlg)
    lay.setContentsMargins(22, 20, 22, 18)
    lay.setSpacing(14)

    title_lbl = QLabel(i18n.tr("enr_loc_prompt_title"), dlg)
    title_lbl.setObjectName("sqDlgTitle")
    title_lbl.setWordWrap(True)
    lay.addWidget(title_lbl)

    card = QFrame(dlg)
    card.setObjectName("sqCard")
    c_lay = QVBoxLayout(card)
    c_lay.setContentsMargins(16, 14, 16, 14)
    c_lay.setSpacing(6)

    body_lbl = QLabel(
        i18n.tr(
            "enr_loc_prompt_body",
            n=max(1, int(mismatch_count)),
            lname=i18n.get_lang_display_name(study_lang),
        ),
        card,
    )
    body_lbl.setWordWrap(True)
    body_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    c_lay.addWidget(body_lbl)
    lay.addWidget(card)

    btn_row = QHBoxLayout()
    btn_row.setSpacing(10)
    btn_row.addStretch(1)
    later_btn = QPushButton(app_theme.qt_text(i18n.tr("enr_loc_prompt_later")), dlg)
    later_btn.setObjectName("sqGhostBtn")
    later_btn.setAutoDefault(False)
    qconnect(later_btn.clicked, dlg.reject)
    go_btn = QPushButton(app_theme.qt_text(i18n.tr("enr_loc_prompt_go")), dlg)
    go_btn.setObjectName("sqPrimaryBtn")
    go_btn.setDefault(True)
    qconnect(go_btn.clicked, dlg.accept)
    btn_row.addWidget(later_btn)
    btn_row.addWidget(go_btn)
    lay.addLayout(btn_row)
    dlg.adjustSize()
    dlg._sq_refs = {"go_btn": go_btn, "later_btn": later_btn, "body_lbl": body_lbl}  # type: ignore[attr-defined]
    return dlg


def _maybe_schedule_localize_prompt(col: Any, study_lang: str) -> int:
    """Detect whether active decks have glosses not matching study_lang and schedule a non-blocking prompt."""
    if col is None:
        return 0
    try:
        n_mis = enricher.detect_decks_needing_localization(col, study_lang=study_lang, mw_ref=mw)
    except Exception:
        return 0
    if n_mis <= 0:
        return 0

    def _show_prompt() -> None:
        try:
            if mw is None or not getattr(mw, "isVisible", lambda: False)():
                return
            p_dlg = _build_localize_prompt_dialog(n_mis, study_lang, parent=mw)
            if app_theme.exec_once(p_dlg):
                _open_manual_enrich_dialog(parent=mw, default_localize=True)
        except Exception:
            pass

    QTimer.singleShot(60, _show_prompt)
    return n_mis


def _apply_interface_lang(code: str, notify_if_changed: bool = False) -> bool:
    """Apply and persist interface language selection cleanly across addon i18n, RTL & Anki."""
    lang_map = dict(UI_INTERFACE_LANGS)
    eff = i18n.normalize_lang(code)
    prev = _get_current_interface_lang()
    i18n.load_persisted_i18n_cache(mw)
    i18n.set_lang(eff)
    i18n.sync_missing_translations_async(eff, mw_ref=mw, on_done_cb=_on_i18n_sync_done)
    try:
        qapp = QApplication.instance()
        if qapp is not None and hasattr(qapp, "setLayoutDirection"):
            target_dir = Qt.LayoutDirection.RightToLeft if i18n.is_rtl(eff) else Qt.LayoutDirection.LeftToRight
            if not hasattr(qapp, "layoutDirection") or qapp.layoutDirection() != target_dir:
                qapp.setLayoutDirection(target_dir)
    except Exception:
        pass
    pm = getattr(mw, "pm", None) if mw is not None else None
    try:
        if pm is not None and hasattr(pm, "setLang"):
            pm.setLang(eff)
        else:
            import anki.lang

            anki.lang.set_lang(eff)
    except Exception:
        try:
            import anki.lang

            anki.lang.set_lang(eff)
        except Exception:
            pass
    try:
        import anki.lang

        col_obj = getattr(mw, "col", None) if mw is not None else None
        if col_obj is not None and hasattr(col_obj, "tr") and getattr(anki.lang, "current_i18n", None) is not None:
            col_obj.tr.backend = weakref.ref(anki.lang.current_i18n)
    except Exception:
        pass
    _refresh_menu_labels()
    try:
        br_entry = dialogs._dialogs.get("Browser") if hasattr(dialogs, "_dialogs") else None
        if br_entry and len(br_entry) > 1 and br_entry[1] is not None:
            br_win = br_entry[1]
            if hasattr(br_win, "table") and br_win.table is not None:
                if hasattr(br_win.table, "reset"):
                    br_win.table.reset()
                elif hasattr(br_win, "search"):
                    br_win.search()
    except Exception:
        pass
    if notify_if_changed and eff != prev:
        _toast(f"{lang_map[eff]} ✓", period=2200, kind="success")
    return True


def _quit_app_immediately() -> None:
    """Close main window cleanly when user declines usage notice."""
    try:
        if mw is not None and hasattr(mw, "close"):
            mw.close()
    except Exception:
        pass
    try:
        qapp = QApplication.instance()
        if qapp is not None:
            qapp.quit()
    except Exception:
        pass


class _OnboardingDialog(QDialog):
    """QDialog subclass supporting 2-step close interception on unaccepted Terms."""

    def __init__(self, parent: Any, guard_fn: Any) -> None:
        super().__init__(parent)
        self._guard_fn = guard_fn
        self._on_close_cb: Any = None

    def closeEvent(self, event: Any) -> None:
        if callable(self._guard_fn) and not self._guard_fn():
            event.ignore()
            return
        if callable(self._on_close_cb):
            self._on_close_cb()
        super().closeEvent(event)

    def reject(self) -> None:
        if callable(self._guard_fn) and not self._guard_fn():
            return
        if callable(self._on_close_cb):
            self._on_close_cb()
        super().reject()


_ONB_PLAN_SCENARIOS: tuple[tuple[str, str, str, tuple[tuple[str, str], ...]], ...] = (
    (
        "exam",
        "plan_sc_exam",
        "syllable",
        (
            ("cet", "plan_sub_exam_cet"),
            ("ielts", "plan_sub_exam_ielts"),
            ("jlpt", "plan_sub_exam_jlpt"),
            ("euro", "plan_sub_exam_euro"),
            ("other", "plan_sub_exam_other"),
        ),
    ),
    (
        "work",
        "plan_sc_work",
        "syllable",
        (
            ("biz", "plan_sub_work_biz"),
            ("trade", "plan_sub_work_trade"),
            ("tech", "plan_sub_work_tech"),
            ("acad", "plan_sub_work_acad"),
            ("interview", "plan_sub_work_interview"),
        ),
    ),
    (
        "travel",
        "plan_sc_travel",
        "listen",
        (
            ("basic", "plan_sub_travel_basic"),
            ("food", "plan_sub_travel_food"),
            ("solo", "plan_sub_travel_solo"),
            ("abroad", "plan_sub_travel_abroad"),
        ),
    ),
    (
        "social",
        "plan_sc_social",
        "listen",
        (
            ("daily", "plan_sub_social_daily"),
            ("friends", "plan_sub_social_friends"),
            ("speak", "plan_sub_social_speak"),
            ("sns", "plan_sub_social_sns"),
        ),
    ),
    (
        "hobby",
        "plan_sc_hobby",
        "off",
        (
            ("media", "plan_sub_hobby_media"),
            ("read", "plan_sub_hobby_read"),
            ("game", "plan_sub_hobby_game"),
            ("music", "plan_sub_hobby_music"),
        ),
    ),
)

_PLAN_TARGET_LANGS: tuple[str, ...] = languages.SUPPORTED_LANGS

_PLAN_EXAM_SUBFOCUS_BY_LANG: dict[str, tuple[tuple[str, str], ...]] = {
    "en": (
        ("cet", "plan_sub_exam_cet"),
        ("ielts", "plan_sub_exam_ielts"),
        ("en_biz", "plan_sub_exam_en_biz"),
        ("other", "plan_sub_exam_other"),
    ),
    "de": (
        ("de_goethe", "plan_sub_exam_de_goethe"),
        ("de_daf", "plan_sub_exam_de_daf"),
        ("de_uni", "plan_sub_exam_de_uni"),
        ("other", "plan_sub_exam_other"),
    ),
    "fr": (
        ("fr_delf", "plan_sub_exam_fr_delf"),
        ("fr_tcf", "plan_sub_exam_fr_tcf"),
        ("fr_uni", "plan_sub_exam_fr_uni"),
        ("other", "plan_sub_exam_other"),
    ),
    "ru": (
        ("ru_trki", "plan_sub_exam_ru_trki"),
        ("ru_uni", "plan_sub_exam_ru_uni"),
        ("other", "plan_sub_exam_other"),
    ),
    "zh": (
        ("zh_hsk_13", "plan_sub_exam_zh_base"),
        ("zh_hsk_46", "plan_sub_exam_zh_adv"),
        ("zh_uni", "plan_sub_exam_zh_uni"),
        ("other", "plan_sub_exam_other"),
    ),
    "ja": (
        ("jlpt_n53", "plan_sub_exam_ja_base"),
        ("jlpt_n21", "plan_sub_exam_ja_adv"),
        ("ja_eju", "plan_sub_exam_ja_eju"),
        ("other", "plan_sub_exam_other"),
    ),
    "ko": (
        ("topik_1", "plan_sub_exam_ko_1"),
        ("topik_2", "plan_sub_exam_ko_2"),
        ("ko_uni", "plan_sub_exam_ko_uni"),
        ("other", "plan_sub_exam_other"),
    ),
    "es": (
        ("es_dele", "plan_sub_exam_es_dele"),
        ("es_uni", "plan_sub_exam_es_uni"),
        ("other", "plan_sub_exam_other"),
    ),
    "ar": (
        ("ar_cert", "plan_sub_exam_ar_cert"),
        ("ar_uni", "plan_sub_exam_ar_uni"),
        ("other", "plan_sub_exam_other"),
    ),
}

_PLAN_GOAL_EXAMPLES_BY_LANG: dict[str, str] = {
    "en": "CET-4 / IELTS / TOEFL",
    "de": "Goethe B1 / TestDaF",
    "fr": "DELF B2 / TCF",
    "ru": "ТРКИ B1 / TORFL",
    "zh": "HSK 4 / HSK 5",
    "ja": "JLPT N2 / N1",
    "ko": "TOPIK II / TOPIK I",
    "es": "DELE B1 / SIELE",
    "ar": "ALPT / Arabic B1",
}


def _get_plan_subfocus_options(sc_key: str, target_lang: str = "en") -> tuple[tuple[str, str], ...]:
    """Return language-aware subfocus options (exams strictly match the selected target learning language)."""
    if sc_key == "exam":
        tl = str(target_lang or "en").strip().lower()
        return _PLAN_EXAM_SUBFOCUS_BY_LANG.get(tl, _PLAN_EXAM_SUBFOCUS_BY_LANG["en"])
    sc_entry = _ONB_PLAN_SCENARIO_MAP.get(sc_key, _ONB_PLAN_SCENARIO_MAP["exam"])
    return sc_entry[2]


def _plan_goal_placeholder(target_lang: str = "en", ui_lang: str | None = None) -> str:
    """Return target-language-appropriate example placeholder for the Goal Name field."""
    tl = str(target_lang or "en").strip().lower()
    ex = _PLAN_GOAL_EXAMPLES_BY_LANG.get(tl, _PLAN_GOAL_EXAMPLES_BY_LANG["en"])
    return i18n.tr("plan_goal_ph_tpl", lang=ui_lang, ex=ex)


def _resolve_default_plan_target_lang(cfg: dict[str, Any] | None, col: Any = None) -> str:
    """Resolve persisted target learning language, inferring from bound core deck if unset."""
    c = cfg if isinstance(cfg, dict) else {}
    saved = str(c.get("plan_target_lang") or "").strip().lower()
    if saved in _PLAN_TARGET_LANGS:
        return saved
    if col is not None:
        try:
            core_did = int(c.get("core_deck_id") or 0)
            if not core_did:
                roles = deck_registry.resolve_roles(col, c)
                core_did = int((roles or {}).get("core_did") or 0)
            if core_did:
                det = languages.detect_deck_language(col, core_did)
                if det in _PLAN_TARGET_LANGS:
                    return det
        except Exception:
            pass
    return "en"


_ONB_PLAN_SCENARIO_MAP: dict[str, tuple[str, str, tuple[tuple[str, str], ...]]] = {
    sc: (tr_k, rec_mode, subs) for sc, tr_k, rec_mode, subs in _ONB_PLAN_SCENARIOS
}

_ONB_PLAN_MINS: tuple[tuple[int, str], ...] = (
    (10, "plan_mins_10"),
    (20, "plan_mins_20"),
    (30, "plan_mins_30"),
    (45, "plan_mins_45"),
    (60, "plan_mins_60"),
)

_ONB_PLAN_LEVELS: tuple[tuple[str, str, int], ...] = (
    ("survival", "plan_lvl_survival", 1000),
    ("fluent", "plan_lvl_fluent", 3000),
    ("pro", "plan_lvl_pro", 5500),
)


_FLEX_DATE_RE = re.compile(
    r"^\s*(\d{4})\s*[-/.\s年]\s*(\d{1,2})\s*[-/.\s月]\s*(\d{1,2})\s*日?\s*$"
)
_COMPACT_DATE_RE = re.compile(r"^\s*(\d{4})(\d{2})(\d{2})\s*$")


def _parse_target_date(raw_text: str) -> tuple[str, datetime.date | None, str]:
    """Parse structured/flexible YYYY-M-D date formats and strictly validate future target range.

    Floor base date is max(local_today, 2026-12-12) via app_theme.safe_today() so corrupted/missing
    local clocks can never accept past dates.
    Returns (status, parsed_date, normalized_iso) where status is one of:
    'empty', 'ok', 'past', 'too_far', 'invalid'.
    """
    raw = str(raw_text or "").strip()
    if not raw:
        return "empty", None, ""
    y = m = d = 0
    mt = _FLEX_DATE_RE.match(raw) or _COMPACT_DATE_RE.match(raw)
    if mt is not None:
        y_s, m_s, d_s = mt.group(1), mt.group(2), mt.group(3)
    elif re.fullmatch(r"\d{7}", raw):
        y_s, m_s, d_s = app_theme._split_date_tokens(raw)
    else:
        return "invalid", None, ""
    if len(y_s) != 4 or not m_s or not d_s:
        return "invalid", None, ""
    try:
        y, m, d = int(y_s), int(m_s), int(d_s)
        parsed = datetime.date(y, m, d)
    except Exception:
        return "invalid", None, ""
    today = app_theme.safe_today()
    iso = parsed.isoformat()
    if parsed <= today:
        return "past", parsed, iso
    if (parsed - today).days > 365 * 20:
        return "too_far", parsed, iso
    return "ok", parsed, iso


def _compute_onboarding_plan_evaluation(
    scenario: str,
    daily_mins: int,
    target_level: str,
    target_date_str: str,
    lang: str,
    show_errors: bool = True,
    subfocus: str = "",
    target_lang: str = "en",
) -> tuple[str, str, str, datetime.date]:
    """Compute (status_kind, badge_text, body_text, recommended_date) using unified FSRS steady-state workload math."""
    mins = max(10, int(daily_mins or 20))
    raw_d = str(target_date_str or "").strip()
    d_st, parsed_d, norm_iso = _parse_target_date(raw_d)

    plan_prof = proficiency.get_plan_profile(
        {
            "plan_target_lang": target_lang,
            "plan_scenario": scenario,
            "plan_subfocus": subfocus,
            "plan_daily_mins": mins,
            "plan_target_level": target_level,
            "cet4_exam_date": norm_iso if d_st == "ok" else "",
        }
    )
    rec_mode_key = str(plan_prof.get("rec_mode") or "syllable")
    rec_mode_name = i18n.tr(f"mode_{rec_mode_key}_name", lang=lang)
    lvl_words = int(plan_prof.get("target_words") or 3000)
    cap_per_day = max(5, int(plan_prof.get("sustainable_new_per_day") or 14))
    mins_per_new = max(0.5, float(plan_prof.get("mins_per_new") or 1.45))
    rec_days = max(14, int(round(lvl_words / float(cap_per_day))))
    today = app_theme.safe_today()
    rec_date = today + datetime.timedelta(days=rec_days)

    if show_errors:
        if d_st == "invalid":
            return (
                "err",
                i18n.tr("plan_date_bad_badge", lang=lang),
                i18n.tr("plan_date_bad_body", lang=lang, raw=raw_d, rec=rec_date.isoformat()),
                rec_date,
            )
        if d_st == "past":
            return (
                "err",
                i18n.tr("plan_date_past_badge", lang=lang),
                i18n.tr("plan_date_past_body", lang=lang, date=norm_iso, rec=rec_date.isoformat()),
                rec_date,
            )
        if d_st == "too_far":
            return (
                "err",
                i18n.tr("plan_date_far_badge", lang=lang),
                i18n.tr("plan_date_far_body", lang=lang, date=norm_iso),
                rec_date,
            )

    if d_st == "ok" and parsed_d is not None and (parsed_d - today).days >= 1:
        days = (parsed_d - today).days
        req_daily = max(5, int((lvl_words + days - 1) // days))
        need_mins = max(10, int(round(req_daily * mins_per_new)))
        if need_mins <= int(mins * 0.85):
            status = "ok"
            badge = i18n.tr("plan_eval_relaxed", lang=lang)
            tip = i18n.tr("plan_tip_ok", lang=lang)
        elif need_mins <= int(mins * 1.2):
            status = "ok"
            badge = i18n.tr("plan_eval_balanced", lang=lang)
            tip = i18n.tr("plan_tip_ok", lang=lang)
        else:
            status = "warn"
            badge = i18n.tr("plan_eval_tight", lang=lang)
            tip = i18n.tr("plan_tip_tight", lang=lang)
        body = i18n.tr(
            "plan_advice_body",
            lang=lang,
            target=lvl_words,
            days=days,
            daily=req_daily,
            need_mins=need_mins,
            mode=rec_mode_name,
            tip=tip,
        )
        return status, badge, body, rec_date

    badge = i18n.tr("plan_eval_open", lang=lang)
    body = i18n.tr(
        "plan_advice_open_body",
        lang=lang,
        mins=mins,
        daily=cap_per_day,
        days=rec_days,
        target=lvl_words,
        rec_date=rec_date.isoformat(),
        mode=rec_mode_name,
    )
    return "ok", badge, body, rec_date


def _build_onboarding_wizard(
    parent: Any = None,
    reopen_mode: bool = False,
    on_quit_cb: Any = None,
) -> QDialog:
    """Build 4-step Light/Dark Onboarding Wizard: Language -> Scroll Terms -> Study Plan & Personalize -> Overview."""
    cfg0 = get_cfg()
    cur_lang = i18n.normalize_lang(str(cfg0.get("ui_lang") or _get_current_interface_lang()))
    i18n.set_lang(cur_lang)
    already_accepted = bool(reopen_mode or cfg0.get("onboarding_done", False))

    init_tlang = _resolve_default_plan_target_lang(cfg0, getattr(mw, "col", None) if mw is not None else None)
    init_sc = str(cfg0.get("plan_scenario") or "exam")
    if init_sc not in _ONB_PLAN_SCENARIO_MAP:
        init_sc = "exam"
    init_subs = [s[0] for s in _get_plan_subfocus_options(init_sc, init_tlang)]
    init_sub = str(cfg0.get("plan_subfocus") or init_subs[0])
    if init_sub not in init_subs:
        init_sub = init_subs[0]
    try:
        init_mins = int(cfg0.get("plan_daily_mins") or 20)
    except Exception:
        init_mins = 20
    if init_mins not in {m for m, _ in _ONB_PLAN_MINS}:
        init_mins = 20
    init_lvl = str(cfg0.get("plan_target_level") or "fluent")
    if init_lvl not in {k for k, _, _ in _ONB_PLAN_LEVELS}:
        init_lvl = "fluent"

    state: dict[str, Any] = {
        "lang": cur_lang,
        "scrolled_bottom": already_accepted,
        "terms_accepted": already_accepted,
        "already_accepted": already_accepted,
        "force_close": False,
        "close_warn_count": 0,
        "import_after": False,
        "convert_after": False,
        "completed": False,
        "mode_touched": False,
        "target_lang": init_tlang,
        "scenario": init_sc,
        "subfocus": init_sub,
        "mins": init_mins,
        "level": init_lvl,
    }

    def _can_close() -> bool:
        if state["force_close"] or state["terms_accepted"] or reopen_mode:
            return True
        state["close_warn_count"] = int(state["close_warn_count"]) + 1
        if int(state["close_warn_count"]) == 1:
            if stack.currentIndex() == 0:
                _go_step(1)
            app_theme.show_toast(
                i18n.tr("onb_close_warn", lang=state["lang"]),
                period=2800,
                kind="warn",
                parent=dlg,
            )
            return False
        return True

    dlg = _OnboardingDialog(parent or mw, _can_close)
    dlg.setWindowTitle("Antiempty Desk")
    dlg.setMinimumSize(600, 620)
    dlg.resize(660, 675)
    if i18n.is_rtl(cur_lang):
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app_theme.apply_dialog_theme(dlg)

    root = QVBoxLayout(dlg)
    root.setContentsMargins(18, 16, 18, 15)
    root.setSpacing(10)

    # Top step indicator bar
    step_row = QHBoxLayout()
    step_row.setSpacing(6)
    step_pills: list[QPushButton] = []
    for i in range(4):
        sp = QPushButton("", dlg)
        sp.setObjectName("sqChipBtn")
        sp.setCheckable(True)
        sp.setEnabled(False)
        sp.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        step_row.addWidget(sp, 1)
        step_pills.append(sp)
    root.addLayout(step_row)

    stack = QStackedWidget(dlg)
    root.addWidget(stack, 1)

    # ---- Page 0: Step 1 Language ----
    p0 = QWidget(stack)
    p0_lay = QVBoxLayout(p0)
    p0_lay.setContentsMargins(0, 4, 0, 0)
    p0_lay.setSpacing(10)
    p0_title = QLabel("", p0)
    p0_title.setObjectName("sqDlgTitle")
    p0_sub = QLabel("", p0)
    p0_sub.setObjectName("sqDlgSub")
    p0_sub.setWordWrap(True)
    p0_lay.addWidget(p0_title)
    p0_lay.addWidget(p0_sub)

    lang_card = QFrame(p0)
    lang_card.setObjectName("sqCard")
    lc_lay = QVBoxLayout(lang_card)
    lc_lay.setContentsMargins(8, 8, 8, 8)
    lang_list = QListWidget(lang_card)
    lang_list.setFrameShape(QFrame.Shape.NoFrame)
    lang_list.setStyleSheet("background: transparent; border: none;")
    lang_list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    lang_list.setSpacing(2)
    sel_row = 0
    for idx, (l_code, l_label) in enumerate(UI_INTERFACE_LANGS):
        it = QListWidgetItem(l_label, lang_list)
        it.setData(Qt.ItemDataRole.UserRole, l_code)
        it.setSizeHint(QSize(0, 36))
        if l_code == cur_lang:
            sel_row = idx
    lang_list.setCurrentRow(sel_row)
    lc_lay.addWidget(lang_list)
    p0_lay.addWidget(lang_card, 1)

    p0_btns = QHBoxLayout()
    p0_btns.addStretch(1)
    p0_next_btn = QPushButton("", p0)
    p0_next_btn.setObjectName("sqPrimaryBtn")
    p0_next_btn.setDefault(True)
    p0_btns.addWidget(p0_next_btn)
    p0_lay.addLayout(p0_btns)
    stack.addWidget(p0)

    # ---- Page 1: Step 2 Usage Notice & Guidelines (Scroll-to-Bottom Gate on first run; instant on reopen) ----
    p1 = QWidget(stack)
    p1_lay = QVBoxLayout(p1)
    p1_lay.setContentsMargins(0, 4, 0, 0)
    p1_lay.setSpacing(8)
    p1_title = QLabel("", p1)
    p1_title.setObjectName("sqDlgTitle")
    p1_sub = QLabel("", p1)
    p1_sub.setObjectName("sqDlgSub")
    p1_sub.setWordWrap(True)
    p1_lay.addWidget(p1_title)
    p1_lay.addWidget(p1_sub)

    terms_card = QFrame(p1)
    terms_card.setObjectName("sqCard")
    tc_lay = QVBoxLayout(terms_card)
    tc_lay.setContentsMargins(10, 10, 10, 8)
    tc_lay.setSpacing(6)
    terms_view = QTextBrowser(terms_card)
    terms_view.setOpenExternalLinks(True)
    terms_view.setReadOnly(True)
    terms_view.setFrameShape(QFrame.Shape.NoFrame)
    tc_lay.addWidget(terms_view, 1)

    scroll_hint_lbl = QLabel("", terms_card)
    scroll_hint_lbl.setWordWrap(True)
    tc_lay.addWidget(scroll_hint_lbl)
    p1_lay.addWidget(terms_card, 1)

    p1_btns = QHBoxLayout()
    p1_btns.setSpacing(8)
    p1_back_btn = QPushButton("", p1)
    p1_back_btn.setObjectName("sqGhostBtn")
    disagree_btn = QPushButton("", p1)
    disagree_btn.setObjectName("sqGhostBtn" if reopen_mode else "sqWarnBtn")
    accept_terms_btn = QPushButton("", p1)
    accept_terms_btn.setObjectName("sqPrimaryBtn")
    accept_terms_btn.setEnabled(already_accepted)
    p1_btns.addWidget(p1_back_btn)
    p1_btns.addWidget(disagree_btn)
    p1_btns.addStretch(1)
    p1_btns.addWidget(accept_terms_btn)
    p1_lay.addLayout(p1_btns)
    stack.addWidget(p1)

    # ---- Page 2: Step 3 Personalized Study Plan & Preferences (Skippable, Vertical Scroll Only) ----
    p2 = QWidget(stack)
    p2_lay = QVBoxLayout(p2)
    p2_lay.setContentsMargins(0, 4, 0, 0)
    p2_lay.setSpacing(8)
    p2_title = QLabel("", p2)
    p2_title.setObjectName("sqDlgTitle")
    p2_sub = QLabel("", p2)
    p2_sub.setObjectName("sqDlgSub")
    p2_sub.setWordWrap(True)
    p2_lay.addWidget(p2_title)
    p2_lay.addWidget(p2_sub)

    p2_scroll = QScrollArea(p2)
    p2_scroll.setWidgetResizable(True)
    p2_scroll.setFrameShape(QFrame.Shape.NoFrame)
    p2_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    p2_body = QWidget(p2_scroll)
    p2_body_lay = QVBoxLayout(p2_body)
    p2_body_lay.setContentsMargins(0, 0, 4, 4)
    p2_body_lay.setSpacing(10)

    # Card 1: Cascading Study Plan Builder + Live Advice Card
    plan_card = QFrame(p2_body)
    plan_card.setObjectName("sqCard")
    plan_card_lay = QVBoxLayout(plan_card)
    plan_card_lay.setContentsMargins(14, 12, 14, 12)
    plan_card_lay.setSpacing(10)
    plan_sec_lbl = QLabel("", plan_card)
    plan_sec_lbl.setObjectName("sqSecTitle")
    plan_card_lay.addWidget(plan_sec_lbl)

    plan_form = QFormLayout()
    plan_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
    plan_form.setHorizontalSpacing(12)
    plan_form.setVerticalSpacing(8)

    tlang_lbl = QLabel("", plan_card)
    tlang_lbl.setObjectName("sqFormLabel")
    plan_tlang_combo = app_theme.tune_combo(QComboBox(plan_card), min_chars=12)

    scene_lbl = QLabel("", plan_card)
    scene_lbl.setObjectName("sqFormLabel")
    plan_scenario_combo = app_theme.tune_combo(QComboBox(plan_card), min_chars=12)

    sub_lbl = QLabel("", plan_card)
    sub_lbl.setObjectName("sqFormLabel")
    plan_subfocus_combo = app_theme.tune_combo(QComboBox(plan_card), min_chars=12)

    mins_lbl = QLabel("", plan_card)
    mins_lbl.setObjectName("sqFormLabel")
    plan_mins_combo = app_theme.tune_combo(QComboBox(plan_card), min_chars=12)

    level_lbl = QLabel("", plan_card)
    level_lbl.setObjectName("sqFormLabel")
    plan_level_combo = app_theme.tune_combo(QComboBox(plan_card), min_chars=12)

    date_lbl = QLabel("", plan_card)
    date_lbl.setObjectName("sqFormLabel")
    date_row = QHBoxLayout()
    date_row.setSpacing(6)
    date_edit = app_theme.create_date_input(str(cfg0.get("cet4_exam_date") or ""), plan_card)
    pick_date_btn = QPushButton("", plan_card)
    pick_date_btn.setObjectName("sqGhostBtn")
    auto_date_btn = QPushButton("", plan_card)
    auto_date_btn.setObjectName("sqSoftBtn")
    date_row.addWidget(date_edit, 1)
    date_row.addWidget(pick_date_btn)
    date_row.addWidget(auto_date_btn)

    goal_lbl = QLabel("", plan_card)
    goal_lbl.setObjectName("sqFormLabel")
    goal_edit = QLineEdit(str(cfg0.get("goal_name") or ""), plan_card)
    goal_edit.setMinimumWidth(0)

    plan_form.addRow(tlang_lbl, plan_tlang_combo)
    plan_form.addRow(scene_lbl, plan_scenario_combo)
    plan_form.addRow(sub_lbl, plan_subfocus_combo)
    plan_form.addRow(mins_lbl, plan_mins_combo)
    plan_form.addRow(level_lbl, plan_level_combo)
    plan_form.addRow(date_lbl, date_row)
    plan_form.addRow(goal_lbl, goal_edit)
    plan_card_lay.addLayout(plan_form)

    # Live Advice & Feasibility Card
    advice_card = QFrame(plan_card)
    advice_card.setObjectName("sqPlanAdviceCard")
    adv_lay = QVBoxLayout(advice_card)
    adv_lay.setContentsMargins(13, 10, 13, 10)
    adv_lay.setSpacing(6)
    adv_head = QHBoxLayout()
    adv_head.setSpacing(8)
    advice_title_lbl = QLabel("", advice_card)
    advice_title_lbl.setObjectName("sqSecTitle")
    advice_badge_lbl = QLabel("", advice_card)
    advice_badge_lbl.setObjectName("sqPlanBadgeOk")
    advice_badge_lbl.setWordWrap(False)
    adv_head.addWidget(advice_title_lbl)
    adv_head.addStretch(1)
    adv_head.addWidget(advice_badge_lbl)
    adv_lay.addLayout(adv_head)
    advice_body_lbl = QLabel("", advice_card)
    advice_body_lbl.setObjectName("sqDlgSub")
    advice_body_lbl.setWordWrap(True)
    adv_lay.addWidget(advice_body_lbl)
    plan_card_lay.addWidget(advice_card)
    p2_body_lay.addWidget(plan_card)

    # Card 2: Appearance & Default Study Mode
    p2_card = QFrame(p2_body)
    p2_card.setObjectName("sqCard")
    p2_card_lay = QVBoxLayout(p2_card)
    p2_card_lay.setContentsMargins(14, 12, 14, 12)
    p2_card_lay.setSpacing(8)
    prefs_sec_lbl = QLabel("", p2_card)
    prefs_sec_lbl.setObjectName("sqSecTitle")
    p2_card_lay.addWidget(prefs_sec_lbl)

    p2_form = QFormLayout()
    p2_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
    p2_form.setHorizontalSpacing(12)
    p2_form.setVerticalSpacing(8)

    theme_lbl = QLabel("", p2_card)
    theme_combo = app_theme.tune_combo(QComboBox(p2_card), min_chars=10)
    cur_t = str(cfg0.get("ui_theme") or "follow").strip().lower()
    if cur_t not in ("follow", "light", "dark"):
        cur_t = "follow"

    mode_lbl = QLabel("", p2_card)
    mode_combo = app_theme.tune_combo(QComboBox(p2_card), min_chars=12)
    cur_m = "smart" if cfg0.get("smart_enabled",True) else str(cfg0.get("mode") or "syllable")

    p2_form.addRow(theme_lbl, theme_combo)
    p2_form.addRow(mode_lbl, mode_combo)
    p2_card_lay.addLayout(p2_form)
    p2_body_lay.addWidget(p2_card)

    # Card 3: Local Account & Personalized Display Name (replaces legacy Anki profile prompt)
    local_acct_card = QFrame(p2_body)
    local_acct_card.setObjectName("sqCard")
    la_lay = QVBoxLayout(local_acct_card)
    la_lay.setContentsMargins(14, 12, 14, 12)
    la_lay.setSpacing(8)
    local_acct_sec_lbl = QLabel("", local_acct_card)
    local_acct_sec_lbl.setObjectName("sqSecTitle")
    la_lay.addWidget(local_acct_sec_lbl)

    local_acct_desc_lbl = QLabel("", local_acct_card)
    local_acct_desc_lbl.setObjectName("sqDlgSub")
    local_acct_desc_lbl.setWordWrap(True)
    la_lay.addWidget(local_acct_desc_lbl)

    la_form = QFormLayout()
    la_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
    la_form.setHorizontalSpacing(12)
    la_form.setVerticalSpacing(8)
    display_name_lbl = QLabel("", local_acct_card)
    display_name_lbl.setObjectName("sqFormLabel")
    init_disp_name = _get_user_display_name(cfg0)
    display_name_edit = QLineEdit(init_disp_name, local_acct_card)
    display_name_edit.setMinimumWidth(0)
    display_name_edit.setMaxLength(40)
    la_form.addRow(display_name_lbl, display_name_edit)
    la_lay.addLayout(la_form)

    la_prof_row = QHBoxLayout()
    la_prof_row.setSpacing(10)
    cur_profile_lbl = QLabel("", local_acct_card)
    cur_profile_lbl.setObjectName("sqDlgSub")
    cur_profile_lbl.setWordWrap(True)
    manage_profile_btn = QPushButton("", local_acct_card)
    manage_profile_btn.setObjectName("sqSoftBtn")
    la_prof_row.addWidget(cur_profile_lbl, 1)
    la_prof_row.addWidget(manage_profile_btn)
    la_lay.addLayout(la_prof_row)
    p2_body_lay.addWidget(local_acct_card)
    p2_body_lay.addStretch(1)

    p2_scroll.setWidget(p2_body)
    p2_lay.addWidget(p2_scroll, 1)

    p2_btns = QHBoxLayout()
    p2_btns.setSpacing(8)
    p2_back_btn = QPushButton("", p2)
    p2_back_btn.setObjectName("sqGhostBtn")
    p2_skip_btn = QPushButton("", p2)
    p2_skip_btn.setObjectName("sqGhostBtn")
    p2_next_btn = QPushButton("", p2)
    p2_next_btn.setObjectName("sqPrimaryBtn")
    p2_btns.addWidget(p2_back_btn)
    p2_btns.addStretch(1)
    p2_btns.addWidget(p2_skip_btn)
    p2_btns.addWidget(p2_next_btn)
    p2_lay.addLayout(p2_btns)
    stack.addWidget(p2)

    # ---- Page 3: Step 4 Core Features Overview, Cloud Sync & Quick Start ----
    class _OverviewPage(QWidget):
        """Fit the text at its actual wrap width, including after a language or DPI change."""
        def resizeEvent(self, event: Any) -> None:
            super().resizeEvent(event)
            self.fit_content()

        def showEvent(self, event: Any) -> None:
            super().showEvent(event)
            self.fit_content()

        def fit_content(self) -> None:
            if not self.isVisible() or getattr(self, "_fitting", False):
                return
            self._fitting = True
            try:
                _fit_overview(self.width(), self.height())
            finally:
                self._fitting = False

    p3 = _OverviewPage(stack)
    p3_lay = QVBoxLayout(p3)
    p3_lay.setContentsMargins(0, 4, 0, 0)
    p3_lay.setSpacing(10)
    p3_title = QLabel("", p3)
    p3_title.setObjectName("sqDlgTitle")
    p3_title.setWordWrap(True)
    p3_sub = QLabel("", p3)
    p3_sub.setObjectName("sqDlgSub")
    p3_sub.setWordWrap(True)
    p3_lay.addWidget(p3_title)
    p3_lay.addWidget(p3_sub)

    # Prominent upper-middle Import + Format Converter CTA hero card
    import_hero_card = QFrame(p3)
    import_hero_card.setObjectName("sqImportHero")
    ih_lay = QVBoxLayout(import_hero_card)
    ih_lay.setContentsMargins(18, 14, 18, 14)
    ih_lay.setSpacing(6)
    import_banner_t = QLabel("", import_hero_card)
    import_banner_t.setObjectName("sqImportHeroTitle")
    import_banner_t.setAlignment(Qt.AlignmentFlag.AlignCenter)
    import_banner_t.setWordWrap(True)
    import_banner_d = QLabel("", import_hero_card)
    import_banner_d.setObjectName("sqDlgSub")
    import_banner_d.setAlignment(Qt.AlignmentFlag.AlignCenter)
    import_banner_d.setWordWrap(True)
    import_btn_row = QHBoxLayout()
    import_btn_row.setSpacing(10)
    import_btn_row.addStretch(1)
    import_btn = QPushButton("", import_hero_card)
    import_btn.setObjectName("sqPrimaryBtn")
    import_btn.setMinimumHeight(40)
    import_btn.setMinimumWidth(186)
    import_btn.setCursor(Qt.CursorShape.PointingHandCursor)
    convert_btn = QPushButton("", import_hero_card)
    convert_btn.setObjectName("sqSoftBtn")
    convert_btn.setMinimumHeight(40)
    convert_btn.setMinimumWidth(146)
    convert_btn.setCursor(Qt.CursorShape.PointingHandCursor)
    import_btn_row.addWidget(import_btn)
    import_btn_row.addWidget(convert_btn)
    import_btn_row.addStretch(1)
    ih_lay.addWidget(import_banner_t)
    ih_lay.addWidget(import_banner_d)
    ih_lay.addSpacing(2)
    ih_lay.addLayout(import_btn_row)
    p3_lay.addWidget(import_hero_card)

    # Four core feature cards neatly arranged in a compact, balanced 2x2 grid
    feat_grid = QGridLayout()
    feat_grid.setHorizontalSpacing(10)
    feat_grid.setVerticalSpacing(8)
    feat_widgets: list[tuple[QLabel, QLabel]] = []
    for f_i in range(4):
        tile = QFrame(p3)
        tile.setObjectName("sqStatTile")
        tl = QVBoxLayout(tile)
        tl.setContentsMargins(13, 10, 13, 10)
        tl.setSpacing(4)
        tl.setAlignment(Qt.AlignmentFlag.AlignTop)
        ft = QLabel("", tile)
        ft.setObjectName("sqSecTitle")
        ft.setWordWrap(True)
        fd = QLabel("", tile)
        fd.setObjectName("sqDlgSub")
        fd.setWordWrap(True)
        fd.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeading)
        tl.addWidget(ft)
        tl.addWidget(fd)
        tl.addStretch(1)
        feat_grid.addWidget(tile, f_i // 2, f_i % 2)
        feat_widgets.append((ft, fd))
    p3_lay.addLayout(feat_grid)

    # Optional Cloud Sync Account Card (cleanly placed in lower area of Step 4)
    p3_sync_card = QFrame(p3)
    p3_sync_card.setObjectName("sqCard")
    p3_sync_lay = QHBoxLayout(p3_sync_card)
    p3_sync_lay.setContentsMargins(14, 11, 14, 11)
    p3_sync_lay.setSpacing(12)
    p3_sync_txt = QVBoxLayout()
    p3_sync_txt.setSpacing(3)
    cloud_sec_lbl = QLabel("", p3_sync_card)
    cloud_sec_lbl.setObjectName("sqSecTitle")
    cloud_sec_lbl.setWordWrap(True)
    cloud_note_lbl = QLabel("", p3_sync_card)
    cloud_note_lbl.setObjectName("sqDlgSub")
    cloud_note_lbl.setWordWrap(True)
    p3_sync_txt.addWidget(cloud_sec_lbl)
    p3_sync_txt.addWidget(cloud_note_lbl)
    onb_sync_btn = QPushButton("", p3_sync_card)
    onb_sync_btn.setObjectName("sqSoftBtn")
    onb_sync_btn.setCursor(Qt.CursorShape.PointingHandCursor)
    p3_sync_lay.addLayout(p3_sync_txt, 1)
    p3_sync_lay.addWidget(onb_sync_btn, 0, Qt.AlignmentFlag.AlignVCenter)
    p3_lay.addWidget(p3_sync_card)
    p3_lay.addStretch(1)

    # Gentle "support the author" hint centered in the blank area of Step 4.
    # Domestic-language users see a quiet text note; international users get a stronger accent card + Ko-fi button.
    p3_support_card = QFrame(p3)
    p3_support_card.setObjectName("sqOnbSupportCard")
    p3_support_lay = QVBoxLayout(p3_support_card)
    p3_support_lay.setContentsMargins(18, 12, 18, 12)
    p3_support_lay.setSpacing(8)
    p3_support_lbl = QLabel("", p3_support_card)
    p3_support_lbl.setWordWrap(True)
    p3_support_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    p3_support_lay.addWidget(p3_support_lbl)
    p3_support_btn = QPushButton("", p3_support_card)
    p3_support_btn.setObjectName("sqPrimaryBtn")
    p3_support_btn.setCursor(Qt.CursorShape.PointingHandCursor)
    p3_support_btn.setAutoDefault(False)
    p3_support_lay.addWidget(p3_support_btn, 0, Qt.AlignmentFlag.AlignHCenter)
    qconnect(p3_support_btn.clicked, lambda: QDesktopServices.openUrl(QUrl("https://ko-fi.com/tecyad")))
    p3_lay.addWidget(p3_support_card)
    p3_lay.addStretch(1)

    def _refresh_support_card(lc: str) -> None:
        from aqt.qt import QLocale

        intl = str(lc or "zh_CN") != "zh_CN" and not (
            str(lc) == "zh_TW" and str(QLocale.system().name() or "").lower().endswith("_cn")
        )
        night = app_theme.is_night_mode()
        p3_support_lbl.setText(i18n.tr("onb_support_note", lang=lc))
        p3_support_btn.setText(app_theme.qt_text(i18n.tr("set_donate_kofi_btn", lang=lc)))
        p3_support_btn.setVisible(intl)
        if intl:
            accent = "rgba(214, 152, 78, 0.55)" if night else "rgba(37, 99, 235, 0.45)"
            tint = "rgba(214, 152, 78, 0.10)" if night else "rgba(37, 99, 235, 0.06)"
            txt = "#e8ecf2" if night else "#1e293b"
            p3_support_card.setStyleSheet(
                f"QFrame#sqOnbSupportCard {{ background: {tint}; border: 1.5px solid {accent}; border-radius: 12px; }}"
            )
            p3_support_lbl.setStyleSheet(
                f"QLabel {{ background: transparent; border: none; color: {txt}; font-size: 13px; font-weight: 600; }}"
            )
        else:
            txt = "#9aa3b2" if night else "#64748b"
            p3_support_card.setStyleSheet(
                "QFrame#sqOnbSupportCard { background: transparent; border: 1px dashed "
                + ("rgba(148, 163, 184, 0.28)" if night else "rgba(100, 116, 139, 0.30)")
                + "; border-radius: 12px; }"
            )
            p3_support_lbl.setStyleSheet(
                f"QLabel {{ background: transparent; border: none; color: {txt}; font-size: 12px; }}"
            )

        p3_support_lbl.setProperty("normalStyle", p3_support_lbl.styleSheet())

    p3_btns = QHBoxLayout()
    p3_btns.setSpacing(8)
    p3_back_btn = QPushButton("", p3)
    p3_back_btn.setObjectName("sqGhostBtn")
    finish_btn = QPushButton("", p3)
    finish_btn.setObjectName("sqPrimaryBtn")
    p3_btns.addWidget(p3_back_btn)
    p3_btns.addStretch(1)
    p3_btns.addWidget(finish_btn)
    p3_lay.addLayout(p3_btns)

    def _fit_overview(width: int, height: int) -> None:
        # Keep the generous layout for short translations. Tighten white space before
        # changing any text metrics. Each measurement starts from the original layout.
        for gap, pad, inner, left, right in (
            (10, 12, 4, 1, 1),
            (8, 9, 3, 1, 1),
            (7, 8, 3, 47, 53),
            (5, 5, 2, 44, 56),
            (4, 4, 2, 44, 56),
            (3, 4, 2, 44, 56),
        ):
            compact = gap == 3
            if compact or gap == 10:
                for label in (p3_sub, import_banner_d, cloud_note_lbl, *(body for _, body in feat_widgets)):
                    label.setStyleSheet("font-size: 12px;" if compact else "")
                p3_title.setStyleSheet("font-size: 15px;" if compact else "")
                import_btn.setMinimumHeight(34 if compact else 40)
                convert_btn.setMinimumHeight(34 if compact else 40)
                if not p3_support_btn.isHidden():
                    full_style = p3_support_lbl.property("normalStyle")
                    if full_style:
                        p3_support_lbl.setStyleSheet(full_style.replace("13px", "12px") if compact else full_style)
            p3_lay.setSpacing(gap)
            feat_grid.setColumnStretch(0, left)
            feat_grid.setColumnStretch(1, right)
            feat_grid.setVerticalSpacing(min(gap, 8))
            for title, body in feat_widgets:
                tile_layout = title.parentWidget().layout()
                tile_layout.setContentsMargins(min(13, pad + 5), min(10, pad), min(13, pad + 5), min(10, pad))
                tile_layout.setSpacing(inner)
            ih_lay.setContentsMargins(16, pad + 2, 16, pad + 2)
            ih_lay.setSpacing(inner + 2)
            p3_sync_lay.setContentsMargins(14, min(11, pad), 14, min(11, pad))
            p3_support_lay.setContentsMargins(14, pad, 14, pad)
            p3_support_lay.setSpacing(inner * 2)
            p3_support_lay.setDirection(QVBoxLayout.Direction.LeftToRight if gap <= 5 else QVBoxLayout.Direction.TopToBottom)
            p3_support_lay.setStretch(0, 1 if gap <= 5 else 0)
            p3_support_lbl.setAlignment((Qt.AlignmentFlag.AlignLeading | Qt.AlignmentFlag.AlignVCenter) if gap <= 5 else Qt.AlignmentFlag.AlignCenter)
            for section in (import_hero_card, p3_support_card, p3_sync_card, *(title.parentWidget() for title, _ in feat_widgets)):
                section.layout().invalidate()
                section.updateGeometry()
            feat_grid.invalidate()
            p3_lay.invalidate()
            p3_lay.activate()
            if p3_lay.totalHeightForWidth(width) <= height - 3:
                break

    stack.addWidget(p3)

    def _populate_subfocus_combo(
        sc_key: str,
        lang_code: str,
        target_lang: str | None = None,
        keep_sub: str | None = None,
    ) -> None:
        eff_tl = str(target_lang if target_lang is not None else (plan_tlang_combo.currentData() or state["target_lang"] or "en"))
        subs = _get_plan_subfocus_options(sc_key, eff_tl)
        target_sub = keep_sub if keep_sub is not None else str(plan_subfocus_combo.currentData() or state["subfocus"])
        plan_subfocus_combo.blockSignals(True)
        plan_subfocus_combo.clear()
        for sub_k, sub_tr in subs:
            plan_subfocus_combo.addItem(i18n.tr(sub_tr, lang=lang_code), sub_k)
        s_idx = plan_subfocus_combo.findData(target_sub)
        plan_subfocus_combo.setCurrentIndex(max(0, s_idx))
        plan_subfocus_combo.blockSignals(False)
        state["subfocus"] = str(plan_subfocus_combo.currentData() or subs[0][0])

    def _refresh_plan_advice(commit: bool | None = None) -> None:
        if commit is None:
            commit = not date_edit.has_inner_focus()
        sc_k = str(plan_scenario_combo.currentData() or state["scenario"] or "exam")
        sub_k = str(plan_subfocus_combo.currentData() or state["subfocus"] or "")
        mins_v = int(plan_mins_combo.currentData() or state["mins"] or 20)
        lvl_k = str(plan_level_combo.currentData() or state["level"] or "fluent")
        state["scenario"] = sc_k
        state["subfocus"] = sub_k
        state["mins"] = mins_v
        state["level"] = lvl_k
        raw_d = date_edit.text().strip()
        if commit and raw_d:
            d_st, _, d_iso = _parse_target_date(raw_d)
            if d_st == "ok" and d_iso:
                date_edit.normalize_digits()
                raw_d = d_iso
        tl_k = str(plan_tlang_combo.currentData() or state["target_lang"] or "en")
        state["target_lang"] = tl_k
        status, badge, body, _rec_d = _compute_onboarding_plan_evaluation(
            sc_k, mins_v, lvl_k, raw_d, state["lang"], show_errors=commit, subfocus=sub_k, target_lang=tl_k
        )
        is_err = commit and status == "err"
        date_edit.setInvalid(is_err)
        badge_obj = (
            "sqPlanBadgeErr"
            if is_err
            else ("sqPlanBadgeWarn" if status == "warn" else "sqPlanBadgeOk")
        )
        if advice_badge_lbl.objectName() != badge_obj:
            advice_badge_lbl.setObjectName(badge_obj)
            st = advice_badge_lbl.style()
            if st is not None:
                st.unpolish(advice_badge_lbl)
                st.polish(advice_badge_lbl)
        advice_badge_lbl.setText(badge)
        advice_body_lbl.setText(body)

    def _on_auto_date_clicked() -> None:
        sc_k = str(plan_scenario_combo.currentData() or state["scenario"] or "exam")
        sub_k = str(plan_subfocus_combo.currentData() or state["subfocus"] or "")
        tl_k = str(plan_tlang_combo.currentData() or state["target_lang"] or "en")
        mins_v = int(plan_mins_combo.currentData() or state["mins"] or 20)
        lvl_k = str(plan_level_combo.currentData() or state["level"] or "fluent")
        _, _, _, rec_d = _compute_onboarding_plan_evaluation(
            sc_k, mins_v, lvl_k, "", state["lang"], subfocus=sub_k, target_lang=tl_k
        )
        date_edit.setText(rec_d.isoformat())
        _refresh_plan_advice(commit=True)

    def _on_pick_date_clicked() -> None:
        sc_k = str(plan_scenario_combo.currentData() or state["scenario"] or "exam")
        sub_k = str(plan_subfocus_combo.currentData() or state["subfocus"] or "")
        tl_k = str(plan_tlang_combo.currentData() or state["target_lang"] or "en")
        mins_v = int(plan_mins_combo.currentData() or state["mins"] or 20)
        lvl_k = str(plan_level_combo.currentData() or state["level"] or "fluent")
        d_st, d_obj, _ = _parse_target_date(date_edit.text().strip())
        _, _, _, rec_d = _compute_onboarding_plan_evaluation(
            sc_k, mins_v, lvl_k, "", state["lang"], subfocus=sub_k, target_lang=tl_k
        )
        act, picked_iso = app_theme.pick_future_date(
            dlg,
            current_date=d_obj if d_st == "ok" else None,
            default_date=rec_d,
            lang=state["lang"],
        )
        if act == "pick":
            date_edit.setText(picked_iso)
        elif act == "clear":
            date_edit.setText("")
        _refresh_plan_advice(commit=True)

    def _sync_rec_mode_for_plan(sc_k: str, sub_k: str) -> None:
        if state["mode_touched"] or mode_combo.currentData() == "smart":
            return
        prof_m = proficiency.get_plan_profile({"plan_scenario": sc_k, "plan_subfocus": sub_k})
        rec_m = str(prof_m.get("rec_mode") or "syllable")
        m_i = mode_combo.findData(rec_m)
        if m_i >= 0:
            mode_combo.blockSignals(True)
            mode_combo.setCurrentIndex(m_i)
            mode_combo.blockSignals(False)

    def _on_tlang_changed(_idx: int) -> None:
        tl_k = str(plan_tlang_combo.currentData() or "en")
        state["target_lang"] = tl_k
        sc_k = str(plan_scenario_combo.currentData() or state["scenario"] or "exam")
        _populate_subfocus_combo(sc_k, state["lang"], target_lang=tl_k, keep_sub=None)
        goal_edit.setPlaceholderText(_plan_goal_placeholder(tl_k, state["lang"]))
        _sync_rec_mode_for_plan(sc_k, state["subfocus"])
        _refresh_plan_advice()

    def _on_scenario_changed(_idx: int) -> None:
        sc_k = str(plan_scenario_combo.currentData() or "exam")
        state["scenario"] = sc_k
        tl_k = str(plan_tlang_combo.currentData() or state["target_lang"] or "en")
        _populate_subfocus_combo(sc_k, state["lang"], target_lang=tl_k, keep_sub=None)
        _sync_rec_mode_for_plan(sc_k, state["subfocus"])
        _refresh_plan_advice()

    def _on_subfocus_changed(_idx: int = 0) -> None:
        sub_k = str(plan_subfocus_combo.currentData() or state["subfocus"])
        state["subfocus"] = sub_k
        sc_k = str(plan_scenario_combo.currentData() or state["scenario"] or "exam")
        _sync_rec_mode_for_plan(sc_k, sub_k)
        _refresh_plan_advice()

    def _sync_scroll_hint() -> None:
        unlocked = bool(state["scrolled_bottom"])
        accept_terms_btn.setEnabled(unlocked)
        if unlocked:
            scroll_hint_lbl.setStyleSheet(f"color: {app_theme.status_color('ok')}; font-size: 12px; font-weight: 600;")
            hint_key = "onb_p1_reopen_ready" if state["already_accepted"] else "onb_scroll_ready"
            scroll_hint_lbl.setText(i18n.tr(hint_key, lang=state["lang"]))
        else:
            scroll_hint_lbl.setStyleSheet(f"color: {app_theme.status_color('warn')}; font-size: 12px; font-weight: 600;")
            scroll_hint_lbl.setText(i18n.tr("onb_scroll_pending", lang=state["lang"]))

    def _check_scroll_bottom(*_args: Any) -> bool:
        if state["already_accepted"]:
            state["scrolled_bottom"] = True
            _sync_scroll_hint()
            return True
        if stack.currentIndex() != 1:
            _sync_scroll_hint()
            return bool(state["scrolled_bottom"])
        sb = terms_view.verticalScrollBar()
        if sb is None:
            _sync_scroll_hint()
            return bool(state["scrolled_bottom"])
        if int(sb.maximum()) > 0:
            at_bottom = int(sb.value()) >= max(0, int(sb.maximum()) - 4)
        else:
            vp = terms_view.viewport()
            doc = terms_view.document()
            vp_h = int(vp.height()) if vp is not None else 0
            doc_h = float(doc.size().height()) if doc is not None else 0.0
            at_bottom = bool(terms_view.isVisible() and vp_h > 100 and doc_h > 0 and doc_h <= vp_h + 4)
        if at_bottom and not state["scrolled_bottom"]:
            state["scrolled_bottom"] = True
        _sync_scroll_hint()
        return bool(state["scrolled_bottom"])

    def _retranslate_wizard(target_lang: str | None = None) -> None:
        lc = i18n.normalize_lang(target_lang if target_lang is not None else state["lang"])
        state["lang"] = lc
        i18n.set_lang(lc)
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft if i18n.is_rtl(lc) else Qt.LayoutDirection.LeftToRight)

        step_keys = ("onb_step_1", "onb_step_2", "onb_step_3", "onb_step_4")
        for idx, sp in enumerate(step_pills):
            sp.setText(i18n.tr(step_keys[idx], lang=lc))

        # Page 0
        p0_title.setText(i18n.tr("onb_p0_title", lang=lc))
        p0_sub.setText(i18n.tr("onb_p0_sub", lang=lc))
        p0_next_btn.setText(app_theme.qt_text(i18n.tr("common_next", lang=lc)))

        # Page 1
        p1_title.setText(i18n.tr("onb_p1_title", lang=lc))
        p1_sub.setText(i18n.tr("onb_p1_sub", lang=lc))
        p1_back_btn.setText(app_theme.qt_text(i18n.tr("common_back", lang=lc)))
        disagree_btn.setText(
            app_theme.qt_text(i18n.tr("common_close", lang=lc) if reopen_mode else i18n.tr("onb_disagree_quit", lang=lc))
        )
        accept_terms_btn.setText(app_theme.qt_text(i18n.tr("onb_agree_continue", lang=lc)))
        terms_view.setHtml(i18n.get_terms_html(lc, night=app_theme.is_night_mode()))
        _sync_scroll_hint()

        # Page 2 — Study Plan + Preferences
        p2_title.setText(i18n.tr("onb_p2_title", lang=lc))
        p2_sub.setText(i18n.tr("onb_p2_sub", lang=lc))
        plan_sec_lbl.setText(i18n.tr("onb_plan_sec", lang=lc))
        tlang_lbl.setText(i18n.tr("onb_plan_tlang_lbl", lang=lc))
        scene_lbl.setText(i18n.tr("onb_plan_scene_lbl", lang=lc))
        sub_lbl.setText(i18n.tr("onb_plan_sub_lbl", lang=lc))
        mins_lbl.setText(i18n.tr("onb_plan_mins_lbl", lang=lc))
        level_lbl.setText(i18n.tr("onb_plan_level_lbl", lang=lc))
        date_lbl.setText(i18n.tr("onb_plan_date_lbl", lang=lc))
        pick_date_btn.setText(app_theme.qt_text(i18n.tr("plan_pick_date_btn", lang=lc)))
        auto_date_btn.setText(app_theme.qt_text(i18n.tr("onb_plan_auto_date", lang=lc)))
        advice_title_lbl.setText(i18n.tr("onb_plan_advice_title", lang=lc))
        prefs_sec_lbl.setText(i18n.tr("onb_plan_prefs_sec", lang=lc))

        saved_tl = str(plan_tlang_combo.currentData() or state["target_lang"] or "en")
        plan_tlang_combo.blockSignals(True)
        plan_tlang_combo.clear()
        for tl_k in _PLAN_TARGET_LANGS:
            plan_tlang_combo.addItem(i18n.tr(f"study_lang_{tl_k}", lang=lc), tl_k)
        plan_tlang_combo.setCurrentIndex(max(0, plan_tlang_combo.findData(saved_tl)))
        plan_tlang_combo.blockSignals(False)
        state["target_lang"] = str(plan_tlang_combo.currentData() or saved_tl)

        saved_sc = str(plan_scenario_combo.currentData() or state["scenario"])
        plan_scenario_combo.blockSignals(True)
        plan_scenario_combo.clear()
        for sc_k, sc_tr, _, _ in _ONB_PLAN_SCENARIOS:
            plan_scenario_combo.addItem(i18n.tr(sc_tr, lang=lc), sc_k)
        plan_scenario_combo.setCurrentIndex(max(0, plan_scenario_combo.findData(saved_sc)))
        plan_scenario_combo.blockSignals(False)

        _populate_subfocus_combo(
            str(plan_scenario_combo.currentData() or saved_sc),
            lc,
            target_lang=state["target_lang"],
            keep_sub=state["subfocus"],
        )

        saved_mins = int(plan_mins_combo.currentData() or state["mins"])
        plan_mins_combo.blockSignals(True)
        plan_mins_combo.clear()
        for m_val, m_tr in _ONB_PLAN_MINS:
            plan_mins_combo.addItem(i18n.tr(m_tr, lang=lc), m_val)
        plan_mins_combo.setCurrentIndex(max(0, plan_mins_combo.findData(saved_mins)))
        plan_mins_combo.blockSignals(False)

        saved_lvl = str(plan_level_combo.currentData() or state["level"])
        plan_level_combo.blockSignals(True)
        plan_level_combo.clear()
        for l_k, l_tr, _ in _ONB_PLAN_LEVELS:
            plan_level_combo.addItem(i18n.tr(l_tr, lang=lc), l_k)
        plan_level_combo.setCurrentIndex(max(0, plan_level_combo.findData(saved_lvl)))
        plan_level_combo.blockSignals(False)

        theme_lbl.setText(i18n.tr("set_theme_lbl", lang=lc))
        saved_theme = str(theme_combo.currentData() or cur_t)
        theme_combo.blockSignals(True)
        theme_combo.clear()
        theme_combo.addItem(i18n.tr("set_theme_follow", lang=lc), "follow")
        theme_combo.addItem(i18n.tr("set_theme_light", lang=lc), "light")
        theme_combo.addItem(i18n.tr("set_theme_dark", lang=lc), "dark")
        theme_combo.setCurrentIndex(max(0, theme_combo.findData(saved_theme)))
        theme_combo.blockSignals(False)

        goal_lbl.setText(i18n.tr("set_goal_name", lang=lc))
        goal_edit.setPlaceholderText(_plan_goal_placeholder(state["target_lang"], lc))
        date_edit.setPlaceholderText(i18n.tr("set_date_ph", lang=lc))

        mode_lbl.setText(i18n.tr("set_mode_sec", lang=lc))
        saved_mode = str(mode_combo.currentData() or cur_m)
        mode_combo.blockSignals(True)
        mode_combo.clear()
        for mk in ("smart", *_ALL_MODES):
            mode_combo.addItem(_mode_opt_label(mk, lang=lc), mk)
        mode_combo.setCurrentIndex(max(0, mode_combo.findData(saved_mode)))
        mode_combo.blockSignals(False)

        local_acct_sec_lbl.setText(i18n.tr("onb_local_acct_sec", lang=lc))
        local_acct_desc_lbl.setText(i18n.tr("onb_local_acct_desc", lang=lc))
        display_name_lbl.setText(i18n.tr("onb_display_name_lbl", lang=lc))
        display_name_edit.setPlaceholderText(i18n.tr("onb_display_name_ph", lang=lc))
        _cur_pm_name = str(getattr(getattr(mw, "pm", None), "name", "") or "默认学习档")
        cur_profile_lbl.setText(i18n.tr("onb_cur_profile_lbl", lang=lc, pname=_cur_pm_name))
        manage_profile_btn.setText(app_theme.qt_text(i18n.tr("onb_manage_profile_btn", lang=lc)))

        p2_back_btn.setText(app_theme.qt_text(i18n.tr("common_back", lang=lc)))
        p2_skip_btn.setText(app_theme.qt_text(i18n.tr("onb_skip_cfg", lang=lc)))
        p2_next_btn.setText(app_theme.qt_text(i18n.tr("common_next", lang=lc)))
        _refresh_plan_advice()

        # Page 3
        _typed_name = display_name_edit.text().strip()
        p3_title.setText(
            i18n.tr("onb_p3_title_named", lang=lc, name=_typed_name)
            if _typed_name
            else i18n.tr("onb_p3_title", lang=lc)
        )
        p3_sub.setText(i18n.tr("onb_p3_sub", lang=lc))
        import_banner_t.setText(i18n.tr("onb_import_banner_t", lang=lc))
        import_banner_d.setText(i18n.tr("onb_import_banner_d", lang=lc))
        for f_idx, (ft_lbl, fd_lbl) in enumerate(feat_widgets, start=1):
            ft_lbl.setText(i18n.tr(f"onb_feat{f_idx}_t", lang=lc))
            fd_lbl.setText(i18n.tr(f"onb_feat{f_idx}_d", lang=lc))
        _refresh_support_card(lc)
        cloud_sec_lbl.setText(i18n.tr("onb_cloud_sec", lang=lc))
        _sync_ok, _sync_u = _get_sync_account_status()
        if _sync_ok and _sync_u:
            cloud_note_lbl.setText(i18n.tr("onb_sync_connected", lang=lc, uname=_sync_u))
            onb_sync_btn.setText(app_theme.qt_text(i18n.tr("set_sync_do_sync", lang=lc)))
        else:
            cloud_note_lbl.setText(i18n.tr("onb_cloud_note", lang=lc))
            onb_sync_btn.setText(app_theme.qt_text(i18n.tr("onb_sync_btn", lang=lc)))
        p3_back_btn.setText(app_theme.qt_text(i18n.tr("common_back", lang=lc)))
        import_btn.setText(app_theme.qt_text(i18n.tr("onb_import_cta", lang=lc)))
        convert_btn.setText(app_theme.qt_text(i18n.tr("onb_convert_cta", lang=lc)))
        finish_btn.setText(app_theme.qt_text(i18n.tr("onb_finish_cta", lang=lc)))
        p3.fit_content()

    def _refresh_p3_header_and_sync() -> None:
        lc = state["lang"]
        _typed_name = display_name_edit.text().strip()
        p3_title.setText(
            i18n.tr("onb_p3_title_named", lang=lc, name=_typed_name)
            if _typed_name
            else i18n.tr("onb_p3_title", lang=lc)
        )
        _sync_ok, _sync_u = _get_sync_account_status()
        if _sync_ok and _sync_u:
            cloud_note_lbl.setText(i18n.tr("onb_sync_connected", lang=lc, uname=_sync_u))
            onb_sync_btn.setText(app_theme.qt_text(i18n.tr("set_sync_do_sync", lang=lc)))
        else:
            cloud_note_lbl.setText(i18n.tr("onb_cloud_note", lang=lc))
            onb_sync_btn.setText(app_theme.qt_text(i18n.tr("onb_sync_btn", lang=lc)))

        p3.fit_content()

    def _go_step(idx: int) -> None:
        clamped = max(0, min(3, int(idx)))
        stack.setCurrentIndex(clamped)
        for p_i, sp in enumerate(step_pills):
            sp.setChecked(p_i == clamped)
        if clamped == 1:
            if not state["scrolled_bottom"]:
                terms_view.verticalScrollBar().setValue(0)
            QTimer.singleShot(0, _check_scroll_bottom)
        elif clamped == 2:
            _refresh_plan_advice()
        elif clamped == 3:
            _refresh_p3_header_and_sync()

    def _on_lang_row_changed(row: int) -> None:
        it = lang_list.item(row)
        if it is None:
            return
        chosen = i18n.normalize_lang(str(it.data(Qt.ItemDataRole.UserRole) or "zh_CN"))
        if chosen != state["lang"]:
            _retranslate_wizard(chosen)

    def _on_theme_preview(_idx: int) -> None:
        chosen_t = str(theme_combo.currentData() or "follow")
        _apply_theme_choice(chosen_t)
        app_theme.apply_dialog_theme(dlg)
        terms_view.setHtml(i18n.get_terms_html(state["lang"], night=app_theme.is_night_mode()))
        _sync_scroll_hint()
        _refresh_plan_advice()

    def _on_disagree() -> None:
        if reopen_mode:
            state["force_close"] = True
            dlg.close()
            return
        state["force_close"] = True
        dlg.close()
        if callable(on_quit_cb):
            on_quit_cb()
        else:
            _quit_app_immediately()

    def _on_accept_terms() -> None:
        if not _check_scroll_bottom():
            app_theme.show_toast(
                i18n.tr("onb_scroll_pending", lang=state["lang"]),
                period=2200,
                kind="warn",
                parent=dlg,
            )
            return
        state["terms_accepted"] = True
        _go_step(2)

    def _on_p2_next() -> None:
        raw_date = date_edit.text().strip()
        d_st, _d_obj, norm_iso = _parse_target_date(raw_date)
        if d_st in ("invalid", "past", "too_far"):
            _refresh_plan_advice(commit=True)
            date_edit.setFocus()
            err_k = (
                "plan_date_past_toast"
                if d_st == "past"
                else ("plan_date_far_toast" if d_st == "too_far" else "set_date_err")
            )
            app_theme.show_toast(
                i18n.tr(err_k, lang=state["lang"]),
                period=2600,
                kind="warn",
                parent=dlg,
            )
            return
        if norm_iso:
            date_edit.normalize_digits()
        _go_step(3)

    def _finish_wizard(
        import_after: bool = False,
        save_personal: bool = True,
        convert_after: bool = False,
    ) -> None:
        chosen_lang = state["lang"]
        prev_lang = _get_current_interface_lang()
        cfg = get_cfg()
        cfg["onboarding_done"] = True
        cfg["ui_lang"] = chosen_lang
        # Keep study_lang linked cleanly when UI language changes (or wasn't explicitly set yet)
        if chosen_lang != prev_lang or not str(cfg.get("study_lang") or "").strip():
            cfg["study_lang"] = chosen_lang
            i18n.set_study_lang(chosen_lang)
        if save_personal:
            cfg["user_display_name"] = display_name_edit.text().strip()
            cfg["ui_theme"] = str(theme_combo.currentData() or "follow")
            if mode_combo.currentData() != cfg.get("mode"):
                free_practice.set_smart_deck()
            cfg["smart_enabled"] = mode_combo.currentData() == "smart"
            if not cfg["smart_enabled"]:
                cfg["mode"] = str(mode_combo.currentData() or "syllable")
            cfg["plan_target_lang"] = str(plan_tlang_combo.currentData() or state["target_lang"] or "en")
            cfg["plan_scenario"] = str(plan_scenario_combo.currentData() or state["scenario"])
            cfg["plan_subfocus"] = str(plan_subfocus_combo.currentData() or state["subfocus"])
            cfg["plan_daily_mins"] = int(plan_mins_combo.currentData() or state["mins"] or 20)
            cfg["plan_target_level"] = str(plan_level_combo.currentData() or state["level"])
            cfg["goal_name"] = goal_edit.text().strip()
            raw_d = date_edit.text().strip()
            d_st, _d_obj, norm_iso = _parse_target_date(raw_d)
            if d_st == "ok":
                cfg["cet4_exam_date"] = norm_iso
            elif d_st == "empty":
                cfg["cet4_exam_date"] = ""
        save_cfg(cfg)
        _apply_theme_choice(str(cfg.get("ui_theme") or "follow"))
        _apply_interface_lang(chosen_lang, notify_if_changed=(chosen_lang != prev_lang))
        state["completed"] = True
        state["import_after"] = bool(import_after)
        state["convert_after"] = bool(convert_after)
        state["terms_accepted"] = True
        dlg.accept()
        if convert_after:
            QTimer.singleShot(80, _open_deck_converter_dialog)
        elif import_after and mw is not None and hasattr(mw, "onImport"):
            QTimer.singleShot(80, mw.onImport)
        else:
            try:
                _refresh_active_view()
            except Exception:
                pass

    def _on_sync_btn_clicked() -> None:
        logged_in, _uname = _get_sync_account_status()
        if logged_in and mw is not None and hasattr(mw, "onSync"):
            try:
                mw.onSync()
            except Exception:
                pass
            _refresh_p3_header_and_sync()
            return
        login_dlg = _build_sync_login_dialog(parent=dlg, on_logged_in=_refresh_p3_header_and_sync)
        app_theme.exec_once(login_dlg)
        _refresh_p3_header_and_sync()

    def _on_manage_profile_clicked() -> None:
        def _after_pm_change() -> None:
            _cur_pm_name = str(getattr(getattr(mw, "pm", None), "name", "") or "默认学习档")
            cur_profile_lbl.setText(i18n.tr("onb_cur_profile_lbl", lang=state["lang"], pname=_cur_pm_name))
            saved_dn = _get_user_display_name(get_cfg())
            if saved_dn and saved_dn != display_name_edit.text().strip():
                display_name_edit.setText(saved_dn)

        _open_profile_manager_dialog(parent=dlg, on_changed_cb=_after_pm_change)

    sb = terms_view.verticalScrollBar()
    if sb is not None:
        qconnect(sb.valueChanged, _check_scroll_bottom)
        qconnect(sb.rangeChanged, _check_scroll_bottom)

    def _on_wizard_finished(_res: int = 0) -> None:
        if not state["completed"]:
            i18n.set_lang(cur_lang)
            _apply_theme_choice(cur_t)

    dlg._on_close_cb = _on_wizard_finished
    qconnect(dlg.finished, _on_wizard_finished)
    qconnect(lang_list.currentRowChanged, _on_lang_row_changed)
    qconnect(lang_list.itemDoubleClicked, lambda _it: _go_step(1))
    qconnect(p0_next_btn.clicked, lambda: _go_step(1))
    qconnect(p1_back_btn.clicked, lambda: _go_step(0))
    qconnect(disagree_btn.clicked, _on_disagree)
    qconnect(accept_terms_btn.clicked, _on_accept_terms)
    qconnect(plan_tlang_combo.currentIndexChanged, _on_tlang_changed)
    qconnect(plan_scenario_combo.currentIndexChanged, _on_scenario_changed)
    qconnect(plan_subfocus_combo.currentIndexChanged, _on_subfocus_changed)
    qconnect(plan_mins_combo.currentIndexChanged, lambda _i=0: _refresh_plan_advice())
    qconnect(plan_level_combo.currentIndexChanged, lambda _i=0: _refresh_plan_advice())
    qconnect(date_edit.textChanged, lambda _t="": _refresh_plan_advice(commit=False))
    qconnect(date_edit.editingFinished, lambda: _refresh_plan_advice(commit=True))
    qconnect(pick_date_btn.clicked, _on_pick_date_clicked)
    qconnect(auto_date_btn.clicked, _on_auto_date_clicked)
    qconnect(mode_combo.activated, lambda _i=0: state.__setitem__("mode_touched", True))
    qconnect(theme_combo.currentIndexChanged, _on_theme_preview)
    qconnect(manage_profile_btn.clicked, _on_manage_profile_clicked)
    qconnect(onb_sync_btn.clicked, _on_sync_btn_clicked)
    qconnect(p2_back_btn.clicked, lambda: _go_step(1))
    qconnect(p2_skip_btn.clicked, lambda: _go_step(3))
    qconnect(p2_next_btn.clicked, _on_p2_next)
    qconnect(p3_back_btn.clicked, lambda: _go_step(2))
    qconnect(import_btn.clicked, lambda: _finish_wizard(import_after=True, save_personal=True))
    qconnect(convert_btn.clicked, lambda: _finish_wizard(import_after=False, save_personal=True, convert_after=True))
    qconnect(finish_btn.clicked, lambda: _finish_wizard(import_after=False, save_personal=True))

    _retranslate_wizard(cur_lang)
    _go_step(1 if already_accepted else 0)

    for b in dlg.findChildren(QPushButton):
        b.setAutoDefault(False)
        b.setDefault(False)

    dlg._sq_onboarding = {  # type: ignore[attr-defined]
        "stack": stack,
        "lang_list": lang_list,
        "terms_view": terms_view,
        "scroll_hint_lbl": scroll_hint_lbl,
        "accept_terms_btn": accept_terms_btn,
        "disagree_btn": disagree_btn,
        "theme_combo": theme_combo,
        "goal_edit": goal_edit,
        "date_edit": date_edit,
        "mode_combo": mode_combo,
        "display_name_edit": display_name_edit,
        "local_acct_card": local_acct_card,
        "manage_profile_btn": manage_profile_btn,
        "p3_sync_card": p3_sync_card,
        "p3_support_card": p3_support_card,
        "p3_support_btn": p3_support_btn,
        "p3_support_lbl": p3_support_lbl,
        "refresh_support": _refresh_support_card,
        "p3_title": p3_title,
        "cloud_note_lbl": cloud_note_lbl,
        "onb_sync_btn": onb_sync_btn,
        "plan_target_lang_combo": plan_tlang_combo,
        "plan_scenario_combo": plan_scenario_combo,
        "plan_subfocus_combo": plan_subfocus_combo,
        "plan_mins_combo": plan_mins_combo,
        "plan_level_combo": plan_level_combo,
        "auto_date_btn": auto_date_btn,
        "advice_badge_lbl": advice_badge_lbl,
        "advice_body_lbl": advice_body_lbl,
        "p2_skip_btn": p2_skip_btn,
        "import_hero_card": import_hero_card,
        "import_btn": import_btn,
        "convert_btn": convert_btn,
        "finish_btn": finish_btn,
        "state": state,
        "check_scroll_bottom": _check_scroll_bottom,
        "go_step": _go_step,
        "retranslate": _retranslate_wizard,
        "finish": _finish_wizard,
    }
    dlg._sq_first_run = {  # type: ignore[attr-defined]
        "lang_list": lang_list,
        "start_btn": finish_btn,
        "confirm": lambda: _finish_wizard(import_after=False, save_personal=True),
    }
    return dlg


def _build_first_run_lang_dialog(parent: Any = None) -> QDialog:
    """Backwards-compatible entrypoint returning the 4-step Onboarding Wizard."""
    return _build_onboarding_wizard(parent=parent, reopen_mode=False)


def _maybe_show_first_run_lang_dialog() -> None:
    if mw is None or getattr(mw, "col", None) is None:
        return
    cfg = get_cfg()
    if bool(cfg.get("onboarding_done", True)):
        return
    dlg = _build_onboarding_wizard(parent=mw, reopen_mode=False)
    res = app_theme.exec_once(dlg)
    if res:
        _sync_all_main_ui()
        try:
            tb_obj = getattr(mw, "toolbar", None)
            if tb_obj is not None and hasattr(tb_obj, "draw"):
                tb_obj.draw()
        except Exception:
            pass
        _refresh_active_view()


def _open_update_dialog(parent: Any = None, override_url: str | None = None) -> None:
    dlg = updater.build_update_dialog(
        parent or mw,
        get_cfg(),
        pending_update=_pending_update_info,
        mw_ref=mw,
        override_url=override_url,
    )
    dlg.exec()


def _open_data_folder() -> None:
    folder = data_store.get_data_dir(mw)
    try:
        if os.name == "nt" and hasattr(os, "startfile"):
            os.startfile(folder)
    except Exception:
        pass


_GENERIC_PROFILE_NAMES: frozenset[str] = frozenset({
    "default",
    "user 1",
    "默认学习档",
    "預設學習檔",
    "profile 1",
})
_INVALID_PROFILE_CHARS_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def _get_user_display_name(cfg: dict[str, Any] | None = None) -> str:
    """Return user's friendly display name (explicit setting, or non-generic local profile name)."""
    c = cfg if isinstance(cfg, dict) else get_cfg()
    explicit = str(c.get("user_display_name") or "").strip()
    if explicit:
        return explicit
    try:
        pname = str(getattr(getattr(mw, "pm", None), "name", "") or "").strip()
        if pname and pname.lower() not in _GENERIC_PROFILE_NAMES:
            return pname
    except Exception:
        pass
    return ""


def _validate_local_profile_name(raw_name: str, existing_profiles: list[str], ignore_name: str = "") -> str:
    """Validate a local profile name; returns '' if valid else an i18n error key."""
    name = str(raw_name or "").strip()
    if not name:
        return "pm_err_empty"
    if (
        name.lower() == "_global"
        or name in (".", "..")
        or _INVALID_PROFILE_CHARS_RE.search(name)
        or name.endswith(".")
    ):
        return "pm_err_invalid"
    low_ignore = str(ignore_name or "").strip().lower()
    for p in existing_profiles:
        pl = str(p or "").strip().lower()
        if pl == name.lower() and pl != low_ignore:
            return "pm_err_exists"
    return ""


def _safe_switch_local_profile(target_name: str) -> None:
    """Safely unload active profile, switch to target_name, and reload Antiempty Desk cleanly."""
    if mw is None or getattr(mw, "pm", None) is None:
        return
    target = str(target_name or "").strip()
    if not target:
        return
    _close_modeless_dialogs()

    def _do_load() -> None:
        try:
            mw.pm.openProfile(target)
        except Exception:
            try:
                mw.pm.load(target)
            except Exception:
                return
        try:
            mw.loadProfile()
        except Exception:
            pass

    if hasattr(mw, "unloadProfile"):
        try:
            mw.unloadProfile(_do_load)
            return
        except Exception:
            pass
    _do_load()


def _safe_rename_local_profile(old_name: str, new_name: str) -> None:
    """Safely rename a local profile without Windows file locks by unloading collection first."""
    if mw is None or getattr(mw, "pm", None) is None:
        return
    pm = mw.pm
    cur_active = str(getattr(pm, "name", "") or "")
    was_active = cur_active.lower() == old_name.lower()
    _close_modeless_dialogs()

    def _do_rename() -> None:
        try:
            if not was_active:
                pm.load(old_name)
            pm.rename(new_name)
            pm.save()
            target_after = new_name if was_active else cur_active
            if target_after:
                try:
                    pm.openProfile(target_after)
                except Exception:
                    pm.load(target_after)
        except Exception:
            try:
                if cur_active:
                    pm.load(cur_active)
            except Exception:
                pass
        try:
            mw.loadProfile()
        except Exception:
            pass

    if hasattr(mw, "unloadProfile"):
        try:
            mw.unloadProfile(_do_rename)
            return
        except Exception:
            pass
    _do_rename()


def _build_profile_manager_dialog(
    parent: Any = None,
    on_changed_cb: Any = None,
) -> QDialog:
    """Modern Light/Dark themed Local Account & Profile Manager replacing legacy Anki Profile Manager."""
    eff_parent = parent if isinstance(parent, QWidget) else (mw if isinstance(mw, QWidget) else None)
    dlg = QDialog(eff_parent)
    dlg.setWindowTitle(i18n.tr("pm_title"))
    dlg.setMinimumWidth(480)
    dlg.setMaximumWidth(580)
    if i18n.is_rtl():
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app_theme.apply_dialog_theme(dlg)

    root = QVBoxLayout(dlg)
    root.setContentsMargins(18, 16, 18, 16)
    root.setSpacing(12)

    title_lbl = QLabel(i18n.tr("pm_title"), dlg)
    title_lbl.setObjectName("sqDlgTitle")
    sub_lbl = QLabel(i18n.tr("pm_sub"), dlg)
    sub_lbl.setObjectName("sqDlgSub")
    sub_lbl.setWordWrap(True)
    root.addWidget(title_lbl)
    root.addWidget(sub_lbl)

    # Card 1: Personal Display Name
    name_card = QFrame(dlg)
    name_card.setObjectName("sqCard")
    nc_lay = QVBoxLayout(name_card)
    nc_lay.setContentsMargins(14, 12, 14, 12)
    nc_lay.setSpacing(8)
    nc_title = QLabel(i18n.tr("pm_name_sec"), name_card)
    nc_title.setObjectName("sqSecTitle")
    nc_lay.addWidget(nc_title)

    nc_row = QHBoxLayout()
    nc_row.setSpacing(8)
    nc_lbl = QLabel(i18n.tr("pm_name_lbl"), name_card)
    nc_lbl.setObjectName("sqFormLabel")
    name_edit = QLineEdit(str(get_cfg().get("user_display_name") or ""), name_card)
    name_edit.setPlaceholderText(i18n.tr("onb_display_name_ph"))
    name_edit.setMaxLength(40)
    save_name_btn = QPushButton(app_theme.qt_text(i18n.tr("pm_name_save")), name_card)
    save_name_btn.setObjectName("sqSoftBtn")
    save_name_btn.setAutoDefault(False)
    nc_row.addWidget(nc_lbl)
    nc_row.addWidget(name_edit, 1)
    nc_row.addWidget(save_name_btn)
    nc_lay.addLayout(nc_row)
    root.addWidget(name_card)

    def _on_save_display_name() -> None:
        val = name_edit.text().strip()
        c_cur = get_cfg()
        c_cur["user_display_name"] = val
        save_cfg(c_cur)
        _refresh_active_view()
        if callable(on_changed_cb):
            try:
                on_changed_cb()
            except Exception:
                pass
        app_theme.show_toast(
            i18n.tr("pm_name_saved", name=val) if val else i18n.tr("pm_name_cleared"),
            period=2000,
            kind="success" if val else "info",
            parent=dlg,
        )

    qconnect(save_name_btn.clicked, _on_save_display_name)
    qconnect(name_edit.returnPressed, _on_save_display_name)

    # Card 2: Local Profiles List + Actions
    list_card = QFrame(dlg)
    list_card.setObjectName("sqCard")
    lc_lay = QVBoxLayout(list_card)
    lc_lay.setContentsMargins(14, 12, 14, 12)
    lc_lay.setSpacing(10)
    lc_title = QLabel(i18n.tr("pm_list_sec"), list_card)
    lc_title.setObjectName("sqSecTitle")
    lc_lay.addWidget(lc_title)

    prof_list = QListWidget(list_card)
    prof_list.setObjectName("sqLangList")
    prof_list.setMinimumHeight(156)
    prof_list.setMaximumHeight(230)
    lc_lay.addWidget(prof_list)

    act_row1 = QHBoxLayout()
    act_row1.setSpacing(8)
    switch_btn = QPushButton(app_theme.qt_text(i18n.tr("pm_btn_switch")), list_card)
    switch_btn.setObjectName("sqPrimaryBtn")
    switch_btn.setAutoDefault(False)
    create_btn = QPushButton(app_theme.qt_text(i18n.tr("pm_btn_create")), list_card)
    create_btn.setObjectName("sqSoftBtn")
    create_btn.setAutoDefault(False)
    rename_btn = QPushButton(app_theme.qt_text(i18n.tr("pm_btn_rename")), list_card)
    rename_btn.setObjectName("sqGhostBtn")
    rename_btn.setAutoDefault(False)
    delete_btn = QPushButton(app_theme.qt_text(i18n.tr("pm_btn_delete")), list_card)
    delete_btn.setObjectName("sqWarnBtn")
    delete_btn.setAutoDefault(False)
    act_row1.addWidget(switch_btn)
    act_row1.addWidget(create_btn)
    act_row1.addWidget(rename_btn)
    act_row1.addWidget(delete_btn)
    lc_lay.addLayout(act_row1)
    root.addWidget(list_card)

    def _get_pm_profiles() -> tuple[list[str], str]:
        pm = getattr(mw, "pm", None) if mw is not None else None
        if pm is None:
            return ["默认学习档"], "默认学习档"
        try:
            profs = list(pm.profiles())
        except Exception:
            profs = []
        active = str(getattr(pm, "name", "") or "")
        if not profs and active:
            profs = [active]
        return profs, active

    def _selected_profile_name() -> str:
        it = prof_list.currentItem()
        return str(it.data(Qt.ItemDataRole.UserRole) or "") if it is not None else ""

    def _sync_action_buttons() -> None:
        profs, active = _get_pm_profiles()
        sel = _selected_profile_name()
        has_pm = getattr(mw, "pm", None) is not None
        is_active = bool(sel and active and sel.lower() == active.lower())
        switch_btn.setEnabled(bool(has_pm and sel and not is_active))
        create_btn.setEnabled(bool(has_pm))
        rename_btn.setEnabled(bool(has_pm and sel))
        delete_btn.setEnabled(bool(has_pm and sel and not is_active and len(profs) > 1))

    def _reload_profiles(select_name: str = "") -> None:
        profs, active = _get_pm_profiles()
        prof_list.clear()
        sel_row = 0
        for idx, pname in enumerate(profs):
            is_cur = bool(active and pname.lower() == active.lower())
            disp = f"●  {pname}   ({i18n.tr('pm_active_tag')})" if is_cur else f"○  {pname}"
            it = QListWidgetItem(disp)
            it.setData(Qt.ItemDataRole.UserRole, pname)
            prof_list.addItem(it)
            if select_name and pname.lower() == select_name.lower():
                sel_row = idx
            elif not select_name and is_cur:
                sel_row = idx
        if prof_list.count() > 0:
            prof_list.setCurrentRow(sel_row)
        _sync_action_buttons()

    def _close_parent_dialogs_for_reload() -> None:
        cur_p = eff_parent
        while isinstance(cur_p, QDialog):
            nxt = cur_p.parentWidget() if hasattr(cur_p, "parentWidget") else None
            try:
                cur_p.close()
            except Exception:
                pass
            cur_p = nxt

    def _on_switch_clicked() -> None:
        sel = _selected_profile_name()
        _, active = _get_pm_profiles()
        if not sel or (active and sel.lower() == active.lower()):
            return
        dlg.accept()
        _close_parent_dialogs_for_reload()
        _toast(i18n.tr("pm_switching_toast", name=sel), period=2000, kind="info")
        QTimer.singleShot(40, lambda target=sel: _safe_switch_local_profile(target))

    def _on_create_clicked() -> None:
        pm = getattr(mw, "pm", None) if mw is not None else None
        if pm is None:
            return
        ok, new_name = app_theme.show_text_input_dialog(
            dlg,
            i18n.tr("pm_create_title"),
            i18n.tr("pm_create_prompt"),
            placeholder=i18n.tr("pm_create_ph"),
            ok_text=i18n.tr("pm_btn_create"),
        )
        if not ok:
            return
        profs, _ = _get_pm_profiles()
        err_k = _validate_local_profile_name(new_name, profs)
        if err_k:
            app_theme.show_toast(i18n.tr(err_k), period=2400, kind="warn", parent=dlg)
            return
        try:
            pm.create(new_name)
            if hasattr(pm, "save"):
                pm.save()
        except Exception:
            app_theme.show_toast(i18n.tr("pm_err_invalid"), period=2400, kind="warn", parent=dlg)
            return
        _reload_profiles(select_name=new_name)
        if callable(on_changed_cb):
            try:
                on_changed_cb()
            except Exception:
                pass
        if app_theme.show_confirm_dialog(
            dlg,
            i18n.tr("pm_create_title"),
            i18n.tr("pm_switch_after_create", name=new_name),
            confirm_text=i18n.tr("pm_btn_switch"),
        ):
            dlg.accept()
            _close_parent_dialogs_for_reload()
            _toast(i18n.tr("pm_switching_toast", name=new_name), period=2000, kind="info")
            QTimer.singleShot(40, lambda target=new_name: _safe_switch_local_profile(target))
        else:
            app_theme.show_toast(i18n.tr("pm_created_toast", name=new_name), period=2200, kind="success", parent=dlg)

    def _on_rename_clicked() -> None:
        pm = getattr(mw, "pm", None) if mw is not None else None
        sel = _selected_profile_name()
        if pm is None or not sel:
            return
        ok, new_name = app_theme.show_text_input_dialog(
            dlg,
            i18n.tr("pm_rename_title"),
            i18n.tr("pm_rename_prompt", old=sel),
            initial_text=sel,
            ok_text=i18n.tr("pm_btn_rename"),
        )
        if not ok or new_name == sel:
            return
        profs, _ = _get_pm_profiles()
        err_k = _validate_local_profile_name(new_name, profs, ignore_name=sel)
        if err_k:
            app_theme.show_toast(i18n.tr(err_k), period=2400, kind="warn", parent=dlg)
            return
        dlg.accept()
        _close_parent_dialogs_for_reload()
        _toast(i18n.tr("pm_renamed_toast", name=new_name), period=2200, kind="success")
        QTimer.singleShot(40, lambda o=sel, n=new_name: _safe_rename_local_profile(o, n))

    def _on_delete_clicked() -> None:
        pm = getattr(mw, "pm", None) if mw is not None else None
        sel = _selected_profile_name()
        profs, active = _get_pm_profiles()
        if pm is None or not sel or len(profs) <= 1 or (active and sel.lower() == active.lower()):
            return
        if not app_theme.show_confirm_dialog(
            dlg,
            i18n.tr("pm_del_title"),
            i18n.tr("pm_del_confirm", name=sel),
            confirm_text=i18n.tr("pm_btn_delete"),
            danger=True,
        ):
            return
        try:
            pm.remove(sel)
            if hasattr(pm, "save"):
                pm.save()
        except Exception:
            return
        _reload_profiles()
        if callable(on_changed_cb):
            try:
                on_changed_cb()
            except Exception:
                pass
        app_theme.show_toast(i18n.tr("pm_deleted_toast", name=sel), period=2200, kind="info", parent=dlg)

    def _on_open_backups() -> None:
        pm = getattr(mw, "pm", None) if mw is not None else None
        folder = ""
        if pm is not None and hasattr(pm, "backupFolder"):
            try:
                folder = str(pm.backupFolder() or "")
            except Exception:
                folder = ""
        if not folder or not os.path.isdir(folder):
            folder = data_store.get_data_dir(mw)
        try:
            if os.name == "nt" and hasattr(os, "startfile"):
                os.startfile(folder)
        except Exception:
            pass

    qconnect(prof_list.currentRowChanged, lambda _r=-1: _sync_action_buttons())
    qconnect(prof_list.itemDoubleClicked, lambda _it: _on_switch_clicked())
    qconnect(switch_btn.clicked, _on_switch_clicked)
    qconnect(create_btn.clicked, _on_create_clicked)
    qconnect(rename_btn.clicked, _on_rename_clicked)
    qconnect(delete_btn.clicked, _on_delete_clicked)

    foot = QHBoxLayout()
    foot.setSpacing(8)
    backups_btn = QPushButton(app_theme.qt_text(i18n.tr("pm_btn_backups")), dlg)
    backups_btn.setObjectName("sqGhostBtn")
    backups_btn.setAutoDefault(False)
    qconnect(backups_btn.clicked, _on_open_backups)
    close_btn = QPushButton(app_theme.qt_text(i18n.tr("common_close")), dlg)
    close_btn.setObjectName("sqGhostBtn")
    close_btn.setAutoDefault(False)
    qconnect(close_btn.clicked, dlg.accept)
    foot.addWidget(backups_btn)
    foot.addStretch(1)
    foot.addWidget(close_btn)
    root.addLayout(foot)

    _reload_profiles()
    app_theme._polish_input_controls(dlg, app_theme.is_night_mode())
    dlg.adjustSize()
    dlg._sq_profile_mgr = {  # type: ignore[attr-defined]
        "name_edit": name_edit,
        "save_name_btn": save_name_btn,
        "prof_list": prof_list,
        "switch_btn": switch_btn,
        "create_btn": create_btn,
        "rename_btn": rename_btn,
        "delete_btn": delete_btn,
        "backups_btn": backups_btn,
        "reload": _reload_profiles,
    }
    return dlg


def _open_profile_manager_dialog(parent: Any = None, on_changed_cb: Any = None) -> None:
    dlg = _build_profile_manager_dialog(parent=parent or mw, on_changed_cb=on_changed_cb)
    dlg.exec()


def _build_engine_prefs_dialog(parent: Any = None) -> QDialog:
    """Unified Light/Dark Antiempty Desk Engine Advanced Settings replacing unadapted native Anki Preferences."""
    eff_parent = parent if isinstance(parent, QWidget) else (mw if isinstance(mw, QWidget) else None)
    dlg = QDialog(eff_parent)
    dlg.setWindowTitle(i18n.tr("eng_title"))
    dlg.setMinimumWidth(520)
    dlg.setMaximumWidth(640)
    if i18n.is_rtl():
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app_theme.apply_dialog_theme(dlg)

    root = QVBoxLayout(dlg)
    root.setContentsMargins(18, 16, 18, 14)
    root.setSpacing(10)

    title_lbl = QLabel(i18n.tr("eng_title"), dlg)
    title_lbl.setObjectName("sqDlgTitle")
    sub_lbl = QLabel(i18n.tr("eng_sub"), dlg)
    sub_lbl.setObjectName("sqDlgSub")
    sub_lbl.setWordWrap(True)
    root.addWidget(title_lbl)
    root.addWidget(sub_lbl)

    scroll = app_theme.make_vscroll_area(dlg)
    body = QWidget(scroll)
    body_lay = QVBoxLayout(body)
    body_lay.setContentsMargins(2, 4, 8, 4)
    body_lay.setSpacing(12)

    pm = getattr(mw, "pm", None) if mw is not None else None
    col = getattr(mw, "col", None) if mw is not None else None

    # Card 1: Display & Graphics Rendering
    disp_card = QFrame(body)
    disp_card.setObjectName("sqCard")
    dc_lay = QVBoxLayout(disp_card)
    dc_lay.setContentsMargins(16, 14, 16, 14)
    dc_lay.setSpacing(10)
    dc_title = QLabel(i18n.tr("eng_sec_display"), disp_card)
    dc_title.setObjectName("sqSecTitle")
    dc_lay.addWidget(dc_title)

    dc_form = QFormLayout()
    dc_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
    dc_form.setHorizontalSpacing(14)
    dc_form.setVerticalSpacing(10)

    video_combo = app_theme.tune_combo(QComboBox(disp_card), min_chars=14)
    _video_opts = (
        ("d3d11", "eng_video_d3d"),
        ("auto", "eng_video_gl"),
        ("angle", "eng_video_angle"),
        ("vulkan", "eng_video_vulkan"),
        ("software", "eng_video_sw"),
    )
    for v_code, v_tr in _video_opts:
        video_combo.addItem(i18n.tr(v_tr), v_code)
    cur_vd = "d3d11"
    if pm is not None and hasattr(pm, "video_driver"):
        try:
            vd_obj = pm.video_driver()
            cur_vd = str(getattr(vd_obj, "value", vd_obj) or "d3d11").lower()
        except Exception:
            cur_vd = "d3d11"
    vd_i = video_combo.findData(cur_vd)
    video_combo.setCurrentIndex(vd_i if vd_i >= 0 else 0)
    dc_form.addRow(i18n.tr("eng_video_lbl"), video_combo)

    scale_combo = app_theme.tune_combo(QComboBox(disp_card), min_chars=10)
    _scales = (0.85, 0.90, 1.00, 1.10, 1.25, 1.50, 1.75, 2.00)
    cur_scale = 1.0
    if pm is not None and hasattr(pm, "uiScale"):
        try:
            cur_scale = float(pm.uiScale() or 1.0)
        except Exception:
            cur_scale = 1.0
    best_sc_i = 2
    best_sc_diff = 999.0
    for idx_s, sv in enumerate(_scales):
        scale_combo.addItem(f"{int(round(sv * 100))}%", sv)
        if abs(sv - cur_scale) < best_sc_diff:
            best_sc_diff = abs(sv - cur_scale)
            best_sc_i = idx_s
    scale_combo.setCurrentIndex(best_sc_i)
    dc_form.addRow(i18n.tr("eng_scale_lbl"), scale_combo)
    dc_lay.addLayout(dc_form)

    cur_rm = False
    if pm is not None and hasattr(pm, "reduce_motion"):
        try:
            cur_rm = bool(pm.reduce_motion())
        except Exception:
            cur_rm = False
    reduce_motion_cb = app_theme.make_wrap_checkbox(i18n.tr("eng_reduce_motion"), disp_card, checked=cur_rm)
    dc_lay.addWidget(reduce_motion_cb)

    reset_win_row = QHBoxLayout()
    reset_win_btn = QPushButton(app_theme.qt_text(i18n.tr("eng_reset_win")), disp_card)
    reset_win_btn.setObjectName("sqGhostBtn")
    reset_win_btn.setAutoDefault(False)

    def _on_reset_win_sizes() -> None:
        if pm is not None:
            for d_attr in ("meta", "profile"):
                d_obj = getattr(pm, d_attr, None)
                if isinstance(d_obj, dict):
                    for k in [kk for kk in list(d_obj.keys()) if "geom" in str(kk).lower() or "size" in str(kk).lower()]:
                        d_obj.pop(k, None)
            if hasattr(pm, "save"):
                try:
                    pm.save()
                except Exception:
                    pass
        app_theme.show_toast(i18n.tr("eng_reset_win_ok"), period=2400, kind="success", parent=dlg)

    qconnect(reset_win_btn.clicked, _on_reset_win_sizes)
    reset_win_row.addWidget(reset_win_btn)
    reset_win_row.addStretch(1)
    dc_lay.addLayout(reset_win_row)
    body_lay.addWidget(disp_card)

    # Read Anki collection Preferences protobuf cleanly
    col_prefs: Any = None
    if col is not None and hasattr(col, "get_preferences"):
        try:
            col_prefs = col.get_preferences()
        except Exception:
            col_prefs = None

    # Card 2: Scheduling & Focus Engine
    sched_card = QFrame(body)
    sched_card.setObjectName("sqCard")
    sc_lay = QVBoxLayout(sched_card)
    sc_lay.setContentsMargins(16, 14, 16, 14)
    sc_lay.setSpacing(10)
    sc_title = QLabel(i18n.tr("eng_sec_sched"), sched_card)
    sc_title.setObjectName("sqSecTitle")
    sc_lay.addWidget(sc_title)

    sc_form = QFormLayout()
    sc_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
    sc_form.setHorizontalSpacing(14)
    sc_form.setVerticalSpacing(10)

    sched_prefs = getattr(col_prefs, "scheduling", None) if col_prefs is not None else None
    rev_prefs = getattr(col_prefs, "reviewing", None) if col_prefs is not None else None

    rollover_spin = QSpinBox(sched_card)
    rollover_spin.setRange(0, 23)
    rollover_spin.setSuffix(i18n.tr("eng_rollover_sfx"))
    cur_rollover = int(getattr(sched_prefs, "rollover", 4)) if sched_prefs is not None else 4
    rollover_spin.setValue(max(0, min(23, cur_rollover)))
    sc_form.addRow(i18n.tr("eng_rollover_lbl"), rollover_spin)

    learnahead_spin = QSpinBox(sched_card)
    learnahead_spin.setRange(0, 120)
    learnahead_spin.setSuffix(i18n.tr("eng_min_sfx"))
    la_secs = int(getattr(sched_prefs, "learn_ahead_secs", 1200)) if sched_prefs is not None else 1200
    learnahead_spin.setValue(max(0, min(120, la_secs // 60)))
    sc_form.addRow(i18n.tr("eng_learnahead_lbl"), learnahead_spin)

    timebox_spin = QSpinBox(sched_card)
    timebox_spin.setRange(0, 120)
    timebox_spin.setSuffix(i18n.tr("eng_min_sfx"))
    tb_secs = int(getattr(rev_prefs, "time_limit_secs", 0)) if rev_prefs is not None else 0
    timebox_spin.setValue(max(0, min(120, tb_secs // 60)))
    sc_form.addRow(i18n.tr("eng_timebox_lbl"), timebox_spin)
    sc_lay.addLayout(sc_form)

    cur_ia = bool(getattr(rev_prefs, "interrupt_audio_when_answering", True)) if rev_prefs is not None else True
    interrupt_audio_cb = app_theme.make_wrap_checkbox(i18n.tr("eng_interrupt_audio"), sched_card, checked=cur_ia)
    sc_lay.addWidget(interrupt_audio_cb)
    body_lay.addWidget(sched_card)

    # Card 3: Local Automatic Backup Policy
    bk_card = QFrame(body)
    bk_card.setObjectName("sqCard")
    bk_lay = QVBoxLayout(bk_card)
    bk_lay.setContentsMargins(16, 14, 16, 14)
    bk_lay.setSpacing(10)
    bk_title = QLabel(i18n.tr("eng_sec_backup"), bk_card)
    bk_title.setObjectName("sqSecTitle")
    bk_lay.addWidget(bk_title)

    bk_form = QFormLayout()
    bk_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
    bk_form.setHorizontalSpacing(14)
    bk_form.setVerticalSpacing(10)

    bk_prefs = getattr(col_prefs, "backups", None) if col_prefs is not None else None
    bk_interval_spin = QSpinBox(bk_card)
    bk_interval_spin.setRange(5, 1440)
    bk_interval_spin.setSingleStep(5)
    bk_interval_spin.setSuffix(i18n.tr("eng_min_sfx"))
    bk_interval_spin.setValue(max(5, min(1440, int(getattr(bk_prefs, "minimum_interval_mins", 30) or 30))))
    bk_form.addRow(i18n.tr("eng_bk_interval_lbl"), bk_interval_spin)
    bk_lay.addLayout(bk_form)

    bk_counts_row = QHBoxLayout()
    bk_counts_row.setSpacing(10)
    bk_daily_spin = QSpinBox(bk_card)
    bk_daily_spin.setRange(0, 60)
    bk_daily_spin.setValue(max(0, min(60, int(getattr(bk_prefs, "daily", 8) if bk_prefs is not None else 8))))
    bk_weekly_spin = QSpinBox(bk_card)
    bk_weekly_spin.setRange(0, 52)
    bk_weekly_spin.setValue(max(0, min(52, int(getattr(bk_prefs, "weekly", 8) if bk_prefs is not None else 8))))
    bk_monthly_spin = QSpinBox(bk_card)
    bk_monthly_spin.setRange(0, 36)
    bk_monthly_spin.setValue(max(0, min(36, int(getattr(bk_prefs, "monthly", 8) if bk_prefs is not None else 8))))
    for lbl_k, sp_w in (
        ("eng_bk_daily_lbl", bk_daily_spin),
        ("eng_bk_weekly_lbl", bk_weekly_spin),
        ("eng_bk_monthly_lbl", bk_monthly_spin),
    ):
        bk_counts_row.addWidget(QLabel(i18n.tr(lbl_k), bk_card))
        bk_counts_row.addWidget(sp_w, 1)
    bk_lay.addLayout(bk_counts_row)
    body_lay.addWidget(bk_card)
    body_lay.addStretch(1)

    scroll.setWidget(body)
    root.addWidget(scroll, 1)

    restart_note_lbl = QLabel(i18n.tr("eng_restart_note"), dlg)
    restart_note_lbl.setObjectName("sqDlgSub")
    restart_note_lbl.setWordWrap(True)
    root.addWidget(restart_note_lbl)

    foot = QHBoxLayout()
    foot.setSpacing(8)
    foot.addStretch(1)
    cancel_btn = QPushButton(app_theme.qt_text(i18n.tr("common_cancel")), dlg)
    cancel_btn.setObjectName("sqGhostBtn")
    cancel_btn.setAutoDefault(False)
    qconnect(cancel_btn.clicked, dlg.reject)
    save_btn = QPushButton(app_theme.qt_text(i18n.tr("common_save")), dlg)
    save_btn.setObjectName("sqPrimaryBtn")
    save_btn.setDefault(True)
    foot.addWidget(cancel_btn)
    foot.addWidget(save_btn)
    root.addLayout(foot)

    def _on_save_engine() -> None:
        if pm is not None:
            try:
                from aqt.profiles import VideoDriver

                vd_str = str(video_combo.currentData() or "d3d11")
                vd_map = {str(v.value).lower(): v for v in VideoDriver}
                if vd_str in vd_map and hasattr(pm, "set_video_driver"):
                    pm.set_video_driver(vd_map[vd_str])
            except Exception:
                pass
            try:
                if hasattr(pm, "setUiScale"):
                    pm.setUiScale(float(scale_combo.currentData() or 1.0))
            except Exception:
                pass
            try:
                if hasattr(pm, "set_reduce_motion"):
                    pm.set_reduce_motion(bool(reduce_motion_cb.isChecked()))
            except Exception:
                pass
            try:
                if hasattr(pm, "save"):
                    pm.save()
            except Exception:
                pass
        if col is not None and col_prefs is not None and hasattr(col, "set_preferences"):
            try:
                col_prefs.scheduling.rollover = int(rollover_spin.value())
                col_prefs.scheduling.learn_ahead_secs = int(learnahead_spin.value()) * 60
                col_prefs.reviewing.time_limit_secs = int(timebox_spin.value()) * 60
                col_prefs.reviewing.interrupt_audio_when_answering = bool(interrupt_audio_cb.isChecked())
                col_prefs.backups.minimum_interval_mins = int(bk_interval_spin.value())
                col_prefs.backups.daily = int(bk_daily_spin.value())
                col_prefs.backups.weekly = int(bk_weekly_spin.value())
                col_prefs.backups.monthly = int(bk_monthly_spin.value())
                col.set_preferences(col_prefs)
            except Exception:
                pass
        dlg.accept()
        _toast(i18n.tr("eng_saved_toast"), period=2200, kind="success")

    qconnect(save_btn.clicked, _on_save_engine)
    app_theme._polish_input_controls(dlg, app_theme.is_night_mode())
    dlg.resize(560, 580)
    dlg._sq_engine_prefs = {  # type: ignore[attr-defined]
        "video_combo": video_combo,
        "scale_combo": scale_combo,
        "reduce_motion_cb": reduce_motion_cb,
        "reset_win_btn": reset_win_btn,
        "rollover_spin": rollover_spin,
        "learnahead_spin": learnahead_spin,
        "timebox_spin": timebox_spin,
        "interrupt_audio_cb": interrupt_audio_cb,
        "bk_interval_spin": bk_interval_spin,
        "bk_daily_spin": bk_daily_spin,
        "bk_weekly_spin": bk_weekly_spin,
        "bk_monthly_spin": bk_monthly_spin,
        "restart_note_lbl": restart_note_lbl,
        "save_btn": save_btn,
        "on_save": _on_save_engine,
    }
    return dlg


def _open_native_engine_prefs(parent: Any = None) -> None:
    """Open Antiempty Desk's unified themed Engine Advanced Settings dialog."""
    dlg = _build_engine_prefs_dialog(parent=parent or mw)
    app_theme.exec_once(dlg)


def _get_sync_account_status() -> tuple[bool, str]:
    """Return (is_logged_in, username) from mw.pm without touching network."""
    if mw is None:
        return False, ""
    pm = getattr(mw, "pm", None)
    if pm is None:
        return False, ""
    try:
        prof = getattr(pm, "profile", None)
        uname = str(prof.get("syncUser") or "").strip() if isinstance(prof, dict) else ""
        skey = str(prof.get("syncKey") or "").strip() if isinstance(prof, dict) else ""
        auth_obj = pm.sync_auth() if hasattr(pm, "sync_auth") else None
        has_auth = bool(skey) or (auth_obj is not None and bool(getattr(auth_obj, "hkey", "")))
        return has_auth, uname
    except Exception:
        return False, ""


def _logout_sync_account() -> bool:
    """Clear saved cloud sync auth locally while preserving all decks and study history."""
    if mw is None:
        return False
    pm = getattr(mw, "pm", None)
    if pm is None:
        return False
    try:
        if hasattr(pm, "clear_sync_auth"):
            pm.clear_sync_auth()
        prof = getattr(pm, "profile", None)
        if isinstance(prof, dict):
            prof.pop("syncKey", None)
            prof.pop("syncUser", None)
            prof.pop("currentSyncUrl", None)
        if hasattr(pm, "save"):
            pm.save()
        return True
    except Exception:
        return False


def _open_anki_register_page() -> None:
    """Open AnkiWeb official registration page in the user's browser."""
    try:
        if webbrowser.open(ANKIWEB_REGISTER_URL):
            return
    except Exception:
        pass
    try:
        QDesktopServices.openUrl(QUrl(ANKIWEB_REGISTER_URL))
    except Exception:
        pass


def _build_sync_login_dialog(parent: Any = None, on_logged_in: Any = None) -> QDialog:
    """Build unified Light/Dark AnkiWeb / custom-server login dialog with registration link."""
    dlg = QDialog(parent or mw)
    dlg.setWindowTitle(i18n.tr("sync_dlg_title"))
    dlg.setMinimumWidth(420)
    if i18n.is_rtl():
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app_theme.apply_dialog_theme(dlg)

    root = QVBoxLayout(dlg)
    root.setContentsMargins(16, 15, 16, 14)
    root.setSpacing(10)

    title_lbl = QLabel(i18n.tr("sync_dlg_title"), dlg)
    title_lbl.setObjectName("sqDlgTitle")
    sub_lbl = QLabel(i18n.tr("sync_dlg_sub"), dlg)
    sub_lbl.setObjectName("sqDlgSub")
    sub_lbl.setWordWrap(True)
    root.addWidget(title_lbl)
    root.addWidget(sub_lbl)

    card = QFrame(dlg)
    card.setObjectName("sqCard")
    form = QFormLayout(card)
    form.setContentsMargins(14, 12, 14, 12)
    form.setSpacing(8)
    user_edit = QLineEdit(card)
    user_edit.setPlaceholderText(i18n.tr("sync_user_ph"))
    pass_edit = QLineEdit(card)
    pass_edit.setEchoMode(QLineEdit.EchoMode.Password)
    pass_edit.setPlaceholderText(i18n.tr("sync_pass_ph"))
    form.addRow(i18n.tr("sync_user_lbl"), user_edit)
    form.addRow(i18n.tr("sync_pass_lbl"), pass_edit)
    root.addWidget(card)

    status_lbl = QLabel("", dlg)
    status_lbl.setObjectName("sqDlgSub")
    status_lbl.setWordWrap(True)
    status_lbl.setVisible(False)
    root.addWidget(status_lbl)

    btn_row = QHBoxLayout()
    btn_row.setSpacing(8)
    register_btn = QPushButton(i18n.tr("sync_reg_btn"), dlg)
    register_btn.setObjectName("sqGhostBtn")
    register_btn.setAutoDefault(False)
    register_btn.setDefault(False)
    cancel_btn = QPushButton(i18n.tr("common_cancel"), dlg)
    cancel_btn.setObjectName("sqGhostBtn")
    cancel_btn.setAutoDefault(False)
    cancel_btn.setDefault(False)
    login_btn = QPushButton(i18n.tr("set_sync_do_login"), dlg)
    login_btn.setObjectName("sqPrimaryBtn")
    login_btn.setAutoDefault(False)
    login_btn.setDefault(True)
    btn_row.addWidget(register_btn)
    btn_row.addStretch(1)
    btn_row.addWidget(cancel_btn)
    btn_row.addWidget(login_btn)
    root.addLayout(btn_row)

    login_state = {"closed": False}
    qconnect(dlg.finished, lambda _r=0: login_state.__setitem__("closed", True))

    def _finish_login_ok(uname: str, auth: Any) -> None:
        if login_state["closed"]:
            return
        pm = getattr(mw, "pm", None) if mw is not None else None
        if pm is not None:
            try:
                hkey = str(getattr(auth, "hkey", "") or "").strip()
                endpoint = str(getattr(auth, "endpoint", "") or "").strip()
                if hkey and hasattr(pm, "set_sync_key"):
                    pm.set_sync_key(hkey)
                if hasattr(pm, "set_sync_username"):
                    pm.set_sync_username(uname)
                if endpoint and hasattr(pm, "set_current_sync_url"):
                    pm.set_current_sync_url(endpoint)
                prof = getattr(pm, "profile", None)
                if isinstance(prof, dict):
                    if hkey:
                        prof["syncKey"] = hkey
                    prof["syncUser"] = uname
                    if endpoint:
                        prof["currentSyncUrl"] = endpoint
                if hasattr(pm, "save"):
                    pm.save()
            except Exception:
                pass
        try:
            login_btn.setEnabled(True)
            login_btn.setText(i18n.tr("sync_btn_login"))
        except RuntimeError:
            return
        if callable(on_logged_in):
            try:
                on_logged_in()
            except Exception:
                pass
        try:
            dlg.accept()
        except RuntimeError:
            pass
        app_theme.show_toast(i18n.tr("sync_ok_toast", u=uname), period=2400, kind="success", parent=parent or mw)

    def _finish_login_err(err_msg: str) -> None:
        if login_state["closed"]:
            return
        try:
            login_btn.setEnabled(True)
            login_btn.setText(i18n.tr("sync_btn_login"))
            status_lbl.setStyleSheet(f"color: {app_theme.status_color('err')}; font-size: 12px;")
            status_lbl.setText(err_msg)
            status_lbl.setVisible(True)
        except RuntimeError:
            return

    def _on_login() -> None:
        uname = user_edit.text().strip()
        pwd = pass_edit.text()
        if not uname or not pwd:
            status_lbl.setStyleSheet(f"color: {app_theme.status_color('warn')}; font-size: 12px;")
            status_lbl.setText(i18n.tr("sync_need_cred"))
            status_lbl.setVisible(True)
            (user_edit if not uname else pass_edit).setFocus()
            return
        col = getattr(mw, "col", None) if mw is not None else None
        if col is None or not hasattr(col, "sync_login"):
            _finish_login_err(i18n.tr("sync_no_col"))
            return
        pm = getattr(mw, "pm", None) if mw is not None else None
        endpoint = None
        if pm is not None and hasattr(pm, "sync_endpoint"):
            try:
                endpoint = pm.sync_endpoint()
            except Exception:
                endpoint = None
        login_btn.setEnabled(False)
        login_btn.setText(i18n.tr("sync_logging_in"))
        status_lbl.setStyleSheet(f"color: {app_theme.status_color('muted')}; font-size: 12px;")
        status_lbl.setText(i18n.tr("sync_checking"))
        status_lbl.setVisible(True)

        taskman = getattr(mw, "taskman", None) if mw is not None else None
        if taskman is not None and hasattr(taskman, "run_on_main"):
            def _worker() -> None:
                try:
                    auth = col.sync_login(uname, pwd, endpoint)
                    taskman.run_on_main(lambda a=auth: _finish_login_ok(uname, a))
                except Exception as exc:
                    msg = str(exc).strip() or i18n.tr("sync_fail_cred")
                    taskman.run_on_main(lambda m=msg: _finish_login_err(i18n.tr("sync_fail_prefix", msg=m)))

            threading.Thread(target=_worker, daemon=True).start()
        else:
            try:
                auth = col.sync_login(uname, pwd, endpoint)
                _finish_login_ok(uname, auth)
            except Exception as exc:
                msg = str(exc).strip() or i18n.tr("sync_fail_cred")
                _finish_login_err(i18n.tr("sync_fail_prefix", msg=msg))

    user_edit.returnPressed.connect(lambda: pass_edit.setFocus())
    pass_edit.returnPressed.connect(_on_login)
    qconnect(register_btn.clicked, _open_anki_register_page)
    qconnect(cancel_btn.clicked, dlg.reject)
    qconnect(login_btn.clicked, _on_login)
    dlg._sq_sync_login = {  # type: ignore[attr-defined]
        "user_edit": user_edit,
        "pass_edit": pass_edit,
        "status_lbl": status_lbl,
        "register_btn": register_btn,
        "login_btn": login_btn,
        "on_login": _on_login,
    }
    return dlg


def _sync_auto_sync_policy(enabled: bool) -> None:
    """Keep AnkiWeb account credentials intact while controlling auto-sync on open/close."""
    if mw is None:
        return
    pm = getattr(mw, "pm", None)
    if pm is None:
        return
    try:
        prof = getattr(pm, "profile", None)
        if isinstance(prof, dict):
            prof["autoSync"] = bool(enabled)
            prof["autoSyncMediaMinutes"] = 15 if enabled else 0
            if hasattr(pm, "save"):
                pm.save()
    except Exception:
        pass


def _sync_custom_sync_server(url: str) -> None:
    if mw is None:
        return
    pm = getattr(mw, "pm", None)
    if pm is not None and hasattr(pm, "set_custom_sync_url"):
        try:
            clean = str(url or "").strip()
            if clean:
                pm.set_custom_sync_url(clean)
            elif getattr(pm, "custom_sync_url", None) and pm.custom_sync_url():
                pm.set_custom_sync_url("")
        except Exception:
            pass


def _apply_theme_choice(choice: str) -> None:
    if mw is None:
        return
    try:
        from aqt.theme import Theme

        t_map = {
            "follow": Theme.FOLLOW_SYSTEM,
            "light": Theme.LIGHT,
            "dark": Theme.DARK,
        }
        target_t = t_map.get(str(choice or "follow").strip().lower(), Theme.FOLLOW_SYSTEM)
        pm = getattr(mw, "pm", None)
        if pm is not None and hasattr(pm, "theme") and pm.theme() == target_t:
            return
        if hasattr(mw, "set_theme"):
            with app_theme.fast_theme_switch():
                mw.set_theme(target_t)
        elif pm is not None and hasattr(pm, "set_theme"):
            pm.set_theme(target_t)
    except Exception:
        pass


def _open_backup_center(parent=None) -> None:
    if mw is None or getattr(mw, "col", None) is None:
        return
    if __package__:
        from .backup_dialog import BackupDialog
    else:
        from backup_dialog import BackupDialog
    _save_stats()
    app_theme.exec_once(BackupDialog(parent or mw, mw, get_cfg()))


def _open_local_backup_menu() -> None:
    menu = QMenu(mw)
    act_imp = QAction(app_theme.qt_text(i18n.tr("bak_import")), menu)
    qconnect(act_imp.triggered, lambda: mw.onImport() if mw and hasattr(mw, "onImport") else None)
    menu.addAction(act_imp)

    act_conv = QAction(app_theme.qt_text(i18n.tr("bak_converter")), menu)
    qconnect(act_conv.triggered, lambda: _open_deck_converter_dialog())
    menu.addAction(act_conv)

    act_exp = QAction(app_theme.qt_text(i18n.tr("bak_export")), menu)
    qconnect(act_exp.triggered, lambda: mw.onExport() if mw and hasattr(mw, "onExport") else None)
    menu.addAction(act_exp)

    act_bk = QAction(app_theme.qt_text(i18n.tr("snap_title")), menu)
    qconnect(act_bk.triggered, lambda: _open_backup_center())
    menu.addAction(act_bk)

    menu.addSeparator()
    act_dir = QAction(app_theme.qt_text(i18n.tr("bak_open_dir")), menu)
    qconnect(act_dir.triggered, _open_data_folder)
    menu.addAction(act_dir)
    app_theme.apply_popup_menu_theme(menu)
    menu.exec(QCursor.pos())


def _open_settings_dialog() -> None:
    global _settings_dlg
    if _settings_dlg is not None:
        try:
            if _settings_dlg.isVisible():
                _settings_dlg.raise_()
                _settings_dlg.activateWindow()
                return
            _settings_dlg.close()
        except Exception:
            pass
        _settings_dlg = None
    dlg, _, _ = _build_settings_dialog(parent=mw)
    _show_tool_window("_settings_dlg", dlg)


_RETENTION_CHOICES: tuple[tuple[float, str], ...] = (
    (0.85, "85% · 轻松省力（复习量少）"),
    (0.90, "90% · 平衡推荐（记忆与负担最佳）"),
    (0.93, "93% · 考前冲刺（更扎实，复习略多）"),
)


def _get_retention_choices() -> tuple[tuple[float, str], ...]:
    return (
        (0.85, i18n.tr("plan_ret_85")),
        (0.90, i18n.tr("plan_ret_90")),
        (0.93, i18n.tr("plan_ret_93")),
    )


_DEFAULT_DECK_NAMES = frozenset({
    "default", "系统默认", "系統預設", "默认", "預設",
    "standard", "par défaut", "по умолчанию", "デフォルト", "기본값", "predeterminado", "افتراضي",
})


def _describe_conf_sharing(col: Any, conf: dict[str, Any], target_did: int) -> str:
    try:
        used_dids = col.decks.decks_using_config(conf)
    except Exception:
        return i18n.tr("plan_share_default")

    seen_roots: list[str] = []
    seen_set: set[str] = set()
    for did in used_dids:
        d = col.decks.get(int(did))
        if not d or col.decks.is_filtered(int(did)):
            continue
        name = str(d.get("name", "")).strip()
        if not name or (name.lower() in _DEFAULT_DECK_NAMES and int(did) != int(target_did)):
            continue
        root_name = name.split("::", 1)[0]
        if root_name not in seen_set:
            seen_set.add(root_name)
            seen_roots.append(free_practice.short_deck_label(root_name))

    if len(seen_roots) <= 1:
        return i18n.tr("plan_share_only")
    preview = ", ".join(seen_roots[:3])
    if len(seen_roots) > 3:
        preview += " …"
    return i18n.tr("plan_share_multi", n=len(seen_roots), names=preview)


def _parse_step_delays(raw_text: str, fallback: list[float]) -> list[float]:
    """Parse space/comma-separated learning step minutes into positive floats."""
    vals: list[float] = []
    for tok in re.split(r"[\s,，;；]+", str(raw_text or "").strip()):
        if not tok:
            continue
        t = tok.lower()
        mult = 1.0
        if t.endswith("d"):
            mult = 1440.0
            t = t[:-1]
        elif t.endswith("h"):
            mult = 60.0
            t = t[:-1]
        elif t.endswith("m"):
            t = t[:-1]
        try:
            v = float(t) * mult
            if 0.1 <= v <= 43200.0:
                vals.append(round(v, 2))
        except Exception:
            continue
    return vals if vals else list(fallback)


def _format_step_delays(delays: Any) -> str:
    """Format Anki step delays array (minutes) into a clean readable string."""
    if not isinstance(delays, (list, tuple)):
        return "1 10"
    out: list[str] = []
    for x in delays:
        try:
            fv = float(x)
            if abs(fv - round(fv)) < 1e-6:
                out.append(str(int(round(fv))))
            else:
                out.append(f"{fv:.1f}".rstrip("0").rstrip("."))
        except Exception:
            continue
    return " ".join(out) or "1 10"


def _build_deck_adv_params_dialog(
    preset_name: str,
    params: dict[str, Any],
    parent: Any = None,
) -> tuple[QDialog, dict[str, Any]]:
    """Build cohesive Light/Dark Advanced Scheduling & FSRS Parameters sub-dialog."""
    eff_parent = parent if isinstance(parent, QWidget) else None
    dlg = QDialog(eff_parent)
    dlg.setWindowTitle(i18n.tr("plan_adv_title"))
    dlg.setMinimumWidth(460)
    dlg.setMaximumWidth(540)
    if i18n.is_rtl():
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app_theme.apply_dialog_theme(dlg)

    root = QVBoxLayout(dlg)
    root.setContentsMargins(18, 16, 18, 16)
    root.setSpacing(12)

    title_lbl = QLabel(i18n.tr("plan_adv_title"), dlg)
    title_lbl.setObjectName("sqDlgTitle")
    sub_lbl = QLabel(i18n.tr("plan_adv_sub", preset=preset_name), dlg)
    sub_lbl.setObjectName("sqDlgSub")
    sub_lbl.setWordWrap(True)
    root.addWidget(title_lbl)
    root.addWidget(sub_lbl)

    card = QFrame(dlg)
    card.setObjectName("sqCard")
    form = QFormLayout(card)
    form.setContentsMargins(14, 14, 14, 14)
    form.setSpacing(10)
    form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

    learn_edit = QLineEdit(card)
    learn_edit.setText(_format_step_delays(params.get("learn_delays", [1.0, 10.0])))
    learn_edit.setPlaceholderText(i18n.tr("plan_adv_steps_ph"))
    form.addRow(i18n.tr("plan_adv_learn_steps"), learn_edit)

    relearn_edit = QLineEdit(card)
    relearn_edit.setText(_format_step_delays(params.get("relearn_delays", [10.0])))
    relearn_edit.setPlaceholderText(i18n.tr("plan_adv_steps_ph"))
    form.addRow(i18n.tr("plan_adv_relearn_steps"), relearn_edit)

    max_ivl_spin = QSpinBox(card)
    max_ivl_spin.setRange(7, 36500)
    max_ivl_spin.setSingleStep(30)
    max_ivl_spin.setValue(max(7, min(36500, int(params.get("max_ivl", 36500) or 36500))))
    form.addRow(i18n.tr("plan_adv_max_ivl"), max_ivl_spin)

    leech_spin = QSpinBox(card)
    leech_spin.setRange(3, 99)
    leech_spin.setValue(max(3, min(99, int(params.get("leech_fails", 8) or 8))))
    form.addRow(i18n.tr("plan_adv_leech_fails"), leech_spin)

    order_combo = app_theme.tune_combo(QComboBox(card), min_chars=12)
    order_combo.addItem(i18n.tr("plan_adv_order_added"), 1)
    order_combo.addItem(i18n.tr("plan_adv_order_random"), 0)
    cur_ord = int(params.get("new_order", 1))
    order_combo.setCurrentIndex(1 if cur_ord == 0 else 0)
    form.addRow(i18n.tr("plan_adv_new_order"), order_combo)

    bury_new_cb = app_theme.make_wrap_checkbox(i18n.tr("plan_adv_bury_new"), card)
    bury_new_cb.setChecked(bool(params.get("bury_new", True)))
    bury_rev_cb = app_theme.make_wrap_checkbox(i18n.tr("plan_adv_bury_rev"), card)
    bury_rev_cb.setChecked(bool(params.get("bury_rev", True)))
    form.addRow("", bury_new_cb)
    form.addRow("", bury_rev_cb)
    root.addWidget(card)

    result_box: dict[str, Any] = {}
    btn_row = QHBoxLayout()
    btn_row.setSpacing(8)
    btn_row.addStretch(1)
    cancel_btn = QPushButton(app_theme.qt_text(i18n.tr("common_cancel")), dlg)
    cancel_btn.setObjectName("sqGhostBtn")
    ok_btn = QPushButton(app_theme.qt_text(i18n.tr("common_ok")), dlg)
    ok_btn.setObjectName("sqPrimaryBtn")
    ok_btn.setDefault(True)
    btn_row.addWidget(cancel_btn)
    btn_row.addWidget(ok_btn)
    root.addLayout(btn_row)

    def _on_ok() -> None:
        result_box.update(
            {
                "learn_delays": _parse_step_delays(learn_edit.text(), [1.0, 10.0]),
                "relearn_delays": _parse_step_delays(relearn_edit.text(), [10.0]),
                "max_ivl": int(max_ivl_spin.value()),
                "leech_fails": int(leech_spin.value()),
                "new_order": int(order_combo.currentData()),
                "bury_new": bool(bury_new_cb.isChecked()),
                "bury_rev": bool(bury_rev_cb.isChecked()),
            }
        )
        dlg.accept()

    qconnect(cancel_btn.clicked, dlg.reject)
    qconnect(ok_btn.clicked, _on_ok)
    app_theme._polish_input_controls(dlg, app_theme.is_night_mode())
    dlg._sq_adv_controls = {  # type: ignore[attr-defined]
        "learn_edit": learn_edit,
        "relearn_edit": relearn_edit,
        "max_ivl_spin": max_ivl_spin,
        "leech_spin": leech_spin,
        "order_combo": order_combo,
        "bury_new_cb": bury_new_cb,
        "bury_rev_cb": bury_rev_cb,
        "on_ok": _on_ok,
    }
    return dlg, result_box


def _build_deck_plan_dialog(
    deck_id: int,
    parent: Any = None,
    col_override: Any = None,
) -> QDialog | None:
    col = col_override if col_override is not None else (getattr(mw, "col", None) if mw is not None else None)
    if col is None:
        return None
    did = int(deck_id)
    deck = col.decks.get(did)
    if not deck or col.decks.is_filtered(did):
        return None

    all_confs = list(col.decks.all_config())
    if not all_confs:
        return None
    orig_conf_id = int(deck.get("conf", all_confs[0]["id"]))
    deck_title = free_practice.short_deck_label(str(deck.get("name", i18n.tr("plan_cur_deck"))))
    eff_parent = parent if isinstance(parent, QWidget) else None

    dlg = QDialog(eff_parent)
    dlg.setWindowTitle(f"{i18n.tr('plan_dlg_heading')} - Antiempty Desk")
    dlg.setMinimumWidth(510)
    dlg.setMaximumWidth(580)
    if i18n.is_rtl():
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app_theme.apply_dialog_theme(dlg)

    root = QVBoxLayout(dlg)
    root.setContentsMargins(18, 16, 18, 16)
    root.setSpacing(12)

    title_lbl = QLabel(i18n.tr("plan_dlg_heading"), dlg)
    title_lbl.setObjectName("sqDlgTitle")
    sub_lbl = QLabel("", dlg)
    sub_lbl.setObjectName("sqDlgSub")
    sub_lbl.setWordWrap(True)
    root.addWidget(title_lbl)
    root.addWidget(sub_lbl)

    # Card 1: Target Deck switcher + Preset selector + Dedicated preset button
    preset_card = QFrame(dlg)
    preset_card.setObjectName("sqCard")
    pc_layout = QVBoxLayout(preset_card)
    pc_layout.setContentsMargins(14, 12, 14, 12)
    pc_layout.setSpacing(9)
    pc_title = QLabel(i18n.tr("plan_preset_sec"), preset_card)
    pc_title.setObjectName("sqSecTitle")
    pc_layout.addWidget(pc_title)

    # Row 1: Current Deck selector so user always knows & can switch which deck they are tuning
    deck_row = QHBoxLayout()
    deck_row.setSpacing(8)
    deck_lbl = QLabel(i18n.tr("plan_deck_lbl"), preset_card)
    deck_lbl.setMinimumWidth(78)
    deck_combo = app_theme.tune_combo(QComboBox(preset_card), min_chars=14)
    regular_decks = free_practice.list_practice_decks(col)
    if not any(int(d["id"]) == did for d in regular_decks):
        regular_decks.insert(0, {"id": did, "name": str(deck.get("name", deck_title)), "count": 0})
    sel_deck_idx = 0
    for idx_d, d_info in enumerate(regular_decks):
        d_id_i = int(d_info["id"])
        d_short = free_practice.short_deck_label(str(d_info.get("name", "")))
        d_cnt = int(d_info.get("count", 0))
        d_disp = i18n.tr("fp_deck_cnt", name=d_short, n=d_cnt) if d_cnt > 0 else d_short
        deck_combo.addItem(d_disp, d_id_i)
        if d_id_i == did:
            sel_deck_idx = idx_d
    deck_combo.setCurrentIndex(sel_deck_idx)
    deck_row.addWidget(deck_lbl)
    deck_row.addWidget(deck_combo, 1)
    pc_layout.addLayout(deck_row)

    _DEFAULT_PRESET_NAMES = {
        "default", "系统默认", "系統預設", "默认", "預設", "standard",
        "par défaut", "по умолчанию", "デフォルト", "기본값", "predeterminado", "افتراضي",
    }
    preset_row = QHBoxLayout()
    preset_row.setSpacing(8)
    preset_lbl = QLabel(i18n.tr("plan_preset_lbl"), preset_card)
    preset_lbl.setMinimumWidth(78)
    preset_combo = app_theme.tune_combo(QComboBox(preset_card), min_chars=12)
    clone_preset_btn = QPushButton(app_theme.qt_text(i18n.tr("plan_clone_preset_btn")), preset_card)
    clone_preset_btn.setObjectName("sqSoftBtn")

    def _refresh_preset_combo(target_conf_id: int) -> None:
        nonlocal all_confs
        all_confs = list(col.decks.all_config())
        preset_combo.blockSignals(True)
        preset_combo.clear()
        c_idx = 0
        for idx, c in enumerate(all_confs):
            cid = int(c["id"])
            raw_cname = str(c.get("name", i18n.tr("plan_preset_fmt", id=cid)))
            disp_cname = (
                i18n.tr("plan_preset_default")
                if (cid == 1 and raw_cname.strip().lower() in _DEFAULT_PRESET_NAMES)
                else raw_cname
            )
            preset_combo.addItem(disp_cname, cid)
            if cid == int(target_conf_id):
                c_idx = idx
        preset_combo.setCurrentIndex(c_idx)
        preset_combo.blockSignals(False)

    _refresh_preset_combo(orig_conf_id)
    preset_row.addWidget(preset_lbl)
    preset_row.addWidget(preset_combo, 1)
    preset_row.addWidget(clone_preset_btn)
    pc_layout.addLayout(preset_row)
    root.addWidget(preset_card)

    # Card 2: Daily quota & FSRS retention
    quota_card = QFrame(dlg)
    quota_card.setObjectName("sqCard")
    qc_layout = QVBoxLayout(quota_card)
    qc_layout.setContentsMargins(14, 12, 14, 12)
    qc_layout.setSpacing(10)
    qc_title = QLabel(i18n.tr("plan_pace_sec"), quota_card)
    qc_title.setObjectName("sqSecTitle")
    qc_layout.addWidget(qc_title)

    active_plan_prof = proficiency.get_plan_profile(get_cfg())
    rec_new_plan = int(active_plan_prof["target_new_per_day"])
    rec_ret_plan = float(active_plan_prof["rec_retention"])
    plan_rec_row = QHBoxLayout()
    plan_rec_row.setSpacing(8)
    plan_rec_lbl = QLabel(
        i18n.tr(
            "plan_deck_rec_hint",
            sc=i18n.tr(f"plan_sc_{active_plan_prof['scenario']}"),
            new_n=rec_new_plan,
            ret=int(round(rec_ret_plan * 100)),
        ),
        quota_card,
    )
    plan_rec_lbl.setObjectName("sqPlanAlgoHint")
    plan_rec_lbl.setWordWrap(True)
    apply_plan_btn = QPushButton(app_theme.qt_text(i18n.tr("plan_deck_apply_btn")), quota_card)
    apply_plan_btn.setObjectName("sqSoftBtn")
    plan_rec_row.addWidget(plan_rec_lbl, 1)
    plan_rec_row.addWidget(apply_plan_btn)
    qc_layout.addLayout(plan_rec_row)

    new_row = QHBoxLayout()
    new_row.setSpacing(8)
    new_lbl = QLabel(i18n.tr("plan_new_limit"), quota_card)
    new_lbl.setMinimumWidth(96)
    new_row.addWidget(new_lbl)
    new_spin = QSpinBox(quota_card)
    new_spin.setRange(0, 200)
    new_spin.setSingleStep(5)
    new_spin.setSuffix(i18n.tr("plan_new_sfx"))
    new_spin.setFixedWidth(116)
    new_row.addWidget(new_spin)
    new_row.addStretch(1)
    chip_btns: dict[int, QPushButton] = {}
    for val in (0, 5, 10, 20, 30):
        chip = QPushButton(str(val), quota_card)
        chip.setObjectName("sqChipBtn")
        chip.setCheckable(True)
        qconnect(chip.clicked, lambda _chk=False, v=val: new_spin.setValue(v))
        new_row.addWidget(chip)
        chip_btns[val] = chip
    qc_layout.addLayout(new_row)

    def _sync_chips(val: int) -> None:
        for cv, cb in chip_btns.items():
            cb.blockSignals(True)
            cb.setChecked(cv == val)
            cb.blockSignals(False)

    qconnect(new_spin.valueChanged, _sync_chips)

    rev_row = QHBoxLayout()
    rev_row.setSpacing(8)
    rev_lbl = QLabel(i18n.tr("plan_rev_limit"), quota_card)
    rev_lbl.setMinimumWidth(96)
    rev_row.addWidget(rev_lbl)
    rev_spin = QSpinBox(quota_card)
    rev_spin.setRange(20, 999)
    rev_spin.setSingleStep(20)
    rev_spin.setSuffix(i18n.tr("plan_rev_sfx"))
    rev_spin.setFixedWidth(116)
    rev_row.addWidget(rev_spin)
    rev_hint = QLabel(i18n.tr("plan_rev_hint"), quota_card)
    rev_hint.setObjectName("sqDlgSub")
    rev_row.addWidget(rev_hint, 1)
    qc_layout.addLayout(rev_row)

    ret_row = QHBoxLayout()
    ret_row.setSpacing(8)
    ret_lbl = QLabel(i18n.tr("plan_ret_lbl"), quota_card)
    ret_lbl.setMinimumWidth(96)
    ret_row.addWidget(ret_lbl)
    ret_combo = app_theme.tune_combo(QComboBox(quota_card), min_chars=12)
    ret_row.addWidget(ret_combo, 1)
    qc_layout.addLayout(ret_row)

    # Deck language selector (Auto-detect or explicit override for multi-language APKG decks)
    lang_row = QHBoxLayout()
    lang_row.setSpacing(8)
    lang_lbl = QLabel(i18n.tr("plan_lang_lbl"), quota_card)
    lang_lbl.setMinimumWidth(96)
    lang_row.addWidget(lang_lbl)
    lang_combo = app_theme.tune_combo(QComboBox(quota_card), min_chars=12)
    lang_row.addWidget(lang_combo, 1)
    qc_layout.addLayout(lang_row)
    root.addWidget(quota_card)

    # Card 3: Weekly easy days (FSRS easyDaysPercentages)
    easy_card = QFrame(dlg)
    easy_card.setObjectName("sqCard")
    ec_layout = QVBoxLayout(easy_card)
    ec_layout.setContentsMargins(14, 12, 14, 12)
    ec_layout.setSpacing(8)
    ec_title = QLabel(i18n.tr("plan_easy_sec"), easy_card)
    ec_title.setObjectName("sqSecTitle")
    ec_title.setWordWrap(True)
    ec_layout.addWidget(ec_title)

    days_row = QHBoxLayout()
    days_row.setSpacing(6)
    day_btns: list[QPushButton] = []
    for dk in ("wk_mon", "wk_tue", "wk_wed", "wk_thu", "wk_fri", "wk_sat", "wk_sun"):
        dbtn = QPushButton(i18n.tr(dk), easy_card)
        dbtn.setObjectName("sqDayToggle")
        dbtn.setCheckable(True)
        days_row.addWidget(dbtn, 1)
        day_btns.append(dbtn)
    ec_layout.addLayout(days_row)
    root.addWidget(easy_card)

    state: dict[str, Any] = {
        "did": did,
        "deck": deck,
        "orig_conf_id": orig_conf_id,
        "top_did": did,
        "loaded_easy": [1.0] * 7,
        "pending_adv": None,
    }

    def _populate_lang_combo_for_deck(target_deck: dict[str, Any], target_did: int) -> None:
        top_deck_name = str(target_deck.get("name", "")).split("::", 1)[0]
        top_deck_obj = col.decks.by_name(top_deck_name) if top_deck_name else target_deck
        t_did = int(top_deck_obj["id"]) if top_deck_obj is not None else target_did
        state["top_did"] = t_did
        cur_overrides = dict(get_cfg().get("deck_lang_overrides") or {})
        cur_lang_ov = str(cur_overrides.get(str(t_did)) or "").strip().lower()
        if cur_lang_ov not in languages.SUPPORTED_LANGS:
            cur_lang_ov = ""
        auto_detected_lang = languages.detect_deck_language(col, t_did, deck_name=top_deck_name)
        lang_combo.blockSignals(True)
        lang_combo.clear()
        lang_combo.addItem(
            i18n.tr("plan_lang_auto", name=languages.get_lang_meta(auto_detected_lang)["name"]),
            "",
        )
        for lc_opt in languages.SUPPORTED_LANGS:
            lang_combo.addItem(languages.get_lang_meta(lc_opt)["name"], lc_opt)
        ov_idx = lang_combo.findData(cur_lang_ov)
        lang_combo.setCurrentIndex(ov_idx if ov_idx >= 0 else 0)
        lang_combo.blockSignals(False)

    def _populate_ret_combo(target_ret: float) -> None:
        ret_combo.clear()
        matched_idx = -1
        for i, (rv, rlabel) in enumerate(_get_retention_choices()):
            ret_combo.addItem(rlabel, rv)
            if abs(rv - target_ret) < 0.005:
                matched_idx = i
        if matched_idx < 0:
            ret_combo.addItem(i18n.tr("plan_ret_custom", p=round(target_ret * 100)), round(target_ret, 2))
            matched_idx = ret_combo.count() - 1
        ret_combo.setCurrentIndex(matched_idx)

    def _extract_adv_from_conf(conf: dict[str, Any]) -> dict[str, Any]:
        new_c = conf.get("new") or {}
        rev_c = conf.get("rev") or {}
        lap_c = conf.get("lapse") or {}
        return {
            "learn_delays": list(new_c.get("delays") or [1.0, 10.0]),
            "relearn_delays": list(lap_c.get("delays") or [10.0]),
            "max_ivl": int(rev_c.get("maxIvl", 36500) or 36500),
            "leech_fails": int(lap_c.get("leechFails", 8) or 8),
            "new_order": int(new_c.get("order", 1) if new_c.get("order") is not None else 1),
            "bury_new": bool(new_c.get("bury", True)),
            "bury_rev": bool(rev_c.get("bury", True)),
        }

    def _load_conf_into_ui(conf_id: int) -> None:
        conf = col.decks.get_config(int(conf_id)) or all_confs[0]
        new_val = int((conf.get("new") or {}).get("perDay", 20))
        rev_val = int((conf.get("rev") or {}).get("perDay", 200))
        ret_val = float(conf.get("desiredRetention", 0.90) or 0.90)
        raw_easy = list(conf.get("easyDaysPercentages") or [1.0] * 7)
        while len(raw_easy) < 7:
            raw_easy.append(1.0)
        state["loaded_easy"] = [float(x) for x in raw_easy[:7]]
        state["pending_adv"] = None

        new_spin.setValue(max(0, min(200, new_val)))
        _sync_chips(new_spin.value())
        rev_spin.setValue(max(20, min(999, rev_val)))
        _populate_ret_combo(ret_val)
        for i, dbtn in enumerate(day_btns):
            dbtn.setChecked(state["loaded_easy"][i] < 0.99)
        sub_lbl.setText(_describe_conf_sharing(col, conf, int(state["did"])))

    def _on_deck_switched(_idx: int) -> None:
        sel_did = deck_combo.currentData()
        if sel_did is None:
            return
        new_did = int(sel_did)
        new_deck = col.decks.get(new_did)
        if not new_deck or col.decks.is_filtered(new_did):
            return
        state["did"] = new_did
        state["deck"] = new_deck
        state["orig_conf_id"] = int(new_deck.get("conf", all_confs[0]["id"]))
        _refresh_preset_combo(int(state["orig_conf_id"]))
        _populate_lang_combo_for_deck(new_deck, new_did)
        _load_conf_into_ui(int(preset_combo.currentData()))

    def _on_clone_preset() -> None:
        cur_cid = int(preset_combo.currentData())
        cur_conf = col.decks.get_config(cur_cid)
        if cur_conf is None:
            return
        cur_short = free_practice.short_deck_label(str(state["deck"].get("name", i18n.tr("plan_cur_deck"))))
        new_name = f"{cur_short} · {i18n.tr('plan_clone_preset_btn')}"
        new_cid = 0
        try:
            if hasattr(col.decks, "add_config_returning_id"):
                new_cid = int(col.decks.add_config_returning_id(new_name, clone_from=cur_conf))
            elif hasattr(col.decks, "clone_config"):
                cloned = col.decks.clone_config(cur_cid)
                if isinstance(cloned, dict) and cloned.get("id"):
                    cloned["name"] = new_name
                    col.decks.update_config(cloned)
                    new_cid = int(cloned["id"])
        except Exception:
            new_cid = 0
        if new_cid <= 0:
            return
        _refresh_preset_combo(new_cid)
        _load_conf_into_ui(new_cid)
        app_theme.show_toast(i18n.tr("plan_cloned_toast", name=cur_short), period=2400, kind="success", parent=dlg)

    _populate_lang_combo_for_deck(deck, did)
    _load_conf_into_ui(int(preset_combo.currentData()))

    def _apply_personal_plan_rec() -> None:
        new_spin.setValue(max(0, min(200, rec_new_plan)))
        _sync_chips(new_spin.value())
        _populate_ret_combo(rec_ret_plan)

    qconnect(apply_plan_btn.clicked, _apply_personal_plan_rec)
    qconnect(deck_combo.currentIndexChanged, _on_deck_switched)
    qconnect(clone_preset_btn.clicked, _on_clone_preset)
    qconnect(
        preset_combo.currentIndexChanged,
        lambda _i: _load_conf_into_ui(int(preset_combo.currentData())) if preset_combo.currentData() is not None else None,
    )

    # Footer row (replaces broken native Anki Deck Options with unified themed Advanced Scheduling dialog)
    btn_row = QHBoxLayout()
    btn_row.setSpacing(8)
    adv_btn = QPushButton(app_theme.qt_text(i18n.tr("plan_adv_btn")), dlg)
    adv_btn.setObjectName("sqGhostBtn")
    cancel_btn = QPushButton(app_theme.qt_text(i18n.tr("common_cancel")), dlg)
    cancel_btn.setObjectName("sqGhostBtn")
    save_btn = QPushButton(app_theme.qt_text(i18n.tr("common_save")), dlg)
    save_btn.setObjectName("sqPrimaryBtn")
    save_btn.setDefault(True)
    btn_row.addWidget(adv_btn)
    btn_row.addStretch(1)
    btn_row.addWidget(cancel_btn)
    btn_row.addWidget(save_btn)
    root.addLayout(btn_row)

    def _open_adv_params() -> None:
        chosen_cid = int(preset_combo.currentData())
        conf = col.decks.get_config(chosen_cid) or all_confs[0]
        cur_params = dict(state["pending_adv"]) if isinstance(state["pending_adv"], dict) else _extract_adv_from_conf(conf)
        adv_dlg, res_box = _build_deck_adv_params_dialog(preset_combo.currentText(), cur_params, parent=dlg)
        if app_theme.exec_once(adv_dlg) == QDialog.DialogCode.Accepted and res_box:
            state["pending_adv"] = dict(res_box)
            app_theme.show_toast(i18n.tr("plan_adv_saved_toast"), period=2000, kind="info", parent=dlg)

    def _on_save() -> None:
        cur_did = int(state["did"])
        cur_orig_cid = int(state["orig_conf_id"])
        cur_top_did = int(state["top_did"])
        loaded_easy = list(state["loaded_easy"])
        chosen_cid = int(preset_combo.currentData())
        conf = col.decks.get_config(chosen_cid)
        if conf is None:
            dlg.reject()
            return
        conf.setdefault("new", {})["perDay"] = int(new_spin.value())
        conf.setdefault("rev", {})["perDay"] = int(rev_spin.value())
        conf["desiredRetention"] = round(float(ret_combo.currentData() or 0.90), 2)
        new_easy: list[float] = []
        for i, dbtn in enumerate(day_btns):
            if dbtn.isChecked():
                prev = loaded_easy[i] if i < len(loaded_easy) else 1.0
                new_easy.append(prev if prev < 0.99 else 0.5)
            else:
                new_easy.append(1.0)
        conf["easyDaysPercentages"] = new_easy

        adv_ov = state.get("pending_adv")
        if isinstance(adv_ov, dict):
            conf.setdefault("new", {})["delays"] = list(adv_ov.get("learn_delays") or [1.0, 10.0])
            conf.setdefault("new", {})["order"] = int(adv_ov.get("new_order", 1))
            conf.setdefault("new", {})["bury"] = bool(adv_ov.get("bury_new", True))
            conf.setdefault("rev", {})["maxIvl"] = int(adv_ov.get("max_ivl", 36500))
            conf.setdefault("rev", {})["bury"] = bool(adv_ov.get("bury_rev", True))
            conf.setdefault("lapse", {})["delays"] = list(adv_ov.get("relearn_delays") or [10.0])
            conf.setdefault("lapse", {})["leechFails"] = int(adv_ov.get("leech_fails", 8))

        col.decks.update_config(conf)

        if chosen_cid != cur_orig_cid:
            fresh_deck = col.decks.get(cur_did)
            if fresh_deck is not None:
                col.decks.set_config_id_for_deck_dict(fresh_deck, chosen_cid)
                col.decks.save(fresh_deck)
                prefix = str(fresh_deck.get("name", "")) + "::"
                for other in col.decks.all():
                    if str(other.get("name", "")).startswith(prefix) and int(other.get("conf", 0)) == cur_orig_cid:
                        col.decks.set_config_id_for_deck_dict(other, chosen_cid)
                        col.decks.save(other)

        fresh_deck = col.decks.get(cur_did)
        if fresh_deck is not None and (
            fresh_deck.get("newLimit") is not None or fresh_deck.get("reviewLimit") is not None
        ):
            fresh_deck["newLimit"] = None
            fresh_deck["reviewLimit"] = None
            col.decks.save(fresh_deck)

        chosen_lang_ov = str(lang_combo.currentData() or "").strip().lower()
        cfg_cur = get_cfg()
        ov_map = dict(cfg_cur.get("deck_lang_overrides") or {})
        if chosen_lang_ov in languages.SUPPORTED_LANGS:
            ov_map[str(cur_top_did)] = chosen_lang_ov
        else:
            ov_map.pop(str(cur_top_did), None)
        cfg_cur["deck_lang_overrides"] = ov_map
        save_cfg(cfg_cur)
        languages.invalidate_deck_lang_cache()

        dlg.accept()
        if col_override is None:
            _refresh_active_view()
        _toast(
            i18n.tr("plan_saved_toast", n=int(new_spin.value()), r=int(rev_spin.value())),
            period=2200,
            kind="success",
        )

    qconnect(adv_btn.clicked, _open_adv_params)
    qconnect(cancel_btn.clicked, dlg.reject)
    qconnect(save_btn.clicked, _on_save)

    app_theme._polish_input_controls(dlg, app_theme.is_night_mode())
    # Expose widgets cleanly for automated offline tests
    dlg._sq_controls = {  # type: ignore[attr-defined]
        "title_lbl": title_lbl,
        "deck_combo": deck_combo,
        "preset_combo": preset_combo,
        "clone_preset_btn": clone_preset_btn,
        "new_spin": new_spin,
        "rev_spin": rev_spin,
        "ret_combo": ret_combo,
        "day_btns": day_btns,
        "sub_lbl": sub_lbl,
        "plan_rec_lbl": plan_rec_lbl,
        "apply_plan_btn": apply_plan_btn,
        "adv_btn": adv_btn,
        "save_btn": save_btn,
        "on_save": _on_save,
        "on_clone_preset": _on_clone_preset,
        "state": state,
    }
    return dlg


def _open_deck_plan_dialog(deck_id: int | None = None, prefer_core: bool = False) -> None:
    col = getattr(mw, "col", None) if mw is not None else None
    if col is None:
        return
    did = 0
    if deck_id is not None and int(deck_id) > 0:
        did = int(deck_id)
    else:
        if prefer_core or getattr(mw, "state", None) == "deckBrowser":
            try:
                roles = deck_registry.resolve_roles(col, get_cfg())
                did = int(roles.get("core_did") or 0)
            except Exception:
                did = 0
        if did <= 0:
            cur = col.decks.current()
            if cur is not None:
                did = int(cur["id"])
    deck = col.decks.get(did) if did > 0 else None
    if deck is None or col.decks.is_filtered(did):
        # Gracefully fall back to the core deck or first regular deck instead of broken native dialog
        fallback_did = 0
        try:
            roles = deck_registry.resolve_roles(col, get_cfg())
            cdid = int(roles.get("core_did") or 0)
            if cdid > 0 and not col.decks.is_filtered(cdid):
                fallback_did = cdid
        except Exception:
            fallback_did = 0
        if fallback_did <= 0:
            for d in free_practice.list_practice_decks(col):
                fallback_did = int(d["id"])
                break
        if fallback_did <= 0:
            _toast(i18n.tr("plan_filtered_toast"), period=2200, kind="info")
            return
        if deck is not None and col.decks.is_filtered(did):
            _toast(i18n.tr("plan_filtered_toast"), period=2000, kind="info")
        did = fallback_did
    dlg = _build_deck_plan_dialog(did, parent=mw)
    if dlg is not None:
        app_theme.exec_once(dlg)


def _open_manual_enrich_dialog(
    parent: Any = None,
    initial_did: int = 0,
    default_localize: bool = False,
) -> None:
    if mw is None or getattr(mw, "col", None) is None:
        return
    dlg = enricher.build_manual_enrich_dialog(
        parent=parent or mw,
        mw_ref=mw,
        initial_did=int(initial_did or 0),
        on_done_cb=_refresh_active_view,
        default_localize=bool(default_localize),
    )
    dlg.exec()


def _resolve_card_playable_audio(
    card: Any,
    col: Any,
    fields: dict[str, Any],
    card_html: str = "",
    is_answer: bool = False,
) -> tuple[bool, str]:
    """Return (has_playable_card_av, first_valid_local_audio_file) cleanly avoiding silent dead tags."""
    media_dir = ""
    if col is not None:
        try:
            media_dir = col.media.dir() or ""
        except Exception:
            media_dir = ""

    # 1. Find the first verified valid local audio file referenced anywhere on the note
    local_af = ""
    cand_files = list(fields.get("audio_files") or ())
    if fields.get("audio_file") and fields["audio_file"] not in cand_files:
        cand_files.insert(0, fields["audio_file"])
    if media_dir:
        for raw_f in cand_files:
            bn = os.path.basename(str(raw_f or "").strip())
            if bn and tts_player.is_valid_local_audio(os.path.join(media_dir, bn)):
                local_af = bn
                break

    # 2. Check whether the rendered card side actually contains a playable AV tag (valid local file or working EN TTS)
    has_playable_av = False
    if card is not None:
        try:
            tags = list(card.answer_av_tags() if is_answer else card.question_av_tags())
        except Exception:
            tags = []
        if tags:
            for tag in tags:
                fname = getattr(tag, "filename", None)
                if fname:
                    bn = os.path.basename(str(fname).strip())
                    if bn in fields.get("example_files", ()) or (cand_files and bn not in cand_files):
                        continue
                    if bn and media_dir and tts_player.is_valid_local_audio(os.path.join(media_dir, bn)):
                        has_playable_av = True
                        if not local_af:
                            local_af = bn
                        break
                elif hasattr(tag, "field_text") and hasattr(tag, "lang"):
                    # Built-in {{tts ...}}: only trust EN TTS on Windows (non-EN SAPI voices are usually absent -> silence!)
                    t_lang = str(getattr(tag, "lang", "") or "").lower()
                    if t_lang.startswith("en") and '<div class="en"' in str(card_html or ""):
                        has_playable_av = True
                        break
            return has_playable_av, local_af

    # Fallback when card object is a simple mock lacking question_av_tags()
    if "[anki:play:" in str(card_html or ""):
        if not fields.get("example_files") and (not cand_files or bool(local_af)):
            has_playable_av = True
    return has_playable_av, local_af


def _strip_html_plain(raw: str) -> str:
    txt = re.sub(r"\[sound:[^\]]+\]", " ", str(raw or ""))
    txt = re.sub(r"<[^>]+>", " ", txt)
    return html.unescape(re.sub(r"\s+", " ", txt)).strip()


def _resolve_effective_gloss(
    note: Any,
    fields: dict[str, Any],
    study_lang: str | None = None,
) -> tuple[str, str, bool]:
    """Return (meaning, example_tr, is_localized) honoring non-destructive local gloss cache & study_lang."""
    raw_m = str(fields.get("meaning_cn") or "")
    raw_ex = str(fields.get("example_cn") or "")
    sl = i18n.normalize_lang(study_lang or i18n.get_study_lang())
    base_sl = i18n.ui_lang_to_base_lang(sl)
    plain_m = _strip_html_plain(raw_m)
    plain_ex = _strip_html_plain(raw_ex)
    word_k = str(fields.get("word") or fields.get("english") or "").strip()
    ex_en_k = str(fields.get("example_en") or "")
    nid = int(getattr(note, "id", 0) or 0) if note is not None else 0
    if nid > 0:
        sh = data_store.compute_gloss_hash(word_k, plain_m, ex_en_k)
        cached = data_store.get_cached_gloss(nid, sl, src_hash=sh, mw_ref=mw)
        if cached and (cached.get("meaning") or cached.get("example_tr")):
            return (
                str(cached.get("meaning") or plain_m),
                str(cached.get("example_tr") or plain_ex),
                True,
            )
    if base_sl == "en":
        men = _strip_html_plain(str(fields.get("meaning_en") or ""))
        if men and (not plain_m or not languages.text_matches_study_lang(plain_m, "en_US")):
            return men, plain_ex, True
    return raw_m, raw_ex, False


def _context_audio_guard(card: Any, tags: list) -> None:
    """Anki schedules playback before card_will_show. Keep the answer available on demand."""
    if not tags:
        return
    try:
        cfg = get_cfg()
        mode = free_practice.session_mode(card) or cfg.get("mode")
        smart = free_practice.is_smart_card(card)
        note=card.note()
        fields=deck_registry.extract_note_fields(note)
        if fields.get("kind") == "word" and fields.get("example_files"):
            tags[:] = [tag for tag in tags if getattr(tag, "filename", None) not in fields["example_files"]]
        if not smart and mode!="context":
            return
        word=str(fields.get("word") or "").strip()
        if fields["kind"]!="word" or len(word)>40 or not web_assets.context_prompt(fields.get("example_en") or "", word):
            return
        if smart:
            col=getattr(mw,"col",None)
            lang=languages.resolve_card_language(col,card=card,note=note,primary_text=word)
            av,local=_resolve_card_playable_audio(card,col,fields)
            mode=proficiency.practice_mode(word,card,lang,bool(av or local),mixed=free_practice.mixed_session(),
                                           cfg=dict(cfg,_introduce=not getattr(card,"odid",0),_context_available=True,_lighter=_round.lighter()))
        if mode=="context":
            # The host passes the cached list itself. Restore it immediately after autoplay.
            card._sq_deferred_audio=(tags,list(tags))
            tags.clear()
    except (AttributeError,KeyError,TypeError,ValueError,RuntimeError):
        return


def on_card_will_show(text: str, card: Any, kind: str) -> str:
    global _question_epoch, _live_question
    deferred = getattr(card,"_sq_deferred_audio",None)
    if kind=="reviewQuestion" and deferred:
        tags,saved = deferred
        if not tags:
            tags.extend(saved)
        del card._sq_deferred_audio
    redraw = (kind == "reviewQuestion" and _live_question is not None
              and _live_question[1] == int(card.id))
    if kind in ("reviewQuestion","reviewAnswer"):
        _live_question = None
    if kind not in ("reviewQuestion", "reviewAnswer", "previewQuestion", "previewAnswer"):
        return text

    try:
        note = card.note()
    except Exception:
        return text

    cfg = get_cfg()
    if kind.startswith("review") and free_practice.session_mode(card):
        cfg["mode"] = free_practice.session_mode(card)
    if kind == "reviewQuestion" and not redraw:
        _review_modes.clear()
        _spelling_help.clear()
        _round.problem=""
        _hist_recorded_cids.clear()
    fields = deck_registry.extract_note_fields(note)
    col = getattr(mw, "col", None) if mw is not None else None
    primary_text = str(fields.get("english") or fields.get("word") or "")
    lang = languages.resolve_card_language(col, card=card, note=note, primary_text=primary_text)
    is_ans = kind.endswith("Answer")
    has_playable_av, local_af = _resolve_card_playable_audio(card, col, fields, card_html=text, is_answer=is_ans)
    study_lang = i18n.get_study_lang()
    eff_meaning, eff_example_tr, is_loc = _resolve_effective_gloss(note, fields, study_lang=study_lang)
    loc_lang_lbl = i18n.get_lang_display_name(study_lang) if is_loc else ""

    if fields["kind"] == "phrase":
        english = str(fields.get("english") or "").strip()
        if english:
            try:
                phrase_auto = kind == "reviewQuestion" and bool(card.autoplay())
            except (AttributeError, TypeError, RuntimeError):
                phrase_auto = False
            return web_assets.inject_phrase_card_ui(
                autoplay=phrase_auto,
                card_html=text,
                english=english,
                line_text=deck_registry._spoken_line(fields.get("line_raw") or fields.get("line") or "", lang),
                is_answer=is_ans,
                mode=str(cfg.get("mode", "syllable")),
                lang=lang,
                local_audio_file=local_af,
                has_card_audio_override=has_playable_av,
                localized_meaning=eff_meaning if is_loc else "",
                localized_lang_label=loc_lang_lbl,
            )
        return text

    if fields["kind"] != "word":
        return text

    word = str(fields.get("word") or "").strip()
    if not word or len(word) > 40:
        return text

    _reset_stats_if_new_day()
    example_en = str(fields.get("example_en") or "").strip()
    has_context = bool(web_assets.context_prompt(example_en,word))
    if kind == "reviewQuestion":
        if free_practice.is_smart_card(card):
            chosen = proficiency.practice_mode(
                word, card, lang, bool(has_playable_av or local_af), mixed=free_practice.mixed_session(), cfg=dict(cfg,_introduce=not getattr(card,"odid",0),_context_available=has_context,_lighter=_round.lighter())
            )
            cfg = dict(cfg, _smart_active=True, mode=chosen)
        if cfg.get("mode")=="context" and not has_context:
            cfg=dict(cfg,mode="syllable",_context_fallback=True)
        if int(card.id) not in _hist_recorded_cids:
            _review_modes[int(card.id)] = str(cfg.get("mode", "syllable"))
        cfg["_guided_recall"] = bool(cfg.get("_smart_active") and cfg.get("mode") == "shadow"
                                     and not getattr(card, "odid", 0)
                                     and getattr(card, "type", None) == 0 and getattr(card, "reps", None) == 0)
    elif kind == "reviewAnswer" and int(card.id) in _review_modes:
        cfg = dict(cfg, mode=_review_modes[int(card.id)])
    syllables = syllabifier.syllabify(word, lang=lang)

    if kind.endswith("Question"):
        if kind == "reviewQuestion":
            _question_epoch += 1
            _live_question = (_question_epoch, int(card.id))
            cfg["_question_epoch"] = _question_epoch
            cfg["_retry_redraw"] = bool(redraw and (_round.problem or _spelling_help.get(int(card.id))))
            if not has_playable_av:
                try:
                    cfg["_auto_local_audio"] = bool(card.autoplay())
                except (AttributeError, TypeError, RuntimeError):
                    cfg["_auto_local_audio"] = False
            if not redraw:
                _last_card_result.pop(card.id, None)
        else:
            cfg["_question_epoch"] = 0
        phonetic_us = str(fields.get("phonetic_us") or "").strip()
        phonetic_uk = str(fields.get("phonetic_uk") or "").strip()
        meaning_cn = html.escape(eff_meaning) if is_loc else str(fields.get("meaning_cn") or "")
        return web_assets.inject_front_ui(
            card_html=text,
            word=word,
            phonetic_us=phonetic_us,
            phonetic_uk=phonetic_uk,
            meaning_cn_html=meaning_cn,
            example_en=example_en,
            syllables=syllables,
            cfg=cfg,
            stats=_session_stats,
            lang=lang,
            local_audio_file=local_af,
            has_card_audio_override=has_playable_av,
        )

    last_res = _last_card_result.get(card.id) if kind == "reviewAnswer" else None
    if last_res == "corrected":
        cfg = dict(cfg, _proposed_grade=_spelling_default(card))
    return web_assets.inject_back_ui(
        card_html=text,
        word=word,
        syllables=syllables,
        last_result=last_res,
        cfg=cfg,
        example_en=example_en,
        lang=lang,
        local_audio_file=local_af,
        has_card_audio_override=has_playable_av,
        localized_meaning=eff_meaning if is_loc else "",
        localized_example_tr=eff_example_tr if is_loc else "",
        localized_lang_label=loc_lang_lbl,
    )


def _mode_popup(pair: tuple[str, ...]) -> None:
    if mw is None or getattr(mw, "state", "") not in ("review", "deckBrowser"):
        return
    menu = QMenu(mw)
    actions = {menu.addAction(app_theme.qt_text(i18n.tr(f"mode_{k}_name"))): k for k in pair}
    app_theme.apply_popup_menu_theme(menu)
    try:
        chosen = actions.get(menu.exec(QCursor.pos()))
        if chosen:
            _set_mode(chosen)
    finally:
        menu.deleteLater()


def _session_file(kind: str) -> str:
    # Never fall back to the shared add-on directory.
    folder = mw.pm.profileFolder()
    if not folder:
        raise ValueError("No profile")
    directory = os.path.join(folder, "sequoia_data")
    os.makedirs(directory, exist_ok=True)
    return os.path.join(directory, "resume_" + kind + ".json")


def _read_session(kind: str) -> dict[str, Any]:
    try:
        with open(_session_file(kind), encoding="utf8") as file:
            state = json.load(file)
        return state if isinstance(state, dict) else {}
    except (OSError, ValueError, TypeError, AttributeError, RuntimeError):
        return {}


def _resume_daily(col: Any) -> int:
    state = _read_session("daily")
    did = state.get("deck")
    return did if type(did) is int and state.get("day") == col.sched.today else 0


def _remember_session(did: int) -> None:
    try:
        col = mw.col
        filtered = col.decks.is_filtered(did)
        kind = "extra" if filtered else "daily"
        path = _session_file(kind)
        state = {"deck": int(did), "day": int(col.sched.today)}
        if filtered:
            series = free_practice.series_snapshot(col, did)
            if series:
                state["series"] = series
            state.update(smart=free_practice.smart_for_deck(did), mixed=free_practice.mixed_session(),
                         mode=free_practice.saved_mode(did) or get_cfg().get("mode", "syllable"))
        with open(path + ".tmp", "w", encoding="utf8") as file:
            json.dump(state, file)
        os.replace(path + ".tmp", path)
    except (OSError, ValueError, TypeError, AttributeError, RuntimeError):
        pass


def _restore_extra(did: int) -> None:
    state = _read_session("extra")
    free_practice.clear_series()
    if state.get("deck") != did:
        return
    free_practice.restore_series(mw.col, did, state.get("series"))
    if state.get("smart") is True:
        free_practice.set_smart_deck(did, mixed=state.get("mixed") is True)
    elif state.get("mode") in _ALL_MODES:
        free_practice.set_smart_deck()
        free_practice.set_session_mode(did, state["mode"])


def _smart_start(daily_only: bool = False) -> None:
    col = getattr(mw, "col", None)
    if col is None or getattr(mw, "state", None) != "deckBrowser":
        return
    cfg = get_cfg()
    preferred = int(_picker_state.get("deck_id") or cfg.get("core_deck_id") or 0)
    try:
        target = free_practice.smart_daily_target(col, _resume_daily(col) or preferred)
    except Exception:
        _refresh_active_view()
        return
    if target:
        free_practice.set_smart_deck(target, regular=True)
        _start_deck_review(target)
        return
    if daily_only:
        _toast(i18n.tr("toast_all_done"), kind="success")
        return
    active = free_practice.get_active_temp_deck(col)
    if active:
        if active[1] != free_practice.FREE_DECK_NAME:
            _toast(i18n.tr("hero_resume_rem", rem=active[2]), kind="info")
            return
        _restore_extra(active[0])
        _start_deck_review(active[0])
        return
    if not preferred:
        decks = free_practice.list_practice_decks(col, cfg=cfg)
        preferred = int(decks[0]["id"]) if decks else 0
    did, count = free_practice.smart_extra(col, preferred, dict(cfg,_lighter=_round.lighter()))
    if not count:
        _toast(i18n.tr("fp_err_empty_filter"), kind="info")
        return
    free_practice.set_smart_deck(did, mixed=True)
    _start_deck_review(did)


def _show_group_page(did: int, page: int) -> None:
    if not did or getattr(mw, "state", "") != "deckBrowser" or not mw.col:
        return
    deck = mw.col.decks.get(did, default=False)
    if not deck or mw.col.decks.is_filtered(did):
        _toast(i18n.tr("toast_deck_no_cards"), kind="info")
        return
    groups, current, pages = free_practice.group_page(mw.col, did, page)
    markup = app_theme.render_group_page(did, groups, current, pages)
    _picker_state["deck_id"] = did
    # Replace just the tiles. Preserve focus, scroll, home statistics and the open drawer.
    web = getattr(getattr(mw, "deckBrowser", None), "web", None) or mw.web
    web.eval(f"""(() => {{
        const d=document.getElementById('sq-group-drawer'), content=document.getElementById('sq-page-content');
        if(!d || !content) return;
        const id="{did}", active=document.activeElement;
        const wasNav=content.contains(active);
        const navIndex=wasNav ? [...content.querySelectorAll('.sq-page-nav button')].indexOf(active) : -1;
        const continuous=d.querySelector("#sq-series");
        if(continuous) {{
            const enabled={json.dumps(pages>1 or len(groups)>1)};
            if(!enabled || d.dataset.deck!==id) continuous.checked=false;
            continuous.parentElement.hidden=!enabled;
        }}
        d.dataset.deck=id;
        d.dataset.loaded="1";
        d.querySelectorAll('[data-deck]').forEach(b=>{{
            const active=b.dataset.deck===id;
            b.classList.toggle('active',active);
            b.setAttribute('aria-pressed',String(active));
        }});
        content.innerHTML={json.dumps(markup)};
        if(wasNav) {{
            const btn=content.querySelectorAll('.sq-page-nav button')[navIndex];
            const target=btn && !btn.disabled ? btn : content.querySelector('.sq-page-number');
            target?.focus({{preventScroll:true}});
        }}
    }})()""")


def _start_configured_extra(did: int, *, mixed: bool = False) -> None:
    """Use the selected mode for a new queue. Resume and explicit guides have their own modes."""
    if get_cfg().get("smart_enabled", True):
        free_practice.set_smart_deck(did, mixed=mixed)
    else:
        free_practice.set_smart_deck()
    _start_deck_review(did)


def _start_deck_review(did: int) -> None:
    if mw is None or getattr(mw, "col", None) is None or not did:
        return
    mw.col.decks.select(did)
    _remember_session(did)
    if getattr(mw, "state", None) == "review":
        mw.reset()
    else:
        mw.moveToState("review")


def _cleanup_temp_decks() -> None:
    if mw is None or getattr(mw, "col", None) is None:
        return
    if not free_practice.confirm_close(mw, mw.col):
        return
    n = free_practice.cleanup_free_decks(mw.col, get_cfg())
    if getattr(mw, "state", None) == "deckBrowser" and getattr(mw, "deckBrowser", None) is not None:
        mw.deckBrowser.refresh()
    else:
        mw.moveToState("deckBrowser")
    if n > 0:
        _toast(i18n.tr("toast_temp_cleared"), period=2000, kind="success")
    else:
        _toast(i18n.tr("toast_no_temp"), period=1800, kind="info")


def _set_early_weight(weight: float) -> None:
    cfg = get_cfg()
    cfg["early_review_weight"] = float(weight)
    save_cfg(cfg)


def _open_free_picker(initial_deck_id: int | None = None, initial_tab: int = 0) -> None:
    if mw is None or getattr(mw, "col", None) is None:
        return
    dlg = free_practice.build_free_practice_dialog(
        parent=mw,
        col=mw.col,
        get_cfg_fn=get_cfg,
        set_mode_fn=lambda m: _set_mode(m, notify=False, refresh=False),
        on_start_did_cb=_start_deck_review,
        on_cleanup_cb=_refresh_active_view,
        initial_deck_id=initial_deck_id,
        set_weight_fn=_set_early_weight,
        initial_tab=initial_tab,
    )
    app_theme.exec_once(dlg)


def _open_self_test(initial_mode: str | None = None, exam_mode: bool = False) -> None:
    if mw is None or getattr(mw, "col", None) is None:
        return
    cfg = get_cfg()
    tag = (cfg.get("mistake_tag") or "拼写易错").strip()
    dlg = self_test.build_self_test_dialog(
        mw.col,
        parent=mw,
        initial_mode=initial_mode,
        exam_mode=exam_mode,
        mistake_tag=tag,
        on_changed_cb=_refresh_active_view,
        cfg=cfg,
    )
    app_theme.exec_once(dlg)


_TYPING_MODES = frozenset(("blind", "context", "syllable", "shadow"))


def _guard_typing_reveal(reviewer: Any) -> bool:
    if not _live_question or reviewer is None or reviewer is not getattr(mw, "reviewer", None):
        return False
    epoch, cid = _live_question
    if (getattr(mw, "state", None) != "review" or getattr(reviewer, "state", None) != "question"
            or getattr(getattr(reviewer, "card", None), "id", None) != cid
            or _review_modes.get(cid) not in _TYPING_MODES or cid in _last_card_result):
        return False
    reviewer.web.eval(f"window._sqAskReveal?.({epoch})")
    return True


def _spelling_default(card: Any) -> int | None:
    """Preselect only. The host still owns confirmation, overrides, undo and scheduling."""
    cid = getattr(card, "id", None)
    mode = _review_modes.get(cid)
    if mode not in _TYPING_MODES or not get_cfg().get("spelling_grade", True):
        return None
    status = _last_card_result.get(cid)
    if not status:
        return 1  # Revealed without finishing, including a blank answer.
    if mode == "shadow":
        return None
    help_count = _spelling_help.get(cid, 0)
    if status in ("pass", "mastered"):
        return 3
    if status == "corrected":
        return 1 if help_count >= 2 else 2
    return None


def _install_spelling_default() -> None:
    from aqt.reviewer import Reviewer
    original = getattr(Reviewer, "_defaultEase", None)
    if not original or getattr(original, "_sq_spelling", False):
        return

    def default_ease(reviewer):
        if reviewer is getattr(mw, "reviewer", None) and getattr(mw, "state", None) == "review":
            proposed = _spelling_default(getattr(reviewer, "card", None))
            if proposed is not None:
                return proposed
        return original(reviewer)

    default_ease._sq_spelling = True
    Reviewer._defaultEase = default_ease

    get_typed = getattr(Reviewer, "_getTypedAnswer", None)
    if get_typed:
        def guarded_typed(reviewer):
            if not _guard_typing_reveal(reviewer):
                return get_typed(reviewer)
        Reviewer._getTypedAnswer = guarded_typed


def on_reviewer_will_answer_card(
    ease_tuple: tuple[bool, Any],
    reviewer: Any,
    card: Any,
) -> tuple[bool, Any]:
    if mw is None or getattr(mw, "col", None) is None or card is None:
        return ease_tuple
    try:
        if free_practice.is_ahead_card(mw.col, card):
            orig_s = float(card.memory_state.stability) if card.memory_state is not None else 0.0
            _pending_ahead_snapshot[int(card.id)] = (int(card.ivl), orig_s)
    except Exception:
        pass
    return ease_tuple


_hist_recorded_cids: set[int] = set()


def _record_local_history_for_card(
    card: Any,
    fields: dict[str, Any],
    mode: str,
    outcome: str,
) -> None:
    try:
        word_v = str(fields.get("word") or fields.get("english") or "").strip()
        if not word_v:
            return
        note_obj = card.note() if card is not None else None
        eff_m_v, _, is_loc_v = _resolve_effective_gloss(note_obj, fields)
        meaning_v = eff_m_v if is_loc_v else str(fields.get("meaning_cn") or "").strip()
        col_cur = getattr(mw, "col", None) if mw is not None else None
        did_v = int(getattr(card, "odid", 0) or getattr(card, "did", 0) or 0) if card is not None else 0
        deck_nm = ""
        lang_v = "en"
        if col_cur is not None and did_v:
            try:
                d_obj = col_cur.decks.get(did_v)
                if d_obj:
                    raw_dn = str(d_obj.get("name") or "")
                    deck_nm = free_practice.short_deck_label(raw_dn)
                    lang_v = languages.detect_deck_language(col_cur, did_v, raw_dn)
            except Exception:
                pass
        data_store.record_study_history(
            word=word_v,
            meaning=meaning_v,
            mode=mode,
            outcome=outcome,
            lang=lang_v,
            deck=deck_nm,
            cid=int(getattr(card, "id", 0) or 0) if card is not None else 0,
            mw_ref=mw,
        )
    except Exception:
        pass


def on_reviewer_did_answer_card(reviewer: Any, card: Any, ease: int) -> None:
    if card is None:
        return
    cfg = get_cfg()
    _spelling_help.pop(int(card.id), None)
    mode = _review_modes.pop(int(card.id), cfg.get("mode", "syllable"))
    snap = _pending_ahead_snapshot.pop(int(card.id), None)
    eff_w = float(cfg.get("early_review_weight", 0.5)) if snap is not None else 1.0
    already_hist = int(card.id) in _hist_recorded_cids
    _hist_recorded_cids.discard(int(card.id))
    selected = getattr(getattr(getattr(mw, "col", None), "decks", None), "selected", None)
    did = int(selected()) if callable(selected) else int(getattr(card,"did",0) or 0)
    ease_out = {1: "again", 2: "hard", 3: "good", 4: "easy"}.get(int(ease), "good")
    try:
        note = card.note()
        fields = deck_registry.extract_note_fields(note)
        if fields["kind"] == "word" and fields.get("word") and mode in ("listen", "off"):
            word = str(fields["word"]).strip()
            _record_mode_progress(
                mode,
                word,
                passed_first_try=(ease in (3, 4)),
                is_corrected=(ease in (1, 2)),
            )
            reason = "listen" if mode=="listen" and ease in (1,2) else ""
            proficiency.record_study_event(word, mode=mode, ease=ease, card=card, weight=eff_w, error_kind=reason,
                                          lang=languages.resolve_card_language(mw.col, card=card, primary_text=word))
            if not already_hist:
                _record_local_history_for_card(card, fields, mode=mode, outcome=ease_out)
        elif fields["kind"] == "phrase" and fields.get("english"):
            proficiency.record_phrase_event(str(fields["english"]).strip(), ease=ease, weight=eff_w)
            if not already_hist:
                _record_local_history_for_card(card, fields, mode=mode, outcome=ease_out)
        elif not already_hist and (fields.get("word") or fields.get("english")):
            if (_round.problem or (mode in ("blind","syllable","context") and ease==1)) and fields.get("word"):
                proficiency.record_study_event(fields["word"], mode=mode, outcome="fail", card=card,
                                               weight=eff_w,error_kind=_round.problem,
                                               lang=languages.resolve_card_language(mw.col, card=card, primary_text=fields["word"]))
            _record_local_history_for_card(card, fields, mode=mode, outcome=ease_out)
    except Exception:
        pass

    _round.rate(did,mode,int(ease),already_hist,_last_card_result.pop(card.id,None),int(card.id))
    if snap is None or ease not in (2, 3, 4):
        return
    if mw is None or getattr(mw, "col", None) is None:
        return
    weight = float(cfg.get("early_review_weight", 0.5))
    try:
        free_practice.apply_early_review_weight(mw.col, int(card.id), snap[0], snap[1], weight)
    except Exception:
        pass


def _extract_quick_word_entry(
    col: Any,
    cid: int,
    deck_lang: str,
    gloss_map: dict[str, dict[str, str]],
    mistake_tag: str,
    *, card: Any = None, note: Any = None,
) -> dict[str, Any] | None:
    """Build a compact word summary dict for Finished Overview & Vocab Book."""
    try:
        if card is None:
            card = col.get_card(int(cid))
        if note is None:
            note = card.note()
    except Exception:
        return None
    fields = deck_registry.extract_note_fields(note)
    word = str(fields.get("word") or fields.get("english") or "").strip()
    if not word:
        return None
    phon = str(fields.get("phonetic") or fields.get("ipa") or "").strip()
    raw_gloss = str(fields.get("meaning") or fields.get("chinese") or "").strip()
    raw_ex = str(fields.get("example_en") or fields.get("example") or "").strip()
    gloss = raw_gloss
    if gloss_map:
        rec = gloss_map.get(str(note.id))
        if isinstance(rec, dict) and rec.get("meaning"):
            src_h = data_store.compute_gloss_hash(word, raw_gloss, raw_ex)
            if not rec.get("src_hash") or rec.get("src_hash") == src_h:
                gloss = str(rec["meaning"]).strip() or raw_gloss
    if len(gloss) > 80:
        gloss = gloss[:79].rstrip() + "…"

    c_type = int(getattr(card, "type", 0) or 0)
    ivl = int(getattr(card, "ivl", 0) or 0)
    lapses = int(getattr(card, "lapses", 0) or 0)
    tags = set(getattr(note, "tags", []) or [])
    if (mistake_tag and mistake_tag in tags) or lapses >= 3:
        st_key = "lapse"
    elif c_type == 0:
        st_key = "new"
    elif c_type == 2 and ivl >= 21:
        st_key = "mature"
    else:
        st_key = "learn"

    card_lang = languages.resolve_card_language(col, card=card, primary_text=word) or deck_lang
    return {
        "cid": int(cid),
        "nid": int(note.id),
        "word": word,
        "phon": phon,
        "gloss": gloss,
        "state": st_key,
        "lang": card_lang,
        "ivl": ivl,
        "lapses": lapses,
    }


def _collect_deck_quick_words(col: Any, did: int, cfg: dict[str, Any]) -> dict[str, Any]:
    """Collect Today Studied / Due Tomorrow / All Words lists for Finished Deck Overview."""
    empty = {
        "today": [],
        "tomorrow": [],
        "all": [],
        "today_count": 0,
        "tomorrow_count": 0,
        "all_count": 0,
    }
    if col is None or int(did or 0) <= 0:
        return empty
    deck = col.decks.get(int(did))
    if deck is None:
        return empty
    deck_name = str(deck.get("name") or "")
    if not deck_name:
        return empty

    escaped = languages.escape_anki_search_val(deck_name)
    try:
        today_cids = [int(x) for x in col.find_cards(f'deck:"{escaped}" rated:1')]
    except Exception:
        today_cids = []
    try:
        tomorrow_cids = [int(x) for x in col.find_cards(f'deck:"{escaped}" prop:due=1')]
    except Exception:
        tomorrow_cids = []
    try:
        child_ids = [int(did)] + [int(sub_id) for _, sub_id in col.decks.children(int(did))]
        placeholders = ",".join("?" for _ in child_ids)
        rows = col.db.all(
            f"""
            SELECT c.id
            FROM cards c
            WHERE c.did IN ({placeholders}) OR c.odid IN ({placeholders})
            ORDER BY c.nid ASC, c.ord ASC
            """,
            *child_ids,
            *child_ids,
        )
        all_cids = [int(r[0]) for r in rows]
    except Exception:
        all_cids = []

    deck_lang = languages.detect_deck_language(col, int(did), deck_name=deck_name)
    study_lang = i18n.get_study_lang()
    gloss_map = data_store.get_cached_gloss_map(study_lang, mw_ref=mw)
    mistake_tag = str(cfg.get("mistake_tag", "拼写易错") or "拼写易错").strip()

    entry_cache: dict[int, dict[str, Any] | None] = {}

    def _build_list(cids: list[int], cap: int) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        seen_nids: set[int] = set()
        for cid in cids:
            if len(out) >= cap:
                break
            if cid not in entry_cache:
                entry_cache[cid] = _extract_quick_word_entry(col, cid, deck_lang, gloss_map, mistake_tag)
            item = entry_cache[cid]
            if item is None:
                continue
            nid_i = int(item.get("nid") or 0)
            if nid_i and nid_i in seen_nids:
                continue
            if nid_i:
                seen_nids.add(nid_i)
            out.append(
                {
                    "cid": item["cid"],
                    "word": item["word"],
                    "phon": item["phon"],
                    "gloss": item["gloss"],
                    "state": item["state"],
                    "lang": item["lang"],
                }
            )
        return out

    return {
        "today": _build_list(today_cids, 150),
        "tomorrow": _build_list(tomorrow_cids, 150),
        "all": _build_list(all_cids, 240),
        "today_count": len(today_cids),
        "tomorrow_count": len(tomorrow_cids),
        "all_count": len(all_cids),
    }


def _render_finished_overview(overview: Any) -> None:
    """Render calm progress & 3-tab quick-word-browse card in place of Anki's bare congrats page."""
    col = getattr(mw, "col", None) if mw is not None else None
    cur = col.decks.current() if col is not None else None
    deck_name = cur["name"] if cur is not None else i18n.tr("plan_cur_deck")
    did = int(cur["id"]) if cur is not None else 0
    is_filtered = bool(col is not None and did and col.decks.is_filtered(did))

    cfg = get_cfg()
    studied = total = unstudied = 0
    ahead_count = 0
    ahead_days = 7
    quick_words: dict[str, Any] | None = None
    if col is not None and did and not is_filtered:
        studied, total, unstudied = free_practice.get_deck_progress(col, did)
        ahead_count, ahead_days = free_practice.ahead_preview(col, deck_name, (7, 30))
        quick_words = _collect_deck_quick_words(col, did, cfg)

    _, exam_date_str = deck_registry.get_goal_meta(cfg)
    hstats = heatmap.compute_study_stats(col, exam_date_str, cfg=cfg)
    _reset_stats_if_new_day()
    next_deck = free_practice.next_regular(col, did, cfg) if col and did and not is_filtered else None
    series = free_practice.series_next(col, did) if is_filtered else None
    series_info = free_practice.series_snapshot(col, did) if is_filtered else {}
    if series_info:
        source = col.decks.get(series_info["source"], default=False)
        if source:
            deck_name = source["name"]
    retries = free_practice.round_retries(col, _round, did) if col else {"all": []}
    short = []
    if col and not is_filtered and not free_practice.pending_count(col):
        short = free_practice.five_minute_cards(col, did)
    body = app_theme.render_finished_overview(
        series=(did, series[0]["anchor"], len(series[1])) if series else None,
        next_deck=(did, *next_deck) if next_deck else None,
        local_only="::" in deck_name,
        deck_name=deck_name,
        is_filtered=is_filtered,
        studied=studied,
        total=total,
        unstudied=unstudied,
        ahead_count=ahead_count,
        ahead_days=ahead_days,
        today_reviews=int(hstats.get("today_reviews", 0)),
        streak=int(hstats.get("streak", 0)),
        quick_words=quick_words,
        round_summary=_round.summary(did,i18n.tr),
        retry_count=len(retries["all"]),
        retry_groups={key:len(ids) for key,ids in retries.items() if key != "all" and len(ids)<len(retries["all"])},
        retry_deck=did,
        short_count=len(short),
    )
    overview.web.stdHtml(body, css=["css/overview.css"], context=overview)


def _inject_import_web_css(web: Any) -> None:
    if web is None or not hasattr(web, "eval"):
        return
    css_js = json.dumps(app_theme.get_import_web_raw_css())
    js = (
        "(function(){"
        "var id='sequoia-import-web-css';"
        "var el=document.getElementById(id);"
        "if(!el){el=document.createElement('style');el.id=id;document.head.appendChild(el);}"
        f"el.textContent={css_js};"
        "})();"
    )
    try:
        web.eval(js)
    except Exception:
        pass


def _on_after_import_finished(
    pre_max_nid: int | None = None,
    pre_nids: set[int] | None = None,
) -> None:
    """Clear stale language/model caches, bind newly imported deck roles, enrich missing fields, and refresh UI."""
    languages.invalidate_deck_lang_cache()
    proficiency.invalidate_field_map_cache()
    if mw is not None and getattr(mw, "col", None) is not None:
        try:
            deck_registry.ensure_role_ids_bound(mw.col, get_cfg, save_cfg)
        except Exception:
            pass
        if bool(get_cfg().get("auto_enrich_cards", True)):
            try:
                if pre_nids is not None:
                    enricher.enqueue_imported_notes_diff(
                        mw,
                        pre_nids,
                        on_done_cb=_refresh_active_view,
                    )
                elif pre_max_nid is not None:
                    enricher.enqueue_imported_notes_after_id(
                        mw,
                        int(pre_max_nid),
                        on_done_cb=_refresh_active_view,
                    )
            except Exception:
                pass
    _refresh_active_view()


def _on_native_add_cards_did_add_note(note: Any) -> None:
    """Automatically backfill missing translation/example/audio when a user manually adds a card."""
    if note is None or mw is None or getattr(mw, "col", None) is None:
        return
    if not bool(get_cfg().get("auto_enrich_cards", True)):
        return
    try:
        nid = int(getattr(note, "id", 0) or 0)
        if nid > 0:
            enricher.enqueue_note_for_enrichment(mw, nid, on_done_cb=_refresh_active_view)
    except Exception:
        pass


_orig_mw_on_import: Any = None
_orig_mw_handle_import: Any = None
_smart_import_hooked: bool = False
_action_import_hooked: bool = False


def _open_deck_converter_dialog(parent: Any = None, initial_path: str = "") -> QDialog | None:
    """Open the built-in universal deck format detector & converter dialog."""
    global _deck_converter_dlg
    eff_parent = parent if isinstance(parent, QWidget) else mw
    if _deck_converter_dlg is not None and not initial_path:
        try:
            if _deck_converter_dlg.isVisible():
                _deck_converter_dlg.raise_()
                _deck_converter_dlg.activateWindow()
                return _deck_converter_dlg
            _deck_converter_dlg.close()
        except Exception:
            pass
        _deck_converter_dlg = None

    dlg = deck_converter.build_deck_converter_dialog(
        parent=mw or eff_parent,
        mw_ref=mw,
        initial_path=str(initial_path or ""),
        on_imported_cb=lambda pre_nids: _on_after_import_finished(pre_nids=pre_nids),
    )
    _show_tool_window("_deck_converter_dlg", dlg)
    return dlg


_ORIG_QMESSAGEBOX_WARNING = getattr(QMessageBox, "warning", None)


def _show_smart_import_warning(parent: Any, title: str, message: str) -> None:
    """Show themed Antiempty Desk warning dialog; also honors unit-test mocks on QMessageBox.warning."""
    cur_warn = getattr(QMessageBox, "warning", None)
    if cur_warn is not _ORIG_QMESSAGEBOX_WARNING and callable(cur_warn):
        cur_warn(parent, title, message)
        return
    app_theme.show_message_dialog(parent, title, message, kind="warn")


def _handle_smart_import_path(file_path: str, parent: Any = None) -> bool:
    """Auto-detect deck format: pass .apkg/.colpkg directly to Anki, auto-convert external formats."""
    fp = str(file_path or "").strip()
    if not fp or not os.path.isfile(fp):
        return False
    eff_parent = parent if isinstance(parent, QWidget) else mw

    if deck_converter.is_native_anki_package(fp):
        if callable(_orig_mw_handle_import):
            _orig_mw_handle_import(fp)
            return True
        try:
            from aqt.import_export.importing import import_file

            if mw is not None:
                import_file(mw, fp)
                return True
        except Exception:
            pass
        return False

    res = deck_converter.parse_deck_file(fp)
    if res.error_key or not res.entries:
        err_key = res.error_key or "conv_err_no_entries"
        res.cleanup()
        try:
            _show_smart_import_warning(eff_parent, i18n.tr("smart_import_err_title"), i18n.tr(err_key))
        except Exception:
            pass
        return False

    col = getattr(mw, "col", None) if mw is not None else None
    if col is None:
        res.cleanup()
        return False

    pre_nids: set[int] | None = None
    try:
        pre_nids = {int(r[0]) for r in col.db.all("SELECT id FROM notes")}
    except Exception:
        pre_nids = None

    try:
        _did, added, _skipped = deck_converter.import_converted_entries_to_col(
            col,
            res.entries,
            res.deck_name,
            media_files=res.media_files,
        )
        fmt_lbl = res.format_label
        deck_label = res.deck_name
    except Exception:
        res.cleanup()
        try:
            _show_smart_import_warning(eff_parent, i18n.tr("smart_import_err_title"), i18n.tr("conv_err_no_entries"))
        except Exception:
            pass
        return False
    finally:
        res.cleanup()

    if added <= 0:
        try:
            _show_smart_import_warning(eff_parent, i18n.tr("smart_import_err_title"), i18n.tr("conv_err_no_entries"))
        except Exception:
            pass
        return False

    _toast(i18n.tr("conv_import_ok", fmt=fmt_lbl, n=added, deck=deck_label), period=3600, kind="success")
    _on_after_import_finished(pre_nids=pre_nids)
    return True


def _open_smart_import(parent: Any = None) -> None:
    """Open unified file picker supporting .apkg/.colpkg plus Excel/CSV/Word/PDF/Markdown/ZIP."""
    eff_parent = parent if isinstance(parent, QWidget) else mw
    fp, _ = QFileDialog.getOpenFileName(
        eff_parent,
        i18n.tr("smart_import_title"),
        "",
        i18n.tr("conv_file_filter"),
    )
    if fp:
        _handle_smart_import_path(fp, parent=eff_parent)


def _install_smart_import_hooks() -> None:
    """Route all Anki import triggers (File->Import, Ctrl+Shift+I, BottomBar, drag-drop) through smart import."""
    global _orig_mw_on_import, _orig_mw_handle_import, _smart_import_hooked, _action_import_hooked
    if mw is None:
        return
    if not _smart_import_hooked:
        _smart_import_hooked = True
        try:
            cur_on_imp = getattr(mw, "onImport", None)
            if callable(cur_on_imp) and cur_on_imp is not _open_smart_import:
                _orig_mw_on_import = cur_on_imp
            mw.onImport = _open_smart_import  # type: ignore[method-assign]
        except Exception:
            pass
        try:
            cur_handle = getattr(mw, "handleImport", None)
            if callable(cur_handle) and cur_handle is not _handle_smart_import_path:
                _orig_mw_handle_import = cur_handle
            mw.handleImport = _handle_smart_import_path  # type: ignore[method-assign]
        except Exception:
            pass

    if not _action_import_hooked:
        act_imp = getattr(getattr(mw, "form", None), "actionImport", None)
        if act_imp is not None:
            _action_import_hooked = True
            try:
                act_imp.triggered.disconnect()
            except Exception:
                pass
            try:
                qconnect(act_imp.triggered, lambda _chk=False: _open_smart_import())
            except Exception:
                pass


def _install_import_export_patches() -> None:
    """Modernize Anki's SvelteKit ImportDialog and native ExportDialog with Antiempty Desk theme & icon."""
    _install_smart_import_hooks()
    try:
        from aqt.import_export.import_dialog import ImportDialog

        if not getattr(ImportDialog, "_sq_patched_import", False):
            orig_setup = ImportDialog._setup_ui

            def _sq_setup_ui(self_imp: Any) -> None:
                orig_setup(self_imp)
                try:
                    night = app_theme.is_night_mode()
                    app_theme.apply_dialog_theme(self_imp)
                    scr = self_imp.screen() if hasattr(self_imp, "screen") else None
                    ag = scr.availableGeometry() if scr is not None else None
                    tw = min(700, int(ag.width()) - 80) if ag is not None else 700
                    th = min(600, int(ag.height()) - 90) if ag is not None else 600
                    if hasattr(self_imp, "resize"):
                        self_imp.resize(max(520, tw), max(460, th))
                    web = getattr(self_imp, "web", None)
                    if web is not None:
                        app_theme.tint_webview(web, night)
                        app_theme.inject_webview_user_css(
                            web,
                            "sequoia-import-web-css",
                            app_theme.get_import_web_raw_css(),
                        )
                        if not getattr(web, "_sq_imp_css_hooked", False) and hasattr(web, "loadFinished"):
                            web._sq_imp_css_hooked = True  # type: ignore[attr-defined]
                            web.loadFinished.connect(lambda _ok=True, w=web: _inject_import_web_css(w))
                        _inject_import_web_css(web)
                        app_theme.arm_window_first_paint_reveal(self_imp, web, timeout_ms=650)
                    if hasattr(self_imp, "finished") and not getattr(self_imp, "_sq_fin_hooked", False):
                        self_imp._sq_fin_hooked = True  # type: ignore[attr-defined]
                        pre_nids: set[int] | None = None
                        try:
                            cur_col = getattr(mw, "col", None) if mw is not None else None
                            if cur_col is not None:
                                pre_nids = {int(r[0]) for r in cur_col.db.all("SELECT id FROM notes")}
                        except Exception:
                            pre_nids = None
                        qconnect(
                            self_imp.finished,
                            lambda _r=0, p_set=pre_nids: _on_after_import_finished(pre_nids=p_set),
                        )
                except Exception:
                    pass

            ImportDialog._setup_ui = _sq_setup_ui  # type: ignore[method-assign]
            ImportDialog._sq_patched_import = True  # type: ignore[attr-defined]
    except Exception:
        pass

    try:
        from aqt.import_export.exporting import ExportDialog

        if not getattr(ExportDialog, "_sq_patched_export", False):
            orig_exp_init = ExportDialog.__init__

            def _sq_exp_init(self_exp: Any, *args: Any, **kwargs: Any) -> None:
                orig_exp_init(self_exp, *args, **kwargs)
                try:
                    app_theme.apply_dialog_theme(self_exp)
                except Exception:
                    pass

            ExportDialog.__init__ = _sq_exp_init  # type: ignore[method-assign]
            ExportDialog._sq_patched_export = True  # type: ignore[attr-defined]
    except Exception:
        pass


def _install_overview_finished_patch() -> None:
    try:
        from aqt.overview import Overview
    except Exception:
        return
    if getattr(Overview, "_sq_patched_finished", False):
        return
    orig_show_finished = Overview._show_finished_screen

    def _sq_show_finished(self_ov: Any) -> None:
        try:
            _render_finished_overview(self_ov)
        except Exception:
            orig_show_finished(self_ov)

    Overview._show_finished_screen = _sq_show_finished  # type: ignore[method-assign]
    Overview._sq_patched_finished = True  # type: ignore[attr-defined]


_home_content_armed: bool = False
_home_first_load_done: bool = False


def _defer_modal_from_bridge(fn: Any, context: Any = None) -> None:
    """Defer modal QDialog.exec() outside Chromium _onBridgeCmd IPC to prevent Windows 0x8001010d."""
    if (
        context is not None
        and QApplication.instance() is not None
        and os.environ.get("QT_QPA_PLATFORM", "").strip().lower() != "offscreen"
    ):
        try:
            QTimer.singleShot(0, fn)
            return
        except Exception:
            pass
    fn()


def on_webview_will_set_content(web_content: Any, context: Any) -> None:
    global _home_content_armed
    try:
        from aqt.deckbrowser import DeckBrowser, DeckBrowserBottomBar
        from aqt.overview import Overview, OverviewBottomBar
        from aqt.reviewer import ReviewerBottomBar
        from aqt.toolbar import Toolbar, TopToolbar
    except Exception:
        return

    if isinstance(context, DeckBrowser):
        _home_content_armed = True
        _reset_stats_if_new_day()
        cfg = get_cfg()
        web_content.head += app_theme.DECK_BROWSER_CSS
        rated_today = 0
        ahead_count = 0
        ahead_days = 3
        mistake_cnt = 0
        total_due = -1
        next_deck_label = ""
        active_temp = None
        picker_decks: list[dict[str, Any]] = []
        active_picker_did = 0
        picker_groups: list[dict[str, Any]] = []
        deck_meta: dict[int, dict[str, Any]] = {}
        deck_order: list[int] = []
        heat_html = ""
        is_empty_col = False
        if mw is not None and getattr(mw, "col", None) is not None:
            try:
                is_empty_col = int(mw.col.card_count()) == 0
                if not is_empty_col:
                    free_practice.cleanup_empty_temp_decks(mw.col, cfg)
                    roles = deck_registry.resolve_roles(mw.col, cfg)
                    total_due, _, next_name, _ = free_practice.find_next_due_deck(mw.col, strict=True)
                    next_deck_label = free_practice.short_deck_label(next_name)
                    active_temp = free_practice.get_active_temp_deck(mw.col)
                    rated_today = len(mw.col.find_cards("rated:1"))
                    ahead_count, ahead_days = free_practice.ahead_preview(mw.col)
                    tag = (cfg.get("mistake_tag") or "拼写易错").strip()
                    if tag:
                        mistake_cnt = len(mw.col.find_cards(free_practice.mistake_query(tag)))
                    all_prog = free_practice.get_all_decks_progress(mw.col)
                    raw_decks = free_practice.list_practice_decks(mw.col, progress_map=all_prog, cfg=cfg)
                    deck_lang_map: dict[int, str] = {}
                    for d in raw_decks:
                        did_i = int(d["id"])
                        d_lang = str(d.get("lang") or languages.detect_deck_language(mw.col, did_i, str(d["name"])))
                        deck_lang_map[did_i] = d_lang
                        short_lbl = free_practice.short_deck_label(d["name"])
                        if d_lang != "en":
                            short_lbl = f"[{languages.get_lang_meta(d_lang)['short']}] {short_lbl}"
                        picker_decks.append(
                            {
                                "id": did_i,
                                "name": d["name"],
                                "short_name": short_lbl,
                                "count": int(d["count"]),
                                "lang": d_lang,
                            }
                        )
                    valid_ids = {d["id"] for d in picker_decks}
                    chosen_did = int(_picker_state.get("deck_id") or 0)
                    if chosen_did not in valid_ids:
                        core_did_r = int(roles.get("core_did") or 0)
                        chosen_did = core_did_r if core_did_r in valid_ids else (picker_decks[0]["id"] if picker_decks else 0)
                    active_picker_did = chosen_did
                    _picker_state["deck_id"] = chosen_did
                    regular_top_for_sort: list[dict[str, Any]] = []
                    trailing_top_dids: list[int] = []
                    for td in mw.col.decks.all():
                        td_id = int(td["id"])
                        td_name = str(td.get("name", ""))
                        if "::" in td_name:
                            continue
                        if td_name.strip().lower() in _DEFAULT_DECK_NAMES or mw.col.decks.is_filtered(td_id):
                            trailing_top_dids.append(td_id)
                            continue
                        studied_d, total_d, _ = all_prog.get(td_id, (0, 0, 0))
                        d_conf = mw.col.decks.config_dict_for_deck_id(td_id)
                        new_limit = int((d_conf.get("new") or {}).get("perDay", 20))
                        d_lang = deck_lang_map.get(td_id) or languages.detect_deck_language(mw.col, td_id, td_name)
                        regular_top_for_sort.append({"id": td_id, "name": td_name, "lang": d_lang})
                        deck_meta[td_id] = {
                            "studied": int(studied_d),
                            "total": int(total_d),
                            "paused": bool(new_limit == 0 and studied_d == 0),
                            "lang": d_lang,
                            "lang_short": languages.get_lang_meta(d_lang)["short"],
                        }
                    deck_order = [int(d["id"]) for d in deck_registry.sort_decks(regular_top_for_sort, cfg)] + trailing_top_dids
                    has_non_en = any(m.get("lang", "en") != "en" for m in deck_meta.values())
                    if has_non_en:
                        for m in deck_meta.values():
                            m["show_lang"] = True
                    checkup_nudge: dict[str, Any] | None = None
                    tomorrow_due = 0
                    _, exam_date_str = deck_registry.get_goal_meta(cfg)
                    if cfg.get("show_home_heatmap", True):
                        hstats = heatmap.compute_study_stats(
                            mw.col, exam_date_str, cfg=cfg, roles_override=roles, progress_map=all_prog
                        )
                        tomorrow_due = int(hstats.get("tomorrow_due", 0))
                        checkup_nudge = self_test.compute_checkup_nudge(mw.col, tag or "拼写易错", cfg=cfg)
                        learner_profile = proficiency.compute_learner_profile(
                            mw.col, hstats=hstats, checkup_nudge=checkup_nudge, cfg=cfg
                        )
                        heat_html = heatmap.render_heatmap_card(
                            hstats,
                            _session_stats,
                            checkup_nudge=checkup_nudge,
                            total_due=total_due,
                            mistake_cnt=mistake_cnt,
                            ahead_count=ahead_count,
                            learner_profile=learner_profile,
                            recent_history=data_store.load_study_history(limit=15, mw_ref=mw),
                            cfg=cfg,
                        )
                    else:
                        checkup_nudge = self_test.compute_checkup_nudge(mw.col, tag or "拼写易错", cfg=cfg)
                else:
                    checkup_nudge = None
                    tomorrow_due = 0
            except Exception:
                checkup_nudge = None
                tomorrow_due = 0
        else:
            checkup_nudge = None
            tomorrow_due = 0
        drawer_open = bool(_picker_state.pop("open", False))
        weight_pct = int(round(float(cfg.get("early_review_weight", 0.5)) * 100))
        hero_html = app_theme.render_hero_home_panel(
            cfg=cfg,
            total_due=total_due,
            next_deck_label=next_deck_label,
            active_temp=active_temp,
            mistake_cnt=mistake_cnt,
            rated_today=rated_today,
            ahead_count=ahead_count,
            ahead_days=ahead_days,
            weight_pct=weight_pct,
            picker_decks=picker_decks,
            active_picker_did=active_picker_did,
            picker_groups=picker_groups,
            drawer_open=drawer_open,
            mode_stats=_get_mode_progress_summary(),
            checkup_nudge=checkup_nudge,
            tomorrow_due=tomorrow_due,
            is_empty_col=is_empty_col,
            available_update=_pending_update_info,
            user_name=_get_user_display_name(cfg),
        )
        if is_empty_col or heat_html:
            web_content.head += '<style id="sq-hide-empty-studied">#studiedToday{display:none!important;}</style>'
        if i18n.is_rtl():
            web_content.head += '<script>document.documentElement.setAttribute("dir","rtl");</script>'
        _temp_names = free_practice.temporary_names(mw.col)
        enhanced_raw_body = app_theme.enhance_deck_browser_html(
            web_content.body or "",
            _temp_names,
            deck_meta,
            is_empty_col=is_empty_col,
            deck_order=deck_order,
        )
        hide_temp_js = app_theme.render_deck_enhancements_script(
            _temp_names,
            deck_meta,
            is_empty_col=is_empty_col,
        )
        paint_ack_js = ""
        if mw is not None and getattr(mw, "_sq_reveal_armed", False):
            paint_ack_js = (
                '<script>(function(){'
                'var done=false;'
                'var fire=function(){if(done)return;done=true;'
                'requestAnimationFrame(function(){requestAnimationFrame(function(){'
                'if(typeof pycmd==="function")pycmd("sequoia:_first_paint");'
                '});});};'
                'if(document.fonts&&document.fonts.ready){document.fonts.ready.then(fire,fire);}'
                'else{fire();}'
                '})();</script>'
            )
        body = hero_html + enhanced_raw_body
        if heat_html:
            body = body + heat_html
        body = body + hide_temp_js + paint_ack_js
        web_content.body = body
    elif isinstance(context, (Toolbar, TopToolbar)):
        web_content.head += app_theme.TOOLBAR_CSS
    elif isinstance(context, DeckBrowserBottomBar):
        web_content.head += app_theme.DECK_BOTTOM_CSS
        conv_btn = (
            f'<button type="button" onclick="pycmd(\'sequoia:open_converter\')">'
            f'{html.escape(i18n.tr("btn_deck_converter"))}</button>'
        )
        raw_bot = (web_content.body or "").replace("牌组", "词库").replace("牌組", "詞庫")
        web_content.body = app_theme.wrap_bottom_bar_html(
            raw_bot,
            i18n.tr("bottom_manage_decks"),
            extra_btn_html=conv_btn,
        )
    elif isinstance(context, OverviewBottomBar):
        web_content.head += app_theme.DECK_BOTTOM_CSS
        # Replace raw unstyled Anki Overview bottom buttons (Options / Custom Study / Description)
        # with cohesive Antiempty Desk actions so users never hit ugly or broken native modals.
        ov_bot_inner = (
            f'<button type="button" onclick="pycmd(\'sequoia:deck_plan\')">{html.escape(i18n.tr("ov_bot_plan"))}</button>'
            f'<button type="button" onclick="pycmd(\'sequoia:open_free_picker\')">{html.escape(i18n.tr("ov_bot_practice"))}</button>'
            f'<button type="button" onclick="pycmd(\'sequoia:open_enrich_current\')">{html.escape(i18n.tr("ov_bot_enrich"))}</button>'
        )
        ov_bot_html = f'<table id="outer"><tr><td align="center">{ov_bot_inner}</td></tr></table>'
        web_content.body = app_theme.wrap_bottom_bar_html(ov_bot_html, i18n.tr("bottom_deck_options"))
    elif isinstance(context, Overview):
        web_content.head += app_theme.OVERVIEW_CSS
        if 'id="sq-finished-card"' not in (web_content.body or ""):
            is_filtered = False
            if mw is not None and getattr(mw, "col", None) is not None:
                try:
                    cur = mw.col.decks.current()
                    if cur is not None:
                        is_filtered = bool(mw.col.decks.is_filtered(cur["id"]))
                except Exception:
                    pass
            web_content.body = (web_content.body or "") + app_theme.render_overview_actions(is_filtered)
    elif isinstance(context, ReviewerBottomBar):
        shortcut = getattr(getattr(mw, "pm", None), "spacebar_rates_card", None)
        web_content.head += app_theme.BOTTOM_BAR_CSS + app_theme.review_bar_script(bool(shortcut and shortcut()))
    else:
        try:
            from aqt.editor import Editor
            from aqt.stats import DeckStats, NewDeckStats

            if isinstance(context, Editor):
                web_content.head += app_theme.EDITOR_CSS
            elif isinstance(context, (NewDeckStats, DeckStats)):
                web_content.head += app_theme.STATS_WEB_CSS
        except Exception:
            pass


def on_js_message(handled: tuple[bool, Any], message: str, context: Any) -> tuple[bool, Any]:
    if not isinstance(message, str) or not message.startswith("sequoia:"):
        return handled

    if message.startswith("sequoia:play_media:"):
        fname = os.path.basename(urllib.parse.unquote(message[len("sequoia:play_media:") :]).strip())
        if mw is not None and getattr(mw, "col", None) is not None:
            full_p = ""
            try:
                mdir = mw.col.media.dir()
                if fname and mdir:
                    full_p = os.path.join(mdir, fname)
            except Exception:
                full_p = ""
            fb_word = ""
            fb_lang = "en"
            try:
                rev_card = getattr(getattr(mw, "reviewer", None), "card", None)
                if rev_card is not None:
                    f_cur = deck_registry.extract_note_fields(rev_card.note())
                    fb_word = str(f_cur.get("word") or f_cur.get("english") or "").strip()
                    fb_lang = languages.resolve_card_language(mw.col, card=rev_card, primary_text=fb_word)
            except Exception:
                pass
            tts_player.play_local_or_tts(mw, file_path=full_p, fallback_text=fb_word, lang=fb_lang)
        return (True, None)

    if message.startswith("sequoia:speak_sentence:"):
        encoded = message[len("sequoia:speak_sentence:") :]
        lang = "en"
        if len(encoded) > 3 and encoded[2] == ":" and encoded[:2] in languages.SUPPORTED_LANGS:
            lang = encoded[:2]
            encoded = encoded[3:]
        tts_player.speak_sentence_async(mw, urllib.parse.unquote(encoded), lang=lang)
        return (True, None)

    if message.startswith("sequoia:speak_word:"):
        encoded = message[len("sequoia:speak_word:") :]
        lang = "en"
        if len(encoded) > 3 and encoded[2] == ":" and encoded[:2] in languages.SUPPORTED_LANGS:
            lang = encoded[:2]
            encoded = encoded[3:]
        word_txt = urllib.parse.unquote(encoded).strip()
        if word_txt:
            tts_player.speak_sentence_async(mw, word_txt, lang=lang)
        return (True, None)

    if message.startswith("sequoia:word_detail:"):
        raw_cid = message[len("sequoia:word_detail:") :].strip()
        if raw_cid.isdigit() and mw is not None and getattr(mw, "col", None) is not None:
            cid_val = int(raw_cid)

            def _show_word_detail(c_id: int = cid_val) -> None:
                if mw is None or getattr(mw, "col", None) is None:
                    return
                try:
                    card_obj = mw.col.get_card(c_id)
                    m_tag = str(get_cfg().get("mistake_tag", "拼写易错") or "拼写易错")
                    wd = browser_ui.build_word_detail_dialog(
                        mw.col,
                        card=card_obj,
                        parent=mw,
                        mistake_tag=m_tag,
                        on_changed_cb=_refresh_active_view,
                    )
                    if wd is not None:
                        app_theme.exec_once(wd)
                except Exception:
                    pass

            _defer_modal_from_bridge(_show_word_detail, context)
        return (True, None)

    parts = message.split(":")
    cmd = parts[1] if len(parts) > 1 else ""
    if cmd == "question":
        global _mistake_epoch
        reviewer = getattr(mw, "reviewer", None)
        live = getattr(reviewer, "card", None)
        if (len(parts) < 4 or _live_question is None or str(_live_question[0]) != parts[2]
                or getattr(live, "id", None) != _live_question[1]
                or getattr(reviewer, "state", None) != "question"
                or getattr(mw, "state", None) != "review"):
            return (True, None)
        cmd = parts[3]
        if cmd == "effort":
            cid = int(live.id)
            if (len(parts) == 5 and parts[4] in ("1", "2") and cid not in _hist_recorded_cids
                    and _review_modes.get(cid) in ("syllable", "blind", "context")):
                _spelling_help[cid] = min(2, _spelling_help.get(cid, 0) + int(parts[4]))
            return (True, None)
        if cmd == "reveal":
            if _review_modes.get(live.id) in _TYPING_MODES and live.id not in _last_card_result:
                reviewer._showAnswer()
            return (True, None)
        if cmd not in {"ans", "mark_mistake", "result", "replay"}:
            return (True, None)
        if cmd == "mark_mistake":
            if _mistake_epoch == _live_question[0] or _round.problem or int(live.id) in _hist_recorded_cids:
                return (True, None)
            _mistake_epoch = _live_question[0]
        parts = ["sequoia", *parts[3:]]

    starts_extra = cmd in {"short_review", "series_start", "series_next", "retry_round", "start_group", "free_today", "free_random", "free_current", "rebrush_current",
                           "review_ahead", "review_ahead_current", "review_ahead_smart"}
    starts_extra |= cmd == "guide" and len(parts) >= 3 and parts[2] in {
        "phrase_listen", "mistakes_blind", "ahead_listen", "today_listen"}
    if starts_extra and getattr(mw, "col", None) is not None and free_practice.pending_count(mw.col):
        _toast(i18n.tr("practice_pending"), kind="info", period=3200)
        return (True, None)

    if cmd == "_first_paint":
        if mw is not None:
            ack_fn = getattr(mw, "_sq_first_paint_ack", None)
            if callable(ack_fn):
                try:
                    ack_fn()
                except Exception:
                    pass
        return (True, None)

    if cmd == "replay":
        if mw is not None and getattr(mw, "reviewer", None) is not None:
            rev = mw.reviewer
            rev_card = getattr(rev, "card", None)
            col_cur = getattr(mw, "col", None)
            if rev_card is not None and col_cur is not None:
                try:
                    f_cur = deck_registry.extract_note_fields(rev_card.note())
                    is_ans_side = getattr(rev, "state", "") == "answer"
                    has_av, local_af = _resolve_card_playable_audio(rev_card, col_cur, f_cur, is_answer=is_ans_side)
                    if has_av:
                        rev.replayAudio()
                    else:
                        mdir = col_cur.media.dir() or ""
                        fp = os.path.join(mdir, local_af) if (local_af and mdir) else ""
                        fb_w = str(f_cur.get("word") or f_cur.get("english") or "").strip()
                        fb_l = languages.resolve_card_language(col_cur, card=rev_card, primary_text=fb_w)
                        tts_player.play_local_or_tts(mw, file_path=fp, fallback_text=fb_w, lang=fb_l)
                    return (True, None)
                except Exception:
                    pass
            rev.replayAudio()
        return (True, None)

    if cmd == "ans":
        if (
            mw is not None
            and getattr(mw, "reviewer", None) is not None
            and getattr(mw.reviewer, "state", None) == "question"
        ):
            if not _guard_typing_reveal(mw.reviewer):
                mw.reviewer._showAnswer()
        return (True, None)

    if cmd == "retry_home":
        if getattr(mw, "state", None) == "deckBrowser":
            QTimer.singleShot(0, mw.deckBrowser.refresh)
        return (True, None)

    if cmd == "choose_smart":
        if getattr(mw, "state", None) == "deckBrowser":
            _set_mode("smart")
        return (True, None)

    if cmd == "family" and len(parts) == 3:
        pair = {"group_spell": ("syllable", "blind"), "group_read": ("off", "listen")}.get(parts[2])
        if pair and mw is not None:
            _defer_modal_from_bridge(lambda: _mode_popup(pair), context)
        return (True, None)

    if cmd == "smart_daily":
        _defer_modal_from_bridge(lambda: _smart_start(True), context)
        return (True, None)

    if cmd == "smart_here":
        reviewer = getattr(mw, "reviewer", None)
        card = getattr(reviewer, "card", None)
        if (getattr(mw, "state", None) == "review" and card is not None
                and reviewer.state == "question" and not free_practice.is_smart_card(card)):
            free_practice.set_smart_deck(int(card.did), regular=not mw.col.decks.is_filtered(card.did))
            if getattr(card, "odid", 0):
                _remember_session(card.did)
            _refresh_active_view()
        return (True, None)

    if cmd == "set_mode" and len(parts) >= 3:
        _set_mode(parts[2], notify=False)
        return (True, None)

    if cmd == "toggle_hint":
        _toggle_bool_setting("show_meaning_hint")
        return (True, None)

    if cmd == "toggle_sound":
        _toggle_bool_setting("sound_effects")
        return (True, None)

    if cmd == "open_mistakes":
        _defer_modal_from_bridge(_open_mistake_book, context)
        return (True, None)

    if cmd == "open_stats":
        _defer_modal_from_bridge(_show_overview_stats_dialog, context)
        return (True, None)

    if cmd == "open_history":
        _defer_modal_from_bridge(lambda: _show_overview_stats_dialog(initial_tab=2), context)
        return (True, None)

    if cmd == "open_settings":
        _defer_modal_from_bridge(_open_settings_dialog, context)
        return (True, None)

    if cmd == "import_apkg":
        if mw is not None and hasattr(mw, "onImport"):
            _defer_modal_from_bridge(mw.onImport, context)
        return (True, None)

    if cmd == "open_converter":
        _defer_modal_from_bridge(_open_deck_converter_dialog, context)
        return (True, None)

    if cmd == "open_update":
        _defer_modal_from_bridge(_open_update_dialog, context)
        return (True, None)

    if cmd == "open_data_dir":
        _open_data_folder()
        return (True, None)

    if cmd == "open_quiz":
        mode_arg = parts[2] if len(parts) >= 3 else None
        _defer_modal_from_bridge(lambda m=mode_arg: _open_self_test(m, exam_mode=False), context)
        return (True, None)

    if cmd == "open_exam":
        mode_arg = parts[2] if len(parts) >= 3 else None
        _defer_modal_from_bridge(lambda m=mode_arg: _open_self_test(m, exam_mode=True), context)
        return (True, None)

    if cmd == "guide" and len(parts) >= 3 and mw is not None and getattr(mw, "col", None) is not None:
        g_action = parts[2]
        tag = (get_cfg().get("mistake_tag") or "拼写易错").strip()
        if g_action == "main_syllable":
            _set_mode("syllable", notify=False, refresh=False)
            total_due, next_did, _, _ = free_practice.find_next_due_deck(mw.col)
            if total_due > 0 and next_did:
                _start_deck_review(next_did)
            else:
                _refresh_active_view()
                _toast(i18n.tr("toast_main_done"), period=1800, kind="success")
        elif g_action == "phrase_listen":
            roles = deck_registry.resolve_roles(mw.col, get_cfg())
            phr_did = int(roles.get("phrase_did") or 0)
            phr_name = str(roles.get("phrase_name") or "")
            if phr_did > 0 and phr_name:
                did_p, cnt_p = free_practice.start_random_practice(mw.col, phr_name, "all", count=20, reschedule=False)
                if cnt_p > 0:
                    _set_mode("listen", notify=False, refresh=False)
                    _start_deck_review(did_p)
                else:
                    _set_mode("listen", notify=False, refresh=False)
                    _start_deck_review(phr_did)
            else:
                _refresh_active_view()
                _toast(i18n.tr("toast_no_phrase"), period=2200, kind="warn")
        elif g_action == "mistakes_blind":
            did_m, cnt_m = free_practice.start_mistake_drill(mw.col, tag)
            if cnt_m > 0:
                _set_mode("blind", notify=False, refresh=False)
                _start_deck_review(did_m)
            else:
                _refresh_active_view()
                _toast(i18n.tr("err_empty_toast"), period=2200, kind="success")
        elif g_action == "ahead_listen":
            for d in (3, 7, 30):
                did_a, cnt_a = free_practice.start_review_ahead(mw.col, None, ahead_days=d, count=20)
                if cnt_a > 0:
                    _set_mode("listen", notify=False, refresh=False)
                    _start_deck_review(did_a)
                    return (True, None)
            _refresh_active_view()
            _toast(i18n.tr("toast_no_ahead_30"), period=2000, kind="info")
        elif g_action == "today_listen":
            did_t, cnt_t = free_practice.start_random_practice(mw.col, None, "today", count=20, reschedule=False)
            if cnt_t > 0:
                _set_mode("listen", notify=False, refresh=False)
                _start_deck_review(did_t)
            else:
                _refresh_active_view()
                _toast(i18n.tr("toast_no_today_words"), period=2000, kind="info")
        return (True, None)

    if cmd == "deck_plan":
        arg = parts[2] if len(parts) >= 3 else ""
        if arg == "core":
            _defer_modal_from_bridge(lambda: _open_deck_plan_dialog(None, prefer_core=True), context)
        elif arg.isdigit():
            _defer_modal_from_bridge(lambda d=int(arg): _open_deck_plan_dialog(d), context)
        else:
            _defer_modal_from_bridge(lambda: _open_deck_plan_dialog(None), context)
        return (True, None)

    if cmd == "open_enrich_current":
        cur_did_enr = 0
        if mw is not None and getattr(mw, "col", None) is not None:
            try:
                cur_d = mw.col.decks.current()
                if cur_d is not None and not mw.col.decks.is_filtered(int(cur_d["id"])):
                    cur_did_enr = int(cur_d["id"])
            except Exception:
                cur_did_enr = 0
        _defer_modal_from_bridge(lambda d=cur_did_enr: _open_manual_enrich_dialog(initial_did=d), context)
        return (True, None)

    if cmd == "quick_add":
        _defer_modal_from_bridge(
            lambda: quick_add.open_quick_add_dialog(on_saved_cb=_refresh_active_view, cfg=get_cfg()),
            context,
        )
        return (True, None)

    if cmd == "open_free_picker":
        initial_did = (_picker_state.get("deck_id") or None) if getattr(mw, "state", "") == "deckBrowser" else None
        initial_tab = 0
        if len(parts) >= 3:
            if parts[2] == "ahead":
                initial_tab = 2
            elif parts[2] == "random":
                initial_tab = 1
        if mw is not None and getattr(mw, "state", None) == "overview" and getattr(mw, "col", None) is not None:
            try:
                cur = mw.col.decks.current()
                if cur is not None:
                    initial_did = int(cur["id"])
            except Exception:
                pass
        _defer_modal_from_bridge(
            lambda did=initial_did, tab=initial_tab: _open_free_picker(initial_deck_id=did, initial_tab=tab),
            context,
        )
        return (True, None)

    if cmd == "go_home":
        if mw is not None:
            mw.moveToState("deckBrowser")
            if getattr(mw, "deckBrowser", None) is not None:
                mw.deckBrowser.refresh()
        return (True, None)

    if cmd == "continue_daily" and len(parts) == 4:
        origin = getattr(mw, "col", None)
        token = parts[2:]
        def resume_due():
            if not origin or mw.col is not origin or mw.state != "overview":
                return
            current = origin.decks.selected()
            cfg = get_cfg()
            target = free_practice.next_regular(origin, current, cfg)
            if not target or token != [str(current), str(target[0])]:
                mw.overview.refresh()
                return
            if cfg.get("smart_enabled", True):
                free_practice.set_smart_deck(target[0], regular=True)
            _start_deck_review(target[0])
        _defer_modal_from_bridge(resume_due, context)
        return (True, None)

    if cmd == "start_today_study" and get_cfg().get("smart_enabled", True):
        _defer_modal_from_bridge(_smart_start, context)
        return (True, None)

    if cmd == "start_today_study":
        if mw is not None and getattr(mw, "col", None) is not None:
            total_due, next_did, _, _ = free_practice.find_next_due_deck(mw.col)
            if total_due > 0 and next_did:
                _start_deck_review(next_did)
            else:
                _toast(i18n.tr("toast_all_done"), period=2000, kind="success")
        return (True, None)

    if cmd == "resume_temp":
        if mw is not None and getattr(mw, "col", None) is not None:
            active = free_practice.get_active_temp_deck(mw.col)
            if active is not None:
                _restore_extra(active[0])
                _start_deck_review(active[0])
            else:
                _toast(i18n.tr("toast_no_unfinished"), period=1800, kind="info")
                if getattr(mw, "state", None) == "deckBrowser" and getattr(mw, "deckBrowser", None) is not None:
                    mw.deckBrowser.refresh()
                else:
                    mw.moveToState("deckBrowser")
        return (True, None)

    if cmd in ("retry_round", "short_review"):
        if getattr(mw, "state", None) != "overview" or not mw.col:
            return (True, None)
        source = mw.col.decks.selected()
        if cmd == "short_review":
            if len(parts) != 3 or parts[2] != str(source):
                return (True, None)
            cards = free_practice.five_minute_cards(mw.col, source)
        else:
            if len(parts) == 2:
                cause = "all"
            elif len(parts) == 4 and parts[2] == str(source):
                cause = parts[3]
            else:
                return (True, None)
            cards = free_practice.round_retries(mw.col, _round, source).get(cause, [])
        did, count = free_practice.start_group_practice(mw.col, cards, reschedule=False)
        if count:
            _start_configured_extra(did)
        else:
            _toast(i18n.tr("toast_group_empty"), kind="info")
        return (True, None)

    if cmd == "group_page":
        if (len(parts) == 4 and parts[2].isdigit() and parts[3].isdigit()
                and len(parts[2]) <= 19 and len(parts[3]) <= 9):
            _show_group_page(int(parts[2]), int(parts[3]))
        return (True, None)

    if cmd in ("start_group", "series_start", "series_next"):
        col = getattr(mw, "col", None)
        if (not col or len(parts) != 4 or not all(
                x.isascii() and x.isdigit() and len(x) <= 19 and 0 < int(x) < 2**63 for x in parts[2:])):
            return (True, None)
        did_src, number = map(int, parts[2:])
        if cmd == "series_next":
            if mw.state != "overview" or col.decks.selected() != did_src:
                return (True, None)
            next_round = free_practice.series_next(col, did_src)
            if not next_round or next_round[0]["anchor"] != number:
                mw.overview.refresh()
                return (True, None)
            state, cards = next_round
            did_flt, cnt = free_practice.start_series_round(col, state["source"], cards)
        else:
            if mw.state != "deckBrowser" or number > 999999999:
                return (True, None)
            _picker_state["open"] = False
            if cmd == "series_start":
                cards = free_practice.series_candidates(col, did_src, group=number)
                did_flt, cnt = free_practice.start_series_round(col, did_src, cards)
            else:
                did_flt, cnt = free_practice.start_group_by_index(col, did_src, number, reschedule=False)
        if cnt <= 0:
            _toast(i18n.tr("toast_group_empty"), period=2000, kind="warn")
        else:
            _start_configured_extra(did_flt)
        return (True, None)

    if cmd == "review_ahead_smart":
        if mw is not None and getattr(mw, "col", None) is not None:
            for d in (3, 7, 30):
                did, cnt = free_practice.start_review_ahead(mw.col, None, ahead_days=d, count=20)
                if cnt > 0:
                    _start_configured_extra(did)
                    return (True, None)
            _toast(i18n.tr("toast_no_ahead_hint"), period=2400, kind="warn")
        return (True, None)

    if cmd == "free_today":
        n = int(parts[2]) if len(parts) >= 3 and parts[2].isdigit() else 20
        if mw is not None and getattr(mw, "col", None) is not None:
            did, cnt = free_practice.start_random_practice(mw.col, None, "today", count=n, reschedule=False)
            if cnt <= 0:
                _toast(i18n.tr("toast_no_today_hint"), period=2400, kind="info")
            else:
                _start_configured_extra(did, mixed=True)
        return (True, None)

    if cmd == "free_random":
        n = int(parts[2]) if len(parts) >= 3 and parts[2].isdigit() else 20
        if mw is not None and getattr(mw, "col", None) is not None:
            selected = int(_picker_state.get("deck_id") or 0)
            deck = (mw.col.decks.get(selected, default=False) if getattr(mw, "state", None) == "deckBrowser"
                    else mw.col.decks.current())
            if not deck or mw.col.decks.is_filtered(deck["id"]):
                _toast(i18n.tr("toast_deck_no_cards"), kind="warn")
                return (True, None)
            deck_name = str(deck["name"])
            did, cnt = free_practice.start_random_practice(mw.col, deck_name, "all", count=n, reschedule=False)
            if cnt <= 0:
                _toast(i18n.tr("toast_no_cards"), period=2000, kind="warn")
            else:
                _start_configured_extra(did, mixed=True)
        return (True, None)

    if cmd == "free_current":
        n = int(parts[2]) if len(parts) >= 3 and parts[2].isdigit() else 20
        if mw is not None and getattr(mw, "col", None) is not None:
            cur = mw.col.decks.current()
            deck_name = cur["name"] if cur is not None else None
            did, cnt = free_practice.start_random_practice(mw.col, deck_name, "all", count=n, reschedule=False)
            if cnt <= 0:
                _toast(i18n.tr("toast_deck_no_cards"), period=2000, kind="warn")
            else:
                _start_configured_extra(did)
        return (True, None)

    if cmd == "rebrush_current":
        if mw is not None and getattr(mw, "col", None) is not None:
            cur = mw.col.decks.current()
            if cur is not None:
                did_rb, cnt_rb = free_practice.start_deck_rebrush(mw.col, int(cur["id"]), max_cards=60, reschedule=False)
                if cnt_rb <= 0:
                    _toast(i18n.tr("toast_deck_no_cards"), period=2000, kind="warn")
                else:
                    _start_configured_extra(did_rb)
        return (True, None)

    if cmd == "cleanup_free":
        _defer_modal_from_bridge(_cleanup_temp_decks, context)
        return (True, None)

    if cmd == "cleanup_and_home":
        if mw is not None and getattr(mw, "col", None) is not None:
            free_practice.cleanup_empty_temp_decks(mw.col, get_cfg())
            mw.moveToState("deckBrowser")
            if getattr(mw, "deckBrowser", None) is not None:
                mw.deckBrowser.refresh()
            _toast(i18n.tr("toast_session_saved"), period=1800, kind="success")
        return (True, None)

    if cmd == "extend_new":
        delta = int(parts[2]) if len(parts) >= 3 and parts[2].isdigit() else 10
        if mw is not None and getattr(mw, "col", None) is not None:
            roles = deck_registry.resolve_roles(mw.col, get_cfg())
            core_did = int(roles.get("core_did") or 0)
            if core_did <= 0:
                _toast(i18n.tr("toast_no_core"), period=2200, kind="warn")
            else:
                _extend_deck_with_guard(core_did, delta)
        return (True, None)

    if cmd == "extend_current":
        delta = int(parts[2]) if len(parts) >= 3 and parts[2].isdigit() else 10
        if mw is not None and getattr(mw, "col", None) is not None:
            cur = mw.col.decks.current()
            if cur is not None:
                _extend_deck_with_guard(int(cur["id"]), delta)
        return (True, None)

    if cmd == "review_ahead":
        days = int(parts[2]) if len(parts) >= 3 and parts[2].isdigit() else 3
        cnt_lim = int(parts[3]) if len(parts) >= 4 and parts[3].isdigit() else 20
        if mw is not None and getattr(mw, "col", None) is not None:
            did, cnt = free_practice.start_review_ahead(mw.col, None, ahead_days=days, count=cnt_lim)
            if cnt <= 0:
                _toast(i18n.tr("toast_no_due_days", d=days), period=2400, kind="info")
            else:
                _start_configured_extra(did)
        return (True, None)

    if cmd == "review_ahead_current":
        days = int(parts[2]) if len(parts) >= 3 and parts[2].isdigit() else 7
        cnt_lim = int(parts[3]) if len(parts) >= 4 and parts[3].isdigit() else 20
        if mw is not None and getattr(mw, "col", None) is not None:
            cur = mw.col.decks.current()
            deck_name = cur["name"] if cur is not None else None
            did, cnt = free_practice.start_review_ahead(mw.col, deck_name, ahead_days=days, count=cnt_lim)
            if cnt <= 0:
                _toast(i18n.tr("toast_deck_no_ahead", d=days), period=2200, kind="info")
            else:
                _start_configured_extra(did)
        return (True, None)

    if cmd == "mark_mistake":
        reason=parts[2] if len(parts)>2 else "sub"
        _round.problem = reason if reason in {"drop","add","swap","sub"} else "sub"
        if len(parts)>3 and 0<len(parts[3])<=480:
            typed=urllib.parse.unquote(parts[3]).strip().lower()
            active = getattr(getattr(mw, "reviewer", None), "card", None)
            lang = languages.resolve_card_language(getattr(mw,"col",None), card=active, primary_text=typed)
            if typed and proficiency._word_key(typed, lang) in proficiency.load_proficiency().get("words",{}):
                _round.problem="confuse"
        _reset_stats_if_new_day()
        _session_stats["mistakes"] += 1
        _save_stats()
        cfg = get_cfg()
        if cfg.get("auto_tag_mistakes", True) and mw is not None and getattr(mw, "col", None) is not None:
            card = getattr(getattr(mw, "reviewer", None), "card", None) or getattr(context, "card", None)
            if card is not None:
                try:
                    note = card.note()
                    tag = (cfg.get("mistake_tag") or "拼写易错").strip()
                    if tag and not note.has_tag(tag):
                        note.add_tag(tag)
                        mw.col.update_note(note)
                except Exception:
                    pass
        return (True, None)

    if cmd == "result" and len(parts) >= 3:
        status = parts[2]
        _reset_stats_if_new_day()
        if status in ("pass", "corrected"):
            card = getattr(getattr(mw, "reviewer", None), "card", None) or getattr(context, "card", None)
            if card is not None and int(card.id) in _hist_recorded_cids:
                return (True, None)
            if status == "pass" and (_round.problem or _spelling_help.get(getattr(card, "id", None))):
                status = "corrected"
            _session_stats["total"] += 1
            if status == "pass":
                _session_stats["first_try_pass"] += 1
            else:
                _session_stats["corrected"] += 1
            cfg = get_cfg()
            actual_mode = _review_modes.get(getattr(card, "id", None), str(cfg.get("mode", "syllable")))
            word_txt = ""
            _nf: dict[str, Any] = {}
            if card is not None:
                final_status = status
                try:
                    note = card.note()
                    _nf = deck_registry.extract_note_fields(note)
                    word_txt = str(_nf.get("word") or _nf.get("english") or "").strip()
                    if not word_txt and "Word" in note:
                        word_txt = (note["Word"] or "").strip()
                    if (
                        status == "pass" and actual_mode != "shadow"
                        and cfg.get("auto_clear_mastered_mistake", True)
                        and mw is not None
                        and getattr(mw, "col", None) is not None
                    ):
                        tag = (cfg.get("mistake_tag") or "拼写易错").strip()
                        if tag and note.has_tag(tag):
                            note.remove_tag(tag)
                            mw.col.update_note(note)
                            final_status = "mastered"
                except Exception:
                    pass
                _last_card_result[card.id] = final_status
            _record_mode_progress(
                actual_mode,
                word_txt,
                passed_first_try=(status == "pass"),
                is_corrected=(status == "corrected"),
            )
            if word_txt:
                eff_w = 1.0
                try:
                    if card is not None and mw is not None and getattr(mw, "col", None) is not None:
                        if free_practice.is_ahead_card(mw.col, card):
                            eff_w = float(cfg.get("early_review_weight", 0.5))
                except Exception:
                    pass
                proficiency.record_study_event(
                    word_txt,
                    mode=actual_mode,
                    lang=languages.resolve_card_language(getattr(mw, "col", None), card=card, primary_text=word_txt),
                    outcome=status,
                    error_kind=_round.problem,
                    card=card,
                    weight=eff_w,
                )
                try:
                    if card is not None:
                        _hist_recorded_cids.add(int(card.id))
                        _record_local_history_for_card(
                            card,
                            _nf if isinstance(_nf, dict) else {"word": word_txt},
                            mode=actual_mode,
                            outcome=status,
                        )
                    else:
                        data_store.record_study_history(
                            word=word_txt,
                            mode=actual_mode,
                            outcome=status,
                            mw_ref=mw,
                        )
                except Exception:
                    pass
        return (True, None)

    return handled


def _extend_deck_with_guard(did: int, delta: int = 10) -> None:
    if mw is None or getattr(mw, "col", None) is None or not did:
        return
    _, _, unstudied = free_practice.get_deck_progress(mw.col, int(did))
    if unstudied <= 0:
        _toast(i18n.tr("toast_deck_new_done"), period=2400, kind="info")
        return
    free_practice.extend_deck_new_today(mw.col, int(did), delta)
    if get_cfg().get("smart_enabled", True):
        free_practice.set_smart_deck(did, regular=True)
    _start_deck_review(int(did))


def on_deck_options_menu(menu: Any, deck_id: int) -> None:
    """Apply cohesive Light/Dark popup menu styling, aligned labels, and remove redundant submenus."""
    col = getattr(mw, "col", None) if mw is not None else None
    did = int(deck_id)
    if col is not None and not col.decks.is_filtered(did) and hasattr(menu, "actions"):
        actions = list(menu.actions())
        first_act = actions[0] if actions else None
        group_act = QAction(app_theme.qt_text(i18n.tr("dmenu_groups")), menu)
        plus_act = QAction(app_theme.qt_text(i18n.tr("dmenu_plus10")), menu)
        plan_act = QAction(app_theme.qt_text(i18n.tr("dmenu_plan")), menu)
        enrich_act = QAction(app_theme.qt_text(i18n.tr("dmenu_enrich")), menu)
        qconnect(group_act.triggered, lambda: _open_free_picker(initial_deck_id=did, initial_tab=0))
        qconnect(plus_act.triggered, lambda: _extend_deck_with_guard(did, 10))
        qconnect(plan_act.triggered, lambda: _open_deck_plan_dialog(did))
        qconnect(enrich_act.triggered, lambda d_id=did: _open_manual_enrich_dialog(initial_did=d_id))
        if first_act is not None:
            menu.insertAction(first_act, group_act)
            menu.insertAction(first_act, plus_act)
            menu.insertAction(first_act, plan_act)
            menu.insertAction(first_act, enrich_act)
            menu.insertSeparator(first_act)
        else:
            menu.addAction(group_act)
            menu.addAction(plus_act)
            menu.addAction(plan_act)
            menu.addAction(enrich_act)

        def _sanitize_deck_menu() -> None:
            _OPT_NAMES = frozenset({
                "选项", "選項", "options", "optionen", "параметры", "настройки",
                "オプション", "옵션", "opciones", "خيارات",
            })
            _REN_NAMES = frozenset({
                "重命名", "重新命名", "rename", "umbenennen", "renommer",
                "переименовать", "名前を変更", "이름 변경", "renombrar", "إعادة تسمية",
            })
            _EXP_NAMES = frozenset({
                "导出", "匯出", "export", "exportieren", "exporter",
                "экспортировать", "экспорт", "書き出す", "エクスポート", "내보내기", "exportar", "تصدير",
            })
            _DEL_NAMES = frozenset({
                "删除", "刪除", "delete", "löschen", "supprimer",
                "удалить", "削除", "삭제", "eliminar", "حذف",
            })
            fsrs_sub = getattr(menu, "fsrs_helper_submenu", None)
            for act in list(menu.actions()):
                sub_menu = act.menu()
                txt = (act.text() or "").replace("&", "").strip()
                low_txt = txt.lower().rstrip(".…")
                if (
                    (sub_menu is not None and (sub_menu is fsrs_sub or "fsrs" in low_txt))
                    or "fsrs" in low_txt
                    or low_txt in _OPT_NAMES
                ):
                    menu.removeAction(act)
                    continue
                if low_txt in _REN_NAMES:
                    act.setText(i18n.tr("dmenu_rename"))
                elif low_txt in _EXP_NAMES:
                    act.setText(i18n.tr("dmenu_export"))
                elif low_txt in _DEL_NAMES:
                    act.setText(i18n.tr("dmenu_delete"))

            # Prune leading, trailing, or consecutive separators left behind after removals
            prev_sep = True
            for act in list(menu.actions()):
                if act.isSeparator():
                    if prev_sep:
                        menu.removeAction(act)
                    else:
                        prev_sep = True
                else:
                    prev_sep = False
            cur_acts = list(menu.actions())
            while cur_acts and cur_acts[-1].isSeparator():
                menu.removeAction(cur_acts.pop())

        _sanitize_deck_menu()
        if hasattr(menu, "aboutToShow") and not getattr(menu, "_sq_sanitized_hook", False):
            setattr(menu, "_sq_sanitized_hook", True)
            qconnect(menu.aboutToShow, _sanitize_deck_menu)
    app_theme.apply_popup_menu_theme(menu)


def _toggle_menubar() -> None:
    cfg = get_cfg()
    cfg["hide_menubar"] = not bool(cfg.get("hide_menubar", True))
    save_cfg(cfg)
    _apply_main_chrome()


def _on_top_decks_click() -> None:
    if mw is None:
        return
    state = getattr(mw, "state", "deckBrowser")
    _picker_state["open"] = False
    if state != "deckBrowser":
        mw.moveToState("deckBrowser")
    elif getattr(mw, "deckBrowser", None) is not None:
        mw.deckBrowser.refresh()


def _on_top_sync_click() -> None:
    logged_in, _uname = _get_sync_account_status()
    if logged_in:
        if mw is not None and hasattr(mw, "onSync"):
            _defer_modal_from_bridge(mw.onSync, mw)
        return

    def _open_login() -> None:
        login_dlg = _build_sync_login_dialog(
            parent=mw,
            on_logged_in=lambda: (
                _on_sync_did_finish(),
                mw.onSync() if mw is not None and hasattr(mw, "onSync") else None,
            ),
        )
        app_theme.exec_once(login_dlg)

    _defer_modal_from_bridge(_open_login, mw)


def on_top_toolbar_init_links(links: list[str], top_toolbar: Any) -> None:
    show_sync = bool(get_cfg().get("show_cloud_sync", True))
    drop_ids = ['id="add"', "id='add'", 'id="decks"', "id='decks'", 'id="stats"', "id='stats'", 'id="sync"', "id='sync'"]
    kept = [ln for ln in links if all(marker not in ln for marker in drop_ids)]

    state = getattr(mw, "state", "deckBrowser") if mw is not None else "deckBrowser"
    is_subpage = state in ("overview", "review")
    if not is_subpage:
        home_link = top_toolbar.create_link(
            "sq_home",
            i18n.tr("nav_home"),
            _on_top_decks_click,
            tip=i18n.tr("nav_home_tip"),
            id="decks",
        ).replace("class=hitem", 'class="hitem sq-nav-active"', 1)
    else:
        home_link = top_toolbar.create_link(
            "sq_home",
            i18n.tr("nav_back_home"),
            _on_top_decks_click,
            tip=i18n.tr("nav_back_home_tip"),
            id="decks",
        ).replace("class=hitem", 'class="hitem sq-nav-back"', 1)

    stats_link = top_toolbar.create_link(
        "sq_stats",
        i18n.tr("nav_stats"),
        lambda: _defer_modal_from_bridge(_show_overview_stats_dialog, top_toolbar),
        tip=i18n.tr("nav_stats_tip"),
        id="stats",
    )
    sync_link = (
        top_toolbar.create_link(
            "sq_sync",
            i18n.tr("nav_sync"),
            _on_top_sync_click,
            tip=i18n.tr("nav_sync_tip"),
            id="sync",
        )
        if show_sync
        else ""
    )
    settings_link = top_toolbar.create_link(
        "sq_settings",
        i18n.tr("nav_settings"),
        lambda: _defer_modal_from_bridge(_open_settings_dialog, top_toolbar),
        tip=i18n.tr("nav_settings_tip"),
        id="sq_settings",
    )

    new_links = [home_link, *kept, stats_link]
    if sync_link:
        new_links.append(sync_link)
    new_links.append(settings_link)
    links[:] = new_links


_win_app_id_set: bool = False
_qapp_icon_applied: bool = False


def _set_win_app_id() -> None:
    global _win_app_id_set
    if _win_app_id_set or os.name != "nt":
        return
    _win_app_id_set = True
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("AntiemptyDesk.App.1")
    except Exception:
        pass


def _apply_app_icon() -> None:
    global _qapp_icon_applied
    _set_win_app_id()
    if mw is None or not hasattr(mw, "setWindowIcon"):
        return
    if not _qapp_icon_applied:
        _qapp_icon_applied = True
        try:
            qapp0 = QApplication.instance()
            if qapp0 is not None:
                if hasattr(qapp0, "setApplicationDisplayName"):
                    qapp0.setApplicationDisplayName("Antiempty Desk")
                if hasattr(qapp0, "setDesktopFileName"):
                    qapp0.setDesktopFileName("AntiemptyDesk")
                ico = app_theme.get_app_icon()
                if ico is not None and hasattr(qapp0, "setWindowIcon"):
                    qapp0.setWindowIcon(ico)
        except Exception:
            pass
    app_theme.apply_window_icon(mw)


def _sync_official_menus() -> None:
    if mw is None or getattr(mw, "form", None) is None:
        return
    block_off = bool(get_cfg().get("block_official_updates", True))
    form = mw.form
    for attr in ("actionDocumentation", "actionSupport", "actionDonate", "actionGuide"):
        act = getattr(form, attr, None)
        if act is not None and hasattr(act, "setVisible"):
            try:
                act.setVisible(not block_off)
            except Exception:
                pass


def _sync_window_title() -> None:
    if mw is None or not hasattr(mw, "setWindowTitle"):
        return
    try:
        cur_t = str(mw.windowTitle() or "") if hasattr(mw, "windowTitle") else ""
        if cur_t != "Antiempty Desk":
            mw.setWindowTitle("Antiempty Desk")
    except Exception:
        pass
    _apply_app_icon()


def _sync_toolbar_home_btn() -> None:
    if mw is None:
        return
    tb_web = getattr(getattr(mw, "toolbar", None), "web", None)
    if tb_web is None or not hasattr(tb_web, "eval"):
        return
    state = getattr(mw, "state", "deckBrowser")
    is_subpage = state in ("overview", "review")
    label = i18n.tr("nav_back_home") if is_subpage else i18n.tr("nav_home")
    tip = i18n.tr("nav_back_home_tip") if is_subpage else i18n.tr("nav_home_tip")
    add_cls = "sq-nav-back" if is_subpage else "sq-nav-active"
    rem_cls = "sq-nav-active" if is_subpage else "sq-nav-back"
    js = (
        "(function(){var el=document.getElementById('decks');if(!el)return;"
        f"el.textContent={json.dumps(label, ensure_ascii=False)};el.title={json.dumps(tip, ensure_ascii=False)};"
        f"el.classList.remove({json.dumps(rem_cls)});el.classList.add({json.dumps(add_cls)});}})();"
    )
    try:
        tb_web.eval(js)
    except Exception:
        pass


def _sync_all_main_ui() -> None:
    _sync_window_title()
    _apply_main_chrome()


def _on_update_check_done(manifest: dict[str, Any] | None) -> None:
    global _pending_update_info
    _pending_update_info = manifest
    if manifest is not None and getattr(mw, "state", None) == "deckBrowser":
        _refresh_active_view()


def _on_profile_did_open() -> None:
    global _update_checked_this_session
    _restrict_anki_interface_langs()
    global _live_question
    _live_question = None
    _last_card_result.clear()
    _spelling_help.clear()
    _review_modes.clear()
    _round.reset()
    free_practice.clear_series()
    free_practice.set_smart_deck()
    _pending_ahead_snapshot.clear()
    _hist_recorded_cids.clear()
    _picker_state.update(deck_id=0, open=False)
    languages.invalidate_deck_lang_cache()
    proficiency.invalidate_field_map_cache()
    _load_stats()
    data_store.invalidate_gloss_cache_mem()
    data_store.invalidate_study_history_cache_mem()
    heatmap.invalidate_study_stats_cache()
    i18n.load_persisted_i18n_cache(mw)
    cfg = get_cfg()
    active_lang = _get_current_interface_lang()
    i18n.set_lang(active_lang)
    i18n.set_study_lang(str(cfg.get("study_lang") or ""))
    QTimer.singleShot(
        1200,
        lambda lc=active_lang: i18n.sync_missing_translations_async(lc, mw_ref=mw, on_done_cb=_on_i18n_sync_done),
    )
    try:
        qapp = QApplication.instance()
        if qapp is not None and hasattr(qapp, "setLayoutDirection"):
            target_dir = Qt.LayoutDirection.RightToLeft if i18n.is_rtl(active_lang) else Qt.LayoutDirection.LeftToRight
            if not hasattr(qapp, "layoutDirection") or qapp.layoutDirection() != target_dir:
                qapp.setLayoutDirection(target_dir)
    except Exception:
        pass
    _refresh_menu_labels()
    tray.refresh()
    try:
        updater.install_official_update_guard(get_cfg)
        updater.sync_official_update_policy(mw, bool(cfg.get("block_official_updates", True)))
        _apply_theme_choice(str(cfg.get("ui_theme") or "follow"))
        _sync_auto_sync_policy(bool(cfg.get("auto_sync_on_startup", False)))
        if str(cfg.get("sync_server_url") or "").strip():
            _sync_custom_sync_server(str(cfg.get("sync_server_url") or ""))
    except Exception:
        pass
    if mw is not None and getattr(mw, "col", None) is not None:
        try:
            deck_registry.ensure_role_ids_bound(mw.col, get_cfg, save_cfg)
        except Exception:
            pass
    _sync_all_main_ui()
    try:
        pm_cur = getattr(mw, "pm", None)
        prof_cur = getattr(pm_cur, "profile", None) if pm_cur is not None else None
        has_saved_geom = isinstance(prof_cur, dict) and any("mainWindowGeom" in str(k) for k in prof_cur.keys())
        if not has_saved_geom and mw is not None and hasattr(mw, "resize"):
            scr = mw.screen() if hasattr(mw, "screen") else None
            ag = scr.availableGeometry() if scr is not None else None
            max_w = int(ag.width()) - 60 if ag is not None else 1100
            max_h = int(ag.height()) - 60 if ag is not None else 820
            mw.resize(min(800, max_w), min(680, max_h))
    except Exception:
        pass
    if getattr(mw, "state", "deckBrowser") != "deckBrowser":
        QTimer.singleShot(0, _sync_toolbar_home_btn)
    if not bool(cfg.get("onboarding_done", True)):
        QTimer.singleShot(120, _maybe_show_first_run_lang_dialog)
    if (
        not _update_checked_this_session
        and bool(cfg.get("auto_check_updates", True))
    ):
        _eff_upd_url = updater.resolve_effective_update_url(cfg)
        if _eff_upd_url:
            _update_checked_this_session = True
            QTimer.singleShot(
                2500,
                lambda u=_eff_upd_url: updater.check_for_updates_async(mw, u, _on_update_check_done),
            )


def _adjust_browser_layout(browser: Any, columns_only: bool = False) -> None:
    if browser is None:
        return
    try:
        if not columns_only:
            scr = browser.screen() if hasattr(browser, "screen") else None
            avail_geo = scr.availableGeometry() if scr is not None else None
            avail_w = avail_geo.width() if avail_geo is not None else 1280
            avail_h = avail_geo.height() if avail_geo is not None else 800
            if browser.width() < 980 or browser.height() < 620:
                target_w = min(avail_w - 60, max(940, min(1080, avail_w - 80)))
                target_h = min(avail_h - 60, max(620, min(680, avail_h - 90)))
                browser.resize(int(target_w), int(target_h))
            dock = getattr(browser, "sidebarDockWidget", None)
            if dock is not None and hasattr(browser, "resizeDocks"):
                if hasattr(dock, "setMinimumWidth"):
                    dock.setMinimumWidth(168)
                try:
                    tb = dock.titleBarWidget() if hasattr(dock, "titleBarWidget") else None
                    tlay = tb.layout() if (tb is not None and hasattr(tb, "layout")) else None
                    if tlay is not None:
                        tlay.setContentsMargins(4, 4, 4, 4)
                        tlay.setSpacing(2)
                except Exception:
                    pass
                cur_lc = i18n.get_lang()
                sb_w = 186 if cur_lc in ("zh_CN", "zh_TW", "ja_JP", "ko_KR") else 204
                browser.resizeDocks([dock], [sb_w], Qt.Orientation.Horizontal)
        sq_bar = getattr(browser, "_sq_bar", None)
        if isinstance(sq_bar, dict) and callable(sq_bar.get("adjust_table_columns")):
            sq_bar["adjust_table_columns"]()
    except RuntimeError:
        pass
    except Exception:
        pass


def on_browser_will_show(browser: Any) -> None:
    app_theme.apply_browser_theme(browser)
    tag = (get_cfg().get("mistake_tag") or "拼写易错").strip()
    browser_ui.attach_browser_enhancements(browser, mistake_tag=tag)
    _adjust_browser_layout(browser, columns_only=False)
    QTimer.singleShot(0, lambda b=browser: _adjust_browser_layout(b, columns_only=True))


def on_state_did_change(new_state: Any, old_state: Any) -> None:
    if mw is None or getattr(mw, "col", None) is None:
        return
    _sync_window_title()
    if new_state=="review" and old_state!="review":
        _round.reset()
    if old_state == "review" and new_state != "review":
        global _live_question
        _live_question = None
        _review_modes.clear()
        _spelling_help.clear()
        _hist_recorded_cids.clear()
        free_practice.end_regular_session()
    if new_state == "deckBrowser":
        try:
            free_practice.cleanup_empty_temp_decks(mw.col, get_cfg())
        except Exception:
            pass
    elif new_state == "overview" and old_state == "deckBrowser":
        if not get_cfg().get("direct_study_on_deck_click", True):
            QTimer.singleShot(0, _sync_toolbar_home_btn)
            return
        try:
            if not mw.col.sched._is_finished():
                QTimer.singleShot(
                    0,
                    lambda: mw.moveToState("review") if getattr(mw, "state", None) == "overview" else None,
                )
        except Exception:
            pass
    QTimer.singleShot(0, _sync_toolbar_home_btn)


def _promote_settings_entrypoint() -> None:
    global _orig_on_prefs, _prefs_hooked
    if mw is None or _prefs_hooked:
        return
    _prefs_hooked = True
    try:
        cur_prefs = getattr(mw, "onPrefs", None)
        if cur_prefs is not None and cur_prefs is not _open_settings_dialog:
            _orig_on_prefs = cur_prefs
        mw.onPrefs = _open_settings_dialog
        act_prefs = getattr(getattr(mw, "form", None), "actionPreferences", None)
        if act_prefs is not None:
            try:
                act_prefs.triggered.disconnect()
            except Exception:
                pass
            qconnect(act_prefs.triggered, _open_settings_dialog)
        if hasattr(mw, "onSwitchProfile"):
            mw.onSwitchProfile = _open_profile_manager_dialog
        act_prof = getattr(getattr(mw, "form", None), "actionSwitchProfile", None)
        if act_prof is not None:
            try:
                act_prof.triggered.disconnect()
            except Exception:
                pass
            qconnect(act_prof.triggered, lambda _chk=False: _open_profile_manager_dialog())
    except Exception:
        pass


def _silence_fsrs_donation_campaign() -> None:
    """Disable FSRS Helper's background donation campaign checks/popups for a clean local experience."""
    if mw is not None:
        try:
            setattr(mw, "donation_campaign_owner", "disabled_by_antiempty_desk")
        except Exception:
            pass
    for hook_name in ("profile_did_open", "sync_did_finish", "profile_will_close"):
        hook_obj = getattr(gui_hooks, hook_name, None)
        if hook_obj is None:
            continue
        try:
            hooks_list = getattr(hook_obj, "_hooks", None)
            if not isinstance(hooks_list, list):
                continue
            for cb in list(hooks_list):
                mod_name = str(getattr(cb, "__module__", "") or "")
                qual_name = str(getattr(cb, "__qualname__", "") or "")
                code_consts = getattr(getattr(cb, "__code__", None), "co_names", ()) or ()
                is_campaign = "campaign" in mod_name.lower() or "campaign" in qual_name.lower()
                if not is_campaign and getattr(cb, "__closure__", None):
                    for cell in cb.__closure__:
                        try:
                            val = cell.cell_contents
                            if "campaign" in str(getattr(val, "__name__", "") or getattr(val, "__module__", "")).lower():
                                is_campaign = True
                                break
                        except Exception:
                            pass
                if not is_campaign and "dialogs" in code_consts and "759844606" in mod_name:
                    is_campaign = True
                if is_campaign:
                    try:
                        hook_obj.remove(cb)
                    except Exception:
                        pass
        except Exception:
            pass
    dlg_mod = sys.modules.get("759844606.campaign.dialogs")
    if dlg_mod is not None:
        for fn_name in ("on_profile_open", "on_sync_finished", "setup_menu"):
            if hasattr(dlg_mod, fn_name):
                try:
                    setattr(dlg_mod, fn_name, lambda *_a, **_kw: None)
                except Exception:
                    pass


def _refresh_menu_labels() -> None:
    """Update Tools submenu title and all action labels live when UI language changes."""
    if _tools_menu is not None:
        try:
            _tools_menu.setTitle(app_theme.qt_text(i18n.tr("menu_root")))
        except Exception:
            pass
    for key, act in _mode_actions.items():
        try:
            act.setText(app_theme.qt_text(_mode_opt_label(key)))
        except Exception:
            pass
    for obj, tr_key in _menu_label_bindings:
        try:
            obj.setText(app_theme.qt_text(i18n.tr(tr_key)))
        except Exception:
            pass


def setup_menu() -> None:
    global _tools_menu
    if mw is None or getattr(mw, "form", None) is None:
        return

    _silence_fsrs_donation_campaign()
    _promote_settings_entrypoint()
    _install_smart_import_hooks()
    cfg = get_cfg()
    _menu_label_bindings.clear()
    menu = QMenu(app_theme.qt_text(i18n.tr("menu_root")), mw)
    _tools_menu = menu

    group = QActionGroup(mw)
    group.setExclusive(True)
    for key in ("smart", "syllable", "blind", "context", "shadow", "listen", "off"):
        act = QAction(app_theme.qt_text(_mode_opt_label(key)), mw, checkable=True)
        act.setChecked(("smart" if cfg.get("smart_enabled", True) else cfg.get("mode", "syllable")) == key)
        qconnect(act.triggered, lambda checked, m=key: _set_mode(m, notify=True))
        group.addAction(act)
        menu.addAction(act)
        _mode_actions[key] = act

    menu.addSeparator()

    quick_toggle = QAction(app_theme.qt_text(i18n.tr("menu_toggle_spell")), mw)
    quick_toggle.setShortcut(QKeySequence("Ctrl+Shift+S"))
    quick_toggle.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
    qconnect(quick_toggle.triggered, _toggle_mode_hotkey)
    menu.addAction(quick_toggle)
    mw.addAction(quick_toggle)
    _menu_label_bindings.append((quick_toggle, "menu_toggle_spell"))

    search_act = QAction(app_theme.qt_text(i18n.tr("menu_vocab_search")), mw)
    search_act.setShortcut(QKeySequence("Ctrl+K"))
    search_act.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
    qconnect(search_act.triggered, _focus_vocabulary_search)
    menu.addAction(search_act)
    mw.addAction(search_act)
    _menu_label_bindings.append((search_act, "menu_vocab_search"))

    quick_add_act = QAction(app_theme.qt_text(i18n.tr("menu_quick_add")), mw)
    quick_add_act.setShortcut(QKeySequence("Ctrl+Shift+W"))
    quick_add_act.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
    qconnect(quick_add_act.triggered, lambda: quick_add.open_quick_add_dialog(on_saved_cb=_refresh_active_view, cfg=get_cfg()))
    menu.addAction(quick_add_act)
    mw.addAction(quick_add_act)
    _menu_label_bindings.append((quick_add_act, "menu_quick_add"))

    free_act = QAction(app_theme.qt_text(i18n.tr("menu_free_practice")), mw)
    free_act.setShortcut(QKeySequence("Ctrl+Shift+F"))
    free_act.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
    qconnect(free_act.triggered, lambda: _open_free_picker())
    menu.addAction(free_act)
    mw.addAction(free_act)
    _menu_label_bindings.append((free_act, "menu_free_practice"))

    quiz_act = QAction(app_theme.qt_text(i18n.tr("menu_self_test")), mw)
    quiz_act.setShortcut(QKeySequence("Ctrl+Shift+T"))
    quiz_act.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
    qconnect(quiz_act.triggered, lambda: _open_self_test())
    menu.addAction(quiz_act)
    mw.addAction(quiz_act)
    _menu_label_bindings.append((quiz_act, "menu_self_test"))

    menu_toggle_act = QAction(app_theme.qt_text(i18n.tr("menu_toggle_bar")), mw)
    menu_toggle_act.setShortcut(QKeySequence("Ctrl+Shift+M"))
    menu_toggle_act.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
    qconnect(menu_toggle_act.triggered, _toggle_menubar)
    menu.addAction(menu_toggle_act)
    mw.addAction(menu_toggle_act)
    _menu_label_bindings.append((menu_toggle_act, "menu_toggle_bar"))

    cleanup_act = QAction(app_theme.qt_text(i18n.tr("menu_clear_temp")), mw)
    qconnect(cleanup_act.triggered, _cleanup_temp_decks)
    menu.addAction(cleanup_act)
    _menu_label_bindings.append((cleanup_act, "menu_clear_temp"))

    smart_imp_act = QAction(app_theme.qt_text(i18n.tr("menu_smart_import")), mw)
    qconnect(smart_imp_act.triggered, lambda _chk=False: mw.onImport() if mw and hasattr(mw, "onImport") else _open_smart_import())
    menu.addAction(smart_imp_act)
    _menu_label_bindings.append((smart_imp_act, "menu_smart_import"))

    conv_act = QAction(app_theme.qt_text(i18n.tr("menu_deck_converter")), mw)
    qconnect(conv_act.triggered, lambda _chk=False: _open_deck_converter_dialog())
    menu.addAction(conv_act)
    _menu_label_bindings.append((conv_act, "menu_deck_converter"))

    settings_act = QAction(app_theme.qt_text(i18n.tr("menu_settings")), mw)
    qconnect(settings_act.triggered, _open_settings_dialog)
    menu.addAction(settings_act)
    _menu_label_bindings.append((settings_act, "menu_settings"))

    menu.addSeparator()

    toggles = [
        ("show_meaning_hint", "set_opt_meaning"),
        ("require_correction", "set_opt_correct"),
        ("auto_flip_on_pass", "set_opt_flip"),
        ("sound_effects", "set_opt_sound"),
        ("auto_tag_mistakes", "set_opt_tag_err"),
        ("auto_clear_mastered_mistake", "set_opt_clear_err"),
        ("fold_back_details", "set_opt_fold_back"),
        ("show_home_heatmap", "set_opt_heatmap"),
        ("hide_menubar", "menu_hide_menubar"),
    ]
    for key, tr_key in toggles:
        act = QAction(app_theme.qt_text(i18n.tr(tr_key)), mw, checkable=True)
        act.setChecked(bool(cfg.get(key, DEFAULT_CONFIG.get(key, False))))
        qconnect(act.triggered, lambda checked, k=key: _toggle_bool_setting(k))
        menu.addAction(act)
        _toggle_actions[key] = act
        _menu_label_bindings.append((act, tr_key))

    menu.addSeparator()

    mistake_act = QAction(app_theme.qt_text(i18n.tr("menu_mistakes")), mw)
    qconnect(mistake_act.triggered, _open_mistake_book)
    menu.addAction(mistake_act)
    _menu_label_bindings.append((mistake_act, "menu_mistakes"))

    stats_act = QAction(app_theme.qt_text(i18n.tr("menu_overview")), mw)
    qconnect(stats_act.triggered, _show_overview_stats_dialog)
    menu.addAction(stats_act)
    _menu_label_bindings.append((stats_act, "menu_overview"))

    mw.form.menuTools.addMenu(menu)
    _apply_main_chrome()


_chrome_revision = 0


def _apply_main_chrome() -> None:
    global _chrome_revision
    if mw is None:
        return
    _sync_window_title()
    _sync_official_menus()
    try:
        hide_mb = bool(get_cfg().get("hide_menubar", True))
        app_theme.apply_main_window_theme(mw, hide_menubar=hide_mb)
    except Exception:
        pass
    _sync_toolbar_home_btn()
    _chrome_revision += 1
    tray.refresh_theme()


def _install_startup_show_guard() -> None:
    """Eliminate startup half-white / half-black render flash before Anki's main window first paints."""
    if mw is None or getattr(mw, "_sq_startup_show_guarded", False):
        return
    try:
        mw._sq_startup_show_guarded = True  # type: ignore[attr-defined]
    except Exception:
        pass
    app_theme.prelock_main_layout(mw)
    try:
        mweb = getattr(mw, "web", None)
        if mweb is not None and hasattr(mweb, "loadFinished"):
            def _on_first_home_load(_ok: bool = True) -> None:
                global _home_first_load_done
                if _home_content_armed:
                    _home_first_load_done = True
                    try:
                        mweb.loadFinished.disconnect(_on_first_home_load)
                    except Exception:
                        pass

            mweb.loadFinished.connect(_on_first_home_load)
    except Exception:
        pass

    if not hasattr(mw, "show"):
        return
    if hasattr(mw, "isVisible") and mw.isVisible():
        return
    orig_show = mw.show

    def _sq_first_show(*args: Any, **kwargs: Any) -> Any:
        try:
            mw.show = orig_show  # type: ignore[method-assign]
        except Exception:
            pass
        try:
            _sync_window_title()
            hide_mb = bool(get_cfg().get("hide_menubar", True))
            app_theme.apply_main_window_theme(mw, hide_menubar=hide_mb)
            app_theme.prelock_main_layout(mw)
        except Exception:
            pass
        extra_wvs = [
            w for w in (getattr(mw, "bottomWeb", None),)
            if w is not None
        ]
        reveal_fn = app_theme.arm_window_first_paint_reveal(
            mw,
            getattr(mw, "web", None),
            ready_predicate=lambda: _home_content_armed,
            timeout_ms=2200,
            extra_webviews=extra_wvs,
            wait_for_paint_signal=True,
        )
        res = orig_show(*args, **kwargs)
        if _home_first_load_done and callable(reveal_fn):
            reveal_fn()
        return res

    try:
        mw.show = _sq_first_show  # type: ignore[method-assign]
    except Exception:
        pass


if mw is not None:
    try:
        _init_cfg = get_cfg()
        i18n.load_persisted_i18n_cache(mw)
        _init_lang = _get_current_interface_lang()
        i18n.set_lang(_init_lang)
        i18n.set_study_lang(str(_init_cfg.get("study_lang") or ""))
        _qapp_init = QApplication.instance()
        if _qapp_init is not None and hasattr(_qapp_init, "setLayoutDirection"):
            _qapp_init.setLayoutDirection(
                Qt.LayoutDirection.RightToLeft if i18n.is_rtl(_init_lang) else Qt.LayoutDirection.LeftToRight
            )
    except Exception:
        pass
    app_theme.sync_anki_canvas_colors()
    app_theme.sync_app_palette()
    _install_startup_show_guard()
    _restrict_anki_interface_langs()
    updater.install_official_update_guard(get_cfg)
    _install_overview_finished_patch()
    _install_spelling_default()
    _install_import_export_patches()
    languages.set_deck_lang_override_getter(lambda: dict(get_cfg().get("deck_lang_overrides") or {}))
    deck_registry.set_cfg_getter(get_cfg)
    if hasattr(gui_hooks,"reviewer_will_play_question_sounds"):
        gui_hooks.reviewer_will_play_question_sounds.append(_context_audio_guard)
    gui_hooks.card_will_show.append(on_card_will_show)
    gui_hooks.webview_did_receive_js_message.append(on_js_message)
    gui_hooks.webview_will_set_content.append(on_webview_will_set_content)
    gui_hooks.reviewer_will_answer_card.append(on_reviewer_will_answer_card)
    gui_hooks.reviewer_did_answer_card.append(on_reviewer_did_answer_card)
    gui_hooks.top_toolbar_did_init_links.append(on_top_toolbar_init_links)
    gui_hooks.deck_browser_will_show_options_menu.append(on_deck_options_menu)
    gui_hooks.state_did_change.append(on_state_did_change)
    gui_hooks.theme_did_change.append(_apply_main_chrome)
    try:
        tray.install(mw, lambda: get_cfg().get("close_action", "exit"))
    except Exception:
        pass
    gui_hooks.profile_did_open.append(_on_profile_did_open)
    if hasattr(gui_hooks, "profile_will_close"):
        gui_hooks.profile_will_close.append(_close_modeless_dialogs)
    if hasattr(gui_hooks, "sync_did_finish"):
        gui_hooks.sync_did_finish.append(_on_sync_did_finish)
    _silence_fsrs_donation_campaign()
    browser_ui.set_mix_display_callbacks(
        lambda: bool(get_cfg().get("browser_mix_word_phrase_sentence", False)),
        lambda val: save_cfg({**get_cfg(), "browser_mix_word_phrase_sentence": bool(val)}),
    )
    if hasattr(gui_hooks, "browser_will_show"):
        gui_hooks.browser_will_show.append(on_browser_will_show)
    if hasattr(gui_hooks, "browser_menus_did_init"):
        gui_hooks.browser_menus_did_init.append(browser_ui.attach_browser_view_menu)
    if hasattr(gui_hooks, "browser_did_search"):
        gui_hooks.browser_did_search.append(browser_ui.on_browser_did_search)
    if hasattr(gui_hooks, "browser_did_change_row"):
        gui_hooks.browser_did_change_row.append(browser_ui.on_browser_did_change_row)
    if hasattr(gui_hooks, "browser_did_fetch_columns"):
        gui_hooks.browser_did_fetch_columns.append(browser_ui.on_browser_did_fetch_columns)
    if hasattr(gui_hooks, "browser_did_fetch_row"):
        gui_hooks.browser_did_fetch_row.append(browser_ui.on_browser_did_fetch_row)
    if hasattr(gui_hooks, "browser_will_show_context_menu"):
        gui_hooks.browser_will_show_context_menu.append(browser_ui.on_browser_context_menu)
    if hasattr(gui_hooks, "add_cards_did_init"):
        gui_hooks.add_cards_did_init.append(lambda ac, *_a: app_theme.apply_dialog_theme(ac))
    if hasattr(gui_hooks, "add_cards_did_add_note"):
        gui_hooks.add_cards_did_add_note.append(_on_native_add_cards_did_add_note)
    if hasattr(gui_hooks, "edit_current_did_init"):
        gui_hooks.edit_current_did_init.append(lambda ec, *_a: app_theme.apply_dialog_theme(ec))
    if hasattr(gui_hooks, "stats_dialog_will_show"):
        gui_hooks.stats_dialog_will_show.append(_on_stats_dialog_will_show)
    if getattr(mw, "form", None) is not None:
        setup_menu()
    else:
        gui_hooks.main_window_did_init.append(setup_menu)
