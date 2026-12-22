"""Settings dialog and its local signal handlers.

The caller supplies the live add-on module so profile, theme and window
references are resolved at callback time without importing the entry point.
"""
from __future__ import annotations

import html
import os
from typing import Any

from aqt.qt import (
    QButtonGroup, QCheckBox, QComboBox, QDesktopServices, QDialog, QFormLayout, QFrame,
    QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPixmap,
    QPushButton, QRadioButton, QSizePolicy, QTabWidget, QTimer, QUrl, QVBoxLayout, QWidget,
    Qt, qconnect,
)

if __package__:
    from . import (
        app_theme, data_store, deck_registry, free_practice, i18n, languages, proficiency,
        tray, updater,
    )
else:
    import app_theme
    import data_store
    import deck_registry
    import free_practice
    import i18n
    import languages
    import proficiency
    import tray
    import updater


def build(addon: Any, parent: Any = None) -> tuple[QDialog, dict[str, QRadioButton], dict[str, QCheckBox]]:
    cfg = addon.get_cfg()
    col = getattr(addon.mw, "col", None) if addon.mw is not None else None
    dlg = QDialog(parent or addon.mw)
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
            i18n.tr("smart_title") if key == "smart" else addon._mode_opt_label(key),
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
            checked=bool(cfg.get(key, addon.DEFAULT_CONFIG.get(key, False))),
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
    cur_plan_tlang = addon._resolve_default_plan_target_lang(cfg, col)
    for tl_k in addon._PLAN_TARGET_LANGS:
        set_plan_tlang_combo.addItem(i18n.tr(f"study_lang_{tl_k}"), tl_k)
    set_plan_tlang_combo.setCurrentIndex(max(0, set_plan_tlang_combo.findData(cur_plan_tlang)))

    set_plan_sc_combo = app_theme.tune_combo(QComboBox(goal_card), min_chars=12)
    cur_plan_sc = str(cfg.get("plan_scenario") or "exam").strip().lower()
    if cur_plan_sc not in addon._ONB_PLAN_SCENARIO_MAP:
        cur_plan_sc = "exam"
    for sc_k, sc_tr, _, _ in addon._ONB_PLAN_SCENARIOS:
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
        subs = addon._get_plan_subfocus_options(sc_k, eff_tl)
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
    for m_val, m_tr in addon._ONB_PLAN_MINS:
        set_plan_mins_combo.addItem(i18n.tr(m_tr), m_val)
    set_plan_mins_combo.setCurrentIndex(max(0, set_plan_mins_combo.findData(cur_plan_mins)))

    set_plan_lvl_combo = app_theme.tune_combo(QComboBox(goal_card), min_chars=12)
    cur_plan_lvl = str(cfg.get("plan_target_level") or "fluent").strip().lower()
    if cur_plan_lvl not in proficiency.PLAN_TARGET_WORDS:
        cur_plan_lvl = "fluent"
    for l_k, l_tr, _ in addon._ONB_PLAN_LEVELS:
        set_plan_lvl_combo.addItem(i18n.tr(l_tr), l_k)
    set_plan_lvl_combo.setCurrentIndex(max(0, set_plan_lvl_combo.findData(cur_plan_lvl)))

    g_name, g_date = deck_registry.get_goal_meta(cfg)
    goal_name_edit = QLineEdit(g_name, goal_card)
    goal_name_edit.setMinimumWidth(0)
    goal_name_edit.setPlaceholderText(addon._plan_goal_placeholder(cur_plan_tlang))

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
        d_st, _d_obj, d_iso = addon._parse_target_date(raw_t)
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
        _, _, _, rec_d = addon._compute_onboarding_plan_evaluation(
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
        d_st, d_obj, _ = addon._parse_target_date(exam_date_edit.text().strip())
        _, _, _, rec_d = addon._compute_onboarding_plan_evaluation(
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
        goal_name_edit.setPlaceholderText(addon._plan_goal_placeholder(tl))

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
    checks["holiday_theme"] = app_theme.make_wrap_checkbox(
        i18n.tr("set_opt_holiday_theme"),
        appearance_card,
        checked=bool(cfg.get("holiday_theme", True)),
    )
    app_form.addRow("", checks["holiday_theme"])
    checks["show_home_heatmap"] = app_theme.make_wrap_checkbox(
        i18n.tr("set_opt_heatmap"), appearance_card, checked=bool(cfg.get("show_home_heatmap", True)))
    app_form.addRow("", checks["show_home_heatmap"])

    lang_combo = app_theme.tune_combo(QComboBox(appearance_card), min_chars=10)
    for l_code, l_label in addon.UI_INTERFACE_LANGS:
        lang_combo.addItem(l_label, l_code)
    cur_ui_lang = addon._get_current_interface_lang()
    l_idx = lang_combo.findData(cur_ui_lang)
    lang_combo.setCurrentIndex(max(0, l_idx))
    app_form.addRow(i18n.tr("set_lang_lbl"), lang_combo)

    study_lang_combo = app_theme.tune_combo(QComboBox(appearance_card), min_chars=10)
    for l_code, l_label in addon.UI_INTERFACE_LANGS:
        study_lang_combo.addItem(l_label, l_code)
    cur_study_lang = addon._get_current_study_lang()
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
    qconnect(manual_enrich_btn.clicked, lambda: addon._open_manual_enrich_dialog(parent=dlg))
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
    qconnect(open_upd_btn.clicked, lambda: addon._open_update_dialog(dlg, override_url=update_url_edit.text().strip()))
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
        pm_obj = getattr(addon.mw, "pm", None) if addon.mw is not None else None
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
        logged_in, uname = addon._get_sync_account_status()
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
        addon._open_profile_manager_dialog(parent=dlg)

    def _open_reopen_onboarding() -> None:
        prev_lang_before = addon._get_current_interface_lang()
        wiz = addon._build_onboarding_wizard(parent=dlg, reopen_mode=True)
        if app_theme.exec_once(wiz):
            new_cfg_onb = addon.get_cfg()
            new_lang_after = addon._get_current_interface_lang()
            try:
                addon._sync_all_main_ui()
                tb_obj = getattr(addon.mw, "toolbar", None)
                if tb_obj is not None and hasattr(tb_obj, "draw"):
                    tb_obj.draw()
                addon._refresh_active_view()
            except Exception:
                pass
            if new_lang_after != prev_lang_before:
                dlg.close()
                QTimer.singleShot(30, addon._open_settings_dialog)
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
                tl_after = addon._resolve_default_plan_target_lang(new_cfg_onb, col)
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
                goal_name_edit.setPlaceholderText(addon._plan_goal_placeholder(tl_after))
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
        (i18n.tr("tool_import"), lambda: _run_tool_keep_open(lambda: addon.mw.onImport() if addon.mw and hasattr(addon.mw, "onImport") else None)),
        (i18n.tr("tool_converter"), lambda: _run_tool_keep_open(lambda: addon._open_deck_converter_dialog(parent=dlg))),
        (i18n.tr("tool_export"), lambda: _run_tool_keep_open(lambda: addon.mw.onExport() if addon.mw and hasattr(addon.mw, "onExport") else None)),
        (i18n.tr("snap_title"), lambda: addon._open_backup_center(dlg)),
        (i18n.tr("tool_open_data"), addon._open_data_folder),
        (i18n.tr("tool_fsrs"), lambda: addon._open_fsrs_helper_dialog(dlg)),
        (i18n.tr("tool_check_db"), lambda: _run_tool_keep_open(lambda: addon.mw.onCheckDB() if addon.mw and hasattr(addon.mw, "onCheckDB") else None)),
        (i18n.tr("tool_check_media"), lambda: _run_tool_keep_open(lambda: addon.mw.on_check_media_db() if addon.mw and hasattr(addon.mw, "on_check_media_db") else None)),
        (i18n.tr("tool_note_types"), lambda: _run_tool_keep_open(lambda: addon.mw.onNoteTypes() if addon.mw and hasattr(addon.mw, "onNoteTypes") else None)),
        (i18n.tr("tool_switch_profile"), _switch_profile_and_close),
        (i18n.tr("tool_engine_prefs"), lambda: _run_tool_keep_open(lambda: addon._open_native_engine_prefs(parent=dlg))),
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
    data_dir_path = data_store.get_data_dir(addon.mw)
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
        app_theme.exec_once(addon._contributors_dialog(dlg))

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
        addon._sync_custom_sync_server(sync_url_edit.text().strip())
        logged_in, _uname = addon._get_sync_account_status()
        if logged_in:
            if addon.mw is not None and hasattr(addon.mw, "onSync"):
                _run_tool_keep_open(addon.mw.onSync)
                _refresh_sync_account_row()
        else:
            login_dlg = addon._build_sync_login_dialog(parent=dlg, on_logged_in=_refresh_sync_account_row)
            app_theme.exec_once(login_dlg)

    def _on_logout_clicked() -> None:
        if addon._logout_sync_account():
            _refresh_sync_account_row()
            app_theme.show_toast(i18n.tr("sync_logout_toast"), period=2200, kind="info", parent=dlg)

    qconnect(sync_action_btn.clicked, _on_sync_action)
    qconnect(sync_register_btn.clicked, addon._open_anki_register_page)
    qconnect(sync_logout_btn.clicked, _on_logout_clicked)

    def _on_save() -> None:
        raw_date = exam_date_edit.text().strip()
        d_st, _d_obj, norm_date = addon._parse_target_date(raw_date)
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
        new_cfg = addon.get_cfg()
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
        prev_ui_lang = addon._get_current_interface_lang()
        prev_study_lang = addon._get_current_study_lang()
        new_cfg["ui_lang"] = str(lang_combo.currentData() or "zh_CN")
        new_cfg["study_lang"] = str(study_lang_combo.currentData() or new_cfg["ui_lang"])
        changed = {key for key in new_cfg if previous.get(key) != new_cfg[key]}
        if new_cfg["study_lang"] == prev_study_lang:
            changed.discard("study_lang")
        if not changed:
            dlg.accept()
            return
        addon.save_cfg(new_cfg)
        if changed.intersection({"mode", "smart_enabled"}):
            free_practice.set_smart_deck()
            if getattr(addon.mw, "state", None) == "review":
                current = getattr(addon.mw.reviewer, "card", None)
                if current and new_cfg.get("smart_enabled"):
                    free_practice.set_smart_deck(current.did, regular=not addon.mw.col.decks.is_filtered(current.did))
                if current and getattr(current, "odid", 0):
                    addon._remember_session(current.did)
        i18n.set_study_lang(new_cfg["study_lang"])
        if "block_official_updates" in changed:
            updater.sync_official_update_policy(addon.mw, bool(new_cfg["block_official_updates"]))
        if "sync_server_url" in changed:
            addon._sync_custom_sync_server(new_cfg["sync_server_url"])
        if "auto_sync_on_startup" in changed:
            addon._sync_auto_sync_policy(bool(new_cfg["auto_sync_on_startup"]))
        try:
            # Avoid repainting the outgoing dialog during a global style change.
            if str(new_cfg["ui_theme"]) != str(prev_ui_theme):
                dlg.hide()
        except Exception:
            pass
        chrome_before = addon._chrome_revision
        if "holiday_theme" in changed:
            app_theme.set_holiday_theme_enabled(bool(new_cfg["holiday_theme"]))
            app_theme.sync_holiday_corner_overlay(addon.mw)
            addon._apply_app_icon(force=True)
        if "ui_theme" in changed:
            addon._apply_theme_choice(new_cfg["ui_theme"])
        ui_changed = new_cfg["ui_lang"] != prev_ui_lang
        study_changed = new_cfg["study_lang"] != prev_study_lang
        if ui_changed:
            addon._apply_interface_lang(new_cfg["ui_lang"], notify_if_changed=True)
        if study_changed or ui_changed:
            languages.invalidate_deck_lang_cache()
        dlg.accept()
        if ui_changed or "close_action" in changed:
            tray.refresh()
        if changed <= {"close_action", "auto_check_updates", "auto_enrich_cards",
                       "update_manifest_url", "block_official_updates", "auto_sync_on_startup",
                       "sync_server_url"}:
            return
        if changed == {"ui_theme"} and addon._chrome_revision != chrome_before:
            # The host already repainted its WebViews. Preserve focus and entered text.
            return
        if addon._chrome_revision == chrome_before or ui_changed:
            addon._apply_main_chrome()
        try:
            tb_obj = getattr(addon.mw, "toolbar", None)
            if tb_obj is not None and hasattr(tb_obj, "draw"):
                tb_obj.draw()
        except Exception:
            pass
        # Theme hooks recolor the existing reviewer. Rebuilding a question erases partial input.
        if (getattr(addon.mw, "state", None) != "review" or ui_changed or study_changed
                or changed.intersection({"mode", "smart_enabled", "show_meaning_hint", "require_correction", "auto_flip_on_pass",
                                         "sound_effects", "show_syllables_on_back", "lenient_accents", "fold_back_details", "holiday_theme"})):
            addon._refresh_active_view()
        if study_changed or ui_changed:
            addon._maybe_schedule_localize_prompt(col, new_cfg["study_lang"])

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
