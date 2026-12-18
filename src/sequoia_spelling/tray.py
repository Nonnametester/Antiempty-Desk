"""Optional "close to system tray" behaviour for Antiempty Desk.

When ``close_action == "tray"`` the main window's title-bar close button hides the window and keeps the app
running in the Windows notification area (system tray). Menu → Exit, the tray menu's Exit, and OS shutdown
still quit normally, so the user never loses data or gets a window they cannot close.
"""

from __future__ import annotations

from typing import Any, Callable

from aqt.qt import (
    QAction,
    QApplication,
    QEvent,
    QMainWindow,
    QDialog,
    QMenu,
    QObject,
    QSystemTrayIcon,
    qconnect,
)

if __package__:
    from . import app_theme, i18n
else:
    import app_theme
    import i18n

CLOSE_EXIT = "exit"
CLOSE_TRAY = "tray"

_state: dict[str, Any] = {
    "mw": None,
    "get_policy": None,
    "filter": None,
    "tray": None,
    "menu": None,
    "act_open": None,
    "act_exit": None,
    "hidden_others": [],
    "quitting": False,
    "hinted": False,
}


def normalize_policy(value: Any) -> str:
    return CLOSE_TRAY if str(value or "").strip().lower() == CLOSE_TRAY else CLOSE_EXIT


def _policy() -> str:
    fn = _state.get("get_policy")
    try:
        return normalize_policy(fn() if callable(fn) else CLOSE_EXIT)
    except Exception:
        return CLOSE_EXIT


def tray_available() -> bool:
    try:
        return bool(QSystemTrayIcon.isSystemTrayAvailable())
    except Exception:
        return False


def _retranslate() -> None:
    act_open, act_exit, tray = _state.get("act_open"), _state.get("act_exit"), _state.get("tray")
    try:
        if act_open is not None:
            act_open.setText(app_theme.qt_text(i18n.tr("tray_open")))
        if act_exit is not None:
            act_exit.setText(app_theme.qt_text(i18n.tr("tray_exit")))
        if tray is not None:
            tray.setToolTip("Antiempty Desk")
    except Exception:
        pass


def _ensure_tray() -> Any:
    tray = _state.get("tray")
    if tray is not None:
        return tray
    mw = _state.get("mw")
    if mw is None or not tray_available():
        return None
    try:
        tray = QSystemTrayIcon(app_theme.get_app_icon(), mw)
        menu = QMenu()
        act_open = QAction("", menu)
        act_exit = QAction("", menu)
        qconnect(act_open.triggered, restore_main_window)
        qconnect(act_exit.triggered, quit_app)
        menu.addAction(act_open)
        menu.addSeparator()
        menu.addAction(act_exit)
        try:
            app_theme.apply_popup_menu_theme(menu)
        except Exception:
            pass
        tray.setContextMenu(menu)

        def _on_activated(reason: Any) -> None:
            if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
                restore_main_window()

        qconnect(tray.activated, _on_activated)
        qconnect(menu.aboutToShow, _retranslate)
        _state.update(tray=tray, menu=menu, act_open=act_open, act_exit=act_exit)
        _retranslate()
        return tray
    except Exception:
        return None


def refresh_theme() -> None:
    menu = _state.get("menu")
    if menu is not None:
        try:
            app_theme.apply_popup_menu_theme(menu)
        except RuntimeError:
            pass


def _restore_exit_policy() -> None:
    original = _state.pop("last_window_policy", None)
    if original is not None:
        QApplication.setQuitOnLastWindowClosed(original)


def refresh() -> None:
    """Show/hide the tray icon to match the current ``close_action`` setting (call after saving settings)."""
    if _state.get("mw") is None:
        return
    if _policy() == CLOSE_TRAY:
        tray = _ensure_tray()
        if tray is not None:
            _retranslate()
            tray.show()
    else:
        tray = _state.get("tray")
        if tray is not None:
            tray.hide()
        # Window is hidden but policy changed to "exit": never strand an invisible app.
        mw = _state.get("mw")
        try:
            if mw is not None and not mw.isVisible() and "last_window_policy" in _state:
                restore_main_window()
        except Exception:
            pass


def hide_to_tray() -> bool:
    mw = _state.get("mw")
    tray = _ensure_tray()
    if mw is None or tray is None:
        return False
    try:
        tray.show()
        _retranslate()
        hidden: list[Any] = []
        for w in QApplication.topLevelWidgets():
            try:
                if w is mw or not w.isVisible() or w.isModal():
                    continue
                if isinstance(w, (QMainWindow, QDialog)):
                    w.hide()
                    hidden.append(w)
            except Exception:
                continue
        _state["hidden_others"] = hidden
        try:
            _state.setdefault("last_window_policy", QApplication.quitOnLastWindowClosed())
            QApplication.setQuitOnLastWindowClosed(False)
        except Exception:
            pass
        mw.hide()
        if not _state.get("hinted"):
            _state["hinted"] = True
            try:
                tray.showMessage(
                    "Antiempty Desk",
                    i18n.tr("tray_hint"),
                    QSystemTrayIcon.MessageIcon.Information,
                    4000,
                )
            except Exception:
                pass
        return True
    except Exception:
        return False


def restore_main_window() -> None:
    mw = _state.get("mw")
    if mw is None:
        return
    try:
        if not mw.isVisible():
            mw.show()
        if mw.isMinimized():
            mw.showNormal()
        _restore_exit_policy()
        mw.raise_()
        mw.activateWindow()
        for w in _state.get("hidden_others") or []:
            try:
                w.show()
            except Exception:
                pass
        _state["hidden_others"] = []
    except Exception:
        pass


def quit_app() -> None:
    """Really quit (goes through Anki's normal close path: sync, backup, collection close)."""
    mw = _state.get("mw")
    if mw is None or _state["quitting"]:
        return
    _state["quitting"] = True
    tray = _state.get("tray")
    try:
        if tray is not None:
            tray.hide()
    except Exception:
        pass
    try:
        restore_main_window()
        if mw.close():
            return
    except RuntimeError:
        pass
    # A cancelled close must leave a reachable window and working tray.
    _state["quitting"] = False
    refresh()


class _CloseFilter(QObject):
    def eventFilter(self, obj: Any, ev: Any) -> bool:  # noqa: N802
        try:
            mw = _state.get("mw")
            if obj is not mw or ev.type() != QEvent.Type.Close:
                return False
            if _state.get("quitting") or _policy() != CLOSE_TRAY:
                return False
            # Only intercept the title-bar close button; programmatic mw.close() (File → Exit) quits normally.
            if not ev.spontaneous():
                return False
            if getattr(mw, "col", None) is None:
                return False
            qapp = QApplication.instance()
            saving = getattr(qapp, "isSavingSession", None)
            if callable(saving) and saving():
                return False
            if hide_to_tray():
                ev.ignore()
                return True
        except Exception:
            pass
        return False


def install(mw_obj: Any, get_policy: Callable[[], str]) -> None:
    if mw_obj is None or _state.get("filter") is not None:
        return
    _state["mw"] = mw_obj
    _state["get_policy"] = get_policy
    flt = _CloseFilter(mw_obj)
    mw_obj.installEventFilter(flt)
    _state["filter"] = flt
    refresh()
