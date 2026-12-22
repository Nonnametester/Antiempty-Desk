"""Learning overview, history and vocabulary tabs.

The caller supplies the live add-on module so profile, theme and window
references are resolved at callback time without importing the entry point.
"""
from __future__ import annotations

import datetime
import html
import unicodedata
import time
from typing import Any

from aqt.qt import (
    QAbstractListModel, QListView, QModelIndex, QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QProgressBar, QPushButton, QSize, QTabWidget, QTimer, QVBoxLayout,
    QWidget, Qt, qconnect,
)

if __package__:
    from . import (
        app_theme, browser_ui, data_store, deck_registry, free_practice, heatmap, i18n, languages,
        proficiency, quick_add, self_test, tts_player, desk_log as diag,
    )
else:
    import app_theme
    import browser_ui
    import data_store
    import deck_registry
    import free_practice
    import heatmap
    import i18n
    import languages
    import proficiency
    import quick_add
    import self_test
    import tts_player
    import desk_log as diag


def _search_key(text: str) -> str:
    return unicodedata.normalize("NFC", text.casefold())


class _VocabularyModel(QAbstractListModel):
    """Retain references only. Format visible rows and tooltips on demand."""

    def __init__(self, parent, labels):
        super().__init__(parent)
        self.labels = labels
        self.rows = []
        self.empty_text = ""

    def replace_rows(self, rows, empty_text):
        self.beginResetModel()
        self.rows = rows
        self.empty_text = empty_text
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else max(1, len(self.rows))

    _enabled = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable

    def flags(self, index):
        if not self.rows or not index.isValid():
            return Qt.ItemFlag.NoItemFlags
        return self._enabled

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        if not self.rows:
            return self.empty_text if role == Qt.ItemDataRole.DisplayRole else None
        if index.row() >= len(self.rows):
            return None
        rec = self.rows[index.row()]
        if role == Qt.ItemDataRole.UserRole:
            return rec
        if role == Qt.ItemDataRole.SizeHintRole:
            return QSize(0, 34)
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            w = str(rec.get("word") or "")
            ph = str(rec.get("phon") or "")
            gl = str(rec.get("gloss") or "")
            dk = str(rec.get("deck") or "")
            st_lbl = self.labels.get(str(rec.get("state") or "new"), str(rec.get("state") or ""))
            mpct = int(rec.get("mastery_pct", 0))
            if ph and not ph.startswith(("/", "[")):
                ph = f"/{ph}/"
            ph_part = f"  {ph}" if ph else ""
            gl_part = f"  —  {gl}" if gl else ""
            dk_part = f"  ({dk})" if dk else ""
            line = f"{w}{ph_part}{gl_part}   [{st_lbl} · {mpct}%]{dk_part}"
            return line if role == Qt.ItemDataRole.DisplayRole else "<qt>" + html.escape(line) + "</qt>"
        return None


class _VocabularyView(QListView):
    def count(self):
        return self.model().rowCount()


def _recall_card(parent, profile):
    recent = profile.get("recent_spelling", {})
    later = profile.get("delayed_recall", {})
    codes = sorted(set(recent) | set(later))
    if not codes:
        return None
    card = QFrame(parent)
    card.setObjectName("sqCard")
    layout = QVBoxLayout(card)
    layout.setContentsMargins(14, 11, 14, 11)
    layout.setSpacing(7)
    header = QHBoxLayout()
    title = QLabel(i18n.tr("recall_title"), card)
    title.setObjectName("sqSecTitle")
    title.setWordWrap(True)
    header.addWidget(title, 1)
    picker = app_theme.tune_combo(QComboBox(card), min_chars=8)
    picker.setAccessibleName(title.text())
    for code in codes:
        picker.addItem(languages.get_lang_meta(code)["name"], code)
    target = (profile.get("plan") or {}).get("target_lang")
    if target in codes:
        picker.setCurrentIndex(codes.index(target))
    header.addWidget(picker)
    layout.addLayout(header)
    grid = QGridLayout()
    grid.setHorizontalSpacing(12)
    headers = [i18n.tr(k) for k in ("recall_band", "recall_recent", "recall_later")]
    for col, text in enumerate(headers):
        label = QLabel(text, card)
        label.setObjectName("sqDlgSub")
        label.setWordWrap(True)
        grid.addWidget(label, 0, col)
        grid.setColumnStretch(col, 1 if col == 0 else 2)
    cells = []
    for row, (band, caption) in enumerate((("short", "≤ 5"), ("medium", "6–8"), ("long", "9+")), 1):
        grid.addWidget(QLabel(caption, card), row, 0)
        for col, groups in enumerate((recent, later), 1):
            value = QLabel(card)
            value.setAccessibleName(headers[col] + " · " + caption)
            grid.addWidget(value, row, col)
            cells.append((value, groups, band))
    layout.addLayout(grid)
    note = QLabel(i18n.tr("recall_note"), card)
    note.setObjectName("sqDlgSub")
    note.setWordWrap(True)
    layout.addWidget(note)

    def refresh(*_):
        for label, groups, band in cells:
            item = groups.get(picker.currentData(), {}).get(band)
            label.setText(f"{item['correct']} / {item['total']}" if item else "—")

    qconnect(picker.currentIndexChanged, refresh)
    refresh()
    return card


def build(
    addon: Any,
    parent: Any = None,
    col_override: Any = None,
    initial_tab: int = 0,
) -> QDialog:
    """Build cohesive collection-wide learning dashboard with Overview, Charts, History & Vocab Book tabs."""
    addon._reset_stats_if_new_day()
    cfg = addon.get_cfg()
    goal_name, exam_date_str = deck_registry.get_goal_meta(cfg)
    col = col_override if col_override is not None else (getattr(addon.mw, "col", None) if addon.mw is not None else None)
    hstats = heatmap.compute_study_stats(col, exam_date_str, cfg=cfg)
    charts_data = heatmap.compute_detailed_charts_data(col, cfg=cfg)
    total_sp = int(addon._session_stats["total"])
    first_sp = int(addon._session_stats["first_try_pass"])
    acc_txt = f"{round(100 * first_sp / total_sp)}%" if total_sp > 0 else i18n.tr("ov_na")
    mode_lbl = i18n.tr("smart_title") if cfg.get("smart_enabled", True) else addon._mode_opt_label(cfg.get("mode", "syllable"))
    mode_summary = addon._get_mode_progress_summary()

    raw_parent = parent or addon.mw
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

    recall_card = _recall_card(tab1_inner, lp)
    if recall_card is not None:
        t1_lay.addWidget(recall_card)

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
    for idx, m in enumerate(addon._ALL_MODES):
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
    def _load_vocab(config):
        # Reuse the first batch's snapshot. Pop from the tail without shifting
        # the entire queue for each block of 80, retaining collection order.
        snapshot = {}
        data = addon._collect_vocab_book_entries(col, config, pending=vb_pending,
                                                 seen_nids=vb_seen, snapshot=snapshot)
        vb_pending.reverse()
        return data, snapshot.get("gloss", {})

    vb_data, vb_gloss = _load_vocab(cfg)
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
    fc_head.addWidget(fc_title)
    fc_head.addStretch(1)
    fc_lay.addLayout(fc_head)
    if charts_data["forecast_available"]:
        fc_meta = QLabel(i18n.tr("ov_fc14_sub", tot=charts_data["forecast_total_14"],
                                 avg=charts_data["forecast_avg_14"]), fc_card)
        fc_meta.setObjectName("sqDlgSub")
        fc_head.addWidget(fc_meta)
        fc_items = [(x["label"], int(x["count"])) for x in charts_data["forecast_14"]]
        fc_lay.addWidget(addon._MiniBarChartWidget(fc_items, c_accent, fc_card))
        summary = i18n.tr("ov_due30", n=charts_data["forecast_total_30"])
        if charts_data["forecast_peak_date"]:
            summary += "  ·  " + i18n.tr("ov_peak30", date=charts_data["forecast_peak_date"],
                                          n=charts_data["forecast_peak_count"])
        detail = QLabel(summary, fc_card)
        detail.setObjectName("sqSecTitle")
        detail.setWordWrap(True)
        fc_lay.addWidget(detail)
        note = i18n.tr("ov_due_scope")
    else:
        note = i18n.tr("ov_due_failed")
    fc_note = QLabel(note, fc_card)
    fc_note.setObjectName("sqDlgSub")
    fc_note.setWordWrap(True)
    fc_lay.addWidget(fc_note)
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
    tr_lay.addWidget(addon._MiniBarChartWidget(tr_items, c_green, tr_card))
    t2_lay.addWidget(tr_card)

    # Card 3: Maturity distribution
    mat = charts_data["maturity"]
    maturity_cells = {}
    maturity_dirty = False
    mat_card = QFrame(tab2_inner)
    mat_card.setObjectName("sqCard")
    mat_lay = QVBoxLayout(mat_card)
    mat_lay.setContentsMargins(14, 11, 14, 11)
    mat_lay.setSpacing(7)
    mat_head = QHBoxLayout()
    mat_title = QLabel(i18n.tr("ov_stage_title"), mat_card)
    mat_title.setObjectName("sqSecTitle")
    mat_tot_lbl = QLabel(mat_card)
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
        cell = QVBoxLayout()
        cell.setSpacing(3)
        r_m = QHBoxLayout()
        ml = QLabel(m_lbl, mat_card)
        mv = QLabel(mat_card)
        mv.setObjectName("sqDlgSub")
        r_m.addWidget(ml)
        r_m.addStretch(1)
        r_m.addWidget(mv)
        mpb = QProgressBar(mat_card)
        mpb.setRange(0, 100)
        maturity_cells[m_key] = (mv, mpb)
        mpb.setTextVisible(False)
        mpb.setMaximumHeight(6)
        cell.addLayout(r_m)
        cell.addWidget(mpb)
        mat_grid.addLayout(cell, m_i // 2, m_i % 2)
    def _show_maturity(counts):
        total = int(counts["total"])
        mat_tot_lbl.setText(i18n.tr("ov_stage_sub", tot=total))
        for key, (value, bar) in maturity_cells.items():
            count = int(counts[key])
            percent = round(100 * count / total) if total else 0
            value.setText(f"{count} ({percent}%)")
            bar.setValue(percent)

    def _refresh_maturity(index):
        nonlocal maturity_dirty
        if maturity_dirty and tabs.widget(index) is tab2_scroll:
            _show_maturity(heatmap.card_maturity_counts(col))
            maturity_dirty = False

    _show_maturity(mat)
    qconnect(tabs.currentChanged, _refresh_maturity)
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
    hist_filter = app_theme.tune_combo(QComboBox(tab3), min_chars=12)
    for key, label in (("all", "hist_all_records"), ("pass", "hist_direct"),
                       ("corrected", "hist_assisted"), ("shadow", "mode_shadow_name")):
        hist_filter.addItem(i18n.tr(label), key)
    hist_spk_btn = app_theme.speech_button(tab3)
    hist_clear_btn = QPushButton(i18n.tr("hist_clear_btn"), tab3)
    hist_clear_btn.setObjectName("sqGhostBtn")
    hist_top.addWidget(hist_search, 1)
    hist_top.addWidget(hist_filter)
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
    hist_list.setUniformItemSizes(True)
    hc_lay.addWidget(hist_list)
    hist_more = QPushButton(hist_card)
    hist_more.setObjectName("sqGhostBtn")
    hist_more.setAutoDefault(False)
    hist_more.hide()
    hc_lay.addWidget(hist_more)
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
    _hist_all: list[dict[str, Any]] = []
    history_revision = None
    history_summary = ""
    matches = []

    def _load_history_tab(index):
        nonlocal history_revision, history_summary
        if tabs.widget(index) is not tab3:
            return
        rows, revision = data_store.history_snapshot(addon.mw)
        if revision is not None and revision == history_revision:
            return
        history_revision = revision
        _hist_all[:] = rows
        history_summary = ""
        hist_clear_btn.setEnabled(bool(rows) and revision is not None)
        counts = data_store.correction_counts(rows, time.time())
        if counts[1][1]:
            week, month = (f"\u2066{n}/{total}\u2069" if total >= 8 else i18n.tr("history_sparse")
                           for n, total in counts)
            history_summary = i18n.tr("history_corrections", week=week, month=month)
        _populate_hist_list()

    def _populate_hist_list(*_args):
        q = _search_key(hist_search.text().strip())
        category = hist_filter.currentData()
        matches.clear()
        for rec in _hist_all:
            if category != "all" and data_store.history_category(rec) != category:
                continue
            if q and not any(q in _search_key(str(rec.get(k) or "")) for k in ("word", "meaning", "deck")):
                continue
            matches.append(rec)
        with app_theme.batch_render(hist_list):
            hist_list.clear()
            _render_history(0)

    def _render_history(start):
        today_s = datetime.date.today().isoformat()
        shown = start
        modes = {}
        for rec in matches[start:start + 500]:
            w = str(rec.get("word") or "").strip()
            m = str(rec.get("meaning") or "").strip()
            dk = str(rec.get("deck") or "").strip()
            dt_s = str(rec.get("date") or "")
            tm_s = str(rec.get("time") or "")
            t_str = tm_s if dt_s == today_s else (f"{dt_s[5:]} {tm_s}".strip() if len(dt_s) >= 10 else tm_s)
            out_k = _HIST_OUT_LABELS.get(str(rec.get("outcome") or "good"), "hist_out_good")
            if data_store.history_category(rec) == "corrected":
                out_k = "hist_assisted"
            out_lbl = i18n.tr(out_k)
            m_key = str(rec.get("mode") or "")
            if m_key in ("quiz", "exam"):
                m_lbl = i18n.tr("home_exam") if m_key == "exam" else i18n.tr("quiz_practice_btn")
            else:
                if m_key not in modes:
                    modes[m_key] = app_theme.get_mode_meta(m_key).get("name", m_key) if m_key else ""
                m_lbl = modes[m_key]
            meta_tag = f"[{m_lbl} · {out_lbl}]" if m_lbl else f"[{out_lbl}]"
            line_txt = f"{t_str}   {w}   —   {m}   {meta_tag}" if m else f"{t_str}   {w}   {meta_tag}"
            it_w = QListWidgetItem(line_txt, hist_list)
            it_w.setToolTip("<qt>" + html.escape(line_txt) + "</qt>")
            it_w.setData(Qt.ItemDataRole.UserRole, rec)
            it_w.setSizeHint(QSize(0, 32))
            shown += 1
        filtered = bool(hist_search.text().strip()) or hist_filter.currentData() != "all"
        if shown == 0:
            empty_key = "filter_no_results" if filtered else "hist_empty"
            empty_it = QListWidgetItem(i18n.tr(empty_key) if history_revision is not None else "—", hist_list)
            empty_it.setFlags(Qt.ItemFlag.NoItemFlags)
        hist_spk_btn.setEnabled(shown > 0)
        if shown and not start:
            hist_list.setCurrentRow(0)
        remaining = len(matches) - shown
        hist_more.setVisible(remaining > 0)
        if remaining > 0:
            hist_more.setText(i18n.tr("hist_more", n=min(remaining, 500)))
        if history_revision is None:
            summary = i18n.tr("hist_incomplete")
        elif filtered:
            summary = i18n.tr("hist_matches", n=len(matches), shown=shown)
        else:
            summary = i18n.tr("hist_count_sub", n=len(_hist_all), shown=shown)
            if history_summary:
                summary += "\n" + history_summary
        hist_sub_lbl.setText(summary)
        hist_clear_btn.setText(i18n.tr("hist_clear_all" if filtered else "hist_clear_btn"))

    def _more_history():
        start = hist_list.count()
        if start < len(matches):
            with app_theme.batch_render(hist_list):
                _render_history(start)
            hist_list.scrollToItem(hist_list.item(start), QListWidget.ScrollHint.PositionAtTop)

    def _speak_selected_hist() -> None:
        cur_it = hist_list.currentItem()
        if cur_it is None:
            return
        rec = cur_it.data(Qt.ItemDataRole.UserRole)
        if isinstance(rec, dict) and rec.get("word") and addon.mw is not None:
            tts_player.speak_sentence_async(addon.mw, str(rec["word"]), lang=str(rec.get("lang") or "en"))

    def _open_selected_hist(item_w: QListWidgetItem) -> None:
        rec = item_w.data(Qt.ItemDataRole.UserRole)
        if not isinstance(rec, dict):
            return
        try:
            cid_val = int(rec.get("cid") or 0)
        except (TypeError, ValueError, OverflowError):
            cid_val = 0
        if cid_val > 0 and col is not None:
            try:
                card_obj = col.get_card(cid_val)
                m_tag = str(addon.get_cfg().get("mistake_tag", "拼写易错") or "拼写易错")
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
        if rec.get("word") and addon.mw is not None:
            tts_player.speak_sentence_async(addon.mw, str(rec["word"]), lang=str(rec.get("lang") or "en"))

    def _on_clear_hist() -> None:
        if history_revision is None or not data_store.clear_study_history(
                mw_ref=addon.mw, expected=history_revision):
            app_theme.show_toast(i18n.tr("hist_clear_failed"), period=4500, kind="warn", parent=dlg)
            return
        _load_history_tab(tabs.currentIndex())
        app_theme.show_toast(i18n.tr("hist_cleared_toast"), period=1800, kind="info", parent=dlg)
        if col_override is None:
            addon._refresh_active_view()

    qconnect(hist_search.textChanged, _populate_hist_list)
    qconnect(hist_filter.currentIndexChanged, _populate_hist_list)
    qconnect(hist_more.clicked, _more_history)
    qconnect(hist_spk_btn.clicked, _speak_selected_hist)
    qconnect(hist_list.itemActivated, _open_selected_hist)
    qconnect(hist_clear_btn.clicked, _on_clear_hist)
    tabs.addTab(tab3, i18n.tr("hist_tab_title"))
    qconnect(tabs.currentChanged, _load_history_tab)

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
    vb_list = _VocabularyView(vb_list_card)
    vb_list.setObjectName("sqVocabulary")
    vb_list.setFrameShape(QFrame.Shape.NoFrame)
    vb_list.setStyleSheet("background: transparent; border: none;")
    vb_list.setSpacing(2)
    vb_list.setWordWrap(False)
    vb_list.setUniformItemSizes(True)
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

    vb_model = _VocabularyModel(vb_list, _vb_state_labels)
    vb_list.setModel(vb_model)
    search_keys = []
    last_filter = None
    last_matches = []

    def _matches(key, rec, q, state):
        if state != "all" and rec.get("state") != state:
            return False
        return not q or (q in key and ("\0" not in q or any(
            q in _search_key(rec[field]) for field in ("word", "gloss", "phon", "deck"))))

    def _populate_vb_list() -> None:
        with app_theme.batch_render(vb_list):
            _render_vocabulary()

    def _index_vocabulary(items):
        # Keep search keys separate from records used by study and detail actions.
        for idx in range(len(search_keys), len(items)):
            rec = items[idx]
            search_keys.append(_search_key("\0".join((rec["word"], rec["gloss"], rec["phon"], rec["deck"]))))

    def _render_vocabulary() -> None:
        nonlocal last_filter, last_matches
        previous = vb_list.currentIndex().data(Qt.ItemDataRole.UserRole) or {}
        previous_id = previous.get("cid")
        q = _search_key(vb_search.text().strip())
        st_f = vb_filter.currentData() or "all"
        items = vb_store.get("items") or []
        _index_vocabulary(items)
        selected_row = 0
        if not q and st_f == "all":
            last_filter = None
            last_matches = []
            rows = items.copy()  # the store keeps growing while the model is visible
            if previous_id is not None:
                selected_row = next((i for i, rec in enumerate(rows) if rec["cid"] == previous_id), 0)
        else:
            rows = []
            # Narrow only a complete, unchanged snapshot. Backspace and reload start afresh.
            if (last_filter and last_filter[1:] == (st_f, len(items))
                    and q.startswith(last_filter[0])):
                indices = last_matches
            else:
                indices = range(len(items))
            matches = []
            if st_f == "all" and "\0" not in q:
                indices = (i for i in indices if q in search_keys[i])
            else:
                indices = (i for i in indices if _matches(search_keys[i], items[i], q, st_f))
            for i in indices:
                rec = items[i]
                if previous_id == rec["cid"]:
                    selected_row = len(rows)
                rows.append(rec)
                matches.append(i)
            last_matches = matches
            last_filter = (q, st_f, len(items)) if not vb_pending else None
        shown = len(rows)
        vb_model.replace_rows(rows, i18n.tr("filter_no_results" if q or st_f != "all" else "vb_empty"))

        vb_sub_lbl.setText(i18n.tr("vb_count_sub", tot=len(items), shown=shown))
        if vb_pending:
            vb_sub_lbl.setText(vb_sub_lbl.text() + " …")
            vb_ov_s.setText(vb_ov_s.text().rstrip(" …") + " …")
        vb_study_btn.setEnabled(shown > 0 and not vb_pending)
        vb_spk_btn.setEnabled(shown > 0)
        if shown:
            vb_list.setCurrentIndex(vb_model.index(selected_row, 0))

    # Continue past the old 500-card cap in bounded batches on the collection's GUI thread.
    vb_timer = QTimer(dlg)
    vb_timer.setInterval(5)
    qconnect(dlg.finished, lambda *_: vb_timer.stop())

    def _extend_vocab() -> None:
        if not vb_pending or (col_override is None and getattr(addon.mw, "col", None) is not col):
            vb_timer.stop()
            return
        try:
            cids = [vb_pending.pop() for _ in range(min(160, len(vb_pending)))]
            batch = addon._vocab_batch(col, cids, vb_seen, vb_gloss,
                                 str(cfg.get("mistake_tag") or "拼写易错").strip())
            vb_store["items"].extend(batch["items"])
            _index_vocabulary(vb_store["items"])
            for key in ("total", "mature", "learning", "new_cnt", "lapse_cnt"):
                vb_store[key] += batch[key]
            if vb_pending:
                # Reveal the first matching batch without resetting the view on every tick.
                if not vb_model.rows and batch["items"]:
                    q = _search_key(vb_search.text().strip())
                    state = vb_filter.currentData() or "all"
                    if any(_matches(k, r, q, state) for k, r in zip(
                            search_keys[-len(batch["items"]):], batch["items"])):
                        _populate_vb_list()
                shown = vb_list.count() if vb_spk_btn.isEnabled() else 0
                vb_sub_lbl.setText(i18n.tr("vb_count_sub", tot=vb_store["total"], shown=shown) + " …")
            else:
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
            diag.warn("stats.vocab")
            app_theme.show_toast(i18n.tr("vb_partial_load"), period=5000, kind="warn", parent=dlg)

    qconnect(vb_timer.timeout, _extend_vocab)

    def _reload_vb_data() -> None:
        nonlocal vb_gloss, last_filter, last_matches
        last_filter, last_matches = None, []
        vb_timer.stop()
        vb_pending.clear()
        vb_seen.clear()
        vb_gloss.clear()
        fresh, vb_gloss = _load_vocab(addon.get_cfg())
        if vb_pending:
            vb_timer.start()
        search_keys.clear()
        vb_store.clear()
        vb_store.update(fresh)
        _sync_vb_kpis()
        _populate_vb_list()

    def _speak_selected_vb() -> None:
        cur_it = vb_list.currentIndex()
        if cur_it is None:
            return
        rec = cur_it.data(Qt.ItemDataRole.UserRole)
        if isinstance(rec, dict) and rec.get("word") and addon.mw is not None:
            tts_player.speak_sentence_async(addon.mw, str(rec["word"]), lang=str(rec.get("lang") or "en"))

    def _open_selected_vb(item_w: QModelIndex) -> None:
        rec = item_w.data(Qt.ItemDataRole.UserRole)
        if not isinstance(rec, dict):
            return
        cid_val = int(rec.get("cid") or 0)
        if cid_val > 0 and col is not None:
            try:
                card_obj = col.get_card(cid_val)
                m_tag = str(addon.get_cfg().get("mistake_tag", "拼写易错") or "拼写易错")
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
        if rec.get("word") and addon.mw is not None:
            tts_player.speak_sentence_async(addon.mw, str(rec["word"]), lang=str(rec.get("lang") or "en"))

    def _on_vb_quick_add() -> None:
        def _after_add() -> None:
            nonlocal maturity_dirty
            maturity_dirty = True
            _reload_vb_data()
            if col_override is None:
                addon._refresh_active_view()

        quick_add.open_quick_add_dialog(on_saved_cb=_after_add, cfg=addon.get_cfg())

    def _on_vb_study() -> None:
        if col is None:
            return
        items = vb_model.rows[:60]
        cids = [int(x["cid"]) for x in items if x and int(x.get("cid") or 0) > 0][:60]
        if not cids or col_override is not None:
            return
        filtered = bool(vb_search.text().strip()) or vb_filter.currentData() not in (None, "all")
        roles_now = deck_registry.resolve_roles(col, addon.get_cfg())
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
                    if addon.get_cfg().get("smart_enabled", True):
                        free_practice.set_smart_deck(v_did, regular=True)
                    addon._start_deck_review(v_did)
                    return
            except Exception:
                pass
        if free_practice.pending_count(col):
            app_theme.show_toast(i18n.tr("practice_pending"), kind="info", parent=dlg)
            return
        did_flt, cnt_flt = free_practice.start_group_practice(col, cids, reschedule=False)
        if cnt_flt > 0:
            dlg.accept()
            addon._start_configured_extra(did_flt, mixed=True)
        else:
            app_theme.show_toast(i18n.tr("toast_group_empty"), kind="info", parent=dlg)

    qconnect(vb_search.textChanged, lambda _t: _populate_vb_list())
    qconnect(vb_filter.currentIndexChanged, lambda _i: _populate_vb_list())
    qconnect(vb_spk_btn.clicked, _speak_selected_vb)
    qconnect(vb_list.activated, _open_selected_vb)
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

    m_cnt = addon._count_mistake_cards(col)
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

    qconnect(native_btn.clicked, addon._open_raw_stats_window)
    qconnect(mistake_btn.clicked, lambda: addon._open_mistake_book_from_dialog(dlg, accept_on_open=True, col_override=col))
    qconnect(close_btn.clicked, dlg.accept)

    btn_row.addWidget(native_btn)
    btn_row.addWidget(mistake_btn)
    btn_row.addStretch(1)
    btn_row.addWidget(close_btn)
    root.addLayout(btn_row)
    app_theme._polish_input_controls(dlg, app_theme.is_night_mode())
    dlg._sq_overview = {  # type: ignore[attr-defined]
        "tabs": tabs,
        "recall_card": recall_card,
        "mistake_btn": mistake_btn,
        "native_btn": native_btn,
        "close_btn": close_btn,
        "hist_list": hist_list,
        "hist_search": hist_search,
        "hist_filter": hist_filter,
        "hist_more": hist_more,
        "hist_summary": hist_sub_lbl,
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
