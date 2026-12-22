"""Browser enhancements: hidden editor by default, 20-word group/mistake filters, slim mastery column, and double-click Word Detail popup."""

from __future__ import annotations

import os
import re
import unicodedata
from typing import Any, Callable, Sequence

from aqt import mw
from aqt.qt import (
    QAction,
    QComboBox,
    QDialog,
    QEvent,
    QFrame,
    QGridLayout,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QObject,
    QProgressBar,
    QPushButton,
    QTimer,
    QVBoxLayout,
    QWidget,
    Qt,
    qconnect,
)

if __package__:
    from . import desk_log as diag
    from . import app_theme, data_store, deck_registry, free_practice, i18n, languages, proficiency, tts_player
else:
    import desk_log as diag
    import app_theme
    import data_store
    import deck_registry
    import free_practice
    import i18n
    import languages
    import proficiency
    import tts_player

COLUMN_KEY = "sq_mastery"

_mix_display_getter: Callable[[], bool] | None = None
_mix_display_setter: Callable[[bool], None] | None = None
_mix_display_fallback: bool = False


def set_mix_display_callbacks(
    getter: Callable[[], bool] | None,
    setter: Callable[[bool], None] | None,
) -> None:
    """Wire Browser mix-display preference persistence to add-on config."""
    global _mix_display_getter, _mix_display_setter
    _mix_display_getter = getter
    _mix_display_setter = setter


def get_mix_display() -> bool:
    """Return True if words, phrases, and sentences should be mixed in Browser sorting (default False)."""
    if _mix_display_getter is not None:
        try:
            return bool(_mix_display_getter())
        except Exception:
            pass
    return bool(_mix_display_fallback)


def set_mix_display(enabled: bool) -> None:
    """Persist whether Browser mixes words, phrases, and sentences together."""
    global _mix_display_fallback
    val = bool(enabled)
    _mix_display_fallback = val
    if _mix_display_setter is not None:
        try:
            _mix_display_setter(val)
        except Exception:
            diag.warn("browser.preferences")


_ABBREV_WORDS = frozenset({"e.g.", "i.e.", "etc.", "vs.", "cf.", "ca.", "al.", "mr.", "mrs.", "ms.", "dr.", "prof.", "st.", "jr.", "sr."})
_TRAILING_CLOSERS = "\"'”’)]}》」』"
_SENTENCE_END_CHARS = frozenset(".?!。？！…—")
_SENTENCE_START_CHARS = frozenset("¿¡")

_CHAR_RANK_CACHE: dict[str, tuple[int, int]] = {" ": (0, 0)}
for _ord_i in range(33, 127):
    _ch_i = chr(_ord_i)
    _lo_i = _ch_i.lower()
    if "a" <= _lo_i <= "z":
        _CHAR_RANK_CACHE[_ch_i] = (1, ord(_lo_i) - 97)
    elif "0" <= _lo_i <= "9":
        _CHAR_RANK_CACHE[_ch_i] = (3, _ord_i)
    else:
        _CHAR_RANK_CACHE[_ch_i] = (4, _ord_i)


def _char_sort_rank(ch: str) -> tuple[int, int]:
    """Rank one character: interior space (0), Latin A-Z incl. accents (1), other letters (2), digits (3), special chars (4)."""
    cached = _CHAR_RANK_CACHE.get(ch)
    if cached is not None:
        return cached
    lo = ch.lower()
    if lo == "ß":
        res = (1, ord("s") - 97)
    else:
        decomp = unicodedata.normalize("NFKD", lo)
        base = "".join(c for c in decomp if not unicodedata.combining(c))
        if base and "a" <= base[0] <= "z":
            res = (1, ord(base[0]) - 97)
        elif lo.isalpha():
            res = (2, ord(lo))
        elif lo.isdigit():
            res = (3, ord(lo))
        else:
            res = (4, ord(lo))
    _CHAR_RANK_CACHE[ch] = res
    return res


def _clean_sort_text(raw: str) -> str:
    txt = _strip_html(raw)
    return re.sub(r"\s+", " ", txt).strip()


def classify_entry_tier(raw_text: str) -> int:
    """Classify an entry into 0=Word (单词), 1=Phrase (词组), or 2=Sentence (短句)."""
    clean = _clean_sort_text(raw_text)
    if not clean:
        return 2
    if clean[0] in _SENTENCE_START_CHARS:
        return 2
    trimmed = clean.rstrip(_TRAILING_CLOSERS).strip()
    if trimmed and trimmed[-1] in _SENTENCE_END_CHARS:
        # Exclude pure single-token abbreviations like "e.g." / "etc."
        if trimmed.lower() not in _ABBREV_WORDS:
            return 2
    tokens = clean.split()
    if len(tokens) <= 1:
        return 0
    return 1


def char_by_char_az_key(raw_text: str) -> tuple[tuple[tuple[int, int], ...], str, str]:
    """Character-by-character A-Z first, then other letters, digits, and special characters."""
    clean = _clean_sort_text(raw_text)
    ranks = tuple(_char_sort_rank(ch) for ch in clean)
    return (ranks, clean.lower(), clean)


def make_browser_sort_key(raw_text: str, mix: bool = False) -> tuple[Any, ...]:
    """Build deterministic Browser sort key (tiered Word->Phrase->Sentence when mix=False, unified when mix=True)."""
    az = char_by_char_az_key(raw_text)
    if mix:
        return (az,)
    return (classify_entry_tier(raw_text), az)


def on_browser_did_search(context: Any) -> None:
    """Re-sort Browser Sort Field results: A-Z then special chars, tiered Word -> Phrase -> Sentence unless mixed."""
    ids = getattr(context, "ids", None)
    if not ids or len(ids) <= 1:
        return
    order = getattr(context, "order", None)
    order_key = getattr(order, "key", None) or (order if isinstance(order, str) else "")
    if order_key != "noteFld":
        return

    browser = getattr(context, "browser", None)
    col = (getattr(browser, "col", None) if browser is not None else None) or (getattr(mw, "col", None) if mw is not None else None)
    if col is None or getattr(col, "db", None) is None:
        return

    tbl = getattr(browser, "table", None) if browser is not None else None
    is_notes = bool(tbl.is_notes_mode()) if (tbl is not None and hasattr(tbl, "is_notes_mode")) else False
    id_list = list(ids)

    try:
        if len(id_list) <= 400:
            id_csv = ",".join(str(int(i)) for i in id_list)
            if is_notes:
                rows = col.db.all(f"SELECT id, sfld FROM notes WHERE id IN ({id_csv})")
            else:
                rows = col.db.all(f"SELECT c.id, n.sfld FROM cards c JOIN notes n ON n.id = c.nid WHERE c.id IN ({id_csv})")
        else:
            if is_notes:
                rows = col.db.all("SELECT id, sfld FROM notes")
            else:
                rows = col.db.all("SELECT c.id, n.sfld FROM cards c JOIN notes n ON n.id = c.nid")
    except Exception:
        return

    sfld_map = {int(r[0]): str(r[1] or "") for r in rows}
    mix = get_mix_display()
    rev = bool(getattr(context, "reverse", False))
    id_list.sort(key=lambda item_id: (make_browser_sort_key(sfld_map.get(int(item_id), ""), mix=mix), int(item_id)), reverse=rev)
    context.ids = id_list


def _install_padded_table_delegate(table_view: Any, table_obj: Any) -> None:
    """Wrap Anki's StatusDelegate so left-aligned table cells (e.g., Sort Field) have clean horizontal breathing room."""
    if table_view is None or getattr(table_view, "_sq_padded_delegate", False):
        return
    try:
        from aqt.browser.table.table import StatusDelegate

        cur_del = table_view.itemDelegate()
        if isinstance(cur_del, StatusDelegate):
            model_ref = getattr(cur_del, "_model", None) or getattr(table_obj, "_model", None)

            class _PaddedStatusDelegate(StatusDelegate):
                def drawDisplay(self, painter: Any, option: Any, rect: Any, text: str) -> None:
                    is_centered = bool(option.displayAlignment & Qt.AlignmentFlag.AlignHCenter)
                    pad_l = 8 if is_centered else 14
                    pad_r = 8 if is_centered else 10
                    if option.direction == Qt.LayoutDirection.RightToLeft:
                        pad_l, pad_r = pad_r, pad_l
                    inner = rect.adjusted(pad_l, 0, -pad_r, 0)
                    if inner.width() < 12:
                        inner = rect
                    super().drawDisplay(painter, option, inner, text)

            browser_ref = getattr(cur_del, "browser", None) or getattr(table_obj, "browser", None)
            if browser_ref is not None and model_ref is not None:
                new_del = _PaddedStatusDelegate(browser_ref, model_ref)
                table_view.setItemDelegate(new_del)
                table_view._sq_padded_delegate = new_del
    except Exception:
        pass


def attach_browser_view_menu(browser: Any) -> None:
    """Add checkable 'Mix Words, Phrases & Sentences' action to Browser's View menu (default OFF)."""
    if browser is None:
        return
    existing = getattr(browser, "_sq_mix_action", None)
    if existing is not None:
        try:
            existing.setText(app_theme.qt_text(i18n.tr("br_view_mix_display")))
            existing.blockSignals(True)
            existing.setChecked(get_mix_display())
            existing.blockSignals(False)
        except RuntimeError:
            pass
        return

    form = getattr(browser, "form", None)
    if form is None:
        return
    view_menu = getattr(form, "menuqt_accel_view", None) or getattr(form, "menuView", None)
    if view_menu is None:
        mb = getattr(form, "menubar", None) or (browser.menuBar() if hasattr(browser, "menuBar") else None)
        if mb is not None and hasattr(mb, "actions"):
            acts = list(mb.actions())
            # Anki Browser menu bar order: Edit(0), View(1), Notes(2), Cards(3), Go(4), Help(5)
            if len(acts) >= 2 and acts[1].menu() is not None:
                view_menu = acts[1].menu()
    if view_menu is None:
        return

    view_menu.addSeparator()
    mix_act = QAction(app_theme.qt_text(i18n.tr("br_view_mix_display")), view_menu)
    mix_act.setCheckable(True)
    mix_act.setChecked(get_mix_display())

    def _on_mix_toggled(checked: bool) -> None:
        set_mix_display(bool(checked))
        try:
            if hasattr(browser, "search"):
                browser.search()
            elif hasattr(browser, "search_for"):
                cur_q = str(getattr(browser, "_lastSearchTxt", "") or "")
                browser.search_for(cur_q)
        except RuntimeError:
            pass
        except Exception:
            pass

    qconnect(mix_act.toggled, _on_mix_toggled)
    view_menu.addAction(mix_act)
    browser._sq_mix_action = mix_act


class _EditorHideFilter(QObject):
    """Block Anki from auto-showing Browser's editor pane unless user toggled 编辑框 on."""

    def __init__(self, browser_ref: Any) -> None:
        super().__init__(browser_ref)
        self._browser = browser_ref
        self._guard = False

    def eventFilter(self, obj: Any, event: Any) -> bool:
        if (
            not self._guard
            and event is not None
            and event.type() in (QEvent.Type.Show, QEvent.Type.ShowToParent)
            and not getattr(self._browser, "_sq_editor_visible", False)
        ):
            self._guard = True
            try:
                if hasattr(obj, "hide"):
                    obj.hide()
            except RuntimeError:
                pass
            finally:
                self._guard = False
            return True
        return super().eventFilter(obj, event)


def on_browser_did_change_row(browser: Any) -> None:
    """Ensure Anki's row-change handler does not reopen a user-hidden editor pane."""
    if browser is None or not getattr(browser, "_sq_enhanced", False):
        return
    if getattr(browser, "_sq_editor_visible", False):
        return
    form = getattr(browser, "form", None)
    if form is None:
        return

    # Refresh sidebar search placeholder & View menu toggle live when user switched language without restarting
    try:
        sb = getattr(browser, "sidebar", None)
        sbar = getattr(sb, "searchBar", None) if sb is not None else None
        if sbar is not None and hasattr(sbar, "setPlaceholderText"):
            sbar.setPlaceholderText(i18n.tr("br_sidebar_filter"))
        mix_act = getattr(browser, "_sq_mix_action", None)
        if mix_act is not None:
            mix_act.setText(app_theme.qt_text(i18n.tr("br_view_mix_display")))
    except Exception:
        pass
    spl = getattr(form, "splitter", None)
    pane = spl.widget(1) if (spl is not None and hasattr(spl, "count") and spl.count() > 1) else getattr(form, "verticalLayoutWidget", None)
    if pane is not None:
        try:
            if pane.isVisible():
                pane.setVisible(False)
        except RuntimeError:
            pass


def _strip_html(raw: str) -> str:
    txt = re.sub(r"<br\s*/?>", "\n", str(raw or ""), flags=re.I)
    txt = re.sub(r"<[^>]+>", "", txt)
    txt = txt.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    return re.sub(r"\n{3,}", "\n\n", txt).strip()


def _extract_audio_filename(raw_audio: str) -> str:
    m = re.search(r"\[sound:([^\]]+)\]", str(raw_audio or ""))
    return m.group(1).strip() if m else ""


def _play_note_audio(col: Any, note: Any, fallback_text: str = "", lang: str = "en") -> None:
    if col is None or note is None:
        return
    media_dir = ""
    try:
        media_dir = col.media.dir() or ""
    except Exception:
        media_dir = ""

    # Scan prioritized named fields first, then ALL fields on the note so third-party foreign audio is never missed
    cand_files: list[str] = []
    for fld in ("Audio", "AudioUS", "AudioUK", "Pronunciation", "Sound", "Front", "Word"):
        if fld in note:
            for m in re.finditer(r"\[sound:([^\]]+)\]", str(note[fld] or ""), re.I):
                fn = os.path.basename(m.group(1).strip())
                if fn and fn not in cand_files:
                    cand_files.append(fn)
    for raw_v in list(getattr(note, "fields", ()) or ()):
        for m in re.finditer(r"\[sound:([^\]]+)\]", str(raw_v or ""), re.I):
            fn = os.path.basename(m.group(1).strip())
            if fn and fn not in cand_files:
                cand_files.append(fn)

    valid_path = ""
    if media_dir:
        for fn in cand_files:
            fp = os.path.join(media_dir, fn)
            if tts_player.is_valid_local_audio(fp):
                valid_path = fp
                break

    tts_player.play_local_or_tts(mw, file_path=valid_path, fallback_text=fallback_text, lang=lang)


_NATIVE_COL_LABELS: dict[str, str] = {
    "noteFld": "br_col_sort_field",
    "template": "br_col_card_template",
    "cardDue": "br_col_due",
    "deck": "br_col_deck",
    "noteTags": "br_col_tags",
    "note": "br_col_notetype",
    "cardIvl": "br_col_ivl",
    "cardEase": "br_col_ease",
    "cardLapses": "br_col_lapses",
    "cardReps": "br_col_reps",
}
_NEW_DUE_RE = re.compile(
    r"^(?:新卡片|新卡|New|Neu|Nouvelle|Новая|新規|새 카드|Nueva|جديدة)\s*#(\d+)$"
)


def on_browser_did_fetch_columns(columns: dict[str, Any]) -> None:
    """Register compact mastery column and localize Anki's Rust column headers live."""
    try:
        from anki.search_pb2 import BrowserColumns
        from aqt.browser import Column

        for col_k, tr_k in _NATIVE_COL_LABELS.items():
            existing = columns.get(col_k)
            if existing is not None:
                lbl = i18n.tr(tr_k)
                try:
                    existing.cards_mode_label = lbl
                    existing.notes_mode_label = lbl
                except Exception:
                    pass

        columns[COLUMN_KEY] = Column(
            key=COLUMN_KEY,
            cards_mode_label=i18n.tr("br_col_mastery"),
            notes_mode_label=i18n.tr("br_col_mastery"),
            sorting_cards=BrowserColumns.SORTING_NONE,
            sorting_notes=BrowserColumns.SORTING_NONE,
            alignment=BrowserColumns.ALIGNMENT_CENTER,
            uses_cell_font=True,
        )
    except Exception:
        pass


def on_browser_did_fetch_row(
    card_or_note_id: Any,
    is_note: bool,
    row: Any,
    columns: Sequence[str],
    col_override: Any = None,
) -> None:
    """Populate mastery cell concisely and localize New #N due text live after language switch."""
    try:
        col_list = list(columns)
    except Exception:
        return

    if "cardDue" in col_list:
        try:
            due_idx = col_list.index("cardDue")
            raw_due = str(row.cells[due_idx].text or "")
            m_new = _NEW_DUE_RE.match(raw_due.strip())
            if m_new:
                row.cells[due_idx].text = i18n.tr("br_due_new_fmt", n=m_new.group(1))
        except Exception:
            pass

    if COLUMN_KEY not in col_list:
        return
    idx = col_list.index(COLUMN_KEY)

    col = col_override if col_override is not None else (getattr(mw, "col", None) if mw is not None else None)
    if col is None:
        return

    info = proficiency.evaluate_card_or_note(col, int(card_or_note_id), is_note=bool(is_note))
    if info is None:
        txt = "—"
    elif info.get("is_studied"):
        txt = f"{int(info.get('composite', 0))}%"
    else:
        txt = i18n.tr("br_unstudied")
    try:
        row.cells[idx].text = txt
    except Exception:
        diag.warn("browser.mastery")


def build_word_detail_dialog(
    col: Any,
    card: Any = None,
    note: Any = None,
    parent: Any = None,
    mistake_tag: str = "拼写易错",
    on_open_editor: Callable[[], None] | None = None,
    on_changed_cb: Callable[[], None] | None = None,
) -> QDialog:
    """Build clean popup showing Word 3D mastery (Reading/Spelling/Listening/Composite), FSRS stats, and meaning."""
    if isinstance(card, int) and card > 0 and col is not None:
        try:
            card = col.get_card(card)
        except Exception:
            card = None
    if isinstance(note, int) and note > 0 and col is not None:
        try:
            note = col.get_note(note)
        except Exception:
            note = None
    if note is None and card is not None:
        try:
            note = card.note()
        except Exception:
            note = None
    if card is None and note is not None:
        try:
            cards = note.cards()
            card = cards[0] if cards else None
        except Exception:
            card = None

    item_id = int(card.id) if card is not None else (int(note.id) if note is not None else 0)
    info = proficiency.evaluate_card_or_note(col, item_id, is_note=(card is None))
    if info is None:
        word_title = i18n.tr("br_det_fallback_word")
        if note is not None:
            for k in ("Word", "English", "正面", "文字"):
                if k in note and (note[k] or "").strip():
                    word_title = _strip_html(note[k])
                    break
        info = {
            "word": word_title,
            "is_studied": False,
            "is_phrase": False,
            "reading": 0,
            "spelling": 0,
            "listening": 0,
            "composite": 0,
            "fsrs_s": 0.0,
            "fsrs_d": 5.0,
            "ivl": 0,
            "lapses": 0,
            "obs_r": 0,
            "obs_s": 0,
            "obs_l": 0,
        }

    is_phrase = bool(info.get("is_phrase"))
    is_studied = bool(info.get("is_studied"))
    clean_tag = (mistake_tag or "拼写易错").strip()
    has_mistake = bool(note is not None and clean_tag and note.has_tag(clean_tag))

    dlg = QDialog(parent)
    dlg.setWindowTitle(i18n.tr("br_det_title", word=info["word"]))
    dlg.setMinimumWidth(470)
    dlg.resize(505, 450)
    if i18n.is_rtl():
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app_theme.apply_dialog_theme(dlg)

    root = QVBoxLayout(dlg)
    root.setContentsMargins(16, 15, 16, 14)
    root.setSpacing(10)

    # Header card: Word + Language pill + Status badge
    det_lang = str(info.get("lang") or languages.resolve_card_language(col, card=card, note=note, primary_text=str(info.get("word") or "")))
    head_row = QHBoxLayout()
    head_row.setSpacing(8)
    title_lbl = QLabel(str(info["word"]), dlg)
    title_lbl.setStyleSheet("font-size: 21px; font-weight: 700;")
    title_lbl.setWordWrap(True)
    head_row.addWidget(title_lbl, 1)

    if det_lang != "en":
        lang_pill = QLabel(languages.get_lang_meta(det_lang)["name"], dlg)
        lang_pill.setObjectName("sqPillBadge")
        head_row.addWidget(lang_pill)

    badge_txt = i18n.tr("br_det_comp", v=int(info["composite"])) if is_studied else i18n.tr("br_det_unstudied")
    badge_lbl = QLabel(badge_txt, dlg)
    badge_lbl.setObjectName("sqPillBadge")
    head_row.addWidget(badge_lbl)
    root.addLayout(head_row)

    phon_parts: list[str] = []
    flds_ext = deck_registry.extract_note_fields(note) if note is not None else {}
    if note is not None:
        pus = _strip_html(note["PhoneticUS"]) if "PhoneticUS" in note else str(flds_ext.get("phonetic_us") or "")
        puk = _strip_html(note["PhoneticUK"]) if "PhoneticUK" in note else str(flds_ext.get("phonetic_uk") or "")
        if pus.strip():
            phon_parts.append(f"{i18n.tr('br_us') if det_lang == 'en' else ''}/{pus.strip()}/")
        if puk.strip():
            phon_parts.append(f"{i18n.tr('br_uk') if det_lang == 'en' else ''}/{puk.strip()}/")
    phon_row = QHBoxLayout()
    phon_row.setSpacing(8)
    phon_lbl = QLabel("  ".join(phon_parts), dlg)
    phon_lbl.setObjectName("sqDlgSub")
    if phon_parts:
        phon_row.addWidget(phon_lbl)
    play_btn = QPushButton(app_theme.qt_text(i18n.tr("br_det_speak")), dlg)
    play_btn.setObjectName("sqSoftBtn")
    play_btn.setAutoDefault(False)
    qconnect(play_btn.clicked, lambda: _play_note_audio(col, note, fallback_text=str(info["word"]), lang=det_lang))
    phon_row.addWidget(play_btn)
    phon_row.addStretch(1)
    root.addLayout(phon_row)

    # 3D Mastery card
    prof_card = QFrame(dlg)
    prof_card.setObjectName("sqCard")
    pf_lay = QVBoxLayout(prof_card)
    pf_lay.setContentsMargins(14, 11, 14, 11)
    pf_lay.setSpacing(8)
    pf_title = QLabel(i18n.tr("br_det_sec_skills"), prof_card)
    pf_title.setObjectName("sqSecTitle")
    pf_lay.addWidget(pf_title)

    pf_grid = QGridLayout()
    pf_grid.setHorizontalSpacing(14)
    pf_grid.setVerticalSpacing(7)
    if is_phrase:
        dim_specs = (
            (i18n.tr("prof_comp"), int(info.get("composite", 0))),
            (i18n.tr("prof_listen"), int(info.get("listening", 0))),
        )
    else:
        dim_specs = (
            (i18n.tr("prof_comp"), int(info.get("composite", 0))),
            (i18n.tr("prof_read"), int(info.get("reading", 0))),
            (i18n.tr("prof_spell"), int(info.get("spelling", 0))),
            (i18n.tr("prof_listen"), int(info.get("listening", 0))),
        )
    for d_i, (d_lbl, d_val) in enumerate(dim_specs):
        cell_l = QVBoxLayout()
        cell_l.setSpacing(3)
        top_h = QHBoxLayout()
        lbl_w = QLabel(d_lbl, prof_card)
        val_w = QLabel(f"{d_val}%", prof_card)
        val_w.setObjectName("sqSecTitle")
        top_h.addWidget(lbl_w)
        top_h.addStretch(1)
        top_h.addWidget(val_w)
        pbar = QProgressBar(prof_card)
        pbar.setRange(0, 100)
        pbar.setValue(max(0, min(100, d_val)))
        pbar.setTextVisible(False)
        pbar.setMaximumHeight(6)
        cell_l.addLayout(top_h)
        cell_l.addWidget(pbar)
        pf_grid.addLayout(cell_l, d_i // 2, d_i % 2)
    pf_lay.addLayout(pf_grid)

    if is_studied:
        obs_str = (
            i18n.tr("br_det_revs", n=int(info["obs_l"]))
            if is_phrase
            else i18n.tr("br_det_obs", r=int(info["obs_r"]), s=int(info["obs_s"]), l=int(info["obs_l"]))
        )
        meta_txt = i18n.tr(
            "br_det_fsrs_line",
            stab=info["fsrs_s"],
            diff=info["fsrs_d"],
            ivl=int(info["ivl"]),
            extra=obs_str,
        )
    else:
        meta_txt = i18n.tr("br_det_new_hint")
    meta_lbl = QLabel(meta_txt, prof_card)
    meta_lbl.setObjectName("sqDlgSub")
    meta_lbl.setWordWrap(True)
    pf_lay.addWidget(meta_lbl)

    weak_axes = list(info.get("weak_axes") or [])
    if is_studied and not is_phrase and weak_axes:
        ax_names = {
            "reading": i18n.tr("prof_read_s"),
            "spelling": i18n.tr("prof_spell_s"),
            "listening": i18n.tr("prof_listen_s"),
        }
        ax_err_keys = {"reading": "err_r", "spelling": "err_s", "listening": "err_l"}
        parts_w: list[str] = []
        for ax in weak_axes:
            nm = ax_names.get(ax, ax)
            ec = int(info.get(ax_err_keys.get(ax, ""), 0) or 0)
            parts_w.append(f"{nm}{i18n.tr('br_det_streak', n=ec)}" if ec >= 2 else nm)
        weak_lbl = QLabel(i18n.tr("br_det_weak_line", dims=", ".join(parts_w), streak=""), prof_card)
        weak_lbl.setStyleSheet(f"color: {app_theme.status_color('warn')}; font-size: 12px; font-weight: 600;")
        weak_lbl.setWordWrap(True)
        pf_lay.addWidget(weak_lbl)
    root.addWidget(prof_card)

    # Meaning & Example card
    mean_card = QFrame(dlg)
    mean_card.setObjectName("sqCard")
    mc_lay = QVBoxLayout(mean_card)
    mc_lay.setContentsMargins(14, 11, 14, 11)
    mc_lay.setSpacing(6)
    mc_title = QLabel(i18n.tr("br_det_sec_mean"), mean_card)
    mc_title.setObjectName("sqSecTitle")
    mc_lay.addWidget(mc_title)

    body_lines: list[str] = []
    if note is not None:
        sl = i18n.get_study_lang()
        base_sl = i18n.ui_lang_to_base_lang(sl)
        raw_m_plain = _strip_html(str(flds_ext.get("meaning_cn") or ""))
        raw_ex_plain = _strip_html(str(flds_ext.get("example_cn") or ""))
        word_k = str(flds_ext.get("word") or flds_ext.get("english") or "").strip()
        ex_en_k = str(flds_ext.get("example_en") or "")
        sh_det = data_store.compute_gloss_hash(word_k, raw_m_plain, ex_en_k)
        cached_g = data_store.get_cached_gloss(int(getattr(note, "id", 0) or 0), sl, src_hash=sh_det, mw_ref=mw)
        loc_m = str((cached_g or {}).get("meaning") or "").strip()
        loc_ex = str((cached_g or {}).get("example_tr") or "").strip()
        if is_phrase:
            orig_m = _strip_html(note["Meaning"]) if "Meaning" in note else raw_m_plain
            if loc_m:
                body_lines.append(loc_m)
                if orig_m and orig_m != loc_m:
                    body_lines.append(orig_m)
            elif orig_m:
                body_lines.append(orig_m)
            if "Line" in note and _strip_html(note["Line"]):
                body_lines.append(i18n.tr("br_det_orig", text=_strip_html(note["Line"])))
            if "Tip" in note and _strip_html(note["Tip"]):
                body_lines.append(i18n.tr("br_det_note", text=_strip_html(note["Tip"])))
        else:
            mcn = _strip_html(note["MeaningCN"]) if "MeaningCN" in note else raw_m_plain
            men = _strip_html(note["MeaningEN"]) if "MeaningEN" in note else _strip_html(str(flds_ext.get("meaning_en") or ""))
            if loc_m:
                body_lines.append(loc_m)
                if mcn and mcn != loc_m:
                    body_lines.append(mcn)
                if men and men != loc_m and men != mcn:
                    body_lines.append(men)
            elif base_sl == "en" and men and (not mcn or not languages.text_matches_study_lang(mcn, "en_US")):
                body_lines.append(men)
                if mcn and mcn != men:
                    body_lines.append(mcn)
            else:
                if mcn:
                    body_lines.append(mcn)
                if men and men != mcn:
                    body_lines.append(men)
            ex_en = _strip_html(note["ExampleEn"]) if "ExampleEn" in note else str(flds_ext.get("example_en") or "")
            ex_cn = _strip_html(note["ExampleCN"]) if "ExampleCN" in note else raw_ex_plain
            if ex_en:
                body_lines.append("\n" + i18n.tr("br_det_ex", text=ex_en))
            if loc_ex:
                body_lines.append(loc_ex)
                if ex_cn and ex_cn != loc_ex:
                    body_lines.append(ex_cn)
            elif ex_cn:
                body_lines.append(ex_cn)
    if not body_lines:
        body_lines.append(i18n.tr("br_det_no_extra"))
    mean_lbl = QLabel("\n".join(body_lines), mean_card)
    mean_lbl.setWordWrap(True)
    mc_lay.addWidget(mean_lbl)
    root.addWidget(mean_card, 1)

    # Footer buttons
    foot = QHBoxLayout()
    foot.setSpacing(8)
    mistake_btn = QPushButton(app_theme.qt_text(i18n.tr("br_det_rem_err") if has_mistake else i18n.tr("br_det_add_err")), dlg)
    mistake_btn.setObjectName("sqSoftBtn")
    mistake_btn.setVisible(note is not None and bool(clean_tag))

    def _toggle_mistake() -> None:
        nonlocal has_mistake
        if col is None or note is None or not clean_tag:
            return
        try:
            if note.has_tag(clean_tag):
                note.remove_tag(clean_tag)
                has_mistake = False
                mistake_btn.setText(app_theme.qt_text(i18n.tr("br_det_add_err")))
                app_theme.show_toast(i18n.tr("br_det_toast_rem"), period=1600, kind="info", parent=dlg)
            else:
                note.add_tag(clean_tag)
                has_mistake = True
                mistake_btn.setText(app_theme.qt_text(i18n.tr("br_det_rem_err")))
                app_theme.show_toast(i18n.tr("br_det_toast_add", tag=clean_tag), period=1600, kind="success", parent=dlg)
            col.update_note(note)
            if on_changed_cb is not None:
                on_changed_cb()
        except Exception:
            diag.warn("browser.update_note", error=True)

    qconnect(mistake_btn.clicked, _toggle_mistake)
    foot.addWidget(mistake_btn)

    edit_btn = QPushButton(app_theme.qt_text(i18n.tr("br_det_open_ed")), dlg)
    edit_btn.setObjectName("sqGhostBtn")
    edit_btn.setVisible(on_open_editor is not None)
    if on_open_editor is not None:
        qconnect(edit_btn.clicked, lambda: (dlg.accept(), on_open_editor()))
        foot.addWidget(edit_btn)

    foot.addStretch(1)
    close_btn = QPushButton(app_theme.qt_text(i18n.tr("common_close")), dlg)
    close_btn.setObjectName("sqGhostBtn")
    qconnect(close_btn.clicked, dlg.accept)
    foot.addWidget(close_btn)
    root.addLayout(foot)

    for b in dlg.findChildren(QPushButton):
        b.setAutoDefault(False)
        b.setDefault(False)

    dlg._sq_detail = {  # type: ignore[attr-defined]
        "info": info,
        "badge_lbl": badge_lbl,
        "mistake_btn": mistake_btn,
        "edit_btn": edit_btn,
        "close_btn": close_btn,
        "toggle_mistake": _toggle_mistake,
    }
    return dlg


def _duplicate_batches(col, decks, batch_size=300):
    """Yield between reads. Return one representative card per distinct note, by deck language."""
    import unicodedata
    roots = {d["name"]: d["lang"] for d in decks if d.get("lang")}
    langs = {int(d["id"]): roots.get(d["name"].split("::", 1)[0]) for d in col.decks.all()}
    words, _, basic = proficiency._get_model_field_maps(col)
    fields = {**basic, **words}
    seen = {}
    cursor = 0
    while True:
        rows = col.db.all(
            "select c.id,c.nid,case when c.odid>0 then c.odid else c.did end,n.mid,n.flds "
            "from cards c join notes n on n.id=c.nid where c.id>? order by c.id limit ?",
            cursor, batch_size)
        if not rows:
            break
        cursor = rows[-1][0]
        for cid, nid, did, mid, raw in rows:
            lang = langs.get(did)
            if not lang or mid not in fields:
                continue
            idx = fields[mid]
            parts = raw.split("\x1f", idx+1)
            if idx >= len(parts) or len(parts[idx]) > 4096:
                continue
            term, _ipa = deck_registry._extract_primary_and_inline_ipa(parts[idx])
            if not term or len(term) > 100 or not any(c.isalpha() for c in term):
                continue
            if mid in basic and len(term.split()) > 5:
                continue
            key = (lang, unicodedata.normalize("NFC", term).lower())
            seen.setdefault(key, {}).setdefault(nid, cid)
        yield
    return [(f"{lang.upper()} · {term} × {len(notes)}", list(notes.values()))
            for (lang, term), notes in sorted((k,v) for k,v in seen.items() if len(v)>1)]


def attach_browser_enhancements(browser: Any, mistake_tag: str = "拼写易错") -> None:
    """Attach default-hidden editor toggle, deck/20-word-group/mistake quick filters, and double-click detail popup."""
    if browser is None or getattr(browser, "_sq_enhanced", False):
        return
    browser._sq_enhanced = True
    browser._sq_editor_visible = False

    col = getattr(browser, "col", None) or (getattr(mw, "col", None) if mw is not None else None)
    form = getattr(browser, "form", None)
    if form is None:
        return

    # Refresh sidebar search placeholder & View menu toggle live when user switched language without restarting
    try:
        sb = getattr(browser, "sidebar", None)
        sbar = getattr(sb, "searchBar", None) if sb is not None else None
        if sbar is not None and hasattr(sbar, "setPlaceholderText"):
            sbar.setPlaceholderText(i18n.tr("br_sidebar_filter"))
        mix_act = getattr(browser, "_sq_mix_action", None)
        if mix_act is not None:
            mix_act.setText(app_theme.qt_text(i18n.tr("br_view_mix_display")))
    except Exception:
        pass

    clean_tag = (mistake_tag or "拼写易错").strip() or "拼写易错"
    editor_widget = getattr(form, "verticalLayoutWidget", None)
    splitter = getattr(form, "splitter", None)
    left_layout = getattr(form, "verticalLayout_2", None)
    table_view = getattr(form, "tableView", None)

    def _table_row_count() -> int:
        tbl = getattr(browser, "table", None)
        mdl = getattr(tbl, "_model", None) if tbl is not None else None
        if mdl is None:
            return 0
        try:
            if hasattr(mdl, "len_rows"):
                return int(mdl.len_rows())
            if hasattr(mdl, "rowCount"):
                return int(mdl.rowCount())
        except Exception:
            pass
        return 0

    def _run_search(query: str) -> None:
        if hasattr(browser, "search_for"):
            browser.search_for(query)
        elif hasattr(browser, "search"):
            browser.search(query)

    def _editor_pane() -> Any:
        if splitter is not None and hasattr(splitter, "count") and splitter.count() > 1:
            return splitter.widget(1)
        return editor_widget

    pane = _editor_pane()
    if pane is not None:
        hide_filter = _EditorHideFilter(browser)
        pane.installEventFilter(hide_filter)
        browser._sq_editor_hide_filter = hide_filter

    def _set_editor_visible(visible: bool) -> None:
        try:
            browser._sq_editor_visible = bool(visible)
            target_pane = _editor_pane()
            if not visible:
                if target_pane is not None:
                    target_pane.setVisible(False)
                if editor_widget is not None and editor_widget is not target_pane:
                    editor_widget.setVisible(False)
            else:
                if target_pane is not None:
                    target_pane.setVisible(True)
                if editor_widget is not None and editor_widget is not target_pane:
                    editor_widget.setVisible(True)
                if splitter is not None and hasattr(splitter, "sizes"):
                    sizes = list(splitter.sizes())
                    horiz = splitter.orientation() == Qt.Orientation.Horizontal
                    if len(sizes) >= 2 and sizes[1] < 240:
                        total = sum(sizes) if sum(sizes) > 0 else max(
                            640, (int(browser.width()) - 220) if horiz else int(browser.height())
                        )
                        left_sz = max(320, int(total * 0.56))
                        right_sz = max(260, total - left_sz)
                        splitter.setSizes([left_sz, right_sz])
                tbl = getattr(browser, "table", None)
                note = tbl.get_current_note() if (tbl is not None and hasattr(tbl, "get_current_note")) else None
                if note is None and tbl is not None and _table_row_count() > 0 and hasattr(tbl, "to_first_row"):
                    tbl.to_first_row()
                    note = tbl.get_current_note() if hasattr(tbl, "get_current_note") else None
                if note is None and tbl is not None and hasattr(tbl, "get_current_card"):
                    c_cur = tbl.get_current_card()
                    if c_cur is not None and hasattr(c_cur, "note"):
                        note = c_cur.note()
                ed = getattr(browser, "editor", None)
                if ed is not None:
                    ed_w = getattr(ed, "widget", None)
                    if ed_w is not None:
                        ed_w.setVisible(note is not None)
                    if note is not None and hasattr(ed, "set_note"):
                        ed.set_note(note)
                    ed_web = getattr(ed, "web", None)
                    if ed_web is not None:
                        ed_web.setVisible(True)
                        ed_web.update()
            if hasattr(browser, "_sq_editor_btn"):
                btn = browser._sq_editor_btn
                btn.blockSignals(True)
                btn.setChecked(bool(visible))
                btn.blockSignals(False)
        except RuntimeError:
            return

    def _refresh_mistake_count() -> None:
        if not hasattr(browser, "_sq_mistakes_btn") or col is None or not clean_tag:
            return
        try:
            c = len(col.find_cards(languages.format_tag_search(clean_tag)))
            mb = i18n.tr("set_mistake_book")
            browser._sq_mistakes_btn.setText(app_theme.qt_text(f"{mb} ({c})" if c else mb))
        except Exception:
            diag.warn("browser.mistakes")

    def _open_selected_detail(_idx: Any = None, from_button: bool = False) -> None:
        if col is None:
            return
        table = getattr(browser, "table", None)
        card = table.get_current_card() if (table is not None and hasattr(table, "get_current_card")) else None
        note = table.get_current_note() if (table is not None and hasattr(table, "get_current_note")) else None
        if card is None and note is None:
            if from_button:
                app_theme.show_toast(i18n.tr("br_select_first"), period=1800, kind="info", parent=browser)
            return

        def _on_detail_changed() -> None:
            _refresh_mistake_count()
            if table is not None and hasattr(table, "reset"):
                table.reset()

        dlg = build_word_detail_dialog(
            col,
            card=card,
            note=note,
            parent=browser,
            mistake_tag=clean_tag,
            on_open_editor=lambda: _set_editor_visible(True),
            on_changed_cb=_on_detail_changed,
        )
        app_theme.exec_once(dlg)

    browser._sq_open_detail = _open_selected_detail

    # Auto-enable compact 综合掌握 column cleanly (Anki 26.11: DataModel.active_column_index + _on_column_toggled(checked, col))
    table = getattr(browser, "table", None)
    model = getattr(table, "_model", None) if table is not None else None
    if table is not None and model is not None and hasattr(table, "_on_column_toggled"):
        try:
            is_active = (
                model.active_column_index(COLUMN_KEY) is not None
                if hasattr(model, "active_column_index")
                else False
            )
            if not is_active:
                table._on_column_toggled(True, COLUMN_KEY)
        except Exception:
            pass

    # Single-row quick filter bar above tableView
    bar_widget = QWidget(browser)
    app_theme.apply_dialog_theme(bar_widget)
    bar_lay = QHBoxLayout(bar_widget)
    bar_lay.setContentsMargins(2, 6, 2, 6)
    bar_lay.setSpacing(8)

    # Give Browser main container and table column layout clean breathing room
    try:
        root_lay = getattr(form, "verticalLayout_3", None)
        if root_lay is not None and hasattr(root_lay, "setContentsMargins"):
            root_lay.setContentsMargins(8, 8, 10, 10)
            root_lay.setSpacing(6)
        if left_layout is not None and hasattr(left_layout, "setContentsMargins"):
            left_layout.setContentsMargins(4, 2, 0, 0)
            left_layout.setSpacing(7)
    except Exception:
        pass

    _install_padded_table_delegate(table_view, table)
    attach_browser_view_menu(browser)

    deck_combo = app_theme.tune_combo(QComboBox(bar_widget), min_chars=10)
    deck_combo.setMinimumWidth(145)
    deck_combo.setMaximumWidth(240)
    deck_combo.addItem(i18n.tr("br_all_decks"), 0)
    decks = free_practice.list_practice_decks(col) if col is not None else []
    for d in decks:
        deck_combo.addItem(free_practice.short_deck_label(d["name"]), int(d["id"]))

    duplicate_id = -1
    if decks:
        deck_combo.addItem(i18n.tr("br_duplicates"), duplicate_id)
    group_combo = app_theme.tune_combo(QComboBox(bar_widget), min_chars=10)
    group_combo.setMinimumWidth(145)
    group_combo.setMaximumWidth(240)
    group_combo.addItem(i18n.tr("br_pick_deck_first"), None)
    group_combo.setEnabled(False)

    mistake_cnt = 0
    if col is not None and clean_tag:
        try:
            mistake_cnt = len(col.find_cards(languages.format_tag_search(clean_tag)))
        except Exception:
            mistake_cnt = 0
    mistakes_btn = QPushButton(
        app_theme.qt_text(i18n.tr("set_mistake_book_n", n=mistake_cnt) if mistake_cnt else i18n.tr("set_mistake_book")),
        bar_widget,
    )
    mistakes_btn.setObjectName("sqChipBtn")
    mistakes_btn.setCheckable(True)
    mistakes_btn.setChecked(False)
    mistakes_btn.setAutoDefault(False)
    browser._sq_mistakes_btn = mistakes_btn

    studied_btn = QPushButton(app_theme.qt_text(i18n.tr("br_studied")), bar_widget)
    studied_btn.setObjectName("sqChipBtn")
    studied_btn.setCheckable(True)
    studied_btn.setChecked(False)
    studied_btn.setAutoDefault(False)

    detail_btn = QPushButton(app_theme.qt_text(i18n.tr("br_detail")), bar_widget)
    detail_btn.setObjectName("sqGhostBtn")
    detail_btn.setAutoDefault(False)

    editor_toggle_btn = QPushButton(app_theme.qt_text(i18n.tr("br_editor")), bar_widget)
    editor_toggle_btn.setObjectName("sqChipBtn")
    editor_toggle_btn.setCheckable(True)
    editor_toggle_btn.setChecked(False)
    editor_toggle_btn.setAutoDefault(False)
    browser._sq_editor_btn = editor_toggle_btn

    bar_lay.addWidget(QLabel(i18n.tr("br_filter"), bar_widget))
    bar_lay.addWidget(deck_combo)
    bar_lay.addWidget(group_combo)
    bar_lay.addWidget(mistakes_btn)
    bar_lay.addWidget(studied_btn)
    bar_lay.addStretch(1)
    bar_lay.addWidget(detail_btn)
    bar_lay.addWidget(editor_toggle_btn)

    scan_timer = QTimer(bar_widget)
    scan_timer.setInterval(5)
    scan = None

    def _stop_scan():
        nonlocal scan
        scan_timer.stop()
        scan = None

    def _scan_batch():
        if scan is None or deck_combo.currentData() != duplicate_id:
            _stop_scan()
            return
        try:
            next(scan)
            return
        except StopIteration as done:
            pairs = done.value
        except Exception:
            pairs = None
        _stop_scan()
        group_combo.clear()
        if pairs:
            for label, cards in pairs:
                group_combo.addItem(label, cards)
            group_combo.setEnabled(True)
            _on_group_changed(0)
        else:
            group_combo.addItem(i18n.tr("br_no_duplicates" if pairs == [] else "br_retry"))
            _run_search("cid:0")

    scan_timer.timeout.connect(_scan_batch)

    def _sync_filter_ui(active_chip: str = "", reset_combos: bool = False) -> None:
        mistakes_btn.blockSignals(True)
        mistakes_btn.setChecked(active_chip == "mistakes")
        mistakes_btn.blockSignals(False)
        studied_btn.blockSignals(True)
        studied_btn.setChecked(active_chip == "studied")
        studied_btn.blockSignals(False)
        if reset_combos:
            _stop_scan()
            deck_combo.blockSignals(True)
            deck_combo.setCurrentIndex(0)
            deck_combo.blockSignals(False)
            group_combo.blockSignals(True)
            group_combo.clear()
            group_combo.addItem(i18n.tr("br_pick_deck_first"), None)
            group_combo.setEnabled(False)
            group_combo.blockSignals(False)

    def _adjust_table_columns() -> None:
        if table_view is None or model is None or not hasattr(table_view, "horizontalHeader"):
            return
        try:
            header = table_view.horizontalHeader()
            if header is None:
                return
            header.setStretchLastSection(False)
            header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
            if hasattr(model, "active_column_index"):
                # Let Deck column absorb spare width smoothly while keeping Mastery compact
                stretch_key = None
                for cand_key in ("deck", "noteFld"):
                    c_idx = model.active_column_index(cand_key)
                    if c_idx is not None and c_idx >= 0:
                        stretch_key = cand_key
                        header.setSectionResizeMode(int(c_idx), QHeaderView.ResizeMode.Stretch)
                        break

                col_targets = (
                    ("noteFld", 285),
                    ("template", 118),
                    ("cardDue", 104),
                    (COLUMN_KEY, 86),
                )
                for c_key, target_w in col_targets:
                    if c_key == stretch_key:
                        continue
                    c_idx = model.active_column_index(c_key)
                    if c_idx is not None and c_idx >= 0:
                        table_view.setColumnWidth(int(c_idx), target_w)
        except Exception:
            pass

    def _on_deck_changed(_idx: int) -> None:
        nonlocal scan
        _stop_scan()
        _sync_filter_ui("")
        did = int(deck_combo.currentData() or 0)
        group_combo.blockSignals(True)
        group_combo.clear()
        if did == duplicate_id and col is not None:
            group_combo.addItem(i18n.tr("br_checking"))
            group_combo.setEnabled(False)
            group_combo.blockSignals(False)
            scan = _duplicate_batches(col, decks)
            scan_timer.start()
            return
        if did <= 0 or col is None:
            group_combo.addItem(i18n.tr("br_pick_deck_first"), None)
            group_combo.setEnabled(False)
            group_combo.blockSignals(False)
            if did == 0:
                _run_search("")
            return
        groups = free_practice.get_deck_groups(col, did, group_size=20)
        group_combo.addItem(i18n.tr("br_all_groups"), {"all_did": did})
        for g in groups:
            prev_w = f" · {g['preview']}" if g.get("preview") else ""
            group_combo.addItem(
                i18n.tr("br_group_opt", idx=int(g["index"]), s=int(g["start"]), e=int(g["end"])) + prev_w,
                g["cids"],
            )
        group_combo.setEnabled(True)
        group_combo.blockSignals(False)
        dobj = col.decks.get(did)
        if dobj:
            esc = languages.escape_anki_search_val(str(dobj["name"]))
            _run_search(f'deck:"{esc}"')

    def _on_group_changed(_idx: int) -> None:
        _sync_filter_ui("")
        payload = group_combo.currentData()
        if isinstance(payload, list) and payload:
            _run_search("cid:" + ",".join(str(int(c)) for c in payload))
        elif isinstance(payload, dict) and payload.get("all_did") and col is not None:
            dobj = col.decks.get(int(payload["all_did"]))
            if dobj:
                esc = languages.escape_anki_search_val(str(dobj["name"]))
                _run_search(f'deck:"{esc}"')

    def _on_mistakes_clicked(checked: bool = False) -> None:
        if checked:
            _sync_filter_ui("mistakes", reset_combos=True)
            _run_search(languages.format_tag_search(clean_tag))
        else:
            _sync_filter_ui("", reset_combos=True)
            _run_search("")

    def _on_studied_clicked(checked: bool = False) -> None:
        if checked:
            _sync_filter_ui("studied", reset_combos=True)
            _run_search("-is:new")
        else:
            _sync_filter_ui("", reset_combos=True)
            _run_search("")

    deck_combo.activated.connect(_on_deck_changed)
    group_combo.activated.connect(_on_group_changed)
    qconnect(mistakes_btn.clicked, _on_mistakes_clicked)
    qconnect(studied_btn.clicked, _on_studied_clicked)
    qconnect(detail_btn.clicked, lambda: _open_selected_detail(from_button=True))
    editor_toggle_btn.toggled.connect(_set_editor_visible)

    if left_layout is not None and table_view is not None:
        tv_idx = left_layout.indexOf(table_view)
        if tv_idx >= 0:
            left_layout.insertWidget(tv_idx, bar_widget)
        else:
            left_layout.addWidget(bar_widget)

    if table_view is not None and hasattr(table_view, "doubleClicked"):
        table_view.doubleClicked.connect(_open_selected_detail)

    # A typed query replaces any deck/group chip. Programmatic searches keep their filters.
    search_box = getattr(form, "searchEdit", None)
    if search_box is not None and hasattr(search_box, "lineEdit"):
        line = search_box.lineEdit()
        if line is not None:
            def _cancel_duplicate_search(*_args):
                if deck_combo.currentData() == duplicate_id:
                    _sync_filter_ui(reset_combos=True)

            qconnect(line.textEdited, _cancel_duplicate_search)
            def _sync_typed_search() -> None:
                query = line.text().strip()
                if query.startswith(("deck:", "cid:")):
                    return
                chip = "studied" if query == "-is:new" else ""
                if query == languages.format_tag_search(clean_tag):
                    chip = "mistakes"
                _sync_filter_ui(chip, reset_combos=True)

            qconnect(line.returnPressed, _sync_typed_search)

    def _ensure_initial_listing() -> None:
        try:
            _set_editor_visible(bool(getattr(browser, "_sq_editor_visible", False)))
            cur_search = str(getattr(browser, "_lastSearchTxt", "") or "").strip()
            row_cnt = _table_row_count()
            if cur_search in ("deck:current", 'deck:"current"') or (
                row_cnt == 0 and (not cur_search or cur_search.startswith("deck:"))
            ):
                _run_search("")
            elif clean_tag and cur_search in (f"tag:{clean_tag}", languages.format_tag_search(clean_tag)):
                _sync_filter_ui("mistakes", reset_combos=True)
            elif cur_search == "-is:new":
                _sync_filter_ui("studied", reset_combos=True)
            _adjust_table_columns()
            tbl = getattr(browser, "table", None)
            if tbl is not None and _table_row_count() > 0:
                cur_note = tbl.get_current_note() if hasattr(tbl, "get_current_note") else None
                if cur_note is None and hasattr(tbl, "to_first_row"):
                    tbl.to_first_row()
        except RuntimeError:
            return

    # Hide right-side editor pane by default and ensure Browser shows all words cleanly on open
    _set_editor_visible(False)
    QTimer.singleShot(0, _ensure_initial_listing)
    QTimer.singleShot(40, _adjust_table_columns)

    browser._sq_bar = {
        "widget": bar_widget,
        "deck_combo": deck_combo,
        "group_combo": group_combo,
        "mistakes_btn": mistakes_btn,
        "studied_btn": studied_btn,
        "detail_btn": detail_btn,
        "editor_toggle_btn": editor_toggle_btn,
        "set_editor_visible": _set_editor_visible,
        "ensure_initial_listing": _ensure_initial_listing,
        "adjust_table_columns": _adjust_table_columns,
        "sync_filter_ui": _sync_filter_ui,
        "open_detail": _open_selected_detail,
        "on_deck_changed": _on_deck_changed,
        "on_group_changed": _on_group_changed,
    }


def on_browser_context_menu(browser: Any, menu: Any) -> None:
    """Add quick '查看单词掌握详情' action in Browser right-click menu."""
    handler = getattr(browser, "_sq_open_detail", None)
    if handler is None or menu is None:
        return
    try:
        from aqt.qt import QAction

        act = QAction(app_theme.qt_text(i18n.tr("br_ctx_detail")), menu)
        qconnect(act.triggered, lambda: handler())
        menu.addAction(act)
    except Exception:
        pass
