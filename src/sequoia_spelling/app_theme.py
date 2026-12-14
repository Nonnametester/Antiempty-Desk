"""Unified Light/Dark web & Qt dialog UI theme for Anki 26.11."""

from __future__ import annotations

import html
import json
import os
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
  --canvas: #1c1d1f;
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
  margin-left: 4px !important;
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
  --sq-bg: #f3f5f9;
  --sq-card: #ffffff;
  --sq-border: #dbe3ee;
  --sq-text: #1e293b;
  --sq-muted: #64748b;
  --sq-accent: #2563eb;
  --sq-accent-soft: rgba(37, 99, 235, 0.08);
}
:root.night-mode,
.nightMode {
  --canvas: #1c1d1f;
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
  --canvas: #1c1d1f;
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
  border-left: 3px solid var(--sq-mode-c, var(--sq-accent));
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
  padding-left: 12px !important;
  padding-right: 10px !important;
  vertical-align: middle !important;
}
th.count, td.count, tr.deck td[align="end"] {
  width: 64px !important;
  min-width: 60px !important;
  max-width: 68px !important;
  text-align: right !important;
  white-space: nowrap !important;
  padding-left: 4px !important;
  padding-right: 12px !important;
  vertical-align: middle !important;
  font-variant-numeric: tabular-nums !important;
  font-feature-settings: "tnum" 1 !important;
}
tr.deck td[align="end"] {
  font-size: 13.5px !important;
}
th.optscol, td.opts, td.optscol {
  width: 48px !important;
  min-width: 48px !important;
  max-width: 48px !important;
  text-align: center !important;
  padding-left: 8px !important;
  padding-right: 12px !important;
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
  border-left: none !important;
  border-right: none !important;
}
tr.deck td:first-child {
  border-radius: 10px 0 0 10px !important;
}
tr.deck td:last-child {
  border-radius: 0 10px 10px 0 !important;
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
  margin-right: 2px;
}
a.collapse:hover {
  color: var(--sq-accent) !important;
}
.sq-deck-meta {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin-left: 8px;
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
  margin-left: 7px;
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
  transition: width 0.25s ease;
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
  margin-left: 2px;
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
  border-left: 3px solid var(--sq-accent);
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
.sq-group-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 7px;
  max-height: 214px;
  overflow-y: auto;
  padding: 2px 2px 4px;
}
.sq-group-tile,
.fancy button.sq-group-tile {
  appearance: none !important;
  -webkit-appearance: none !important;
  display: flex !important;
  flex-direction: column;
  gap: 4px;
  text-align: left !important;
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
  th.count, td.count {
    width: 46px !important;
    min-width: 42px !important;
    max-width: 48px !important;
    font-size: 12.5px;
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
  th.count, td.count {
    width: 38px !important;
    min-width: 36px !important;
    padding-right: 3px !important;
    font-size: 11.5px;
  }
  th.decktd, td.decktd {
    padding-left: 6px !important;
    padding-right: 4px !important;
  }
}
</style>
"""

OVERVIEW_CSS = """
<style id="sequoia-overview-css">
:root {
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
  --canvas: #1c1d1f;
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
  width: min(560px, calc(100vw - 32px));
  margin: 26px auto 0;
  padding: 26px 24px 20px;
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
  text-align: left;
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
  margin-top: 16px;
  box-shadow: none;
}
@media (max-width: 600px) {
  center > table, .container {
    padding: 18px 16px !important;
    margin-top: 14px !important;
  }
  .sq-fin-card {
    padding: 20px 16px 16px;
    margin-top: 16px;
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
:root.night-mode {
  --canvas: #1c1d1f;
}
html, body {
  margin: 0 !important;
  padding: 0 !important;
  background: #f3f5f9 !important;
}
#outer {
  background: #f3f5f9 !important;
  border-top: 1px solid #e2e8f0 !important;
  padding: 4px 0;
  font-family: "Segoe UI Variable", "Segoe UI", "Microsoft YaHei UI", -apple-system, sans-serif !important;
}
:root.night-mode,
:root.night-mode body,
:root.night-mode #outer,
.nightMode,
.nightMode #outer {
  background: #1c1d1f !important;
  border-top-color: #3a3d44 !important;
}
#innertable button {
  border-radius: 10px !important;
  padding: 6px 14px !important;
  font-size: 13px !important;
  font-weight: 600 !important;
  border: 1px solid #cbd5e1 !important;
  background: #ffffff !important;
  color: #1e293b !important;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04) !important;
  transition: border-color 0.14s ease, color 0.14s ease, background-color 0.14s ease, opacity 0.14s ease !important;
  cursor: pointer;
}
#innertable button:hover {
  border-color: #3b82f6 !important;
}
:root.night-mode #innertable button,
.nightMode #innertable button {
  background: #25272a !important;
  border-color: #3a3d44 !important;
  color: #eceef1 !important;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.22) !important;
}
:root.night-mode #innertable button:hover,
.nightMode #innertable button:hover {
  border-color: #f0a33b !important;
  background: #2e3035 !important;
}
#ansbut {
  background: linear-gradient(135deg, #2563eb 0%, #3b82f6 100%) !important;
  border-color: #2563eb !important;
  color: #ffffff !important;
  padding: 8px 30px !important;
  font-size: 14px !important;
  font-weight: 700 !important;
  box-shadow: 0 3px 10px rgba(37, 99, 235, 0.25) !important;
}
#ansbut:hover {
  box-shadow: 0 4px 14px rgba(37, 99, 235, 0.34) !important;
}
:root.night-mode #ansbut,
.nightMode #ansbut {
  background: linear-gradient(135deg, #c97e2c 0%, #b36b2d 100%) !important;
  border-color: #b87328 !important;
  color: #ffffff !important;
  box-shadow: 0 3px 10px rgba(201, 126, 44, 0.25) !important;
}
:root.night-mode #ansbut:hover,
.nightMode #ansbut:hover {
  background: linear-gradient(135deg, #d68a38 0%, #c17737 100%) !important;
  border-color: #d68a38 !important;
  box-shadow: 0 4px 14px rgba(201, 126, 44, 0.32) !important;
}
/* Modern 2-key visual focus: 重来 (1) & 良好 (Space) prominent; 困难 (2) & 简单 (4) quiet pills */
#innertable button[data-ease="1"],
#innertable button[onclick*="ease1"] {
  border-color: #fca5a5 !important;
  background: #fef2f2 !important;
  color: #dc2626 !important;
  padding: 7px 18px !important;
  font-weight: 700 !important;
}
#innertable button[data-ease="1"]:hover,
#innertable button[onclick*="ease1"]:hover {
  border-color: #ef4444 !important;
  background: #fee2e2 !important;
}
:root.night-mode #innertable button[data-ease="1"],
:root.night-mode #innertable button[onclick*="ease1"],
.nightMode #innertable button[data-ease="1"],
.nightMode #innertable button[onclick*="ease1"] {
  border-color: #8b3a3a !important;
  background: #362023 !important;
  color: #f29a94 !important;
}
:root.night-mode #innertable button[data-ease="1"]:hover,
:root.night-mode #innertable button[onclick*="ease1"]:hover,
.nightMode #innertable button[data-ease="1"]:hover,
.nightMode #innertable button[onclick*="ease1"]:hover {
  border-color: #c25c56 !important;
  background: #48272b !important;
  color: #fecaca !important;
}
#defease,
#innertable button[data-ease="3"],
#innertable button[onclick*="ease3"] {
  background: linear-gradient(135deg, #2563eb 0%, #3b82f6 100%) !important;
  border-color: #2563eb !important;
  color: #ffffff !important;
  padding: 7px 26px !important;
  font-weight: 700 !important;
  box-shadow: 0 3px 10px rgba(37, 99, 235, 0.24) !important;
}
#defease:hover,
#innertable button[data-ease="3"]:hover,
#innertable button[onclick*="ease3"]:hover {
  background: linear-gradient(135deg, #1d4ed8 0%, #2563eb 100%) !important;
  border-color: #1d4ed8 !important;
  color: #ffffff !important;
}
:root.night-mode #defease,
:root.night-mode #innertable button[data-ease="3"],
:root.night-mode #innertable button[onclick*="ease3"],
.nightMode #defease,
.nightMode #innertable button[data-ease="3"],
.nightMode #innertable button[onclick*="ease3"] {
  background: linear-gradient(135deg, #c97e2c 0%, #b36b2d 100%) !important;
  border-color: #b87328 !important;
  color: #ffffff !important;
  box-shadow: 0 3px 10px rgba(201, 126, 44, 0.24) !important;
}
:root.night-mode #defease:hover,
:root.night-mode #innertable button[data-ease="3"]:hover,
:root.night-mode #innertable button[onclick*="ease3"]:hover,
.nightMode #defease:hover,
.nightMode #innertable button[data-ease="3"]:hover,
.nightMode #innertable button[onclick*="ease3"]:hover {
  background: linear-gradient(135deg, #d68a38 0%, #c17737 100%) !important;
  border-color: #d68a38 !important;
  color: #ffffff !important;
}
#innertable button[data-ease="2"],
#innertable button[onclick*="ease2"],
#innertable button[data-ease="4"],
#innertable button[onclick*="ease4"] {
  padding: 5px 11px !important;
  font-size: 12px !important;
  font-weight: 500 !important;
  opacity: 0.78;
}
#innertable button[data-ease="2"]:hover,
#innertable button[onclick*="ease2"]:hover {
  opacity: 1;
  border-color: #f59e0b !important;
  color: #d97706 !important;
  background: #fffbeb !important;
}
#innertable button[data-ease="4"]:hover,
#innertable button[onclick*="ease4"]:hover {
  opacity: 1;
  border-color: #10b981 !important;
  color: #059669 !important;
  background: #ecfdf5 !important;
}
:root.night-mode #innertable button[data-ease="2"]:hover,
:root.night-mode #innertable button[onclick*="ease2"]:hover,
.nightMode #innertable button[data-ease="2"]:hover,
.nightMode #innertable button[onclick*="ease2"]:hover {
  opacity: 1;
  border-color: #b87328 !important;
  background: #362819 !important;
  color: #f4c27f !important;
}
:root.night-mode #innertable button[data-ease="4"]:hover,
:root.night-mode #innertable button[onclick*="ease4"]:hover,
.nightMode #innertable button[data-ease="4"]:hover,
.nightMode #innertable button[onclick*="ease4"]:hover {
  opacity: 1;
  border-color: #528268 !important;
  background: #1f3329 !important;
  color: #8ec2a5 !important;
}
@media (max-width: 580px) {
  #innertable button {
    padding: 6px 10px !important;
    font-size: 12px !important;
  }
  #innertable button[data-ease="1"],
  #innertable button[onclick*="ease1"] {
    padding: 6px 13px !important;
  }
  #defease,
  #innertable button[data-ease="3"],
  #innertable button[onclick*="ease3"] {
    padding: 6px 18px !important;
    font-size: 13px !important;
  }
  #innertable button[data-ease="2"],
  #innertable button[onclick*="ease2"],
  #innertable button[data-ease="4"],
  #innertable button[onclick*="ease4"] {
    padding: 5px 8px !important;
    font-size: 11.5px !important;
  }
  #ansbut {
    padding: 7px 22px !important;
  }
}
</style>
"""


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
        f"QMainWindow, QWidget#centralwidget, QFrame {{ background-color: {bg}; border: none; }}"
        f"QFrame[frameShape=\"4\"], QFrame[frameShape=\"5\"] {{ color: {bg}; background-color: {bg}; max-height: 0px; border: none; }}"
    )
    return menubar_qss, central_qss


def _apply_win32_dark_titlebar(widget: Any, night: bool) -> None:
    import os

    if os.name != "nt" or widget is None:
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

        # Force non-client frame repaint immediately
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
    """Re-apply Win32 dark titlebar after Qt6 native window polish/show."""
    if widget is None:
        return
    try:
        from aqt.qt import QTimer

        QTimer.singleShot(150, lambda w=widget: _apply_win32_dark_titlebar(w, is_night_mode()))
    except Exception:
        pass


def apply_main_window_theme(mw_obj: Any, hide_menubar: bool = True) -> None:
    """Style Anki's native QMenuBar, centralwidget, titlebar, and WebEngine backgrounds seamlessly."""
    if mw_obj is None or getattr(mw_obj, "form", None) is None:
        return
    night = is_night_mode()
    _apply_win32_dark_titlebar(mw_obj, night)
    _schedule_titlebar_reapply(mw_obj)
    menubar_qss, central_qss = get_main_window_qss(night)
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
    if hasattr(mw_obj, "setStyleSheet"):
        try:
            mw_obj.setStyleSheet(central_qss)
        except Exception:
            pass

    bg_hex = "#1c1d1f" if night else "#f3f5f9"
    try:
        from aqt.qt import QColor

        qbg = QColor(bg_hex)
        tb_web = getattr(getattr(mw_obj, "toolbar", None), "web", None)
        for view in (
            getattr(mw_obj, "web", None),
            getattr(mw_obj, "bottomWeb", None),
            tb_web,
        ):
            if view is None:
                continue
            if hasattr(view, "setStyleSheet"):
                view.setStyleSheet(f"background-color: {bg_hex}; border: none;")
            if hasattr(view, "page"):
                page = view.page()
                if page is not None and hasattr(page, "setBackgroundColor"):
                    page.setBackgroundColor(qbg)
    except Exception:
        pass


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


def get_qt_dialog_qss(night_mode: bool = False) -> str:
    """Return cohesive Light/Dark PyQt6 QSS matching the web card design system."""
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
            "accent_hover": "#f6b756",
            "accent_soft": "rgba(240, 163, 59, 0.15)",
            "primary_bg": "#c97e2c",
            "primary_hover": "#d68a38",
            "warn_border": "#b87328",
            "warn_text": "#f4c27f",
            "warn_bg": "rgba(240, 163, 59, 0.15)",
            "ok_bg": "rgba(110, 165, 134, 0.16)",
            "ok_border": "#528268",
            "ok_text": "#8ec2a5",
            "bad_bg": "rgba(224, 123, 114, 0.16)",
            "bad_border": "#b85c54",
            "bad_text": "#e07b72",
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
        }

    chk_png = os.path.join(os.path.dirname(__file__), "check_mark.png")
    chk_img_rule = (
        f'  image: url("{chk_png.replace(os.sep, "/")}");\n'
        if os.path.isfile(chk_png)
        else ""
    )

    return f"""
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
QFrame#sqStatTile {{
  background-color: {p['card']};
  border: 1px solid {p['border']};
  border-radius: 12px;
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
  color: {p['muted']};
  background-color: {p['surf2']};
  border: 1px solid {p['border']};
}}
QPushButton#sqPrimaryBtn {{
  background-color: {p['primary_bg']};
  border: 1px solid {p['primary_bg']};
  color: #ffffff;
  font-weight: 700;
  padding: 7px 18px;
}}
QPushButton#sqPrimaryBtn:hover {{
  background-color: {p['primary_hover']};
  border-color: {p['primary_hover']};
  color: #ffffff;
}}
QPushButton#sqPrimaryBtn:disabled {{
  background-color: {p['surf2']};
  border: 1px solid {p['border']};
  color: {p['muted']};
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
  background-color: {p['surf2']};
  border: 1px solid {p['border']};
  color: {p['muted']};
}}
QPushButton#sqWarnBtn {{
  background-color: {p['warn_bg']};
  border: 1px solid {p['warn_border']};
  color: {p['warn_text']};
}}
QPushButton#sqWarnBtn:disabled {{
  background-color: {p['surf2']};
  border: 1px solid {p['border']};
  color: {p['muted']};
}}
QPushButton#sqGhostBtn {{
  background-color: transparent;
  border: 1px solid {p['border']};
  color: {p['muted']};
}}
QPushButton#sqGhostBtn:hover {{
  background-color: {p['hover']};
  color: {p['text']};
}}
QPushButton#sqGhostBtn:disabled {{
  background-color: {p['surf2']};
  border: 1px solid {p['border']};
  color: {p['muted']};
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
QLineEdit, QComboBox, QSpinBox, QTextEdit, QTextBrowser {{
  background-color: {p['surf2']};
  color: {p['text']};
  border: 1px solid {p['border']};
  border-radius: 9px;
  padding: 6px 10px;
  min-height: 20px;
  selection-background-color: {p['accent_soft']};
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QTextEdit:focus, QTextBrowser:focus {{
  border-color: {p['accent']};
}}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {{
  color: {p['muted']};
  background-color: {p['bg']};
  border-color: {p['border']};
}}
QComboBox::drop-down {{
  border: none;
  width: 24px;
  background: transparent;
}}
QComboBox QAbstractItemView {{
  background-color: {p['card']};
  color: {p['text']};
  border: 1px solid {p['border']};
  selection-background-color: {p['accent_soft']};
  selection-color: {p['accent']};
  outline: 0;
}}
QRadioButton {{
  spacing: 8px;
  color: {p['text']};
  font-size: 13px;
  padding: 3px 2px;
  background: transparent;
}}
QRadioButton::indicator {{
  width: 15px;
  height: 15px;
  border-radius: 8px;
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
  spacing: 8px;
  color: {p['text']};
  font-size: 13px;
  padding: 2px 0;
  background: transparent;
}}
QCheckBox:disabled {{
  color: {p['muted']};
}}
QCheckBox::indicator {{
  width: 15px;
  height: 15px;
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
  border-radius: 9px;
  padding: 6px 14px;
  margin-right: 4px;
  margin-bottom: 6px;
  font-size: 12.5px;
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
QListWidget {{
  background-color: {p['surf2']};
  color: {p['text']};
  border: 1px solid {p['border']};
  border-radius: 10px;
  padding: 4px;
  outline: 0;
}}
QListWidget::item {{
  padding: 7px 10px;
  border-radius: 7px;
  margin: 1px 0;
}}
QListWidget::item:hover {{
  background-color: {p['hover']};
}}
QListWidget::item:selected {{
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


def get_popup_menu_qss(night_mode: bool = False) -> str:
    """Return cohesive Light/Dark QSS for context/deck popup QMenus and submenus."""
    if night_mode:
        card, border = "#25272a", "#3a3d44"
        text, accent = "#eceef1", "#f0a33b"
        accent_soft = "rgba(240, 163, 59, 0.16)"
    else:
        card, border = "#ffffff", "#e2e8f0"
        text, accent = "#0f172a", "#2563eb"
        accent_soft = "rgba(37, 99, 235, 0.10)"

    return f"""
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
            sub = act.menu() if hasattr(act, "menu") else None
            if sub is not None:
                apply_popup_menu_theme(sub)


_APP_ICON_CACHE: Any = None


def get_app_icon() -> Any:
    """Return cached Antiempty Desk QIcon loaded from app_icon.ico / app_icon.png."""
    global _APP_ICON_CACHE
    try:
        from aqt.qt import QIcon

        if _APP_ICON_CACHE is not None and not _APP_ICON_CACHE.isNull():
            return _APP_ICON_CACHE
        base = os.path.dirname(__file__)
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


def apply_window_icon(win: Any) -> None:
    """Apply Antiempty Desk icon to any Qt top-level window (Qt icon + Win32 WM_SETICON)."""
    if win is None:
        return
    if hasattr(win, "isWindow") and not win.isWindow():
        return
    try:
        ico = get_app_icon()
        if ico is not None and hasattr(win, "setWindowIcon"):
            win.setWindowIcon(ico)
    except Exception:
        pass
    if os.name == "nt":
        try:
            ico_path = os.path.join(os.path.dirname(__file__), "app_icon.ico")
            win_id_fn = getattr(win, "winId", None)
            if os.path.isfile(ico_path) and callable(win_id_fn):
                import ctypes

                hwnd = int(win_id_fn())
                if hwnd:
                    user32 = ctypes.windll.user32
                    user32.LoadImageW.restype = ctypes.c_void_p
                    h_big = user32.LoadImageW(None, ico_path, 1, 48, 48, 0x00000010)
                    h_small = user32.LoadImageW(None, ico_path, 1, 16, 16, 0x00000010)
                    if h_big:
                        user32.SendMessageW(ctypes.c_void_p(hwnd), 0x0080, 1, ctypes.c_void_p(h_big))
                    if h_small:
                        user32.SendMessageW(ctypes.c_void_p(hwnd), 0x0080, 0, ctypes.c_void_p(h_small))
        except Exception:
            pass


def apply_dialog_theme(dlg: Any) -> None:
    """Apply unified Light/Dark QSS theme, app icon, and Win32 titlebar to a PyQt6 QDialog."""
    night = is_night_mode()
    apply_window_icon(dlg)
    _apply_win32_dark_titlebar(dlg, night)
    _schedule_titlebar_reapply(dlg)
    if dlg is not None and hasattr(dlg, "setStyleSheet"):
        dlg.setStyleSheet(get_qt_dialog_qss(night))


EDITOR_CSS = """
<style id="sequoia-editor-css">
:root {
  --sq-ed-bg: #f8fafc;
  --sq-ed-card: #ffffff;
  --sq-ed-border: #e2e8f0;
}
:root.night-mode,
.nightMode {
  --canvas: #1c1d1f;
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
    """Apply unified Light/Dark QSS, app icon, and clean table presentation to Anki Browser window."""
    if browser is None:
        return
    night = is_night_mode()
    apply_window_icon(browser)
    _apply_win32_dark_titlebar(browser, night)
    _schedule_titlebar_reapply(browser)
    try:
        from aqt.qt import QTimer

        QTimer.singleShot(0, lambda b=browser: apply_window_icon(b))
    except Exception:
        pass
    if hasattr(browser, "setStyleSheet"):
        browser.setStyleSheet(get_browser_window_qss(night))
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


def wrap_bottom_bar_html(body_html: str, label: str | None = None) -> str:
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
        return f'{prefix}<div class="sq-bot-wrap">{toggle}<span class="sq-bot-group">{inner}</span></div>{suffix}'

    return re.sub(r"(<td[^>]*>)(.*?)(</td>)", _repl, body_html, count=1, flags=re.I | re.S)


def render_home_banner(cfg: dict, stats: dict, mistake_cnt: int = 0) -> str:
    """Render calm single-row spelling control banner with mode switcher and top 3 actions."""
    mode = cfg.get("mode", "syllable")
    if mode not in ("syllable", "blind", "shadow", "listen", "off"):
        mode = "syllable"

    modes = [
        (k, i18n.tr(f"mode_{k}_short"), i18n.tr(f"mode_{k}_opt"))
        for k in ("syllable", "blind", "shadow", "listen", "off")
    ]
    seg_btns = "".join(
        f'<button type="button" class="sq-seg-btn{" active" if mode == k else ""}" '
        f'title="{html.escape(tip)}" onclick="pycmd(\'sequoia:set_mode:{k}\')">{html.escape(lbl)}</button>'
        for k, lbl, tip in modes
    )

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
        'onclick="var d=document.getElementById(\'sq-more-drawer\');var o=d.classList.toggle(\'open\');this.classList.toggle(\'open\',o);">'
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

    if is_empty_col:
        return (
            f'<div class="sq-hero-card"{rtl_attr}>'
            '  <div class="sq-hero-head">'
            '    <div class="sq-hero-status">'
            f'      <div class="sq-hero-title"><span class="sq-hero-dot"></span>{html.escape(i18n.tr("hero_welcome_title"))}</div>'
            f'      <div class="sq-hero-sub">{html.escape(i18n.tr("hero_welcome_sub"))}</div>'
            '    </div>'
            '  </div>'
            '  <div class="sq-hero-actions">'
            '    <div class="sq-hero-left-btns">'
            f'      <button type="button" class="sq-free-btn primary" onclick="pycmd(\'sequoia:import_apkg\')">{svg_icon("download", 14)} {html.escape(i18n.tr("btn_import_apkg"))}</button>'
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

    mode_meta_loc = {k: get_mode_meta(k) for k in ("syllable", "blind", "shadow", "listen", "off")}
    seg_btns = "".join(
        f'<button type="button" data-mode="{k}" class="sq-seg-btn{" active" if mode == k else ""}" '
        f'title="{html.escape(mode_meta_loc[k]["name"])}：{html.escape(mode_meta_loc[k]["desc"])}" '
        f'onclick="pycmd(\'sequoia:set_mode:{k}\')">{html.escape(mode_meta_loc[k]["short"])}</button>'
        for k in ("syllable", "blind", "shadow", "listen", "off")
    )

    cur_meta = mode_meta_loc[mode]
    night_now = is_night_mode()
    mode_color = cur_meta["dark"] if night_now else cur_meta["color"]
    mode_soft = cur_meta.get("dark_soft", cur_meta["soft"]) if night_now else cur_meta["soft"]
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

    mode_strip_html = (
        f'<div class="sq-mode-strip" style="--sq-mode-c:{mode_color};--sq-mode-soft:{mode_soft};">'
        f'  <span class="sq-mode-desc"><b>{html.escape(cur_meta["name"])}</b> <span>· {html.escape(cur_meta["desc"])}</span></span>'
        f'  <span class="sq-mode-prog">{html.escape(mode_prog_txt)}</span>'
        '</div>'
    )

    if total_due > 0:
        hero_title = f'<span class="sq-hero-dot"></span>{html.escape(i18n.tr("hero_today_study"))}'
        sub_part = f"{html.escape(next_deck_label)} · " if next_deck_label else ""
        hero_sub = html.escape(i18n.tr("hero_today_sub_due", sub_part=sub_part, due=int(total_due)))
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
    elif ahead_count > 0:
        primary_cta = (
            f'<button type="button" class="sq-free-btn primary" title="{html.escape(ahead_tip)}" onclick="pycmd(\'sequoia:review_ahead_smart\')">{svg_icon("fast_forward", 13)} {html.escape(i18n.tr("hero_cta_ahead", n=int(ahead_count)))}</button>'
        )
        secondary_cta = (
            f'<button type="button" class="sq-free-btn" onclick="pycmd(\'sequoia:extend_new:10\')">{svg_icon("plus", 13)} {html.escape(i18n.tr("hero_cta_extend10"))}</button>'
        )
    else:
        primary_cta = (
            f'<button type="button" class="sq-free-btn primary" onclick="pycmd(\'sequoia:extend_new:10\')">{svg_icon("plus", 13)} {html.escape(i18n.tr("hero_cta_extend10"))}</button>'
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
        f'<button type="button" class="sq-gd-deck{" active" if int(d["id"]) == int(active_picker_did) else ""}" '
        f'onclick="pycmd(\'sequoia:select_picker_deck:{int(d["id"])}\')">{html.escape(d["short_name"])}</button>'
        for d in (picker_decks or [])
    )

    groups_list = picker_groups or []
    visible_groups = groups_list[:60]
    tiles_html = "".join(
        f'<button type="button" class="sq-group-tile" onclick="pycmd(\'sequoia:start_group:{int(active_picker_did)}:{int(g["index"])}\')">'
        '  <div class="sq-gt-top">'
        f'    <span>{html.escape(i18n.tr("hero_group_tile", n=str(int(g["index"])).zfill(2)))}</span>'
        f'    <span class="sq-gt-num">{int(g["studied"])}/{int(g["total"])}</span>'
        '  </div>'
        '  <div class="sq-gt-bar">'
        f'    <div class="sq-gt-fill" style="width:{round(100 * g["studied"] / max(1, g["total"]))}%;"></div>'
        '  </div>'
        f'  <div class="sq-gt-prev">{html.escape(g["preview"])}</div>'
        '</button>'
        for g in visible_groups
    )
    more_groups_foot = (
        '<div class="sq-gd-more-foot">'
        f'  <button type="button" class="sq-home-action" onclick="pycmd(\'sequoia:open_free_picker\')">{html.escape(i18n.tr("hero_more_ways"))} ({len(groups_list)})</button>'
        '</div>'
        if len(groups_list) > 60
        else ""
    )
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
        f'onclick="var d=document.getElementById(\'sq-group-drawer\');var o=d.classList.toggle(\'open\');this.classList.toggle(\'active-drawer\',o);">{svg_icon("layers", 13)} {html.escape(i18n.tr("hero_cta_groups"))}</button>'
        f'      {update_pill}'
        '    </div>'
        f'    <div class="sq-seg">{seg_btns}</div>'
        '  </div>'
        f'  {mode_strip_html}'
        f'  <div id="sq-group-drawer" class="{drawer_cls}">'
        '    <div class="sq-gd-head">'
        f'      <div class="sq-gd-decks">{deck_tabs}</div>'
        '      <div class="sq-gd-tools">'
        f'        {today_btn}'
        f'        <button type="button" class="sq-home-action" onclick="pycmd(\'sequoia:free_random:20\')">{svg_icon("shuffle", 12)} {html.escape(i18n.tr("hero_random20"))}</button>'
        f'        <button type="button" class="sq-home-action" onclick="pycmd(\'sequoia:open_free_picker\')">{html.escape(i18n.tr("hero_more_ways"))}</button>'
        '      </div>'
        '    </div>'
        f'    <div class="sq-group-grid">{tiles_html}</div>'
        f'    {more_groups_foot}'
        '  </div>'
        '</div>'
    )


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
    rtl_js = 'document.documentElement.setAttribute("dir","rtl");' if i18n.is_rtl() else 'document.documentElement.removeAttribute("dir");'
    return (
        '<script>(function(){'
        f'{rtl_js}'
        f'var t=new Set({names_json});'
        f'var m={meta_json};'
        f'{hide_studied_js}'
        'var hOpt=document.querySelector("th.optscol")||document.querySelector("table tr:first-child th:last-child");'
        'if(hOpt&&!hOpt.querySelector(".sq-deck-import-btn")){'
        'var ib=document.createElement("button");'
        f'ib.type="button";ib.className="sq-deck-import-btn";ib.title={import_tip_js};'
        'ib.innerHTML=\'<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>\';'
        'ib.onclick=function(ev){ev.preventDefault();ev.stopPropagation();pycmd("sequoia:import_apkg");};'
        'hOpt.appendChild(ib);'
        '}'
        'document.querySelectorAll("tr.deck").forEach(function(tr){'
        'var a=tr.querySelector("a.deck");'
        'if(a&&t.has(a.textContent.trim())){'
        'var prev=tr.previousElementSibling;'
        'if(prev&&prev.classList.contains("top-level-drag-row"))prev.style.display="none";'
        'tr.style.display="none";return;'
        '}'
        'var col=tr.querySelector("a.collapse");'
        'if(col){var ct=col.textContent.trim();if(ct==="+")col.textContent="▸";else if(ct==="−"||ct==="-")col.textContent="▾";}'
        'var oa=tr.querySelector("td.opts a, td.optscol a");'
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
) -> str:
    """Replace Anki 26.11's bare SvelteKit congrats page with a calm progress & next-step card."""
    rtl_attr = ' dir="rtl"' if i18n.is_rtl() else ""
    safe_name = html.escape(deck_name or "")

    if is_filtered:
        spell_pill = (
            f'<span class="sq-fin-pill">{svg_icon("target", 13)} <b>{int(spell_total)}</b> ({int(spell_acc)}%)</span>'
            if spell_total > 0 and spell_acc is not None
            else ""
        )
        return (
            f'<div class="sq-fin-card" id="sq-finished-card"{rtl_attr}>'
            f'  <div class="sq-fin-badge">{svg_icon("check", 13)} {html.escape(i18n.tr("hero_done_title"))}</div>'
            f'  <h2 class="sq-fin-title">{safe_name}</h2>'
            f'  <div class="sq-fin-pills">'
            f'    <span class="sq-fin-pill">{svg_icon("book", 13)} <b>{int(today_reviews)}</b></span>'
            f'    <span class="sq-fin-pill">{svg_icon("flame", 13)} <b>{int(streak)}</b></span>'
            f'    {spell_pill}'
            '  </div>'
            '  <div class="sq-fin-cta">'
            f'    <button type="button" class="sq-fin-btn primary" onclick="pycmd(\'sequoia:cleanup_and_home\')">{svg_icon("home", 13)} {html.escape(i18n.tr("nav_back_home"))}</button>'
            f'    <button type="button" class="sq-fin-btn" onclick="pycmd(\'sequoia:open_free_picker\')">{svg_icon("layers", 13)} {html.escape(i18n.tr("hero_cta_groups"))}</button>'
            f'    <button type="button" class="sq-fin-btn" onclick="pycmd(\'sequoia:free_random:20\')">{svg_icon("shuffle", 13)} {html.escape(i18n.tr("hero_random20"))}</button>'
            '  </div>'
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

    return (
        f'<div class="sq-fin-card" id="sq-finished-card"{rtl_attr}>'
        f'  <div class="sq-fin-badge">{svg_icon("sparkles", 13)} {html.escape(i18n.tr("fin_badge"))}</div>'
        f'  <h2 class="sq-fin-title">{safe_name}</h2>'
        f'  <div class="sq-fin-sub">{html.escape(i18n.tr("fin_sub", r=int(today_reviews), d=int(streak)))}</div>'
        f'  {prog_html}'
        '  <div class="sq-fin-cta">'
        f'    <button type="button" class="sq-fin-btn primary" onclick="pycmd(\'sequoia:go_home\')">{svg_icon("home", 13)} {html.escape(i18n.tr("fin_home"))}</button>'
        f'    {extra_new_btn}'
        f'    {ahead_btn}'
        f'    <button type="button" class="sq-fin-btn" onclick="pycmd(\'sequoia:open_free_picker\')">{svg_icon("layers", 13)} {html.escape(i18n.tr("ov_act_groups"))}</button>'
        '  </div>'
        '  <details class="sq-ov-fold">'
        f'    <summary>{html.escape(i18n.tr("fin_more"))} <span class="sq-chev">▾</span></summary>'
        '    <div class="sq-ov-fold-body">'
        f'      <button type="button" class="sq-ov-btn" onclick="pycmd(\'sequoia:free_current:20\')">{svg_icon("shuffle", 13)} {html.escape(i18n.tr("fin_rand20_deck"))}</button>'
        f'      {extra_20_btn}'
        f'      <button type="button" class="sq-ov-btn" onclick="pycmd(\'sequoia:deck_plan\')">{svg_icon("calendar", 13)} {html.escape(i18n.tr("fin_plan"))}</button>'
        f'      <button type="button" class="sq-ov-btn" onclick="pycmd(\'studymore\')">{svg_icon("sliders", 13)} {html.escape(i18n.tr("fin_custom"))}</button>'
        '    </div>'
        '  </details>'
        '</div>'
    )
