"""Browser enhancements: hidden editor by default, 20-word group/mistake filters, slim mastery column, and double-click Word Detail popup."""

from __future__ import annotations

import os
import re
from typing import Any, Callable, Sequence

from aqt import mw
from aqt.qt import (
    QComboBox,
    QDialog,
    QEvent,
    QFrame,
    QGridLayout,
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
    from . import app_theme, deck_registry, free_practice, i18n, languages, proficiency, tts_player
else:
    import app_theme
    import deck_registry
    import free_practice
    import i18n
    import languages
    import proficiency
    import tts_player

COLUMN_KEY = "sq_mastery"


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

    # Refresh sidebar search placeholder live when user switched language without restarting
    try:
        sb = getattr(browser, "sidebar", None)
        sbar = getattr(sb, "searchBar", None) if sb is not None else None
        if sbar is not None and hasattr(sbar, "setPlaceholderText"):
            sbar.setPlaceholderText(i18n.tr("br_sidebar_filter"))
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
    af = ""
    for fld in ("Audio", "AudioUS", "AudioUK", "Pronunciation", "Front", "Word"):
        if fld in note:
            af = _extract_audio_filename(note[fld])
            if af:
                break
    if af:
        try:
            from aqt.sound import av_player

            media_dir = col.media.dir()
            if media_dir:
                full_p = os.path.join(media_dir, af)
                if os.path.exists(full_p):
                    av_player.play_file(full_p)
                    return
        except Exception:
            pass
    if fallback_text and mw is not None:
        try:
            tts_player.speak_sentence_async(mw, fallback_text, lang=lang)
        except Exception:
            pass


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
        pass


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
    play_btn = QPushButton(i18n.tr("br_det_speak"), dlg)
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
        if is_phrase:
            if "Meaning" in note and _strip_html(note["Meaning"]):
                body_lines.append(_strip_html(note["Meaning"]))
            if "Line" in note and _strip_html(note["Line"]):
                body_lines.append(i18n.tr("br_det_orig", text=_strip_html(note["Line"])))
            if "Tip" in note and _strip_html(note["Tip"]):
                body_lines.append(i18n.tr("br_det_note", text=_strip_html(note["Tip"])))
        else:
            mcn = _strip_html(note["MeaningCN"]) if "MeaningCN" in note else _strip_html(str(flds_ext.get("meaning_cn") or ""))
            men = _strip_html(note["MeaningEN"]) if "MeaningEN" in note else _strip_html(str(flds_ext.get("meaning_en") or ""))
            if mcn:
                body_lines.append(mcn)
            if men:
                body_lines.append(men)
            ex_en = _strip_html(note["ExampleEn"]) if "ExampleEn" in note else str(flds_ext.get("example_en") or "")
            ex_cn = _strip_html(note["ExampleCN"]) if "ExampleCN" in note else str(flds_ext.get("example_cn") or "")
            if ex_en:
                body_lines.append("\n" + i18n.tr("br_det_ex", text=ex_en))
            if ex_cn:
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
    mistake_btn = QPushButton(i18n.tr("br_det_rem_err") if has_mistake else i18n.tr("br_det_add_err"), dlg)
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
                mistake_btn.setText(i18n.tr("br_det_add_err"))
                app_theme.show_toast(i18n.tr("br_det_toast_rem"), period=1600, kind="info", parent=dlg)
            else:
                note.add_tag(clean_tag)
                has_mistake = True
                mistake_btn.setText(i18n.tr("br_det_rem_err"))
                app_theme.show_toast(i18n.tr("br_det_toast_add", tag=clean_tag), period=1600, kind="success", parent=dlg)
            col.update_note(note)
            if on_changed_cb is not None:
                on_changed_cb()
        except Exception:
            pass

    qconnect(mistake_btn.clicked, _toggle_mistake)
    foot.addWidget(mistake_btn)

    edit_btn = QPushButton(i18n.tr("br_det_open_ed"), dlg)
    edit_btn.setObjectName("sqGhostBtn")
    edit_btn.setVisible(on_open_editor is not None)
    if on_open_editor is not None:
        qconnect(edit_btn.clicked, lambda: (dlg.accept(), on_open_editor()))
        foot.addWidget(edit_btn)

    foot.addStretch(1)
    close_btn = QPushButton(i18n.tr("common_close"), dlg)
    close_btn.setObjectName("sqPrimaryBtn")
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

    # Refresh sidebar search placeholder live when user switched language without restarting
    try:
        sb = getattr(browser, "sidebar", None)
        sbar = getattr(sb, "searchBar", None) if sb is not None else None
        if sbar is not None and hasattr(sbar, "setPlaceholderText"):
            sbar.setPlaceholderText(i18n.tr("br_sidebar_filter"))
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
            c = len(col.find_cards(f"tag:{clean_tag}"))
            mb = i18n.tr("set_mistake_book")
            browser._sq_mistakes_btn.setText(f"{mb} ({c})" if c else mb)
        except Exception:
            pass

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
        dlg.exec()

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
    bar_lay.setContentsMargins(0, 4, 0, 4)
    bar_lay.setSpacing(6)

    deck_combo = QComboBox(bar_widget)
    deck_combo.setMinimumWidth(145)
    deck_combo.addItem(i18n.tr("br_all_decks"), 0)
    decks = free_practice.list_practice_decks(col) if col is not None else []
    for d in decks:
        deck_combo.addItem(free_practice.short_deck_label(d["name"]), int(d["id"]))

    group_combo = QComboBox(bar_widget)
    group_combo.setMinimumWidth(145)
    group_combo.addItem(i18n.tr("br_pick_deck_first"), None)
    group_combo.setEnabled(False)

    mistake_cnt = 0
    if col is not None and clean_tag:
        try:
            mistake_cnt = len(col.find_cards(f"tag:{clean_tag}"))
        except Exception:
            mistake_cnt = 0
    mistakes_btn = QPushButton(
        i18n.tr("set_mistake_book_n", n=mistake_cnt) if mistake_cnt else i18n.tr("set_mistake_book"),
        bar_widget,
    )
    mistakes_btn.setObjectName("sqChipBtn")
    mistakes_btn.setCheckable(True)
    mistakes_btn.setChecked(False)
    mistakes_btn.setAutoDefault(False)
    browser._sq_mistakes_btn = mistakes_btn

    studied_btn = QPushButton(i18n.tr("br_studied"), bar_widget)
    studied_btn.setObjectName("sqChipBtn")
    studied_btn.setCheckable(True)
    studied_btn.setChecked(False)
    studied_btn.setAutoDefault(False)

    detail_btn = QPushButton(i18n.tr("br_detail"), bar_widget)
    detail_btn.setObjectName("sqGhostBtn")
    detail_btn.setAutoDefault(False)

    editor_toggle_btn = QPushButton(i18n.tr("br_editor"), bar_widget)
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

    def _sync_filter_ui(active_chip: str = "", reset_combos: bool = False) -> None:
        mistakes_btn.blockSignals(True)
        mistakes_btn.setChecked(active_chip == "mistakes")
        mistakes_btn.blockSignals(False)
        studied_btn.blockSignals(True)
        studied_btn.setChecked(active_chip == "studied")
        studied_btn.blockSignals(False)
        if reset_combos:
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
            if hasattr(model, "active_column_index"):
                m_idx = model.active_column_index(COLUMN_KEY)
                if m_idx is not None and m_idx >= 0:
                    table_view.setColumnWidth(int(m_idx), 88)
                for c_key, min_w in (("noteFld", 235), ("deck", 240)):
                    c_idx = model.active_column_index(c_key)
                    if c_idx is not None and c_idx >= 0 and table_view.columnWidth(int(c_idx)) < min_w:
                        table_view.setColumnWidth(int(c_idx), min_w)
        except Exception:
            pass

    def _on_deck_changed(_idx: int) -> None:
        _sync_filter_ui("")
        did = int(deck_combo.currentData() or 0)
        group_combo.blockSignals(True)
        group_combo.clear()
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
            esc = str(dobj["name"]).replace('"', '\\"')
            _run_search(f'deck:"{esc}"')

    def _on_group_changed(_idx: int) -> None:
        _sync_filter_ui("")
        payload = group_combo.currentData()
        if isinstance(payload, list) and payload:
            _run_search("cid:" + ",".join(str(int(c)) for c in payload))
        elif isinstance(payload, dict) and payload.get("all_did") and col is not None:
            dobj = col.decks.get(int(payload["all_did"]))
            if dobj:
                esc = str(dobj["name"]).replace('"', '\\"')
                _run_search(f'deck:"{esc}"')

    def _on_mistakes_clicked(checked: bool = False) -> None:
        if checked:
            _sync_filter_ui("mistakes", reset_combos=True)
            _run_search(f"tag:{clean_tag}")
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

    def _ensure_initial_listing() -> None:
        try:
            _set_editor_visible(bool(getattr(browser, "_sq_editor_visible", False)))
            cur_search = str(getattr(browser, "_lastSearchTxt", "") or "").strip()
            row_cnt = _table_row_count()
            if cur_search in ("deck:current", 'deck:"current"') or (
                row_cnt == 0 and (not cur_search or cur_search.startswith("deck:"))
            ):
                _run_search("")
            elif clean_tag and cur_search == f"tag:{clean_tag}":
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

        act = QAction(i18n.tr("br_ctx_detail"), menu)
        qconnect(act.triggered, lambda: handler())
        menu.addAction(act)
    except Exception:
        pass
