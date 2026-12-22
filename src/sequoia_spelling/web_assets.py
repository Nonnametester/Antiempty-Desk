"""Modern, cohesive HTML, CSS, and JS builders for Sequoia Spelling."""

from __future__ import annotations

import html
import json
import re
import urllib.parse

if __package__:
    from . import app_theme, i18n, languages
else:
    import app_theme
    import i18n
    import languages


def _build_word_regex(word: str) -> re.Pattern[str] | None:
    clean_word = word.strip()
    if not clean_word:
        return None
    parts = [re.escape(p) for p in re.split(r"\s+", clean_word) if p]
    if not parts:
        return None
    pattern_str = r"\b" + r"\s+".join(parts)
    if len(parts) == 1 and clean_word.isalpha() and len(clean_word) >= 4:
        pattern_str += r"(?:s|es|ed|ing|d|er|est)?"
    pattern_str += r"\b"
    return re.compile(pattern_str, re.I)


def context_prompt(example: str, word: str) -> str:
    """Accept an exact surface form only. Never ask for an inflection we cannot grade."""
    clean = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>|\[sound:[^\]]+\]", " ", example or ""))).strip()
    if not word or len(clean)>340 or len(word)<2:
        return ""
    pattern = re.compile(r"(?<!\w)" + re.escape(word) + r"(?!\w)", re.I)
    rest = pattern.sub("", clean)
    if rest == clean or len(rest.strip()) < 5 or word.lower() in rest.lower():
        return ""
    return '<span class="sq-blank">______</span>'.join(html.escape(t) for t in pattern.split(clean))


def mask_sentence_text(sentence: str, word: str) -> str:
    """Return HTML-escaped example sentence with target word masked as crisp underline blank."""
    if not sentence:
        return ""
    escaped = html.escape(sentence.strip())
    word_re = _build_word_regex(word)
    if not word_re:
        return escaped
    return word_re.sub('<span class="sq-blank">______</span>', escaped)


def sanitize_meaning_html(meaning_html: str, max_rows: int = 3) -> str:
    """Keep up to max_rows compact POS meaning rows for Front prompt."""
    if not meaning_html:
        return ""
    rows = re.findall(r'<div\s+class="pos-row"[^>]*>.*?</div>', meaning_html, flags=re.I | re.S)
    if rows:
        return "".join(rows[:max_rows])
    txt = re.sub(r"<[^>]+>", " ", meaning_html)
    txt = html.unescape(re.sub(r"\s+", " ", txt)).strip()
    if len(txt) > 90:
        txt = txt[:89].rstrip() + "…"
    return f'<div class="pos-row">{html.escape(txt)}</div>' if txt else ""


def highlight_word_in_back(back_html: str, word: str) -> str:
    """Highlight occurrences of target word inside .ex-en and .exam-item text segments."""
    word_re = _build_word_regex(word)
    if not word_re:
        return back_html

    def _hl_block(match: re.Match[str]) -> str:
        block = match.group(0)
        # Split HTML tags and [anki:play:...] markers so neither is modified
        segments = re.split(r"(<[^>]+>|\[anki:[^\]]+\])", block)
        for idx, seg in enumerate(segments):
            if seg and not seg.startswith("<") and not seg.startswith("[anki:"):
                segments[idx] = word_re.sub(lambda m: f'<mark class="sq-hl">{m.group(0)}</mark>', seg)
        return "".join(segments)

    return re.sub(
        r'<div\s+class="(?:ex-en|exam-item)"[^>]*>.*?</div>',
        _hl_block,
        back_html,
        flags=re.I | re.S,
    )


def _safe_json(obj: object) -> str:
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


_SHARED_CARD_CSS = r"""
<style id="sequoia-shared-css">
:root {
  --canvas: #f3f5f9 !important;
  --canvas-elevated: #ffffff !important;
  --sq-canvas: #f3f5f9;
  --sq-surface: #ffffff;
  --sq-surface-2: #f8fafc;
  --sq-border: #e2e8f0;
  --sq-text: #0f172a;
  --sq-text-2: #334155;
  --sq-muted: #64748b;
  --sq-faint: #94a3b8;
  --sq-accent: #2563eb;
  --sq-accent-soft: rgba(37, 99, 235, 0.10);
  --sq-ok: #16a34a;
  --sq-ok-bg: #dcfce7;
  --sq-err: #dc2626;
  --sq-err-bg: #fee2e2;
  --sq-warn: #c2410c;
  --sq-warn-bg: #fff7ed;
  --sq-warn-border: #fed7aa;
  --sq-shadow: 0 8px 28px rgba(15, 23, 42, 0.06);
}
:root.night-mode,
.nightMode {
  --canvas: #1c1d1f !important;
  --canvas-elevated: #25272a !important;
  --sq-canvas: #1c1d1f;
  --sq-surface: #25272a;
  --sq-surface-2: #2e3035;
  --sq-border: #3a3d44;
  --sq-text: #eceef1;
  --sq-text-2: #c4c7ce;
  --sq-muted: #9599a3;
  --sq-faint: #6c707a;
  --sq-accent: #f0a33b;
  --sq-accent-soft: rgba(240, 163, 59, 0.14);
  --sq-ok: #6ea586;
  --sq-ok-bg: #202b25;
  --sq-err: #e07b72;
  --sq-err-bg: #362223;
  --sq-warn: #f0b265;
  --sq-warn-bg: #33271b;
  --sq-warn-border: #6e4a22;
  --sq-shadow: 0 10px 30px rgba(0, 0, 0, 0.36);
}
*, *::before, *::after {
  box-sizing: border-box;
}
html {
  background: var(--sq-canvas) !important;
  margin: 0 !important;
  padding: 0 !important;
  overflow-x: hidden !important;
}
body {
  background: var(--sq-canvas) !important;
  margin: 0 !important;
  padding: 12px 12px 24px !important;
  overflow-x: hidden !important;
}
::-webkit-scrollbar { width: 8px; height: 8px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: var(--sq-border); border-radius: 4px; }
::-webkit-scrollbar-thumb:hover { background: var(--sq-muted); }
.card {
  font-family: "Segoe UI Variable", "Segoe UI", "Microsoft YaHei UI", -apple-system, sans-serif !important;
  font-size: 15.5px;
  line-height: 1.65;
  color: var(--sq-text) !important;
  background: transparent !important;
  width: min(680px, calc(100vw - 24px)) !important;
  max-width: 680px !important;
  margin: 0 auto !important;
  padding: 0 !important;
}
/* Only the reviewer owns #qa. Long content starts at the top and scrolls normally. */
#qa:has(.sq-stage, .sq-back-sheet, .sq-phrase-sheet, .sq-off-bar) {
  display: flex;
  flex-direction: column;
  justify-content: safe center;
  min-height: calc(100vh - 12px);
  padding-bottom: clamp(18px, 7vh, 74px);
  padding-top: 12px;
  box-sizing: border-box;
}
#qa > :is(.sq-stage,.sq-back-sheet,.sq-phrase-sheet,.sq-off-bar) {
  flex: none;
  width: 100%;
  text-align: start;
}
#qa .sq-stage, #qa .sq-back-sheet {overflow-wrap:anywhere}
#qa .sq-stage .sq-seg {min-width:0}
#qa .sq-off-bar {justify-content:center;align-items:center;flex-wrap:wrap;gap:8px;margin:0 auto 10px}
#qa .sq-off-bar .sq-seg {margin:0}
#qa:has(.sq-off-bar) {padding-bottom:clamp(22px,9vh,92px)}
#qa .sq-off-bar .sq-audio-chip {margin:0}
#qa .sq-back-sheet .back-header {flex-wrap:wrap}
#qa .sq-stage .sq-tools {flex-wrap:wrap}
@media (max-height:520px) {
  #qa:has(.sq-stage, .sq-back-sheet, .sq-phrase-sheet, .sq-off-bar) {padding-block:4px}
}
/* Modernize Anki's built-in .replay-button globally */
.replay-button {
  display: inline-flex !important;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  border-radius: 999px !important;
  background: var(--sq-accent-soft) !important;
  border: 1px solid transparent !important;
  vertical-align: middle;
  transition: transform 0.14s ease, border-color 0.14s ease, background 0.14s ease;
}
.replay-button:hover {
  transform: scale(1.06);
  border-color: var(--sq-accent) !important;
}
.replay-button svg {
  width: 15px !important;
  height: 15px !important;
}
.replay-button svg path {
  fill: var(--sq-accent) !important;
}
.replay-button svg circle {
  stroke: none !important;
  fill: transparent !important;
}
kbd.sq-kbd {
  display: inline-block;
  padding: 1px 6px;
  font-family: "Segoe UI", monospace;
  font-size: 11px;
  font-weight: 600;
  color: var(--sq-muted);
  background: var(--sq-surface-2);
  border: 1px solid var(--sq-border);
  border-radius: 5px;
  box-shadow: 0 1px 0 var(--sq-border);
}
</style>
"""

_FRONT_CSS = r"""
<style id="sequoia-front-css">
.sq-raw-hidden {
  display: none !important;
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
.sq-stage {
  position: relative;
  overflow: hidden;
  background: var(--sq-surface);
  border: 1px solid var(--sq-border);
  border-radius: 18px;
  box-shadow: var(--sq-shadow);
  padding: 14px 20px 18px;
  user-select: none;
}
.sq-progress-track {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 3px;
  background: var(--sq-border);
}
.sq-progress-fill {
  height: 100%;
  width: 0%;
  background: linear-gradient(90deg, #3b82f6, #10b981);
  transition: width 0.2s cubic-bezier(0.22, 1, 0.36, 1);
}
:root.night-mode .sq-progress-fill,
.nightMode .sq-progress-fill {
  background: linear-gradient(90deg, #c8863c, #7e9b76);
}
.sq-topbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 16px;
  padding-top: 2px;
}
.sq-seg {
  display: inline-flex;
  background: var(--sq-surface-2);
  border: 1px solid var(--sq-border);
  border-radius: 10px;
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
  font-size: 12px !important;
  font-weight: 600 !important;
  line-height: 1.4 !important;
  padding: 4px 10px !important;
  border-radius: 8px !important;
  cursor: pointer;
  transition: background-color 0.14s ease, color 0.14s ease, border-color 0.14s ease;
}
.sq-seg-btn:hover,
.fancy button.sq-seg-btn:hover {
  border-color: transparent !important;
  background: rgba(148, 163, 184, 0.14) !important;
  color: var(--sq-text) !important;
}
.sq-seg-btn.active,
.sq-seg-btn.active:hover,
.fancy button.sq-seg-btn.active,
.fancy button.sq-seg-btn.active:hover {
  border-color: var(--sq-border) !important;
  background: var(--sq-surface) !important;
  color: var(--sq-accent) !important;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.06) !important;
}
.sq-tools {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.sq-icon-btn,
.fancy button.sq-icon-btn {
  appearance: none !important;
  -webkit-appearance: none !important;
  border: 1px solid var(--sq-border) !important;
  background: var(--sq-surface-2) !important;
  color: var(--sq-muted) !important;
  border-radius: 9px !important;
  padding: 4px 9px !important;
  font-size: 12px !important;
  font-weight: 600 !important;
  line-height: 1.4 !important;
  cursor: pointer;
  transition: border-color 0.14s ease, color 0.14s ease, background-color 0.14s ease;
}
.sq-icon-btn:hover,
.fancy button.sq-icon-btn:hover {
  border-color: var(--sq-accent) !important;
  color: var(--sq-accent) !important;
  background: var(--sq-accent-soft) !important;
}
.sq-icon-btn.active,
.fancy button.sq-icon-btn.active {
  background: var(--sq-accent-soft) !important;
  border-color: var(--sq-accent) !important;
  color: var(--sq-accent) !important;
}
.sq-hero {
  text-align: center;
  padding: 4px 6px 8px;
}
.sq-audio-chip,
.fancy button.sq-audio-chip {
  appearance: none !important;
  -webkit-appearance: none !important;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 14px !important;
  border-radius: 999px !important;
  border: 1px solid var(--sq-border) !important;
  background: var(--sq-surface-2) !important;
  color: var(--sq-text-2) !important;
  font-size: 13.5px !important;
  font-weight: 500 !important;
  line-height: 1.4 !important;
  cursor: pointer;
  transition: border-color 0.16s ease, background-color 0.16s ease, color 0.16s ease;
}
.sq-audio-chip:hover,
.fancy button.sq-audio-chip:hover {
  border-color: var(--sq-accent) !important;
  background: var(--sq-accent-soft) !important;
  color: var(--sq-accent) !important;
}
.sq-audio-chip.sq-pulse {
  box-shadow: 0 0 0 4px var(--sq-accent-soft);
}
.sq-meaning-card {
  margin: 12px auto 6px;
  padding: 10px 14px;
  max-width: 540px;
  border-radius: 12px;
  background: var(--sq-surface-2);
  border: 1px solid var(--sq-border);
  text-align: left;
  font-size: 15px;
  color: var(--sq-text);
}
.sq-meaning-card .pos-row {
  margin: 3px 0;
}
.sq-info-slot[data-context="1"]:not(.peeking) {height:0;margin:0;}
.sq-info-slot {
  position: relative;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin: 10px 0 4px;
}
.sq-info-slot.peeking {
  height: auto;
  min-height: 32px;
}
.sq-info-slot.peeking .sq-meta-caption { position: absolute; }
.sq-shadow-word {
  position: absolute;
  inset: 0;
  min-width: 0;
  max-width: 100%;
  flex-wrap: wrap;
  overflow-wrap: anywhere;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 2px;
  font-size: 22px;
  font-weight: 700;
  letter-spacing: 0.6px;
  opacity: 0;
  transform: translateY(-2px);
  pointer-events: none;
  transition: opacity 0.15s ease, transform 0.15s ease;
}
.sq-shadow-word.visible {
  position: relative;
  opacity: 1;
  transform: translateY(0);
}
.sq-meta-caption {
  font-size: 12px;
  font-weight: 600;
  color: var(--sq-faint);
  letter-spacing: 0.4px;
  transition: opacity 0.15s ease;
}
.sq-info-slot.peeking .sq-meta-caption {
  opacity: 0;
}
.sq-shadow-syl-0 { color: #2563eb; }
.sq-shadow-syl-1 { color: #059669; }
.sq-shadow-syl-2 { color: #d97706; }
.sq-shadow-syl-3 { color: #7c3aed; }
:root.night-mode .sq-shadow-syl-0,
.nightMode .sq-shadow-syl-0 { color: #f0a94f; }
:root.night-mode .sq-shadow-syl-1,
.nightMode .sq-shadow-syl-1 { color: #7cb394; }
:root.night-mode .sq-shadow-syl-2,
.nightMode .sq-shadow-syl-2 { color: #dc8f82; }
:root.night-mode .sq-shadow-syl-3,
.nightMode .sq-shadow-syl-3 { color: #ad9dcf; }

.sq-tiles-wrap {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  align-items: center;
  gap: 8px;
  padding: 4px 4px 10px;
  cursor: text;
}
.sq-tiles-wrap.sq-tiles-compact {
  gap: 5px;
}
.sq-tiles-wrap.sq-tiles-compact .sq-syl-group {
  gap: 3px;
  padding: 5px 6px;
}
.sq-tiles-wrap.sq-tiles-compact .sq-tile {
  width: 30px;
  height: 38px;
  font-size: 19px;
  border-radius: 7px;
}
.sq-syl-group {
  display: inline-flex;
  box-sizing: border-box;
  max-width: 100%;
  flex-wrap: wrap;
  justify-content: center;
  align-items: center;
  gap: 5px;
  padding: 6px 8px;
  border-radius: 12px;
  border-bottom: 3px solid transparent;
  transition: transform 0.18s ease;
}
.sq-syl-group.sq-syl-done {
  transform: translateY(-2px);
}
.sq-syl-0 { background: #eff6ff; border-bottom-color: #93c5fd; }
.sq-syl-1 { background: #ecfdf5; border-bottom-color: #6ee7b7; }
.sq-syl-2 { background: #fffbeb; border-bottom-color: #fcd34d; }
.sq-syl-3 { background: #f5f3ff; border-bottom-color: #c4b5fd; }
:root.night-mode .sq-syl-0,
.nightMode .sq-syl-0 { background: #30261b; border-bottom-color: #cf8a3a; }
:root.night-mode .sq-syl-1,
.nightMode .sq-syl-1 { background: #202b25; border-bottom-color: #629478; }
:root.night-mode .sq-syl-2,
.nightMode .sq-syl-2 { background: #312220; border-bottom-color: #bf7164; }
:root.night-mode .sq-syl-3,
.nightMode .sq-syl-3 { background: #292433; border-bottom-color: #8f7db0; }

.sq-syl-dot {
  color: var(--sq-faint);
  font-weight: 700;
  font-size: 16px;
}
.sq-sep-tile {
  font-size: 18px;
  font-weight: 700;
  color: var(--sq-muted);
  padding: 0 3px;
}
.sq-tile {
  width: 36px;
  height: 44px;
  border-radius: 9px;
  border: 2px solid var(--sq-border);
  background: var(--sq-surface);
  color: var(--sq-text);
  font-size: 22px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  position: relative;
  transition: transform 0.12s ease, border-color 0.12s ease, background-color 0.12s ease;
}
.sq-tile.sq-cur {
  border-color: var(--sq-accent);
  box-shadow: 0 0 0 3px var(--sq-accent-soft);
}
.sq-tile.sq-cur::after {
  content: "";
  width: 2px;
  height: 20px;
  background: var(--sq-accent);
  border-radius: 2px;
  animation: sqBlink 1s step-end infinite;
}
.sq-tile.sq-cur.has-ghost::after {
  display: none;
}
@keyframes sqBlink {
  0%, 100% { opacity: 1; }
  50% { opacity: 0; }
}
.sq-tile.sq-ok {
  border-color: var(--sq-ok);
  background: var(--sq-ok-bg);
  color: var(--sq-ok);
}
.sq-tile.sq-err {
  border-color: var(--sq-err);
  background: var(--sq-err-bg);
  color: var(--sq-err);
  animation: sqShake 0.24s ease-in-out;
}
.sq-tile.sq-pass {
  border-color: var(--sq-ok);
  background: var(--sq-ok-bg);
  color: var(--sq-ok);
  transform: scale(1.05);
}
.sq-recalling .sq-ghost { display: none; }
.sq-recalling .sq-tile.sq-cur.has-ghost::after { display: block; }
.sq-ghost {
  color: var(--sq-muted);
  opacity: 1;
  font-weight: 600;
}
@keyframes sqShake {
  0%, 100% { transform: translateX(0); }
  25% { transform: translateX(-5px); }
  75% { transform: translateX(5px); }
}
.sq-hidden-input {
  position: fixed;
  left: -9999px;
  top: 0;
  width: 2px;
  height: 2px;
  opacity: 0.01;
  pointer-events: none;
}
.sq-blind-wrap {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 8px 0 4px;
}
.sq-blind-input {
  width: min(390px, 92%);
  padding: 10px 16px;
  font-size: 21px;
  font-weight: 600;
  text-align: center;
  border: 2px solid var(--sq-border);
  border-radius: 12px;
  background: var(--sq-surface-2);
  color: var(--sq-text);
  transition: border-color 0.14s ease, box-shadow 0.14s ease;
}
.sq-blind-input:focus {
  outline: none;
  border-color: var(--sq-accent);
  box-shadow: 0 0 0 3px var(--sq-accent-soft);
}
.sq-diff-box {
  overflow-wrap: anywhere;
  font-size: 18px;
  font-weight: 700;
  letter-spacing: 1px;
  padding: 7px 14px;
  border-radius: 10px;
  background: var(--sq-surface-2);
  border: 1px solid var(--sq-border);
}
.sq-diff-ok { color: var(--sq-ok); }
.sq-diff-fix { color: var(--sq-ok); border-bottom: 2px solid currentColor; }
.sq-diff-bad { color: var(--sq-err); text-decoration: line-through; margin-right: 2px; }

.sq-actions-row {
  display: flex;
  justify-content: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 8px;
}
.sq-ghost-btn,
.fancy button.sq-ghost-btn {
  appearance: none !important;
  -webkit-appearance: none !important;
  border: 1px solid transparent !important;
  background: transparent !important;
  color: var(--sq-muted) !important;
  font-size: 12.5px !important;
  font-weight: 600 !important;
  line-height: 1.4 !important;
  padding: 4px 10px !important;
  border-radius: 8px !important;
  cursor: pointer;
  transition: background-color 0.14s ease, color 0.14s ease;
}
#sq-pending[hidden] { display:none !important; }
#sq-pending { display:flex; flex-wrap:wrap; align-items:center; justify-content:center; gap:4px 8px; font-size:13px; color:var(--sq-muted); margin:6px auto; }
#sq-pending #sq-confirm-reveal { color:var(--sq-accent) !important; background:var(--sq-accent-soft) !important; }
#sq-panel #sq-retry[hidden] { display:none !important; }
#sq-panel #sq-retry { background:var(--sq-accent-soft) !important; color:var(--sq-accent) !important; }
.sq-ghost-btn:hover,
.fancy button.sq-ghost-btn:hover {
  border-color: transparent !important;
  background: var(--sq-surface-2) !important;
  color: var(--sq-accent) !important;
}
.sq-banner {
  margin: 10px auto 0;
  max-width: 540px;
  padding: 8px 12px;
  border-radius: 10px;
  font-size: 13px;
  font-weight: 600;
  text-align: center;
  display: none;
}
.sq-banner.sq-warn {
  display: block;
  background: var(--sq-warn-bg);
  color: var(--sq-warn);
  border: 1px solid var(--sq-warn-border);
}
.sq-banner.sq-success {
  display: block;
  background: var(--sq-ok-bg);
  color: var(--sq-ok);
  border: 1px solid transparent;
}
.sq-sentence-quote {
  margin: 14px auto 4px;
  max-width: 560px;
  padding: 10px 14px;
  background: var(--sq-surface-2);
  border-inline-start: 3px solid var(--sq-accent);
  border-radius: 10px;
  text-align: start;
  font-size: 15px;
  color: var(--sq-text-2);
}
.sq-blank {
  display: inline-block;
  padding: 0 6px;
  border-bottom: 2px solid var(--sq-accent);
  color: var(--sq-accent);
  font-weight: 700;
  letter-spacing: 1.2px;
}
.sq-footer {
  margin-top: 14px;
  padding-top: 8px;
  border-top: 1px solid var(--sq-border);
  text-align: center;
  font-size: 11.5px;
  color: var(--sq-faint);
}
.sq-kbd-fold > summary {
  list-style: none;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  border-radius: 6px;
  color: var(--sq-faint);
  user-select: none;
  transition: color 0.14s ease, background 0.14s ease;
}
.sq-kbd-fold > summary::-webkit-details-marker {
  display: none;
}
.sq-kbd-fold > summary:hover {
  color: var(--sq-muted);
  background: var(--sq-surface-2);
}
.sq-kbd-list {
  margin-top: 6px;
  line-height: 1.8;
}

@media(max-width:460px) {
  #qa .sq-topbar .sq-seg, #qa .sq-off-bar .sq-seg {
    display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); width:100%;
  }
  #qa .sq-seg button.sq-seg-btn {
    font-size:12px!important; padding:5px!important; white-space:normal;
  }
}
/* Polished off-mode card upgrade */
.sq-off-bar {
  display: flex;
  justify-content: flex-end;
  margin-bottom: 10px;
}
.sq-off-pill,
.fancy button.sq-off-pill {
  appearance: none !important;
  -webkit-appearance: none !important;
  border: 1px solid var(--sq-border) !important;
  background: var(--sq-surface) !important;
  color: var(--sq-muted) !important;
  border-radius: 999px !important;
  padding: 4px 12px !important;
  font-size: 12px !important;
  font-weight: 600 !important;
  line-height: 1.4 !important;
  cursor: pointer;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.04) !important;
  transition: border-color 0.14s ease, color 0.14s ease;
}
.sq-off-pill:hover,
.fancy button.sq-off-pill:hover {
  border-color: var(--sq-accent) !important;
  color: var(--sq-accent) !important;
  background: var(--sq-surface) !important;
}
.front-box {
  background: var(--sq-surface) !important;
  border: 1px solid var(--sq-border) !important;
  border-radius: 18px !important;
  box-shadow: var(--sq-shadow) !important;
  padding: 30px 22px 22px !important;
}
.front-box .word-title {
  color: var(--sq-text) !important;
  font-size: 40px !important;
}
.front-box .phonetics {
  color: var(--sq-muted) !important;
}
.front-box .front-sentence {
  background: var(--sq-surface-2) !important;
  border-inline-start: 3px solid var(--sq-accent) !important;
  color: var(--sq-text-2) !important;
  border-radius: 10px !important;
}
.front-box .hint-bar {
  color: var(--sq-faint) !important;
  border-top: 1px solid var(--sq-border);
  padding-top: 10px;
  margin-top: 18px !important;
}
.sq-listen-hero {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 20px 10px 14px;
}
.sq-listen-btn,
.fancy button.sq-listen-btn {
  appearance: none !important;
  -webkit-appearance: none !important;
  width: 84px !important;
  height: 84px !important;
  padding: 0 !important;
  border-radius: 999px !important;
  border: 2px solid var(--sq-accent) !important;
  background: var(--sq-accent-soft) !important;
  color: var(--sq-accent) !important;
  font-size: 34px !important;
  line-height: 1 !important;
  display: inline-flex !important;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  box-shadow: 0 6px 18px rgba(37, 99, 235, 0.16) !important;
  transition: background-color 0.14s ease, color 0.14s ease, box-shadow 0.14s ease !important;
}
.sq-listen-btn:hover,
.fancy button.sq-listen-btn:hover {
  border-color: var(--sq-accent) !important;
  background: var(--sq-accent) !important;
  color: #ffffff !important;
  box-shadow: 0 6px 22px rgba(37, 99, 235, 0.28) !important;
}
:root.night-mode .sq-listen-btn,
:root.night-mode .fancy button.sq-listen-btn,
.nightMode .sq-listen-btn,
.nightMode.fancy button.sq-listen-btn {
  box-shadow: 0 6px 18px rgba(240, 163, 59, 0.20) !important;
}
:root.night-mode .sq-listen-btn:hover,
:root.night-mode .fancy button.sq-listen-btn:hover,
.nightMode .sq-listen-btn:hover,
.nightMode.fancy button.sq-listen-btn:hover {
  box-shadow: 0 6px 22px rgba(240, 163, 59, 0.32) !important;
}
.sq-listen-title {
  font-size: 17px;
  font-weight: 700;
  color: var(--sq-text);
}
.sq-listen-sub {
  font-size: 13px;
  color: var(--sq-muted);
}
.sq-char-bar {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 5px;
  margin-top: 8px;
}
.sq-char-chip,
.fancy button.sq-char-chip {
  appearance: none !important;
  -webkit-appearance: none !important;
  background: var(--sq-surface-2) !important;
  color: var(--sq-text) !important;
  border: 1px solid var(--sq-border) !important;
  border-radius: 7px !important;
  padding: 3px 9px !important;
  font-size: 13px !important;
  font-weight: 600 !important;
  cursor: pointer;
}
.sq-char-chip:hover,
.fancy button.sq-char-chip:hover {
  border-color: var(--sq-accent) !important;
  background: var(--sq-accent-soft) !important;
  color: var(--sq-accent) !important;
}
.sq-back-sheet[data-word-dir="rtl"] .back-word,
.sq-back-sheet[data-word-dir="rtl"] .ex-en,
.sq-phrase-sheet[data-word-dir="rtl"] .en,
.sq-phrase-sheet[data-word-dir="rtl"] .line {
  direction: rtl;
  unicode-bidi: isolate;
}
.sq-back-sheet[data-word-dir="ltr"] .back-word,
.sq-back-sheet[data-word-dir="ltr"] .ex-en,
.sq-phrase-sheet[data-word-dir="ltr"] .en,
.sq-phrase-sheet[data-word-dir="ltr"] .line {
  direction: ltr;
  unicode-bidi: isolate;
}
.sq-stage button:focus-visible, .sq-back-sheet button:focus-visible {
  outline: 2px solid currentColor !important;
  outline-offset: 3px;
}
.sq-stage .word-title, .sq-back-sheet .back-word, .sq-sentence-quote, .sq-meaning-card {
  overflow-wrap: anywhere;
}
@media (prefers-reduced-motion: reduce) {
  .sq-stage *, .sq-back-sheet * {
    animation-duration: 0.01ms !important;
    transition-duration: 0.01ms !important;
  }
}
@media (max-width: 600px) {
  html, body {
    padding: 0 !important;
  }
  .card {
    width: min(680px, calc(100vw - 16px)) !important;
  }
  .sq-stage {
    padding: 12px 14px 14px;
  }
  .sq-topbar .sq-tools {margin-inline-start:auto}
  .sq-topbar {
    gap: 6px;
    margin-bottom: 12px;
  }
  .sq-seg-btn,
  .fancy button.sq-seg-btn {
    padding: 3px 8px !important;
    font-size: 11.5px !important;
  }
  .sq-syl-group {
    padding: 4px 6px;
    gap: 4px;
  }
  .sq-tile {
    width: 31px;
    height: 39px;
    font-size: 19px;
    border-radius: 7px;
  }
  .sq-tiles-wrap.sq-tiles-compact .sq-tile {
    width: 25px;
    height: 33px;
    font-size: 16px;
  }
  .sq-meaning-card,
  .sq-sentence-quote {
    font-size: 14px;
    padding: 8px 12px;
  }
  .front-box {
    padding: 20px 14px 16px !important;
  }
  .front-box .word-title {
    font-size: 32px !important;
  }
}
</style>
"""

_BACK_CSS = r"""
<style id="sequoia-back-css">
.sq-back-sheet {
  background: var(--sq-surface);
  border: 1px solid var(--sq-border);
  border-radius: 18px;
  box-shadow: var(--sq-shadow);
  padding: 18px 22px 10px;
}
.sq-back-sheet .back-header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  padding-bottom: 12px !important;
  margin-bottom: 10px !important;
  border-bottom: 1px solid var(--sq-border) !important;
}
.sq-back-sheet .back-word {
  font-size: 30px !important;
  color: var(--sq-text) !important;
}
.sq-back-sheet .phonetics {
  color: var(--sq-muted) !important;
  margin-bottom: 0 !important;
}
.sq-back-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 12px;
  margin-bottom: 12px;
  border-radius: 11px;
  background: var(--sq-surface-2);
  border: 1px solid var(--sq-border);
}
.sq-back-syls {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px;
  font-size: 13px;
  font-weight: 600;
  color: var(--sq-muted);
}
.sq-back-chip {
  padding: 1px 8px;
  border-radius: 6px;
  font-weight: 700;
  font-size: 13.5px;
}
.sq-chip-0 { background: #eff6ff; color: #1d4ed8; }
.sq-chip-1 { background: #ecfdf5; color: #047857; }
.sq-chip-2 { background: #fffbeb; color: #b45309; }
.sq-chip-3 { background: #f5f3ff; color: #6d28d9; }
:root.night-mode .sq-chip-0,
.nightMode .sq-chip-0 { background: #30261b; color: #f4c27f; }
:root.night-mode .sq-chip-1,
.nightMode .sq-chip-1 { background: #202b25; color: #8ec2a5; }
:root.night-mode .sq-chip-2,
.nightMode .sq-chip-2 { background: #312220; color: #e29a8d; }
:root.night-mode .sq-chip-3,
.nightMode .sq-chip-3 { background: #292433; color: #bfb1de; }

.sq-res-badge {
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
}
.sq-res-pass { background: var(--sq-ok-bg); color: var(--sq-ok); }
.sq-res-corr { background: var(--sq-warn-bg); color: var(--sq-warn); }
.sq-res-mastered { background: var(--sq-accent-soft); color: var(--sq-accent); }
.sq-fsrs-tip {
  font-size: 11.5px;
  color: var(--sq-muted);
  margin-inline-start: 6px;
}

.sq-back-sheet .section {
  background: transparent !important;
  box-shadow: none !important;
  border-radius: 0 !important;
  padding: 11px 2px !important;
  margin-bottom: 0 !important;
  border-bottom: 1px solid var(--sq-border);
}
.sq-back-sheet .section:last-child {
  border-bottom: none;
}
.sq-back-sheet .section-label {
  color: var(--sq-accent) !important;
  font-size: 11.5px !important;
  letter-spacing: 0.7px !important;
  margin-bottom: 6px !important;
}
.sq-back-sheet .tip-box {
  background: var(--sq-surface-2) !important;
  border-inline-start: 3px solid var(--sq-ok) !important;
  border-radius: 10px !important;
  padding: 10px 14px !important;
  margin: 10px 0 !important;
  border-bottom: none !important;
  color: var(--sq-text-2) !important;
}
.sq-back-sheet .ex-en {
  color: var(--sq-text) !important;
}
.sq-back-sheet .ex-cn {
  color: var(--sq-muted) !important;
}
.sq-back-sheet .en-def {
  border-top-color: var(--sq-border) !important;
  color: var(--sq-muted) !important;
}
.sq-hl {
  background: var(--sq-accent-soft);
  color: var(--sq-accent);
  font-weight: 700;
  padding: 0 3px;
  border-radius: 4px;
}
.sq-tts-btn,
.fancy button.sq-tts-btn {
  appearance: none !important;
  -webkit-appearance: none !important;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-inline-start: 6px !important;
  padding: 2px 9px !important;
  border-radius: 999px !important;
  border: 1px solid var(--sq-border) !important;
  background: var(--sq-surface-2) !important;
  color: var(--sq-accent) !important;
  font-size: 12px !important;
  font-weight: 600 !important;
  line-height: 1.4 !important;
  cursor: pointer;
  vertical-align: middle;
  transition: border-color 0.14s ease, background-color 0.14s ease;
}
.sq-tts-btn:hover,
.fancy button.sq-tts-btn:hover {
  border-color: var(--sq-accent) !important;
  background: var(--sq-accent-soft) !important;
}
.sq-phrase-sheet {
  background: var(--sq-surface) !important;
  border: 1px solid var(--sq-border) !important;
  border-radius: 18px !important;
  box-shadow: var(--sq-shadow) !important;
  padding: 24px 22px 20px !important;
  color: var(--sq-text) !important;
}
.sq-phrase-sheet .en {
  color: var(--sq-text) !important;
  font-size: 25px !important;
  line-height: 1.45 !important;
  margin-bottom: 10px;
}
.sq-phrase-sheet .scene {
  color: var(--sq-muted) !important;
  font-size: 13.5px !important;
  margin-top: 6px;
}
.sq-phrase-sheet .mean {
  color: var(--sq-text) !important;
  font-size: 19px !important;
  font-weight: 600;
  margin: 10px 0 8px;
}
.sq-phrase-sheet .tip {
  background: var(--sq-surface-2) !important;
  border-inline-start: 3px solid var(--sq-accent);
  border-radius: 9px;
  padding: 9px 12px;
  color: var(--sq-text-2) !important;
  margin: 10px 0;
  font-size: 14.5px;
}
.sq-loc-gloss {
  background: var(--sq-accent-soft);
  border: 1px solid var(--sq-border);
  border-inline-start: 3px solid var(--sq-accent);
  border-radius: 10px;
  padding: 10px 14px;
  margin: 0 0 12px 0;
  text-align: start;
}
.sq-loc-badge {
  display: inline-block;
  font-size: 11px;
  font-weight: 700;
  color: var(--sq-accent);
  letter-spacing: 0.3px;
  margin-bottom: 4px;
}
.sq-loc-mean {
  font-size: 15.5px;
  font-weight: 600;
  color: var(--sq-text);
  line-height: 1.5;
}
.sq-loc-ex {
  margin-top: 5px;
  font-size: 13px;
  color: var(--sq-muted);
  line-height: 1.45;
}
.sq-phrase-sheet .line {
  background: var(--sq-surface-2) !important;
  border-radius: 9px;
  padding: 10px 12px;
  color: var(--sq-text-2) !important;
  margin: 10px 0;
  font-size: 15px;
}
.sq-phrase-sheet .go {
  color: var(--sq-accent) !important;
  font-weight: 600;
  text-decoration: none;
  display: inline-block;
  margin-top: 8px;
}
.sq-phrase-sheet .by {
  color: var(--sq-faint) !important;
  font-size: 11.5px;
  margin-top: 12px;
}
.sq-phrase-sheet hr {
  border: none;
  border-top: 1px solid var(--sq-border);
  margin: 14px 0;
}
.sq-back-more {
  margin: 12px 0 6px;
  border-radius: 11px;
  border: 1px solid var(--sq-border);
  background: var(--sq-surface-2);
  overflow: hidden;
}
.sq-back-more > summary {
  list-style: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 12px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--sq-muted);
  cursor: pointer;
  user-select: none;
  transition: background-color 0.14s ease, color 0.14s ease;
}
.sq-back-more > summary::-webkit-details-marker {
  display: none;
}
.sq-back-more > summary:hover {
  color: var(--sq-accent);
  background: var(--sq-accent-soft);
}
.sq-back-more .sq-chev {
  display: inline-block;
  transition: transform 0.16s ease;
}
.sq-back-more[open] .sq-chev {
  transform: rotate(180deg);
}
.sq-back-more-body {
  padding: 2px 12px 10px;
  border-top: 1px dashed var(--sq-border);
}
.sq-back-more-body .section {
  padding: 9px 0 !important;
}
.sq-back-more-body .en-def {
  border-top: none !important;
  margin-top: 0 !important;
  padding-top: 2px !important;
}
.sq-char-bar {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 5px;
  margin-top: 8px;
}
.sq-char-chip,
.fancy button.sq-char-chip {
  appearance: none !important;
  -webkit-appearance: none !important;
  background: var(--sq-surface-2) !important;
  color: var(--sq-text) !important;
  border: 1px solid var(--sq-border) !important;
  border-radius: 7px !important;
  padding: 3px 9px !important;
  font-size: 13px !important;
  font-weight: 600 !important;
  cursor: pointer;
}
.sq-char-chip:hover,
.fancy button.sq-char-chip:hover {
  border-color: var(--sq-accent) !important;
  background: var(--sq-accent-soft) !important;
  color: var(--sq-accent) !important;
}
.sq-back-sheet[data-word-dir="rtl"] .back-word,
.sq-back-sheet[data-word-dir="rtl"] .ex-en,
.sq-phrase-sheet[data-word-dir="rtl"] .en,
.sq-phrase-sheet[data-word-dir="rtl"] .line {
  direction: rtl;
  unicode-bidi: isolate;
}
.sq-back-sheet[data-word-dir="ltr"] .back-word,
.sq-back-sheet[data-word-dir="ltr"] .ex-en,
.sq-phrase-sheet[data-word-dir="ltr"] .en,
.sq-phrase-sheet[data-word-dir="ltr"] .line {
  direction: ltr;
  unicode-bidi: isolate;
}
@media (max-width: 600px) {
  .sq-back-sheet,
  .sq-phrase-sheet {
    padding: 14px 16px 12px !important;
    overflow-wrap: break-word;
  }
  .sq-back-sheet .back-word {
    font-size: 25px !important;
  }
  .sq-phrase-sheet .en {
    font-size: 21px !important;
  }
  .sq-phrase-sheet .mean {
    font-size: 17px !important;
  }
}
</style>
"""


def inject_front_ui(
    card_html: str,
    word: str,
    phonetic_us: str,
    phonetic_uk: str,
    meaning_cn_html: str,
    example_en: str,
    syllables: list[dict],
    cfg: dict,
    stats: dict,
    lang: str = "en",
    local_audio_file: str = "",
    has_card_audio_override: bool | None = None,
) -> str:
    """Render unified single-stage Front card UI or upgraded off/listen mode card."""
    mode = cfg.get("mode", "syllable")
    prompt = context_prompt(example_en,word) if mode=="context" else ""
    if mode=="context" and not prompt:
        mode="syllable"
    if mode not in ("syllable", "blind", "context", "shadow", "listen", "off"):
        mode = "syllable"
    eff_lang = lang if lang in languages.SUPPORTED_LANGS else "en"
    word_dir = "rtl" if eff_lang == "ar" else "ltr"
    has_card_audio = has_card_audio_override if has_card_audio_override is not None else ("[anki:play:" in card_html)
    q_word = urllib.parse.quote(word.strip())
    local_af = str(local_audio_file or "").strip()
    tts_cmd = (
        f"sequoia:play_media:{urllib.parse.quote(local_af)}"
        if local_af
        else f"sequoia:speak_sentence:{eff_lang}:{q_word}"
    )
    lenient_accents = bool(cfg.get("lenient_accents", True))


    event = f"sequoia:question:{int(cfg['_question_epoch'])}:" if "_question_epoch" in cfg else "sequoia:"
    switcher = app_theme.render_mode_controls(
        mode, review=True, smart=bool(cfg.get("_smart_active")),
        reason=cfg.get("_smart_reason", "") if mode == cfg.get("mode") else "",
    )
    if mode == "off":
        sound = ""
        if not has_card_audio:
            sound = (f'<button type="button" class="sq-audio-chip" onclick="pycmd(\'{tts_cmd}\')">'
                     + html.escape(i18n.tr("context_sound")) + '</button>')
        pill = (
            _SHARED_CARD_CSS
            + _FRONT_CSS
            + '<div class="sq-off-bar">'
            + '<div class="sq-seg">' + switcher + '</div>' + sound + '</div>'
        )
        if sound and local_af and cfg.get("_auto_local_audio") and cfg.get("_question_epoch"):
            pill += """<script>(() => {
              const btn = document.querySelector('.sq-off-bar .sq-audio-chip');
              setTimeout(() => { if (btn?.isConnected) btn.click(); }, 180);
            })();</script>"""
        return pill + card_html

    # Keep raw card HTML hidden so [anki:play:q:0] audio remains intact without double UI
    hidden_raw = f'<div class="sq-raw-hidden" aria-hidden="true">{card_html}</div>'

    if mode == "listen":
        masked_sent = mask_sentence_text(example_en, word) if example_en else ""
        sent_toggle = (
            '<button class="sq-ghost-btn" type="button" onclick="var el=document.getElementById(\'sq-listen-sent\'); el.style.display = el.style.display === \'none\' ? \'block\' : \'none\';">'
            + html.escape(i18n.tr("wa_cloze_btn"))
            + "</button>"
            f'<div id="sq-listen-sent" class="sq-sentence-quote" style="display:none;">{masked_sent}</div>'
            if masked_sent
            else ""
        )
        replay_cmd = f"pycmd('{event}replay')" if has_card_audio else f"pycmd('{tts_cmd}')"
        listen_tts_js = (
            "<script>(function(){"
            "if(window._sqPhrKey){document.removeEventListener('keydown',window._sqPhrKey);window._sqPhrKey=null;}"
            f"var cmd='{tts_cmd}';"
            "window._sqPhrKey=function(e){"
            "var b=document.getElementById('sq-panel');"
            "if(!b||!document.body.contains(b))return;"
            "var tag=(e.target&&e.target.tagName)?e.target.tagName:'';"
            "if(tag==='INPUT'||tag==='TEXTAREA')return;"
            "if(e.ctrlKey||e.altKey||e.metaKey)return;"
            "if(e.key==='r'||e.key==='R'){e.preventDefault();if(window.pycmd)pycmd(cmd);}"
            "};"
            "document.addEventListener('keydown',window._sqPhrKey);"
            + ("const panel=document.getElementById('sq-panel');setTimeout(function(){if(panel?.isConnected&&window.pycmd)pycmd(cmd);},130);"
               if cfg.get("_auto_local_audio", True) else "")
            + "})();</script>"
            if not has_card_audio
            else ""
        )
        listen_html = f"""
{_SHARED_CARD_CSS}
{_FRONT_CSS}
<div class="sq-stage" id="sq-panel">
  <div class="sq-topbar">
    <div class="sq-seg">
      {switcher}
    </div>
    <div class="sq-tools">
      <button class="sq-icon-btn" type="button" onclick="pycmd('sequoia:open_settings')">⚙</button>
    </div>
  </div>
  <div class="sq-listen-hero">
    <button type="button" class="sq-listen-btn" onclick="{replay_cmd}">🎧</button>
    <div class="sq-listen-title">{html.escape(i18n.tr("card_listen_title"))}</div>
    <div class="sq-listen-sub">{html.escape(i18n.tr("card_listen_sub"))}</div>
    {sent_toggle}
    <div class="sq-actions-row">
      <button class="sq-ghost-btn" type="button" onclick="{replay_cmd}">{html.escape(i18n.tr("card_listen_replay"))}</button>
      <button class="sq-ghost-btn" type="button" onclick="pycmd('{event}ans')">{html.escape(i18n.tr("card_listen_flip"))}</button>
    </div>
  </div>
  <div class="sq-footer">
    <details class="sq-kbd-fold">
      <summary>{html.escape(i18n.tr("card_kbd_lbl"))}</summary>
      <div class="sq-kbd-list">
        <kbd class="sq-kbd">Space</kbd> / <kbd class="sq-kbd">R</kbd> / <kbd class="sq-kbd">Ctrl+Shift+S</kbd>
      </div>
    </details>
  </div>
  {listen_tts_js}
</div>
"""
        return listen_html + hidden_raw

    hint_active = " active" if cfg.get("show_meaning_hint", True) else ""
    lang_meta = languages.get_lang_meta(eff_lang)

    phon_parts = []
    if phonetic_us:
        p_prefix = i18n.tr("br_us") if eff_lang == "en" else ""
        phon_parts.append(f"{html.escape(p_prefix)}/{html.escape(phonetic_us)}/")
    if phonetic_uk:
        p_prefix_uk = i18n.tr("br_uk") if eff_lang == "en" else ""
        phon_parts.append(f"{html.escape(p_prefix_uk)}/{html.escape(phonetic_uk)}/")
    lang_tag_html = (
        f'<span style="font-size:11px;padding:1px 6px;border-radius:999px;background:var(--sq-accent-soft);color:var(--sq-accent);font-weight:700;">{html.escape(lang_meta["short"])}</span>'
        if eff_lang != "en"
        else ""
    )
    phon_str = " · ".join(phon_parts) or (
        html.escape(i18n.tr("wa_replay_tip"))
        if (has_card_audio or bool(local_af))
        else html.escape(f"{lang_meta['name']} · {i18n.tr('wa_online_audio')}")
    )

    meaning_block = ""
    meaning_inner = sanitize_meaning_html(meaning_cn_html)
    if cfg.get("show_meaning_hint", True) and meaning_inner:
        meaning_block = f'<div class="sq-meaning-card">{meaning_inner}</div>'

    sentence_block = ""
    if example_en:
        sentence_block = f'<div class="sq-sentence-quote" dir="{word_dir}">{mask_sentence_text(example_en, word)}</div>'

    syl_count = sum(1 for t in syllables if not t.get("is_sep"))
    letter_count = sum(len(t["text"]) for t in syllables if not t.get("is_sep"))
    tiles_cls = "sq-tiles-wrap sq-tiles-compact" if letter_count >= 13 else "sq-tiles-wrap"
    meta_caption = (
        f'<div class="sq-meta-caption">{html.escape(i18n.tr("card_meta_syl_let", s=syl_count, l=letter_count))}</div>'
        if mode in ("syllable", "shadow")
        else f'<div class="sq-meta-caption">{html.escape(i18n.tr("card_meta_blind"))}</div>'
    )

    if mode == "context":
        sentence_block = ""
        phon_str = html.escape(i18n.tr("context_sound"))
        meta_caption = ""
        meaning_block = (f'<div class="sq-sentence-quote" dir="{word_dir}" style="margin:4px auto;font-size:1.16em;line-height:1.7">{prompt}</div>'
                         + meaning_block)
    elif cfg.get("_context_fallback"):
        meta_caption = '<div class="sq-meta-caption">'+html.escape(i18n.tr("mode_context_desc"))+'</div>'
    spec_chars = list(languages.get_special_chars(eff_lang))
    char_btns_list: list[str] = []
    if eff_lang in ("es", "fr", "de"):
        low_w = word.lower()
        relevant = [ch for ch in spec_chars if ch in low_w]
        show_chars = relevant if relevant else spec_chars[:8]
        if relevant:
            char_btns_list = [
                f'<button type="button" class="sq-char-chip" data-ch="{html.escape(ch, quote=True)}" onclick="window._sqTypeChar && window._sqTypeChar(this.dataset.ch)">{html.escape(ch)}</button>'
                for ch in show_chars
            ]
    elif eff_lang == "ru":
        ru_word_chars: list[str] = []
        for ch in word.lower():
            if "а" <= ch <= "я" or ch == "ё":
                if ch not in ru_word_chars:
                    ru_word_chars.append(ch)
        if ru_word_chars:
            for ch in spec_chars:
                if ch in ("ё", "й", "ь", "ъ") and ch not in ru_word_chars:
                    ru_word_chars.append(ch)
            char_btns_list = [
                f'<button type="button" class="sq-char-chip" data-ch="{html.escape(ch, quote=True)}" onclick="window._sqTypeChar && window._sqTypeChar(this.dataset.ch)">{html.escape(ch)}</button>'
                for ch in ru_word_chars[:12]
            ]
    elif eff_lang == "ar":
        rel_ar = [ch for ch in spec_chars if ch in word]
        show_ar = rel_ar if rel_ar else spec_chars[:8]
        if show_ar:
            char_btns_list = [
                f'<button type="button" class="sq-char-chip" data-ch="{html.escape(ch, quote=True)}" onclick="window._sqTypeChar && window._sqTypeChar(this.dataset.ch)">{html.escape(ch)}</button>'
                for ch in show_ar
            ]
    char_bar_html = f'<div class="sq-char-bar" id="sq-char-bar">{"".join(char_btns_list)}</div>' if char_btns_list else ""

    payload = _safe_json(
        {
            "word": word,
            "lang": eff_lang,
            "mode": mode,
            "syllables": syllables,
            "hasCardAudio": has_card_audio,
            "autoAudio": bool(cfg.get("_auto_local_audio", True)),
            "ttsCmd": tts_cmd,
            "lenientAccents": lenient_accents,
            "errors": {k:i18n.tr(f"err_{k}") for k in ("drop","add","swap","sub")},
            "requireCorrection": bool(cfg.get("require_correction", True)),
            "priorError": bool(cfg.get("_retry_redraw")),
            "autoFlipOnPass": bool(cfg.get("auto_flip_on_pass", True)),
            "soundEffects": bool(cfg.get("sound_effects", True)),
            "i18n": {
                "imeWarn": i18n.tr("wa_js_ime_warn"),
                "corrRetry": i18n.tr("wa_js_corr_retry"),
                "passOk": i18n.tr("wa_js_pass"),
                "corrDone": i18n.tr("wa_js_corr_done"),
                "blindPass": i18n.tr("wa_js_blind_pass"),
                "blindCorr": i18n.tr("wa_js_blind_corr"),
                "syl": i18n.tr("wa_js_syl"),
                "typo": i18n.tr("wa_js_typo"),
            },
        }
    )

    input_block = (
        f'<input type="text" id="typeans" class="sq-hidden-input" dir="{word_dir}" autocomplete="off" autocorrect="off" autocapitalize="off" spellcheck="false" />'
        if mode not in ("blind","context")
        else '<div class="sq-blind-wrap">'
        f'<input type="text" id="typeans" class="sq-blind-input" dir="{word_dir}" placeholder="{html.escape(i18n.tr("mode_context_name" if mode=="context" else "card_blind_ph"))}" autocomplete="off" autocorrect="off" autocapitalize="off" spellcheck="false" />'
        f'<div id="sq-blind-diff" class="sq-diff-box" dir="{word_dir}" style="display:none;"></div>'
        "</div>"
    )

    peek_btn = (
        f'<button class="sq-ghost-btn" id="sq-peek-btn" type="button" onclick="window._sqPeek && window._sqPeek()">{html.escape(i18n.tr("card_btn_peek"))}</button>'
        if mode != "shadow"
        else ""
    )

    if mode == "shadow" and cfg.get("_guided_recall"):
        peek_btn = (
            '<button class="sq-ghost-btn" id="sq-recall" type="button" aria-pressed="false" '
            f'data-hide="{html.escape(i18n.tr("recall_hide"))}" data-show="{html.escape(i18n.tr("recall_show"))}">'
            f'{html.escape(i18n.tr("recall_hide"))}</button>'
        )

    stage_html = f"""
{_SHARED_CARD_CSS}
{_FRONT_CSS}
<div class="sq-stage" id="sq-panel">
  <div class="sq-progress-track"><div class="sq-progress-fill" id="sq-progress"></div></div>

  <div class="sq-topbar">
    <div class="sq-seg">
      {switcher}
    </div>
    <div class="sq-tools">
      <button class="sq-icon-btn{hint_active}" type="button" onclick="pycmd('sequoia:toggle_hint')">{html.escape(i18n.tr("card_hint_toggle"))}</button>
      <button class="sq-icon-btn" type="button" onclick="pycmd('sequoia:open_settings')">⚙</button>
    </div>
  </div>

  <div class="sq-hero">
    <button type="button" class="sq-audio-chip" id="sq-audio-btn" onclick="window._sqReplay && window._sqReplay()">
      <span>🔊</span>{lang_tag_html}<span>{phon_str}</span>
    </button>

    {meaning_block}

    <div class="sq-info-slot" id="sq-info-slot" data-context="{int(mode=='context')}">
      {meta_caption}
      <div id="sq-shadow-word" class="sq-shadow-word" dir="{word_dir}"></div>
    </div>

    <div id="sq-tiles" class="{tiles_cls}" dir="{word_dir}" style="display:none;"></div>
    {input_block}
    {char_bar_html}

    <div class="sq-actions-row">
      <button class="sq-ghost-btn" type="button" onclick="window._sqHint && window._sqHint()">{html.escape(i18n.tr("card_btn_hint1"))}</button>
      {peek_btn}
      <button type="button" class="sq-ghost-btn" id="sq-retry" hidden>{html.escape(i18n.tr("retry_here"))}</button>
      <button class="sq-ghost-btn" id="sq-skip" type="button">{html.escape(i18n.tr("card_btn_skip").replace(" (Space)", ""))}</button>
    </div>

    <div id="sq-pending" hidden>
      <span role="status">{html.escape(i18n.tr("spell_pending"))}</span>
      <button class="sq-ghost-btn" id="sq-confirm-reveal" type="button">{html.escape(i18n.tr("spell_reveal"))}{(" · " + html.escape(i18n.tr("spell_again"))) if cfg.get("spelling_grade", True) else ""}</button>
    </div>
    <div id="sq-banner" class="sq-banner"></div>
    {sentence_block}
  </div>

  <div class="sq-footer">
    <details class="sq-kbd-fold">
      <summary>{html.escape(i18n.tr("card_kbd_lbl"))}</summary>
      <div class="sq-kbd-list">
        <kbd class="sq-kbd">Tab</kbd> · <kbd class="sq-kbd">F1</kbd> · <kbd class="sq-kbd">Space</kbd> · <kbd class="sq-kbd">Ctrl+Shift+S</kbd>
      </div>
    </details>
  </div>
</div>

<script id="sequoia-front-js">
(function() {{
  const CFG = {payload};
  const input = document.getElementById("typeans");
  const tilesEl = document.getElementById("sq-tiles");
  const shadowEl = document.getElementById("sq-shadow-word");
  const infoSlotEl = document.getElementById("sq-info-slot");
  const bannerEl = document.getElementById("sq-banner");
  const panelEl = document.getElementById("sq-panel");
  const progressEl = document.getElementById("sq-progress");
  const audioBtn = document.getElementById("sq-audio-btn");
  const blindDiffEl = document.getElementById("sq-blind-diff");
  if (!input || !panelEl) return;

  let soundEnabled = CFG.soundEffects;
  let audioCtx = null;
  function playTone(freq, dur, type) {{
    if (!soundEnabled) return;
    try {{
      audioCtx = audioCtx || new (window.AudioContext || window.webkitAudioContext)();
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.type = type || "sine";
      osc.frequency.value = freq;
      gain.gain.setValueAtTime(0.05, audioCtx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + dur);
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      osc.start();
      osc.stop(audioCtx.currentTime + dur);
    }} catch (e) {{}}
  }}
  function playPassChime() {{
    playTone(587.33, 0.10, "sine");
    setTimeout(() => playTone(880, 0.16, "sine"), 80);
  }}

  window._sqToggleSound = function() {{
    soundEnabled = !soundEnabled;
  }};

  let replayRequested = false;
  window._sqReplay = function() {{
    if (!panelEl.isConnected) return;
    replayRequested = true;
    if (audioBtn) {{
      audioBtn.classList.add("sq-pulse");
      setTimeout(() => audioBtn.classList.remove("sq-pulse"), 260);
    }}
    if (CFG.hasCardAudio) {{
      pycmd("{event}replay");
    }} else {{
      pycmd(CFG.ttsCmd || ("sequoia:speak_sentence:" + (CFG.lang || "en") + ":" + encodeURIComponent(CFG.word || "")));
    }}
    if (!panelEl.querySelector("select:focus")) input.focus();
  }};

  if (CFG.autoAudio && !CFG.hasCardAudio && CFG.mode !== "context") {{
    setTimeout(() => {{
      if (panelEl.isConnected && !replayRequested && !isPassed && !hadMistake) pycmd(CFG.ttsCmd || ("sequoia:speak_sentence:" + (CFG.lang || "en") + ":" + encodeURIComponent(CFG.word || "")));
    }}, 150);
  }}

  function stripToLetters(s) {{
    const cleaned = (s || "").normalize("NFC").replace(/[\\u0300\\u0301\\u064B-\\u065F\\u0670\\u0640]/g, "");
    try {{
      return cleaned.replace(/[^\\p{{L}}]/gu, "");
    }} catch (err) {{
      return cleaned.replace(/[^A-Za-zÀ-ÖØ-öø-ÿЀ-ӿ\\u0600-\\u06FF\\u3040-\\u30FF\\u4E00-\\u9FFF\\uAC00-\\uD7AF]/g, "");
    }}
  }}

  function isSingleLetter(k) {{
    if (!k || k.length !== 1) return false;
    try {{
      return /^\\p{{L}}$/u.test(k);
    }} catch (err) {{
      return /^[A-Za-zÀ-ÖØ-öø-ÿЀ-ӿ\\u0600-\\u06FF\\u3040-\\u30FF\\u4E00-\\u9FFF\\uAC00-\\uD7AF]$/.test(k);
    }}
  }}

  function normMatch(s) {{
    var str = (s || "").normalize("NFC").toLowerCase();
    if (CFG.lang === "ar") {{
      str = str.replace(/[\\u064B-\\u065F\\u0670\\u0640]/g, "");
      if (CFG.lenientAccents) {{
        str = str.replace(/[أإآ]/g, "ا").replace(/ة/g, "ه").replace(/ى/g, "ي");
      }}
    }} else if (CFG.lang === "zh" || CFG.lang === "ja" || CFG.lang === "ko") {{
      if (str.normalize) str = str.normalize("NFKC");
    }} else if (CFG.lenientAccents) {{
      if (CFG.lang === "ru") {{
        str = str.replace(/ё/g, "е");
      }} else {{
        str = str.replace(/ß/g, "ss").replace(/œ/g, "oe").replace(/æ/g, "ae");
        if (str.normalize) str = str.normalize("NFKD").replace(/[\\u0300-\\u036f]/g, "");
      }}
    }}
    return stripToLetters(str);
  }}

  function spellingDiff(got, exp, errors=[]) {{
    // Align graphemes so an omission does not mark the whole suffix wrong.
    const seg = typeof Intl !== "undefined" && Intl.Segmenter
      ? new Intl.Segmenter(undefined, {{granularity:"grapheme"}}) : null;
    const split = s => seg ? Array.from(seg.segment(s), x => x.segment) : Array.from(s);
    const span = (cls, value) => value ? '<span class="sq-diff-' + cls + '">' + escHtml(value) + '</span>' : "";
    if (got.length > 256 || exp.length > 256) return span("fix", exp);
    const a = split(got), b = split(exp);
    let i = a.length, j = b.length;
    const d = Array.from({{length:i+1}}, (_, r) => Array.from({{length:j+1}}, (_, c) => r+c));
    for (let r=1; r<=i; r++) {{
      for (let c=1; c<=j; c++) {{
        d[r][c] = Math.min(d[r-1][c]+1, d[r][c-1]+1, d[r-1][c-1]+Number(a[r-1]!==b[c-1]));
        if (r>1 && c>1 && a[r-2]===b[c-1] && a[r-1]===b[c-2])
          d[r][c] = Math.min(d[r][c], d[r-2][c-2]+1);
      }}
    }}
    const out = [];
    while (i || j) {{
      if (i && j && a[i-1]===b[j-1]) {{
        out.push(span("ok", b[--j]));
        i--;
      }} else if (i>1 && j>1 && a[i-2]===b[j-1] && a[i-1]===b[j-2] && d[i][j]===d[i-2][j-2]+1) {{
        errors.push("swap");
        out.push(span("bad", a.slice(i-2,i).join("")) + span("fix", b.slice(j-2,j).join("")));
        i-=2; j-=2;
      }} else if (i && j && d[i][j]===d[i-1][j-1]+1) {{
        errors.push("sub");
        out.push(span("bad", a[--i]) + span("fix", b[--j]));
      }} else if (i && d[i][j]===d[i-1][j]+1) {{
        errors.push("add");
        out.push(span("bad", a[--i]));
      }} else {{
        errors.push("drop");
        out.push(span("fix", b[--j]));
      }}
    }}
    return out.reverse().join("");
  }}

  function charMatches(rawCh, expectedCh) {{
    if (!rawCh || !expectedCh) return false;
    if (rawCh.toLowerCase() === expectedCh.toLowerCase()) return true;
    if (!CFG.lenientAccents) return false;
    var nr = normMatch(rawCh);
    var ne = normMatch(expectedCh);
    if (!nr || !ne) return false;
    if (nr === ne) return true;
    return nr.length === 1 && ne.length > 1 && ne.charAt(0) === nr;
  }}

  let round = 1;
  let hadMistake = CFG.priorError;
  let mistakeMarked = false;
  let usedHint = false;
  let isPassed = false;
  let isResetting = false;
  let peekTimer = null;
  const retry = panelEl.querySelector("#sq-retry");
  const pending = panelEl.querySelector("#sq-pending");
  function dismissPending() {{ pending.hidden = true; }}
  function askReveal() {{
    if (isPassed) {{ pycmd("{event}ans"); return; }}
    pending.hidden = false;
    input.focus();
    pending.scrollIntoView({{block:"nearest"}});
  }}
  panelEl.querySelector("#sq-skip").onclick = askReveal;
  panelEl.querySelector("#sq-confirm-reveal").onclick = () => {{
    if (!pending.hidden && !isPassed) pycmd("{event}reveal");
  }};
  // Native answer button and shortcuts may bypass the input's keydown listener.
  window._sqAskReveal = epoch => {{
    if (panelEl.isConnected && epoch === {int(cfg.get("_question_epoch",0))} && !isComposing) askReveal();
  }};
  input.addEventListener("input", dismissPending);
  // Keep candidate selection inside the IME. Some Windows keyboards omit
  // isComposing on held keys. Allow the default action, but not review shortcuts.
  input.addEventListener("keydown", e => {{
    if ((isComposing || e.isComposing || e.keyCode === 229) &&
        (e.key === "Enter" || e.key === " " || e.key === "Escape")) {{
      e.stopImmediatePropagation();
      return;
    }}
    if (e.key === "Escape") dismissPending();
  }});
  let resultSent = false;
  let effort = 0;
  function noteEffort(cost) {{
    if (resultSent || effort >= 2 || CFG.mode === "shadow") return;
    effort += cost;
    pycmd("{event}effort:" + cost);
  }}

  // Rehearsals belong to the same question. Only a clean first pass can auto-flip.
  function finishAttempt(status) {{
    dismissPending();
    if (!resultSent) {{
      resultSent = true;
      pycmd("{event}result:" + status);
    }}
    retry.hidden = status === "pass";
    window._sqReplay();
    if (status === "pass" && CFG.autoFlipOnPass) {{
      setTimeout(() => {{ if (panelEl.isConnected) pycmd("{event}ans"); }}, 550);
    }}
  }}

  function startRetry() {{
    dismissPending();
    retry.hidden = true;
    round = 2;
    isPassed = false;
    input.readOnly = false;
    input.value = "";
    setProgress(0);
    setBanner("", "");
    if (blindDiffEl) blindDiffEl.style.display = "none";
    if (CFG.mode !== "shadow") {{
      clearTimeout(peekTimer);
      shadowEl.classList.remove("visible");
      if (infoSlotEl) infoSlotEl.classList.remove("peeking");
    }}
    input.focus();
  }}
  // Do not let held keys or a second reviewer shortcut skip the correction.
  input.addEventListener("keydown", e => {{
    if (e.key === "Enter" || e.key === " ") {{
      e.stopPropagation();
      if (e.repeat && !e.isComposing && (e.key === "Enter" || isPassed || !input.value || isResetting)) {{ e.preventDefault(); e.stopImmediatePropagation(); }}
    }}
  }});

  function markMistakeOnce(reason="sub", typed="", cost=1) {{
    noteEffort(cost);
    hadMistake = true;
    if (!mistakeMarked) {{
      mistakeMarked = true;
      pycmd("{event}mark_mistake:"+reason+":"+encodeURIComponent(typed.length<=40?typed:""));
    }}
  }}

  function setBanner(cls, text) {{
    bannerEl.className = "sq-banner " + cls;
    bannerEl.textContent = text;
  }}

  function setProgress(ratio) {{
    if (progressEl) {{
      progressEl.style.width = Math.max(0, Math.min(100, ratio * 100)) + "%";
    }}
  }}

  function renderColoredSyllablesHtml() {{
    if (CFG.lang === "ar") return '<bdi dir="rtl">' + escHtml(CFG.word) + '</bdi>';
    let sylIdx = 0;
    let firstInWord = true;
    const chunks = [];
    for (const tok of CFG.syllables) {{
      if (tok.is_sep) {{
        const t = tok.text.trim();
        if (t) {{
          const escSep = t.replace(/&/g,"&amp;").replace(/</g,"&lt;");
          chunks.push(`<span class="sq-syl-dot"> ${{escSep}} </span>`);
        }} else {{
          chunks.push('<span class="sq-syl-dot">&nbsp;&nbsp;</span>');
        }}
        firstInWord = true;
        continue;
      }}
      if (!firstInWord) {{
        chunks.push('<span class="sq-syl-dot"> · </span>');
      }}
      firstInWord = false;
      const cls = "sq-shadow-syl-" + (sylIdx % 4);
      sylIdx++;
      const esc = tok.text.replace(/&/g,"&amp;").replace(/</g,"&lt;");
      chunks.push(`<span class="${{cls}}">${{esc}}</span>`);
    }}
    return chunks.join("");
  }}

  function showPeek(ms) {{
    shadowEl.innerHTML = renderColoredSyllablesHtml();
    shadowEl.classList.add("visible");
    if (infoSlotEl) infoSlotEl.classList.add("peeking");
    if (peekTimer) clearTimeout(peekTimer);
    if (ms && CFG.mode !== "shadow") {{
      peekTimer = setTimeout(() => {{
        if (!isPassed) {{
          shadowEl.classList.remove("visible");
          if (infoSlotEl) infoSlotEl.classList.remove("peeking");
        }}
      }}, ms);
    }}
  }}

  window._sqPeek = function() {{
    if (isPassed) return;
    noteEffort(2);
    usedHint = true;
    showPeek(1500);
    input.focus();
  }};

  if (CFG.mode === "shadow") {{
    showPeek(0);
    const recall = panelEl.querySelector("#sq-recall");
    if (recall) recall.addEventListener("click", () => {{
      const hidden = panelEl.classList.toggle("sq-recalling");
      shadowEl.classList.toggle("visible", !hidden);
      shadowEl.setAttribute("aria-hidden", String(hidden));
      infoSlotEl.classList.toggle("peeking", !hidden);
      recall.textContent = hidden ? recall.dataset.show : recall.dataset.hide;
      recall.setAttribute("aria-pressed", String(hidden));
      input.focus();
    }});
  }}

  // Clean up prior document-level listeners across cards (prevents leak)
  if (window._sqAltDown) document.removeEventListener("keydown", window._sqAltDown);
  if (window._sqAltUp) document.removeEventListener("keyup", window._sqAltUp);
  if (window._sqDocKey) {{
    document.removeEventListener("keydown", window._sqDocKey);
    window._sqDocKey = null;
  }}
  window._sqAltDown = function(e) {{
    if (!document.body.contains(panelEl)) return;
    if (e.target.tagName !== "SELECT" && e.key === "Alt" && CFG.mode !== "shadow" && !isPassed) {{
      e.preventDefault();
      noteEffort(2);
      usedHint = true;
      showPeek(0);
    }}
  }};
  window._sqAltUp = function(e) {{
    if (!document.body.contains(panelEl)) return;
    if (e.target.tagName !== "SELECT" && e.key === "Alt" && CFG.mode !== "shadow" && !isPassed) {{
      e.preventDefault();
      shadowEl.classList.remove("visible");
      if (infoSlotEl) infoSlotEl.classList.remove("peeking");
      try {{ input.focus(); }} catch (err) {{}}
    }}
  }};
  document.addEventListener("keydown", window._sqAltDown);
  document.addEventListener("keyup", window._sqAltUp);

  const kbdFold = panelEl.querySelector("details.sq-kbd-fold");
  if (kbdFold) {{
    kbdFold.addEventListener("toggle", () => {{
      setTimeout(() => {{ try {{ input.focus(); }} catch (err) {{}} }}, 0);
    }});
  }}

  function escHtml(s) {{
    return String(s || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }}

  let isComposing = false;
  let justComposed = false;
  input.addEventListener("compositionstart", () => {{
    isComposing = true;
    justComposed = false;
    if (!isPassed && (CFG.lang === "en")) {{
      setBanner("sq-warn", CFG.i18n.imeWarn);
    }}
  }});
  if (CFG.mode === "blind" || CFG.mode === "context") {{
    input.addEventListener("compositionend", () => {{
      isComposing = false;
    }});
  }}

  if (CFG.mode === "syllable" || CFG.mode === "shadow") {{
    tilesEl.style.display = "flex";
    const letters = [];
    const tileEls = [];
    const groupMeta = [];

    function buildTiles() {{
      tilesEl.innerHTML = "";
      letters.length = 0;
      tileEls.length = 0;
      groupMeta.length = 0;
      let sylColor = 0;
      let firstSyl = true;

      CFG.syllables.forEach((tok) => {{
        if (tok.is_sep) {{
          const t = tok.text.trim();
          const sep = document.createElement("span");
          sep.className = "sq-sep-tile";
          sep.textContent = t || " ";
          if (!t) sep.style.width = "10px";
          tilesEl.appendChild(sep);
          firstSyl = true;
          return;
        }}
        if (!firstSyl) {{
          const dot = document.createElement("span");
          dot.className = "sq-syl-dot";
          dot.textContent = "·";
          tilesEl.appendChild(dot);
        }}
        firstSyl = false;

        const grp = document.createElement("div");
        grp.className = "sq-syl-group sq-syl-" + (sylColor % 4);
        sylColor++;
        const startIdx = letters.length;

        for (const ch of stripToLetters(tok.text)) {{
          const tile = document.createElement("div");
          tile.className = "sq-tile";
          if (CFG.mode === "shadow") {{
            tile.classList.add("has-ghost");
            tile.innerHTML = `<span class="sq-ghost">${{escHtml(ch)}}</span>`;
          }}
          grp.appendChild(tile);
          letters.push({{ ch: ch, orig: ch }});
          tileEls.push(tile);
        }}
        groupMeta.push({{ el: grp, endIdx: letters.length }});
        tilesEl.appendChild(grp);
      }});
      updateCursor(0);
      setProgress(0);
    }}

    let cursor = 0;
    let typedChars = [];
    let consecErrors = 0;

    let highlighted = -1, doneGroups = 0;
    function updateCursor(idx) {{
      // Each edit only crosses the current tile and adjacent syllable boundaries.
      tileEls[highlighted]?.classList.remove("sq-cur");
      highlighted = isPassed ? -1 : idx;
      tileEls[highlighted]?.classList.add("sq-cur");
      while (doneGroups && groupMeta[doneGroups-1].endIdx > highlighted)
        groupMeta[--doneGroups].el.classList.remove("sq-syl-done");
      while (doneGroups < groupMeta.length && groupMeta[doneGroups].endIdx <= highlighted)
        groupMeta[doneGroups++].el.classList.add("sq-syl-done");
    }}

    function resetTilesForRound2() {{
      isResetting = true;
      cursor = 0;
      typedChars = [];
      consecErrors = 0;
      input.value = "";
      tileEls.forEach((el, i) => {{
        el.className = "sq-tile";
        if (CFG.mode === "shadow") {{
          el.classList.add("has-ghost");
          el.innerHTML = `<span class="sq-ghost">${{escHtml(letters[i].orig)}}</span>`;
        }} else {{
          el.innerHTML = "";
        }}
      }});
      updateCursor(0);
      setProgress(0);
      isResetting = false;
      input.focus();
    }}

    retry.onclick = () => {{
      startRetry();
      resetTilesForRound2();
    }};

    function completeAll() {{
      setProgress(1);
      if (round === 1 && (hadMistake || usedHint) && CFG.requireCorrection && CFG.mode !== "shadow") {{
        round = 2;
        setBanner("sq-warn", CFG.i18n.corrRetry);
        window._sqReplay();
        isResetting = true;
        retry.hidden = false;
        return;
      }}
      isPassed = true;
      tileEls.forEach((el) => {{
        el.classList.remove("sq-cur", "sq-err");
        el.classList.add("sq-pass");
      }});
      updateCursor(-1);
      playPassChime();
      const status = (round === 1 && !hadMistake && !usedHint) ? "pass" : "corrected";
      setBanner("sq-success", status === "pass" ? CFG.i18n.passOk : CFG.i18n.corrDone);
      finishAttempt(status);
    }}

    function processChar(rawCh) {{
      dismissPending();
      if (isPassed || isResetting || cursor >= letters.length) return;
      const expected = letters[cursor].ch;
      if (charMatches(rawCh, expected)) {{
        typedChars.push(expected);
        const el = tileEls[cursor];
        el.classList.remove("sq-err", "sq-cur", "has-ghost");
        el.classList.add("sq-ok");
        el.textContent = expected;
        playTone(660, 0.045, "triangle");
        consecErrors = 0;
        cursor++;
        updateCursor(cursor);
        setProgress(cursor / Math.max(1, letters.length));
        if (cursor >= letters.length) {{
          completeAll();
        }}
      }} else {{
        const el = tileEls[cursor];
        el.classList.remove("sq-err");
        void el.offsetWidth;
        el.classList.add("sq-err");
        playTone(210, 0.08, "sawtooth");
        markMistakeOnce();
        consecErrors++;
        if (consecErrors >= 2) {{
          el.classList.add("has-ghost");
          el.innerHTML = `<span class="sq-ghost">${{escHtml(expected)}}</span>`;
        }}
      }}
    }}

    window._sqHint = function() {{
      if (isPassed || isResetting || cursor >= letters.length) return;
      noteEffort(1);
      usedHint = true;
      processChar(letters[cursor].ch);
      input.value = typedChars.join("");
      input.focus();
    }};

    window._sqTypeChar = function(ch) {{
      if (isPassed || isResetting) return;
      processChar(ch);
      input.value = typedChars.join("");
      input.focus();
    }};

    input.addEventListener("input", () => {{
      if (isComposing || justComposed) return;
      if (isPassed || isResetting) {{
        input.value = typedChars.join("");
        return;
      }}
      const val = input.value;
      const prefix = typedChars.join("");
      if (val.startsWith(prefix) && val.length > prefix.length) {{
        const added = stripToLetters(val.slice(prefix.length));
        for (const ch of added) {{
          processChar(ch);
        }}
      }}
      input.value = typedChars.join("");
    }});

    input.addEventListener("compositionend", (e) => {{
      isComposing = false;
      justComposed = true;
      setTimeout(() => {{ justComposed = false; }}, 0);
      const added = stripToLetters(e.data || "");
      if (!isPassed && !isResetting && added) {{
        for (const ch of added) processChar(ch);
      }}
      input.value = typedChars.join("");
    }});

    function handleNavOrEditKey(e) {{
      if (isComposing || e.isComposing || e.keyCode === 229 || (e.repeat && (e.key === " " || e.key === "Enter"))) return false;
      if (e.key === "Tab") {{
        e.preventDefault();
        window._sqReplay();
        return true;
      }} else if (e.key === "F1") {{
        e.preventDefault();
        window._sqHint();
        return true;
      }} else if (e.key === "Escape") {{
        e.preventDefault();
        if (isResetting) retry.click();
        else if (!isPassed) resetTilesForRound2();
        return true;
      }} else if (e.key === "Backspace") {{
        e.preventDefault();
        if (!isPassed && !isResetting && cursor > 0) {{
          cursor--;
          typedChars.pop();
          const el = tileEls[cursor];
          el.className = "sq-tile";
          if (CFG.mode === "shadow") {{
            el.classList.add("has-ghost");
            el.innerHTML = `<span class="sq-ghost">${{escHtml(letters[cursor].orig)}}</span>`;
          }} else {{
            el.innerHTML = "";
          }}
          updateCursor(cursor);
          setProgress(cursor / Math.max(1, letters.length));
          input.value = typedChars.join("");
        }}
        return true;
      }} else if (e.key === "Enter" || e.key === " ") {{
        e.preventDefault();
        if (isResetting) retry.click();
        else if (e.key === "Enter" || !typedChars.length || isPassed) askReveal();
        return true;
      }}
      return false;
    }}

    input.addEventListener("keydown", (e) => {{
      handleNavOrEditKey(e);
    }});

    // Recover typing/navigation cleanly when hidden #typeans loses focus after clicks or Alt-Tab
    window._sqDocKey = function(e) {{
      if (!document.body.contains(panelEl)) return;
      if (isComposing || e.isComposing || e.keyCode === 229) return;
      if (document.activeElement === input || e.ctrlKey || e.metaKey || e.altKey) return;
      const ae = document.activeElement;
      if (ae && ae.closest("button,summary") && (e.key === "Enter" || e.key === " ")) return;
      if (ae && (ae.tagName === "INPUT" || ae.tagName === "TEXTAREA" || ae.tagName === "SELECT" || ae.isContentEditable)) return;
      if (isSingleLetter(e.key)) {{
        e.preventDefault();
        input.focus();
        processChar(e.key);
        input.value = typedChars.join("");
        return;
      }}
      if (handleNavOrEditKey(e)) {{
        try {{ input.focus(); }} catch (err) {{}}
      }}
    }};
    document.addEventListener("keydown", window._sqDocKey);

    panelEl.addEventListener("click", (e) => {{
      if (!e.target.closest("button,summary,select,label")) input.focus();
    }});
    buildTiles();
  }} else {{
    // Blind dictation and context share the same untimed correction flow.
    retry.onclick = startRetry;
    window._sqTypeChar = function(ch) {{
      if (isPassed) return;
      dismissPending();
      input.value = (input.value || "") + ch;
      input.focus();
    }};

    window._sqHint = function() {{
      if (isPassed) return;
      const cur = stripToLetters(input.value);
      const target = stripToLetters(CFG.word);
      if (cur.length < target.length) {{
        noteEffort(1);
        usedHint = true;
        dismissPending();
        input.value = target.slice(0, cur.length + 1);
      }}
      input.focus();
    }};

    input.addEventListener("keydown", (e) => {{
      if (isComposing || e.isComposing || e.keyCode === 229) return;
      if (e.repeat && ["Enter", " ", "Tab", "F1"].includes(e.key) && (e.key !== " " || isPassed || !input.value)) {{ e.preventDefault(); return; }}
      if (e.key === "Tab") {{
        e.preventDefault();
        window._sqReplay();
      }} else if (e.key === "F1") {{
        e.preventDefault();
        window._sqHint();
      }} else if (e.key === "Enter" || (e.key === " " && (isPassed || input.value.length === 0))) {{
        e.preventDefault();
        if (!isPassed && !input.value.trim() && (hadMistake || round > 1)) {{
          if (!retry.hidden) startRetry();
          else askReveal();
          return;
        }}
        const got = normMatch(input.value.trim());
        if (isPassed || !got) {{
          askReveal();
          return;
        }}
        dismissPending();
        const exp = normMatch(CFG.word.trim());
        if (got === exp) {{
          isPassed = true;
          input.readOnly = true;
          setProgress(1);
          blindDiffEl.style.display = "block";
          blindDiffEl.innerHTML = `<span class="sq-diff-ok">${{escHtml(CFG.word)}}</span>`;
          playPassChime();
          const status = (round === 1 && !hadMistake && !usedHint) ? "pass" : "corrected";
          setBanner("sq-success", status === "pass" ? CFG.i18n.blindPass : CFG.i18n.blindCorr);
          finishAttempt(status);
        }} else {{
          const errors=[];
          const diffHtml = spellingDiff(got, exp, errors);
          const reason=errors[0] || "sub";
          markMistakeOnce(reason,got,errors.length === 1 ? 1 : 2);
          playTone(210, 0.1, "sawtooth");
          round = 2;
          retry.hidden = false;
          blindDiffEl.innerHTML = '<div style="margin-bottom:5px;font-size:21px">' + escHtml(CFG.word) + '</div>' + diffHtml + '<div style="font-size:13px;margin-top:5px;">' + escHtml(CFG.i18n.syl) + renderColoredSyllablesHtml() + '</div>';
          blindDiffEl.style.display = "block";
          setBanner("sq-warn", CFG.errors[reason]+" · "+CFG.i18n.typo);
          window._sqReplay();
          input.value = "";
        }}
      }}
    }});

    window._sqDocKey = function(e) {{
      if (!document.body.contains(panelEl)) return;
      if (isComposing || e.isComposing || e.keyCode === 229) return;
      if (document.activeElement === input || e.ctrlKey || e.metaKey || e.altKey) return;
      const ae = document.activeElement;
      if (ae && ae.closest("button,summary") && (e.key === "Enter" || e.key === " ")) return;
      if (ae && (ae.tagName === "INPUT" || ae.tagName === "TEXTAREA" || ae.tagName === "SELECT" || ae.isContentEditable)) return;
      if (isSingleLetter(e.key)) {{
        e.preventDefault();
        input.focus();
        dismissPending();
        if (!isPassed) input.value = (input.value || "") + e.key;
      }} else if (e.key === "Enter" || e.key === " ") {{
        e.preventDefault();
        if (!e.repeat) askReveal();
      }} else if (e.key === "Tab" || e.key === "F1") {{
        try {{ input.focus(); }} catch (err) {{}}
      }}
    }};
    document.addEventListener("keydown", window._sqDocKey);

    panelEl.addEventListener("click", (e) => {{
      if (!e.target.closest("button,summary,select,label")) input.focus();
    }});
  }}

  setTimeout(() => {{
    if (panelEl.isConnected && !panelEl.querySelector("select:focus")) input.focus();
  }}, 50);
}})();
</script>
"""
    return stage_html + hidden_raw


def _make_speak_btn(sentence: str, label: str | None = None, lang: str = "en") -> str:
    clean = (sentence or "").strip()
    if not clean:
        return ""
    eff_lang = lang if lang in languages.SUPPORTED_LANGS else "en"
    q = urllib.parse.quote(clean)
    btn_lbl = html.escape(label if label is not None else i18n.tr("wa_tts_natural"))
    btn_tip = html.escape(i18n.tr("wa_tts_tip"))
    return f'<button type="button" class="sq-tts-btn" title="{btn_tip}" onclick="pycmd(\'sequoia:speak_sentence:{eff_lang}:{q}\')">{btn_lbl}</button>'


def _find_balanced_div_end(html_str: str, open_idx: int) -> int:
    """Return index immediately after matching </div> for the <div> starting at open_idx."""
    tag_re = re.compile(r"<div\b[^>]*>|</div>", re.I)
    depth = 0
    for m in tag_re.finditer(html_str, open_idx):
        if m.group(0).lower().startswith("</"):
            depth -= 1
            if depth == 0:
                return m.end()
        else:
            depth += 1
    return -1


def _fold_back_secondary_sections(html_str: str) -> str:
    """Fold secondary Back card blocks into a collapsed drawer so small windows need zero scroll."""
    sec_open_re = re.compile(r'<div\s+class="section[^"]*"[^>]*>', re.I)
    label_re = re.compile(r'<div\s+class="section-label"[^>]*>(.*?)</div>', re.I | re.S)
    short_map = {
        "高频搭配": i18n.tr("wa_sec_coll"),
        "四级真题例句": i18n.tr("wa_sec_exam"),
        "真题例句": i18n.tr("wa_sec_exam"),
        "词根 / 助记": i18n.tr("wa_sec_mnem"),
        "词根记忆": i18n.tr("wa_sec_mnem"),
        "同根词": i18n.tr("wa_sec_fam"),
    }
    keep_label_map = {
        "释义": i18n.tr("wa_sec_mean"),
        "核心释义": i18n.tr("wa_sec_mean"),
    }

    folded_blocks: list[str] = []
    fold_labels: list[str] = []
    out_parts: list[str] = []
    pos = 0
    last_kept_end = -1

    while pos < len(html_str):
        m = sec_open_re.search(html_str, pos)
        if not m:
            break
        start = m.start()
        end = _find_balanced_div_end(html_str, start)
        if end < 0:
            break

        block = html_str[start:end]
        lm = label_re.search(block)
        lbl = re.sub(r"<[^>]+>", "", lm.group(1)).strip() if lm else ""

        if lbl in short_map:
            out_parts.append(html_str[pos:start])
            loc_lbl = short_map[lbl]
            if lm and i18n.get_lang() not in ("zh_CN", "zh_TW"):
                block = block[: lm.start(1)] + html.escape(loc_lbl) + block[lm.end(1) :]
            folded_blocks.append(block)
            if loc_lbl not in fold_labels:
                fold_labels.append(loc_lbl)
        else:
            if lbl == "释义":
                en_m = re.search(r'<div\s+class="en-def"[^>]*>', block, re.I)
                if en_m:
                    en_start = en_m.start()
                    en_end = _find_balanced_div_end(block, en_start)
                    if en_end > en_start:
                        en_block = block[en_start:en_end]
                        en_txt = re.sub(r"<[^>]+>", "", en_block).strip()
                        block = block[:en_start] + block[en_end:]
                        if en_txt:
                            en_def_lbl = i18n.tr("wa_sec_en_def")
                            folded_blocks.append(
                                f'<div class="section"><div class="section-label">{html.escape(en_def_lbl)}</div>{en_block}</div>'
                            )
                            if en_def_lbl not in fold_labels:
                                fold_labels.append(en_def_lbl)
            if lbl in keep_label_map and lm and i18n.get_lang() not in ("zh_CN", "zh_TW"):
                lm2 = label_re.search(block)
                if lm2:
                    block = block[: lm2.start(1)] + html.escape(keep_label_map[lbl]) + block[lm2.end(1) :]
            out_parts.append(html_str[pos:start])
            out_parts.append(block)
            last_kept_end = sum(len(p) for p in out_parts)
        pos = end

    out_parts.append(html_str[pos:])
    rebuilt = "".join(out_parts)
    if not folded_blocks:
        return html_str

    drawer = (
        '<details class="sq-back-more">'
        f'<summary>{html.escape(i18n.tr("wa_more_details"))} ({html.escape(" · ".join(fold_labels))}) <span class="sq-chev">▾</span></summary>'
        f'<div class="sq-back-more-body">{"".join(folded_blocks)}</div>'
        "</details>"
    )
    if last_kept_end >= 0:
        return rebuilt[:last_kept_end] + drawer + rebuilt[last_kept_end:]
    return rebuilt + drawer


def _render_localized_gloss_block(
    localized_meaning: str = "",
    localized_example_tr: str = "",
    localized_lang_label: str = "",
) -> str:
    lm = str(localized_meaning or "").strip()
    le = str(localized_example_tr or "").strip()
    if not lm and not le:
        return ""
    lang_lbl = str(localized_lang_label or i18n.get_lang_display_name(i18n.get_study_lang())).strip()
    badge_title = i18n.tr("wa_loc_badge")
    badge = html.escape(f"{badge_title} · {lang_lbl}" if lang_lbl else badge_title)
    parts = [f'<div class="sq-loc-badge">{badge}</div>']
    if lm:
        parts.append(f'<div class="sq-loc-mean">{html.escape(lm)}</div>')
    if le:
        parts.append(f'<div class="sq-loc-ex">{html.escape(le)}</div>')
    return f'<div class="sq-loc-gloss">{"".join(parts)}</div>'


def inject_back_ui(
    card_html: str,
    word: str,
    syllables: list[dict],
    last_result: str | None,
    cfg: dict,
    example_en: str = "",
    lang: str = "en",
    local_audio_file: str = "",
    has_card_audio_override: bool | None = None,
    localized_meaning: str = "",
    localized_example_tr: str = "",
    localized_lang_label: str = "",
) -> str:
    """Render cohesive editorial Back card with colored syllable chips, natural TTS & highlights."""
    highlighted = highlight_word_in_back(card_html, word)
    if example_en:
        tts_btn = _make_speak_btn(example_en, lang=lang)
        if tts_btn:
            highlighted = re.sub(
                r'(<div\s+class="ex-en"[^>]*>.*?)(</div>)',
                rf"\1 {tts_btn}\2",
                highlighted,
                count=1,
                flags=re.I | re.S,
            )

    if cfg.get("fold_back_details", True):
        highlighted = _fold_back_secondary_sections(highlighted)

    show_syl = cfg.get("show_syllables_on_back", True)
    eff_lang = lang if lang in languages.SUPPORTED_LANGS else "en"
    word_dir = "rtl" if eff_lang == "ar" else "ltr"
    has_back_card_audio = has_card_audio_override if has_card_audio_override is not None else ("[anki:play:" in card_html)
    local_af_back = str(local_audio_file or "").strip()
    needs_back_tts = bool((word or local_af_back) and not has_back_card_audio)

    bar = ""
    if show_syl or last_result or needs_back_tts:
        chips: list[str] = []
        syl_idx = 0
        for tok in syllables:
            if tok.get("is_sep"):
                t = tok["text"].strip()
                if t:
                    chips.append(f'<span style="color:var(--sq-faint);">{html.escape(t)}</span>')
            else:
                cls = f"sq-back-chip sq-chip-{syl_idx % 4}"
                syl_idx += 1
                chips.append(f'<span class="{cls}">{html.escape(tok["text"])}</span>')

        syl_part = (
            f'<div class="sq-back-syls"><span>{html.escape(i18n.tr("card_back_syl"))}</span>'
            f'<span dir="{word_dir}" style="display:inline-flex;flex-wrap:wrap;gap:5px;align-items:center;">'
            + "".join(chips)
            + "</span></div>"
            if show_syl and chips
            else ""
        )

        badges: list[str] = []
        if needs_back_tts:
            if local_af_back:
                q_af = urllib.parse.quote(local_af_back)
                btn_tip = html.escape(i18n.tr("wa_replay_tip"))
                tts_word_btn = f'<button type="button" class="sq-tts-btn" title="{btn_tip}" onclick="pycmd(\'sequoia:play_media:{q_af}\')">🔊</button>'
            else:
                tts_word_btn = _make_speak_btn(word, "🔊", lang=eff_lang)
            if tts_word_btn:
                badges.append(tts_word_btn)
        if last_result == "mastered":
            badges.append(f'<span class="sq-res-badge sq-res-mastered">{html.escape(i18n.tr("card_res_mastered"))}</span>')
        elif last_result == "pass":
            label = i18n.tr("card_res_copy") if cfg.get("mode") == "shadow" else i18n.tr("card_res_pass")
            badges.append(f'<span class="sq-res-badge sq-res-pass">{html.escape(label)}</span>')
        elif last_result == "corrected":
            badges.append(f'<span class="sq-res-badge sq-res-corr">{html.escape(i18n.tr("card_res_corr"))}</span>')
            if not cfg.get("_proposed_grade"):
                badges.append(f'<span class="sq-fsrs-tip">{html.escape(i18n.tr("card_fsrs_tip"))}</span>')

        right_html = f'<div style="display:inline-flex;flex-wrap:wrap;gap:6px;align-items:center;">{"".join(badges)}</div>' if badges else ""
        bar = f'<div class="sq-back-bar">{syl_part}{right_html}</div>'

    if cfg.get("_contrast"):
        peer = cfg["_contrast"]
        gloss = cfg.get("_contrast_gloss", "")
        detail = ""
        if gloss:
            # Only split simple Latin text. Preserve Arabic shaping and combining marks.
            label = html.escape(peer)
            if peer.isascii() and word.isascii() and peer.isalpha() and word.isalpha():
                from difflib import SequenceMatcher
                chunks = []
                for op, left, right, _, _ in SequenceMatcher(None, peer.lower(), word.lower()).get_opcodes():
                    chunk = html.escape(peer[left:right])
                    if chunk:
                        chunks.append(chunk if op == "equal" else f'<strong style="text-decoration:underline">{chunk}</strong>')
                label = "".join(chunks)
            detail = (f'<bdi style="flex-basis:100%;font-size:.9em;overflow-wrap:anywhere">\u2068'
                      f'{label}\u2069 · {html.escape(gloss)}</bdi>')
        bar += (f'<div class="sq-back-bar sq-contrast"><span>{html.escape(i18n.tr("err_confuse"))}</span>'
                f'<span dir="ltr" style="overflow-wrap:anywhere"><s><bdi>{html.escape(cfg["_contrast"])}</bdi></s>'
                f' → <strong><bdi>{html.escape(word)}</bdi></strong></span>{detail}</div>')
    loc_block = _render_localized_gloss_block(
        localized_meaning=localized_meaning,
        localized_example_tr=localized_example_tr,
        localized_lang_label=localized_lang_label,
    )
    m = re.search(r'(<div\s+class="back-header"[^>]*>.*?</div>)', highlighted, flags=re.I | re.S)
    if m and (bar or loc_block):
        idx = m.end()
        body = highlighted[:idx] + bar + loc_block + highlighted[idx:]
    else:
        body = bar + loc_block + highlighted

    return f'{_SHARED_CARD_CSS}{_BACK_CSS}<div class="sq-back-sheet" data-word-dir="{word_dir}">{body}</div>'


def inject_phrase_card_ui(
    card_html: str,
    english: str,
    line_text: str,
    is_answer: bool,
    mode: str = "off",
    lang: str = "en",
    local_audio_file: str = "",
    has_card_audio_override: bool | None = None,
    localized_meaning: str = "",
    localized_lang_label: str = "",
    autoplay: bool = True,
) -> str:
    """Unify phrase/sentence cards with Light/Dark theme, native audio/TTS buttons, and blind-listening."""
    out = card_html
    eff_lang = lang if lang in languages.SUPPORTED_LANGS else "en"
    word_dir = "rtl" if eff_lang == "ar" else "ltr"
    has_card_audio = has_card_audio_override if has_card_audio_override is not None else ("[anki:play:" in card_html)
    local_af = str(local_audio_file or "").strip()
    q_en = urllib.parse.quote(english.strip()) if english else ""
    play_cmd = (
        f"sequoia:play_media:{urllib.parse.quote(local_af)}"
        if local_af
        else f"sequoia:speak_sentence:{eff_lang}:{q_en}"
    )
    speak_lbl = i18n.tr("wa_tts_us") if eff_lang == "en" else i18n.tr("wa_tts_natural")
    btn_en_injected = False
    if english or local_af:
        if local_af:
            btn_tip = html.escape(i18n.tr("wa_replay_tip"))
            btn_en = f'<button type="button" class="sq-tts-btn" title="{btn_tip}" onclick="pycmd(\'{play_cmd}\')">{html.escape(speak_lbl)}</button>'
        else:
            btn_en = _make_speak_btn(english, speak_lbl, lang=eff_lang)
        if btn_en:
            out_new, sub_n = re.subn(
                r'(<div\s+class="en"[^>]*>.*?)(</div>)',
                rf"\1 {btn_en}\2",
                out,
                count=1,
                flags=re.I | re.S,
            )
            if sub_n > 0:
                out = out_new
                btn_en_injected = True
    if is_answer and line_text:
        btn_line = _make_speak_btn(line_text, i18n.tr("wa_tts_natural"), lang=eff_lang)
        if btn_line:
            out = re.sub(
                r'(<div\s+class="line"[^>]*>.*?)(</div>)',
                rf"\1 {btn_line}\2",
                out,
                count=1,
                flags=re.I | re.S,
            )
    if mode == "listen" and not is_answer and (english or local_af):
        replay_js = "pycmd('sequoia:replay')" if has_card_audio else f"pycmd('{play_cmd}')"
        auto_play_line = f"setTimeout(function(){{ if(panel?.isConnected && window.pycmd) pycmd('{play_cmd}'); }}, 120);" if autoplay and not has_card_audio else ""
        key_cmd = "sequoia:replay" if has_card_audio else play_cmd
        key_js = (
            "<script>(function(){"
            "if(window._sqPhrKey){document.removeEventListener('keydown',window._sqPhrKey);}"
            "const panel=document.currentScript.parentElement;"
            "window._sqPhrKey=function(e){if(!panel.isConnected)return;"
            "var b=document.getElementById('sq-phr-audio');"
            "if(!b||!document.body.contains(b))return;"
            "var tag=(e.target&&e.target.tagName)?e.target.tagName:'';"
            "if(tag==='INPUT'||tag==='TEXTAREA')return;"
            "if(e.ctrlKey||e.altKey||e.metaKey)return;"
            "if(e.key==='r'||e.key==='R'){e.preventDefault();if(window.pycmd)pycmd('"
            f"{key_cmd}"
            "');}"
            "};"
            "document.addEventListener('keydown',window._sqPhrKey);"
            f"{auto_play_line}"
            "})();</script>"
        )
        return (
            f"{_SHARED_CARD_CSS}{_FRONT_CSS}{_BACK_CSS}"
            '<div class="sq-stage">'
            '  <div class="sq-hero" style="padding:18px 12px;">'
            f'    <button id="sq-phr-audio" type="button" class="sq-audio-chip" onclick="{replay_js}">'
            f'      <span>🔊</span><span>{html.escape(i18n.tr("wa_phrase_blind"))}</span>'
            '    </button>'
            '    <div style="margin-top:12px;">'
            f'      <button type="button" class="sq-ghost-btn" onclick="var el=document.getElementById(\'sq-phr-reveal\'); el.style.display = el.style.display === \'none\' ? \'block\' : \'none\';">{html.escape(i18n.tr("wa_phrase_reveal"))}</button>'
            '    </div>'
            '  </div>'
            f'  <div id="sq-phr-reveal" class="sq-phrase-sheet" data-word-dir="{word_dir}" style="display:none;margin-top:10px;">{out}</div>'
            f"{key_js}"
            '</div>'
        )
    # Third-party phrase cards lack <div class="en"> — guarantee a clean top audio chip + auto-play when card has no playable audio!
    fallback_top_bar = ""
    fallback_auto_js = ""
    if not btn_en_injected and (english or local_af) and not has_card_audio:
        btn_tip = html.escape(i18n.tr("wa_replay_tip") if local_af else i18n.tr("wa_online_audio"))
        fallback_top_bar = (
            '<div style="display:flex;justify-content:center;margin-bottom:10px;">'
            f'<button id="sq-phr-audio" type="button" class="sq-audio-chip" title="{btn_tip}" onclick="pycmd(\'{play_cmd}\')">'
            f'<span>🔊</span><span>{html.escape(speak_lbl)}</span>'
            '</button></div>'
        )
    if not is_answer and not has_card_audio and (english or local_af):
        fallback_auto_js = (
            "<script>(function(){"
            "if(window._sqPhrKey){document.removeEventListener('keydown',window._sqPhrKey);}"
            f"var cmd='{play_cmd}';"
            "const panel=document.currentScript.parentElement;"
            "window._sqPhrKey=function(e){if(!panel.isConnected)return;"
            "var tag=(e.target&&e.target.tagName)?e.target.tagName:'';"
            "if(tag==='INPUT'||tag==='TEXTAREA')return;"
            "if(e.ctrlKey||e.altKey||e.metaKey)return;"
            "if(e.key==='r'||e.key==='R'){e.preventDefault();if(window.pycmd)pycmd(cmd);}"
            "};"
            "document.addEventListener('keydown',window._sqPhrKey);"
            + ("setTimeout(function(){if(panel.isConnected && window.pycmd)pycmd(cmd);},130);" if autoplay else "")
            + "})();</script>"
        )
    loc_block = (
        _render_localized_gloss_block(
            localized_meaning=localized_meaning,
            localized_lang_label=localized_lang_label,
        )
        if is_answer and localized_meaning
        else ""
    )
    return f'{_SHARED_CARD_CSS}{_FRONT_CSS}{_BACK_CSS}<div class="sq-phrase-sheet" data-word-dir="{word_dir}">{fallback_top_bar}{loc_block}{out}{fallback_auto_js}</div>'
