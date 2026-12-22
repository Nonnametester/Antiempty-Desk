"""Unified Light/Dark web & Qt dialog UI theme for Anki 26.11."""

from __future__ import annotations

import base64
from functools import cache
import html
import json
import os
from contextlib import contextmanager
import re
from typing import Any

if __package__:
    from . import i18n
else:
    import i18n

_ICONS: dict[str, str] = {
    "check": '<polyline points="20 6 9 17 4 12"></polyline>',
    "play": '<polygon points="6 4 20 12 6 20 6 4"></polygon>',
    "fast_forward": '<polygon points="13 19 22 12 13 5 13 19"></polygon><polygon points="2 19 11 12 2 5 2 19"></polygon>',
    "plus": '<line x1="12" y1="5" x2="12" y2="19"></line><line x1="5" y1="12" x2="19" y2="12"></line>',
    "layers": '<polygon points="12 2 2 7 12 12 22 7 12 2"></polygon><polyline points="2 17 12 22 22 17"></polyline><polyline points="2 12 12 17 22 12"></polyline>',
    "bookmark": '<path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"></path>',
    "sliders": '<line x1="4" y1="21" x2="4" y2="14"></line><line x1="4" y1="10" x2="4" y2="3"></line><line x1="12" y1="21" x2="12" y2="12"></line><line x1="12" y1="8" x2="12" y2="3"></line><line x1="20" y1="21" x2="20" y2="16"></line><line x1="20" y1="12" x2="20" y2="3"></line><line x1="1" y1="14" x2="7" y2="14"></line><line x1="9" y1="8" x2="15" y2="8"></line><line x1="17" y1="16" x2="23" y2="16"></line>',
    "flame": '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z"></path>',
    "target": '<circle cx="12" cy="12" r="10"></circle><circle cx="12" cy="12" r="6"></circle><circle cx="12" cy="12" r="2"></circle>',
    "bar_chart": '<line x1="18" y1="20" x2="18" y2="10"></line><line x1="12" y1="20" x2="12" y2="4"></line><line x1="6" y1="20" x2="6" y2="14"></line>',
    "home": '<path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"></path><polyline points="9 22 9 12 15 12 15 22"></polyline>',
    "shuffle": '<polyline points="16 3 21 3 21 8"></polyline><line x1="4" y1="20" x2="21" y2="3"></line><polyline points="21 16 21 21 16 21"></polyline><line x1="15" y1="15" x2="21" y2="21"></line><line x1="4" y1="4" x2="9" y2="9"></line>',
    "rotate_ccw": '<polyline points="1 4 1 10 7 10"></polyline><path d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10"></path>',
    "pause": '<rect x="6" y="4" width="4" height="16"></rect><rect x="14" y="4" width="4" height="16"></rect>',
    "calendar": '<rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect><line x1="16" y1="2" x2="16" y2="6"></line><line x1="8" y1="2" x2="8" y2="6"></line><line x1="3" y1="10" x2="21" y2="10"></line>',
    "book": '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"></path><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"></path>',
    "sparkles": '<path d="M12 3l1.9 4.7L19 9l-5.1 1.3L12 15l-1.9-4.7L5 9l5.1-1.3z"></path>',
    "check_square": '<polyline points="9 11 12 14 22 4"></polyline><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"></path>',
    "compass": '<circle cx="12" cy="12" r="10"></circle><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"></polygon>',
    "file_text": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline><line x1="16" y1="13" x2="8" y2="13"></line><line x1="16" y1="17" x2="8" y2="17"></line>',
    "download": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path><polyline points="7 10 12 15 17 10"></polyline><line x1="12" y1="15" x2="12" y2="3"></line>',
    "volume": '<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"></polygon><path d="M15.54 8.46a5 5 0 0 1 0 7.07"></path><path d="M19.07 4.93a10 10 0 0 1 0 14.14"></path>',
}


def svg_icon(name: str, size: int = 14) -> str:
    """Return a crisp monochrome Lucide-style inline SVG icon."""
    body = _ICONS.get(name, "")
    if not body:
        return ""
    return (
        f'<svg class="sq-ico" width="{int(size)}" height="{int(size)}" viewBox="0 0 24 24" '
        'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
        f'stroke-linejoin="round" aria-hidden="true">{body}</svg>'
    )


_HOLIDAY_THEME_ENABLED: bool = True


def is_holiday_theme_enabled() -> bool:
    """Return whether the seasonal holiday theme (Christmas) is currently enabled."""
    return bool(_HOLIDAY_THEME_ENABLED)


def set_holiday_theme_enabled(enabled: bool) -> None:
    """Update the in-process seasonal holiday theme flag."""
    global _HOLIDAY_THEME_ENABLED
    _HOLIDAY_THEME_ENABLED = bool(enabled)


@cache
def _holiday_png_data_uri(filename: str) -> str:
    """Load a bundled transparent holiday PNG as a cached base64 data URI."""
    try:
        p = os.path.join(os.path.dirname(__file__), filename)
        if os.path.isfile(p):
            with open(p, "rb") as fh:
                b64 = base64.b64encode(fh.read()).decode("ascii")
            return f"data:image/png;base64,{b64}"
    except Exception:
        pass
    return ""


HOLIDAY_CSS = """
<style id="sequoia-holiday-css">
.sq-holiday-wreath-wrap {
  display: flex;
  justify-content: center;
  align-items: center;
  margin: 0 auto 8px;
  pointer-events: none;
  user-select: none;
}
.sq-holiday-wreath-wrap img {
  width: 76px;
  height: 79px;
  display: block;
  object-fit: contain;
}
:root.night-mode .sq-holiday-wreath-wrap img,
.nightMode .sq-holiday-wreath-wrap img {
  filter: drop-shadow(0 2px 10px rgba(251, 191, 36, 0.16));
}
.sq-holiday-greet {
  display: inline-block;
  margin-inline-start: 6px;
  color: #c24141;
  font-weight: 600;
}
:root.night-mode .sq-holiday-greet,
.nightMode .sq-holiday-greet {
  color: #f0b254;
}
</style>
"""


def render_holiday_corner_html(enabled: bool | None = None) -> str:
    """Corner ornament is rendered via the native Qt top-right main-window overlay."""
    return ""


def render_holiday_holly_html(enabled: bool | None = None) -> str:
    """Study cards stay clean and distraction-free; no overlapping corner sticker."""
    return ""


def render_holiday_wreath_html(enabled: bool | None = None) -> str:
    """Render the high-res transparent Christmas wreath for the Daily Study Complete card."""
    if not (is_holiday_theme_enabled() if enabled is None else bool(enabled)):
        return ""
    uri = _holiday_png_data_uri("holiday_wreath.png")
    if not uri:
        return ""
    return (
        '<div class="sq-holiday-wreath-wrap" aria-hidden="true">'
        f'<img src="{uri}" alt="">'
        '</div>'
    )


_HOLIDAY_CORNER_PM_CACHE: Any = None


def _get_holiday_corner_pixmap() -> Any:
    global _HOLIDAY_CORNER_PM_CACHE
    try:
        from aqt.qt import QPixmap

        if _HOLIDAY_CORNER_PM_CACHE is not None and not _HOLIDAY_CORNER_PM_CACHE.isNull():
            return _HOLIDAY_CORNER_PM_CACHE
        p = os.path.join(os.path.dirname(__file__), "holiday_corner.png")
        if os.path.isfile(p):
            pm = QPixmap(p)
            if not pm.isNull():
                _HOLIDAY_CORNER_PM_CACHE = pm
                return pm
    except Exception:
        pass
    return None


@cache
def _holiday_overlay_filter_type():
    from aqt.qt import QEvent, QObject

    class _HolidayOverlayFilter(QObject):
        def eventFilter(self, obj, event):
            try:
                et = event.type()
                if et in (QEvent.Type.Resize, QEvent.Type.Show):
                    _position_holiday_overlay(obj)
            except Exception:
                pass
            return False

    return _HolidayOverlayFilter


def _position_holiday_overlay(mw_obj: Any) -> None:
    try:
        from aqt.qt import Qt, QTransform

        lbl = getattr(mw_obj, "_sq_holiday_overlay", None)
        if lbl is None:
            return
        if not is_holiday_theme_enabled():
            lbl.hide()
            return
        pm = _get_holiday_corner_pixmap()
        if pm is None or pm.isNull():
            lbl.hide()
            return
        mw_w = int(mw_obj.width() or 0)
        if mw_w < 320:
            lbl.hide()
            return
        # Compact crisp sizing tucked tightly in the top-right title/toolbar whitespace
        target_w = 104 if mw_w >= 680 else 80
        target_h = max(40, int(round(target_w * pm.height() / max(1, pm.width()))))
        rtl = i18n.is_rtl()
        dpr = float(mw_obj.devicePixelRatioF() if hasattr(mw_obj, "devicePixelRatioF") else 1.0) or 1.0
        cache_key = (target_w, target_h, rtl, round(dpr, 2))
        if getattr(lbl, "_sq_pm_key", None) != cache_key:
            src_pm = pm.transformed(QTransform().scale(-1, 1)) if rtl else pm
            scaled = src_pm.scaled(
                int(round(target_w * dpr)),
                int(round(target_h * dpr)),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            scaled.setDevicePixelRatio(dpr)
            lbl.setPixmap(scaled)
            lbl._sq_pm_key = cache_key  # type: ignore[attr-defined]
        y_off = 0
        try:
            mb = mw_obj.menuBar() if hasattr(mw_obj, "menuBar") else None
            if mb is not None and mb.isVisible():
                y_off = int(mb.height() or 0)
        except Exception:
            y_off = 0
        x_pos = 0 if rtl else max(0, mw_w - target_w)
        lbl.setGeometry(x_pos, y_off, target_w, target_h)
        lbl.show()
        lbl.raise_()
    except Exception:
        pass


def sync_holiday_corner_overlay(mw_obj: Any) -> None:
    """Attach or update the mouse-transparent Christmas corner overlay on the main window."""
    if mw_obj is None:
        return
    try:
        from aqt.qt import QLabel, Qt

        lbl = getattr(mw_obj, "_sq_holiday_overlay", None)
        if not is_holiday_theme_enabled():
            if lbl is not None:
                lbl.hide()
            return
        if lbl is None:
            lbl = QLabel(mw_obj)
            lbl.setObjectName("sqHolidayCornerOverlay")
            lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            lbl.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
            lbl.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
            lbl.setStyleSheet("background: transparent; border: none;")
            lbl.setScaledContents(False)
            mw_obj._sq_holiday_overlay = lbl  # type: ignore[attr-defined]
            if getattr(mw_obj, "_sq_holiday_overlay_filter", None) is None:
                flt = _holiday_overlay_filter_type()(mw_obj)
                mw_obj.installEventFilter(flt)
                mw_obj._sq_holiday_overlay_filter = flt  # type: ignore[attr-defined]
        _position_holiday_overlay(mw_obj)
    except Exception:
        pass


MODE_META: dict[str, dict[str, str]] = {
    "syllable": {
        "short": "音节",
        "name": "音节拼写",
        "color": "#2563eb",
        "dark": "#f0a33b",
        "soft": "rgba(37, 99, 235, 0.09)",
        "dark_soft": "rgba(240, 163, 59, 0.11)",
        "desc": "主力背词 / 新词首选 · 听音按音节拼写记词形",
    },
    "blind": {
        "short": "盲拼",
        "name": "纯盲拼",
        "color": "#6366f1",
        "dark": "#c88e58",
        "soft": "rgba(99, 102, 241, 0.09)",
        "dark_soft": "rgba(200, 142, 88, 0.11)",
        "desc": "错词回炉 / 深度验收 · 隐藏提示纯听写",
    },
    "shadow": {
        "short": "跟打",
        "name": "看词跟打",
        "color": "#0d9488",
        "dark": "#6ea586",
        "soft": "rgba(13, 148, 136, 0.09)",
        "dark_soft": "rgba(110, 165, 134, 0.11)",
        "desc": "长难词入门 · 对照原词逐音节建立手感",
    },
    "listen": {
        "short": "盲听",
        "name": "纯盲听",
        "color": "#d97706",
        "dark": "#d99748",
        "soft": "rgba(217, 119, 6, 0.10)",
        "dark_soft": "rgba(217, 151, 72, 0.11)",
        "desc": "熟词复习 / 提前复习 · 隐藏词形纯练听力反应",
    },
    "off": {
        "short": "极速",
        "name": "极速听读",
        "color": "#475569",
        "dark": "#9599a3",
        "soft": "rgba(71, 85, 105, 0.09)",
        "dark_soft": "rgba(149, 153, 163, 0.11)",
        "desc": "日常刷词 / 口语短语 · 关闭拼写自由速刷",
    },
}


MODE_META["context"] = {"color":"#a33862", "dark":"#ffadc8",
                        "soft":"rgba(184,55,104,.09)", "dark_soft":"rgba(255,149,187,.12)", "short":"语境", "name":"语境填空", "desc":"根据例句填写原词"}


def get_mode_meta(mode: str, lang: str | None = None) -> dict[str, str]:
    """Return palette + localized labels for a study mode."""
    eff = mode if mode in MODE_META else "syllable"
    base = dict(MODE_META[eff])
    base["short"] = i18n.tr(f"mode_{eff}_short", lang=lang)
    base["name"] = i18n.tr(f"mode_{eff}_name", lang=lang)
    base["desc"] = i18n.tr(f"mode_{eff}_desc", lang=lang)
    return base

_toast_widget: Any = None
_toast_card: Any = None
_toast_timer: Any = None
_toast_dot: Any = None
_toast_lbl: Any = None


def show_toast(
    message: str,
    period: int = 2000,
    kind: str = "info",
    parent: Any = None,
) -> Any:
    """Display a modern frameless floating Toast pill (replacing Anki's native yellow tooltip)."""
    global _toast_widget, _toast_card, _toast_timer, _toast_dot, _toast_lbl
    if not message:
        return None
    try:
        from aqt import mw
        from aqt.qt import QApplication, QFrame, QHBoxLayout, QLabel, QTimer, QVBoxLayout, QWidget, Qt
    except Exception:
        return None

    app = QApplication.instance()
    if app is None:
        return None

    anchor = parent or mw
    night = is_night_mode()
    dot_colors = {
        "success": "#6ea586" if night else "#4ade80",
        "warn": "#f0b265" if night else "#fbbf24",
        "error": "#e07b72" if night else "#f87171",
        "info": "#f0a33b" if night else "#60a5fa",
    }
    dot_c = dot_colors.get(kind, "#f0a33b" if night else "#60a5fa")
    bg_c = "#25272a" if night else "#1e293b"
    bd_c = "#3a3d44" if night else "#334155"
    fg_c = "#f8fafc"

    try:
        if _toast_widget is None:
            w = QWidget(None)
            w.setWindowFlags(
                Qt.WindowType.ToolTip
                | Qt.WindowType.FramelessWindowHint
                | Qt.WindowType.WindowStaysOnTopHint
                | Qt.WindowType.NoDropShadowWindowHint
            )
            w.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
            w.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
            w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            w.setStyleSheet("background: transparent;")
            outer = QVBoxLayout(w)
            outer.setContentsMargins(0, 0, 0, 0)
            card = QFrame(w)
            card.setObjectName("sqToastCard")
            outer.addWidget(card)
            lay = QHBoxLayout(card)
            lay.setContentsMargins(14, 9, 16, 9)
            lay.setSpacing(8)
            dot = QLabel(card)
            dot.setFixedSize(8, 8)
            lbl = QLabel(card)
            lbl.setWordWrap(False)
            lay.addWidget(dot)
            lay.addWidget(lbl)
            _toast_widget = w
            _toast_card = card
            _toast_dot = dot
            _toast_lbl = lbl

        if _toast_timer is None:
            _toast_timer = QTimer()
            _toast_timer.setSingleShot(True)
            _toast_timer.timeout.connect(lambda: _toast_widget.hide() if _toast_widget else None)
        else:
            _toast_timer.stop()

        _toast_widget.setLayoutDirection(
            Qt.LayoutDirection.RightToLeft if i18n.is_rtl() else Qt.LayoutDirection.LeftToRight
        )
        _toast_card.setStyleSheet(
            f"QFrame#sqToastCard {{ background-color: {bg_c}; border: 1px solid {bd_c}; border-radius: 10px; }}"
        )
        _toast_dot.setStyleSheet(
            f"background-color: {dot_c}; border-radius: 4px; border: none;"
        )
        _toast_lbl.setStyleSheet(
            f'color: {fg_c}; background: transparent; border: none; '
            'font-family: "Segoe UI Variable", "Segoe UI", "Microsoft YaHei UI", sans-serif; '
            'font-size: 12.5px; font-weight: 600;'
        )
        msg_txt = str(message)
        _toast_lbl.setWordWrap(len(msg_txt) > 42)
        _toast_lbl.setMaximumWidth(460 if len(msg_txt) > 42 else 16777215)
        _toast_lbl.setText(msg_txt)
        _toast_lbl.adjustSize()
        _toast_widget.adjustSize()

        tw = _toast_widget.width()
        th = _toast_widget.height()
        if anchor is not None and hasattr(anchor, "frameGeometry") and hasattr(anchor, "isVisible") and anchor.isVisible():
            geo = anchor.frameGeometry()
            x = geo.x() + (geo.width() - tw) // 2
            y = geo.y() + geo.height() - th - 48
            scr = anchor.screen() if hasattr(anchor, "screen") else app.primaryScreen()
        else:
            scr = app.primaryScreen()
            sgeo = scr.availableGeometry() if scr is not None else None
            x = (sgeo.x() + (sgeo.width() - tw) // 2) if sgeo is not None else 200
            y = (sgeo.y() + sgeo.height() - th - 60) if sgeo is not None else 200
        if scr is not None:
            sgeo = scr.availableGeometry()
            x = max(sgeo.left() + 12, min(sgeo.right() - tw - 12, x))
            y = max(sgeo.top() + 12, min(sgeo.bottom() - th - 12, y))
        _toast_widget.move(int(x), int(y))
        _toast_widget.show()
        _toast_widget.raise_()
        _toast_timer.start(max(600, int(period)))
        return _toast_widget
    except Exception:
        return None

TOOLBAR_CSS = """
<style id="sequoia-toolbar-css">
:root {
  --canvas: #f3f5f9 !important;
  --canvas-elevated: #ffffff !important;
  --sq-bg: #f3f5f9;
  --sq-card: #ffffff;
  --sq-border: #e2e8f0;
  --sq-text: #0f172a;
  --sq-muted: #475569;
  --sq-accent: #2563eb;
  --sq-accent-soft: rgba(37, 99, 235, 0.10);
}
:root.night-mode,
.nightMode {
  --canvas: #1c1d1f !important;
  --canvas-elevated: #25272a !important;
  --sq-bg: #1c1d1f;
  --sq-card: #25272a;
  --sq-border: #3a3d44;
  --sq-text: #eceef1;
  --sq-muted: #9599a3;
  --sq-accent: #f0a33b;
  --sq-accent-soft: rgba(240, 163, 59, 0.14);
}
html {
  background: var(--sq-bg) !important;
  margin: 0 !important;
  padding: 0 !important;
}
html, body, .header {
  background: var(--sq-bg) !important;
  border: none !important;
  box-shadow: none !important;
  font-family: "Segoe UI Variable", "Segoe UI", "Microsoft YaHei UI", -apple-system, sans-serif !important;
}
body, body.fancy {
  margin: 0 !important;
  padding: 2px 10px 2px !important;
  background: var(--sq-bg) !important;
}
.header {
  border-bottom: none !important;
  align-items: center !important;
}
body.fancy .toolbar,
body.fancy:not(.flat) .toolbar,
body.fancy:not(.flat) .toolbar:hover {
  border-radius: 0 !important;
  border: none !important;
  background: transparent !important;
  box-shadow: none !important;
  padding: 1px 0 !important;
  display: inline-flex !important;
  align-items: center !important;
  gap: 4px !important;
  backdrop-filter: none !important;
  -webkit-backdrop-filter: none !important;
}
.hitem,
body.fancy .hitem,
body.fancy:not(.flat) .hitem,
body.fancy .hitem:first-child,
body.fancy .hitem:last-child {
  display: inline-flex !important;
  align-items: center !important;
  padding: 3px 10px !important;
  border: 1px solid transparent !important;
  border-radius: 7px !important;
  font-size: 12.5px !important;
  font-weight: 600 !important;
  line-height: 1.35 !important;
  color: var(--sq-muted) !important;
  background: transparent !important;
  box-shadow: none !important;
  text-decoration: none !important;
  transition: background-color 0.14s ease, color 0.14s ease, border-color 0.14s ease !important;
}
.hitem svg,
.hitem img {
  margin-inline-start: 4px !important;
  opacity: 0.72;
  vertical-align: -2px;
}
.hitem.sq-nav-active,
.hitem.sq-nav-active:hover,
body.fancy .hitem.sq-nav-active:hover {
  background: var(--sq-card) !important;
  border-color: var(--sq-border) !important;
  color: var(--sq-accent) !important;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05) !important;
}
.hitem.sq-nav-back,
body.fancy .hitem.sq-nav-back,
body.fancy:not(.flat) .hitem.sq-nav-back {
  background: var(--sq-accent-soft) !important;
  border-color: transparent !important;
  color: var(--sq-accent) !important;
}
.hitem.sq-nav-back:hover,
body.fancy .hitem.sq-nav-back:hover {
  border-color: var(--sq-accent) !important;
  background: var(--sq-accent-soft) !important;
  color: var(--sq-accent) !important;
}
.hitem:hover,
body.fancy .hitem:hover,
body.fancy:not(.flat) .hitem:hover {
  border-color: transparent !important;
  background: var(--sq-accent-soft) !important;
  color: var(--sq-accent) !important;
  text-decoration: none !important;
}
.hitem:active,
body.fancy .hitem:active {
  background: var(--sq-accent-soft) !important;
  box-shadow: none !important;
}
@media (max-width: 560px) {
  body, body.fancy {
    padding: 3px 6px 5px !important;
  }
  .hitem,
  body.fancy .hitem,
  body.fancy:not(.flat) .hitem,
  body.fancy .hitem:first-child,
  body.fancy .hitem:last-child {
    padding: 3px 9px !important;
    font-size: 12px !important;
  }
}
</style>
"""

DECK_BOTTOM_CSS = """
<style id="sequoia-deckbottom-css">
:root {
  --canvas: #f3f5f9 !important;
  --canvas-elevated: #ffffff !important;
  --sq-bg: #f3f5f9;
  --sq-card: #ffffff;
  --sq-border: #e2e8f0;
  --sq-text: #0f172a;
  --sq-muted: #64748b;
  --sq-accent: #2563eb;
  --sq-accent-soft: rgba(37, 99, 235, 0.08);
}
:root.night-mode,
.nightMode {
  --canvas: #1c1d1f !important;
  --canvas-elevated: #25272a !important;
  --sq-bg: #1c1d1f;
  --sq-card: #25272a;
  --sq-border: #3a3d44;
  --sq-text: #eceef1;
  --sq-muted: #9599a3;
  --sq-accent: #f0a33b;
  --sq-accent-soft: rgba(240, 163, 59, 0.14);
}
html, body, #outer {
  background: var(--sq-bg) !important;
  margin: 0 !important;
  font-family: "Segoe UI Variable", "Segoe UI", "Microsoft YaHei UI", -apple-system, sans-serif !important;
}
html {
  padding: 0 !important;
  border-top: 1px solid var(--sq-border) !important;
}
body, #outer {
  border-top: none !important;
}
#header {
  padding: 2px 0 !important;
}
.sq-bot-wrap {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  flex-wrap: nowrap;
  max-width: 100%;
  overflow-x: auto;
  scrollbar-width: none;
}
.sq-bot-wrap::-webkit-scrollbar {
  display: none;
}
button.sq-bot-toggle,
.fancy button.sq-bot-toggle,
.isWin button.sq-bot-toggle,
button.sq-bot-toggle:hover,
.fancy button.sq-bot-toggle:hover,
button.sq-bot-toggle:active,
.fancy button.sq-bot-toggle:active,
.sq-bot-group button,
.fancy .sq-bot-group button,
.isWin .sq-bot-group button,
.sq-bot-group button:hover,
.fancy .sq-bot-group button:hover,
.sq-bot-group button:active,
.fancy .sq-bot-group button:active {
  margin: 0 !important;
  box-shadow: none !important;
  background-image: none !important;
  transform: none !important;
  outline: none !important;
}
.sq-bot-toggle,
.fancy button.sq-bot-toggle {
  appearance: none !important;
  -webkit-appearance: none !important;
  border: 1px solid transparent !important;
  background: transparent !important;
  color: var(--sq-muted) !important;
  font-size: 12px !important;
  font-weight: 600 !important;
  line-height: 1.4 !important;
  padding: 4px 10px !important;
  border-radius: 999px !important;
  white-space: nowrap !important;
  flex-shrink: 0 !important;
  cursor: pointer;
  transition: background-color 0.14s ease, color 0.14s ease;
}
.sq-bot-toggle:hover,
.fancy button.sq-bot-toggle:hover {
  border-color: transparent !important;
  background: var(--sq-accent-soft) !important;
  color: var(--sq-accent) !important;
}
.sq-bot-group {
  display: none;
  align-items: center;
  gap: 6px;
}
.sq-bot-group.open {
  display: inline-flex;
}
.sq-bot-group button,
.fancy .sq-bot-group button {
  appearance: none !important;
  -webkit-appearance: none !important;
  border-radius: 8px !important;
  padding: 4px 12px !important;
  font-size: 12px !important;
  font-weight: 600 !important;
  line-height: 1.4 !important;
  white-space: nowrap !important;
  flex-shrink: 0 !important;
  border: 1px solid var(--sq-border) !important;
  background: var(--sq-card) !important;
  color: var(--sq-text) !important;
  transition: border-color 0.14s ease, color 0.14s ease, background-color 0.14s ease !important;
}
.sq-bot-group button:hover,
.fancy .sq-bot-group button:hover {
  border-color: var(--sq-accent) !important;
  color: var(--sq-accent) !important;
  background: var(--sq-accent-soft) !important;
}
</style>
"""

DECK_BROWSER_CSS = """
<style id="sequoia-deckbrowser-css">
:root {
  --canvas: #f3f5f9 !important;
  --canvas-elevated: #ffffff !important;
  --sq-bg: #f3f5f9;
  --sq-card: #ffffff;
  --sq-surface-2: #f8fafc;
  --sq-border: #e2e8f0;
  --sq-hover: #f1f5f9;
  --sq-current: rgba(37, 99, 235, 0.045);
  --sq-text: #0f172a;
  --sq-muted: #64748b;
  --sq-accent: #2563eb;
  --sq-accent-soft: rgba(37, 99, 235, 0.10);
  --sq-rose: #dc2626;
  --sq-rose-soft: rgba(220, 38, 38, 0.10);
  --sq-green: #16a34a;
  --sq-green-soft: rgba(22, 163, 74, 0.11);
  --sq-shadow: 0 4px 18px rgba(15, 23, 42, 0.045);
  --sq-w: min(740px, calc(100vw - 28px));
}
:root.night-mode,
.nightMode {
  --canvas: #1c1d1f !important;
  --canvas-elevated: #25272a !important;
  --sq-bg: #1c1d1f;
  --sq-card: #25272a;
  --sq-surface-2: #2e3035;
  --sq-border: #3a3d44;
  --sq-hover: #33363c;
  --sq-current: rgba(240, 163, 59, 0.08);
  --sq-text: #eceef1;
  --sq-muted: #9599a3;
  --sq-accent: #f0a33b;
  --sq-accent-soft: rgba(240, 163, 59, 0.14);
  --sq-rose: #e07b72;
  --sq-rose-soft: rgba(224, 123, 114, 0.15);
  --sq-green: #6ea586;
  --sq-green-soft: rgba(110, 165, 134, 0.14);
  --sq-shadow: 0 6px 24px rgba(0, 0, 0, 0.34);
}
*, *::before, *::after {
  box-sizing: border-box;
}
::-webkit-scrollbar { width: 8px; height: 8px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: var(--sq-border); border-radius: 4px; }
::-webkit-scrollbar-thumb:hover { background: var(--sq-muted); }
.sq-ico {
  display: inline-block;
  flex-shrink: 0;
  vertical-align: -2px;
}
html {
  background: var(--sq-bg) !important;
  margin: 0 !important;
  padding: 0 !important;
  overflow-x: hidden !important;
}
body {
  background: var(--sq-bg) !important;
  color: var(--sq-text);
  font-family: "Segoe UI Variable", "Segoe UI", "Microsoft YaHei UI", -apple-system, sans-serif !important;
  margin: 0 !important;
  padding: 6px 0 18px !important;
  overflow-x: hidden !important;
}
/* Defeat Anki webview.css global button / .fancy button hover growth & margins */
button[class^="sq-"], button[class*=" sq-"],
.fancy button[class^="sq-"], .fancy button[class*=" sq-"],
.isWin button[class^="sq-"], .isWin button[class*=" sq-"],
button[class^="sq-"]:hover, button[class*=" sq-"]:hover,
.fancy button[class^="sq-"]:hover, .fancy button[class*=" sq-"]:hover,
button[class^="sq-"]:active, button[class*=" sq-"]:active,
.fancy button[class^="sq-"]:active, .fancy button[class*=" sq-"]:active {
  margin: 0 !important;
  box-shadow: none !important;
  background-image: none !important;
  transform: none !important;
  outline: none !important;
}
.sq-home-bar {
  width: var(--sq-w);
  max-width: 740px;
  margin: 4px auto 12px;
  padding: 8px 14px;
  background: var(--sq-card);
  border: 1px solid var(--sq-border);
  border-radius: 14px;
  box-shadow: var(--sq-shadow);
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.sq-home-left, .sq-home-right {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}
.sq-brand {
  font-size: 14px;
  line-height: 1;
  color: var(--sq-muted);
  margin-right: 2px;
}
.sq-seg {
  display: inline-flex;
  align-items: center;
  background: var(--sq-bg);
  border: 1px solid var(--sq-border);
  border-radius: 9px;
  padding: 2px;
  gap: 2px;
}
.sq-seg-btn,
.fancy button.sq-seg-btn {
  appearance: none !important;
  -webkit-appearance: none !important;
  border: 1px solid transparent !important;
  background: transparent !important;
  color: var(--sq-muted) !important;
  font-size: 12.5px !important;
  font-weight: 600 !important;
  line-height: 1.4 !important;
  padding: 4px 11px !important;
  border-radius: 7px !important;
  cursor: pointer;
  white-space: nowrap;
  transition: background-color 0.14s ease, color 0.14s ease, border-color 0.14s ease;
}
.sq-seg-btn:hover,
.fancy button.sq-seg-btn:hover {
  border-color: transparent !important;
  background: var(--sq-hover) !important;
  color: var(--sq-text) !important;
}
.sq-seg-btn.active,
.sq-seg-btn.active:hover,
.fancy button.sq-seg-btn.active,
.fancy button.sq-seg-btn.active:hover {
  border-color: var(--sq-accent) !important;
  background: var(--sq-accent) !important;
  color: #ffffff !important;
  box-shadow: 0 2px 6px rgba(37, 99, 235, 0.22) !important;
}
.sq-seg-btn.active[data-mode="blind"],
.sq-seg-btn.active[data-mode="blind"]:hover,
.fancy button.sq-seg-btn.active[data-mode="blind"],
.fancy button.sq-seg-btn.active[data-mode="blind"]:hover {
  border-color: #6366f1 !important;
  background: #6366f1 !important;
  box-shadow: 0 2px 6px rgba(99, 102, 241, 0.24) !important;
}
.sq-seg-btn.active[data-mode="shadow"],
.sq-seg-btn.active[data-mode="shadow"]:hover,
.fancy button.sq-seg-btn.active[data-mode="shadow"],
.fancy button.sq-seg-btn.active[data-mode="shadow"]:hover {
  border-color: #0d9488 !important;
  background: #0d9488 !important;
  box-shadow: 0 2px 6px rgba(13, 148, 136, 0.24) !important;
}
.sq-seg-btn.active[data-mode="listen"],
.sq-seg-btn.active[data-mode="listen"]:hover,
.fancy button.sq-seg-btn.active[data-mode="listen"],
.fancy button.sq-seg-btn.active[data-mode="listen"]:hover {
  border-color: #d97706 !important;
  background: #d97706 !important;
  box-shadow: 0 2px 6px rgba(217, 119, 6, 0.24) !important;
}
.sq-seg-btn.active[data-mode="off"],
.sq-seg-btn.active[data-mode="off"]:hover,
.fancy button.sq-seg-btn.active[data-mode="off"],
.fancy button.sq-seg-btn.active[data-mode="off"]:hover {
  border-color: #475569 !important;
  background: #475569 !important;
  box-shadow: 0 2px 6px rgba(71, 85, 105, 0.22) !important;
}
:root.night-mode .sq-seg-btn.active,
:root.night-mode .sq-seg-btn.active:hover,
:root.night-mode .fancy button.sq-seg-btn.active,
:root.night-mode .fancy button.sq-seg-btn.active:hover,
.nightMode .sq-seg-btn.active,
.nightMode .sq-seg-btn.active:hover,
.nightMode.fancy button.sq-seg-btn.active,
.nightMode.fancy button.sq-seg-btn.active:hover {
  border-color: #c97e2c !important;
  background: #c97e2c !important;
  box-shadow: 0 2px 6px rgba(201, 126, 44, 0.24) !important;
}
:root.night-mode .sq-seg-btn.active[data-mode="blind"],
:root.night-mode .sq-seg-btn.active[data-mode="blind"]:hover,
:root.night-mode .fancy button.sq-seg-btn.active[data-mode="blind"],
:root.night-mode .fancy button.sq-seg-btn.active[data-mode="blind"]:hover,
.nightMode .sq-seg-btn.active[data-mode="blind"],
.nightMode .sq-seg-btn.active[data-mode="blind"]:hover,
.nightMode.fancy button.sq-seg-btn.active[data-mode="blind"],
.nightMode.fancy button.sq-seg-btn.active[data-mode="blind"]:hover {
  border-color: #a67449 !important;
  background: #a67449 !important;
  box-shadow: 0 2px 6px rgba(166, 116, 73, 0.24) !important;
}
:root.night-mode .sq-seg-btn.active[data-mode="shadow"],
:root.night-mode .sq-seg-btn.active[data-mode="shadow"]:hover,
:root.night-mode .fancy button.sq-seg-btn.active[data-mode="shadow"],
:root.night-mode .fancy button.sq-seg-btn.active[data-mode="shadow"]:hover,
.nightMode .sq-seg-btn.active[data-mode="shadow"],
.nightMode .sq-seg-btn.active[data-mode="shadow"]:hover,
.nightMode.fancy button.sq-seg-btn.active[data-mode="shadow"],
.nightMode.fancy button.sq-seg-btn.active[data-mode="shadow"]:hover {
  border-color: #528268 !important;
  background: #528268 !important;
  box-shadow: 0 2px 6px rgba(82, 130, 104, 0.24) !important;
}
:root.night-mode .sq-seg-btn.active[data-mode="listen"],
:root.night-mode .sq-seg-btn.active[data-mode="listen"]:hover,
:root.night-mode .fancy button.sq-seg-btn.active[data-mode="listen"],
:root.night-mode .fancy button.sq-seg-btn.active[data-mode="listen"]:hover,
.nightMode .sq-seg-btn.active[data-mode="listen"],
.nightMode .sq-seg-btn.active[data-mode="listen"]:hover,
.nightMode.fancy button.sq-seg-btn.active[data-mode="listen"],
.nightMode.fancy button.sq-seg-btn.active[data-mode="listen"]:hover {
  border-color: #b8792f !important;
  background: #b8792f !important;
  box-shadow: 0 2px 6px rgba(184, 121, 47, 0.24) !important;
}
:root.night-mode .sq-seg-btn.active[data-mode="off"],
:root.night-mode .sq-seg-btn.active[data-mode="off"]:hover,
:root.night-mode .fancy button.sq-seg-btn.active[data-mode="off"],
:root.night-mode .fancy button.sq-seg-btn.active[data-mode="off"]:hover,
.nightMode .sq-seg-btn.active[data-mode="off"],
.nightMode .sq-seg-btn.active[data-mode="off"]:hover,
.nightMode.fancy button.sq-seg-btn.active[data-mode="off"],
.nightMode.fancy button.sq-seg-btn.active[data-mode="off"]:hover {
  border-color: #4b4e57 !important;
  background: #4b4e57 !important;
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.26) !important;
}
:root.night-mode .sq-mode-strip[data-mode=context],.nightMode .sq-mode-strip[data-mode=context] {
  --sq-mode-c:#ffadc8!important;--sq-mode-soft:#502f40!important;
}
.sq-mode-strip {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 6px 12px;
  margin-top: 11px;
  padding: 7px 11px;
  border-radius: 10px;
  background: var(--sq-mode-soft, var(--sq-accent-soft));
  border: 1px solid var(--sq-border);
  border-inline-start: 3px solid var(--sq-mode-c, var(--sq-accent));
  font-size: 12px;
}
.sq-mode-desc {
  color: var(--sq-text);
  line-height: 1.4;
}
.sq-mode-desc b {
  color: var(--sq-mode-c, var(--sq-accent));
  font-weight: 700;
}
.sq-mode-desc span {
  color: var(--sq-muted);
}
.sq-mode-prog {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--sq-mode-c, var(--sq-accent));
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}
.sq-home-action,
.fancy button.sq-home-action {
  appearance: none !important;
  -webkit-appearance: none !important;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  border: 1px solid var(--sq-border) !important;
  background: var(--sq-card) !important;
  color: var(--sq-text) !important;
  font-size: 12px !important;
  font-weight: 600 !important;
  line-height: 1.4 !important;
  border-radius: 8px !important;
  padding: 4px 10px !important;
  cursor: pointer;
  white-space: nowrap;
  transition: border-color 0.14s ease, color 0.14s ease, background-color 0.14s ease;
}
.sq-home-action:hover,
.fancy button.sq-home-action:hover {
  border-color: var(--sq-accent) !important;
  color: var(--sq-accent) !important;
  background: var(--sq-accent-soft) !important;
}
.sq-home-action.primary-soft,
.fancy button.sq-home-action.primary-soft {
  background: var(--sq-accent-soft) !important;
  border-color: transparent !important;
  color: var(--sq-accent) !important;
}
.sq-home-action.primary-soft:hover,
.fancy button.sq-home-action.primary-soft:hover {
  border-color: var(--sq-accent) !important;
  background: var(--sq-accent-soft) !important;
}
.sq-home-action.has-count,
.fancy button.sq-home-action.has-count {
  background: var(--sq-rose-soft) !important;
  border-color: transparent !important;
  color: var(--sq-rose) !important;
}
.sq-home-action.has-count:hover,
.fancy button.sq-home-action.has-count:hover {
  border-color: var(--sq-rose) !important;
  background: var(--sq-rose-soft) !important;
}
.sq-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 17px;
  height: 17px;
  padding: 0 5px;
  border-radius: 999px;
  background: var(--sq-rose);
  color: #ffffff;
  font-size: 11px;
  font-weight: 700;
  line-height: 1;
}
.sq-welcome-steps {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
  margin-top: 12px;
}
.sq-welcome-step {
  background: var(--sq-surface-2);
  border: 1px solid var(--sq-border);
  border-radius: 10px;
  padding: 9px 11px;
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.sq-ws-num {
  font-size: 11px;
  font-weight: 700;
  color: var(--sq-accent);
  letter-spacing: 0.4px;
}
.sq-ws-title {
  font-size: 12.5px;
  font-weight: 650;
  color: var(--sq-text);
}
.sq-ws-desc {
  font-size: 11.5px;
  color: var(--sq-muted);
  line-height: 1.4;
}
.sq-hero-greet {
  font-size: 12px;
  font-weight: 600;
  color: var(--sq-accent);
  margin-bottom: 3px;
  letter-spacing: 0.15px;
}
center > table:first-of-type {
  width: var(--sq-w) !important;
  max-width: 740px !important;
  margin: 0 auto !important;
  table-layout: fixed !important;
  background: var(--sq-card);
  border: 1px solid var(--sq-border);
  border-radius: 16px;
  padding: 14px 16px 14px !important;
  box-shadow: var(--sq-shadow);
  border-collapse: separate !important;
  border-spacing: 0 3px !important;
  overflow: hidden !important;
}
center > table:first-of-type tr:first-child th {
  font-size: 12px !important;
  font-weight: 600 !important;
  color: var(--sq-muted) !important;
  padding-top: 4px !important;
  padding-bottom: 10px !important;
  vertical-align: middle !important;
  border-bottom: 1px solid var(--sq-border) !important;
}
center > table:first-of-type tr:first-child th:first-child,
th.decktd, td.decktd {
  width: auto !important;
  min-width: 0 !important;
  max-width: none !important;
  overflow: hidden !important;
  text-overflow: ellipsis !important;
  white-space: nowrap !important;
  padding-inline-start: 12px !important;
  padding-inline-end: 10px !important;
  vertical-align: middle !important;
}
center > table:first-of-type :is(th.count, td.count, tr.deck td[align="end"]) {
  box-sizing: border-box !important;
  width: clamp(60px, 10vw, 80px) !important;
  min-width: 0 !important;
  max-width: none !important;
  text-align: end !important;
  white-space: nowrap !important;
  padding-inline: 3px 7px !important;
  vertical-align: middle !important;
  font-variant-numeric: tabular-nums !important;
  font-feature-settings: "tnum" 1 !important;
}
tr.deck td[align="end"] {
  font-size: 13.5px !important;
}
th.optscol, td.opts, td.optscol {
  box-sizing: border-box !important;
  width: 48px !important;
  min-width: 48px !important;
  max-width: 48px !important;
  text-align: center !important;
  padding-inline-start: 8px !important;
  padding-inline-end: 12px !important;
  vertical-align: middle !important;
}
.sq-deck-import-btn,
.fancy button.sq-deck-import-btn {
  appearance: none !important;
  -webkit-appearance: none !important;
  display: inline-flex !important;
  align-items: center !important;
  justify-content: center !important;
  width: 26px !important;
  height: 26px !important;
  margin: 0 auto !important;
  padding: 0 !important;
  border-radius: 7px !important;
  border: 1px solid var(--sq-border) !important;
  background: var(--sq-surface-2) !important;
  color: var(--sq-muted) !important;
  line-height: 1 !important;
  cursor: pointer !important;
  vertical-align: middle !important;
  transition: background-color 0.14s ease, color 0.14s ease, border-color 0.14s ease !important;
}
.sq-deck-import-btn:hover,
.fancy button.sq-deck-import-btn:hover {
  background: var(--sq-accent-soft) !important;
  border-color: var(--sq-accent) !important;
  color: var(--sq-accent) !important;
}
tr.top-level-drag-row td {
  height: 4px !important;
  line-height: 4px !important;
  padding: 0 !important;
  font-size: 2px !important;
}
tr.deck td {
  padding-top: 9px !important;
  padding-bottom: 9px !important;
  vertical-align: middle !important;
  font-size: 14px;
  border-inline-start: none !important;
  border-inline-end: none !important;
}
tr.deck td:first-child {
  border-start-start-radius: 10px !important;
  border-end-start-radius: 10px !important;
  border-start-end-radius: 0 !important;
  border-end-end-radius: 0 !important;
}
tr.deck td:last-child {
  border-start-end-radius: 10px !important;
  border-end-end-radius: 10px !important;
  border-start-start-radius: 0 !important;
  border-end-start-radius: 0 !important;
}
tr.deck.current td {
  background: var(--sq-current) !important;
}
tr.deck:hover td {
  background: var(--sq-hover) !important;
}
.decktd a.deck {
  font-weight: 600;
  color: var(--sq-text);
}
.decktd a.deck:hover {
  color: var(--sq-accent);
  text-decoration: none;
}
.gears {
  opacity: 0.36 !important;
  width: 15px !important;
  height: 15px !important;
  transition: opacity 0.14s ease;
}
tr.deck:hover .gears {
  visibility: visible !important;
  opacity: 0.90 !important;
}
tr.deck .gears:hover {
  opacity: 1 !important;
}
td.opts a.sq-deck-opts-btn,
td.optscol a.sq-deck-opts-btn {
  display: inline-flex !important;
  align-items: center !important;
  justify-content: center !important;
  width: 26px !important;
  height: 26px !important;
  margin: 0 auto !important;
  padding: 0 !important;
  border-radius: 7px !important;
  border: 1px solid transparent !important;
  background: transparent !important;
  color: var(--sq-muted) !important;
  opacity: 0.34 !important;
  cursor: pointer !important;
  text-decoration: none !important;
  vertical-align: middle !important;
  transition: background-color 0.14s ease, color 0.14s ease, border-color 0.14s ease, opacity 0.14s ease !important;
}
tr.deck.current .sq-deck-opts-btn {
  opacity: 0.68 !important;
}
tr.deck:hover .sq-deck-opts-btn {
  opacity: 0.90 !important;
}
td.opts a.sq-deck-opts-btn:hover,
td.optscol a.sq-deck-opts-btn:hover {
  background: var(--sq-accent-soft) !important;
  border-color: var(--sq-accent) !important;
  color: var(--sq-accent) !important;
  opacity: 1 !important;
}
td.zero-count {
  opacity: 0.44;
  font-weight: 500;
}
.new-count {
  color: var(--sq-accent) !important;
  font-weight: 600 !important;
}
.learn-count {
  color: #d97706 !important;
  font-weight: 600 !important;
}
:root.night-mode .learn-count,
.nightMode .learn-count {
  color: #f4b756 !important;
}
.review-count {
  color: var(--sq-green) !important;
  font-weight: 600 !important;
}
a.collapse {
  display: inline-block;
  width: 16px;
  text-align: center;
  color: var(--sq-muted) !important;
  font-weight: 700;
  text-decoration: none !important;
  margin-inline-end: 2px;
}
a.collapse:hover {
  color: var(--sq-accent) !important;
}
.sq-deck-meta {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin-inline-start: 8px;
  font-size: 11px;
  font-weight: 500;
  color: var(--sq-muted);
  vertical-align: middle;
}
.sq-deck-mini-bar {
  display: inline-block;
  width: 34px;
  height: 4px;
  border-radius: 999px;
  background: var(--sq-border);
  overflow: hidden;
}
.sq-deck-mini-fill {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #2563eb, #10b981);
}
:root.night-mode .sq-deck-mini-fill,
.nightMode .sq-deck-mini-fill {
  background: linear-gradient(90deg, #c8863c, #7e9b76);
}
.sq-deck-paused {
  padding: 1px 6px;
  border-radius: 999px;
  background: var(--sq-surface-2);
  border: 1px solid var(--sq-border);
  font-size: 10.5px;
}
.sq-lang-pill {
  display: inline-block;
  margin-inline-start: 7px;
  padding: 1px 6px;
  border-radius: 6px;
  font-size: 10.5px;
  font-weight: 700;
  vertical-align: middle;
  background: rgba(37, 99, 235, 0.08);
  color: #2563eb;
  border: 1px solid rgba(37, 99, 235, 0.16);
}
.sq-lang-pill.sq-lang-es { background: rgba(234, 88, 12, 0.09); color: #c2410c; border-color: rgba(234, 88, 12, 0.22); }
.sq-lang-pill.sq-lang-fr { background: rgba(79, 70, 229, 0.09); color: #4338ca; border-color: rgba(79, 70, 229, 0.22); }
.sq-lang-pill.sq-lang-de { background: rgba(202, 138, 4, 0.10); color: #a16207; border-color: rgba(202, 138, 4, 0.24); }
.sq-lang-pill.sq-lang-ru { background: rgba(5, 150, 105, 0.09); color: #047857; border-color: rgba(5, 150, 105, 0.22); }
:root.night-mode .sq-lang-pill,
.nightMode .sq-lang-pill { background: rgba(240, 163, 59, 0.14); color: #f0a33b; border-color: rgba(240, 163, 59, 0.26); }
:root.night-mode .sq-lang-pill.sq-lang-es,
.nightMode .sq-lang-pill.sq-lang-es { background: rgba(217, 119, 64, 0.14); color: #e29666; border-color: rgba(217, 119, 64, 0.26); }
:root.night-mode .sq-lang-pill.sq-lang-fr,
.nightMode .sq-lang-pill.sq-lang-fr { background: rgba(168, 148, 198, 0.14); color: #c0b0db; border-color: rgba(168, 148, 198, 0.26); }
:root.night-mode .sq-lang-pill.sq-lang-de,
.nightMode .sq-lang-pill.sq-lang-de { background: rgba(208, 160, 72, 0.15); color: #dfc078; border-color: rgba(208, 160, 72, 0.28); }
:root.night-mode .sq-lang-pill.sq-lang-ru,
.nightMode .sq-lang-pill.sq-lang-ru { background: rgba(110, 165, 134, 0.14); color: #8ec2a5; border-color: rgba(110, 165, 134, 0.26); }
#studiedToday {
  width: var(--sq-w);
  max-width: 740px;
  margin: 10px auto 2px !important;
  padding: 8px 14px;
  border-radius: 11px;
  background: var(--sq-card);
  border: 1px solid var(--sq-border);
  color: var(--sq-muted);
  font-size: 12.5px;
  text-align: center;
}
#studiedToday:empty {
  display: none !important;
}

/* Streamlined Quick Practice Bar + Fold Drawer */
.sq-quick-card {
  width: var(--sq-w);
  max-width: 740px;
  margin: 12px auto 0;
  padding: 10px 14px;
  background: var(--sq-card);
  border: 1px solid var(--sq-border);
  border-radius: 14px;
  box-shadow: var(--sq-shadow);
  text-align: left;
}
.sq-quick-top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.sq-quick-main {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 7px;
}
.sq-free-btn,
.fancy button.sq-free-btn {
  appearance: none !important;
  -webkit-appearance: none !important;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  min-height: 33px;
  border: 1px solid var(--sq-border) !important;
  background: var(--sq-surface-2) !important;
  color: var(--sq-text) !important;
  font-size: 12.5px !important;
  font-weight: 600 !important;
  line-height: 1.35 !important;
  border-radius: 10px !important;
  padding: 6px 13px !important;
  cursor: pointer;
  white-space: nowrap;
  transition: border-color 0.14s ease, color 0.14s ease, background-color 0.14s ease;
}
.sq-free-btn:hover,
.fancy button.sq-free-btn:hover {
  border-color: var(--sq-accent) !important;
  color: var(--sq-accent) !important;
  background: var(--sq-accent-soft) !important;
}
.sq-free-btn.primary,
.fancy button.sq-free-btn.primary {
  background: linear-gradient(135deg, #2563eb 0%, #3b82f6 100%) !important;
  border-color: #2563eb !important;
  color: #ffffff !important;
  box-shadow: 0 2px 8px rgba(37, 99, 235, 0.22) !important;
}
.sq-free-btn.primary:hover,
.fancy button.sq-free-btn.primary:hover {
  background: linear-gradient(135deg, #1d4ed8 0%, #2563eb 100%) !important;
  border-color: #1d4ed8 !important;
  color: #ffffff !important;
  box-shadow: 0 2px 8px rgba(37, 99, 235, 0.28) !important;
}
:root.night-mode .sq-free-btn.primary,
:root.night-mode .fancy button.sq-free-btn.primary,
.nightMode .sq-free-btn.primary,
.nightMode.fancy button.sq-free-btn.primary {
  background: linear-gradient(135deg, #c97e2c 0%, #b36b2d 100%) !important;
  border-color: #b87328 !important;
  color: #ffffff !important;
  box-shadow: 0 2px 8px rgba(201, 126, 44, 0.24) !important;
}
:root.night-mode .sq-free-btn.primary:hover,
:root.night-mode .fancy button.sq-free-btn.primary:hover,
.nightMode .sq-free-btn.primary:hover,
.nightMode.fancy button.sq-free-btn.primary:hover {
  background: linear-gradient(135deg, #d68a38 0%, #c17737 100%) !important;
  border-color: #c97e2c !important;
  color: #ffffff !important;
  box-shadow: 0 2px 8px rgba(201, 126, 44, 0.30) !important;
}
.sq-free-btn.warn,
.fancy button.sq-free-btn.warn {
  border-color: #f59e0b !important;
  color: #b45309 !important;
  background: rgba(245, 158, 11, 0.10) !important;
}
:root.night-mode .sq-free-btn.warn,
:root.night-mode .fancy button.sq-free-btn.warn,
.nightMode .sq-free-btn.warn,
.nightMode.fancy button.sq-free-btn.warn {
  border-color: #b87328 !important;
  color: #f4c27f !important;
  background: rgba(240, 163, 59, 0.16) !important;
}
.sq-fold-trigger,
.fancy button.sq-fold-trigger {
  appearance: none !important;
  -webkit-appearance: none !important;
  border: 1px solid transparent !important;
  background: transparent !important;
  color: var(--sq-muted) !important;
  font-size: 12px !important;
  font-weight: 600 !important;
  line-height: 1.4 !important;
  padding: 5px 9px !important;
  border-radius: 8px !important;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 3px;
  white-space: nowrap;
  transition: background-color 0.14s ease, color 0.14s ease;
}
.sq-fold-trigger:hover,
.fancy button.sq-fold-trigger:hover {
  border-color: transparent !important;
  background: var(--sq-surface-2) !important;
  color: var(--sq-accent) !important;
}
.sq-chev {
  display: inline-block;
  transition: transform 0.16s ease;
}
.sq-fold-trigger.open .sq-chev,
details.sq-heat-fold[open] .sq-chev,
details.sq-ov-fold[open] .sq-chev {
  transform: rotate(180deg);
}
.sq-fold-drawer {
  display: none;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px dashed var(--sq-border);
}
.sq-fold-drawer.open {
  display: flex;
}
.sq-free-btn.subtle,
.fancy button.sq-free-btn.subtle {
  font-size: 12px !important;
  padding: 4px 10px !important;
  color: var(--sq-muted) !important;
}
.sq-free-btn.subtle:hover,
.fancy button.sq-free-btn.subtle:hover {
  color: var(--sq-accent) !important;
}

/* Single-line Collapsible Today Summary + Heatmap Fold */
.sq-heat-fold {
  width: var(--sq-w);
  max-width: 740px;
  margin: 10px auto 4px;
  background: var(--sq-card);
  border: 1px solid var(--sq-border);
  border-radius: 13px;
  box-shadow: var(--sq-shadow);
  text-align: left;
  overflow: hidden;
}
.sq-heat-summary {
  list-style: none;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 9px 14px;
  cursor: pointer;
  user-select: none;
  transition: background 0.14s ease;
}
.sq-heat-summary::-webkit-details-marker {
  display: none;
}
.sq-heat-summary:hover {
  background: var(--sq-surface-2);
}
.sq-heat-title {
  font-size: 12.5px;
  color: var(--sq-muted);
}
.sq-heat-title b {
  color: var(--sq-text);
}
.sq-heat-right {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}
.sq-cet-pill {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--sq-accent);
  background: var(--sq-accent-soft);
  padding: 2px 9px;
  border-radius: 999px;
}
.sq-heat-toggle {
  font-size: 12px;
  font-weight: 600;
  color: var(--sq-muted);
}
.sq-heat-drawer {
  padding: 10px 14px 12px;
  border-top: 1px dashed var(--sq-border);
}
.sq-heat-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}
.sq-heat-sub {
  font-size: 12px;
  color: var(--sq-muted);
}
.sq-heat-sub b {
  color: var(--sq-text);
}
.sq-link-btn,
.fancy button.sq-link-btn {
  appearance: none !important;
  -webkit-appearance: none !important;
  border: 1px solid transparent !important;
  background: transparent !important;
  color: var(--sq-accent) !important;
  font-size: 12px !important;
  font-weight: 600 !important;
  line-height: 1.4 !important;
  padding: 2px 8px !important;
  border-radius: 6px !important;
  cursor: pointer;
}
.sq-link-btn:hover,
.fancy button.sq-link-btn:hover {
  border-color: transparent !important;
  background: var(--sq-accent-soft) !important;
  color: var(--sq-accent) !important;
}
/* Long-Term Goal & Near-Term Action Compass */
.sq-goal-box {
  background: var(--sq-surface-2);
  border: 1px solid var(--sq-border);
  border-radius: 11px;
  padding: 10px 12px;
  margin-bottom: 10px;
}
.sq-goal-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  margin-bottom: 7px;
}
.sq-goal-name {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--sq-text);
}
.sq-goal-nums {
  font-size: 12px;
  color: var(--sq-muted);
  font-variant-numeric: tabular-nums;
}
.sq-goal-nums b {
  color: var(--sq-text);
}
.sq-goal-bar {
  width: 100%;
  height: 7px;
  border-radius: 999px;
  background: var(--sq-border);
  overflow: hidden;
  margin-bottom: 7px;
}
.sq-goal-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #2563eb 0%, #10b981 100%);
}
:root.night-mode .sq-goal-fill,
.nightMode .sq-goal-fill {
  background: linear-gradient(90deg, #c8863c 0%, #7e9b76 100%);
}
.sq-goal-pace {
  font-size: 11.5px;
  color: var(--sq-muted);
  line-height: 1.45;
}
.sq-goal-pace b {
  color: var(--sq-accent);
}
.sq-plan-pill-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 6px 10px;
  margin-top: 6px;
  padding: 6px 9px;
  border-radius: 9px;
  background: var(--sq-card);
  border: 1px solid var(--sq-border);
  font-size: 11.5px;
  color: var(--sq-muted);
}
.sq-plan-pill-left {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 8px;
}
.sq-plan-tag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--sq-accent-soft);
  color: var(--sq-accent);
  font-weight: 700;
  font-size: 11px;
}
.sq-plan-sync-btn {
  appearance: none;
  border: 1px solid var(--sq-border);
  background: transparent;
  color: var(--sq-accent);
  font-size: 11px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 7px;
  cursor: pointer;
}
.sq-plan-sync-btn:hover {
  border-color: var(--sq-accent);
  background: var(--sq-accent-soft);
}
.sq-life-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 6px 12px;
  margin-top: 7px;
  padding-top: 7px;
  border-top: 1px dashed var(--sq-border);
  font-size: 11.5px;
  color: var(--sq-muted);
}
.sq-life-row b {
  color: var(--sq-text);
}
.sq-act-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 9px;
}
.sq-mini-tabs {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  background: var(--sq-bg);
  border: 1px solid var(--sq-border);
  border-radius: 8px;
  padding: 2px;
}
.sq-mini-tab,
.fancy button.sq-mini-tab {
  appearance: none !important;
  -webkit-appearance: none !important;
  border: 1px solid transparent !important;
  background: transparent !important;
  color: var(--sq-muted) !important;
  font-size: 11.5px !important;
  font-weight: 600 !important;
  line-height: 1.35 !important;
  padding: 3px 10px !important;
  border-radius: 6px !important;
  cursor: pointer;
}
.sq-mini-tab.active,
.fancy button.sq-mini-tab.active {
  background: var(--sq-card) !important;
  border-color: var(--sq-border) !important;
  color: var(--sq-accent) !important;
}
.sq-act-grid {
  display: grid;
  grid-template-columns: 1.15fr 1fr;
  gap: 10px;
}
.sq-sub-panel {
  background: var(--sq-surface-2);
  border: 1px solid var(--sq-border);
  border-radius: 10px;
  padding: 9px 11px;
}
.sq-sub-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  margin-bottom: 8px;
  font-size: 11.5px;
  font-weight: 700;
  color: var(--sq-text);
}
.sq-sub-note {
  font-size: 11px;
  font-weight: 600;
  color: var(--sq-muted);
  font-variant-numeric: tabular-nums;
}
.sq-wk-row {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 4px;
}
.sq-wk-day {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 3px;
  padding: 5px 2px;
  border-radius: 8px;
  border: 1px solid var(--sq-border);
  background: var(--sq-card);
  font-size: 10.5px;
  color: var(--sq-muted);
}
.sq-wk-day.is-done {
  border-color: rgba(22, 163, 74, 0.35);
  background: var(--sq-green-soft);
  color: var(--sq-green);
}
:root.night-mode .sq-wk-day.is-done,
.nightMode .sq-wk-day.is-done {
  border-color: rgba(110, 165, 134, 0.42);
}
.sq-wk-day.is-today {
  border-color: var(--sq-accent);
  box-shadow: 0 0 0 2px var(--sq-accent-soft);
}
.sq-wk-day.is-easy:not(.is-done) {
  border-style: dashed;
}
.sq-wk-name {
  font-weight: 700;
  line-height: 1.1;
}
.sq-wk-cnt {
  font-size: 10px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  line-height: 1.1;
}
.sq-fc-chart {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 5px;
  align-items: end;
}
.sq-fc-col {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
}
.sq-fc-val {
  font-size: 10px;
  font-weight: 700;
  color: var(--sq-muted);
  height: 12px;
  line-height: 12px;
  font-variant-numeric: tabular-nums;
}
.sq-fc-track {
  width: 100%;
  max-width: 24px;
  height: 36px;
  border-radius: 5px;
  background: var(--sq-card);
  border: 1px solid var(--sq-border);
  display: flex;
  align-items: flex-end;
  padding: 2px;
}
.sq-fc-fill {
  width: 100%;
  border-radius: 3px;
  background: linear-gradient(180deg, #60a5fa 0%, #2563eb 100%);
}
:root.night-mode .sq-fc-fill,
.nightMode .sq-fc-fill {
  background: linear-gradient(180deg, #d6984e 0%, #b06e2e 100%);
}
.sq-fc-lbl {
  font-size: 10px;
  color: var(--sq-muted);
  line-height: 1.1;
}
.sq-month-panel {
  display: none;
  flex-direction: column;
  gap: 7px;
}
.sq-month-panel.active {
  display: flex;
}
.sq-act-grid.hidden {
  display: none;
}
.sq-m-row {
  display: grid;
  grid-template-columns: 62px 1fr auto;
  align-items: center;
  gap: 10px;
  font-size: 11.5px;
}
.sq-m-lbl {
  font-weight: 700;
  color: var(--sq-text);
  font-variant-numeric: tabular-nums;
}
.sq-m-track {
  height: 7px;
  border-radius: 999px;
  background: var(--sq-border);
  overflow: hidden;
}
.sq-m-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #2563eb, #10b981);
}
:root.night-mode .sq-m-fill,
.nightMode .sq-m-fill {
  background: linear-gradient(90deg, #c8863c, #7e9b76);
}
.sq-m-val {
  color: var(--sq-muted);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.sq-nudge-dot {
  display: inline-block;
  width: 6px;
  height: 6px;
  border-radius: 999px;
  background: var(--sq-accent);
  margin-inline-start: 2px;
}
.sq-nudge-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 7px 10px;
  margin-bottom: 10px;
  border-radius: 9px;
  background: var(--sq-accent-soft);
  border: 1px solid rgba(37, 99, 235, 0.22);
  font-size: 12px;
  color: var(--sq-text);
}
:root.night-mode .sq-nudge-bar,
.nightMode .sq-nudge-bar {
  border-color: rgba(240, 163, 59, 0.30);
}
.sq-nudge-txt {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  line-height: 1.4;
}
.sq-nudge-acts {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}
.sq-prof-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
  margin: 7px 0 6px;
}
.sq-prof-item {
  background: var(--sq-surface-2);
  border: 1px solid var(--sq-border);
  border-radius: 8px;
  padding: 5px 8px 6px;
}
.sq-prof-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11px;
  color: var(--sq-muted);
  margin-bottom: 4px;
}
.sq-prof-head b {
  font-size: 11.5px;
  color: var(--sq-text);
  font-variant-numeric: tabular-nums;
}
.sq-prof-track {
  height: 4px;
  border-radius: 999px;
  background: rgba(148, 163, 184, 0.25);
  overflow: hidden;
}
.sq-prof-fill {
  height: 100%;
  border-radius: 999px;
  background: var(--sq-accent);
}
.sq-prof-fill.is-read { background: #6366f1; }
.sq-prof-fill.is-spell { background: #0d9488; }
.sq-prof-fill.is-listen { background: #d97706; }
.sq-prof-fill.is-comp { background: var(--sq-accent); }
:root.night-mode .sq-prof-fill.is-read,
.nightMode .sq-prof-fill.is-read { background: #b88550; }
:root.night-mode .sq-prof-fill.is-spell,
.nightMode .sq-prof-fill.is-spell { background: #6ea586; }
:root.night-mode .sq-prof-fill.is-listen,
.nightMode .sq-prof-fill.is-listen { background: #d99748; }
:root.night-mode .sq-prof-fill.is-comp,
.nightMode .sq-prof-fill.is-comp { background: var(--sq-accent); }
.sq-prof-summary {
  margin: 5px 0 4px;
  padding: 6px 10px;
  border-radius: 8px;
  background: var(--sq-surface-2);
  border: 1px solid var(--sq-border);
  color: var(--sq-muted);
  font-size: 11.5px;
  line-height: 1.5;
}
@media (max-width: 540px) {
  .sq-prof-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
.sq-guide-panel {
  display: none;
  flex-direction: column;
  gap: 7px;
}
.sq-guide-panel.active {
  display: flex;
}
.sq-step-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 8px 11px;
  border-radius: 9px;
  background: var(--sq-surface-2);
  border: 1px solid var(--sq-border);
}
.sq-step-row.is-now {
  border-inline-start: 3px solid var(--sq-accent);
  background: var(--sq-accent-soft);
}
.sq-step-row.is-done {
  opacity: 0.78;
}
.sq-step-left {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  min-width: 0;
}
.sq-step-num {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  border-radius: 999px;
  background: var(--sq-card);
  border: 1px solid var(--sq-border);
  font-size: 11px;
  font-weight: 700;
  color: var(--sq-muted);
  flex-shrink: 0;
  margin-top: 1px;
}
.sq-step-row.is-now .sq-step-num {
  background: var(--sq-accent);
  border-color: var(--sq-accent);
  color: #ffffff;
}
.sq-step-body {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}
.sq-step-title {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 700;
  color: var(--sq-text);
}
.sq-step-tag {
  font-size: 10.5px;
  font-weight: 600;
  padding: 1px 6px;
  border-radius: 999px;
  background: var(--sq-card);
  border: 1px solid var(--sq-border);
  color: var(--sq-muted);
}
.sq-step-row.is-now .sq-step-tag {
  border-color: transparent;
  background: var(--sq-card);
  color: var(--sq-accent);
}
.sq-step-desc {
  font-size: 11.5px;
  color: var(--sq-muted);
  line-height: 1.4;
}
.sq-recent-panel {
  display: none;
  flex-direction: column;
  gap: 5px;
}
.sq-recent-panel.active {
  display: flex;
}
.sq-hist-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 5px 9px;
  border-radius: 8px;
  background: var(--sq-surface-2);
  border: 1px solid var(--sq-border);
  font-size: 12px;
}
.sq-hist-time {
  font-size: 11px;
  color: var(--sq-muted);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  flex-shrink: 0;
}
.sq-hist-main {
  flex: 1;
  min-width: 0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.sq-hist-word {
  color: var(--sq-text);
  font-weight: 700;
  margin-right: 6px;
}
.sq-hist-mean {
  color: var(--sq-muted);
  font-size: 11.5px;
}
.sq-hist-badge {
  font-size: 10.5px;
  font-weight: 700;
  padding: 1px 7px;
  border-radius: 999px;
  white-space: nowrap;
  flex-shrink: 0;
}
.sq-hist-badge.is-ok {
  background: var(--sq-green-soft);
  color: var(--sq-green);
}
.sq-hist-badge.is-warn {
  background: var(--sq-accent-soft);
  color: var(--sq-accent);
}
.sq-hist-badge.is-err {
  background: var(--sq-rose-soft);
  color: var(--sq-rose);
}
.sq-hist-spk,
.fancy button.sq-hist-spk {
  appearance: none !important;
  -webkit-appearance: none !important;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  padding: 0 !important;
  border-radius: 7px !important;
  border: 1px solid var(--sq-border) !important;
  background: var(--sq-card) !important;
  color: var(--sq-muted) !important;
  cursor: pointer;
  flex-shrink: 0;
}
.sq-hist-spk:hover,
.fancy button.sq-hist-spk:hover {
  border-color: var(--sq-accent) !important;
  color: var(--sq-accent) !important;
  background: var(--sq-accent-soft) !important;
}
.sq-hist-empty {
  padding: 14px 10px;
  text-align: center;
  font-size: 12px;
  color: var(--sq-muted);
}
.sq-hist-foot {
  display: flex;
  justify-content: flex-end;
  padding-top: 2px;
}

/* Unified Hero Action Card + In-Page Group Grid */
.sq-hero-card {
  width: var(--sq-w);
  max-width: 740px;
  margin: 4px auto 12px;
  padding: 14px 16px;
  background: var(--sq-card);
  border: 1px solid var(--sq-border);
  border-radius: 16px;
  box-shadow: var(--sq-shadow);
  text-align: left;
}
.sq-hero-head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px 12px;
  margin-bottom: 12px;
}
.sq-hero-status {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}
.sq-hero-title {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 15.5px;
  font-weight: 700;
  color: var(--sq-text);
  line-height: 1.3;
}
.sq-hero-badge-ok {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  border-radius: 999px;
  background: var(--sq-green-soft);
  color: var(--sq-green);
}
.sq-hero-dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 999px;
  background: var(--sq-accent);
  box-shadow: 0 0 0 3px var(--sq-accent-soft);
}
.sq-hero-sub {
  font-size: 12px;
  color: var(--sq-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.sq-hero-utils {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  flex-shrink: 0;
}
.sq-util-btn,
.fancy button.sq-util-btn {
  appearance: none !important;
  -webkit-appearance: none !important;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border: 1px solid transparent !important;
  background: transparent !important;
  color: var(--sq-muted) !important;
  font-size: 12px !important;
  font-weight: 600 !important;
  line-height: 1.35 !important;
  border-radius: 8px !important;
  padding: 4px 8px !important;
  cursor: pointer;
  white-space: nowrap;
  transition: border-color 0.14s ease, color 0.14s ease, background-color 0.14s ease;
}
.sq-util-btn:hover,
.fancy button.sq-util-btn:hover {
  border-color: transparent !important;
  background: var(--sq-hover) !important;
  color: var(--sq-accent) !important;
}
.sq-util-btn.primary-soft,
.fancy button.sq-util-btn.primary-soft {
  color: var(--sq-accent) !important;
}
.sq-util-btn.primary-soft:hover,
.fancy button.sq-util-btn.primary-soft:hover {
  background: var(--sq-accent-soft) !important;
}
.sq-util-btn.has-count,
.fancy button.sq-util-btn.has-count {
  color: var(--sq-rose) !important;
  background: var(--sq-rose-soft) !important;
}
.sq-util-btn.has-count:hover,
.fancy button.sq-util-btn.has-count:hover {
  border-color: var(--sq-rose) !important;
}
.sq-resume-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 7px 11px;
  margin-bottom: 11px;
  border-radius: 10px;
  background: rgba(245, 158, 11, 0.10);
  border: 1px solid rgba(245, 158, 11, 0.35);
}
:root.night-mode .sq-resume-bar,
.nightMode .sq-resume-bar {
  background: rgba(240, 163, 59, 0.14);
  border-color: rgba(240, 163, 59, 0.34);
}
.sq-resume-txt {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  font-weight: 600;
  color: #b45309;
}
:root.night-mode .sq-resume-txt,
.nightMode .sq-resume-txt {
  color: #f4c27f;
}
.sq-resume-btns {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.sq-hero-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.sq-hero-left-btns {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 7px;
}
.sq-free-btn.active-drawer,
.fancy button.sq-free-btn.active-drawer {
  border-color: var(--sq-accent) !important;
  color: var(--sq-accent) !important;
  background: var(--sq-accent-soft) !important;
}
.sq-group-drawer {
  display: none;
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px dashed var(--sq-border);
}
.sq-group-drawer.open {
  display: block;
}
.sq-series-option[hidden] {display:none}
.sq-series-option {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--sq-muted);
  font-size: 12px;
  margin: 0 0 10px;
  cursor: pointer;
}
.sq-series-option input {margin:0; accent-color:var(--sq-accent)}
.sq-series-option:has(:checked) {color:var(--sq-accent)}
.sq-gd-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 10px;
}
.sq-gd-decks,
.sq-gd-tools {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px;
}
.sq-gd-deck,
.fancy button.sq-gd-deck {
  appearance: none !important;
  -webkit-appearance: none !important;
  border: 1px solid var(--sq-border) !important;
  background: var(--sq-surface-2) !important;
  color: var(--sq-muted) !important;
  font-size: 11.5px !important;
  font-weight: 600 !important;
  line-height: 1.35 !important;
  padding: 4px 9px !important;
  border-radius: 7px !important;
  cursor: pointer;
  white-space: nowrap;
  transition: border-color 0.14s ease, color 0.14s ease, background-color 0.14s ease;
}
.sq-gd-deck:hover,
.fancy button.sq-gd-deck:hover {
  border-color: var(--sq-accent) !important;
  color: var(--sq-accent) !important;
}
.sq-gd-deck.active,
.fancy button.sq-gd-deck.active {
  border-color: var(--sq-accent) !important;
  background: var(--sq-accent-soft) !important;
  color: var(--sq-accent) !important;
}
.sq-page-nav {display:flex;align-items:center;justify-content:center;gap:10px;
  font-size:12px;font-variant-numeric:tabular-nums;color:var(--sq-muted);margin-top:5px}
.sq-page-nav input.sq-page-number {
  box-sizing:content-box!important;min-width:2ch!important;height:23px!important;padding:0 5px!important;
  border:1px solid var(--sq-border)!important;border-radius:7px!important;background:transparent!important;
  color:inherit!important;font:inherit!important;text-align:center!important;box-shadow:none!important}
.sq-page-nav input.sq-page-number:focus {outline:2px solid var(--sq-accent);outline-offset:1px}
.sq-page-nav button:disabled {opacity:.4;cursor:default}
.sq-gd-deck {max-width:100%;overflow:hidden;text-overflow:ellipsis}
.sq-gd-decks,.sq-gd-tools {min-width:0;max-width:100%}
.sq-group-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 7px;
  padding: 2px 2px 4px;
}
@media(max-width:550px){.sq-group-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
.sq-group-tile,
.fancy button.sq-group-tile {
  min-width:0;
  appearance: none !important;
  -webkit-appearance: none !important;
  display: flex !important;
  flex-direction: column;
  gap: 4px;
  text-align: start !important;
  padding: 7px 9px !important;
  border-radius: 10px !important;
  border: 1px solid var(--sq-border) !important;
  background: var(--sq-surface-2) !important;
  color: var(--sq-text) !important;
  cursor: pointer;
  transition: border-color 0.14s ease, background-color 0.14s ease;
}
.sq-group-tile:hover,
.fancy button.sq-group-tile:hover {
  border-color: var(--sq-accent) !important;
  background: var(--sq-accent-soft) !important;
}
.sq-gt-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  font-size: 12px;
  font-weight: 700;
  color: var(--sq-text);
}
.sq-gt-num {
  font-size: 11px;
  font-weight: 600;
  color: var(--sq-muted);
}
.sq-gt-bar {
  width: 100%;
  height: 4px;
  border-radius: 999px;
  background: var(--sq-border);
  overflow: hidden;
}
.sq-gt-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #2563eb, #10b981);
}
:root.night-mode .sq-gt-fill,
.nightMode .sq-gt-fill {
  background: linear-gradient(90deg, #c8863c, #7e9b76);
}
.sq-gt-prev {
  width: 100%;
  font-size: 11px;
  color: var(--sq-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.sq-gd-more-foot {
  margin-top: 8px;
  text-align: center;
}
@media (max-width: 660px) {
  .sq-hero-card {
    padding: 12px 12px;
  }
  .sq-hero-actions {
    flex-direction: column;
    align-items: stretch;
  }
  .sq-hero-actions .sq-seg {
    display: flex;
    width: 100%;
  }
  .sq-hero-actions .sq-seg-btn {
    flex: 1;
    text-align: center;
  }
  .sq-deck-meta {
    display: none;
  }
  .sq-home-bar {
    padding: 7px 10px;
    gap: 6px;
  }
  .sq-brand {
    display: none;
  }
  .sq-seg-btn,
  .fancy button.sq-seg-btn {
    padding: 4px 8px !important;
    font-size: 12px !important;
  }
  .sq-home-action,
  .fancy button.sq-home-action {
    padding: 4px 8px !important;
    font-size: 12px !important;
  }
  .sq-group-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  center > table:first-of-type {
    padding: 10px 10px 12px !important;
  }
  tr.deck td {
    padding-top: 8px !important;
    padding-bottom: 8px !important;
    font-size: 13.5px;
  }
  .sq-quick-card {
    padding: 9px 11px;
  }
  .sq-free-btn,
  .fancy button.sq-free-btn {
    padding: 5px 10px !important;
    font-size: 12px !important;
  }
  .sq-heat-summary {
    padding: 8px 12px;
    gap: 6px;
  }
}
@media (max-width: 600px) {
  .sq-act-grid {
    grid-template-columns: 1fr;
  }
}
@media (max-width: 500px) {
  .sq-seg-btn,
  .fancy button.sq-seg-btn {
    padding: 3px 6px !important;
    font-size: 11.5px !important;
  }
  center > table:first-of-type :is(th.count, td.count, tr.deck td[align="end"]) {
    width: 57px !important;
    padding-inline: 2px 4px !important;
  }
  center > table:first-of-type tr:first-child th.count {
    font-size: 11.5px !important;
  }
  th.optscol, td.opts, td.optscol {
    width: 36px !important;
    min-width: 36px !important;
    padding-inline: 4px !important;
  }
  th.decktd, td.decktd {
    padding-inline-start: 6px !important;
    padding-inline-end: 4px !important;
  }
}
</style>
"""

OVERVIEW_CSS = """
<style id="sequoia-overview-css">
:root {
  --canvas: #f3f5f9 !important;
  --canvas-elevated: #ffffff !important;
  --sq-bg: #f3f5f9;
  --sq-card: #ffffff;
  --sq-surface-2: #f8fafc;
  --sq-border: #e2e8f0;
  --sq-text: #0f172a;
  --sq-muted: #64748b;
  --sq-accent: #2563eb;
  --sq-accent-soft: rgba(37, 99, 235, 0.10);
  --sq-ok: #16a34a;
  --sq-ok-bg: #dcfce7;
  --sq-shadow: 0 6px 24px rgba(15, 23, 42, 0.055);
}
:root.night-mode,
.nightMode {
  --canvas: #1c1d1f !important;
  --canvas-elevated: #25272a !important;
  --sq-bg: #1c1d1f;
  --sq-card: #25272a;
  --sq-surface-2: #2e3035;
  --sq-border: #3a3d44;
  --sq-text: #eceef1;
  --sq-muted: #9599a3;
  --sq-accent: #f0a33b;
  --sq-accent-soft: rgba(240, 163, 59, 0.14);
  --sq-ok: #6ea586;
  --sq-ok-bg: #202b25;
  --sq-shadow: 0 6px 26px rgba(0, 0, 0, 0.36);
}
*, *::before, *::after {
  box-sizing: border-box;
}
::-webkit-scrollbar { width: 8px; height: 8px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: var(--sq-border); border-radius: 4px; }
::-webkit-scrollbar-thumb:hover { background: var(--sq-muted); }
html {
  background: var(--sq-bg) !important;
  margin: 0 !important;
  padding: 0 !important;
  overflow-x: hidden !important;
}
body {
  background: var(--sq-bg) !important;
  color: var(--sq-text);
  font-family: "Segoe UI Variable", "Segoe UI", "Microsoft YaHei UI", -apple-system, sans-serif !important;
  overflow-x: hidden !important;
  margin: 0 !important;
  padding: 8px 0 20px !important;
}
button[class^="sq-"], button[class*=" sq-"],
.fancy button[class^="sq-"], .fancy button[class*=" sq-"],
.isWin button[class^="sq-"], .isWin button[class*=" sq-"],
button[class^="sq-"]:hover, button[class*=" sq-"]:hover,
.fancy button[class^="sq-"]:hover, .fancy button[class*=" sq-"]:hover,
button[class^="sq-"]:active, button[class*=" sq-"]:active,
.fancy button[class^="sq-"]:active, .fancy button[class*=" sq-"]:active {
  margin: 0 !important;
  box-shadow: none !important;
  background-image: none !important;
  transform: none !important;
  outline: none !important;
}
center > table, .container {
  box-sizing: border-box;
  width: min(620px, calc(100vw - 32px));
  background: var(--sq-card);
  border: 1px solid var(--sq-border);
  border-radius: 18px;
  padding: 24px 28px !important;
  box-shadow: var(--sq-shadow);
  margin-top: 20px !important;
}
h3 {
  font-size: 19px !important;
  font-weight: 700 !important;
  width: min(620px, calc(100vw - 32px));
  margin: 18px auto 0 !important;
  text-align: center;
  color: var(--sq-text);
}
#study,
.fancy button#study {
  margin: 0 !important;
  border-radius: 11px !important;
  padding: 10px 30px !important;
  font-size: 14.5px !important;
  font-weight: 700 !important;
  border: 1px solid #2563eb !important;
  color: #ffffff !important;
  background: linear-gradient(135deg, #2563eb 0%, #3b82f6 100%) !important;
  box-shadow: 0 4px 12px rgba(37, 99, 235, 0.26) !important;
  transform: none !important;
  transition: box-shadow 0.14s ease !important;
}
#study:hover,
.fancy button#study:hover {
  margin: 0 !important;
  border-color: #1d4ed8 !important;
  color: #ffffff !important;
  background: linear-gradient(135deg, #1d4ed8 0%, #2563eb 100%) !important;
  box-shadow: 0 6px 16px rgba(37, 99, 235, 0.34) !important;
  transform: none !important;
}
:root.night-mode #study,
:root.night-mode .fancy button#study,
.nightMode #study,
.nightMode.fancy button#study {
  border-color: #b87328 !important;
  background: linear-gradient(135deg, #c97e2c 0%, #b36b2d 100%) !important;
  box-shadow: 0 4px 12px rgba(201, 126, 44, 0.24) !important;
}
:root.night-mode #study:hover,
:root.night-mode .fancy button#study:hover,
.nightMode #study:hover,
.nightMode.fancy button#study:hover {
  border-color: #c97e2c !important;
  background: linear-gradient(135deg, #d68a38 0%, #c17737 100%) !important;
  box-shadow: 0 6px 16px rgba(201, 126, 44, 0.30) !important;
}
.sq-ov-actions {
  box-sizing: border-box;
  width: min(620px, calc(100vw - 32px));
  margin: 12px auto 0;
  padding: 10px 14px;
  background: var(--sq-card);
  border: 1px solid var(--sq-border);
  border-radius: 13px;
  box-shadow: var(--sq-shadow);
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 8px;
}
.sq-ov-fold {
  box-sizing: border-box;
  width: min(620px, calc(100vw - 32px));
  margin: 12px auto 0;
  background: var(--sq-card);
  border: 1px solid var(--sq-border);
  border-radius: 13px;
  box-shadow: var(--sq-shadow);
  overflow: hidden;
  text-align: center;
}
.sq-ov-fold > summary {
  list-style: none;
  padding: 9px 14px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--sq-muted);
  cursor: pointer;
  user-select: none;
  transition: background 0.14s ease, color 0.14s ease;
}
.sq-ov-fold > summary::-webkit-details-marker {
  display: none;
}
.sq-ov-fold > summary:hover {
  background: var(--sq-surface-2);
  color: var(--sq-accent);
}
.sq-drill-actions {
  display:flex;
  flex:1 0 100%;
  min-width:0;
  gap:8px;
  flex-wrap:wrap;
  justify-content:center;
}
.sq-drill-actions button { max-width:100%; overflow-wrap:anywhere; }
.sq-ov-fold-body {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
  padding: 10px 14px 12px;
  border-top: 1px dashed var(--sq-border);
}
.sq-ov-btn, .sq-fin-btn,
.fancy button.sq-ov-btn, .fancy button.sq-fin-btn {
  appearance: none !important;
  -webkit-appearance: none !important;
  border: 1px solid var(--sq-border) !important;
  background: var(--sq-surface-2) !important;
  color: var(--sq-text) !important;
  font-size: 12.5px !important;
  font-weight: 600 !important;
  line-height: 1.4 !important;
  border-radius: 9px !important;
  padding: 7px 14px !important;
  cursor: pointer;
  transition: border-color 0.14s ease, color 0.14s ease, background-color 0.14s ease;
}
.sq-ov-btn:hover, .sq-fin-btn:hover,
.fancy button.sq-ov-btn:hover, .fancy button.sq-fin-btn:hover {
  border-color: var(--sq-accent) !important;
  color: var(--sq-accent) !important;
  background: var(--sq-accent-soft) !important;
}
.sq-fin-btn.primary,
.fancy button.sq-fin-btn.primary {
  background: linear-gradient(135deg, #2563eb 0%, #3b82f6 100%) !important;
  border-color: #2563eb !important;
  color: #ffffff !important;
  box-shadow: 0 3px 10px rgba(37, 99, 235, 0.24) !important;
}
.sq-fin-btn.primary:hover,
.fancy button.sq-fin-btn.primary:hover {
  background: linear-gradient(135deg, #1d4ed8 0%, #2563eb 100%) !important;
  border-color: #1d4ed8 !important;
  color: #ffffff !important;
  box-shadow: 0 3px 10px rgba(37, 99, 235, 0.30) !important;
}
:root.night-mode .sq-fin-btn.primary,
:root.night-mode .fancy button.sq-fin-btn.primary,
.nightMode .sq-fin-btn.primary,
.nightMode.fancy button.sq-fin-btn.primary {
  background: linear-gradient(135deg, #c97e2c 0%, #b36b2d 100%) !important;
  border-color: #b87328 !important;
  box-shadow: 0 3px 10px rgba(201, 126, 44, 0.24) !important;
}
:root.night-mode .sq-fin-btn.primary:hover,
:root.night-mode .fancy button.sq-fin-btn.primary:hover,
.nightMode .sq-fin-btn.primary:hover,
.nightMode.fancy button.sq-fin-btn.primary:hover {
  background: linear-gradient(135deg, #d68a38 0%, #c17737 100%) !important;
  border-color: #c97e2c !important;
  box-shadow: 0 3px 10px rgba(201, 126, 44, 0.30) !important;
}
.sq-fin-btn.warn,
.fancy button.sq-fin-btn.warn {
  border-color: #f59e0b !important;
  color: #b45309 !important;
  background: rgba(245, 158, 11, 0.10) !important;
}
:root.night-mode .sq-fin-btn.warn,
:root.night-mode .fancy button.sq-fin-btn.warn,
.nightMode .sq-fin-btn.warn,
.nightMode.fancy button.sq-fin-btn.warn {
  border-color: #b87328 !important;
  color: #f4c27f !important;
  background: rgba(240, 163, 59, 0.16) !important;
}

/* Finished-deck replacement card */
.sq-ico {
  display: inline-block;
  flex-shrink: 0;
  vertical-align: -2px;
}
.sq-fin-card {
  box-sizing: border-box;
  width: min(680px, calc(100vw - 32px));
  margin: 18px auto 0;
  padding: 22px 24px 18px;
  background: var(--sq-card);
  border: 1px solid var(--sq-border);
  border-radius: 18px;
  box-shadow: var(--sq-shadow);
  text-align: center;
}
.sq-fin-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 12px;
  border-radius: 999px;
  background: var(--sq-ok-bg);
  color: var(--sq-ok);
  font-size: 12.5px;
  font-weight: 700;
  margin-bottom: 10px;
}
.sq-fin-title {
  margin: 0 0 6px;
  font-size: 20px;
  font-weight: 700;
  color: var(--sq-text);
}
.sq-fin-sub {
  font-size: 13px;
  color: var(--sq-muted);
  margin-bottom: 16px;
}
.sq-fin-prog {
  margin: 0 auto 18px;
  padding: 12px 14px;
  border-radius: 12px;
  background: var(--sq-surface-2);
  border: 1px solid var(--sq-border);
  text-align: start;
}
.sq-fin-prog-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 12.5px;
  color: var(--sq-muted);
  margin-bottom: 7px;
}
.sq-fin-prog-head b {
  color: var(--sq-text);
}
.sq-fin-bar {
  height: 8px;
  border-radius: 999px;
  background: var(--sq-border);
  overflow: hidden;
}
.sq-fin-bar-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #2563eb, #10b981);
}
:root.night-mode .sq-fin-bar-fill,
.nightMode .sq-fin-bar-fill {
  background: linear-gradient(90deg, #c8863c, #7e9b76);
}
.sq-fin-pills {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
  margin: 0 auto 18px;
}
.sq-fin-pill {
  padding: 5px 12px;
  border-radius: 999px;
  background: var(--sq-surface-2);
  border: 1px solid var(--sq-border);
  font-size: 12.5px;
  color: var(--sq-muted);
}
.sq-fin-pill b {
  color: var(--sq-text);
}
.sq-fin-cta {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
}
.sq-fin-card .sq-ov-fold {
  width: 100%;
  margin-top: 14px;
  box-shadow: none;
}
.sq-fin-btn.accent,
.fancy button.sq-fin-btn.accent {
  border-color: var(--sq-accent) !important;
  color: var(--sq-accent) !important;
  background: var(--sq-accent-soft) !important;
}
.sq-fin-btn.accent:hover,
.fancy button.sq-fin-btn.accent:hover {
  background: var(--sq-accent) !important;
  color: #ffffff !important;
  border-color: var(--sq-accent) !important;
}

/* Finished-deck 3-tab Quick Word Review Card */
.sq-fin-words-card {
  box-sizing: border-box;
  width: min(680px, calc(100vw - 32px));
  margin: 14px auto 26px;
  padding: 16px 18px 14px;
  background: var(--sq-card);
  border: 1px solid var(--sq-border);
  border-radius: 18px;
  box-shadow: var(--sq-shadow);
  text-align: start;
}
.sq-fw-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 12px;
}
.sq-fw-tabs {
  flex-wrap: wrap;
  max-width: 100%;
  box-sizing: border-box;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px;
  background: var(--sq-surface-2);
  border: 1px solid var(--sq-border);
  border-radius: 11px;
}
.sq-fw-tab,
.fancy button.sq-fw-tab {
  appearance: none !important;
  -webkit-appearance: none !important;
  border: none !important;
  background: transparent !important;
  color: var(--sq-muted) !important;
  font-size: 12.5px !important;
  font-weight: 600 !important;
  line-height: 1.35 !important;
  padding: 5px 11px !important;
  border-radius: 8px !important;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  transition: background 0.14s ease, color 0.14s ease;
}
.sq-fw-tab:hover,
.fancy button.sq-fw-tab:hover {
  color: var(--sq-text) !important;
  background: var(--sq-card) !important;
}
.sq-fw-tab.active,
.fancy button.sq-fw-tab.active {
  background: var(--sq-card) !important;
  color: var(--sq-accent) !important;
  box-shadow: 0 1px 4px rgba(15, 23, 42, 0.08) !important;
}
.sq-fw-tab-cnt {
  font-size: 11px;
  font-weight: 700;
  padding: 1px 6px;
  border-radius: 999px;
  background: var(--sq-surface-2);
  color: var(--sq-muted);
}
.sq-fw-tab.active .sq-fw-tab-cnt {
  background: var(--sq-accent-soft);
  color: var(--sq-accent);
}
.sq-fw-search {
  flex: 1 1 170px;
  max-width: 230px;
  min-width: 140px;
  height: 32px;
  padding: 0 11px;
  border-radius: 9px;
  border: 1px solid var(--sq-border);
  background: var(--sq-surface-2);
  color: var(--sq-text);
  font-size: 12.5px;
  outline: none;
  transition: border-color 0.14s ease, background 0.14s ease;
}
.sq-fw-search:focus {
  border-color: var(--sq-accent);
  background: var(--sq-card);
}
.sq-fw-list {
  display: flex;
  flex-direction: column;
  gap: 5px;
  max-height: 360px;
  overflow-y: auto;
  padding-inline-end: 2px;
}
.sq-fw-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 11px;
  border-radius: 10px;
  background: var(--sq-surface-2);
  border: 1px solid transparent;
  cursor: pointer;
  transition: border-color 0.13s ease, background 0.13s ease;
}
.sq-fw-main:focus-visible, .sq-fw-head button:focus-visible, .sq-fw-spk:focus-visible {
  outline: 2px solid var(--sq-accent);
  outline-offset: 2px;
  border-radius: 5px;
}
.sq-fw-row:focus-within,
.sq-fw-row:hover {
  border-color: var(--sq-accent);
  background: var(--sq-accent-soft);
}
.sq-fw-main {
  flex: 1 1 auto;
  min-width: 0;
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 4px 10px;
}
.sq-fw-word {
  font-size: 14px;
  font-weight: 700;
  color: var(--sq-text);
  word-break: break-word;
}
.sq-fw-phon {
  font-size: 12px;
  color: var(--sq-muted);
  font-family: "Segoe UI", "Consolas", sans-serif;
}
.sq-fw-gloss {
  font-size: 12.5px;
  color: var(--sq-muted);
  flex: 1 1 180px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.sq-fw-badge {
  flex: 0 0 auto;
  font-size: 11px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 999px;
  white-space: nowrap;
}
.sq-fw-badge.st-new {
  background: rgba(100, 116, 139, 0.12);
  color: var(--sq-muted);
}
.sq-fw-badge.st-learn {
  background: var(--sq-accent-soft);
  color: var(--sq-accent);
}
.sq-fw-badge.st-mature {
  background: var(--sq-ok-bg);
  color: var(--sq-ok);
}
.sq-fw-badge.st-lapse {
  background: rgba(239, 68, 68, 0.12);
  color: #dc2626;
}
:root.night-mode .sq-fw-badge.st-lapse,
.nightMode .sq-fw-badge.st-lapse {
  background: rgba(239, 68, 68, 0.18);
  color: #f87171;
}
.sq-fw-spk,
.fancy button.sq-fw-spk {
  appearance: none !important;
  -webkit-appearance: none !important;
  flex: 0 0 auto;
  width: 28px !important;
  height: 28px !important;
  padding: 0 !important;
  border-radius: 8px !important;
  border: 1px solid var(--sq-border) !important;
  background: var(--sq-card) !important;
  color: var(--sq-muted) !important;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: color 0.13s ease, border-color 0.13s ease;
}
.sq-fw-spk:hover,
.fancy button.sq-fw-spk:hover {
  color: var(--sq-accent) !important;
  border-color: var(--sq-accent) !important;
}
.sq-fw-empty {
  padding: 26px 14px;
  text-align: center;
  font-size: 13px;
  color: var(--sq-muted);
  border-radius: 10px;
  background: var(--sq-surface-2);
}
.sq-fw-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-top: 10px;
  font-size: 11.5px;
  color: var(--sq-muted);
}
.sq-fw-more,
.fancy button.sq-fw-more {
  appearance: none !important;
  -webkit-appearance: none !important;
  border: 1px solid var(--sq-border) !important;
  background: var(--sq-surface-2) !important;
  color: var(--sq-accent) !important;
  font-size: 12px !important;
  font-weight: 600 !important;
  padding: 4px 12px !important;
  border-radius: 8px !important;
  cursor: pointer;
}
@media (max-width: 600px) {
  center > table, .container {
    padding: 18px 16px !important;
    margin-top: 14px !important;
  }
  .sq-fin-card {
    padding: 20px 16px 16px;
    margin-top: 14px;
  }
  .sq-fin-words-card {
    padding: 14px 12px 12px;
  }
  .sq-fin-title {
    font-size: 18px;
  }
  .sq-fin-prog-head {
    flex-wrap: wrap;
    gap: 4px;
  }
  .sq-ov-btn, .sq-fin-btn,
  .fancy button.sq-ov-btn, .fancy button.sq-fin-btn {
    padding: 6px 11px !important;
    font-size: 12px !important;
  }
}
</style>
"""

BOTTOM_BAR_CSS = """
<style id="sequoia-bottombar-css">
:root {
  --canvas:#f3f5f9!important; --canvas-elevated:#fff!important;
  --bar-fg:#334155; --bar-muted:#52637b; --bar-line:#d5deec;
  --bar-primary:#2563eb; --bar-on:#fff; --bar-again:#bf3737; --bar-tint:#fff4f4;
}
:root.night-mode,.nightMode {
  --canvas:#1c1d1f!important; --canvas-elevated:#25272a!important;
  --bar-fg:#eceef1; --bar-muted:#c3c6cb; --bar-line:#42454b;
  --bar-primary:#e5a14f; --bar-on:#251a0c; --bar-again:#ffaaa2; --bar-tint:#382929;
  color-scheme:dark;
}
html,body,#outer {margin:0!important;border:0!important;background:var(--canvas)!important}
html,body {padding:0!important}
#outer {padding:3px 0 14px!important;font:14px "Segoe UI","Microsoft YaHei UI",sans-serif}
#innertable>tbody>tr>td.stat {display:none!important}
#middle {width:100%;padding:0!important;text-align:center}
#middle table {margin:auto;border-spacing:0}
#middle td {padding:2px clamp(2px,0.65vw,7px);color:var(--bar-muted)}
#middle button {
  font:600 14px/1.45 "Segoe UI","Microsoft YaHei UI",sans-serif!important;
  box-sizing:border-box;min-width:0!important;margin:0!important;
  background:var(--canvas-elevated)!important;color:var(--bar-fg)!important;
  border:1px solid var(--bar-line)!important;border-radius:12px!important;
  box-shadow:0 2px 5px #0f172a08!important;padding:9px 10px!important;cursor:pointer;
  transition:filter .12s,border-color .12s;white-space:normal;overflow-wrap:anywhere;
}
#middle button[data-ease]{width:clamp(65px,20vw,130px)!important;height:auto!important}
#middle button[data-ease="1"] {background:var(--bar-tint)!important;color:var(--bar-again)!important}
#middle button#ansbut,#middle button#defease {
  background:var(--bar-primary)!important;border-color:var(--bar-primary)!important;
  color:var(--bar-on)!important;box-shadow:0 4px 12px #1424451c!important
}
#middle button#ansbut {display:inline-flex!important;align-items:center!important;justify-content:center;gap:0;white-space:nowrap!important;min-width:min(200px,75vw)!important;padding:11px 24px!important;font-size:15px!important}
#middle button:hover {filter:brightness(.96);border-color:var(--bar-primary)!important}
#middle button:focus-visible {outline:2px solid var(--bar-primary);outline-offset:2px}
#middle button .nobold,#middle #ansbut .stattxt {
  display:block!important;position:static!important;float:none!important;
  margin:0 auto 2px!important;height:auto!important;width:auto!important;
  font:500 12px/1.35 "Segoe UI","Microsoft YaHei UI",sans-serif!important;
  color:inherit!important;opacity:.92
}
#middle #ansbut .stattxt:not(:empty) {
  display:inline-flex!important;align-items:center;gap:4px;white-space:nowrap!important;
  inset:auto!important;transform:none!important;vertical-align:middle;float:none!important;margin:0!important;margin-inline-start:14px!important;
  border-inline-start:1px solid currentColor;padding-inline-start:14px
}
#middle #ansbut .stattxt:empty,#middle button .nobold+br {display:none!important}
#middle #ansbut .stattxt * {color:inherit!important;position:static!important;transform:none!important;line-height:inherit!important}
#middle #ansbut .stattxt u {font-weight:800;text-underline-offset:2px}
#middle .stat2 {font-size:12px;line-height:1.6}
#middle button[data-ease] {display:inline-flex!important;flex-direction:column!important;align-items:center!important;justify-content:center!important;gap:2px;vertical-align:middle;min-height:50px!important;padding:4px!important}
#middle button[data-ease] .nobold {order:2!important;position:static!important;inset:auto!important;transform:none!important;margin:0!important;padding:0!important;line-height:1.4!important;font-weight:400!important;opacity:.86;align-self:center!important}
#middle button[data-ease] br {display:none!important}
#middle td:has(> #ansbut .new-count), #middle center:has(button[data-ease] .nobold):not(:has(.sq-counts)) {padding-top:25px!important}

#middle .sq-counts {display:flex;justify-content:center;flex-wrap:wrap;gap:3px 16px;font:13px/1.45 "Segoe UI","Microsoft YaHei UI",sans-serif;color:var(--bar-muted);margin:0 auto 6px;max-width:96vw}
#middle .sq-counts span {white-space:nowrap}
#middle .sq-counts b {color:var(--bar-fg);margin-inline-start:4px}
#middle button#ansbut {padding:9px 26px!important}
#middle table:has(button[data-ease]) {table-layout:fixed;max-width:100vw}

@media(max-width:480px){#middle button[data-ease]{padding:7px 3px!important;font-size:12px!important}}
</style>
"""


def review_bar_script(shortcut: bool = False) -> str:
    labels = [i18n.tr(k) for k in ("bar_new","bar_learn","bar_review","bar_confirm" if shortcut else "bar_next")]
    return """<script>
    (() => {
      const labels = LABELS;
      function setup(){
        const mid=document.querySelector("#middle");
        if(!mid) return;
        function render(){
          const stats=mid.querySelector("#ansbut .stattxt");
          const grade=mid.querySelector("button[data-ease]");
          if(!stats && !grade) return;
          const host=stats ? stats.closest("td") : grade.closest("table")?.parentElement;
          if(!host || host.querySelector(".sq-counts")) return;
          const row=document.createElement("div");
          row.className="sq-counts";
          if(stats){
            const nums=["new","learn","review"].map(k=>stats.querySelector("."+k+"-count")?.textContent.trim());
            if(!nums.every(Boolean)) return;
            nums.forEach((n,i)=>{
              const part=document.createElement("span"), value=document.createElement("b");
              value.textContent=n;
              part.append(labels[i],value);row.append(part);
            });
            stats.remove();
          } else {
            if(!mid.querySelector("[data-ease] .nobold")) return;
            row.textContent=labels[3];
          }
          host.prepend(row);
        }
        new MutationObserver(render).observe(mid,{childList:true,subtree:true});
        render();
      }
      if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",setup);else setup();
    })();
    </script>""".replace("LABELS", json.dumps(labels))


def is_night_mode() -> bool:
    """Return True if Anki is currently using dark mode."""
    try:
        from aqt.theme import theme_manager
        return bool(getattr(theme_manager, "night_mode", False))
    except Exception:
        return False


def get_main_window_qss(night_mode: bool = False) -> tuple[str, str]:
    """Return (menubar_qss, centralwidget_qss) matching the unified Light/Dark canvas."""
    if night_mode:
        bg, card, border = "#1c1d1f", "#25272a", "#3a3d44"
        text, muted, accent = "#eceef1", "#9599a3", "#f0a33b"
        accent_soft = "rgba(240, 163, 59, 0.14)"
    else:
        bg, card, border = "#f3f5f9", "#ffffff", "#e2e8f0"
        text, muted, accent = "#0f172a", "#475569", "#2563eb"
        accent_soft = "rgba(37, 99, 235, 0.10)"

    menubar_qss = f"""
QMenuBar {{
  background-color: {bg};
  color: {muted};
  border: none;
  padding: 2px 8px 0 8px;
  font-family: "Segoe UI Variable", "Segoe UI", "Microsoft YaHei UI", sans-serif;
  font-size: 12px;
}}
QMenuBar::item {{
  background: transparent;
  padding: 3px 8px;
  border-radius: 6px;
  margin: 1px 1px;
}}
QMenuBar::item:selected, QMenuBar::item:pressed {{
  background-color: {accent_soft};
  color: {accent};
}}
QMenu {{
  background-color: {card};
  color: {text};
  border: 1px solid {border};
  border-radius: 8px;
  padding: 6px 4px;
  icon-size: 14px;
}}
QMenu::item {{
  padding: 6px 26px 6px 14px;
  margin: 1px 4px;
  border-radius: 6px;
  min-height: 20px;
}}
QMenu::indicator {{
  width: 14px;
  height: 14px;
  margin-left: 4px;
}}
QMenu::right-arrow {{
  margin-right: 6px;
}}
QMenu::item:selected {{
  background-color: {accent_soft};
  color: {accent};
}}
QMenu::separator {{
  height: 1px;
  background: {border};
  margin: 5px 10px;
}}
"""
    central_qss = (
        f"QWidget#centralwidget {{ background-color: {bg}; border: none; }}"
        f"QFrame[frameShape=\"4\"], QFrame[frameShape=\"5\"] {{ color: {bg}; background-color: {bg}; max-height: 0px; border: none; }}"
    )
    return menubar_qss, central_qss


_ANKI_CANVAS_SYNCED: bool = False
_LAST_APP_PALETTE_NIGHT: bool | None = None


class fast_theme_switch:
    """Context manager that makes a light/dark switch cheap and flicker-free.

    1. Freezes repaints on every visible top-level window so the whole UI is repainted once at the end
       (instead of progressively while Anki re-applies palette + application stylesheet).
    2. Skips Anki's redundant ``QApplication.setStyle()`` when the requested widget style class is already active
       (a theme change only needs palette + stylesheet; re-creating the style forces a full extra re-polish).
    """

    def __init__(self) -> None:
        self._frozen: list[Any] = []
        self._app: Any = None
        self._patched = False

    def __enter__(self) -> "fast_theme_switch":
        try:
            from aqt.qt import QApplication

            self._app = QApplication.instance()
            for w in QApplication.topLevelWidgets():
                try:
                    if w.isVisible() and w.updatesEnabled():
                        w.setUpdatesEnabled(False)
                        self._frozen.append(w)
                except Exception:
                    pass
            app = self._app
            if app is not None and "setStyle" not in getattr(app, "__dict__", {}):
                orig = app.setStyle

                def _set_style_once(style: Any = None, *a: Any, **k: Any) -> Any:
                    try:
                        cur = app.style()
                        if (
                            style is not None
                            and not isinstance(style, str)
                            and cur is not None
                            and cur.objectName()
                            and cur.objectName() == style.objectName()
                        ):
                            return None
                    except Exception:
                        pass
                    return orig(style, *a, **k)

                app.setStyle = _set_style_once  # type: ignore[method-assign]
                self._patched = True
        except Exception:
            pass
        return self

    def __exit__(self, *exc: Any) -> bool:
        try:
            if self._patched and self._app is not None:
                try:
                    del self._app.__dict__["setStyle"]
                except Exception:
                    pass
        except Exception:
            pass
        for w in self._frozen:
            try:
                w.setUpdatesEnabled(True)
                w.update()
            except Exception:
                pass
        self._frozen = []
        return False


def sync_anki_canvas_colors() -> None:
    """Align Anki's built-in CANVAS palette tokens with Antiempty Desk so WebViews never flash mismatched colors."""
    global _ANKI_CANVAS_SYNCED
    if _ANKI_CANVAS_SYNCED:
        return
    try:
        import _aqt.colors as _ac

        if isinstance(getattr(_ac, "CANVAS", None), dict):
            _ac.CANVAS["light"] = "#f3f5f9"
            _ac.CANVAS["dark"] = "#1c1d1f"
        if isinstance(getattr(_ac, "CANVAS_ELEVATED", None), dict):
            _ac.CANVAS_ELEVATED["light"] = "#ffffff"
            _ac.CANVAS_ELEVATED["dark"] = "#25272a"
        _ANKI_CANVAS_SYNCED = True
    except Exception:
        pass


def _disable_qt_combo_roll_effect() -> None:
    """Disable Qt's legacy Windows QRollEffect on QComboBox popups.

    QRollEffect unrolls a grabbed bitmap row-by-row from bottom up, clipping away the top
    rounded corners until the final frame when it snaps to the real translucent container.
    """
    try:
        from aqt.qt import QApplication, Qt

        qapp = QApplication.instance()
        if qapp is not None and qapp.isEffectEnabled(Qt.UIEffect.UI_AnimateCombo):
            qapp.setEffectEnabled(Qt.UIEffect.UI_AnimateCombo, False)
    except Exception:
        pass


def sync_app_palette(night: bool | None = None) -> None:
    """Keep QApplication's Window/Base palette aligned with active theme so new dialogs never flash wrong background."""
    global _LAST_APP_PALETTE_NIGHT
    _disable_qt_combo_roll_effect()
    eff_night = is_night_mode() if night is None else bool(night)
    if _LAST_APP_PALETTE_NIGHT is eff_night:
        return
    try:
        from aqt.qt import QApplication, QColor, QPalette

        qapp = QApplication.instance()
        if qapp is None or not hasattr(qapp, "palette") or not hasattr(qapp, "setPalette"):
            return
        bg_hex = "#1c1d1f" if eff_night else "#f3f5f9"
        fg_hex = "#eceef1" if eff_night else "#0f172a"
        pal = qapp.palette()
        qbg = QColor(bg_hex)
        qfg = QColor(fg_hex)
        pal.setColor(QPalette.ColorRole.Window, qbg)
        pal.setColor(QPalette.ColorRole.Base, qbg)
        pal.setColor(QPalette.ColorRole.WindowText, qfg)
        pal.setColor(QPalette.ColorRole.Text, qfg)
        qapp.setPalette(pal)
        _LAST_APP_PALETTE_NIGHT = eff_night
    except Exception:
        pass


def install_canvas_guard(view: Any, night: bool | None = None) -> None:
    """Install a DocumentCreation QWebEngineScript so the page background matches active theme before first paint."""
    if view is None:
        return
    eff_night = is_night_mode() if night is None else bool(night)
    if getattr(view, "_sq_canvas_guard_night", None) is eff_night:
        return
    bg_hex = "#1c1d1f" if eff_night else "#f3f5f9"
    try:
        from aqt.qt import QWebEngineScript

        page = view.page() if hasattr(view, "page") else None
        scripts = page.scripts() if (page is not None and hasattr(page, "scripts")) else None
        if scripts is None:
            return
        script_name = "sequoia-canvas-guard"
        for existing in list(scripts.find(script_name)):
            scripts.remove(existing)
        sc = QWebEngineScript()
        sc.setName(script_name)
        sc.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
        sc.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
        sc.setRunsOnSubFrames(False)
        sc.setSourceCode(
            "(function(){"
            f"var bg={json.dumps(bg_hex)};"
            "var de=document.documentElement;"
            "if(de){de.style.backgroundColor=bg;}"
            "var id='sq-canvas-guard-style';"
            "var el=document.getElementById(id);"
            "if(!el){el=document.createElement('style');el.id=id;}"
            "el.textContent=':root{--canvas:'+bg+'!important;}html,body{background-color:'+bg+'!important;}';"
            "var host=document.head||de;"
            "if(host&&el.parentNode!==host){host.appendChild(el);}"
            "})();"
        )
        scripts.insert(sc)
        try:
            setattr(view, "_sq_canvas_guard_night", eff_night)
        except Exception:
            pass
    except Exception:
        pass


def tint_webview(view: Any, night: bool | None = None) -> None:
    """Idempotently tint a QWebEngineView via QWebEnginePage.setBackgroundColor + QPalette + DocumentCreation guard."""
    if view is None:
        return
    eff_night = is_night_mode() if night is None else bool(night)
    bg_hex = "#1c1d1f" if eff_night else "#f3f5f9"
    try:
        from aqt.qt import QColor, QPalette

        qbg = QColor(bg_hex)
        if getattr(view, "_sq_wv_bg_night", None) is not eff_night:
            if hasattr(view, "palette") and hasattr(view, "setPalette"):
                pal = view.palette()
                pal.setColor(QPalette.ColorRole.Window, qbg)
                pal.setColor(QPalette.ColorRole.Base, qbg)
                view.setPalette(pal)
            if hasattr(view, "setAutoFillBackground"):
                view.setAutoFillBackground(True)
            try:
                setattr(view, "_sq_wv_bg_night", eff_night)
            except Exception:
                pass
        if hasattr(view, "page"):
            page = view.page()
            if page is not None and hasattr(page, "setBackgroundColor"):
                cur_bg = page.backgroundColor() if hasattr(page, "backgroundColor") else None
                if cur_bg is None or cur_bg != qbg:
                    page.setBackgroundColor(qbg)
        install_canvas_guard(view, eff_night)
    except Exception:
        pass


def guard_webview_bar_heights(mw_obj: Any = None) -> None:
    """Prevent Anki's Top/Bottom WebView `_onHeight(0)` from collapsing prelocked bars during startup.

    During `AnkiQt.moveToState('deckBrowser')`, Anki calls `bottomWeb.adjustHeightToFit()`
    before `DeckBrowser._drawButtons()` has populated HTML. When `bottomWeb` still holds the
    blank `force_load_hack()` document, `offsetHeight` returns `0` and collapses the bar to 0px,
    causing a visible vertical jump when buttons finish loading moments later.
    """
    try:
        from aqt.webview import AnkiWebView

        if not getattr(AnkiWebView, "_sq_patched_on_height", False):
            orig_on_height = AnkiWebView._onHeight

            def _sq_on_height(self_wv: Any, qvar: Any) -> Any:
                try:
                    min_h = int(getattr(self_wv, "_sq_bar_min_height", 0) or 0)
                except Exception:
                    min_h = 0
                if min_h > 0:
                    if qvar is None:
                        return None
                    try:
                        val = int(qvar)
                    except Exception:
                        val = 0
                    if val <= 4:
                        return None
                    val = max(min_h, val)
                    return orig_on_height(self_wv, val)
                return orig_on_height(self_wv, qvar)

            AnkiWebView._onHeight = _sq_on_height  # type: ignore[method-assign]
            AnkiWebView._sq_patched_on_height = True  # type: ignore[attr-defined]
    except Exception:
        pass

    if mw_obj is not None:
        for attr in ("toolbarWeb", "bottomWeb"):
            wv = getattr(mw_obj, attr, None)
            if wv is not None:
                try:
                    setattr(wv, "_sq_bar_min_height", 32)
                except Exception:
                    pass
        tb_wv = getattr(getattr(mw_obj, "toolbar", None), "web", None)
        if tb_wv is not None:
            try:
                setattr(tb_wv, "_sq_bar_min_height", 32)
            except Exception:
                pass


def prelock_main_layout(mw_obj: Any) -> None:
    """Lock toolbar/bottom webview initial heights and layout stretches before first show.

    Prevents Anki's TopWebView from grabbing ~50% of the window height prior to its
    async JS `adjustHeightToFit()` callback (which otherwise flashes a tall empty top
    band above an uncommitted black MainWebView compositor surface).
    """
    if mw_obj is None:
        return
    night = is_night_mode()
    try:
        guard_webview_bar_heights(mw_obj)
        tweb = getattr(mw_obj, "toolbarWeb", None) or getattr(getattr(mw_obj, "toolbar", None), "web", None)
        sweb = getattr(mw_obj, "bottomWeb", None)
        mweb = getattr(mw_obj, "web", None)
        for wv in (tweb, mweb, sweb):
            if wv is not None:
                tint_webview(wv, night)
        if tweb is not None and hasattr(tweb, "setFixedHeight"):
            cur_th = int(tweb.maximumHeight()) if hasattr(tweb, "maximumHeight") else 999999
            if cur_th > 200 or cur_th <= 4:
                tweb.setFixedHeight(44)
        if sweb is not None and hasattr(sweb, "setFixedHeight"):
            cur_sh = int(sweb.maximumHeight()) if hasattr(sweb, "maximumHeight") else 999999
            if cur_sh > 200 or cur_sh <= 4:
                sweb.setFixedHeight(44)
        ml = getattr(mw_obj, "mainLayout", None)
        if ml is not None and hasattr(ml, "setStretch") and hasattr(ml, "count") and ml.count() >= 3:
            ml.setStretch(0, 0)
            ml.setStretch(1, 1)
            ml.setStretch(2, 0)
            if hasattr(ml, "setSpacing"):
                ml.setSpacing(0)
            if hasattr(ml, "setContentsMargins"):
                ml.setContentsMargins(0, 0, 0, 0)
    except Exception:
        pass


def arm_window_first_paint_reveal(
    win: Any,
    webview: Any,
    ready_predicate: Any = None,
    timeout_ms: int = 900,
    allow_offscreen: bool = False,
    extra_webviews: Any = None,
    wait_for_paint_signal: bool = False,
) -> Any:
    """Keep a Qt window invisible (opacity 0) until its WebEngine surface commits its first real frame.

    Eliminates the Windows Qt6 WebEngine D3D11/ANGLE solid-black rectangle flash and
    mid-layout homepage pop-in during cold startup and when opening SvelteKit dialogs
    (ImportDialog / NewDeckStats). Always restores opacity to 1.0 via a hard failsafe timer
    and disconnects loadFinished listeners once revealed.
    """
    def _noop() -> None:
        return None

    if win is None or not hasattr(win, "setWindowOpacity"):
        return _noop
    if not allow_offscreen and os.environ.get("QT_QPA_PLATFORM", "").strip().lower() == "offscreen":
        return _noop
    existing = getattr(win, "_sq_reveal_fn", None)
    if callable(existing) and getattr(win, "_sq_reveal_armed", False):
        return existing

    try:
        from aqt.qt import QTimer
    except Exception:
        return _noop

    extras = [w for w in (extra_webviews or ()) if w is not None and w is not webview]
    state: dict[str, Any] = {
        "revealed": False,
        "raf_pending": False,
        "main_loaded": False,
        "paint_signaled": False,
        "pending_extras": set(range(len(extras))),
        "extra_grace_started": False,
    }
    connected_slots: list[tuple[Any, Any]] = []

    def _disconnect_all() -> None:
        for sig_obj, slot_fn in connected_slots:
            try:
                sig_obj.disconnect(slot_fn)
            except Exception:
                pass
        connected_slots.clear()

    def _reveal() -> None:
        if state["revealed"]:
            return
        state["revealed"] = True
        _disconnect_all()
        try:
            setattr(win, "_sq_reveal_armed", False)
            setattr(win, "_sq_first_paint_ack", None)
        except Exception:
            pass
        try:
            win.setWindowOpacity(1.0)
        except Exception:
            pass

    def _finish_after_paint() -> None:
        if state["revealed"]:
            return
        # Allow ~2 vsync frames (~34ms) after renderer double-rAF signal for DWM SwapChain presentation
        try:
            QTimer.singleShot(34, _reveal)
        except Exception:
            _reveal()

    def _schedule_raf_reveal() -> None:
        if state["revealed"] or state["raf_pending"]:
            return
        state["raf_pending"] = True
        if state["paint_signaled"]:
            _finish_after_paint()
            return
        try:
            page = webview.page() if (webview is not None and hasattr(webview, "page")) else None
            if page is not None and hasattr(page, "runJavaScript"):
                if wait_for_paint_signal:
                    # Flush renderer layout and let double-rAF pycmd signal trigger _finish_after_paint,
                    # with a tight 135ms fallback in case pycmd isn't wired on this view.
                    page.runJavaScript(
                        "document.body ? document.body.offsetHeight : 0;",
                        lambda _res=None: QTimer.singleShot(135, _reveal),
                    )
                    QTimer.singleShot(220, _reveal)
                else:
                    # Force renderer layout flush, then wait ~3 vsync frames (55ms) for D3D11 SwapChain commit
                    page.runJavaScript(
                        "document.body ? document.body.offsetHeight : 0;",
                        lambda _res=None: QTimer.singleShot(55, _reveal),
                    )
                    QTimer.singleShot(160, _reveal)
                return
        except Exception:
            pass
        QTimer.singleShot(55, _reveal)

    def _maybe_proceed_reveal() -> None:
        if state["revealed"] or state["raf_pending"]:
            return
        if not state["main_loaded"]:
            return
        if not state["pending_extras"]:
            _schedule_raf_reveal()
            return
        if not state["extra_grace_started"]:
            state["extra_grace_started"] = True
            try:
                QTimer.singleShot(140, _schedule_raf_reveal)
            except Exception:
                _schedule_raf_reveal()

    def _on_first_paint_ack() -> None:
        state["paint_signaled"] = True
        if state["revealed"]:
            return
        if callable(ready_predicate):
            try:
                if not ready_predicate():
                    return
            except Exception:
                pass
        state["main_loaded"] = True
        if not state["pending_extras"]:
            _finish_after_paint()
        elif not state["extra_grace_started"]:
            state["extra_grace_started"] = True
            try:
                QTimer.singleShot(120, _finish_after_paint)
            except Exception:
                _finish_after_paint()

    try:
        win.setWindowOpacity(0.0)
        setattr(win, "_sq_reveal_armed", True)
        setattr(win, "_sq_reveal_fn", _schedule_raf_reveal)
        setattr(win, "_sq_first_paint_ack", _on_first_paint_ack)
    except Exception:
        return _noop

    def _on_load_finished(_ok: bool = True) -> None:
        if state["revealed"] or state["raf_pending"]:
            return
        if callable(ready_predicate):
            try:
                if not ready_predicate():
                    return
            except Exception:
                pass
        state["main_loaded"] = True
        _maybe_proceed_reveal()

    if webview is not None and hasattr(webview, "loadFinished"):
        try:
            webview.loadFinished.connect(_on_load_finished)
            connected_slots.append((webview.loadFinished, _on_load_finished))
        except Exception:
            pass

    for idx_ex, wv_ex in enumerate(extras):
        if hasattr(wv_ex, "loadFinished"):
            def _make_extra_cb(i_ex: int) -> Any:
                def _on_ex_done(_ok: bool = True) -> None:
                    state["pending_extras"].discard(i_ex)
                    if state["main_loaded"] and not state["pending_extras"]:
                        if state["paint_signaled"]:
                            _finish_after_paint()
                        else:
                            _maybe_proceed_reveal()
                return _on_ex_done

            cb_ex = _make_extra_cb(idx_ex)
            try:
                wv_ex.loadFinished.connect(cb_ex)
                connected_slots.append((wv_ex.loadFinished, cb_ex))
            except Exception:
                state["pending_extras"].discard(idx_ex)
        else:
            state["pending_extras"].discard(idx_ex)

    try:
        QTimer.singleShot(max(200, int(timeout_ms)), _reveal)
    except Exception:
        _reveal()

    return _schedule_raf_reveal


def inject_webview_user_css(view: Any, script_name: str, css_text: str) -> None:
    """Install a DocumentReady QWebEngineScript so custom CSS applies before first paint (zero unstyled flash)."""
    if view is None or not css_text:
        return
    try:
        from aqt.qt import QWebEngineScript

        page = view.page() if hasattr(view, "page") else None
        scripts = page.scripts() if (page is not None and hasattr(page, "scripts")) else None
        if scripts is None:
            return
        for existing in list(scripts.find(script_name)):
            scripts.remove(existing)
        sc = QWebEngineScript()
        sc.setName(script_name)
        sc.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentReady)
        sc.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
        sc.setRunsOnSubFrames(False)
        css_js = json.dumps(css_text)
        sc.setSourceCode(
            "(function(){"
            f"var id={json.dumps(script_name)};"
            "var el=document.getElementById(id);"
            "if(!el){el=document.createElement('style');el.id=id;}"
            f"el.textContent={css_js};"
            "var host=document.head||document.documentElement;"
            "if(host&&el.parentNode!==host){host.appendChild(el);}"
            "})();"
        )
        scripts.insert(sc)
    except Exception:
        pass


def _has_native_win_id(widget: Any) -> bool:
    """Return True if widget already has an allocated native Win32 HWND (avoid premature winId() flash)."""
    if widget is None:
        return False
    test_attr = getattr(widget, "testAttribute", None)
    if callable(test_attr):
        try:
            from aqt.qt import Qt

            return bool(test_attr(Qt.WidgetAttribute.WA_WState_Created))
        except Exception:
            return False
    return True


def _apply_win32_dark_titlebar(widget: Any, night: bool) -> None:
    import os

    if os.name != "nt" or widget is None:
        return
    if not _has_native_win_id(widget):
        return
    try:
        import ctypes
        from ctypes import wintypes

        win_id_fn = getattr(widget, "winId", None)
        if not callable(win_id_fn):
            return
        hwnd = int(win_id_fn())
        if not hwnd:
            return
        prev_state = getattr(widget, "_sq_win32_titlebar_state", None)
        if prev_state == (hwnd, bool(night)):
            return

        dwmapi = ctypes.windll.dwmapi
        dwmapi.DwmSetWindowAttribute.argtypes = [
            wintypes.HWND,
            wintypes.DWORD,
            ctypes.c_void_p,
            wintypes.DWORD,
        ]
        dwmapi.DwmSetWindowAttribute.restype = ctypes.c_long

        val = ctypes.c_int(1 if night else 0)
        res = dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(val), ctypes.sizeof(val))
        if res != 0:
            dwmapi.DwmSetWindowAttribute(hwnd, 19, ctypes.byref(val), ctypes.sizeof(val))

        # Windows 11 Build 22000+: DWMWA_CAPTION_COLOR (35) & DWMWA_TEXT_COLOR (36)
        # BGR format: 0x00BBGGRR; match canvas #1c1d1f (dark) and #f3f5f9 (light)
        cap_color = ctypes.c_uint32(0x001F1D1C if night else 0x00F9F5F3)
        dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(cap_color), ctypes.sizeof(cap_color))
        text_color = ctypes.c_uint32(0x00F1EEEC if night else 0x002A170F)
        dwmapi.DwmSetWindowAttribute(hwnd, 36, ctypes.byref(text_color), ctypes.sizeof(text_color))

        try:
            setattr(widget, "_sq_win32_titlebar_state", (hwnd, bool(night)))
        except Exception:
            pass

        # Only trigger non-client frame repaint when switching theme on an ALREADY visible window
        # (avoids the jarring white/frame jump when a dialog first opens!)
        is_vis = bool(widget.isVisible()) if hasattr(widget, "isVisible") else False
        if is_vis and prev_state is not None:
            user32 = ctypes.windll.user32
            user32.SetWindowPos.argtypes = [
                wintypes.HWND,
                wintypes.HWND,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                wintypes.UINT,
            ]
            user32.SetWindowPos.restype = wintypes.BOOL
            user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0002 | 0x0001 | 0x0004 | 0x0010 | 0x0020)
    except Exception:
        pass


def _schedule_titlebar_reapply(widget: Any) -> None:
    """Attach a zero-flicker Qt event filter so Win32 dark titlebar & icon apply right at WinIdChange/Show."""
    if widget is None:
        return
    if _has_native_win_id(widget):
        _apply_win32_dark_titlebar(widget, is_night_mode())
        _apply_win32_hicon(widget)
    _install_win32_polish_filter(widget)


def apply_main_window_theme(mw_obj: Any, hide_menubar: bool = True) -> None:
    """Style Anki's native QMenuBar, centralwidget, titlebar, and WebEngine backgrounds seamlessly and idempotently."""
    if mw_obj is None or getattr(mw_obj, "form", None) is None:
        return
    sync_anki_canvas_colors()
    night = is_night_mode()
    sync_app_palette(night)
    _apply_win32_dark_titlebar(mw_obj, night)
    _schedule_titlebar_reapply(mw_obj)

    target_state = (bool(night), bool(hide_menubar))
    prev_state = getattr(mw_obj, "_sq_main_theme_state", None)
    if prev_state != target_state:
        menubar_qss, central_qss = get_main_window_qss(night)
        bg_hex = "#1c1d1f" if night else "#f3f5f9"
        try:
            from aqt.qt import QColor, QPalette

            qbg = QColor(bg_hex)
            for host in (mw_obj, getattr(mw_obj.form, "centralwidget", None)):
                if host is None:
                    continue
                if hasattr(host, "palette") and hasattr(host, "setPalette"):
                    pal = host.palette()
                    pal.setColor(QPalette.ColorRole.Window, qbg)
                    pal.setColor(QPalette.ColorRole.Base, qbg)
                    host.setPalette(pal)
                if hasattr(host, "setAutoFillBackground"):
                    host.setAutoFillBackground(True)
        except Exception:
            pass

        menubar = getattr(mw_obj.form, "menubar", None)
        if menubar is not None:
            if hasattr(menubar, "setStyleSheet"):
                menubar.setStyleSheet(menubar_qss)
            if hasattr(menubar, "setVisible"):
                menubar.setVisible(not bool(hide_menubar))
        cw = getattr(mw_obj.form, "centralwidget", None)
        if cw is not None:
            if hasattr(cw, "setStyleSheet"):
                cw.setStyleSheet(central_qss)
            try:
                cw_lay = cw.layout() if hasattr(cw, "layout") else None
                if cw_lay is not None:
                    cw_lay.setSpacing(0)
                    cw_lay.setContentsMargins(0, 0, 0, 0)
            except Exception:
                pass
        try:
            setattr(mw_obj, "_sq_main_theme_state", target_state)
        except Exception:
            pass

    tb_web = getattr(getattr(mw_obj, "toolbar", None), "web", None)
    for view in (
        getattr(mw_obj, "web", None),
        getattr(mw_obj, "bottomWeb", None),
        tb_web,
    ):
        tint_webview(view, night)


def status_color(kind: str = "muted") -> str:
    """Return a Light/Dark theme-aware semantic text color for Qt status labels."""
    night = is_night_mode()
    if night:
        palette = {
            "ok": "#6ea586",
            "err": "#e07b72",
            "warn": "#f0b265",
            "accent": "#f0a33b",
            "muted": "#9599a3",
        }
    else:
        palette = {
            "ok": "#16a34a",
            "err": "#dc2626",
            "warn": "#d97706",
            "accent": "#2563eb",
            "muted": "#64748b",
        }
    return palette.get(kind, palette["muted"])


_DIALOG_QSS_CACHE: dict[bool, str] = {}
_POPUP_QSS_CACHE: dict[bool, str] = {}


def get_qt_dialog_qss(night_mode: bool = False) -> str:
    """Return cohesive Light/Dark PyQt6 QSS matching the web card design system (cached)."""
    key = bool(night_mode)
    cached = _DIALOG_QSS_CACHE.get(key)
    if cached is not None:
        return cached
    if key:
        p = {
            "bg": "#1c1d1f",
            "card": "#25272a",
            "surf2": "#2e3035",
            "border": "#3a3d44",
            "hover": "#33363c",
            "text": "#eceef1",
            "muted": "#9599a3",
            "accent": "#f0a33b",
            "accent_hover": "#f6b756",
            "accent_soft": "rgba(240, 163, 59, 0.15)",
            "primary_bg": "#e39b45",
            "primary_hover": "#efad5c",
            "warn_border": "#b87328",
            "warn_text": "#f4c27f",
            "warn_bg": "rgba(240, 163, 59, 0.15)",
            "ok_bg": "rgba(110, 165, 134, 0.16)",
            "ok_border": "#528268",
            "ok_text": "#8ec2a5",
            "bad_bg": "rgba(224, 123, 114, 0.16)",
            "bad_border": "#b85c54",
            "bad_text": "#e07b72",
            "import_hero_bg": "#28241e",
            "import_hero_border": "#c78b36",
            "dis_bg": "#202226",
            "dis_border": "#2d3036",
            "dis_text": "#5e636e",
        }
    else:
        p = {
            "bg": "#f3f5f9",
            "card": "#ffffff",
            "surf2": "#f8fafc",
            "border": "#e2e8f0",
            "hover": "#f1f5f9",
            "text": "#0f172a",
            "muted": "#64748b",
            "accent": "#2563eb",
            "accent_hover": "#1d4ed8",
            "accent_soft": "rgba(37, 99, 235, 0.10)",
            "primary_bg": "#2563eb",
            "primary_hover": "#1d4ed8",
            "warn_border": "#f59e0b",
            "warn_text": "#b45309",
            "warn_bg": "rgba(245, 158, 11, 0.10)",
            "ok_bg": "#dcfce7",
            "ok_border": "#16a34a",
            "ok_text": "#15803d",
            "bad_bg": "#fee2e2",
            "bad_border": "#dc2626",
            "bad_text": "#dc2626",
            "import_hero_bg": "#eff6ff",
            "import_hero_border": "#93c5fd",
            "dis_bg": "#e8edf4",
            "dis_border": "#d9e1ec",
            "dis_text": "#94a3b8",
        }

    chk_png = os.path.join(os.path.dirname(__file__), "check_mark.png")
    chk_img_rule = (
        f'  image: url("{chk_png.replace(os.sep, "/")}");\n'
        if os.path.isfile(chk_png)
        else ""
    )
    chev_png = os.path.join(
        os.path.dirname(__file__),
        "chevron_down_dark.png" if night_mode else "chevron_down_light.png",
    )
    chev_img_rule = (
        f'  image: url("{chev_png.replace(os.sep, "/")}");\n'
        if os.path.isfile(chev_png)
        else ""
    )

    qss_out = f"""
QDialog {{
  background-color: {p['bg']};
  color: {p['text']};
  font-family: "Segoe UI Variable", "Segoe UI", "Microsoft YaHei UI", sans-serif;
  font-size: 13px;
}}
QFrame#sqCard {{
  background-color: {p['card']};
  border: 1px solid {p['border']};
  border-radius: 14px;
}}
QFrame#sqPlanAdviceCard {{
  background-color: {p['surf2']};
  border: 1px solid {p['border']};
  border-radius: 12px;
}}
QLabel#sqFormLabel {{
  color: {p['muted']};
  font-size: 12.5px;
  font-weight: 600;
  background: transparent;
}}
QLabel#sqPlanBadgeOk {{
  background-color: {p['ok_bg']};
  color: {p['ok_text']};
  border: 1px solid {p['ok_border']};
  border-radius: 10px;
  padding: 2px 10px;
  font-size: 11.5px;
  font-weight: 700;
}}
QLabel#sqPlanBadgeWarn {{
  background-color: {p['warn_bg']};
  color: {p['warn_text']};
  border: 1px solid {p['warn_border']};
  border-radius: 10px;
  padding: 2px 10px;
  font-size: 11.5px;
  font-weight: 700;
}}
QLabel#sqPlanBadgeErr {{
  background-color: {p['bad_bg']};
  color: {p['bad_text']};
  border: 1px solid {p['bad_border']};
  border-radius: 10px;
  padding: 2px 10px;
  font-size: 11.5px;
  font-weight: 700;
}}
QLabel#sqFieldErr {{
  color: {p['bad_text']};
  font-size: 12px;
  font-weight: 600;
  background: transparent;
}}
QLabel#sqPlanAlgoHint {{
  color: {p['accent']};
  font-size: 12px;
  font-weight: 600;
  background: transparent;
}}
QFrame#sqStatTile {{
  background-color: {p['card']};
  border: 1px solid {p['border']};
  border-radius: 12px;
}}
QFrame#sqImportHero {{
  background-color: {p['import_hero_bg']};
  border: 1.5px solid {p['import_hero_border']};
  border-radius: 12px;
}}
QLabel#sqImportHeroTitle {{
  font-size: 15px;
  font-weight: 700;
  color: {p['text']};
}}
QFrame#sqImportHero QPushButton#sqPrimaryBtn {{
  font-size: 14px;
  font-weight: 700;
  padding: 10px 22px;
  border-radius: 9px;
}}
QLabel {{
  background: transparent;
  color: {p['text']};
}}
QLabel#sqDlgTitle {{
  font-size: 16px;
  font-weight: 700;
  color: {p['text']};
}}
QLabel#sqDlgSub {{
  font-size: 12.5px;
  color: {p['muted']};
}}
QLabel#sqSecTitle {{
  font-size: 12.5px;
  font-weight: 700;
  color: {p['muted']};
}}
QLabel#sqStatVal {{
  font-size: 22px;
  font-weight: 700;
  color: {p['accent']};
}}
QLabel#sqStatLbl {{
  font-size: 12px;
  color: {p['muted']};
}}
QLabel#sqPillBadge {{
  background-color: {p['accent_soft']};
  color: {p['accent']};
  font-size: 12px;
  font-weight: 700;
  border-radius: 10px;
  padding: 3px 10px;
}}
QPushButton {{
  background-color: {p['card']};
  color: {p['text']};
  border: 1px solid {p['border']};
  border-radius: 9px;
  padding: 6px 14px;
  font-size: 12.5px;
  font-weight: 600;
}}
QPushButton:hover {{
  border-color: {p['accent']};
  color: {p['accent']};
  background-color: {p['accent_soft']};
}}
QPushButton:disabled {{
  color: {p['dis_text']};
  background-color: {p['dis_bg']};
  border: 1px solid {p['dis_border']};
  font-weight: 500;
}}
QPushButton#sqPrimaryBtn {{
  background-color: {p['primary_bg']};
  border: 1px solid {p['primary_bg']};
  color: {"#271c10" if night_mode else "#ffffff"};
  font-weight: 700;
  padding: 7px 18px;
}}
QPushButton#sqPrimaryBtn:hover {{
  background-color: {p['primary_hover']};
  border-color: {p['primary_hover']};
  color: {"#271c10" if night_mode else "#ffffff"};
}}
QPushButton#sqPrimaryBtn:disabled {{
  background-color: {p['dis_bg']};
  border: 1px solid {p['dis_border']};
  color: {p['dis_text']};
  font-weight: 500;
}}
QPushButton#sqSoftBtn {{
  background-color: {p['accent_soft']};
  border: 1px solid transparent;
  color: {p['accent']};
}}
QPushButton#sqSoftBtn:hover {{
  border-color: {p['accent']};
}}
QPushButton#sqSoftBtn:disabled {{
  background-color: {p['dis_bg']};
  border: 1px solid {p['dis_border']};
  color: {p['dis_text']};
  font-weight: 500;
}}
QPushButton#sqWarnBtn {{
  background-color: {p['warn_bg']};
  border: 1px solid {p['warn_border']};
  color: {p['warn_text']};
}}
QPushButton#sqWarnBtn:disabled {{
  background-color: {p['dis_bg']};
  border: 1px solid {p['dis_border']};
  color: {p['dis_text']};
  font-weight: 500;
}}
QPushButton#sqGhostBtn {{
  background-color: {p['card']};
  border: 1px solid {p['border']};
  color: {p['text']};
  font-weight: 600;
}}
QPushButton#sqGhostBtn:hover {{
  border-color: {p['accent']};
  background-color: {p['accent_soft']};
  color: {p['accent']};
}}
QPushButton#sqGhostBtn:disabled {{
  background-color: {p['dis_bg']};
  border: 1px solid {p['dis_border']};
  color: {p['dis_text']};
  font-weight: 500;
}}
QFrame#sqPaymentCard {{
  background: {"#2c2e31" if night_mode else "#f7f9fc"};
  border: 1px solid {"#58595b" if night_mode else "#c9d2df"};
  border-radius: 12px;
}}
QFrame#sqPaymentCard[brand="wechat"] {{
  background: {"#2c2e31" if night_mode else "#f2fbf6"};
  border-color: {"#58595b" if night_mode else "#a8e5c5"};
}}
QFrame#sqPaymentCard[brand="alipay"] {{
  background: {"#2c2e31" if night_mode else "#f1f7ff"};
  border-color: {"#58595b" if night_mode else "#b2d3ff"};
}}
QFrame#sqPaymentDot {{
  border: none;
  border-radius: 3px;
}}
QFrame[brand="wechat"] QFrame#sqPaymentDot {{
  background: {"#70a68e" if night_mode else "#07C160"};
}}
QFrame[brand="alipay"] QFrame#sqPaymentDot {{
  background: {"#799cc0" if night_mode else "#1677FF"};
}}
QFrame[brand="wechat"] QLabel#sqPaymentName {{
  color: {"#dad7d2" if night_mode else "#07C160"};
}}
QFrame[brand="alipay"] QLabel#sqPaymentName {{
  color: {"#dad7d2" if night_mode else "#1677FF"};
}}
QFrame#sqCodePaper {{
  background: {"#efe9de" if night_mode else "#ffffff"};
  border: 1px solid {"#dcd5c8" if night_mode else "#e0e6ef"};
  border-radius: 9px;
}}
QLabel#sqPaymentName {{
  font-size: 13px;
  font-weight: 600;
  color: {"#dad7d2" if night_mode else "#374459"};
}}
QPushButton:focus, QPushButton#sqGhostBtn:focus, QPushButton#sqSoftBtn:focus,
QListWidget:focus, QListView#sqVocabulary:focus, QTableWidget:focus {{
  border: 1px solid {p['accent']};
}}
QPushButton#sqPrimaryBtn:focus {{
  border: 1px solid {"#ffe2b2" if night_mode else "#143a88"};
}}
QPushButton#sqChipBtn {{
  background-color: {p['surf2']};
  color: {p['muted']};
  border: 1px solid {p['border']};
  border-radius: 7px;
  padding: 4px 10px;
  font-size: 12px;
  font-weight: 600;
}}
QPushButton#sqChipBtn:hover {{
  border-color: {p['accent']};
  color: {p['accent']};
  background-color: {p['accent_soft']};
}}
QPushButton#sqChipBtn:checked {{
  background-color: {p['accent_soft']};
  border-color: {p['accent']};
  color: {p['accent']};
  font-weight: 700;
}}
QPushButton#sqDayToggle {{
  background-color: {p['surf2']};
  color: {p['muted']};
  border: 1px solid {p['border']};
  border-radius: 8px;
  padding: 6px 4px;
  font-size: 12.5px;
  font-weight: 600;
}}
QPushButton#sqDayToggle:hover {{
  border-color: {p['accent']};
  color: {p['accent']};
}}
QPushButton#sqDayToggle:checked {{
  background-color: {p['accent_soft']};
  border-color: {p['accent']};
  color: {p['accent']};
  font-weight: 700;
}}
QPushButton#sqOptBtn {{
  background-color: {p['card']};
  color: {p['text']};
  border: 1px solid {p['border']};
  border-radius: 10px;
  padding: 9px 14px;
  font-size: 13px;
  font-weight: 600;
  text-align: left;
}}
QPushButton#sqOptBtn:hover {{
  border-color: {p['accent']};
  background-color: {p['accent_soft']};
  color: {p['accent']};
}}
QPushButton#sqOptBtnOk {{
  background-color: {p['ok_bg']};
  border: 1px solid {p['ok_border']};
  color: {p['ok_text']};
  border-radius: 10px;
  padding: 9px 14px;
  font-size: 13px;
  font-weight: 700;
  text-align: left;
}}
QPushButton#sqOptBtnBad {{
  background-color: {p['bad_bg']};
  border: 1px solid {p['bad_border']};
  color: {p['bad_text']};
  border-radius: 10px;
  padding: 9px 14px;
  font-size: 13px;
  font-weight: 600;
  text-align: left;
}}
QPushButton#sqOptBtnSel {{
  background-color: {p['accent_soft']};
  border: 1.5px solid {p['accent']};
  color: {p['accent']};
  border-radius: 10px;
  padding: 9px 14px;
  font-size: 13px;
  font-weight: 700;
  text-align: left;
}}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTextEdit, QTextBrowser {{
  background-color: {p['surf2']};
  color: {p['text']};
  border: 1px solid {p['border']};
  border-radius: 9px;
  padding: 6px 11px;
  min-height: 22px;
  selection-background-color: {p['accent_soft']};
}}
QComboBox {{
  combobox-popup: 0;
  padding: 6px 12px;
  min-height: 24px;
  font-size: 13px;
  font-weight: 500;
}}
QComboBox:hover {{
  background-color: {p['card']};
  border-color: {p['muted']};
}}
QComboBox:on {{
  background-color: {p['card']};
  border-color: {p['accent']};
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QTextEdit:focus, QTextBrowser:focus {{
  border-color: {p['accent']};
}}
QLineEdit[sqInvalid="true"] {{
  border: 1.5px solid {p['bad_border']};
  background-color: {p['bad_bg']};
}}
QFrame#sqDateBox {{
  background-color: {p['surf2']};
  border: 1px solid {p['border']};
  border-radius: 9px;
  min-height: 36px;
}}
QFrame#sqDateBox:hover {{
  background-color: {p['card']};
  border-color: {p['muted']};
}}
QFrame#sqDateBox[sqFocused="true"] {{
  background-color: {p['card']};
  border: 1px solid {p['accent']};
}}
QFrame#sqDateBox[sqInvalid="true"] {{
  border: 1.5px solid {p['bad_border']};
  background-color: {p['bad_bg']};
}}
QLineEdit#sqDateSeg {{
  background: transparent;
  border: none;
  border-radius: 4px;
  padding: 2px 1px;
  min-height: 22px;
  color: {p['text']};
  font-size: 13px;
  font-weight: 500;
  selection-background-color: {p['accent_soft']};
  selection-color: {p['accent']};
}}
QLineEdit#sqDateSeg:focus {{
  border: none;
  background-color: {p['accent_soft']};
}}
QFrame#sqDateSep {{
  background-color: {p['muted']};
  border: none;
  border-radius: 1px;
}}
QToolButton#sqDateClearBtn {{
  background: transparent;
  color: {p['muted']};
  border: none;
  border-radius: 10px;
  font-size: 13px;
  font-weight: 700;
  min-width: 20px;
  max-width: 20px;
  min-height: 20px;
  max-height: 20px;
  padding: 0;
}}
QToolButton#sqDateClearBtn:hover {{
  background-color: {p['accent_soft']};
  color: {p['accent']};
}}
QFrame#sqCalCard {{
  background-color: {p['card']};
  border: 1px solid {p['border']};
  border-radius: 12px;
}}
QPushButton#sqCalNavBtn {{
  background-color: {p['surf2']};
  color: {p['text']};
  border: 1px solid {p['border']};
  border-radius: 8px;
  font-size: 15px;
  font-weight: 700;
  min-width: 30px;
  max-width: 30px;
  min-height: 30px;
  max-height: 30px;
  padding: 0;
}}
QPushButton#sqCalNavBtn:hover {{
  background-color: {p['accent_soft']};
  border-color: {p['accent']};
  color: {p['accent']};
}}
QPushButton#sqCalNavBtn:disabled {{
  background-color: {p['dis_bg']};
  border-color: {p['dis_border']};
  color: {p['dis_text']};
}}
QLabel#sqCalWk {{
  color: {p['muted']};
  background: transparent;
  font-size: 12px;
  font-weight: 600;
  padding: 4px 0;
}}
QLabel#sqCalWkEnd {{
  color: {p['accent']};
  background: transparent;
  font-size: 12px;
  font-weight: 600;
  padding: 4px 0;
}}
QPushButton#sqCalDay {{
  background-color: transparent;
  color: {p['text']};
  border: 1px solid transparent;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 500;
  min-width: 38px;
  min-height: 32px;
  padding: 0;
}}
QPushButton#sqCalDay:hover {{
  background-color: {p['accent_soft']};
  color: {p['accent']};
}}
QPushButton#sqCalDay[sqOtherMonth="true"] {{
  color: {p['muted']};
}}
QPushButton#sqCalDay[sqToday="true"] {{
  border: 1px solid {p['border']};
}}
QPushButton#sqCalDay[sqSelected="true"] {{
  background-color: {p['primary_bg']};
  color: {"#271c10" if night_mode else "#ffffff"};
  border: 1px solid {p['primary_bg']};
  font-weight: 700;
}}
QPushButton#sqCalDay[sqSelected="true"]:hover {{
  background-color: {p['primary_hover']};
  color: {"#271c10" if night_mode else "#ffffff"};
}}
QPushButton#sqCalDay:disabled {{
  background-color: transparent;
  border-color: transparent;
  color: {p['dis_text']};
  font-weight: 400;
}}
QPushButton#sqCalDay[sqToday="true"]:disabled {{
  border: 1px solid {p['border']};
}}
QLabel#sqCalPreview {{
  color: {p['accent']};
  background-color: {p['accent_soft']};
  border-radius: 7px;
  padding: 3px 9px;
  font-size: 12.5px;
  font-weight: 700;
}}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled {{
  color: {p['muted']};
  background-color: {p['bg']};
  border-color: {p['border']};
}}
QComboBox::drop-down {{
  subcontrol-origin: padding;
  subcontrol-position: top right;
  width: 30px;
  border: none;
  background: transparent;
}}
QComboBox::down-arrow {{
{chev_img_rule}  width: 14px;
  height: 14px;
}}
QComboBox QAbstractItemView {{
  background-color: {p['card']};
  color: {p['text']};
  border: 1px solid {p['border']};
  border-radius: 11px;
  padding: 4px;
  selection-background-color: {p['accent_soft']};
  selection-color: {p['accent']};
  outline: 0;
}}
QComboBox QAbstractItemView::item {{
  min-height: 32px;
  padding: 4px 10px;
  border-radius: 7px;
  border: none;
}}
QRadioButton {{
  spacing: 9px;
  color: {p['text']};
  font-size: 13px;
  min-height: 24px;
  padding: 3px 2px;
  background: transparent;
}}
QRadioButton::indicator {{
  width: 16px;
  height: 16px;
  border-radius: 9px;
  border: 1.5px solid {p['muted']};
  background-color: {p['surf2']};
}}
QRadioButton::indicator:hover {{
  border-color: {p['accent']};
}}
QRadioButton::indicator:checked {{
  border: 5px solid {p['accent']};
  background-color: {p['card']};
  width: 8px;
  height: 8px;
}}
QCheckBox {{
  spacing: 9px;
  color: {p['text']};
  font-size: 13px;
  min-height: 24px;
  padding: 3px 2px;
  background: transparent;
}}
QCheckBox:disabled {{
  color: {p['muted']};
}}
QCheckBox::indicator {{
  width: 16px;
  height: 16px;
  border-radius: 4px;
  border: 1.5px solid {p['muted']};
  background-color: {p['surf2']};
}}
QCheckBox::indicator:hover {{
  border-color: {p['accent']};
}}
QCheckBox::indicator:checked {{
  border: 1.5px solid {p['accent']};
  background-color: {p['accent']};
{chk_img_rule}}}
QCheckBox::indicator:disabled {{
  border-color: {p['border']};
  background-color: {p['bg']};
}}
QCheckBox::indicator:checked:disabled {{
  background-color: {p['muted']};
  border-color: {p['muted']};
}}
QCheckBox#sqBoxOnly {{
  spacing: 0px;
  min-height: 20px;
  padding: 1px 0px;
  background: transparent;
}}
QRadioButton#sqBoxOnly {{
  spacing: 0px;
  min-height: 20px;
  padding: 1px 0px;
  background: transparent;
}}
QLabel#sqWrapOptLbl {{
  color: {p['text']};
  font-size: 13px;
  background: transparent;
  padding: 1px 0px;
}}
QLabel#sqWrapOptLbl:disabled {{
  color: {p['muted']};
}}
QTabWidget::pane {{
  background-color: {p['card']};
  border: 1px solid {p['border']};
  border-radius: 14px;
  top: -1px;
  padding: 8px;
}}
QTabWidget#sqFlatTabs::pane {{
  background-color: transparent;
  border: none;
  border-radius: 0px;
  top: 0px;
  padding: 0px;
}}
QTabBar::base {{
  border: none;
  background: transparent;
}}
QTabBar::tab {{
  background-color: transparent;
  color: {p['muted']};
  border: 1px solid transparent;
  border-radius: 10px;
  padding: 7px 16px;
  margin-right: 6px;
  margin-bottom: 8px;
  font-size: 13px;
  font-weight: 600;
}}
QTabBar::tab:hover {{
  background-color: {p['hover']};
  color: {p['text']};
}}
QTabBar::tab:selected {{
  background-color: {p['card']};
  border-color: {p['border']};
  color: {p['accent']};
}}
QListWidget, QListView#sqVocabulary {{
  background-color: {p['surf2']};
  color: {p['text']};
  border: 1px solid {p['border']};
  border-radius: 10px;
  padding: 4px;
  outline: 0;
}}
QListWidget::item, QListView#sqVocabulary::item {{
  padding: 7px 10px;
  border-radius: 7px;
  margin: 1px 0;
}}
QListWidget::item:hover, QListView#sqVocabulary::item:hover {{
  background-color: {p['hover']};
}}
QListWidget::item:selected, QListView#sqVocabulary::item:selected {{
  background-color: {p['accent_soft']};
  color: {p['accent']};
}}
QProgressBar {{
  border: none;
  border-radius: 4px;
  background-color: {p['border']};
  max-height: 8px;
  min-height: 8px;
  text-align: center;
}}
QProgressBar::chunk {{
  border-radius: 4px;
  background-color: {p['accent']};
}}
QTableWidget, QTableView {{
  background-color: {p['card']};
  alternate-background-color: {p['surf2']};
  color: {p['text']};
  border: 1px solid {p['border']};
  border-radius: 10px;
  gridline-color: {p['border']};
  selection-background-color: {p['accent_soft']};
  selection-color: {p['accent']};
  outline: 0;
}}
QTableWidget::item, QTableView::item {{
  padding: 5px 10px;
  border: none;
}}
QTableWidget::item:hover, QTableView::item:hover {{
  background-color: {p['hover']};
}}
QTableWidget::item:selected, QTableView::item:selected {{
  background-color: {p['accent_soft']};
  color: {p['accent']};
}}
QHeaderView::section {{
  background-color: {p['surf2']};
  color: {p['muted']};
  border: none;
  border-bottom: 1px solid {p['border']};
  border-right: 1px solid {p['border']};
  padding: 6px 10px;
  font-size: 12px;
  font-weight: 700;
}}
QHeaderView::section:last {{
  border-right: none;
}}
QTableCornerButton::section {{
  background-color: {p['surf2']};
  border: none;
  border-bottom: 1px solid {p['border']};
}}
QScrollArea, QScrollArea > QWidget > QWidget {{
  background-color: transparent;
  border: none;
}}
QScrollBar:vertical {{
  background: transparent;
  width: 8px;
  margin: 2px;
}}
QScrollBar::handle:vertical {{
  background: {p['border']};
  border-radius: 4px;
  min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{
  background: {p['muted']};
}}
QScrollBar:horizontal {{
  background: transparent;
  height: 8px;
  margin: 2px;
}}
QScrollBar::handle:horizontal {{
  background: {p['border']};
  border-radius: 4px;
  min-width: 24px;
}}
QScrollBar::add-line, QScrollBar::sub-line,
QScrollBar::add-page, QScrollBar::sub-page {{
  background: none;
  border: none;
  width: 0;
  height: 0;
}}
"""
    _DIALOG_QSS_CACHE[key] = qss_out
    return qss_out


def get_popup_menu_qss(night_mode: bool = False) -> str:
    """Return cohesive Light/Dark QSS for context/deck popup QMenus and submenus (cached)."""
    key = bool(night_mode)
    cached = _POPUP_QSS_CACHE.get(key)
    if cached is not None:
        return cached
    if key:
        card, border = "#25272a", "#3a3d44"
        text, accent = "#eceef1", "#f0a33b"
        accent_soft = "rgba(240, 163, 59, 0.16)"
    else:
        card, border = "#ffffff", "#e2e8f0"
        text, accent = "#0f172a", "#2563eb"
        accent_soft = "rgba(37, 99, 235, 0.10)"

    out = f"""
QMenu {{
  background-color: {card};
  color: {text};
  border: 1px solid {border};
  border-radius: 10px;
  padding: 5px;
  font-family: "Segoe UI Variable", "Segoe UI", "Microsoft YaHei UI", sans-serif;
  font-size: 13px;
}}
QMenu::item {{
  padding: 6px 26px 6px 14px;
  border-radius: 7px;
  margin: 1px 0;
}}
QMenu::item:selected {{
  background-color: {accent_soft};
  color: {accent};
}}
QMenu::item:disabled {{
  color: #94a3b8;
}}
QMenu::separator {{
  height: 1px;
  background: {border};
  margin: 4px 8px;
}}
"""
    _POPUP_QSS_CACHE[key] = out
    return out


def apply_popup_menu_theme(menu: Any) -> None:
    """Apply Light/Dark popup QMenu theme recursively with clean rounded corners."""
    if menu is None:
        return
    try:
        from aqt.qt import Qt

        if hasattr(menu, "setAttribute"):
            menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        if hasattr(menu, "setWindowFlags") and hasattr(menu, "windowFlags"):
            menu.setWindowFlags(
                menu.windowFlags()
                | Qt.WindowType.FramelessWindowHint
                | Qt.WindowType.NoDropShadowWindowHint
            )
    except Exception:
        pass
    qss = get_popup_menu_qss(is_night_mode())
    if hasattr(menu, "setStyleSheet"):
        menu.setStyleSheet(qss)
    if hasattr(menu, "actions"):
        for act in menu.actions():
            try:
                if hasattr(act, "text") and hasattr(act, "setText"):
                    t_a = act.text()
                    if t_a and "&" in t_a:
                        t_esc = qt_text(t_a)
                        if t_esc != t_a:
                            act.setText(t_esc)
            except Exception:
                pass
            sub = act.menu() if hasattr(act, "menu") else None
            if sub is not None:
                apply_popup_menu_theme(sub)


_APP_ICON_CACHE: Any = None
_APP_ICON_HOLIDAY_CACHE: Any = None
_WIN32_HICON_CACHE: dict[bool, tuple[int, int]] = {}
_DUP_TITLE_PREFIX_RE = re.compile(r"^\s*Antiempty\s+Desk\s*[·•\-—|:]+\s*", re.IGNORECASE)


def _sanitize_window_title(win: Any) -> None:
    """Prevent duplicate 'Antiempty Desk · X - Antiempty Desk' when Qt appends applicationDisplayName."""
    if win is None or not hasattr(win, "windowTitle") or not hasattr(win, "setWindowTitle"):
        return
    try:
        cur = str(win.windowTitle() or "")
        if not cur:
            return
        cleaned = _DUP_TITLE_PREFIX_RE.sub("", cur).strip()
        if cleaned and cleaned != cur:
            win.setWindowTitle(cleaned)
    except Exception:
        pass


def _get_win32_hicons(holiday: bool | None = None) -> tuple[int, int]:
    """Load and cache Win32 HICON handles once per process (zero disk I/O or handle leaks per dialog)."""
    use_hol = is_holiday_theme_enabled() if holiday is None else bool(holiday)
    if use_hol in _WIN32_HICON_CACHE:
        return _WIN32_HICON_CACHE[use_hol]
    if os.name != "nt":
        _WIN32_HICON_CACHE[use_hol] = (0, 0)
        return (0, 0)
    try:
        base = os.path.dirname(__file__)
        candidates = ("app_icon_holiday.ico", "app_icon.ico") if use_hol else ("app_icon.ico",)
        ico_path = ""
        for fn in candidates:
            p = os.path.join(base, fn)
            if os.path.isfile(p):
                ico_path = p
                break
        if ico_path:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.windll.user32
            user32.LoadImageW.argtypes = [
                wintypes.HINSTANCE,
                wintypes.LPCWSTR,
                wintypes.UINT,
                ctypes.c_int,
                ctypes.c_int,
                wintypes.UINT,
            ]
            user32.LoadImageW.restype = wintypes.HANDLE
            h_big = int(user32.LoadImageW(None, ico_path, 1, 48, 48, 0x00000010) or 0)
            h_small = int(user32.LoadImageW(None, ico_path, 1, 16, 16, 0x00000010) or 0)
            _WIN32_HICON_CACHE[use_hol] = (h_big, h_small)
            return (h_big, h_small)
    except Exception:
        pass
    _WIN32_HICON_CACHE[use_hol] = (0, 0)
    return (0, 0)


def _apply_win32_hicon(win: Any) -> None:
    """Send cached Win32 WM_SETICON only if the widget already has a native HWND."""
    if os.name != "nt" or win is None or not _has_native_win_id(win):
        return
    try:
        win_id_fn = getattr(win, "winId", None)
        if not callable(win_id_fn):
            return
        hwnd = int(win_id_fn())
        hol = is_holiday_theme_enabled()
        state_key = (hwnd, hol)
        if not hwnd or getattr(win, "_sq_win32_icon_hwnd", None) == state_key:
            return
        h_big, h_small = _get_win32_hicons(hol)
        if not h_big and not h_small:
            return
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        user32.SendMessageW.argtypes = [
            wintypes.HWND,
            wintypes.UINT,
            wintypes.WPARAM,
            wintypes.LPARAM,
        ]
        user32.SendMessageW.restype = ctypes.c_ssize_t
        if h_big:
            user32.SendMessageW(hwnd, 0x0080, 1, h_big)
        if h_small:
            user32.SendMessageW(hwnd, 0x0080, 0, h_small)
        try:
            setattr(win, "_sq_win32_icon_hwnd", state_key)
        except Exception:
            pass
    except Exception:
        pass


_AMP_ESCAPE_RE = re.compile(r"(?<!&)&(?!&)")


def qt_text(text: str) -> str:
    """Escape literal '&' as '&&' for Qt buttons/tabs/actions so '&' never turns into an underscore mnemonic."""
    s = str(text or "")
    if "&" not in s:
        return s
    return _AMP_ESCAPE_RE.sub("&&", s)


_wheel_guard_singleton: Any = None


def _get_no_closed_wheel_filter() -> Any:
    """Return a shared QObject event filter that blocks accidental wheel changes on closed QComboBox and unfocused spinboxes."""
    global _wheel_guard_singleton
    if _wheel_guard_singleton is not None:
        return _wheel_guard_singleton
    try:
        from aqt.qt import (
            QAbstractScrollArea,
            QAbstractSpinBox,
            QApplication,
            QComboBox,
            QEvent,
            QObject,
            QSlider,
        )

        class _SqNoClosedWheelFilter(QObject):
            def eventFilter(self, obj: Any, event: Any) -> bool:  # type: ignore[override]
                try:
                    if event is None or event.type() != QEvent.Type.Wheel:
                        return False
                    block = False
                    if isinstance(obj, QComboBox):
                        view = obj.view() if hasattr(obj, "view") else None
                        # Only allow wheel when the dropdown popup list itself is open
                        if view is None or not view.isVisible():
                            block = True
                    elif isinstance(obj, (QAbstractSpinBox, QSlider)):
                        if not obj.hasFocus():
                            block = True
                    if not block:
                        return False
                    # Forward wheel smoothly to nearest enclosing QAbstractScrollArea so page scrolling feels seamless
                    parent = obj.parentWidget() if hasattr(obj, "parentWidget") else None
                    while parent is not None:
                        if isinstance(parent, QAbstractScrollArea):
                            vbar = parent.verticalScrollBar()
                            if vbar is not None and vbar.maximum() > vbar.minimum():
                                QApplication.sendEvent(vbar, event)
                            break
                        parent = parent.parentWidget() if hasattr(parent, "parentWidget") else None
                    event.ignore()
                    return True
                except Exception:
                    return False

        app = QApplication.instance()
        _wheel_guard_singleton = _SqNoClosedWheelFilter(app)
        return _wheel_guard_singleton
    except Exception:
        return None


# Cache only Qt types. Each widget keeps its own parent, signals and state.
@cache
def _make_combo_item_delegate_type():
    from aqt.qt import (
        QColor,
        QPainter,
        QPainterPath,
        QPen,
        QRectF,
        QSize,
        QStyle,
        QStyledItemDelegate,
        QStyleOptionViewItem,
        Qt,
    )

    class _SqComboItemDelegate(QStyledItemDelegate):
        def __init__(self, parent_combo: Any, is_night: bool) -> None:
            super().__init__(parent_combo)
            self._combo = parent_combo
            self._night = bool(is_night)

        def set_night(self, is_night: bool) -> None:
            self._night = bool(is_night)

        def sizeHint(self, option: Any, index: Any) -> Any:  # type: ignore[override]
            opt = QStyleOptionViewItem(option)
            self.initStyleOption(opt, index)
            fm = opt.fontMetrics
            tw = fm.horizontalAdvance(str(opt.text or "")) if fm is not None else 60
            return QSize(max(tw + 48, 110), max(fm.height() + 14 if fm is not None else 34, 34))

        def paint(self, painter: Any, option: Any, index: Any) -> None:  # type: ignore[override]
            opt = QStyleOptionViewItem(option)
            self.initStyleOption(opt, index)
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

            is_night = self._night
            is_selected = bool(opt.state & QStyle.StateFlag.State_Selected)
            is_hover = bool(opt.state & QStyle.StateFlag.State_MouseOver)
            is_enabled = bool(opt.state & QStyle.StateFlag.State_Enabled)
            is_current = False
            try:
                is_current = int(index.row()) == int(self._combo.currentIndex())
            except Exception:
                pass

            rect = QRectF(opt.rect).adjusted(3.0, 2.0, -3.0, -2.0)

            if is_selected or is_hover:
                if is_selected:
                    bg = QColor(240, 163, 59, 44) if is_night else QColor(37, 99, 235, 28)
                else:
                    bg = QColor(51, 54, 60, 220) if is_night else QColor(241, 245, 249, 255)
                path = QPainterPath()
                path.addRoundedRect(rect, 7.0, 7.0)
                painter.fillPath(path, bg)

            if not is_enabled:
                fg = QColor("#6b707a") if is_night else QColor("#94a3b8")
            elif is_current or is_selected:
                fg = QColor("#f0a33b") if is_night else QColor("#1d4ed8")
            else:
                fg = QColor("#eceef1") if is_night else QColor("#0f172a")

            font = opt.font
            font.setWeight(600 if is_current else 400)
            painter.setFont(font)
            painter.setPen(fg)

            is_rtl = opt.direction == Qt.LayoutDirection.RightToLeft
            text_rect = rect.adjusted(28.0 if is_rtl else 10.0, 0.0, -10.0 if is_rtl else -28.0, 0.0)
            elided = painter.fontMetrics().elidedText(
                str(opt.text or ""),
                Qt.TextElideMode.ElideRight,
                max(10, int(text_rect.width())),
            )
            align = (
                (Qt.AlignmentFlag.AlignRight if is_rtl else Qt.AlignmentFlag.AlignLeft)
                | Qt.AlignmentFlag.AlignVCenter
            )
            painter.drawText(text_rect, align, elided)

            if is_current:
                cx = rect.left() + 14.0 if is_rtl else rect.right() - 15.0
                cy = rect.center().y()
                ck_color = QColor("#f0a33b") if is_night else QColor("#2563eb")
                pen = QPen(ck_color, 2.0)
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                painter.setPen(pen)
                ck_path = QPainterPath()
                ck_path.moveTo(cx - 4.2, cy + 0.2)
                ck_path.lineTo(cx - 1.2, cy + 3.2)
                ck_path.lineTo(cx + 4.4, cy - 3.0)
                painter.drawPath(ck_path)

            painter.restore()

    return _SqComboItemDelegate


def _make_combo_item_delegate(combo: Any, night: bool) -> Any:
    """Create a crisp HiDPI anti-aliased item delegate for QComboBox popups (rounded pill highlight + vector checkmark)."""
    return _make_combo_item_delegate_type()(combo, night)


def _apply_combo_popup_surface(lv: Any, night: bool) -> None:
    """Apply an explicit opaque rounded card surface to a polished QComboBox QListView (never transparent)."""
    try:
        from aqt.qt import QColor, QPalette

        card_bg = "#25272a" if night else "#ffffff"
        border_col = "#3f434c" if night else "#cbd5e1"
        scroll_col = "#4a4f59" if night else "#cbd5e1"
        text_col = "#eceef1" if night else "#0f172a"

        lv.setObjectName("sqComboPopupView")
        lv.setStyleSheet(
            f"""
QListView#sqComboPopupView {{
  background-color: {card_bg};
  color: {text_col};
  border: 1px solid {border_col};
  border-radius: 11px;
  padding: 5px;
  outline: 0;
}}
QListView#sqComboPopupView QScrollBar:vertical {{
  background: transparent;
  width: 6px;
  margin: 4px 1px;
}}
QListView#sqComboPopupView QScrollBar::handle:vertical {{
  background: {scroll_col};
  border-radius: 3px;
  min-height: 20px;
}}
QListView#sqComboPopupView QScrollBar::add-line:vertical,
QListView#sqComboPopupView QScrollBar::sub-line:vertical,
QListView#sqComboPopupView QScrollBar::add-page:vertical,
QListView#sqComboPopupView QScrollBar::sub-page:vertical {{
  background: none;
  border: none;
  height: 0px;
}}
"""
        )
        vp = lv.viewport() if hasattr(lv, "viewport") else None
        if vp is not None:
            vp.setObjectName("sqComboPopupViewport")
            vp.setAutoFillBackground(True)
            pal = vp.palette()
            pal.setColor(QPalette.ColorRole.Base, QColor(card_bg))
            pal.setColor(QPalette.ColorRole.Window, QColor(card_bg))
            vp.setPalette(pal)
            vp.setStyleSheet(f"#sqComboPopupViewport {{ background-color: {card_bg}; border: none; }}")
            vp.update()
    except Exception:
        pass


def compute_combo_popup_min_width(combo: Any, max_width: int = 620) -> int:
    """Compute ideal popup width so long QComboBox items never truncate with ellipsis."""
    if combo is None:
        return 0
    try:
        from aqt.qt import QFontMetrics

        view = combo.view() if hasattr(combo, "view") else None
        font = view.font() if view is not None else combo.font()
        fm = QFontMetrics(font)
        widest = 0
        for i in range(int(combo.count())):
            txt = str(combo.itemText(i) or "")
            if txt:
                w = int(fm.horizontalAdvance(txt))
                if w > widest:
                    widest = w
        if widest <= 0:
            return int(combo.width())
        # Padding: left/right item inset (24) + checkmark badge (28) + scrollbar & border margin (24)
        needed = widest + 76
        base_w = max(int(combo.width()), int(combo.minimumWidth()))
        return min(max(base_w, needed), max(base_w, int(max_width)))
    except Exception:
        return 0


@cache
def _combo_popup_filter_type():
    from aqt.qt import (
        QApplication,
        QEasingCurve,
        QEvent,
        QObject,
        QPoint,
        QPropertyAnimation,
        Qt,
    )

    def _should_fade() -> bool:
        try:
            qapp = QApplication.instance()
            if qapp is None:
                return False
            if str(qapp.platformName() or "").lower() in ("offscreen", "minimal"):
                return False
            return bool(qapp.isEffectEnabled(Qt.UIEffect.UI_General))
        except Exception:
            return False

    class _SqComboPopupRevealFilter(QObject):
        def __init__(self, cb: Any, cont: Any) -> None:
            super().__init__(cont)
            self._cb = cb
            self._cont = cont
            self._gap_applied = False
            self._anim = QPropertyAnimation(cont, b"windowOpacity", self)
            self._anim.setDuration(90)
            self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        def _apply_floating_gap(self) -> None:
            if self._gap_applied:
                return
            try:
                gap = 4
                cb = self._cb
                cont = self._cont
                cb_tl = cb.mapToGlobal(QPoint(0, 0))
                cb_bl = cb.mapToGlobal(QPoint(0, cb.height()))
                scr = None
                if hasattr(cb, "screen"):
                    scr = cb.screen()
                if scr is None:
                    qapp = QApplication.instance()
                    if qapp is not None and hasattr(qapp, "screenAt"):
                        scr = qapp.screenAt(cb_tl)
                    if scr is None and qapp is not None and hasattr(qapp, "primaryScreen"):
                        scr = qapp.primaryScreen()
                avail = scr.availableGeometry() if scr is not None else None
                max_pop_w = (avail.width() - 32) if avail is not None else 620
                ideal_w = compute_combo_popup_min_width(cb, max_width=min(620, max(240, max_pop_w)))
                if ideal_w > cont.width():
                    lv = cb.view() if hasattr(cb, "view") else None
                    if lv is not None:
                        lv.setMinimumWidth(ideal_w)
                    cont.setMinimumWidth(ideal_w)
                    cont.resize(ideal_w, cont.height())
                    if avail is not None and cont.x() + ideal_w > avail.right():
                        nx = max(avail.left() + 8, avail.right() - ideal_w + 1)
                        cont.move(nx, cont.y())
                cy = cont.y()
                ch = cont.height()
                if cy >= cb_bl.y() - 3:
                    ny = cy + gap
                    if avail is not None:
                        ny = min(ny, avail.bottom() - ch + 1)
                    if ny > cy:
                        cont.move(cont.x(), ny)
                elif cy + ch <= cb_tl.y() + 3:
                    ny = cy - gap
                    if avail is not None:
                        ny = max(ny, avail.top())
                    if ny < cy:
                        cont.move(cont.x(), ny)
                self._gap_applied = True
            except Exception:
                pass

        def eventFilter(self, obj: Any, ev: Any) -> bool:
            try:
                et = ev.type()
                if et == QEvent.Type.Show and not ev.spontaneous():
                    self._apply_floating_gap()
                    if _should_fade():
                        try:
                            self._anim.stop()
                            cur = float(self._cont.windowOpacity())
                            if cur >= 0.99:
                                cur = 0.0
                                self._cont.setWindowOpacity(0.0)
                            self._anim.setStartValue(cur)
                            self._anim.setEndValue(1.0)
                            self._anim.start()
                        except Exception:
                            self._cont.setWindowOpacity(1.0)
                    else:
                        self._cont.setWindowOpacity(1.0)
                elif et == QEvent.Type.Hide:
                    self._gap_applied = False
                    try:
                        self._anim.stop()
                    except Exception:
                        pass
                    if _should_fade():
                        try:
                            self._cont.setWindowOpacity(0.0)
                        except Exception:
                            pass
                    else:
                        try:
                            self._cont.setWindowOpacity(1.0)
                        except Exception:
                            pass
            except Exception:
                try:
                    self._cont.setWindowOpacity(1.0)
                except Exception:
                    pass
            return False

    return _SqComboPopupRevealFilter, _should_fade


def _install_combo_popup_reveal(combo: Any, container: Any) -> None:
    """Add auto-fit popup width, 4px floating breathing gap, and smooth whole-card fade-in."""
    if combo is None or container is None or getattr(container, "_sq_popup_reveal_installed", False):
        return
    try:
        filter_type, should_fade = _combo_popup_filter_type()
        flt = filter_type(combo, container)
        container.installEventFilter(flt)
        if should_fade() and not container.isVisible():
            container.setWindowOpacity(0.0)
        try:
            setattr(container, "_sq_popup_reveal_filter", flt)
            setattr(container, "_sq_popup_reveal_installed", True)
        except Exception:
            pass
    except Exception:
        try:
            container.setWindowOpacity(1.0)
        except Exception:
            pass


def polish_combobox(combo: Any, night: bool | None = None) -> Any:
    """Apply crisp HiDPI custom popup list, opaque rounded card, vector-checkmark delegate, and closed-wheel guard."""
    if combo is None:
        return combo
    _disable_qt_combo_roll_effect()
    eff_night = is_night_mode() if night is None else bool(night)
    try:
        from aqt.qt import QAbstractItemView, QFrame, QListView, Qt

        # 1. Disable accidental wheel scrolling while closed (must click to open first)
        combo.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        if not getattr(combo, "_sq_wheel_guard_installed", False):
            flt = _get_no_closed_wheel_filter()
            if flt is not None:
                combo.installEventFilter(flt)
                try:
                    setattr(combo, "_sq_wheel_guard_installed", True)
                except Exception:
                    pass

        # 2. Attach clean QListView + opaque card surface + HiDPI anti-aliased delegate
        if not getattr(combo, "_sq_popup_polished", False):
            lv = QListView(combo)
            lv.setFrameShape(QFrame.Shape.NoFrame)
            lv.setMouseTracking(True)
            lv.setUniformItemSizes(True)
            lv.setSpacing(1)
            lv.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            lv.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
            lv.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            delegate = _make_combo_item_delegate(combo, eff_night)
            lv.setItemDelegate(delegate)
            combo.setView(lv)
            _apply_combo_popup_surface(lv, eff_night)
            try:
                setattr(combo, "_sq_combo_delegate", delegate)
                setattr(combo, "_sq_popup_polished", True)
            except Exception:
                pass
            # Scope container translucency strictly by objectName so it NEVER cascades to QListView
            container = lv.parentWidget()
            if container is not None and container is not combo:
                try:
                    container.setObjectName("sqComboPopupContainer")
                    container.setWindowFlags(
                        container.windowFlags()
                        | Qt.WindowType.FramelessWindowHint
                        | Qt.WindowType.NoDropShadowWindowHint
                    )
                    container.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
                    container.setStyleSheet("#sqComboPopupContainer { background: transparent; border: none; }")
                    _install_combo_popup_reveal(combo, container)
                except Exception:
                    pass
        else:
            delegate = getattr(combo, "_sq_combo_delegate", None)
            if delegate is not None and hasattr(delegate, "set_night"):
                delegate.set_night(eff_night)
            view = combo.view() if hasattr(combo, "view") else None
            if view is not None:
                _apply_combo_popup_surface(view, eff_night)
                container = view.parentWidget() if hasattr(view, "parentWidget") else None
                if container is not None and container is not combo:
                    _install_combo_popup_reveal(combo, container)
        view_now = combo.view() if hasattr(combo, "view") else None
        if view_now is not None and int(combo.count()) > 0:
            ideal_w = compute_combo_popup_min_width(combo)
            if ideal_w > 0:
                view_now.setMinimumWidth(ideal_w)
    except Exception:
        pass
    return combo


def _polish_input_controls(root: Any, night: bool) -> None:
    """Recursively polish all QComboBox & spinbox/slider controls inside a dialog or window."""
    if root is None or not hasattr(root, "findChildren"):
        return
    try:
        from aqt.qt import QAbstractSpinBox, QComboBox, QSlider, Qt

        for cb in root.findChildren(QComboBox):
            polish_combobox(cb, night=night)
        flt = _get_no_closed_wheel_filter()
        if flt is not None:
            for ctrl in list(root.findChildren(QAbstractSpinBox)) + list(root.findChildren(QSlider)):
                try:
                    ctrl.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
                    if not getattr(ctrl, "_sq_wheel_guard_installed", False):
                        ctrl.installEventFilter(flt)
                        setattr(ctrl, "_sq_wheel_guard_installed", True)
                except Exception:
                    pass
    except Exception:
        pass


MIN_VALID_BASE_DATE = __import__("datetime").date(2026, 12, 12)


def safe_today() -> Any:
    """Return local today, falling back to 2026-12-12 if local clock cannot be read or is earlier/invalid."""
    import datetime

    try:
        t = datetime.date.today()
        if isinstance(t, datetime.date) and MIN_VALID_BASE_DATE <= t <= datetime.date(2100, 12, 31):
            return t
    except Exception:
        pass
    return MIN_VALID_BASE_DATE


def _split_date_tokens(raw_text: str) -> tuple[str, str, str]:
    """Split a pasted/programmatic date string into (year_digits, month_digits, day_digits)."""
    import datetime

    raw = str(raw_text or "").strip()
    if not raw:
        return "", "", ""
    # 1. Explicit 3-group separated form: YYYY-M-D, YYYY/M/D, YYYY.M.D, YYYY年M月D日
    m3 = re.match(r"^\s*(\d{1,4})\s*[-/.年\s]\s*(\d{1,2})\s*[-/.月\s]\s*(\d{1,2})\s*日?\s*$", raw)
    if m3:
        return m3.group(1)[:4], m3.group(2)[:2], m3.group(3)[:2]
    digits = re.sub(r"\D", "", raw)
    if not digits:
        return "", "", ""
    if len(digits) == 8:
        return digits[:4], digits[4:6], digits[6:8]
    if len(digits) == 7:
        y_s = digits[:4]
        # Ambiguous 7-digit e.g. 2026628 -> (2026, 6, 28) vs (2026, 62, 8)
        cands = [(digits[4:5], digits[5:7]), (digits[4:6], digits[6:7])]
        valid_cands = []
        for ms, ds in cands:
            try:
                datetime.date(int(y_s), int(ms), int(ds))
                valid_cands.append((ms, ds))
            except Exception:
                pass
        if len(valid_cands) == 1:
            return y_s, valid_cands[0][0], valid_cands[0][1]
        if len(valid_cands) > 1:
            # Prefer 2-digit month 10..12 if valid, else 1-digit month
            if int(cands[1][0]) in (10, 11, 12):
                return y_s, cands[1][0], cands[1][1]
            return y_s, cands[0][0], cands[0][1]
        return y_s, digits[4:5], digits[5:7]
    if len(digits) == 6:
        # e.g. 202668 -> 2026-6-8
        y_s = digits[:4]
        return y_s, digits[4:5], digits[5:6]
    # Partial digits (1..5): fill year first, then month
    return digits[:4], digits[4:6], digits[6:8]


@cache
def _create_date_input_type():
    from aqt.qt import (
        QApplication,
        QEvent,
        QFrame,
        QHBoxLayout,
        QLabel,
        QLineEdit,
        QRegularExpression,
        QRegularExpressionValidator,
        Qt,
        QTimer,
        QToolButton,
        pyqtSignal,
        qconnect,
    )

    class _SqDateInput(QFrame):
        textChanged = pyqtSignal(str)
        editingFinished = pyqtSignal()

        def __init__(self, init_val: str = "", par: Any = None) -> None:
            super().__init__(par)
            self.setObjectName("sqDateBox")
            # Keep YYYY - MM - DD order left-to-right even in RTL locales
            self.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
            self.setMinimumWidth(168)
            self._updating = False
            self._raw_fallback = ""

            lay = QHBoxLayout(self)
            lay.setContentsMargins(10, 2, 6, 2)
            lay.setSpacing(4)

            def _make_sep() -> Any:
                bar = QFrame(self)
                bar.setObjectName("sqDateSep")
                bar.setFixedSize(12, 2)
                return bar

            self._y = self._make_seg(4, "YYYY", 52)
            self._s1 = _make_sep()
            self._m = self._make_seg(2, "MM", 36)
            self._s2 = _make_sep()
            self._d = self._make_seg(2, "DD", 36)
            self._segs = (self._y, self._m, self._d)

            self._clear_btn = QToolButton(self)
            self._clear_btn.setObjectName("sqDateClearBtn")
            self._clear_btn.setText("×")
            self._clear_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self._clear_btn.setVisible(False)

            lay.addWidget(self._y)
            lay.addWidget(self._s1)
            lay.addWidget(self._m)
            lay.addWidget(self._s2)
            lay.addWidget(self._d)
            lay.addStretch(1)
            lay.addWidget(self._clear_btn)

            for seg in self._segs:
                seg.installEventFilter(self)
                qconnect(seg.textEdited, self._on_seg_edited)
                qconnect(seg.textChanged, self._on_any_changed)
            qconnect(self._clear_btn.clicked, self._on_clear_clicked)

            if init_val:
                self.setText(init_val)

        def _make_seg(self, max_len: int, ph: str, width: int) -> Any:
            le = QLineEdit(self)
            le.setObjectName("sqDateSeg")
            le.setMaxLength(max_len)
            le.setPlaceholderText(ph)
            le.setAlignment(Qt.AlignmentFlag.AlignCenter)
            le.setFixedWidth(width)
            le.setFrame(False)
            le.setValidator(QRegularExpressionValidator(QRegularExpression(rf"^[0-9]{{0,{max_len}}}$"), le))
            return le

        def _repolish(self) -> None:
            st = self.style()
            if st is not None:
                st.unpolish(self)
                st.polish(self)

        def _set_focused_style(self, focused: bool) -> None:
            if bool(self.property("sqFocused")) != bool(focused):
                self.setProperty("sqFocused", bool(focused))
                self._repolish()

        def setInvalid(self, invalid: bool) -> None:
            if bool(self.property("sqInvalid")) != bool(invalid):
                self.setProperty("sqInvalid", bool(invalid))
                self._repolish()

        def is_empty(self) -> bool:
            return not (self._y.text() or self._m.text() or self._d.text() or self._raw_fallback)

        def is_complete_input(self) -> bool:
            return len(self._y.text()) == 4 and len(self._m.text()) >= 1 and len(self._d.text()) >= 1

        def has_inner_focus(self) -> bool:
            fw = QApplication.focusWidget()
            return fw in self._segs

        def text(self) -> str:
            y, m, d = self._y.text().strip(), self._m.text().strip(), self._d.text().strip()
            if not (y or m or d):
                return self._raw_fallback
            if y and m and d:
                return f"{y}-{m}-{d}"
            parts = [p for p in (y, m, d) if p]
            return "-".join(parts)

        def setText(self, val: str) -> None:
            raw = str(val or "").strip()
            self._updating = True
            try:
                if not raw:
                    self._raw_fallback = ""
                    for seg in self._segs:
                        seg.setText("")
                else:
                    y, m, d = _split_date_tokens(raw)
                    if not (y or m or d):
                        self._raw_fallback = raw
                        for seg in self._segs:
                            seg.setText("")
                    else:
                        self._raw_fallback = ""
                        self._y.setText(y)
                        self._m.setText(m)
                        self._d.setText(d)
                self._clear_btn.setVisible(not self.is_empty())
            finally:
                self._updating = False
            if not self.signalsBlocked():
                self.textChanged.emit(self.text())

        def normalize_digits(self) -> str:
            """Zero-pad single-digit month/day cleanly without re-triggering signals."""
            y, m, d = self._y.text().strip(), self._m.text().strip(), self._d.text().strip()
            if len(y) == 4 and len(m) >= 1 and len(d) >= 1:
                m2 = m.zfill(2)
                d2 = d.zfill(2)
                self._updating = True
                try:
                    if m != m2:
                        self._m.setText(m2)
                    if d != d2:
                        self._d.setText(d2)
                finally:
                    self._updating = False
            return self.text()

        def setPlaceholderText(self, tip: str) -> None:
            if tip:
                self.setToolTip(str(tip))

        def setFocus(self, *args: Any) -> None:  # type: ignore[override]
            for seg in self._segs:
                if not seg.text():
                    seg.setFocus(*args)
                    return
            self._y.setFocus(*args)
            self._y.selectAll()

        def mousePressEvent(self, ev: Any) -> None:
            super().mousePressEvent(ev)
            for seg in self._segs:
                if not seg.text():
                    seg.setFocus()
                    return
            self._d.setFocus()
            self._d.setCursorPosition(len(self._d.text()))

        def _on_clear_clicked(self) -> None:
            self.setText("")
            self.editingFinished.emit()
            self._y.setFocus()

        def _on_any_changed(self, _t: str = "") -> None:
            if self._updating:
                return
            self._raw_fallback = ""
            self._clear_btn.setVisible(not self.is_empty())
            self.textChanged.emit(self.text())

        def _on_seg_edited(self, txt: str) -> None:
            if self._updating:
                return
            sender = self.sender()
            if sender is self._y and len(txt) == 4 and self._y.cursorPosition() == 4:
                self._m.setFocus()
                self._m.selectAll()
            elif sender is self._m and self._m.cursorPosition() == len(txt):
                # Auto-advance from Month to Day if 2 digits typed OR single digit 2..9 (no valid 2-digit month starts with 2..9)
                if len(txt) == 2 or (len(txt) == 1 and txt in "23456789"):
                    self._d.setFocus()
                    self._d.selectAll()

        def _check_focus_left(self) -> None:
            if self.has_inner_focus():
                return
            self._set_focused_style(False)
            self.editingFinished.emit()

        def eventFilter(self, obj: Any, ev: Any) -> bool:
            if obj in self._segs:
                et = ev.type()
                if et == QEvent.Type.FocusIn:
                    self._set_focused_style(True)
                elif et == QEvent.Type.FocusOut:
                    QTimer.singleShot(0, self._check_focus_left)
                elif et == QEvent.Type.KeyPress:
                    key = ev.key()
                    idx = self._segs.index(obj)
                    # Smart paste across all 3 slots
                    if ev.modifiers() & Qt.KeyboardModifier.ControlModifier and key == Qt.Key.Key_V:
                        cb = QApplication.clipboard()
                        clip_txt = cb.text() if cb is not None else ""
                        if clip_txt and (len(re.sub(r"\D", "", clip_txt)) >= 5 or re.search(r"[-/.年]", clip_txt)):
                            self.setText(clip_txt)
                            self._d.setFocus()
                            self._d.setCursorPosition(len(self._d.text()))
                            return True
                    # Separator keys jump cleanly to next slot (only when current slot is non-empty so auto-advance + '-' never skips a slot!)
                    if key in (Qt.Key.Key_Minus, Qt.Key.Key_Slash, Qt.Key.Key_Period, Qt.Key.Key_Space):
                        if idx < 2 and obj.text():
                            nxt = self._segs[idx + 1]
                            nxt.setFocus()
                            nxt.selectAll()
                        return True
                    if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                        self.editingFinished.emit()
                        return True
                    if key == Qt.Key.Key_Backspace and obj.cursorPosition() == 0 and not obj.hasSelectedText():
                        if idx > 0:
                            prev = self._segs[idx - 1]
                            prev.setFocus()
                            pt = prev.text()
                            if pt:
                                prev.setText(pt[:-1])
                                prev.setCursorPosition(len(prev.text()))
                            return True
                    if key == Qt.Key.Key_Left and obj.cursorPosition() == 0 and not obj.hasSelectedText():
                        if idx > 0:
                            prev = self._segs[idx - 1]
                            prev.setFocus()
                            prev.setCursorPosition(len(prev.text()))
                            return True
                    if key == Qt.Key.Key_Right and obj.cursorPosition() == len(obj.text()) and not obj.hasSelectedText():
                        if idx < 2:
                            nxt = self._segs[idx + 1]
                            nxt.setFocus()
                            nxt.setCursorPosition(0)
                            return True
            return super().eventFilter(obj, ev)

    return _SqDateInput


def create_date_input(initial: str = "", parent: Any = None) -> Any:
    """Create a locked-structure 3-slot segmented date input (`YYYY - MM - DD`, digits only, max 8 digits).

    Single-digit month/day are allowed (auto-padded on commit). Never shows errors mid-typing:
    callers validate on `editingFinished` (focus leaving all 3 slots or Enter) or Save/Next.
    """
    return _create_date_input_type()(initial, parent)


_CAL_WEEKDAYS: dict[str, tuple[str, ...]] = {
    "zh_CN": ("一", "二", "三", "四", "五", "六", "日"),
    "zh_TW": ("一", "二", "三", "四", "五", "六", "日"),
    "ja": ("月", "火", "水", "木", "金", "土", "日"),
    "ko": ("월", "화", "수", "목", "금", "토", "일"),
    "en": ("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"),
    "de": ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"),
    "fr": ("Lu", "Ma", "Me", "Je", "Ve", "Sa", "Di"),
    "es": ("Lu", "Ma", "Mi", "Ju", "Vi", "Sá", "Do"),
    "ru": ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"),
    "ar": ("ن", "ث", "ر", "خ", "ج", "س", "ح"),
}

_CAL_MONTHS: dict[str, tuple[str, ...]] = {
    "zh_CN": ("1月", "2月", "3月", "4月", "5月", "6月", "7月", "8月", "9月", "10月", "11月", "12月"),
    "zh_TW": ("1月", "2月", "3月", "4月", "5月", "6月", "7月", "8月", "9月", "10月", "11月", "12月"),
    "ja": ("1月", "2月", "3月", "4月", "5月", "6月", "7月", "8月", "9月", "10月", "11月", "12月"),
    "ko": ("1월", "2월", "3월", "4월", "5월", "6월", "7월", "8월", "9월", "10월", "11월", "12월"),
    "en": ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"),
    "de": ("Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"),
    "fr": ("Jan", "Fév", "Mar", "Avr", "Mai", "Jun", "Jul", "Aoû", "Sep", "Oct", "Nov", "Déc"),
    "es": ("Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"),
    "ru": ("Янв", "Фев", "Мар", "Апр", "Май", "Июн", "Июл", "Авг", "Сен", "Окт", "Ноя", "Дек"),
    "ar": ("يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"),
}


def pick_future_date(
    parent: Any,
    current_date: Any = None,
    default_date: Any = None,
    lang: str | None = None,
) -> tuple[str, str]:
    """Open a crisp custom Light/Dark calendar picker constrained strictly after safe_today().

    Returns (action, iso_str) where action is 'pick', 'clear', or 'cancel'.
    """
    import calendar
    import datetime

    from aqt.qt import (
        QComboBox,
        QDialog,
        QEvent,
        QFrame,
        QGridLayout,
        QHBoxLayout,
        QLabel,
        QObject,
        QPushButton,
        Qt,
        QVBoxLayout,
        qconnect,
    )

    eff_lang = str(lang or i18n.get_lang() or "zh_CN")
    today = safe_today()
    tomorrow = today + datetime.timedelta(days=1)
    max_day = datetime.date(today.year + 20, 12, 31)

    init_d = tomorrow
    for cand in (current_date, default_date):
        if isinstance(cand, datetime.date) and tomorrow <= cand <= max_day:
            init_d = cand
            break

    dlg = QDialog(parent)
    dlg.setWindowTitle(i18n.tr("plan_pick_date_title", lang=eff_lang))
    dlg.setModal(True)
    dlg.setMinimumWidth(364)
    if i18n.is_rtl(eff_lang):
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

    root = QVBoxLayout(dlg)
    root.setContentsMargins(14, 14, 14, 14)
    root.setSpacing(10)

    cal_card = QFrame(dlg)
    cal_card.setObjectName("sqCalCard")
    cc_lay = QVBoxLayout(cal_card)
    cc_lay.setContentsMargins(12, 12, 12, 12)
    cc_lay.setSpacing(8)

    # Header: prev month, year combo, month combo, next month
    nav_row = QHBoxLayout()
    nav_row.setSpacing(6)
    prev_btn = QPushButton("‹", cal_card)
    prev_btn.setObjectName("sqCalNavBtn")
    prev_btn.setAutoDefault(False)
    next_btn = QPushButton("›", cal_card)
    next_btn.setObjectName("sqCalNavBtn")
    next_btn.setAutoDefault(False)

    year_combo = QComboBox(cal_card)
    for yr in range(tomorrow.year, max_day.year + 1):
        year_combo.addItem(str(yr), yr)
    year_combo.setMinimumWidth(86)

    month_combo = QComboBox(cal_card)
    m_names = _CAL_MONTHS.get(eff_lang, _CAL_MONTHS["en"])
    for mi, mn in enumerate(m_names, start=1):
        month_combo.addItem(mn, mi)
    month_combo.setMinimumWidth(82)

    nav_row.addWidget(prev_btn)
    nav_row.addStretch(1)
    nav_row.addWidget(year_combo)
    nav_row.addWidget(month_combo)
    nav_row.addStretch(1)
    nav_row.addWidget(next_btn)
    cc_lay.addLayout(nav_row)

    # 7x7 Grid: 1 weekday header row + 6 day rows
    grid = QGridLayout()
    grid.setContentsMargins(0, 2, 0, 0)
    grid.setHorizontalSpacing(4)
    grid.setVerticalSpacing(4)

    wk_names = _CAL_WEEKDAYS.get(eff_lang, _CAL_WEEKDAYS["en"])
    for col, wname in enumerate(wk_names):
        wlbl = QLabel(wname, cal_card)
        wlbl.setObjectName("sqCalWkEnd" if col >= 5 else "sqCalWk")
        wlbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(wlbl, 0, col)

    cal_state: dict[str, Any] = {
        "view_y": init_d.year,
        "view_m": init_d.month,
        "selected": init_d,
        "syncing": False,
    }
    result: list[tuple[str, str]] = [("cancel", "")]
    day_btns: list[Any] = []

    preview_lbl = QLabel(init_d.isoformat(), dlg)
    preview_lbl.setObjectName("sqCalPreview")

    def _accept_selected() -> None:
        sel = cal_state["selected"]
        if isinstance(sel, datetime.date) and tomorrow <= sel <= max_day:
            result[0] = ("pick", sel.isoformat())
            dlg.accept()

    def _clear_selected() -> None:
        result[0] = ("clear", "")
        dlg.accept()

    class _DblClickFilter(QObject):
        def eventFilter(self, obj: Any, ev: Any) -> bool:
            if ev.type() == QEvent.Type.MouseButtonDblClick and obj.isEnabled():
                d_val = obj.property("sqDateObj")
                if isinstance(d_val, datetime.date) and tomorrow <= d_val <= max_day:
                    cal_state["selected"] = d_val
                    _accept_selected()
                    return True
            return False

    dbl_filter = _DblClickFilter(cal_card)

    def _repolish_btn(btn: Any) -> None:
        st = btn.style()
        if st is not None:
            st.unpolish(btn)
            st.polish(btn)

    def _render_month() -> None:
        vy = int(cal_state["view_y"])
        vm = int(cal_state["view_m"])
        sel = cal_state["selected"]

        cal_state["syncing"] = True
        try:
            yi = year_combo.findData(vy)
            if yi >= 0:
                year_combo.setCurrentIndex(yi)
            mi = month_combo.findData(vm)
            if mi >= 0:
                month_combo.setCurrentIndex(mi)
        finally:
            cal_state["syncing"] = False

        prev_btn.setEnabled((vy, vm) > (tomorrow.year, tomorrow.month))
        next_btn.setEnabled((vy, vm) < (max_day.year, max_day.month))

        first_day = datetime.date(vy, vm, 1)
        start_offset = first_day.weekday()  # Monday=0..Sunday=6
        grid_start = first_day - datetime.timedelta(days=start_offset)

        for idx, btn in enumerate(day_btns):
            d_obj = grid_start + datetime.timedelta(days=idx)
            btn.setText(str(d_obj.day))
            btn.setProperty("sqDateObj", d_obj)
            is_valid = tomorrow <= d_obj <= max_day
            is_other = d_obj.month != vm
            is_sel = is_valid and d_obj == sel
            is_today = d_obj == today
            btn.setEnabled(is_valid)
            btn.setProperty("sqOtherMonth", is_other)
            btn.setProperty("sqSelected", is_sel)
            btn.setProperty("sqToday", is_today)
            _repolish_btn(btn)

        if isinstance(sel, datetime.date):
            preview_lbl.setText(sel.isoformat())

    def _on_day_clicked(btn: Any) -> None:
        d_obj = btn.property("sqDateObj")
        if not isinstance(d_obj, datetime.date) or not (tomorrow <= d_obj <= max_day):
            return
        cal_state["selected"] = d_obj
        cal_state["view_y"] = d_obj.year
        cal_state["view_m"] = d_obj.month
        _render_month()

    for idx in range(42):
        b = QPushButton("", cal_card)
        b.setObjectName("sqCalDay")
        b.setAutoDefault(False)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.installEventFilter(dbl_filter)
        qconnect(b.clicked, lambda _chk=False, _b=b: _on_day_clicked(_b))
        day_btns.append(b)
        grid.addWidget(b, 1 + (idx // 7), idx % 7)

    cc_lay.addLayout(grid)
    prev_row = QHBoxLayout()
    prev_row.setContentsMargins(0, 4, 0, 0)
    prev_row.addStretch(1)
    prev_row.addWidget(preview_lbl)
    prev_row.addStretch(1)
    cc_lay.addLayout(prev_row)
    root.addWidget(cal_card)

    def _shift_month(delta: int) -> None:
        vy, vm = int(cal_state["view_y"]), int(cal_state["view_m"]) + delta
        if vm < 1:
            vy -= 1
            vm = 12
        elif vm > 12:
            vy += 1
            vm = 1
        if (vy, vm) < (tomorrow.year, tomorrow.month):
            vy, vm = tomorrow.year, tomorrow.month
        elif (vy, vm) > (max_day.year, max_day.month):
            vy, vm = max_day.year, max_day.month
        cal_state["view_y"] = vy
        cal_state["view_m"] = vm
        _render_month()

    def _on_ym_combo_changed(_i: int = 0) -> None:
        if cal_state["syncing"]:
            return
        vy = int(year_combo.currentData() or cal_state["view_y"])
        vm = int(month_combo.currentData() or cal_state["view_m"])
        if (vy, vm) < (tomorrow.year, tomorrow.month):
            vy, vm = tomorrow.year, tomorrow.month
        elif (vy, vm) > (max_day.year, max_day.month):
            vy, vm = max_day.year, max_day.month
        cal_state["view_y"] = vy
        cal_state["view_m"] = vm
        _render_month()

    qconnect(prev_btn.clicked, lambda: _shift_month(-1))
    qconnect(next_btn.clicked, lambda: _shift_month(1))
    qconnect(year_combo.currentIndexChanged, _on_ym_combo_changed)
    qconnect(month_combo.currentIndexChanged, _on_ym_combo_changed)

    # Footer row: preview pill + Clear + Cancel + OK
    foot_row = QHBoxLayout()
    foot_row.setSpacing(6)
    clear_btn = QPushButton(qt_text(i18n.tr("plan_pick_date_clear", lang=eff_lang)), dlg)
    clear_btn.setObjectName("sqGhostBtn")
    clear_btn.setAutoDefault(False)
    cancel_btn = QPushButton(qt_text(i18n.tr("common_cancel", lang=eff_lang)), dlg)
    cancel_btn.setObjectName("sqGhostBtn")
    cancel_btn.setAutoDefault(False)
    ok_btn = QPushButton(qt_text(i18n.tr("common_ok", lang=eff_lang)), dlg)
    ok_btn.setObjectName("sqPrimaryBtn")
    ok_btn.setDefault(True)

    foot_row.addWidget(clear_btn)
    foot_row.addStretch(1)
    foot_row.addWidget(cancel_btn)
    foot_row.addWidget(ok_btn)
    root.addLayout(foot_row)

    qconnect(ok_btn.clicked, _accept_selected)
    qconnect(clear_btn.clicked, _clear_selected)
    qconnect(cancel_btn.clicked, dlg.reject)

    _ = calendar  # reserved for future locale helpers
    _render_month()
    apply_dialog_theme(dlg)
    dlg.exec()
    return result[0]


def tune_combo(combo: Any, min_chars: int = 10) -> Any:
    """Prevent QComboBox from forcing horizontal overflow and apply crisp HiDPI popup + wheel guard."""
    if combo is None:
        return combo
    try:
        from aqt.qt import QComboBox, QSizePolicy

        combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        combo.setMinimumContentsLength(max(4, int(min_chars)))
        combo.setMinimumWidth(0)
        combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    except Exception:
        pass
    polish_combobox(combo)
    return combo


@cache
def _make_vscroll_area_type():
    from aqt.qt import QFrame, QScrollArea, Qt

    class _SqVScrollArea(QScrollArea):
        def _sync_inner_width(self) -> None:
            w = self.widget()
            vp = self.viewport()
            if w is not None and vp is not None:
                vw = int(vp.width())
                if vw > 40:
                    w.setMaximumWidth(vw)

        def setWidget(self, widget: Any) -> None:  # type: ignore[override]
            super().setWidget(widget)
            self._sync_inner_width()

        def resizeEvent(self, event: Any) -> None:  # type: ignore[override]
            super().resizeEvent(event)
            self._sync_inner_width()

    return _SqVScrollArea


def make_vscroll_area(parent: Any = None) -> Any:
    """Create a frameless vertical-only QScrollArea that locks inner content width to viewport (zero horizontal scroll)."""
    from aqt.qt import QFrame, Qt

    sa = _make_vscroll_area_type()(parent)
    sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.Shape.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    sa.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    return sa


@cache
def _make_wrap_checkbox_type():
    from aqt.qt import QCheckBox, QHBoxLayout, QLabel, QSizePolicy, QWidget, Qt

    class _SqWrapCheckBox(QWidget):
        def __init__(self, label_text: str, par: Any = None, init_checked: bool = False) -> None:
            super().__init__(par)
            self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            self.setMinimumWidth(0)
            lay = QHBoxLayout(self)
            lay.setContentsMargins(0, 2, 0, 2)
            lay.setSpacing(9)

            self._cb = QCheckBox("", self)
            self._cb.setObjectName("sqBoxOnly")
            self._cb.setChecked(bool(init_checked))
            self._cb.setFixedSize(20, 22)
            lay.addWidget(self._cb, 0, Qt.AlignmentFlag.AlignTop)

            self._lbl = QLabel(str(label_text or ""), self)
            self._lbl.setObjectName("sqWrapOptLbl")
            self._lbl.setTextFormat(Qt.TextFormat.PlainText)
            self._lbl.setWordWrap(True)
            self._lbl.setMinimumWidth(0)
            self._lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            self._lbl.setCursor(Qt.CursorShape.PointingHandCursor)
            lay.addWidget(self._lbl, 1)

            self.stateChanged = self._cb.stateChanged
            self.toggled = self._cb.toggled
            self.clicked = self._cb.clicked

        def mouseReleaseEvent(self, event: Any) -> None:  # type: ignore[override]
            if event is not None and event.button() == Qt.MouseButton.LeftButton and self.isEnabled():
                if self.rect().contains(event.position().toPoint()):
                    self._cb.toggle()
                    event.accept()
                    return
            super().mouseReleaseEvent(event)

        def isChecked(self) -> bool:
            return bool(self._cb.isChecked())

        def setChecked(self, val: bool) -> None:
            self._cb.setChecked(bool(val))

        def toggle(self) -> None:
            self._cb.toggle()

        def click(self) -> None:
            self._cb.click()

        def text(self) -> str:
            return str(self._lbl.text())

        def setText(self, val: str) -> None:
            self._lbl.setText(str(val or ""))

        def setEnabled(self, enabled: bool) -> None:  # type: ignore[override]
            super().setEnabled(bool(enabled))
            self._cb.setEnabled(bool(enabled))
            self._lbl.setEnabled(bool(enabled))

    return _SqWrapCheckBox


def make_wrap_checkbox(text: str, parent: Any = None, checked: bool = False) -> Any:
    """Word-wrapping, zero-overflow, literal-'&'-safe drop-in replacement for QCheckBox."""
    return _make_wrap_checkbox_type()(text, parent, checked)


@cache
def _make_wrap_radio_type():
    from aqt.qt import QHBoxLayout, QLabel, QRadioButton, QSizePolicy, QWidget, Qt

    class _SqWrapRadioButton(QWidget):
        def __init__(self, label_text: str, par: Any = None, grp: Any = None, init_checked: bool = False) -> None:
            super().__init__(par)
            self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            self.setMinimumWidth(0)
            lay = QHBoxLayout(self)
            lay.setContentsMargins(0, 2, 0, 2)
            lay.setSpacing(9)

            self._rb = QRadioButton("", self)
            self._rb.setObjectName("sqBoxOnly")
            self._rb.setFixedSize(20, 22)
            if grp is not None:
                grp.addButton(self._rb)
            self._rb.setChecked(bool(init_checked))
            lay.addWidget(self._rb, 0, Qt.AlignmentFlag.AlignTop)

            self._lbl = QLabel(str(label_text or ""), self)
            self._lbl.setObjectName("sqWrapOptLbl")
            self._lbl.setTextFormat(Qt.TextFormat.PlainText)
            self._lbl.setWordWrap(True)
            self._lbl.setMinimumWidth(0)
            self._lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            self._lbl.setCursor(Qt.CursorShape.PointingHandCursor)
            lay.addWidget(self._lbl, 1)

            self.toggled = self._rb.toggled
            self.clicked = self._rb.clicked

        def mouseReleaseEvent(self, event: Any) -> None:  # type: ignore[override]
            if event is not None and event.button() == Qt.MouseButton.LeftButton and self.isEnabled():
                if self.rect().contains(event.position().toPoint()):
                    self._rb.setChecked(True)
                    event.accept()
                    return
            super().mouseReleaseEvent(event)

        def isChecked(self) -> bool:
            return bool(self._rb.isChecked())

        def setChecked(self, val: bool) -> None:
            self._rb.setChecked(bool(val))

        def click(self) -> None:
            self._rb.click()

        def text(self) -> str:
            return str(self._lbl.text())

        def setText(self, val: str) -> None:
            self._lbl.setText(str(val or ""))

        def setEnabled(self, enabled: bool) -> None:  # type: ignore[override]
            super().setEnabled(bool(enabled))
            self._rb.setEnabled(bool(enabled))
            self._lbl.setEnabled(bool(enabled))

    return _SqWrapRadioButton


def make_wrap_radio(text: str, parent: Any = None, group: Any = None, checked: bool = False) -> Any:
    """Word-wrapping, zero-overflow, literal-'&'-safe drop-in replacement for QRadioButton."""
    return _make_wrap_radio_type()(text, parent, group, checked)


def _escape_widget_ampersands(root_widget: Any) -> None:
    """Safely escape literal '&' -> '&&' on QTabBar tabs, QPushButtons, QCheckBoxes, and QRadioButtons."""
    if root_widget is None or not hasattr(root_widget, "findChildren"):
        return
    try:
        from aqt.qt import QCheckBox, QPushButton, QRadioButton, QTabWidget

        for tw in root_widget.findChildren(QTabWidget):
            for idx in range(tw.count()):
                t = tw.tabText(idx)
                if t and "&" in t:
                    esc = qt_text(t)
                    if esc != t:
                        tw.setTabText(idx, esc)
        for cls in (QPushButton, QCheckBox, QRadioButton):
            for w in root_widget.findChildren(cls):
                t = w.text()
                if t and "&" in t:
                    esc = qt_text(t)
                    if esc != t:
                        w.setText(esc)
    except Exception:
        pass


def _install_win32_polish_filter(widget: Any) -> None:
    """Install a lightweight Qt eventFilter to apply Win32 titlebar/icon on WinIdChange/Show without flicker."""
    if widget is None or not hasattr(widget, "installEventFilter"):
        return
    if getattr(widget, "_sq_win32_polish_filter", None) is not None:
        return
    try:
        from aqt.qt import QEvent, QObject

        class _SqWin32PolishFilter(QObject):
            def eventFilter(self, obj: Any, event: Any) -> bool:
                if event is not None:
                    et = event.type()
                    if et in (QEvent.Type.WinIdChange, QEvent.Type.Show):
                        night_now = is_night_mode()
                        _apply_win32_dark_titlebar(obj, night_now)
                        _apply_win32_hicon(obj)
                        if hasattr(obj, "findChildren"):
                            try:
                                from aqt.qt import QWebEngineView

                                for wv in obj.findChildren(QWebEngineView):
                                    tint_webview(wv, night_now)
                            except Exception:
                                pass
                        _escape_widget_ampersands(obj)
                    elif et == QEvent.Type.WindowTitleChange:
                        _sanitize_window_title(obj)
                return False

        flt = _SqWin32PolishFilter(widget)
        widget.installEventFilter(flt)
        setattr(widget, "_sq_win32_polish_filter", flt)
    except Exception:
        pass


def speech_button(parent: Any) -> Any:
    """Use the same speaker artwork in Qt lists and web views."""
    from aqt.qt import QIcon, QPixmap, QPushButton, QSize
    btn = QPushButton(parent)
    btn.setObjectName("sqGhostBtn")
    btn.setStyleSheet("QPushButton#sqGhostBtn { padding: 4px 6px; }")
    btn.setFixedSize(38, 34)
    label = i18n.tr("br_det_speak").replace("🔊", "").strip()
    btn.setAccessibleName(label)
    btn.setToolTip(label)
    pix = QPixmap()
    ink = "#d7dbe1" if is_night_mode() else "#425676"
    svg = svg_icon("volume", 64).replace("currentColor", ink).replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ')
    if pix.loadFromData(svg.encode(), "SVG"):
        btn.setIcon(QIcon(pix))
        btn.setIconSize(QSize(17, 17))
    else:
        btn.setText("🔊")
    return btn


def get_app_icon() -> Any:
    """Return cached Antiempty Desk QIcon (holiday Santa-hat variant when holiday theme is enabled)."""
    global _APP_ICON_CACHE, _APP_ICON_HOLIDAY_CACHE
    try:
        from aqt.qt import QIcon

        base = os.path.dirname(__file__)
        if is_holiday_theme_enabled():
            if _APP_ICON_HOLIDAY_CACHE is not None and not _APP_ICON_HOLIDAY_CACHE.isNull():
                return _APP_ICON_HOLIDAY_CACHE
            for fname in ("app_icon_holiday.ico", "app_icon_holiday.png"):
                p = os.path.join(base, fname)
                if os.path.isfile(p):
                    ico = QIcon(p)
                    if not ico.isNull():
                        _APP_ICON_HOLIDAY_CACHE = ico
                        return ico
        if _APP_ICON_CACHE is not None and not _APP_ICON_CACHE.isNull():
            return _APP_ICON_CACHE
        for fname in ("app_icon.ico", "app_icon.png"):
            p = os.path.join(base, fname)
            if os.path.isfile(p):
                ico = QIcon(p)
                if not ico.isNull():
                    _APP_ICON_CACHE = ico
                    return ico
    except Exception:
        pass
    return None


def apply_window_icon(win: Any, *, force: bool = False) -> None:
    """Apply Antiempty Desk icon to any Qt top-level window without forcing premature winId() creation."""
    if win is None:
        return
    if hasattr(win, "isWindow") and not win.isWindow():
        return
    if force:
        try:
            setattr(win, "_sq_win32_icon_hwnd", 0)
        except Exception:
            pass
    try:
        ico = get_app_icon()
        if ico is not None and hasattr(win, "setWindowIcon"):
            win.setWindowIcon(ico)
    except Exception:
        pass
    if _has_native_win_id(win):
        _apply_win32_hicon(win)


@contextmanager
def batch_render(widget: Any):
    enabled = widget.updatesEnabled()
    if enabled:
        widget.setUpdatesEnabled(False)
    try:
        yield
    finally:
        if enabled:
            widget.setUpdatesEnabled(True)


def exec_once(dlg: Any) -> int:
    """Release single-use dialogs after the nested loop unwinds, not on tray hide."""
    try:
        return dlg.exec()
    finally:
        try:
            dlg.deleteLater()
        except RuntimeError:
            pass


def apply_dialog_theme(dlg: Any) -> None:
    """Apply unified Light/Dark QSS theme, palette, app icon, and zero-flicker Win32 titlebar to a PyQt6 dialog."""
    if dlg is None:
        return
    sync_anki_canvas_colors()
    night = is_night_mode()
    sync_app_palette(night)
    _sanitize_window_title(dlg)

    bg_hex = "#1c1d1f" if night else "#f3f5f9"
    fg_hex = "#eceef1" if night else "#0f172a"
    theme_changed = getattr(dlg, "_sq_dlg_theme_night", None) is not bool(night)
    try:
        from aqt.qt import QColor, QPalette

        if theme_changed:
            if hasattr(dlg, "palette") and hasattr(dlg, "setPalette"):
                pal = dlg.palette()
                qbg = QColor(bg_hex)
                qfg = QColor(fg_hex)
                pal.setColor(QPalette.ColorRole.Window, qbg)
                pal.setColor(QPalette.ColorRole.Base, qbg)
                pal.setColor(QPalette.ColorRole.WindowText, qfg)
                pal.setColor(QPalette.ColorRole.Text, qfg)
                dlg.setPalette(pal)
            if hasattr(dlg, "setAutoFillBackground"):
                dlg.setAutoFillBackground(True)
        # Also tint any embedded QWebEngineView pages without setStyleSheet (prevents D3D black/white flash)
        if hasattr(dlg, "findChildren"):
            try:
                from aqt.qt import QWebEngineView

                for wv in dlg.findChildren(QWebEngineView):
                    tint_webview(wv, night)
            except Exception:
                pass
    except Exception:
        pass

    apply_window_icon(dlg)
    if theme_changed and hasattr(dlg, "setStyleSheet"):
        dlg.setStyleSheet(get_qt_dialog_qss(night))
        try:
            setattr(dlg, "_sq_dlg_theme_night", bool(night))
        except Exception:
            pass
    _polish_input_controls(dlg, night)
    try:
        from aqt.qt import QEvent, QObject

        if getattr(dlg, "_sq_show_polish_filter", None) is None and hasattr(dlg, "installEventFilter"):
            class _SqDialogShowPolishFilter(QObject):
                def eventFilter(self, obj: Any, ev: Any) -> bool:
                    try:
                        if ev is not None and ev.type() == QEvent.Type.Show:
                            _polish_input_controls(obj, is_night_mode())
                    except Exception:
                        pass
                    return False

            flt = _SqDialogShowPolishFilter(dlg)
            dlg.installEventFilter(flt)
            setattr(dlg, "_sq_show_polish_filter", flt)
    except Exception:
        pass
    _schedule_titlebar_reapply(dlg)


def show_message_dialog(
    parent: Any,
    title: str,
    message: str,
    kind: str = "warn",
    ok_text: str | None = None,
) -> Any:
    """Show a themed Antiempty Desk alert/notice dialog instead of raw unstyled QMessageBox."""
    from aqt.qt import QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, Qt

    eff_parent = parent if hasattr(parent, "winId") else None
    dlg = QDialog(eff_parent)
    dlg.setWindowTitle(str(title or ""))
    dlg.setMinimumWidth(380)
    dlg.setMaximumWidth(520)
    dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft if i18n.is_rtl() else Qt.LayoutDirection.LeftToRight)
    apply_dialog_theme(dlg)

    root = QVBoxLayout(dlg)
    root.setContentsMargins(18, 16, 18, 16)
    root.setSpacing(12)

    card = QFrame(dlg)
    card.setObjectName("sqCard")
    cl = QVBoxLayout(card)
    cl.setContentsMargins(16, 14, 16, 14)
    cl.setSpacing(8)

    t_lbl = QLabel(str(title or ""), card)
    t_lbl.setObjectName("sqDlgTitle")
    t_lbl.setTextFormat(Qt.TextFormat.PlainText)
    t_lbl.setWordWrap(True)
    if kind in ("warn", "err", "ok"):
        t_lbl.setStyleSheet(f"color: {status_color(kind)};")
    cl.addWidget(t_lbl)

    m_lbl = QLabel(str(message or ""), card)
    m_lbl.setTextFormat(Qt.TextFormat.PlainText)
    m_lbl.setWordWrap(True)
    cl.addWidget(m_lbl)
    root.addWidget(card)

    foot = QHBoxLayout()
    foot.addStretch(1)
    ok_btn = QPushButton(qt_text(ok_text or i18n.tr("common_close")), dlg)
    ok_btn.setObjectName("sqPrimaryBtn")
    ok_btn.setDefault(True)
    ok_btn.clicked.connect(dlg.accept)
    foot.addWidget(ok_btn)
    root.addLayout(foot)

    dlg.adjustSize()
    exec_once(dlg)
    return dlg


def show_confirm_dialog(
    parent: Any,
    title: str,
    message: str,
    confirm_text: str = "",
    cancel_text: str = "",
    danger: bool = False,
) -> bool:
    """Show a themed Antiempty Desk confirmation dialog instead of raw QMessageBox."""
    from aqt.qt import QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, Qt

    eff_parent = parent if hasattr(parent, "winId") else None
    dlg = QDialog(eff_parent)
    dlg.setWindowTitle(str(title or ""))
    dlg.setMinimumWidth(390)
    dlg.setMaximumWidth(520)
    dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft if i18n.is_rtl() else Qt.LayoutDirection.LeftToRight)
    apply_dialog_theme(dlg)

    root = QVBoxLayout(dlg)
    root.setContentsMargins(18, 16, 18, 16)
    root.setSpacing(12)

    card = QFrame(dlg)
    card.setObjectName("sqCard")
    cl = QVBoxLayout(card)
    cl.setContentsMargins(16, 14, 16, 14)
    cl.setSpacing(8)

    t_lbl = QLabel(str(title or ""), card)
    t_lbl.setObjectName("sqDlgTitle")
    t_lbl.setTextFormat(Qt.TextFormat.PlainText)
    t_lbl.setWordWrap(True)
    if danger:
        t_lbl.setStyleSheet(f"color: {status_color('err')};")
    cl.addWidget(t_lbl)

    m_lbl = QLabel(str(message or ""), card)
    m_lbl.setTextFormat(Qt.TextFormat.PlainText)
    m_lbl.setWordWrap(True)
    cl.addWidget(m_lbl)
    root.addWidget(card)

    foot = QHBoxLayout()
    foot.setSpacing(8)
    foot.addStretch(1)
    cancel_btn = QPushButton(qt_text(cancel_text or i18n.tr("common_cancel")), dlg)
    cancel_btn.setObjectName("sqGhostBtn")
    cancel_btn.setAutoDefault(False)
    cancel_btn.clicked.connect(dlg.reject)
    ok_btn = QPushButton(qt_text(confirm_text or i18n.tr("common_ok")), dlg)
    ok_btn.setObjectName("sqWarnBtn" if danger else "sqPrimaryBtn")
    ok_btn.setDefault(not danger)
    ok_btn.clicked.connect(dlg.accept)
    foot.addWidget(cancel_btn)
    foot.addWidget(ok_btn)
    root.addLayout(foot)

    dlg.adjustSize()
    return bool(exec_once(dlg))


def show_text_input_dialog(
    parent: Any,
    title: str,
    prompt: str,
    initial_text: str = "",
    placeholder: str = "",
    ok_text: str = "",
) -> tuple[bool, str]:
    """Show a themed Antiempty Desk single-line text input dialog instead of raw QInputDialog."""
    from aqt.qt import QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, Qt

    eff_parent = parent if hasattr(parent, "winId") else None
    dlg = QDialog(eff_parent)
    dlg.setWindowTitle(str(title or ""))
    dlg.setMinimumWidth(400)
    dlg.setMaximumWidth(520)
    dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft if i18n.is_rtl() else Qt.LayoutDirection.LeftToRight)
    apply_dialog_theme(dlg)

    root = QVBoxLayout(dlg)
    root.setContentsMargins(18, 16, 18, 16)
    root.setSpacing(12)

    card = QFrame(dlg)
    card.setObjectName("sqCard")
    cl = QVBoxLayout(card)
    cl.setContentsMargins(16, 14, 16, 14)
    cl.setSpacing(10)

    t_lbl = QLabel(str(title or ""), card)
    t_lbl.setObjectName("sqDlgTitle")
    t_lbl.setTextFormat(Qt.TextFormat.PlainText)
    t_lbl.setWordWrap(True)
    cl.addWidget(t_lbl)

    p_lbl = QLabel(str(prompt or ""), card)
    p_lbl.setObjectName("sqDlgSub")
    p_lbl.setTextFormat(Qt.TextFormat.PlainText)
    p_lbl.setWordWrap(True)
    cl.addWidget(p_lbl)

    edit = QLineEdit(str(initial_text or ""), card)
    if placeholder:
        edit.setPlaceholderText(str(placeholder))
    edit.selectAll()
    cl.addWidget(edit)
    root.addWidget(card)

    foot = QHBoxLayout()
    foot.setSpacing(8)
    foot.addStretch(1)
    cancel_btn = QPushButton(qt_text(i18n.tr("common_cancel")), dlg)
    cancel_btn.setObjectName("sqGhostBtn")
    cancel_btn.setAutoDefault(False)
    cancel_btn.clicked.connect(dlg.reject)
    ok_btn = QPushButton(qt_text(ok_text or i18n.tr("common_ok")), dlg)
    ok_btn.setObjectName("sqPrimaryBtn")
    ok_btn.setDefault(True)
    ok_btn.clicked.connect(dlg.accept)
    edit.returnPressed.connect(dlg.accept)
    foot.addWidget(cancel_btn)
    foot.addWidget(ok_btn)
    root.addLayout(foot)

    dlg.adjustSize()
    edit.setFocus()
    accepted = bool(exec_once(dlg))
    return accepted, edit.text().strip()


EDITOR_CSS = """
<style id="sequoia-editor-css">
:root {
  --canvas: #f8fafc !important;
  --canvas-elevated: #ffffff !important;
  --sq-ed-bg: #f8fafc;
  --sq-ed-card: #ffffff;
  --sq-ed-border: #e2e8f0;
}
:root.night-mode,
.nightMode {
  --canvas: #1c1d1f !important;
  --canvas-elevated: #25272a !important;
  --sq-ed-bg: #1c1d1f;
  --sq-ed-card: #25272a;
  --sq-ed-border: #3a3d44;
}
html, body {
  background: var(--sq-ed-bg) !important;
  font-family: "Segoe UI Variable", "Segoe UI", "Microsoft YaHei UI", sans-serif !important;
}
::-webkit-scrollbar { width: 8px; height: 8px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: var(--sq-ed-border); border-radius: 4px; }
</style>
"""

_STATS_WEB_RAW_CSS = """
:root {
  --canvas: #f3f5f9 !important;
  --canvas-elevated: #ffffff !important;
  --canvas-inset: #f8fafc !important;
  --canvas-overlay: #ffffff !important;
  --border: #e2e8f0 !important;
  --border-subtle: #e8eef5 !important;
  --fg: #0f172a !important;
  --fg-subtle: #64748b !important;
  --fg-link: #2563eb !important;
  --button-primary-bg: #2563eb !important;
  --border-focus: #2563eb !important;
  --sq-st-shadow: 0 2px 8px rgba(15, 23, 42, 0.035);
  --sq-st-pill-bg: #f1f5f9;
  --sq-st-pill-hover: #e2e8f0;
}
:root.night-mode,
.nightMode {
  --canvas: #1c1d1f !important;
  --canvas-elevated: #25272a !important;
  --canvas-inset: #2e3035 !important;
  --canvas-overlay: #25272a !important;
  --border: #3a3d44 !important;
  --border-subtle: #33363c !important;
  --fg: #eceef1 !important;
  --fg-subtle: #9599a3 !important;
  --fg-link: #f0a33b !important;
  --button-primary-bg: #c97e2c !important;
  --border-focus: #f0a33b !important;
  --sq-st-shadow: 0 4px 14px rgba(0, 0, 0, 0.28);
  --sq-st-pill-bg: #2e3035;
  --sq-st-pill-hover: #383b42;
}
html, body {
  background: var(--canvas) !important;
  color: var(--fg) !important;
  font-family: "Segoe UI Variable", "Segoe UI", "Microsoft YaHei UI", -apple-system, sans-serif !important;
  font-size: 13px !important;
  line-height: 1.65 !important;
  margin: 0 !important;
}
.range-box {
  background: var(--canvas) !important;
  border-bottom: 1px solid var(--border) !important;
  padding: 10px 16px !important;
  font-size: 13px !important;
  display: flex !important;
  flex-direction: column !important;
  align-items: center !important;
  gap: 6px !important;
}
.range-box-pad {
  height: 10px !important;
}
/* Convert legacy HTML radio dots into Antiempty Desk segmented pill buttons */
label:has(> input[type="radio"]) {
  position: relative !important;
  display: inline-flex !important;
  align-items: center !important;
  justify-content: center !important;
  gap: 0 !important;
  padding: 4px 11px !important;
  margin: 2px 3px !important;
  border-radius: 8px !important;
  border: 1px solid var(--border) !important;
  background: var(--canvas-elevated) !important;
  color: var(--fg-subtle) !important;
  font-size: 12px !important;
  font-weight: 600 !important;
  line-height: 1.35 !important;
  cursor: pointer !important;
  user-select: none !important;
  transition: background-color 0.14s ease, color 0.14s ease, border-color 0.14s ease !important;
}
label:has(> input[type="radio"]):hover {
  background: var(--sq-st-pill-hover) !important;
  color: var(--fg) !important;
}
label:has(> input[type="radio"]:checked) {
  background: var(--button-primary-bg) !important;
  border-color: var(--button-primary-bg) !important;
  color: #ffffff !important;
  box-shadow: 0 2px 6px rgba(37, 99, 235, 0.18) !important;
}
:root.night-mode label:has(> input[type="radio"]:checked),
.nightMode label:has(> input[type="radio"]:checked) {
  box-shadow: 0 2px 6px rgba(201, 126, 44, 0.24) !important;
}
label > input[type="radio"] {
  position: absolute !important;
  opacity: 0 !important;
  width: 0 !important;
  height: 0 !important;
  margin: 0 !important;
  pointer-events: none !important;
}
input[type="checkbox"] {
  accent-color: var(--fg-link) !important;
}
input[type="text"],
input[type="search"],
input:not([type]) {
  background: var(--canvas-elevated) !important;
  color: var(--fg) !important;
  border: 1px solid var(--border) !important;
  border-radius: 9px !important;
  padding: 5px 11px !important;
  min-width: 190px !important;
  font-size: 12.5px !important;
  font-family: inherit !important;
  margin-left: 4px !important;
}
input[type="text"]:focus,
input[type="search"]:focus,
input:not([type]):focus {
  border-color: var(--border-focus) !important;
  outline: none !important;
}
.graphs-container {
  max-width: 960px !important;
  margin: 6px auto 24px !important;
  padding: 0 12px !important;
  gap: 12px !important;
}
.container,
.container.light,
.container.dark,
div[class*="container"].light,
div[class*="container"].dark {
  background: var(--canvas-elevated) !important;
  border: 1px solid var(--border) !important;
  border-radius: 14px !important;
  box-shadow: var(--sq-st-shadow) !important;
  padding: 14px 18px !important;
  box-sizing: border-box !important;
}
.container h1,
h1 {
  font-size: 15px !important;
  font-weight: 700 !important;
  color: var(--fg) !important;
  border-bottom: 1px solid var(--border-subtle) !important;
  padding-bottom: 8px !important;
  margin: 0 0 12px 0 !important;
  letter-spacing: 0.01em !important;
}
h2, h3 {
  font-size: 13.5px !important;
  font-weight: 700 !important;
  color: var(--fg) !important;
}
p, td, th, .legend {
  font-size: 12.5px !important;
}
table {
  border-color: var(--border-subtle) !important;
}
svg text {
  font-family: "Segoe UI Variable", "Segoe UI", "Microsoft YaHei UI", sans-serif !important;
}
.graph .tick line {
  stroke: var(--border) !important;
  opacity: 0.45 !important;
}
.tooltip {
  border: 1px solid var(--border) !important;
  border-radius: 10px !important;
  background: var(--canvas-overlay) !important;
  color: var(--fg) !important;
  box-shadow: var(--sq-st-shadow) !important;
  font-size: 12px !important;
}
::-webkit-scrollbar { width: 8px; height: 8px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: var(--border); border-radius: 4px; }
::-webkit-scrollbar-thumb:hover { background: var(--fg-subtle); }
"""

STATS_WEB_CSS = f'<style id="sequoia-stats-web-css">\n{_STATS_WEB_RAW_CSS}\n</style>'


def get_stats_web_raw_css() -> str:
    """Return raw CSS string for dynamic injection into Anki's SvelteKit stats webview."""
    return _STATS_WEB_RAW_CSS


_IMPORT_WEB_RAW_CSS = """
:root {
  --canvas: #f3f5f9 !important;
  --canvas-elevated: #ffffff !important;
  --canvas-inset: #f8fafc !important;
  --canvas-overlay: #ffffff !important;
  --fg: #0f172a !important;
  --fg-subtle: #475569 !important;
  --fg-faint: #64748b !important;
  --border: #e2e8f0 !important;
  --border-subtle: #eef2f7 !important;
  --button-primary-bg: #2563eb !important;
  --button-primary-gradient-start: #2563eb !important;
  --button-primary-gradient-end: #1d4ed8 !important;
  --sq-imp-accent: #2563eb;
  --sq-imp-accent-hover: #1d4ed8;
  --sq-imp-soft: rgba(37, 99, 235, 0.10);
  --sq-imp-shadow: 0 2px 10px rgba(15, 23, 42, 0.05);
}
:root.night-mode,
.nightMode,
body.nightMode {
  --canvas: #1c1d1f !important;
  --canvas-elevated: #25272a !important;
  --canvas-inset: #2e3035 !important;
  --canvas-overlay: #25272a !important;
  --fg: #eceef1 !important;
  --fg-subtle: #9599a3 !important;
  --fg-faint: #787d87 !important;
  --border: #3a3d44 !important;
  --border-subtle: #31343a !important;
  --button-primary-bg: #f0a33b !important;
  --button-primary-gradient-start: #f0a33b !important;
  --button-primary-gradient-end: #d98d2b !important;
  --sq-imp-accent: #f0a33b;
  --sq-imp-accent-hover: #df922b;
  --sq-imp-soft: rgba(240, 163, 59, 0.16);
  --sq-imp-shadow: 0 4px 16px rgba(0, 0, 0, 0.30);
}
html, body {
  background: var(--canvas) !important;
  color: var(--fg) !important;
  font-family: "Segoe UI Variable", "Segoe UI", "Microsoft YaHei UI", sans-serif !important;
  font-size: 13px !important;
}
main, .container, .container-fluid {
  max-width: 680px !important;
  margin: 0 auto !important;
  padding: 16px 18px 20px !important;
}
h1, h2, h3, .h4, .h5 {
  font-weight: 700 !important;
  color: var(--fg) !important;
  letter-spacing: -0.01em !important;
}
section, .card, .box, .border, fieldset, .list-group-item {
  background: var(--canvas-elevated) !important;
  color: var(--fg) !important;
  border: 1px solid var(--border) !important;
  border-radius: 12px !important;
  box-shadow: var(--sq-imp-shadow) !important;
}
.card, section {
  padding: 12px 16px !important;
  margin-bottom: 12px !important;
}
.form-control, .form-select, select, input[type="text"] {
  background-color: var(--canvas-inset) !important;
  color: var(--fg) !important;
  border: 1px solid var(--border) !important;
  border-radius: 9px !important;
  padding: 6px 10px !important;
  font-size: 13px !important;
}
.form-control:focus, .form-select:focus, select:focus, input[type="text"]:focus {
  border-color: var(--sq-imp-accent) !important;
  box-shadow: 0 0 0 3px var(--sq-imp-soft) !important;
  outline: none !important;
}
button, .btn {
  border-radius: 9px !important;
  font-weight: 600 !important;
  font-size: 13px !important;
  padding: 6px 16px !important;
  border: 1px solid var(--border) !important;
  background: var(--canvas-elevated) !important;
  color: var(--fg) !important;
  transition: background-color 0.14s ease, border-color 0.14s ease, color 0.14s ease !important;
}
button:hover, .btn:hover {
  border-color: var(--sq-imp-accent) !important;
  color: var(--sq-imp-accent) !important;
  background: var(--sq-imp-soft) !important;
}
.btn-primary, button.btn-primary, button[type="submit"] {
  background: var(--sq-imp-accent) !important;
  border-color: var(--sq-imp-accent) !important;
  color: #ffffff !important;
}
.nightMode .btn-primary, :root.night-mode .btn-primary,
.nightMode button[type="submit"], :root.night-mode button[type="submit"] {
  color: #1c1d1f !important;
}
.btn-primary:hover, button.btn-primary:hover, button[type="submit"]:hover {
  background: var(--sq-imp-accent-hover) !important;
  border-color: var(--sq-imp-accent-hover) !important;
  color: #ffffff !important;
}
.nightMode .btn-primary:hover, :root.night-mode .btn-primary:hover {
  color: #1c1d1f !important;
}
table {
  border-collapse: separate !important;
  border-spacing: 0 !important;
  border-radius: 10px !important;
  overflow: hidden !important;
  border: 1px solid var(--border) !important;
  background: var(--canvas-elevated) !important;
}
th, td {
  border-color: var(--border-subtle) !important;
  padding: 7px 10px !important;
  color: var(--fg) !important;
}
thead th {
  background: var(--canvas-inset) !important;
  color: var(--fg-subtle) !important;
  font-weight: 600 !important;
}
::-webkit-scrollbar { width: 8px; height: 8px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: var(--border); border-radius: 4px; }
"""


def get_import_web_raw_css() -> str:
    """Return raw CSS string for dynamic injection into Anki's SvelteKit ImportDialog webview."""
    return _IMPORT_WEB_RAW_CSS


def get_browser_window_qss(night_mode: bool = False) -> str:
    """Return cohesive Light/Dark PyQt6 QSS for Anki's Card Browser window."""
    if night_mode:
        p = {
            "bg": "#1c1d1f",
            "card": "#25272a",
            "surf2": "#2e3035",
            "border": "#3a3d44",
            "hover": "#33363c",
            "text": "#eceef1",
            "muted": "#9599a3",
            "accent": "#f0a33b",
            "accent_soft": "rgba(240, 163, 59, 0.16)",
            "scroll": "#484c55",
        }
    else:
        p = {
            "bg": "#f3f5f9",
            "card": "#ffffff",
            "surf2": "#f8fafc",
            "border": "#e2e8f0",
            "hover": "#f1f5f9",
            "text": "#0f172a",
            "muted": "#64748b",
            "accent": "#2563eb",
            "accent_soft": "rgba(37, 99, 235, 0.11)",
            "scroll": "#cbd5e1",
        }

    chk_png = os.path.join(os.path.dirname(__file__), "check_mark.png")
    chk_img_rule = (
        f'  image: url("{chk_png.replace(os.sep, "/")}");\n'
        if os.path.isfile(chk_png)
        else ""
    )
    chev_png = os.path.join(
        os.path.dirname(__file__),
        "chevron_down_dark.png" if night_mode else "chevron_down_light.png",
    )
    chev_img_rule = (
        f'  image: url("{chev_png.replace(os.sep, "/")}");\n'
        if os.path.isfile(chev_png)
        else ""
    )

    return f"""
QMainWindow, QDialog {{
  background-color: {p['bg']};
  color: {p['text']};
  font-family: "Segoe UI Variable", "Segoe UI", "Microsoft YaHei UI", sans-serif;
  font-size: 12.5px;
}}
QWidget#centralwidget, QDockWidget, QDockWidget > QWidget {{
  background-color: {p['bg']};
  color: {p['text']};
}}
QMenuBar {{
  background-color: {p['bg']};
  color: {p['muted']};
  border-bottom: 1px solid {p['border']};
  padding: 2px 6px;
  font-size: 12.5px;
}}
QMenuBar::item {{
  background: transparent;
  padding: 4px 10px;
  border-radius: 6px;
}}
QMenuBar::item:selected {{
  background-color: {p['accent_soft']};
  color: {p['accent']};
}}
QMenu {{
  background-color: {p['card']};
  color: {p['text']};
  border: 1px solid {p['border']};
  border-radius: 10px;
  padding: 5px;
}}
QMenu::item {{
  padding: 5px 24px 5px 28px;
  border-radius: 7px;
  margin: 1px 0;
}}
QMenu::item:selected {{
  background-color: {p['accent_soft']};
  color: {p['accent']};
}}
QMenu::indicator {{
  width: 14px;
  height: 14px;
  left: 8px;
  border-radius: 4px;
  border: 1px solid {p['border']};
  background-color: {p['surf2']};
}}
QMenu::indicator:checked {{
  border-color: {p['accent']};
  background-color: {p['accent']};
{chk_img_rule}}}
QMenu::separator {{
  height: 1px;
  background: {p['border']};
  margin: 4px 8px;
}}
QLineEdit, QComboBox {{
  background-color: {p['card']};
  color: {p['text']};
  border: 1px solid {p['border']};
  border-radius: 8px;
  padding: 5px 10px;
  min-height: 20px;
}}
QComboBox {{
  combobox-popup: 0;
  padding: 5px 10px;
}}
QComboBox:hover {{
  border-color: {p['muted']};
}}
QComboBox:on {{
  border-color: {p['accent']};
}}
QComboBox::drop-down {{
  subcontrol-origin: padding;
  subcontrol-position: top right;
  width: 26px;
  border: none;
  background: transparent;
}}
QComboBox::down-arrow {{
{chev_img_rule}  width: 13px;
  height: 13px;
}}
QDockWidget QLineEdit {{
  padding: 4px 6px;
  font-size: 12px;
  min-height: 20px;
}}
QDockWidget QToolButton {{
  padding: 3px;
  margin: 0px;
  border-radius: 6px;
  color: {p['text']};
  background: transparent;
}}
QDockWidget QToolButton:hover {{
  background-color: {p['accent_soft']};
  color: {p['accent']};
}}
QLineEdit:focus, QComboBox:focus {{
  border-color: {p['accent']};
}}
QComboBox QAbstractItemView {{
  background-color: {p['card']};
  color: {p['text']};
  border: 1px solid {p['border']};
  border-radius: 10px;
  padding: 4px;
  selection-background-color: {p['accent_soft']};
  selection-color: {p['accent']};
  outline: 0;
}}
QPushButton {{
  background-color: {p['card']};
  color: {p['text']};
  border: 1px solid {p['border']};
  border-radius: 8px;
  padding: 5px 11px;
  font-size: 12.5px;
  font-weight: 600;
}}
QPushButton:hover {{
  border-color: {p['accent']};
  color: {p['accent']};
  background-color: {p['accent_soft']};
}}
QTreeView, QTableView {{
  background-color: {p['card']};
  alternate-background-color: {p['surf2']};
  color: {p['text']};
  border: 1px solid {p['border']};
  border-radius: 10px;
  outline: 0;
  gridline-color: transparent;
}}
QTreeView::item {{
  padding: 4px 6px;
  border: none;
}}
QTableView::item {{
  padding: 5px 12px;
  border: none;
}}
QTreeView::item:hover, QTableView::item:hover {{
  background-color: {p['hover']};
}}
QTreeView::item:selected, QTableView::item:selected {{
  background-color: {p['accent_soft']};
  color: {p['accent']};
}}
QHeaderView::section {{
  background-color: {p['surf2']};
  color: {p['muted']};
  border: none;
  border-bottom: 1px solid {p['border']};
  border-right: 1px solid {p['border']};
  padding: 7px 12px;
  font-size: 12px;
  font-weight: 600;
}}
QHeaderView::section:last {{
  border-right: none;
}}
QSplitter::handle {{
  background-color: transparent;
  width: 6px;
  height: 6px;
}}
QSplitter::handle:hover {{
  background-color: {p['accent_soft']};
  border-radius: 3px;
}}
QScrollBar:vertical {{
  background: transparent;
  width: 8px;
  margin: 2px;
}}
QScrollBar::handle:vertical {{
  background: {p['scroll']};
  border-radius: 4px;
  min-height: 24px;
}}
QScrollBar:horizontal {{
  background: transparent;
  height: 8px;
  margin: 2px;
}}
QScrollBar::handle:horizontal {{
  background: {p['scroll']};
  border-radius: 4px;
  min-width: 24px;
}}
QScrollBar::add-line, QScrollBar::sub-line,
QScrollBar::add-page, QScrollBar::sub-page {{
  background: none;
  border: none;
  width: 0;
  height: 0;
}}
"""


def apply_browser_theme(browser: Any) -> None:
    """Apply unified Light/Dark QSS, palette, WebEngine tinting, app icon, and clean table styling to Browser."""
    if browser is None:
        return
    sync_anki_canvas_colors()
    night = is_night_mode()
    sync_app_palette(night)
    apply_window_icon(browser)
    _apply_win32_dark_titlebar(browser, night)
    _schedule_titlebar_reapply(browser)

    bg_hex = "#1c1d1f" if night else "#f3f5f9"
    fg_hex = "#eceef1" if night else "#0f172a"
    theme_changed = getattr(browser, "_sq_browser_theme_night", None) is not bool(night)
    try:
        from aqt.qt import QColor, QPalette

        if theme_changed:
            if hasattr(browser, "palette") and hasattr(browser, "setPalette"):
                pal = browser.palette()
                qbg = QColor(bg_hex)
                qfg = QColor(fg_hex)
                pal.setColor(QPalette.ColorRole.Window, qbg)
                pal.setColor(QPalette.ColorRole.Base, qbg)
                pal.setColor(QPalette.ColorRole.WindowText, qfg)
                pal.setColor(QPalette.ColorRole.Text, qfg)
                browser.setPalette(pal)
            if hasattr(browser, "setAutoFillBackground"):
                browser.setAutoFillBackground(True)
        if hasattr(browser, "findChildren"):
            try:
                from aqt.qt import QWebEngineView

                for wv in browser.findChildren(QWebEngineView):
                    tint_webview(wv, night)
            except Exception:
                pass
    except Exception:
        pass

    if theme_changed and hasattr(browser, "setStyleSheet"):
        browser.setStyleSheet(get_browser_window_qss(night))
        try:
            setattr(browser, "_sq_browser_theme_night", bool(night))
        except Exception:
            pass
    _polish_input_controls(browser, night)
    form = getattr(browser, "form", None)
    tv = getattr(form, "tableView", None) if form is not None else None
    if tv is not None:
        if hasattr(tv, "setShowGrid"):
            tv.setShowGrid(False)
        if hasattr(tv, "setAlternatingRowColors"):
            tv.setAlternatingRowColors(True)
        vh = tv.verticalHeader() if hasattr(tv, "verticalHeader") else None
        if vh is not None and hasattr(vh, "setDefaultSectionSize"):
            vh.setDefaultSectionSize(34)
    sb = getattr(browser, "sidebar", None)
    if sb is not None and hasattr(sb, "setIndentation"):
        try:
            sb.setIndentation(14)
        except Exception:
            pass


def wrap_bottom_bar_html(body_html: str, label: str | None = None, extra_btn_html: str = "") -> str:
    """Fold Anki's low-frequency BottomBar buttons horizontally behind a quiet toggle pill."""
    if not body_html or 'class="sq-bot-wrap"' in body_html:
        return body_html
    eff_label = label if label is not None else i18n.tr("bottom_manage_decks")
    safe_label = html.escape(eff_label)
    safe_hide = html.escape(i18n.tr("bottom_collapse"))

    def _repl(match: re.Match[str]) -> str:
        prefix, inner, suffix = match.group(1), match.group(2), match.group(3)
        if not inner or "<button" not in inner.lower():
            return match.group(0)
        attr_show = html.escape(f"{eff_label} ▸", quote=True)
        attr_hide = html.escape(i18n.tr("bottom_collapse"), quote=True)
        toggle = (
            f'<button type="button" class="sq-bot-toggle" '
            f'data-show="{attr_show}" data-hide="{attr_hide}" '
            f'onclick="var g=this.nextElementSibling;var o=g.classList.toggle(\'open\');'
            f'this.textContent=o?this.dataset.hide:this.dataset.show;">'
            f'{attr_show}</button>'
        )
        return f'{prefix}<div class="sq-bot-wrap">{toggle}<span class="sq-bot-group">{inner}{extra_btn_html}</span></div>{suffix}'

    return re.sub(r"(<td[^>]*>)(.*?)(</td>)", _repl, body_html, count=1, flags=re.I | re.S)


def render_mode_controls(mode: str, *, review: bool = False, smart: bool = False, reason: str = "") -> str:
    """Select a mode without starting a queue. Menus use the same themed popup as the toolbar."""
    def button(label: str, command: str, active: bool, tip: str, menu: bool = False) -> str:
        attr = ' aria-haspopup="menu"' if menu else ''
        if command == "smart_here" and smart and reason:
            attr += f' aria-description="{html.escape(tip)}"'
        if command=="set_mode:context":
            attr += ' data-mode="context"' 
        cls = "sq-seg-btn" + (" active" if active else "") + (" sq-family" if menu else "")
        return (f'<button type="button" class="{cls}" aria-pressed="{str(active).lower()}"{attr} '
                f'title="{html.escape(tip)}" onclick="pycmd(\'sequoia:{command}\')">{html.escape(label)}</button>')

    def family(key: str, modes: tuple[str, ...]) -> str:
        active = not smart and mode in modes
        return button(i18n.tr(f"mode_{mode}_short" if active else key), "family:"+key, active,
                      " / ".join(i18n.tr(f"mode_{k}_name") for k in modes), True)

    label = i18n.tr("smart_title")
    tip = i18n.tr("fp_smart")
    if review and smart:
        tip = i18n.tr(f"mode_{mode}_name")
        if reason:
            label += " · " + i18n.tr(f"mode_{mode}_short")
            tip += " — " + i18n.tr(reason)

    return (
        '<style>'
        '.sq-seg{display:flex;flex-wrap:wrap;max-width:100%;align-items:stretch;justify-content:center;box-sizing:border-box}'
        '.sq-seg button[data-mode=context]{--sq-accent:#a33862;--sq-accent-soft:#fce8f0}'
        ':root.night-mode .sq-seg button[data-mode=context],.nightMode .sq-seg button[data-mode=context]{--sq-accent:#ffadc8;--sq-accent-soft:#502f40}'
        '@media(max-width:760px){.sq-seg button.sq-seg-btn{padding:5px 7px!important;font-size:12px!important}}' 
        '.sq-seg button.sq-seg-btn{display:inline-flex;align-items:center;justify-content:center;gap:7px;'
        'min-height:31px;line-height:1.4!important;text-decoration:none!important;white-space:normal}'
        '.sq-seg button.sq-family:after{content:"";width:5px;height:5px;border:solid currentColor;'
        'border-width:0 1.5px 1.5px 0;transform:translateY(-1px) rotate(45deg)}'
        '.sq-seg button.sq-seg-btn:focus-visible{outline:2px solid var(--sq-accent)!important;outline-offset:1px}'
        ':root body .sq-seg button.sq-seg-btn.active[aria-pressed=true],:root body .sq-seg button.sq-seg-btn.active[aria-pressed=true]:hover{background:var(--sq-accent-soft)!important;'
        'color:var(--sq-accent)!important;border-color:transparent!important;box-shadow:none!important}'
        '</style>'
        + button(label, "smart_here" if review else "choose_smart", smart, tip)
        + family("group_spell", ("syllable", "blind"))
        + button(i18n.tr("mode_context_short"),"set_mode:context",not smart and mode=="context",i18n.tr("mode_context_desc"))
        + button(i18n.tr("mode_shadow_short"), "set_mode:shadow", not smart and mode=="shadow", i18n.tr("mode_shadow_opt"))
        + family("group_read", ("off", "listen"))
    )


def render_home_banner(cfg: dict, stats: dict, mistake_cnt: int = 0) -> str:
    """Render calm single-row spelling control banner with mode switcher and top 3 actions."""
    mode = cfg.get("mode", "syllable")
    if mode not in ("syllable", "blind", "context", "shadow", "listen", "off"):
        mode = "syllable"

    seg_btns = render_mode_controls(mode, smart=cfg.get("smart_enabled", True))

    err_lbl = html.escape(i18n.tr("hero_btn_mistakes"))
    if mistake_cnt > 0:
        mistake_cls = "sq-home-action has-count"
        mistake_html = f'📕 {err_lbl} <span class="sq-badge">{int(mistake_cnt)}</span>'
        mistake_tip = i18n.tr("home_bar_err_tip", n=int(mistake_cnt))
    else:
        mistake_cls = "sq-home-action"
        mistake_html = f"📕 {err_lbl}"
        mistake_tip = i18n.tr("home_bar_err_idle_tip")

    return (
        '<div class="sq-home-bar">'
        '  <div class="sq-home-left">'
        f'    <span class="sq-brand" title="{html.escape(i18n.tr("home_bar_title"))}">⌨</span>'
        f'    <div class="sq-seg">{seg_btns}</div>'
        '  </div>'
        '  <div class="sq-home-right">'
        f'    <button type="button" class="sq-home-action primary-soft" title="{html.escape(i18n.tr("qa_title"))} (Ctrl+Shift+W)" onclick="pycmd(\'sequoia:quick_add\')">➕ {html.escape(i18n.tr("hero_btn_quick_add"))}</button>'
        f'    <button type="button" class="{mistake_cls}" title="{html.escape(mistake_tip)}" onclick="pycmd(\'sequoia:open_mistakes\')">{mistake_html}</button>'
        f'    <button type="button" class="sq-home-action" title="{html.escape(i18n.tr("nav_settings_tip"))}" onclick="pycmd(\'sequoia:open_settings\')">⚙</button>'
        '  </div>'
        '</div>'
    )


def render_free_practice_panel(
    has_temp_deck: bool,
    rated_today: int,
    ahead_count: int = 0,
    ahead_days: int = 3,
    weight_pct: int = 50,
) -> str:
    """Render streamlined Quick Practice card: 3 high-frequency actions + collapsible drawer."""
    ahead_label = f'⏩ {html.escape(i18n.tr("hero_cta_ahead", n=int(ahead_count)))}' if ahead_count > 0 else f'⏩ {html.escape(i18n.tr("fp_tab_ahead"))}'
    ahead_tip = i18n.tr("home_ahead_tip", d=int(ahead_days), w=int(weight_pct))
    cleanup_btn = (
        f'<button type="button" class="sq-free-btn warn" title="{html.escape(i18n.tr("home_cleanup_btn"))}" '
        f'onclick="pycmd(\'sequoia:cleanup_free\')">🧹 {html.escape(i18n.tr("home_cleanup_btn"))}</button>'
        if has_temp_deck
        else ""
    )
    rt_base = html.escape(i18n.tr("home_retrain_today"))
    today_txt = f"{rt_base} ({int(rated_today)})" if rated_today > 0 else rt_base

    return (
        '<div class="sq-quick-card">'
        '  <div class="sq-quick-top">'
        '    <div class="sq-quick-main">'
        f'      <button type="button" class="sq-free-btn primary" title="{html.escape(i18n.tr("fp_title"))} (Ctrl+Shift+F)" onclick="pycmd(\'sequoia:open_free_picker\')">📚 {html.escape(i18n.tr("ov_act_groups"))}</button>'
        f'      <button type="button" class="sq-free-btn" title="{html.escape(ahead_tip)}" onclick="pycmd(\'sequoia:review_ahead_smart\')">{ahead_label}</button>'
        f'      <button type="button" class="sq-free-btn" onclick="pycmd(\'sequoia:extend_new:10\')">➕ {html.escape(i18n.tr("hero_cta_extend10"))}</button>'
        f'      {cleanup_btn}'
        '    </div>'
        '    <button type="button" class="sq-fold-trigger" id="sq-more-trigger" '
        'onclick="var d=document.getElementById(\'sq-more-drawer\');var o=d.classList.toggle(\'open\');if(!o)d.querySelector(\'#sq-series\').checked=false;this.classList.toggle(\'open\',o);">'
        f'      {html.escape(i18n.tr("fin_more"))} <span class="sq-chev">▾</span>'
        '    </button>'
        '  </div>'
        '  <div class="sq-fold-drawer" id="sq-more-drawer">'
        f'    <button type="button" class="sq-free-btn subtle" onclick="pycmd(\'sequoia:free_today:20\')">{today_txt}</button>'
        f'    <button type="button" class="sq-free-btn subtle" onclick="pycmd(\'sequoia:free_random:20\')">🎲 {html.escape(i18n.tr("hero_random20"))}</button>'
        f'    <button type="button" class="sq-free-btn subtle" onclick="pycmd(\'sequoia:extend_new:20\')">➕ {html.escape(i18n.tr("fin_plus20"))}</button>'
        f'    <button type="button" class="sq-free-btn subtle" onclick="pycmd(\'sequoia:open_free_picker:ahead\')">⏩ {html.escape(i18n.tr("fp_tab_ahead"))}</button>'
        f'    <button type="button" class="sq-free-btn subtle" onclick="pycmd(\'sequoia:open_stats\')">📊 {html.escape(i18n.tr("today_stats_hdr"))}</button>'
        '  </div>'
        '</div>'
    )


def render_group_page(active_picker_did: int, groups_list: list[dict], page: int, pages: int) -> str:
    if not groups_list:
        return '<div class="sq-gd-more-foot">' + html.escape(i18n.tr("fp_empty_start")) + '</div>'
    tiles_html = "".join(
        f'<button type="button" class="sq-group-tile" {"disabled style=opacity:.5" if g.get("available") == 0 else ""} onclick="pycmd(document.getElementById(\'sq-series\')?.checked?\'sequoia:series_start:{int(active_picker_did)}:{int(g["index"])}\':\'sequoia:start_group:{int(active_picker_did)}:{int(g["index"])}\')">'
        '  <div class="sq-gt-top">'
        f'    <span>{html.escape(i18n.tr("hero_group_tile", n=str(int(g["index"])).zfill(2)))}</span>'
        f'    <span class="sq-gt-num">{int(g["studied"])}/{int(g["total"])}</span>'
        '  </div>'
        '  <div class="sq-gt-bar">'
        f'    <div class="sq-gt-fill" style="width:{round(100 * g["studied"] / max(1, g["total"]))}%;"></div>'
        '  </div>'
        f'  <div class="sq-gt-prev">{html.escape(i18n.tr("toast_group_empty") if g.get("available") == 0 else g["preview"])}</div>'
        '</button>'
        for g in groups_list
    )
    nav = ""
    if pages > 1:
        def arrow(target: int, key: str, icon: str) -> str:
            attr = "disabled" if target < 1 or target > pages else ""
            return (f'<button type="button" class="sq-home-action" {attr} aria-label="{html.escape(i18n.tr(key))}" '
                    f'onclick="pycmd(\'sequoia:group_page:{active_picker_did}:{target}\')">{icon}</button>')
        hint = html.escape(i18n.tr("group_jump"))
        jump = (
            "event.stopPropagation();"
            "if(event.isComposing)return;"
            "if(event.key==='Escape'){this.blur();return;}"
            "if(event.key!=='Enter')return;"
            "event.preventDefault();"
            "const raw=this.value.trim().replace(/[٠-٩]/g,c=>String(c.charCodeAt(0)-1632));"
            "const n=/^[0-9]+$/.test(raw)?Number(raw):0;"
            f"if(n>=1&&n<={pages})pycmd('sequoia:group_page:{int(active_picker_did)}:'+n);"
            "else{this.value=this.defaultValue;this.select();}"
        )
        field = (f'<input class="sq-page-number" type="text" inputmode="numeric" autocomplete="off" '
                 f'aria-label="{hint}" title="{hint}" value="{page}" maxlength="{len(str(pages))+1}" '
                 f'style="width:{len(str(pages))}ch" onfocus="this.select()" onblur="this.value=this.defaultValue" '
                 f'onkeydown="{html.escape(jump)}">')
        nav = ('<div class="sq-page-nav" dir="ltr">' + arrow(page-1, "common_back", "‹")
               + field + f'<span>/ {pages}</span>' + arrow(page+1, "common_next", "›") + '</div>')
    return f'<div class="sq-group-grid">{tiles_html}</div>{nav}'


def render_hero_home_panel(
    cfg: dict[str, Any],
    total_due: int = 0,
    next_deck_label: str = "",
    active_temp: tuple[int, str, int] | None = None,
    mistake_cnt: int = 0,
    rated_today: int = 0,
    ahead_count: int = 0,
    ahead_days: int = 3,
    weight_pct: int = 50,
    picker_decks: list[dict[str, Any]] | None = None,
    active_picker_did: int = 0,
    picker_groups: list[dict[str, Any]] | None = None,
    drawer_open: bool = False,
    mode_stats: dict[str, dict[str, Any]] | None = None,
    checkup_nudge: dict[str, Any] | None = None,
    tomorrow_due: int = 0,
    is_empty_col: bool = False,
    available_update: dict[str, Any] | None = None,
    user_name: str = "",
) -> str:
    """Render unified modern Hero Action Card, welcome onboarding (empty col), and update pill."""
    update_ver = str((available_update or {}).get("version") or "").strip()
    update_pill = (
        f'<button type="button" class="sq-free-btn subtle" title="{html.escape(i18n.tr("hero_new_ver", ver=update_ver))}" '
        f'onclick="pycmd(\'sequoia:open_update\')">{html.escape(i18n.tr("hero_new_ver", ver=update_ver))}</button>'
        if update_ver
        else ""
    )
    rtl_attr = ' dir="rtl"' if i18n.is_rtl() else ""
    clean_uname = str(user_name or "").strip()
    greet_html = ""
    if clean_uname:
        import datetime as _dt

        try:
            _hr = _dt.datetime.now().hour
        except Exception:
            _hr = 10
        _gkey = "greet_morning" if 5 <= _hr < 12 else ("greet_afternoon" if 12 <= _hr < 18 else "greet_evening")
        greet_html = f'<div class="sq-hero-greet">{html.escape(i18n.tr(_gkey, name=clean_uname))}</div>'

    if is_empty_col:
        wel_title = (
            i18n.tr("hero_welcome_named", name=clean_uname)
            if clean_uname
            else i18n.tr("hero_welcome_title")
        )
        return (
            f'<div class="sq-hero-card"{rtl_attr}>'
            '  <div class="sq-hero-head">'
            '    <div class="sq-hero-status">'
            f'      {greet_html}'
            f'      <div class="sq-hero-title"><span class="sq-hero-dot"></span>{html.escape(wel_title)}</div>'
            f'      <div class="sq-hero-sub">{html.escape(i18n.tr("hero_welcome_sub"))}</div>'
            '    </div>'
            '  </div>'
            '  <div class="sq-hero-actions">'
            '    <div class="sq-hero-left-btns">'
            f'      <button type="button" class="sq-free-btn primary" onclick="pycmd(\'sequoia:import_apkg\')">{svg_icon("download", 14)} {html.escape(i18n.tr("btn_import_apkg"))}</button>'
            f'      <button type="button" class="sq-free-btn" onclick="pycmd(\'sequoia:open_converter\')">{svg_icon("sliders", 13)} {html.escape(i18n.tr("btn_deck_converter"))}</button>'
            f'      <button type="button" class="sq-free-btn" onclick="pycmd(\'sequoia:quick_add\')">{svg_icon("plus", 13)} {html.escape(i18n.tr("btn_manual_quick_add"))}</button>'
            f'      {update_pill}'
            '    </div>'
            '  </div>'
            '  <div class="sq-welcome-steps">'
            f'    <div class="sq-welcome-step"><span class="sq-ws-num">01</span><span class="sq-ws-title">{html.escape(i18n.tr("welcome_s1_t"))}</span><span class="sq-ws-desc">{html.escape(i18n.tr("welcome_s1_d"))}</span></div>'
            f'    <div class="sq-welcome-step"><span class="sq-ws-num">02</span><span class="sq-ws-title">{html.escape(i18n.tr("welcome_s2_t"))}</span><span class="sq-ws-desc">{html.escape(i18n.tr("welcome_s2_d"))}</span></div>'
            f'    <div class="sq-welcome-step"><span class="sq-ws-num">03</span><span class="sq-ws-title">{html.escape(i18n.tr("welcome_s3_t"))}</span><span class="sq-ws-desc">{html.escape(i18n.tr("welcome_s3_d"))}</span></div>'
            '  </div>'
            '</div>'
        )

    mode = cfg.get("mode", "syllable")
    if mode not in MODE_META:
        mode = "syllable"

    mode_meta_loc = {k: get_mode_meta(k) for k in ("syllable", "blind", "context", "shadow", "listen", "off")}
    smart = bool(cfg.get("smart_enabled", True))
    seg_btns = render_mode_controls(mode, smart=smart)

    cur_meta = mode_meta_loc[mode]
    night_now = is_night_mode()
    mode_color = cur_meta["dark"] if night_now else cur_meta["color"]
    mode_soft = cur_meta.get("dark_soft", cur_meta["soft"]) if night_now else cur_meta["soft"]
    if total_due < 0:
        return (f'<div class="sq-hero"><button type="button" class="sq-free-btn" '
                f'onclick="pycmd(\'sequoia:retry_home\')">{html.escape(i18n.tr("retry_home"))}</button></div>')
    m_info = (mode_stats or {}).get(mode) or {}
    m_unique = int(m_info.get("unique", 0))
    m_today = int(m_info.get("today", 0))
    m_acc = m_info.get("acc")
    if m_unique > 0 or m_today > 0:
        prog_parts = [i18n.tr("hero_mode_stat_prog", u=m_unique)]
        if m_today > 0:
            prog_parts.append(i18n.tr("hero_mode_stat_today", t=m_today))
        if m_acc is not None:
            prog_parts.append(f"{int(m_acc)}%")
        mode_prog_txt = " · ".join(prog_parts)
    else:
        mode_prog_txt = i18n.tr("hero_mode_stat_idle")

    if smart:
        cur_meta = dict(name=i18n.tr("smart_title"), desc=i18n.tr("smart_desc"))
        mode_color, mode_soft = "var(--sq-accent)", "var(--sq-accent-soft)"
        mode_prog_txt = ""
    mode_strip_html = (
        f'<div class="sq-mode-strip" data-mode="{("smart" if smart else mode)}" style="--sq-mode-c:{mode_color};--sq-mode-soft:{mode_soft};">'
        f'  <span class="sq-mode-desc"><b>{html.escape(cur_meta["name"])}</b> <span>· {html.escape(cur_meta["desc"])}</span></span>'
        f'  <span class="sq-mode-prog">{html.escape(mode_prog_txt)}</span>'
        '</div>'
    )

    temp_rem = int(active_temp[2]) if active_temp is not None else 0
    if total_due > 0:
        hero_title = f'<span class="sq-hero-dot"></span>{html.escape(i18n.tr("hero_today_study"))}'
        sub_part = f"{next_deck_label} · " if next_deck_label and not smart else ""
        sub_txt = i18n.tr("hero_today_sub_due", sub_part=sub_part, due=int(total_due))
        if temp_rem > 0:
            sub_txt += i18n.tr("hero_today_sub_paused_note", rem=temp_rem)
        hero_sub = html.escape(sub_txt)
    elif temp_rem > 0:
        hero_title = f'<span class="sq-hero-dot"></span>{html.escape(i18n.tr("hero_today_study"))}'
        hero_sub = html.escape(i18n.tr("hero_paused_only_sub", rem=temp_rem))
    else:
        hero_title = f'<span class="sq-hero-badge-ok">{svg_icon("check", 13)}</span>{html.escape(i18n.tr("hero_done_title"))}'
        if mistake_cnt > 0:
            hero_sub = html.escape(i18n.tr("hero_done_mistakes", cnt=int(mistake_cnt)))
        elif tomorrow_due >= 15:
            hero_sub = html.escape(i18n.tr("hero_done_tomorrow", cnt=int(tomorrow_due)))
        else:
            hero_sub = html.escape(i18n.tr("hero_done_idle"))

    resume_html = ""
    if active_temp is not None:
        _, _, rem = active_temp
        resume_html = (
            '<div class="sq-resume-bar">'
            f'  <span class="sq-resume-txt">{svg_icon("pause", 13)} {html.escape(i18n.tr("hero_resume_rem", rem=int(rem)))}</span>'
            '  <div class="sq-resume-btns">'
            f'    <button type="button" class="sq-free-btn warn" onclick="pycmd(\'sequoia:resume_temp\')">{svg_icon("play", 13)} {html.escape(i18n.tr("hero_resume_btn"))}</button>'
            '    <button type="button" class="sq-home-action" onclick="pycmd(\'sequoia:cleanup_free\')">×</button>'
            '  </div>'
            '</div>'
        )

    ahead_tip = f"{i18n.tr('hero_cta_ahead', n=int(ahead_count))} ({int(ahead_days)}d · {int(weight_pct)}%)"
    if total_due > 0:
        primary_cta = (
            f'<button type="button" class="sq-free-btn primary" onclick="pycmd(\'sequoia:start_today_study\')">{svg_icon("play", 13)} {html.escape(i18n.tr("hero_cta_start", n=int(total_due)))}</button>'
        )
        secondary_cta = ""
    elif smart:
        primary_cta = (
            f'<button type="button" class="sq-free-btn primary" onclick="pycmd(\'sequoia:start_today_study\')">'
            f'{svg_icon("play", 13)} {html.escape(i18n.tr("smart_more"))}</button>'
        )
        secondary_cta = ""
    elif ahead_count > 0:
        primary_cta = (
            f'<button type="button" class="sq-free-btn" title="{html.escape(ahead_tip)}" onclick="pycmd(\'sequoia:review_ahead_smart\')">{svg_icon("fast_forward", 13)} {html.escape(i18n.tr("hero_cta_ahead", n=int(ahead_count)))}</button>'
        )
        secondary_cta = (
            f'<button type="button" class="sq-free-btn" onclick="pycmd(\'sequoia:extend_new:10\')">{svg_icon("plus", 13)} {html.escape(i18n.tr("hero_cta_extend10"))}</button>'
        )
    else:
        primary_cta = (
            f'<button type="button" class="sq-free-btn" onclick="pycmd(\'sequoia:extend_new:10\')">{svg_icon("plus", 13)} {html.escape(i18n.tr("hero_cta_extend10"))}</button>'
        )
        secondary_cta = ""

    err_lbl = html.escape(i18n.tr("hero_btn_mistakes"))
    if mistake_cnt > 0:
        mistake_cls = "sq-util-btn has-count"
        mistake_html = f'{svg_icon("bookmark", 13)} {err_lbl} <span class="sq-badge">{int(mistake_cnt)}</span>'
        mistake_tip = f"{err_lbl} ({int(mistake_cnt)})"
    else:
        mistake_cls = "sq-util-btn"
        mistake_html = f'{svg_icon("bookmark", 13)} {err_lbl}'
        mistake_tip = err_lbl

    drawer_cls = "sq-group-drawer open" if drawer_open else "sq-group-drawer"
    picker_btn_cls = "sq-free-btn active-drawer" if drawer_open else "sq-free-btn"

    # Build in-page group drawer
    deck_tabs = "".join(
        f'<button type="button" data-deck="{int(d["id"])}" class="sq-gd-deck{" active" if int(d["id"]) == int(active_picker_did) else ""}" '
        f'onclick="pycmd(\'sequoia:group_page:{int(d["id"])}:0\')">{html.escape(d["short_name"])}</button>'
        for d in (picker_decks or [])
    )

    groups_list = picker_groups or []
    group_content = render_group_page(active_picker_did, groups_list, 1, 1) if groups_list else ""
    today_btn = (
        f'<button type="button" class="sq-home-action" onclick="pycmd(\'sequoia:free_today:20\')">{svg_icon("rotate_ccw", 12)} {int(rated_today)}</button>'
        if rated_today > 0
        else ""
    )

    nudge_dot = '<span class="sq-nudge-dot"></span>' if (checkup_nudge and checkup_nudge.get("should_nudge")) else ""
    quiz_tip = (
        str(checkup_nudge.get("reason") or "")
        if (checkup_nudge and checkup_nudge.get("should_nudge") and checkup_nudge.get("reason"))
        else i18n.tr("quiz_title")
    )

    return (
        f'<div class="sq-hero-card"{rtl_attr}>'
        '  <div class="sq-hero-head">'
        '    <div class="sq-hero-status">'
        f'      {greet_html}'
        f'      <div class="sq-hero-title">{hero_title}</div>'
        f'      <div class="sq-hero-sub">{hero_sub}</div>'
        '    </div>'
        '    <div class="sq-hero-utils">'
        f'      <button type="button" class="sq-util-btn primary-soft" title="Ctrl+Shift+W" onclick="pycmd(\'sequoia:quick_add\')">{svg_icon("plus", 13)} {html.escape(i18n.tr("hero_btn_quick_add"))}</button>'
        f'      <button type="button" class="{mistake_cls}" title="{html.escape(mistake_tip)}" onclick="pycmd(\'sequoia:open_mistakes\')">{mistake_html}</button>'
        f'      <button type="button" class="sq-util-btn" title="{html.escape(quiz_tip)} (Ctrl+Shift+T)" onclick="pycmd(\'sequoia:open_quiz\')">{svg_icon("check_square", 13)} {html.escape(i18n.tr("hero_btn_quiz"))}{nudge_dot}</button>'
        f'      <button type="button" class="sq-util-btn" onclick="pycmd(\'sequoia:open_exam\')">{svg_icon("file_text", 13)} {html.escape(i18n.tr("hero_btn_exam"))}</button>'
        '    </div>'
        '  </div>'
        f'  {resume_html}'
        '  <div class="sq-hero-actions">'
        '    <div class="sq-hero-left-btns">'
        f'      {primary_cta}'
        f'      {secondary_cta}'
        f'      <button type="button" id="sq-group-toggle" class="{picker_btn_cls}" title="Ctrl+Shift+F" '
        f'onclick="var d=document.getElementById(\'sq-group-drawer\');var o=d.classList.toggle(\'open\');if(!o)d.querySelector(\'#sq-series\').checked=false;this.classList.toggle(\'active-drawer\',o);this.setAttribute(\'aria-expanded\',String(o));if(o&&!d.dataset.loaded)pycmd(\'sequoia:group_page:\'+d.dataset.deck+\':0\');">{svg_icon("layers", 13)} {html.escape(i18n.tr("hero_cta_groups"))}</button>'
        f'      {update_pill}'
        '    </div>'
        f'    <div class="sq-seg">{seg_btns}</div>'
        '  </div>'
        f'  {mode_strip_html}'
        f'  <div id="sq-group-drawer" data-deck="{int(active_picker_did)}" class="{drawer_cls}">'
        '    <div class="sq-gd-head">'
        f'      <div class="sq-gd-decks">{deck_tabs}</div>'
        '      <div class="sq-gd-tools">'
        f'        {today_btn}'
        f'        <button type="button" class="sq-home-action" onclick="pycmd(\'sequoia:free_random:20\')">{svg_icon("shuffle", 12)} {html.escape(i18n.tr("hero_random20"))}</button>'
        f'        <button type="button" class="sq-home-action" onclick="pycmd(\'sequoia:open_free_picker\')">{html.escape(i18n.tr("hero_more_ways"))}</button>'
        '      </div>'
        '    </div>'
        f'    <label class="sq-series-option" hidden><input type="checkbox" id="sq-series"> {html.escape(i18n.tr("series_option"))}</label>'
        f'    <div id="sq-page-content" aria-live="polite">{group_content}</div>' 
        '  </div>'
        '</div>'
    )


_DECK_ROW_RE = re.compile(
    r"(<tr\b[^>]*class=['\"][^'\"]*\bdeck\b[^'\"]*['\"][^>]*>)(.*?)(</tr>)",
    re.I | re.S,
)
_DECK_ID_RE = re.compile(r"\bid=['\"]?(\d+)['\"]?", re.I)
_DECK_LINK_RE = re.compile(
    r"(<a\b[^>]*class=['\"][^'\"]*\bdeck\b[^'\"]*['\"][^>]*>)(.*?)(</a>)",
    re.I | re.S,
)
_DECK_GEARS_RE = re.compile(
    r"<a\b([^>]*onclick=['\"][^'\"]*pycmd\(['\"]opts:\d+['\"]\)[^'\"]*['\"][^>]*)>\s*<img\b[^>]*gears\.svg[^>]*>\s*</a>",
    re.I | re.S,
)
_DECK_COLLAPSE_PLUS_RE = re.compile(r"(<a\b[^>]*class=['\"]?collapse['\"]?[^>]*>)\s*\+\s*(</a>)", re.I)
_DECK_COLLAPSE_MINUS_RE = re.compile(r"(<a\b[^>]*class=['\"]?collapse['\"]?[^>]*>)\s*[−-]\s*(</a>)", re.I)
_COUNT_HEADER_RE = re.compile(r"""(<th\b[^>]*\bclass\s*=\s*['"]?count\b[^>]*>)([^<]*)</th>""", re.I)
_DECK_TH_OPT_RE = re.compile(r"(<th\b[^>]*class=['\"]?optscol['\"]?[^>]*>)(.*?)(</th>)", re.I | re.S)
_TR_ANY_RE = re.compile(r"<tr\b[^>]*>.*?</tr>", re.I | re.S)
_DRAG_ROW_RE = re.compile(r"\btop-level-drag-row\b", re.I)


def _reorder_deck_browser_rows(body_html: str, deck_order: list[int]) -> str:
    """Reorder top-level deck row blocks in Anki's DeckBrowser HTML while preserving subdecks & drag rows."""
    if not body_html or len(deck_order) < 2:
        return body_html
    rank_map = {int(did): idx for idx, did in enumerate(deck_order)}
    rows = list(_TR_ANY_RE.finditer(body_html))
    if len(rows) < 2:
        return body_html

    row_info: list[tuple[int, int, str, int | None]] = []
    for m in rows:
        txt = m.group(0)
        tag_end = txt.find(">")
        open_tag = txt[: tag_end + 1] if tag_end >= 0 else txt
        if _DRAG_ROW_RE.search(open_tag):
            row_info.append((m.start(), m.end(), "drag", None))
            continue
        is_deck = bool(re.search(r"class=['\"][^'\"]*\bdeck\b", open_tag, re.I))
        idm = _DECK_ID_RE.search(open_tag) if is_deck else None
        if idm:
            did_i = int(idm.group(1))
            if did_i in rank_map:
                row_info.append((m.start(), m.end(), "top", did_i))
            else:
                row_info.append((m.start(), m.end(), "sub", did_i))
            continue
        row_info.append((m.start(), m.end(), "other", None))

    top_indices = [i for i, item in enumerate(row_info) if item[2] == "top"]
    if len(top_indices) < 2:
        return body_html

    first_top = top_indices[0]
    drag_precedes = first_top > 0 and row_info[first_top - 1][2] == "drag"

    blocks: list[tuple[int, int, int]] = []
    if drag_precedes:
        for pos, ti in enumerate(top_indices):
            b_start = ti - 1 if (ti > 0 and row_info[ti - 1][2] == "drag") else ti
            nxt_limit = top_indices[pos + 1] if pos + 1 < len(top_indices) else len(row_info)
            b_end = ti + 1
            while b_end < nxt_limit and row_info[b_end][2] == "sub":
                b_end += 1
            blocks.append((b_start, b_end, int(row_info[ti][3] or 0)))
    else:
        for pos, ti in enumerate(top_indices):
            nxt_limit = top_indices[pos + 1] if pos + 1 < len(top_indices) else len(row_info)
            b_end = ti + 1
            while b_end < nxt_limit and row_info[b_end][2] == "sub":
                b_end += 1
            if b_end < nxt_limit and row_info[b_end][2] == "drag":
                b_end += 1
            blocks.append((ti, b_end, int(row_info[ti][3] or 0)))

    for a, b in zip(blocks, blocks[1:]):
        if a[1] != b[0]:
            return body_html

    region_start = row_info[blocks[0][0]][0]
    region_end = row_info[blocks[-1][1] - 1][1]
    block_slices: list[tuple[int, int, str]] = []
    for idx, (bs, be, did_i) in enumerate(blocks):
        char_s = row_info[bs][0]
        char_e = row_info[be - 1][1]
        block_slices.append((rank_map.get(did_i, len(rank_map)), idx, body_html[char_s:char_e]))

    ordered = sorted(block_slices, key=lambda x: (x[0], x[1]))
    if [x[1] for x in ordered] == list(range(len(block_slices))):
        return body_html
    return body_html[:region_start] + "\n".join(x[2] for x in ordered) + body_html[region_end:]


def enhance_deck_browser_html(
    body_html: str,
    temp_names: tuple[str, ...],
    deck_meta: dict[int, dict[str, Any]] | None = None,
    is_empty_col: bool = False,
    deck_order: list[int] | None = None,
) -> str:
    """Pre-transform Anki's DeckBrowser HTML server-side before Chromium renders it (zero FOUC / zero reflow)."""
    if not body_html:
        return body_html
    temp_set = {str(n).strip() for n in temp_names if str(n).strip()}
    meta_map = deck_meta or {}
    import_tip_attr = html.escape(i18n.tr("deck_import_tip"), quote=True)
    ops_tip_attr = html.escape(i18n.tr("deck_ops_tip"), quote=True)
    paused_esc = html.escape(i18n.tr("deck_paused"))

    # 0. Rewrite Anki's native DeckBrowser table header "牌组"/"牌組" -> "词库"/"詞庫"
    vocab_hdr_esc = html.escape(i18n.tr("deck_hdr_vocab_lib"))
    body_html = re.sub(
        r"(<th\b[^>]*>\s*)(?:牌组|牌組)(\s*</th>)",
        rf"\g<1>{vocab_hdr_esc}\g<2>",
        body_html,
        count=1,
        flags=re.I | re.S,
    )

    # Keep native full labels on hover. Only touch the host's three count columns.
    count_headers = list(_COUNT_HEADER_RE.finditer(body_html))
    if len(count_headers) == 3:
        for match, key in zip(reversed(count_headers), ("queue_review", "queue_learning", "queue_new")):
            label = html.escape(i18n.tr(key))
            full = html.escape(html.unescape(match[2].strip()), quote=True)
            replacement = f'{match[1]}<span title="{full}">{label}</span></th>'
            body_html = body_html[:match.start()] + replacement + body_html[match.end():]

    # 1. Inject header '+' import button directly into <th class=optscol>
    if "sq-deck-import-btn" not in body_html:
        plus_btn = (
            f'<button type="button" class="sq-deck-import-btn" title="{import_tip_attr}" '
            'onclick="event.preventDefault();event.stopPropagation();pycmd(\'sequoia:import_apkg\');">'
            '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            'stroke-width="2.2" stroke-linecap="round" aria-hidden="true">'
            '<line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg></button>'
        )
        body_html = _DECK_TH_OPT_RE.sub(
            lambda m: f"{m.group(1)}{m.group(2)}{plus_btn}{m.group(3)}",
            body_html,
            count=1,
        )

    # 2. Replace raw collapse '+' / '−' with '▸' / '▾'
    body_html = _DECK_COLLAPSE_PLUS_RE.sub(r"\1▸\2", body_html)
    body_html = _DECK_COLLAPSE_MINUS_RE.sub(r"\1▾\2", body_html)

    # 3. Replace Anki's external gears.svg with crisp inline 3-dot SVG (eliminates network fetch & icon flash)
    dots_svg = (
        '<svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">'
        '<circle cx="5" cy="12" r="1.8"/><circle cx="12" cy="12" r="1.8"/><circle cx="19" cy="12" r="1.8"/></svg>'
    )
    body_html = _DECK_GEARS_RE.sub(
        lambda m: f'<a class="sq-deck-opts-btn" title="{ops_tip_attr}"{m.group(1)}>{dots_svg}</a>',
        body_html,
    )

    if is_empty_col and "sq-get-decks" not in body_html:
        # Use the same native DeckBrowser command as the bottom bar.
        row = (
            '<tr class="sq-get-decks"><td colspan="9" style="padding:12px;text-align:start">'
            f'<button type="button" class="sq-free-btn" onclick="pycmd(\'shared\')">'
            f'{html.escape(i18n.tr("get_decks"))}</button></td></tr>'
        )
        default_row = re.compile(r"""<tr\b(?=[^>]*\bclass=['"]?deck\b)(?=[^>]*\bid=['"]?1(?:['"\s>]))[^>]*>.*?</tr>""", re.I | re.S)
        body_html, replaced = default_row.subn(lambda _: row, body_html, count=1)
        if replaced and not _DECK_LINK_RE.search(body_html):
            body_html = re.sub(r"""<th\b[^>]*\bclass=['"]?count\b[^>]*>.*?</th>""",
                               "", body_html, count=3, flags=re.I | re.S)
            body_html = body_html.replace('class="sq-get-decks"><td colspan="9"', 'class="sq-get-decks"><td colspan="6"', 1)
        if not replaced:
            body_html = re.sub(r"(<th\b[^>]*\boptscol\b[^>]*>.*?</th>\s*</tr>)",
                               lambda m: m[1]+row, body_html, count=1, flags=re.I | re.S)

    # 4. Hide temp decks and inject lang pills + progress bars directly into each deck row
    def _transform_row(m: re.Match[str]) -> str:
        tr_open, tr_inner, tr_close = m.group(1), m.group(2), m.group(3)
        lm = _DECK_LINK_RE.search(tr_inner)
        if lm:
            plain_name = html.unescape(re.sub(r"<[^>]+>", "", lm.group(2))).strip()
            if plain_name in temp_set:
                if "style=" in tr_open.lower():
                    tr_open_hidden = re.sub(r"style=['\"]([^'\"]*)['\"]", r'style="\1;display:none"', tr_open, count=1, flags=re.I)
                else:
                    tr_open_hidden = tr_open[:-1] + ' style="display:none">'
                return f"{tr_open_hidden}{tr_inner}{tr_close}"

        idm = _DECK_ID_RE.search(tr_open)
        if idm and lm and "sq-deck-meta" not in tr_inner:
            info = meta_map.get(int(idm.group(1)))
            if info:
                extras: list[str] = []
                if info.get("show_lang") and info.get("lang_short"):
                    lc_cls = html.escape(str(info.get("lang") or "en"), quote=True)
                    ls_txt = html.escape(str(info.get("lang_short") or ""))
                    extras.append(f'<span class="sq-lang-pill sq-lang-{lc_cls}">{ls_txt}</span>')
                if info.get("paused"):
                    extras.append(f'<span class="sq-deck-meta sq-deck-paused">{paused_esc}</span>')
                else:
                    total_n = int(info.get("total") or 0)
                    studied_n = int(info.get("studied") or 0)
                    if total_n > 0:
                        pct = max(0, min(100, round(100 * studied_n / total_n)))
                        extras.append(
                            f'<span class="sq-deck-meta"><span class="sq-deck-mini-bar">'
                            f'<span class="sq-deck-mini-fill" style="width:{pct}%;"></span></span>'
                            f'{studied_n}/{total_n}</span>'
                        )
                if extras:
                    extra_html = "".join(extras)
                    tr_inner = tr_inner[: lm.end()] + extra_html + tr_inner[lm.end() :]
        return f"{tr_open}{tr_inner}{tr_close}"

    body_html = _DECK_ROW_RE.sub(_transform_row, body_html)

    # Also hide top-level-drag-row immediately preceding a hidden temp deck row
    if temp_set and "display:none" in body_html:
        body_html = re.sub(
            r"(<tr\b[^>]*class=['\"]?[^'\">\s]*top-level-drag-row[^'\">\s]*['\"]?[^>]*)(>.*?</tr>\s*<tr\b[^>]*style=\"[^\"]*display:none[^\"]*\")",
            r'\1 style="display:none"\2',
            body_html,
            flags=re.I | re.S,
        )

    # 5. Reorder top-level deck blocks according to canonical target-language / user-selected order
    if deck_order and len(deck_order) >= 2:
        body_html = _reorder_deck_browser_rows(body_html, deck_order)
    return body_html


def render_deck_enhancements_script(
    temp_names: tuple[str, ...],
    deck_meta: dict[int, dict[str, Any]] | None = None,
    is_empty_col: bool = False,
) -> str:
    """Hide temp decks, normalize collapse symbols, and append subtle per-deck progress cues."""
    names_json = json.dumps(list(temp_names), ensure_ascii=False).replace("</", "<\\/")
    meta_json = json.dumps({str(k): v for k, v in (deck_meta or {}).items()}, ensure_ascii=False).replace("</", "<\\/")
    hide_studied_js = (
        'var st=document.getElementById("studiedToday");if(st)st.style.display="none";'
        if is_empty_col
        else ""
    )
    import_tip_js = json.dumps(i18n.tr("deck_import_tip"), ensure_ascii=False).replace("</", "<\\/")
    ops_tip_js = json.dumps(i18n.tr("deck_ops_tip"), ensure_ascii=False).replace("</", "<\\/")
    paused_js = json.dumps(i18n.tr("deck_paused"), ensure_ascii=False).replace("</", "<\\/")
    queue_js = json.dumps([i18n.tr(k) for k in ("queue_new","queue_learning","queue_review")]).replace("</", "<\\/")
    vocab_hdr_js = json.dumps(i18n.tr("deck_hdr_vocab_lib"), ensure_ascii=False).replace("</", "<\\/")
    rtl_js = 'document.documentElement.setAttribute("dir","rtl");' if i18n.is_rtl() else 'document.documentElement.removeAttribute("dir");'
    return (
        '<script>(function(){'
        f'{rtl_js}'
        f'var t=new Set({names_json});'
        f'var m={meta_json};'
        f'{hide_studied_js}'
        'var fTh=document.querySelector("table tr:first-child th:first-child");'
        f'if(fTh){{var fTx=(fTh.textContent||"").trim();if(fTx==="牌组"||fTx==="牌組")fTh.textContent={vocab_hdr_js};}}'
        'var cols=document.querySelectorAll("center > table:first-of-type tr:first-child th.count");'
        f'var labels={queue_js};'
        'if(cols.length===3)cols.forEach(function(c,i){if(!c.childElementCount){c.title=c.textContent.trim();c.textContent=labels[i];}});'
        'var hOpt=document.querySelector("th.optscol")||document.querySelector("table tr:first-child th:last-child");'
        'if(hOpt&&!hOpt.querySelector(".sq-deck-import-btn")){'
        'var ib=document.createElement("button");'
        f'ib.type="button";ib.className="sq-deck-import-btn";ib.title={import_tip_js};'
        'ib.innerHTML=\'<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>\';'
        'ib.onclick=function(ev){ev.preventDefault();ev.stopPropagation();pycmd("sequoia:import_apkg");};'
        'hOpt.appendChild(ib);'
        '}'
        'document.querySelectorAll("tr.deck").forEach(function(tr){'
        'if(tr.style.display==="none")return;'
        'var a=tr.querySelector("a.deck");'
        'if(a&&t.has(a.textContent.trim())){'
        'var prev=tr.previousElementSibling;'
        'if(prev&&prev.classList.contains("top-level-drag-row"))prev.style.display="none";'
        'tr.style.display="none";return;'
        '}'
        'var oa=tr.querySelector("td.opts a, td.optscol a");'
        'var hasMeta=!!tr.querySelector(".sq-deck-meta");'
        'if(oa&&oa.classList.contains("sq-deck-opts-btn")&&hasMeta)return;'
        'var col=tr.querySelector("a.collapse");'
        'if(col){var ct=col.textContent.trim();if(ct==="+")col.textContent="▸";else if(ct==="-"||ct==="−")col.textContent="▾";}'
        'if(oa&&!oa.classList.contains("sq-deck-opts-btn")){'
        'oa.classList.add("sq-deck-opts-btn");'
        f'oa.title={ops_tip_js};'
        'oa.innerHTML=\'<svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><circle cx="5" cy="12" r="1.8"/><circle cx="12" cy="12" r="1.8"/><circle cx="19" cy="12" r="1.8"/></svg>\';'
        '}'
        'var did=tr.id?String(tr.id):"";'
        'var info=did&&m[did];'
        'if(info&&a&&!tr.querySelector(".sq-deck-meta")){'
        'if(info.show_lang&&info.lang_short&&!tr.querySelector(".sq-lang-pill")){'
        'var lp=document.createElement("span");'
        'lp.className="sq-lang-pill sq-lang-"+(info.lang||"en");'
        'lp.textContent=info.lang_short;'
        'a.parentNode.appendChild(lp);'
        '}'
        'var sp=document.createElement("span");'
        f'if(info.paused){{sp.className="sq-deck-meta sq-deck-paused";sp.textContent={paused_js};a.parentNode.appendChild(sp);}}'
        'else if(info.total>0){'
        'var pct=Math.max(0,Math.min(100,Math.round(100*info.studied/info.total)));'
        'sp.className="sq-deck-meta";'
        'sp.innerHTML=\'<span class="sq-deck-mini-bar"><span class="sq-deck-mini-fill" style="width:\'+pct+\'%;"></span></span>\'+info.studied+"/"+info.total;'
        'a.parentNode.appendChild(sp);'
        '}'
        '}'
        '});'
        '})();</script>'
    )


def render_hide_temp_decks_script(temp_names: tuple[str, ...]) -> str:
    """Backwards-compatible wrapper for hiding internal temporary filtered deck rows."""
    return render_deck_enhancements_script(temp_names, None)


def render_overview_actions(is_filtered: bool = False) -> str:
    """Render clean Overview secondary actions (compact bar for filtered, folded drawer for regular)."""
    rtl_attr = ' dir="rtl"' if i18n.is_rtl() else ""
    if is_filtered:
        return (
            f'<div class="sq-ov-actions"{rtl_attr}>'
            f'  <button type="button" class="sq-ov-btn sq-fin-btn primary" onclick="pycmd(\'sequoia:cleanup_and_home\')">{svg_icon("home", 13)} {html.escape(i18n.tr("ov_act_finish"))}</button>'
            f'  <button type="button" class="sq-ov-btn" onclick="pycmd(\'sequoia:open_free_picker\')">{svg_icon("layers", 13)} {html.escape(i18n.tr("ov_act_next_grp"))}</button>'
            '</div>'
        )
    return (
        f'<details class="sq-ov-fold"{rtl_attr}>'
        f'  <summary>{html.escape(i18n.tr("ov_act_more"))} <span class="sq-chev">▾</span></summary>'
        '  <div class="sq-ov-fold-body">'
        f'    <button type="button" class="sq-ov-btn" onclick="pycmd(\'sequoia:open_free_picker\')">{svg_icon("layers", 13)} {html.escape(i18n.tr("ov_act_groups"))}</button>'
        f'    <button type="button" class="sq-ov-btn" onclick="pycmd(\'sequoia:review_ahead_current:7:20\')">{svg_icon("fast_forward", 13)} {html.escape(i18n.tr("ov_act_ahead"))}</button>'
        f'    <button type="button" class="sq-ov-btn" onclick="pycmd(\'sequoia:extend_current:10\')">{svg_icon("plus", 13)} {html.escape(i18n.tr("ov_act_plus10"))}</button>'
        f'    <button type="button" class="sq-ov-btn" onclick="pycmd(\'sequoia:free_current:20\')">{svg_icon("shuffle", 13)} {html.escape(i18n.tr("ov_act_rand20"))}</button>'
        '  </div>'
        '</details>'
    )


def render_finished_overview(
    deck_name: str,
    is_filtered: bool,
    studied: int = 0,
    total: int = 0,
    unstudied: int = 0,
    ahead_count: int = 0,
    ahead_days: int = 7,
    today_reviews: int = 0,
    streak: int = 0,
    spell_total: int = 0,
    spell_acc: int | None = None,
    quick_words: dict[str, Any] | None = None,
    round_summary: str = "",
    retry_count: int = 0,
    next_deck=None,
    series=None,
    local_only=False,
    retry_groups=None,
    retry_deck=0,
    short_count=0,
) -> str:
    """Replace Anki 26.11's bare SvelteKit congrats page with a calm progress & quick-browse word card."""
    rtl_attr = ' dir="rtl"' if i18n.is_rtl() else ""
    safe_name = html.escape(deck_name or "")
    retry = (f'<button type="button" class="sq-fin-btn" onclick="pycmd(\'sequoia:retry_round\')">'
             f'{html.escape(i18n.tr("round_retry"))} · {int(retry_count)}</button>') if retry_count else ""
    summary = f'<div class="sq-fin-sub">{html.escape(round_summary)}</div>' if round_summary else ""

    drills = ""
    if short_count and retry_deck and not is_filtered:
        caption = html.escape(i18n.tr("quick_review", n=int(short_count)))
        drills += (f'<button type="button" class="sq-fin-btn" '
                   f'onclick="pycmd(\'sequoia:short_review:{int(retry_deck)}\')">{caption}</button>')
    for key, count in sorted((retry_groups or {}).items(), key=lambda pair: -pair[1]):
        if key in ("listen", "confuse", "drop", "add", "swap", "sub") and count:
            label = html.escape(i18n.tr(f"err_{key}"))
            drills += (f'<button type="button" class="sq-fin-btn" '
                       f'onclick="pycmd(\'sequoia:retry_round:{int(retry_deck)}:{key}\')">{label} · {int(count)}</button>')

    if drills:
        drills = f'<div class="sq-drill-actions">{drills}</div>'
    if is_filtered:
        following = ""
        if series:
            did, anchor, count = series
            label = html.escape(i18n.tr("series_next", n=count))
            following = (f'<button type="button" class="sq-fin-btn primary" '
                         f'onclick="pycmd(\'sequoia:series_next:{int(did)}:{int(anchor)}\')">{label}</button>')
        home_style = "" if following else "primary"
        wreath_html = render_holiday_wreath_html()
        greet_html = (
            f'<span class="sq-holiday-greet">· {html.escape(i18n.tr("holiday_xmas_greet"))}</span>'
            if is_holiday_theme_enabled()
            else ""
        )
        return (
            f'<div class="sq-fin-card" id="sq-finished-card"{rtl_attr}>'
            f'{wreath_html}'
            f'  <div class="sq-fin-badge">{svg_icon("check", 13)} {html.escape(i18n.tr("health_round"))}</div>'
            f'  <h2 class="sq-fin-title">{safe_name}</h2>{summary}'
            f'  <div class="sq-fin-sub">{html.escape(i18n.tr("fin_sub",r=int(today_reviews),d=int(streak)))}{greet_html}</div>'
            '  <div class="sq-fin-cta">'
            f'{following}'
            f'    <button type="button" class="sq-fin-btn {home_style}" onclick="pycmd(\'sequoia:cleanup_and_home\')">{svg_icon("home", 13)} {html.escape(i18n.tr("nav_back_home"))}</button>'
            f'    {retry}</div>'
            '  <details class="sq-ov-fold">'
            f'    <summary>{html.escape(i18n.tr("fin_more"))} <span class="sq-chev">▾</span></summary>'
            f'    <div class="sq-ov-fold-body">{drills}'
            f'    <button type="button" class="sq-fin-btn" onclick="pycmd(\'sequoia:open_free_picker\')">{svg_icon("layers", 13)} {html.escape(i18n.tr("hero_cta_groups"))}</button>'
            f'    <button type="button" class="sq-fin-btn" onclick="pycmd(\'sequoia:free_random:20\')">{svg_icon("shuffle", 13)} {html.escape(i18n.tr("hero_random20"))}</button>'
            '  </div></details>'
            '</div>'
        )

    if total > 0:
        pct = round(100.0 * studied / total, 1)
        prog_html = (
            '<div class="sq-fin-prog">'
            '  <div class="sq-fin-prog-head">'
            f'    <span>{html.escape(i18n.tr("fin_prog_lbl"))}{i18n.tr("fin_prog_val", s=int(studied), t=int(total), p=pct)}</span>'
            f'    <span>{i18n.tr("fin_unlearned", u=int(unstudied))}</span>'
            '  </div>'
            '  <div class="sq-fin-bar">'
            f'    <div class="sq-fin-bar-fill" style="width:{min(100.0, max(0.0, pct))}%;"></div>'
            '  </div>'
            '</div>'
        )
    else:
        prog_html = (
            '<div class="sq-fin-pills">'
            f'  <span class="sq-fin-pill">{svg_icon("book", 13)} {i18n.tr("fin_today_cnt", r=int(today_reviews))}</span>'
            f'  <span class="sq-fin-pill">{svg_icon("flame", 13)} {i18n.tr("fin_streak", d=int(streak))}</span>'
            '</div>'
        )

    continuation = ""
    home_style = "primary"
    if next_deck:
        current, target, name, count = next_deck
        home_style = ""
        label = html.escape(f'{i18n.tr("health_next")} · {name} ({count})')
        continuation = (
            f'<button type="button" class="sq-fin-btn primary" style="max-width:100%;overflow:hidden;text-overflow:ellipsis" '
            f'title="{label}" onclick="pycmd(\'sequoia:continue_daily:{int(current)}:{int(target)}\')">{label}</button>'
        )
    rebrush_tip = html.escape(i18n.tr("fin_rebrush_tip"), quote=True)
    rebrush_btn = (
        f'<button type="button" class="sq-fin-btn accent" title="{rebrush_tip}" '
        f'onclick="pycmd(\'sequoia:rebrush_current\')">{svg_icon("rotate_ccw", 13)} {html.escape(i18n.tr("fin_rebrush"))}</button>'
        if total > 0
        else ""
    )
    extra_new_btn = (
        f'<button type="button" class="sq-fin-btn" onclick="pycmd(\'sequoia:extend_current:10\')">{svg_icon("plus", 13)} {html.escape(i18n.tr("fin_plus10"))}</button>'
        if unstudied > 0
        else ""
    )
    ahead_btn = (
        f'<button type="button" class="sq-fin-btn" onclick="pycmd(\'sequoia:review_ahead_current:{int(ahead_days)}:20\')">{svg_icon("fast_forward", 13)} {html.escape(i18n.tr("fin_ahead", n=int(ahead_count)))}</button>'
        if ahead_count > 0
        else ""
    )
    extra_20_btn = (
        f'<button type="button" class="sq-ov-btn" onclick="pycmd(\'sequoia:extend_current:20\')">{svg_icon("plus", 13)} {html.escape(i18n.tr("fin_plus20"))}</button>'
        if unstudied > 0
        else ""
    )

    words_panel_html = ""
    if isinstance(quick_words, dict):
        w_today = list(quick_words.get("today") or [])
        w_tom = list(quick_words.get("tomorrow") or [])
        w_all = list(quick_words.get("all") or [])
        c_today = int(quick_words.get("today_count", len(w_today)))
        c_tom = int(quick_words.get("tomorrow_count", len(w_tom)))
        c_all = int(quick_words.get("all_count", len(w_all)))
        default_tab = "today" if w_today else ("tomorrow" if w_tom else "all")
        payload_json = json.dumps(
            {
                "today": w_today,
                "tomorrow": w_tom,
                "all": w_all,
                "defaultTab": default_tab,
                "empty": {
                    "today": i18n.tr("fin_words_empty_today"),
                    "tomorrow": i18n.tr("fin_words_empty_tomorrow"),
                    "all": i18n.tr("fin_words_empty_all"),
                    "search": i18n.tr("filter_no_results"),
                },
                "states": {
                    "new": i18n.tr("fin_state_new"),
                    "learn": i18n.tr("fin_state_learn"),
                    "mature": i18n.tr("fin_state_mature"),
                    "lapse": i18n.tr("fin_state_lapse"),
                },
                "moreFmt": i18n.tr("fin_words_more", n="{n}"),
            },
            ensure_ascii=False,
        ).replace("</", "<\\/")
        spk_svg = svg_icon("volume", 13).replace("'", "\\'")
        search_ph = html.escape(i18n.tr("fin_words_search_ph"), quote=True)
        words_panel_html = (
            f'<div class="sq-fin-words-card" id="sq-fin-words-card"{rtl_attr}>'
            '  <div class="sq-fw-head">'
            '    <div class="sq-fw-tabs" role="tablist">'
            f'      <button type="button" class="sq-fw-tab{" active" if default_tab == "today" else ""}" data-fw-tab="today">{html.escape(i18n.tr("fin_tab_today"))} <span class="sq-fw-tab-cnt">{c_today}</span></button>'
            f'      <button type="button" class="sq-fw-tab{" active" if default_tab == "tomorrow" else ""}" data-fw-tab="tomorrow">{html.escape(i18n.tr("fin_tab_tomorrow"))} <span class="sq-fw-tab-cnt">{c_tom}</span></button>'
            f'      <button type="button" class="sq-fw-tab{" active" if default_tab == "all" else ""}" data-fw-tab="all">{html.escape(i18n.tr("fin_tab_all"))} <span class="sq-fw-tab-cnt">{c_all}</span></button>'
            '    </div>'
            f'    <input type="search" id="sq-fw-search" class="sq-fw-search" aria-label="{search_ph}" placeholder="{search_ph}" autocomplete="off">'
            '  </div>'
            '  <div id="sq-fw-list" class="sq-fw-list"></div>'
            '  <div class="sq-fw-foot">'
            f'    <span>{html.escape(i18n.tr("fin_words_tip"))}</span>'
            '    <button type="button" id="sq-fw-more" class="sq-fw-more" style="display:none;"></button>'
            '  </div>'
            '</div>'
            '<script>(function(){'
            f'var D={payload_json};'
            f'var SPK=\'{spk_svg}\';'
            'var tab=D.defaultTab||"all";var limit=40;var q="";'
            'var listEl=document.getElementById("sq-fw-list");'
            'var moreBtn=document.getElementById("sq-fw-more");'
            'var searchEl=document.getElementById("sq-fw-search");'
            'if(!listEl)return;'
            'function esc(s){return String(s||"").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");}'
            'function render(){'
            '  var arr=D[tab]||[];'
            '  if(q){var ql=q.toLowerCase();arr=arr.filter(function(x){return (x.word||"").toLowerCase().indexOf(ql)>=0||(x.gloss||"").toLowerCase().indexOf(ql)>=0||(x.phon||"").toLowerCase().indexOf(ql)>=0;});}'
            '  if(!arr.length){'
            '    listEl.innerHTML=\'<div class="sq-fw-empty">\'+esc((q?D.empty.search:D.empty[tab])||"")+\'</div>\';'
            '    if(moreBtn)moreBtn.style.display="none";return;'
            '  }'
            '  var slice=arr.slice(0,limit);'
            '  var out=[];'
            '  for(var i=0;i<slice.length;i++){'
            '    var it=slice[i];var st=it.state||"new";var stTxt=(D.states&&D.states[st])||st;'
            '    var phonHtml=it.phon?\'<span class="sq-fw-phon">\'+esc(it.phon)+\'</span>\':"";'
            '    var glossHtml=it.gloss?\'<span class="sq-fw-gloss" dir="auto">\'+esc(it.gloss)+\'</span>\':"";'
            '    out.push(\'<div class="sq-fw-row" data-cid="\'+it.cid+\'">\''
            '      +\'<div class="sq-fw-main" role="button" tabindex="0"><span class="sq-fw-word" dir="auto">\'+esc(it.word)+\'</span>\'+phonHtml+glossHtml+\'</div>\''
            '      +\'<span class="sq-fw-badge st-\'+esc(st)+\'">\'+esc(stTxt)+\'</span>\''
            '      +\'<button type="button" class="sq-fw-spk" aria-label="\'+esc(it.word)+\'" data-lang="\'+esc(it.lang||"en")+\'" data-word="\'+esc(it.word)+\'">\'+SPK+\'</button>\''
            '      +\'</div>\');'
            '  }'
            '  listEl.innerHTML=out.join("");'
            '  if(moreBtn){'
            '    var rem=arr.length-slice.length;'
            '    if(rem>0){moreBtn.textContent=(D.moreFmt||"+{n}").replace("{n}",String(rem));moreBtn.style.display="";}'
            '    else{moreBtn.style.display="none";}'
            '  }'
            '}'
            'listEl.addEventListener("keydown",function(ev){'
            '  if(!ev.repeat && ev.target.matches(".sq-fw-main") && (ev.key==="Enter"||ev.key===" ")){'
            '    ev.preventDefault();ev.stopPropagation();ev.target.click();}'
            '});'
            'listEl.addEventListener("click",function(ev){'
            '  var spk=ev.target.closest(".sq-fw-spk");'
            '  if(spk){ev.stopPropagation();var lg=spk.getAttribute("data-lang")||"en";var wd=spk.getAttribute("data-word")||"";'
            '    if(wd&&typeof pycmd==="function")pycmd("sequoia:speak_word:"+lg+":"+encodeURIComponent(wd));return;}'
            '  var row=ev.target.closest(".sq-fw-row");'
            '  if(row){var cid=row.getAttribute("data-cid");if(cid&&typeof pycmd==="function")pycmd("sequoia:word_detail:"+cid);}'
            '});'
            'document.querySelectorAll("[data-fw-tab]").forEach(function(btn){'
            '  btn.addEventListener("click",function(){'
            '    tab=btn.getAttribute("data-fw-tab")||"all";limit=40;listEl.scrollTop=0;'
            '    document.querySelectorAll("[data-fw-tab]").forEach(function(b){b.classList.toggle("active",b===btn);});'
            '    render();'
            '  });'
            '});'
            'if(searchEl){searchEl.addEventListener("input",function(){q=searchEl.value.trim();limit=40;listEl.scrollTop=0;render();});}'
            'if(moreBtn){moreBtn.addEventListener("click",function(){limit+=50;render();});}'
            'render();'
            '})();</script>'
        )

    day_summary = (f'<div class="sq-fin-sub">{html.escape(i18n.tr("fin_sub", r=int(today_reviews), d=int(streak)))}'
                   + (f'<span class="sq-holiday-greet">· {html.escape(i18n.tr("holiday_xmas_greet"))}</span>' if is_holiday_theme_enabled() else "")
                   + '</div>'
                   if total > 0 else "")
    wreath_html = render_holiday_wreath_html()
    return (
        f'<div class="sq-fin-card" id="sq-finished-card"{rtl_attr}>'
        f'{wreath_html}'
        f'  <div class="sq-fin-badge">{svg_icon("sparkles", 13)} {html.escape(i18n.tr("health_round" if next_deck or local_only else "fin_badge"))}</div>'
        f'  <h2 class="sq-fin-title">{safe_name}</h2>{summary}'
        f'  {day_summary}{prog_html}'
        '  <div class="sq-fin-cta">'
        f'{continuation}'
        f'    <button type="button" class="sq-fin-btn {home_style}" onclick="pycmd(\'sequoia:go_home\')">{svg_icon("home", 13)} {html.escape(i18n.tr("fin_home"))}</button>'
        f'    {retry}'
        '  </div>'
        '  <details class="sq-ov-fold">'
        f'    <summary>{html.escape(i18n.tr("fin_more"))} <span class="sq-chev">▾</span></summary>'
        f'    <div class="sq-ov-fold-body">{drills}'
        f'      <button type="button" class="sq-ov-btn" onclick="pycmd(\'sequoia:free_current:20\')">{svg_icon("shuffle", 13)} {html.escape(i18n.tr("fin_rand20_deck"))}</button>'
        f'    <button type="button" class="sq-fin-btn" onclick="pycmd(\'sequoia:open_free_picker\')">{svg_icon("layers", 13)} {html.escape(i18n.tr("ov_act_groups"))}</button>'
        f'      {extra_new_btn}{extra_20_btn}{ahead_btn}{rebrush_btn}'
        f'      <button type="button" class="sq-ov-btn" onclick="pycmd(\'sequoia:deck_plan\')">{svg_icon("calendar", 13)} {html.escape(i18n.tr("fin_plan"))}</button>'
        '    </div>'
        '  </details>'
        '</div>'
        f'{words_panel_html}'
    )
