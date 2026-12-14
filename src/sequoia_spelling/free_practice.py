"""Free practice, 20-word group picker, and extra daily study helpers."""

from __future__ import annotations

import html
import re
from typing import Any, Callable

from anki.cards_pb2 import FsrsMemoryState
from anki.scheduler_pb2 import CustomStudyRequest
from aqt import mw
from aqt.qt import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
    Qt,
    qconnect,
)

if __package__:
    from . import app_theme, deck_registry, i18n
else:
    import app_theme
    import deck_registry
    import i18n

FREE_DECK_NAME = "🎮 自由练习（不改FSRS进度）"
DRILL_DECK_NAME = "🔥 拼写错词回炉（不改FSRS进度）"
AHEAD_DECK_NAME = "⏩ 提前复习（低权重计入进度）"
CORE_DECK_NAME = deck_registry.DEFAULT_CORE_NAME

EARLY_WEIGHT_CHOICES = [
    (0.3, "30%（极温和 · 几乎不拉长间隔）"),
    (0.5, "50%（推荐 · 稳步巩固不透支）"),
    (0.7, "70%（偏正常 · 略低于常规权重）"),
    (1.0, "100%（原生 FSRS · 正常全权重）"),
]


def get_early_weight_choices() -> list[tuple[float, str]]:
    """Return localized (weight, label) options for low-weight review ahead."""
    return [
        (0.3, i18n.tr("fp_w30")),
        (0.5, i18n.tr("fp_w50")),
        (0.7, i18n.tr("fp_w70")),
        (1.0, i18n.tr("fp_w100")),
    ]

_MODE_CHOICES = [
    ("syllable", "音节拼写（推荐）"),
    ("blind", "纯盲拼听写（进阶）"),
    ("shadow", "看词音节跟打（入门）"),
    ("listen", "纯盲听辨词（只听声音）"),
    ("off", "极速听读（关闭拼写）"),
]


def short_deck_label(name: str) -> str:
    """Strip parenthetical suffixes for compact Hero & inline group tabs."""
    clean = re.sub(r"[（(][^（）()]*[）)]\s*$", "", (name or "").strip()).strip()
    return clean or (name or "").strip()


def get_active_temp_deck(col: Any) -> tuple[int, str, int] | None:
    """Return (deck_id, deck_name, remaining_due) if an unfinished temp deck exists."""
    if col is None:
        return None
    temp_names = {FREE_DECK_NAME, DRILL_DECK_NAME, AHEAD_DECK_NAME}
    try:
        tree = col.sched.deck_due_tree()
        for node in getattr(tree, "children", []):
            if node.name in temp_names:
                rem = int(node.new_count) + int(node.learn_count) + int(node.review_count)
                if rem > 0:
                    return int(node.deck_id), str(node.name), rem
    except Exception:
        pass
    return None


def _restore_default_selected_deck(col: Any, cfg: dict[str, Any] | None = None) -> None:
    """If deleting a temp deck leaves current deck on empty id=1, select the resolved core deck."""
    if col is None:
        return
    try:
        cur = col.decks.current()
        if cur is not None and int(cur.get("id", 0)) == 1:
            roles = deck_registry.resolve_roles(col, cfg)
            core_did = int(roles.get("core_did") or 0)
            if core_did > 0:
                col.decks.select(core_did)
    except Exception:
        pass


def cleanup_empty_temp_decks(col: Any, cfg: dict[str, Any] | None = None) -> int:
    """Silently remove temporary decks that already have 0 cards left to study."""
    if col is None:
        return 0
    rem_by_name: dict[str, int] = {}
    try:
        tree = col.sched.deck_due_tree()
        for node in getattr(tree, "children", []):
            if node.name in (FREE_DECK_NAME, DRILL_DECK_NAME, AHEAD_DECK_NAME):
                rem_by_name[str(node.name)] = int(node.new_count) + int(node.learn_count) + int(node.review_count)
    except Exception:
        pass

    cleaned = 0
    for name in (FREE_DECK_NAME, DRILL_DECK_NAME, AHEAD_DECK_NAME):
        d = col.decks.by_name(name)
        if d is None:
            continue
        did = int(d["id"])
        rem = rem_by_name.get(name)
        if rem is None:
            try:
                rem = int(col.decks.card_count(did, include_subdecks=False))
            except Exception:
                rem = 0
        if rem <= 0:
            try:
                col.sched.empty_filtered_deck(did)
            except Exception:
                pass
            try:
                col.decks.remove([did])
                cleaned += 1
            except Exception:
                pass
    if cleaned > 0:
        _restore_default_selected_deck(col, cfg)
    return cleaned


def find_next_due_deck(col: Any) -> tuple[int, int, str, int]:
    """Return (total_due, target_did, target_name, target_due) across regular decks."""
    if col is None:
        return 0, 0, "", 0
    temp_names = {FREE_DECK_NAME, DRILL_DECK_NAME, AHEAD_DECK_NAME}
    candidates: list[tuple[str, int, int]] = []
    total_due = 0
    try:
        tree = col.sched.deck_due_tree()
        for node in getattr(tree, "children", []):
            if getattr(node, "filtered", False) or node.name in temp_names:
                continue
            due = int(node.new_count) + int(node.learn_count) + int(node.review_count)
            total_due += due
            if due > 0:
                candidates.append((str(node.name), int(node.deck_id), due))
    except Exception:
        return 0, 0, "", 0

    candidates.sort(key=lambda x: x[0])
    if candidates:
        name, did, due = candidates[0]
        return total_due, did, name, due
    return total_due, 0, "", 0


def start_group_by_index(
    col: Any,
    deck_id: int,
    group_index: int,
    group_size: int = 20,
    reschedule: bool = False,
) -> tuple[int, int]:
    """Start practicing a specific 20-word group by deck ID and 1-based group index."""
    if col is None or not deck_id or group_index <= 0:
        return 0, 0
    groups = get_deck_groups(col, int(deck_id), group_size=group_size)
    for g in groups:
        if int(g["index"]) == int(group_index):
            return start_group_practice(col, g["cids"], reschedule=reschedule)
    return 0, 0


def has_temp_practice_deck(col: Any) -> bool:
    """Return True if any temporary filtered deck currently exists."""
    if col is None:
        return False
    return (
        col.decks.by_name(FREE_DECK_NAME) is not None
        or col.decks.by_name(DRILL_DECK_NAME) is not None
        or col.decks.by_name(AHEAD_DECK_NAME) is not None
    )


def cleanup_free_decks(col: Any, cfg: dict[str, Any] | None = None) -> int:
    """Empty and delete temporary free/drill/ahead filtered decks, returning cards safely."""
    if col is None:
        return 0
    cleaned = 0
    for name in (FREE_DECK_NAME, DRILL_DECK_NAME, AHEAD_DECK_NAME):
        d = col.decks.by_name(name)
        if d is not None:
            did = d["id"]
            try:
                col.sched.empty_filtered_deck(did)
            except Exception:
                pass
            try:
                col.decks.remove([did])
                cleaned += 1
            except Exception:
                pass
    if cleaned > 0:
        _restore_default_selected_deck(col, cfg)
    return cleaned


def list_practice_decks(col: Any) -> list[dict[str, Any]]:
    """List top-level regular decks available for group/random practice."""
    if col is None:
        return []
    out: list[dict[str, Any]] = []
    for d in col.decks.all():
        name = d.get("name", "")
        if "::" in name or name in (FREE_DECK_NAME, DRILL_DECK_NAME, AHEAD_DECK_NAME):
            continue
        if col.decks.is_filtered(d["id"]):
            continue
        did = int(d["id"])
        child_ids = [did] + [int(sub_id) for _, sub_id in col.decks.children(did)]
        placeholders = ",".join("?" for _ in child_ids)
        cnt = col.db.scalar(
            f"SELECT COUNT(*) FROM cards WHERE did IN ({placeholders}) OR odid IN ({placeholders})",
            *child_ids,
            *child_ids,
        ) or 0
        if cnt == 0:
            continue
        out.append({"id": did, "name": name, "count": int(cnt)})
    out.sort(key=lambda x: x["name"])
    return out


def _clean_word_preview(flds_str: str) -> str:
    raw = (flds_str.split("\x1f", 1)[0] or "").strip()
    txt = html.unescape(re.sub(r"<[^>]+>", "", raw))
    txt = re.sub(r"\s+", " ", txt).strip()
    if len(txt) > 22:
        txt = txt[:20] + "…"
    return txt or "?"


def get_deck_groups(col: Any, deck_id: int, group_size: int = 20) -> list[dict[str, Any]]:
    """Split a deck's cards into fixed-size groups with word previews & studied counts."""
    if col is None:
        return []
    child_ids = [int(deck_id)] + [int(sub_id) for _, sub_id in col.decks.children(deck_id)]
    placeholders = ",".join("?" for _ in child_ids)
    rows = col.db.all(
        f"""
        SELECT c.id, c.type, n.flds
        FROM cards c
        JOIN notes n ON c.nid = n.id
        WHERE c.did IN ({placeholders}) OR c.odid IN ({placeholders})
        ORDER BY c.nid ASC, c.ord ASC
        """,
        *child_ids,
        *child_ids,
    )
    groups: list[dict[str, Any]] = []
    for idx, start in enumerate(range(0, len(rows), group_size), start=1):
        chunk = rows[start : start + group_size]
        cids = [int(r[0]) for r in chunk]
        studied = sum(1 for r in chunk if int(r[1]) != 0)
        previews: list[str] = []
        for r in chunk[:3]:
            w = _clean_word_preview(r[2])
            if w not in previews:
                previews.append(w)
        groups.append(
            {
                "index": idx,
                "start": start + 1,
                "end": start + len(chunk),
                "cids": cids,
                "preview": ", ".join(previews),
                "studied": studied,
                "total": len(chunk),
            }
        )
    return groups


def _cleanup_other_temp_decks(col: Any, keep_name: str = "") -> None:
    """Return cards and remove other temporary filtered decks so they never steal from each other."""
    if col is None:
        return
    for name in (FREE_DECK_NAME, DRILL_DECK_NAME, AHEAD_DECK_NAME):
        if name == keep_name:
            continue
        d = col.decks.by_name(name)
        if d is not None:
            did = int(d["id"])
            try:
                col.sched.empty_filtered_deck(did)
            except Exception:
                pass
            try:
                col.decks.remove([did])
            except Exception:
                pass


def _prepare_free_filtered_deck(col: Any) -> int:
    _cleanup_other_temp_decks(col, keep_name=FREE_DECK_NAME)
    d = col.decks.by_name(FREE_DECK_NAME)
    if d is not None:
        did = int(d["id"])
        try:
            col.sched.empty_filtered_deck(did)
        except Exception:
            pass
        return did
    return 0


def start_group_practice(col: Any, group_cids: list[int], reschedule: bool = False) -> tuple[int, int]:
    """Create or rebuild free practice filtered deck from an exact list of card IDs."""
    if col is None or not group_cids:
        return 0, 0
    existing_did = _prepare_free_filtered_deck(col)
    fd = col.sched.get_or_create_filtered_deck(existing_did)
    fd.name = FREE_DECK_NAME
    fd.config.reschedule = bool(reschedule)
    del fd.config.search_terms[:]
    term = fd.config.search_terms.add()
    term.search = "cid:" + ",".join(str(x) for x in group_cids)
    term.limit = len(group_cids)
    term.order = 5  # 按添加顺序
    res = col.sched.add_or_update_filtered_deck(fd)
    did = int(res.id)
    cnt = int(col.decks.card_count(did, include_subdecks=False))
    return did, cnt


def start_random_practice(
    col: Any,
    deck_name: str | None,
    scope: str = "all",
    count: int = 20,
    reschedule: bool = False,
    mistake_tag: str = "拼写易错",
) -> tuple[int, int]:
    """Create or rebuild free practice filtered deck by deck, scope, and count."""
    if col is None:
        return 0, 0
    existing_did = _prepare_free_filtered_deck(col)

    clauses: list[str] = []
    if deck_name:
        escaped_deck = deck_name.replace('"', '\\"')
        clauses.append(f'deck:"{escaped_deck}"')
    if scope == "today":
        clauses.append("rated:1")
    elif scope == "studied":
        clauses.append("-is:new")
    elif scope == "new":
        clauses.append("is:new")
    elif scope == "mistakes":
        clauses.append(f"tag:{mistake_tag}")

    query = " ".join(clauses).strip() or "deck:*"
    matched = col.find_cards(query)
    if not matched:
        return 0, 0

    fd = col.sched.get_or_create_filtered_deck(existing_did)
    fd.name = FREE_DECK_NAME
    fd.config.reschedule = bool(reschedule)
    del fd.config.search_terms[:]
    term = fd.config.search_terms.add()
    term.search = query
    term.limit = int(count)
    term.order = 1  # 乱序
    res = col.sched.add_or_update_filtered_deck(fd)
    did = int(res.id)
    cnt = int(col.decks.card_count(did, include_subdecks=False))
    return did, cnt


def extend_deck_new_today(col: Any, deck_id: int, delta: int) -> None:
    """Increase today's new-card quota on a regular deck using Anki's native custom study."""
    if col is None or delta <= 0:
        return
    col.sched.custom_study(CustomStudyRequest(deck_id=int(deck_id), new_limit_delta=int(delta)))


def start_review_ahead(
    col: Any,
    deck_name: str | None,
    ahead_days: int = 3,
    count: int = 20,
) -> tuple[int, int]:
    """Create or rebuild rescheduling Review-Ahead filtered deck ordered by soonest due."""
    if col is None:
        return 0, 0
    _cleanup_other_temp_decks(col, keep_name=AHEAD_DECK_NAME)
    existing = col.decks.by_name(AHEAD_DECK_NAME)
    existing_did = 0
    if existing is not None:
        existing_did = int(existing["id"])
        try:
            col.sched.empty_filtered_deck(existing_did)
        except Exception:
            pass

    clauses = [f"prop:due>=1", f"prop:due<={int(ahead_days)}"]
    if deck_name:
        escaped = deck_name.replace('"', '\\"')
        clauses.append(f'deck:"{escaped}"')
    query = " ".join(clauses)
    matched = col.find_cards(query)
    if not matched:
        return 0, 0

    fd = col.sched.get_or_create_filtered_deck(existing_did)
    fd.name = AHEAD_DECK_NAME
    fd.config.reschedule = True
    del fd.config.search_terms[:]
    term = fd.config.search_terms.add()
    term.search = query
    term.limit = int(count)
    term.order = 6  # 按到期顺序（越快到期的越先复习）
    res = col.sched.add_or_update_filtered_deck(fd)
    did = int(res.id)
    cnt = int(col.decks.card_count(did, include_subdecks=False))
    return did, cnt


def start_mistake_drill(col: Any, tag: str, limit: int = 50) -> tuple[int, int]:
    """Create or rebuild non-rescheduling filtered deck for mistake-tag words cleanly."""
    if col is None or not tag.strip():
        return 0, 0
    _cleanup_other_temp_decks(col, keep_name=DRILL_DECK_NAME)
    existing = col.decks.by_name(DRILL_DECK_NAME)
    existing_did = 0
    if existing is not None:
        existing_did = int(existing["id"])
        try:
            col.sched.empty_filtered_deck(existing_did)
        except Exception:
            pass

    query = f"tag:{tag.strip()}"
    if not col.find_cards(query):
        return 0, 0

    fd = col.sched.get_or_create_filtered_deck(existing_did)
    fd.name = DRILL_DECK_NAME
    fd.config.reschedule = False
    del fd.config.search_terms[:]
    term = fd.config.search_terms.add()
    term.search = query
    term.limit = int(limit)
    term.order = 0
    res = col.sched.add_or_update_filtered_deck(fd)
    did = int(res.id)
    cnt = int(col.decks.card_count(did, include_subdecks=False))
    return did, cnt


def apply_early_review_weight(
    col: Any,
    card_id: int,
    orig_ivl: int,
    orig_stability: float,
    weight: float,
) -> tuple[int, float] | None:
    """Dampen FSRS interval & stability gain after an early review, preserving revlog."""
    if col is None or not (0.0 < weight < 1.0):
        return None
    c = col.get_card(card_id)
    if c.type != 2 or c.queue != 2:
        return None

    changed = False
    if c.ivl > orig_ivl:
        damped_ivl = max(orig_ivl, round(orig_ivl + (c.ivl - orig_ivl) * weight))
        delta = c.ivl - damped_ivl
        if delta > 0:
            c.ivl = damped_ivl
            c.due = c.due - delta
            changed = True

    if c.memory_state is not None and orig_stability > 0 and c.memory_state.stability > orig_stability:
        damped_s = orig_stability + (c.memory_state.stability - orig_stability) * weight
        c.memory_state = FsrsMemoryState(
            stability=damped_s,
            difficulty=c.memory_state.difficulty,
        )
        changed = True

    if changed:
        col.update_card(c)
    s_out = float(c.memory_state.stability) if c.memory_state is not None else 0.0
    return int(c.ivl), s_out


def get_deck_progress(col: Any, deck_id: int) -> tuple[int, int, int]:
    """Return (studied, total, unstudied) card counts for a deck and its subdecks."""
    if col is None or not deck_id:
        return 0, 0, 0
    child_ids = [int(deck_id)] + [int(sub_id) for _, sub_id in col.decks.children(int(deck_id))]
    placeholders = ",".join("?" for _ in child_ids)
    row = col.db.first(
        f"""
        SELECT COUNT(*), COALESCE(SUM(CASE WHEN type != 0 THEN 1 ELSE 0 END), 0)
        FROM cards
        WHERE did IN ({placeholders}) OR odid IN ({placeholders})
        """,
        *child_ids,
        *child_ids,
    )
    if not row:
        return 0, 0, 0
    total = int(row[0] or 0)
    studied = int(row[1] or 0)
    return studied, total, max(0, total - studied)


def build_free_practice_dialog(
    parent: Any,
    col: Any,
    get_cfg_fn: Callable[[], dict[str, Any]],
    set_mode_fn: Callable[[str], None],
    on_start_did_cb: Callable[[int], None],
    on_cleanup_cb: Callable[[], None],
    initial_deck_id: int | None = None,
    set_weight_fn: Callable[[float], None] | None = None,
    initial_tab: int = 0,
) -> QDialog:
    """Build cohesive Light/Dark PyQt6 dialog for 20-word group selection and free practice."""
    dlg = QDialog(parent)
    dlg.setWindowTitle(i18n.tr("fp_title"))
    dlg.setMinimumSize(500, 420)
    dlg.resize(540, 460)
    if i18n.is_rtl():
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app_theme.apply_dialog_theme(dlg)

    root = QVBoxLayout(dlg)
    root.setContentsMargins(16, 16, 16, 14)
    root.setSpacing(12)

    title_lbl = QLabel(i18n.tr("fp_title"), dlg)
    title_lbl.setObjectName("sqDlgTitle")
    root.addWidget(title_lbl)

    # Top card: Deck + Mode selector
    top_card = QFrame(dlg)
    top_card.setObjectName("sqCard")
    top_form = QHBoxLayout(top_card)
    top_form.setContentsMargins(12, 10, 12, 10)
    top_form.setSpacing(8)
    top_form.addWidget(QLabel(i18n.tr("fp_deck_lbl"), top_card))
    deck_combo = QComboBox(top_card)
    cfg_now = get_cfg_fn() if callable(get_cfg_fn) else {}
    roles = deck_registry.resolve_roles(col, cfg_now)
    core_did = int(roles.get("core_did") or 0)
    decks = list_practice_decks(col)
    default_idx = 0
    for idx, d in enumerate(decks):
        deck_combo.addItem(i18n.tr("fp_deck_cnt", name=d["name"], n=d["count"]), d["id"])
        if initial_deck_id and d["id"] == initial_deck_id:
            default_idx = idx
        elif not initial_deck_id and core_did and int(d["id"]) == core_did:
            default_idx = idx
    if decks:
        deck_combo.setCurrentIndex(default_idx)
    top_form.addWidget(deck_combo, 1)

    top_form.addWidget(QLabel(i18n.tr("fp_mode_lbl"), top_card))
    mode_combo = QComboBox(top_card)
    cur_mode = get_cfg_fn().get("mode", "syllable")
    mode_idx = 0
    for idx, (k, _lbl) in enumerate(_MODE_CHOICES):
        mode_combo.addItem(i18n.tr(f"mode_{k}_opt"), k)
        if k == cur_mode:
            mode_idx = idx
    mode_combo.setCurrentIndex(mode_idx)
    top_form.addWidget(mode_combo)
    root.addWidget(top_card)

    tabs = QTabWidget(dlg)

    # Tab 1: Group picker (20 words per group)
    tab_group = QWidget(dlg)
    tg_layout = QVBoxLayout(tab_group)
    tg_layout.setContentsMargins(8, 8, 8, 8)
    tg_layout.setSpacing(10)
    tg_hint = QLabel(i18n.tr("fp_grp_hint"), tab_group)
    tg_hint.setObjectName("sqDlgSub")
    tg_hint.setWordWrap(True)
    tg_layout.addWidget(tg_hint)

    group_list = QListWidget(tab_group)
    tg_layout.addWidget(group_list, 1)

    group_resched_cb = QCheckBox(i18n.tr("fp_chk_resched_grp"), tab_group)
    tg_layout.addWidget(group_resched_cb)

    start_group_btn = QPushButton(i18n.tr("fp_btn_start_grp"), tab_group)
    start_group_btn.setObjectName("sqPrimaryBtn")
    start_group_btn.setDefault(True)
    tg_layout.addWidget(start_group_btn)
    tabs.addTab(tab_group, i18n.tr("fp_tab_groups"))

    # Tab 2: Random free practice
    tab_rand = QWidget(dlg)
    tr_layout = QVBoxLayout(tab_rand)
    tr_layout.setContentsMargins(8, 8, 8, 8)
    tr_layout.setSpacing(10)
    tr_form = QFormLayout()
    tr_form.setVerticalSpacing(10)

    scope_combo = QComboBox(tab_rand)
    for k, tr_key in (
        ("all", "fp_sc_all"),
        ("today", "fp_sc_today"),
        ("studied", "fp_sc_studied"),
        ("new", "fp_sc_new"),
        ("mistakes", "fp_sc_mistakes"),
    ):
        scope_combo.addItem(i18n.tr(tr_key), k)

    count_combo = QComboBox(tab_rand)
    for n in (10, 20, 30, 50):
        count_combo.addItem(i18n.tr("fp_cnt_words", n=n), n)
    count_combo.setCurrentIndex(1)

    all_decks_cb = QCheckBox(i18n.tr("fp_chk_any_deck"), tab_rand)
    rand_resched_cb = QCheckBox(i18n.tr("fp_chk_resched"), tab_rand)

    tr_form.addRow(i18n.tr("fp_lbl_scope"), scope_combo)
    tr_form.addRow(i18n.tr("fp_lbl_count"), count_combo)
    tr_layout.addLayout(tr_form)
    tr_layout.addWidget(all_decks_cb)
    tr_layout.addWidget(rand_resched_cb)
    tr_layout.addStretch(1)

    start_rand_btn = QPushButton(i18n.tr("fp_btn_rand"), tab_rand)
    start_rand_btn.setObjectName("sqPrimaryBtn")
    tr_layout.addWidget(start_rand_btn)
    tabs.addTab(tab_rand, i18n.tr("fp_tab_random"))

    # Tab 3: Low-weight Review Ahead
    tab_ahead = QWidget(dlg)
    ta_layout = QVBoxLayout(tab_ahead)
    ta_layout.setContentsMargins(8, 8, 8, 8)
    ta_layout.setSpacing(10)
    ta_desc = QLabel(i18n.tr("fp_ahead_intro"), tab_ahead)
    ta_desc.setObjectName("sqDlgSub")
    ta_desc.setWordWrap(True)
    ta_layout.addWidget(ta_desc)

    ta_form = QFormLayout()
    ta_form.setVerticalSpacing(10)
    ahead_days_combo = QComboBox(tab_ahead)
    for d_val, d_key in (
        (1, "fp_days_1"),
        (3, "fp_days_3"),
        (7, "fp_days_7"),
        (14, "fp_days_14"),
        (30, "fp_days_30"),
    ):
        ahead_days_combo.addItem(i18n.tr(d_key), d_val)
    ahead_days_combo.setCurrentIndex(1)

    ahead_cnt_combo = QComboBox(tab_ahead)
    for n in (10, 20, 30, 50):
        ahead_cnt_combo.addItem(i18n.tr("fp_max_cards", n=n), n)
    ahead_cnt_combo.setCurrentIndex(1)

    ahead_weight_combo = QComboBox(tab_ahead)
    cur_w = float(get_cfg_fn().get("early_review_weight", 0.5))
    w_idx = 1
    for idx, (wv, wlbl) in enumerate(get_early_weight_choices()):
        ahead_weight_combo.addItem(wlbl, wv)
        if abs(wv - cur_w) < 0.05:
            w_idx = idx
    ahead_weight_combo.setCurrentIndex(w_idx)

    ahead_all_cb = QCheckBox(i18n.tr("fp_chk_any_ahead"), tab_ahead)
    ahead_all_cb.setChecked(True)

    ta_form.addRow(i18n.tr("fp_lbl_range"), ahead_days_combo)
    ta_form.addRow(i18n.tr("fp_lbl_rev_cnt"), ahead_cnt_combo)
    ta_form.addRow(i18n.tr("fp_lbl_weight"), ahead_weight_combo)
    ta_layout.addLayout(ta_form)
    ta_layout.addWidget(ahead_all_cb)
    ta_layout.addStretch(1)

    start_ahead_btn = QPushButton(i18n.tr("fp_btn_ahead"), tab_ahead)
    start_ahead_btn.setObjectName("sqPrimaryBtn")
    ta_layout.addWidget(start_ahead_btn)
    tabs.addTab(tab_ahead, i18n.tr("fp_tab_ahead"))
    if 0 <= initial_tab < tabs.count():
        tabs.setCurrentIndex(initial_tab)

    root.addWidget(tabs, 1)

    # Bottom bar
    bottom_row = QHBoxLayout()
    cleanup_btn = QPushButton(i18n.tr("fp_btn_cleanup"), dlg)
    cleanup_btn.setObjectName("sqWarnBtn")
    close_btn = QPushButton(i18n.tr("common_close"), dlg)
    close_btn.setObjectName("sqGhostBtn")
    qconnect(close_btn.clicked, dlg.reject)
    bottom_row.addWidget(cleanup_btn)
    bottom_row.addStretch(1)
    bottom_row.addWidget(close_btn)
    root.addLayout(bottom_row)

    def _populate_groups() -> None:
        group_list.clear()
        did = deck_combo.currentData()
        if did is None:
            return
        groups = get_deck_groups(col, int(did), group_size=20)
        for g in groups:
            txt = i18n.tr(
                "fp_grp_item",
                idx=g["index"],
                s=g["start"],
                e=g["end"],
                st=g["studied"],
                tot=g["total"],
                prev=g["preview"],
            )
            item = QListWidgetItem(txt)
            item.setData(Qt.ItemDataRole.UserRole, g["cids"])
            group_list.addItem(item)
        if groups:
            # Auto-select first group that still has unstudied cards, or group 1
            target_row = 0
            for idx, g in enumerate(groups):
                if g["studied"] < g["total"]:
                    target_row = idx
                    break
            group_list.setCurrentRow(target_row)

    def _apply_mode() -> None:
        chosen_mode = mode_combo.currentData()
        if chosen_mode:
            set_mode_fn(str(chosen_mode))

    def _on_start_group() -> None:
        item = group_list.currentItem()
        if item is None:
            app_theme.show_toast(i18n.tr("fp_err_pick_grp"), period=1800, kind="warn", parent=dlg)
            return
        cids = item.data(Qt.ItemDataRole.UserRole) or []
        _apply_mode()
        did, cnt = start_group_practice(col, cids, reschedule=group_resched_cb.isChecked())
        if cnt <= 0:
            app_theme.show_toast(i18n.tr("toast_group_empty"), period=2000, kind="warn", parent=dlg)
            return
        dlg.accept()
        on_start_did_cb(did)

    def _on_start_random() -> None:
        _apply_mode()
        scope = str(scope_combo.currentData() or "all")
        count = int(count_combo.currentData() or 20)
        deck_name = None
        if not all_decks_cb.isChecked():
            did = deck_combo.currentData()
            d_obj = col.decks.get(int(did)) if did is not None else None
            deck_name = d_obj["name"] if d_obj is not None else None
        mistake_tag = (get_cfg_fn().get("mistake_tag") or "拼写易错").strip()
        did, cnt = start_random_practice(
            col,
            deck_name=deck_name,
            scope=scope,
            count=count,
            reschedule=rand_resched_cb.isChecked(),
            mistake_tag=mistake_tag,
        )
        if cnt <= 0:
            app_theme.show_toast(i18n.tr("fp_err_empty_filter"), period=2200, kind="warn", parent=dlg)
            return
        dlg.accept()
        on_start_did_cb(did)

    def _on_start_ahead() -> None:
        _apply_mode()
        w = float(ahead_weight_combo.currentData() or 0.5)
        if set_weight_fn is not None:
            set_weight_fn(w)
        days = int(ahead_days_combo.currentData() or 3)
        cnt_lim = int(ahead_cnt_combo.currentData() or 20)
        deck_name = None
        if not ahead_all_cb.isChecked():
            did = deck_combo.currentData()
            d_obj = col.decks.get(int(did)) if did is not None else None
            deck_name = d_obj["name"] if d_obj is not None else None
        did, cnt = start_review_ahead(col, deck_name=deck_name, ahead_days=days, count=cnt_lim)
        if cnt <= 0:
            app_theme.show_toast(i18n.tr("fp_err_no_ahead", d=days), period=2400, kind="info", parent=dlg)
            return
        dlg.accept()
        on_start_did_cb(did)

    def _on_cleanup() -> None:
        n = cleanup_free_decks(col)
        on_cleanup_cb()
        if n > 0:
            app_theme.show_toast(i18n.tr("toast_temp_cleared"), period=2000, kind="success", parent=dlg)
        else:
            app_theme.show_toast(i18n.tr("toast_no_temp"), period=1800, kind="info", parent=dlg)
        _populate_groups()

    qconnect(deck_combo.currentIndexChanged, lambda _i: _populate_groups())
    qconnect(start_group_btn.clicked, _on_start_group)
    qconnect(group_list.itemDoubleClicked, lambda _it: _on_start_group())
    qconnect(start_rand_btn.clicked, _on_start_random)
    qconnect(start_ahead_btn.clicked, _on_start_ahead)
    qconnect(cleanup_btn.clicked, _on_cleanup)

    _populate_groups()
    return dlg
