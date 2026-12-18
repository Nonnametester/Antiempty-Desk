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
    from . import app_theme, deck_registry, i18n, languages, proficiency
else:
    import app_theme
    import deck_registry
    import i18n
    import languages
    import proficiency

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

# A temporary deck can be rebuilt with the same ID. Reset on every rebuild.
_smart_did = 0
_smart_regular = False
_smart_mixed = False
_manual_resume: tuple[int, str] = (0, "")


def set_session_mode(did: int, mode: str) -> None:
    global _manual_resume
    _manual_resume = (did, mode)


def saved_mode(did: int) -> str:
    return _manual_resume[1] if _manual_resume[0] == did else ""


def session_mode(card: Any) -> str:
    return saved_mode(getattr(card, "did", 0)) or saved_mode(-1)


def smart_for_deck(did: int) -> bool:
    return did == _smart_did and not _smart_regular


def set_smart_deck(did: int = 0, *, regular: bool = False, mixed: bool = False) -> None:
    global _smart_did, _smart_regular, _smart_mixed
    set_session_mode(0, "")
    _smart_mixed = mixed
    _smart_regular = regular
    _smart_did = int(did)


def is_smart_card(card: Any) -> bool:
    # A normal review queue can draw from any of its subdecks.
    return _smart_regular or bool(_smart_did and getattr(card, "did", None) == _smart_did)


def mixed_session() -> bool:
    return _smart_mixed


def end_regular_session() -> None:
    if _smart_regular or saved_mode(-1):
        set_smart_deck()


def next_regular(col, current, cfg):
    """Suggest one other top-level queue, never change the current selection."""
    deck = col.decks.get(current, default=False)
    if not deck or "::" in deck["name"] or col.decks.is_filtered(current):
        return None
    choices = []
    for node in col.sched.deck_due_tree().children:
        did = int(node.deck_id)
        if did == current or node.filtered or col.decks.is_filtered(did):
            continue
        learn, review, new = int(node.learn_count), int(node.review_count), int(node.new_count)
        if learn + review + new:
            choices.append((bool(learn), bool(review), learn+review, new, did, str(node.name)))
    if not choices:
        return None
    _, _, due, new, did, name = max(choices) if cfg.get("smart_enabled", True) else min(choices, key=lambda x:x[-1])
    return did, name, due+new


def smart_daily_target(col: Any, preferred: int) -> int:
    """Let the scheduler decide individual cards, prioritizing learning and due reviews."""
    choices = []
    for node in col.sched.deck_due_tree().children:
        did = int(node.deck_id)
        if node.filtered or col.decks.is_filtered(did):
            continue
        learn, review, new = int(node.learn_count), int(node.review_count), int(node.new_count)
        if learn + review + new:
            choices.append((bool(learn), bool(review), did == preferred, learn + review, new, did))
    return max(choices)[-1] if choices else 0


def round_retries(col, session, did):
    if not did or did != session.deck or not session.difficult or pending_count(col):
        return {"all": []}
    ids = list(session.difficult)
    valid = set()
    for i in range(0, len(ids), 400):
        subset = ",".join(map(str, ids[i:i+400]))
        valid.update(col.find_cards("cid:" + subset + " -is:suspended -is:buried -deck:filtered"))
    return session.retry_sets(valid)


def five_minute_cards(col, did):
    """Review only studied cards, never displace a filtered queue or pull future new cards."""
    import statistics
    if not did or not col.decks.get(did, default=False) or col.decks.is_filtered(did):
        return []
    _, ids = _scope(col, did)
    placeholders = ",".join("?" for _ in ids)
    scope = f"c.did in ({placeholders}) and c.odid=0 and c.queue=2 and c.type=2"
    recent = col.db.list(f"select r.time from revlog r join cards c on r.cid=c.id where {scope} "
                         "and r.ease between 1 and 4 and r.time between 1200 and 60000 "
                         "order by r.id desc limit 60", *ids)
    seconds = statistics.median(recent)/1000 if len(recent) >= 8 else 15
    limit = max(4, min(30, int(300/(seconds+2))))
    # Prefer cards closer to review and previously forgotten ones. Keep the query bounded.
    return list(col.db.list(f"select c.id from cards c where {scope} "
                            "order by c.due, c.lapses desc, c.id limit ?", *ids, limit))


def smart_extra(col: Any, deck_id: int, cfg: dict[str, Any]) -> tuple[int, int]:
    """Only create an unscheduled queue when no unfinished filtered session would be displaced."""
    if pending_count(col):
        return 0, 0
    deck = col.decks.get(deck_id, default=False) if deck_id else None
    if not deck or col.decks.is_filtered(deck_id):
        return 0, 0
    name = str(deck["name"])
    query = 'deck:"' + languages.escape_anki_search_val(name) + '" -is:suspended -is:buried -deck:filtered'
    eligible = list(col.find_cards(query))
    if not eligible:
        return 0, 0
    profile = proficiency.get_plan_profile(cfg)
    studied = set(col.find_cards(query + " -is:new"))
    recent = set(col.find_cards(query + " rated:1"))
    limit = practice_budget(profile, len(recent))
    if cfg.get("_lighter"):
        limit = max(5, limit//2)
    groups = get_deck_groups(col, deck_id, previews=False)
    allowed = set(eligible)
    first = _active_group(groups, allowed, studied, recent)
    if cfg.get("smart_single_group"):
        groups = groups[first:first+1]
        first = 0
        eligible = [cid for g in groups for cid in g["cids"] if cid in allowed]
        allowed = set(eligible)
    weak = proficiency.weak_practice_cards(col, eligible, max(1, limit * 2 // 3))
    explore = cfg.get("smart_explore") and not cfg.get("_lighter") and not cfg.get("smart_single_group")
    chosen = _extra_candidates(groups, first, allowed, studied, recent, weak, limit, explore)
    shuffle = not cfg.get("smart_single_group") and (
        bool(weak) or len(studied) * 2 >= len(eligible) or profile["date_driven"])
    return start_group_practice(col, chosen, reschedule=False, shuffle=shuffle)


def _active_group(groups, allowed, studied, recent):
    """Continue unseen items first. After completion prefer a group not practised today."""
    best, score = 0, -1
    for i, group in enumerate(groups):
        usable = [cid for cid in group["cids"] if cid in allowed]
        if any(cid not in studied and cid not in recent for cid in usable):
            return i
        if usable:
            fresh = sum(cid not in recent for cid in usable)
            if fresh > score:
                best, score = i, fresh
    return best


def _extra_candidates(groups, first, allowed, studied, recent, weak, limit, explore):
    """Pure selection policy. Stop once full and never accept IDs outside the caller's scope."""
    chosen = list(dict.fromkeys(cid for cid in weak if cid in allowed))[:limit]
    seen = set(chosen)
    for repeat in (False, True):
        for offset in range(len(groups)):
            if len(chosen) >= limit:
                break
            for cid in groups[(first+offset) % len(groups)]["cids"]:
                if cid in allowed and cid not in seen and (cid in recent) == repeat:
                    chosen.append(cid)
                    seen.add(cid)
                    if len(chosen) >= limit:
                        break
    if explore and len(chosen) == limit and limit > 1:
        future = next((cid for g in groups[first+3:] for cid in g["cids"]
                       if cid in allowed and cid not in studied and cid not in recent and cid not in seen), None)
        if future:
            chosen[-1] = future
    return chosen


def practice_budget(profile: dict[str, Any], recent: int) -> int:
    # Keep an optional short round even when today's target has been met.
    capacity = min(profile["daily_mins"] * 2, profile["sustainable_new_per_day"] * 2)
    return max(5, min(60, capacity - recent))


_MODE_CHOICES = [
    ("syllable", "音节拼写"),
    ("blind", "纯盲拼听写（进阶）"),
    ("context", "语境填空"),
    ("shadow", "看词音节跟打（入门）"),
    ("listen", "纯盲听辨词（只听声音）"),
    ("off", "极速听读（关闭拼写）"),
]


def short_deck_label(name: str) -> str:
    """Strip parenthetical suffixes for compact Hero & inline group tabs."""
    clean = re.sub(r"[（(][^（）()]*[）)]\s*$", "", (name or "").strip()).strip()
    return clean or (name or "").strip()


_TEMP_NAMES = (FREE_DECK_NAME, DRILL_DECK_NAME, AHEAD_DECK_NAME)


def _temporary_id(col: Any, name: str) -> int | None:
    """0 for unused, None for ambiguous/unsafe, positive for a temporary filtered deck."""
    try:
        deck = col.decks.by_name(name)
        if deck is None:
            return 0
        did = int(deck["id"])
        if name in _TEMP_NAMES and col.decks.is_filtered(did) and not list(col.decks.children(did)):
            return did
    except Exception:
        pass
    return None


def temporary_names(col: Any) -> tuple[str, ...]:
    return tuple(name for name in _TEMP_NAMES if _temporary_id(col, name))


def is_ahead_card(col: Any, card: Any) -> bool:
    return bool(getattr(card, "odid", 0)) and int(card.did) == _temporary_id(col, AHEAD_DECK_NAME)


def _retire(col: Any, name: str, *, only_empty: bool = False) -> bool:
    did = _temporary_id(col, name)
    if not did:
        return False
    try:
        # Due count can be zero while a learning step is still waiting.
        if only_empty and col.decks.card_count(did, include_subdecks=False):
            return False
        col.sched.empty_filtered_deck(did)
        if col.decks.card_count(did, include_subdecks=False):
            return False
        col.decks.remove([did])
        if _series.get("deck") == did:
            clear_series()
        if _smart_did == did or saved_mode(did):
            set_smart_deck()
        return True
    except Exception:
        return False


def _pending_decks(col: Any):
    """Include waiting cards, even if the scheduler has no due cards at the moment."""
    if col is not None:
        for name in _TEMP_NAMES:
            did = _temporary_id(col, name)
            if did:
                remaining = int(col.decks.card_count(did, include_subdecks=False))
                if remaining:
                    yield did, name, remaining


def get_active_temp_deck(col: Any) -> tuple[int, str, int] | None:
    return next(_pending_decks(col), None)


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
    cleaned = sum(_retire(col, name, only_empty=True) for name in _TEMP_NAMES)
    if cleaned > 0:
        _restore_default_selected_deck(col, cfg)
    return cleaned


def find_next_due_deck(col: Any, *, strict: bool = False) -> tuple[int, int, str, int]:
    """Return (total_due, target_did, target_name, target_due) across regular decks."""
    if col is None:
        return 0, 0, "", 0
    temp_names = {FREE_DECK_NAME, DRILL_DECK_NAME, AHEAD_DECK_NAME}
    candidates: list[tuple[str, int, int]] = []
    total_due = 0
    try:
        tree = col.sched.deck_due_tree()
        for node in getattr(tree, "children", []):
            if getattr(node, "filtered", False) or (node.name in temp_names and col.decks.is_filtered(int(node.deck_id))):
                continue
            due = int(node.new_count) + int(node.learn_count) + int(node.review_count)
            total_due += due
            if due > 0:
                candidates.append((str(node.name), int(node.deck_id), due))
    except Exception:
        if strict:
            raise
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
    if not col.decks.get(deck_id, default=False) or col.decks.is_filtered(deck_id):
        return 0, 0
    groups = get_deck_groups(col, int(deck_id), group_size=group_size, offset=group_index-1, limit=1, previews=False)
    for g in groups:
        if int(g["index"]) == int(group_index):
            return start_group_practice(col, g["cids"], reschedule=reschedule)
    return 0, 0


def has_temp_practice_deck(col: Any) -> bool:
    """Return True if any temporary filtered deck currently exists."""
    if col is None:
        return False
    return any(_temporary_id(col, name) for name in _TEMP_NAMES)


def cleanup_free_decks(col: Any, cfg: dict[str, Any] | None = None) -> int:
    """Only retire filtered decks after returning their cards."""
    if col is None:
        return 0
    cleaned = sum(_retire(col, name) for name in _TEMP_NAMES)
    if cleaned > 0:
        _restore_default_selected_deck(col, cfg)
    return cleaned


def get_all_decks_progress(col: Any) -> dict[int, tuple[int, int, int]]:
    """Compute (studied, total, mature) for every top-level regular deck (incl. subdecks) in ONE SQL pass."""
    if col is None:
        return {}
    temp_names = {FREE_DECK_NAME, DRILL_DECK_NAME, AHEAD_DECK_NAME}
    top_by_name: dict[str, int] = {}
    did_to_top: dict[int, int] = {}
    all_decks = list(col.decks.all())
    for d in all_decks:
        name = str(d.get("name", ""))
        did = int(d["id"])
        if "::" not in name:
            if col.decks.is_filtered(did):
                continue
            top_by_name[name] = did
            did_to_top[did] = did
    for d in all_decks:
        name = str(d.get("name", ""))
        if "::" in name:
            root_name = name.split("::", 1)[0]
            top_did = top_by_name.get(root_name)
            if top_did is not None:
                did_to_top[int(d["id"])] = top_did

    totals: dict[int, int] = {tid: 0 for tid in top_by_name.values()}
    studied_map: dict[int, int] = {tid: 0 for tid in top_by_name.values()}
    mature_map: dict[int, int] = {tid: 0 for tid in top_by_name.values()}
    try:
        rows = col.db.all(
            """
            SELECT CASE WHEN odid > 0 THEN odid ELSE did END AS home_did,
                   COUNT(*),
                   SUM(CASE WHEN type != 0 THEN 1 ELSE 0 END),
                   SUM(CASE WHEN type = 2 AND ivl >= 21 THEN 1 ELSE 0 END)
            FROM cards
            GROUP BY home_did
            """
        )
        for home_did, cnt, st_cnt, mat_cnt in rows:
            top_did = did_to_top.get(int(home_did or 0))
            if top_did is not None:
                totals[top_did] = totals.get(top_did, 0) + int(cnt or 0)
                studied_map[top_did] = studied_map.get(top_did, 0) + int(st_cnt or 0)
                mature_map[top_did] = mature_map.get(top_did, 0) + int(mat_cnt or 0)
    except Exception:
        pass
    return {tid: (studied_map[tid], totals[tid], mature_map[tid]) for tid in top_by_name.values()}


def list_practice_decks(
    col: Any,
    progress_map: dict[int, tuple[int, int, int]] | None = None,
    cfg: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """List top-level regular decks available for group/random practice (single SQL pass)."""
    if col is None:
        return []
    pmap = progress_map if progress_map is not None else get_all_decks_progress(col)
    out: list[dict[str, Any]] = []
    for d in col.decks.all():
        name = d.get("name", "")
        if "::" in name:
            continue
        did = int(d["id"])
        if col.decks.is_filtered(did):
            continue
        cnt = int((pmap.get(did) or (0, 0, 0))[1])
        if cnt == 0:
            continue
        d_lang = languages.detect_deck_language(col, did, deck_name=name)
        out.append({"id": did, "name": name, "count": cnt, "lang": d_lang})
    return deck_registry.sort_decks(out, cfg)


def _clean_word_preview(flds_str: str) -> str:
    raw = re.sub(r"\[sound:[^\]]+\]", "", flds_str.split("\x1f", 1)[0], flags=re.I).strip()
    txt = html.unescape(re.sub(r"<[^>]+>", "", raw))
    txt = re.sub(r"\s+", " ", txt).strip()
    if len(txt) > 22:
        txt = txt[:20] + "…"
    return txt or "?"


GROUP_PAGE_SIZE = 9
SERIES_SIZE = 20
_series = {}


def clear_series():
    _series.clear()


def series_snapshot(col, did):
    """Only a matching, unmodified preview queue owns its continuation."""
    if not _series or _series.get("deck") != did or _series.get("day") != col.sched.today:
        return {}
    if _temporary_id(col, FREE_DECK_NAME) != did:
        return {}
    deck = col.decks.get(did, default=False)
    if not deck or deck.get("resched", True) or deck.get("terms") != _series.get("terms"):
        return {}
    return dict(_series)


def restore_series(col, did, state):
    clear_series()
    if not isinstance(state, dict):
        return
    if not all(type(state.get(k)) is int and 0 < state[k] < 2**63
               for k in ("deck", "source", "anchor")):
        return
    _series.update(state)
    if not series_snapshot(col, did):
        clear_series()


def series_candidates(col, source, *, group=0, anchor=0):
    """Start at an original group boundary, then seek past the last card of the prior round."""
    if not col.decks.get(source, default=False) or col.decks.is_filtered(source):
        return []
    scope, ids = _scope(col, source)
    order = "c.nid,c.ord,c.id"
    if anchor:
        key = col.db.first(f"select {order} from cards c where c.id=? and {scope}", anchor, *ids)
        comparison = ">"
    elif 0 < group <= 999999999:
        key = col.db.first(f"select {order} from cards c where {scope} order by {order} limit 1 offset ?",
                           *ids, (group-1)*SERIES_SIZE)
        comparison = ">="
    else:
        return []
    if not key:
        return []
    # Original numbering includes unavailable cards. Filter only after locating the boundary.
    return list(col.db.list(f"select c.id from cards c where c.did in ({','.join('?' for _ in ids)}) "
                            f"and c.odid=0 and c.queue>=0 and ({order}) {comparison} (?,?,?) "
                            f"order by {order} limit ?", *ids, *key, SERIES_SIZE))


def series_next(col, did):
    state = series_snapshot(col, did)
    if not state or pending_count(col):
        return None
    cards = series_candidates(col, state["source"], anchor=state["anchor"])
    if not cards:
        return None
    return state, cards


def start_series_round(col, source, cards):
    if not cards or pending_count(col):
        return 0, 0
    did, count = start_group_practice(col, cards, reschedule=False)
    if did and count == len(cards):
        deck = col.decks.get(did)
        _series.update(deck=did, day=col.sched.today, source=source,
                       anchor=cards[-1], terms=deck["terms"])
    return did, count


def _scope(col: Any, deck_id: int) -> tuple[str, list[int]]:
    ids = [int(deck_id)] + [int(sub) for _, sub in col.decks.children(deck_id)]
    placeholders = ",".join("?" for _ in ids)
    return f"(CASE WHEN c.odid > 0 THEN c.odid ELSE c.did END) IN ({placeholders})", ids


def group_page(col: Any, deck_id: int, page: int) -> tuple[list[dict], int, int]:
    """Clamp a one-based page after edits or sync. Page zero finds the first unfinished group."""
    scope, ids = _scope(col, deck_id)
    count = int(col.db.scalar(f"select count(*) from cards c where {scope}", *ids))
    pages = max(1, (count + GROUP_PAGE_SIZE * 20 - 1) // (GROUP_PAGE_SIZE * 20))
    if page == 0 and pages > 1:
        first = col.db.first(f"select c.nid,c.ord from cards c where {scope} and c.type=0 and c.queue>=0 and c.odid=0 "
                             "order by c.nid,c.ord limit 1", *ids)
        if first:
            before = col.db.scalar(f"select count(*) from cards c where {scope} and (c.nid,c.ord)<(?,?)",
                                   *ids, *first)
            page = int(before) // (20 * GROUP_PAGE_SIZE) + 1
    page = min(pages, max(1, page))
    groups = get_deck_groups(col, deck_id, offset=(page-1)*GROUP_PAGE_SIZE, limit=GROUP_PAGE_SIZE)
    return groups, page, pages


def get_deck_groups(col: Any, deck_id: int, group_size: int = 20, *, offset: int = 0,
                    limit: int | None = None, previews: bool = True) -> list[dict[str, Any]]:
    """Load IDs and study state first. Fetch text only for the first three previews per group."""
    if col is None:
        return []
    group_size = max(1, int(group_size))
    scope, ids = _scope(col, deck_id)
    row_offset = max(0, offset) * group_size
    rows = col.db.all(f"select c.id,c.type,c.nid,c.queue>=0 and c.odid=0 from cards c where {scope} "
                      "order by c.nid,c.ord limit ? offset ?", *ids,
                      -1 if limit is None else limit * group_size, row_offset)
    labels = {}
    if previews:
        notes = list(dict.fromkeys(r[2] for i,r in enumerate(rows) if i % group_size < 3))
        for start in range(0,len(notes),500):
            batch = notes[start:start+500]
            params = ",".join("?" for _ in batch)
            labels.update(col.db.all(f"select id,flds from notes where id in ({params})", *batch))
    groups: list[dict[str, Any]] = []
    for idx, pos in enumerate(range(0, len(rows), group_size), start=offset+1):
        start = row_offset + pos
        chunk = rows[pos : pos + group_size]
        cids = [int(r[0]) for r in chunk]
        studied = sum(1 for r in chunk if int(r[1]) != 0)
        names: list[str] = []
        for r in chunk[:3]:
            if r[2] in labels:
                w = _clean_word_preview(labels[r[2]])
                if w not in names:
                    names.append(w)
        groups.append(
            {
                "index": idx,
                "start": start + 1,
                "end": start + len(chunk),
                "cids": cids,
                "preview": ", ".join(names),
                "studied": studied,
                **({"available": 0} if not any(r[3] for r in chunk) else {}),
                "total": len(chunk),
            }
        )
    return groups


def pending_count(col: Any) -> int:
    return sum(count for _, _, count in _pending_decks(col))


def confirm_close(parent: Any, col: Any) -> bool:
    remaining = pending_count(col)
    return not remaining or app_theme.show_confirm_dialog(
        parent, i18n.tr("menu_clear_temp"), i18n.tr("practice_close", n=remaining),
        confirm_text=i18n.tr("fp_btn_cleanup"), cancel_text=i18n.tr("common_cancel"))


def _prepare_practice(col: Any, target: str) -> int | None:
    did = _temporary_id(col, target)
    if did is None or pending_count(col):
        return None
    if did:
        try:
            col.sched.empty_filtered_deck(did)
        except Exception:
            return None
    set_smart_deck()
    clear_series()
    for name in _TEMP_NAMES:
        if name != target:
            _retire(col, name, only_empty=True)
    return did


def start_group_practice(col: Any, group_cids: list[int], reschedule: bool = False, *, shuffle: bool = False) -> tuple[int, int]:
    """Create or rebuild free practice filtered deck from an exact list of card IDs."""
    if col is None or not group_cids:
        return 0, 0
    group_cids = list(dict.fromkeys(int(cid) for cid in group_cids if int(cid) > 0))
    if not group_cids:
        return 0, 0
    search = "cid:" + ",".join(map(str, group_cids)) + " -is:suspended -is:buried"
    if not col.find_cards(search + " -deck:filtered"):
        return 0, 0
    existing_did = _prepare_practice(col, FREE_DECK_NAME)
    if existing_did is None:
        return 0, 0
    fd = col.sched.get_or_create_filtered_deck(existing_did)
    fd.name = FREE_DECK_NAME
    fd.config.reschedule = bool(reschedule)
    del fd.config.search_terms[:]
    term = fd.config.search_terms.add()
    term.search = search
    term.limit = len(group_cids)
    term.order = 1 if shuffle else 5  # 随机或按添加顺序
    res = col.sched.add_or_update_filtered_deck(fd)
    did = int(res.id)
    cnt = int(col.decks.card_count(did, include_subdecks=False))
    return did, cnt


def start_deck_rebrush(
    col: Any,
    deck_id: int,
    max_cards: int = 60,
    reschedule: bool = False,
) -> tuple[int, int]:
    """Immediately re-drill a deck without modifying FSRS schedule.

    - Decks with <= max_cards cards: replay the entire deck in order.
    - Larger decks: replay cards studied today in this deck (up to max_cards),
      falling back to the first 30 cards of the deck in order.
    """
    if col is None or int(deck_id or 0) <= 0:
        return 0, 0
    deck = col.decks.get(int(deck_id))
    if deck is None:
        return 0, 0
    deck_name = str(deck.get("name") or "")
    if not deck_name:
        return 0, 0

    child_ids = [int(deck_id)] + [int(sub_id) for _, sub_id in col.decks.children(int(deck_id))]
    placeholders = ",".join("?" for _ in child_ids)
    all_rows = col.db.all(
        f"""
        SELECT c.id
        FROM cards c
        WHERE (CASE WHEN c.odid > 0 THEN c.odid ELSE c.did END) IN ({placeholders})
        ORDER BY c.nid ASC, c.ord ASC
        """,
        *child_ids,
    )
    all_cids = [int(r[0]) for r in all_rows]
    if not all_cids:
        return 0, 0

    cap = max(1, int(max_cards))
    if len(all_cids) <= cap:
        chosen_cids = all_cids
    else:
        escaped = languages.escape_anki_search_val(deck_name)
        today_cids = [int(x) for x in col.find_cards(f'deck:"{escaped}" rated:1')]
        if today_cids:
            chosen_cids = today_cids[:cap]
        else:
            chosen_cids = all_cids[: min(30, cap)]
    return start_group_practice(col, chosen_cids, reschedule=reschedule)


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

    clauses: list[str] = []
    if deck_name:
        escaped_deck = languages.escape_anki_search_val(deck_name)
        clauses.append(f'deck:"{escaped_deck}"')
    if scope == "today":
        clauses.append("rated:1")
    elif scope == "studied":
        clauses.append("-is:new")
    elif scope == "new":
        clauses.append("is:new")
    elif scope == "mistakes":
        t_q = languages.format_tag_search(mistake_tag)
        if t_q:
            clauses.append(t_q)

    query = " ".join(clauses).strip() or "deck:*"
    query += " -is:suspended -is:buried"
    if scope == "weak":
        candidates = col.find_cards(query + " -deck:filtered")
        selected = proficiency.weak_practice_cards(col, candidates, count)
        return start_group_practice(col, selected, reschedule=False)
    if not col.find_cards(query):
        return 0, 0

    existing_did = _prepare_practice(col, FREE_DECK_NAME)
    if existing_did is None:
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


def ahead_query(deck_name: str | None, ahead_days: int) -> str:
    clauses = ["is:review", "-is:learn", "prop:due>=1", f"prop:due<={int(ahead_days)}"]
    if deck_name:
        escaped = languages.escape_anki_search_val(deck_name)
        clauses.append(f'deck:"{escaped}"')
    query = " ".join(clauses)
    query += " -is:suspended -is:buried -deck:filtered"
    return query


def ahead_preview(col, deck_name=None, windows=(3, 7, 30)):
    for days in windows:
        count = len(col.find_cards(ahead_query(deck_name, days)))
        if count:
            return min(count, 20), days
    return 0, windows[-1]


def mistake_query(tag: str) -> str:
    term = languages.format_tag_search(tag)
    return term + " -is:suspended -is:buried -deck:filtered" if term else ""


def start_review_ahead(
    col: Any,
    deck_name: str | None,
    ahead_days: int = 3,
    count: int = 20,
) -> tuple[int, int]:
    """Create or rebuild rescheduling Review-Ahead filtered deck ordered by soonest due."""
    if col is None:
        return 0, 0
    query = ahead_query(deck_name, ahead_days)
    if not col.find_cards(query):
        return 0, 0

    existing_did = _prepare_practice(col, AHEAD_DECK_NAME)
    if existing_did is None:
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
    query = mistake_query(tag)
    if not query:
        return 0, 0
    if not col.find_cards(query):
        return 0, 0

    existing_did = _prepare_practice(col, DRILL_DECK_NAME)
    if existing_did is None:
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
        WHERE (CASE WHEN odid > 0 THEN odid ELSE did END) IN ({placeholders})
        """,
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
    dlg.setMinimumSize(640, 520)
    dlg.resize(680, 560)
    if i18n.is_rtl():
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app_theme.apply_dialog_theme(dlg)

    root = QVBoxLayout(dlg)
    root.setContentsMargins(20, 18, 20, 16)
    root.setSpacing(12)

    title_lbl = QLabel(i18n.tr("fp_title"), dlg)
    title_lbl.setObjectName("sqDlgTitle")
    root.addWidget(title_lbl)

    # Top card: Clean 2-row FormLayout so both Deck and Mode selectors get full width with zero clipping
    top_card = QFrame(dlg)
    top_card.setObjectName("sqCard")
    top_form = QFormLayout(top_card)
    top_form.setContentsMargins(14, 12, 14, 12)
    top_form.setHorizontalSpacing(10)
    top_form.setVerticalSpacing(9)
    top_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

    deck_combo = app_theme.tune_combo(QComboBox(top_card), min_chars=16)
    cfg_now = get_cfg_fn() if callable(get_cfg_fn) else {}
    roles = deck_registry.resolve_roles(col, cfg_now)
    core_did = int(roles.get("core_did") or 0)
    decks = list_practice_decks(col, cfg=cfg_now)
    default_idx = 0
    for idx, d in enumerate(decks):
        deck_combo.addItem(i18n.tr("fp_deck_cnt", name=d["name"], n=d["count"]), d["id"])
        if initial_deck_id and d["id"] == initial_deck_id:
            default_idx = idx
        elif not initial_deck_id and core_did and int(d["id"]) == core_did:
            default_idx = idx
    if decks:
        deck_combo.setCurrentIndex(default_idx)
    top_form.addRow(i18n.tr("fp_deck_lbl"), deck_combo)

    mode_combo = app_theme.tune_combo(QComboBox(top_card), min_chars=16)
    cur_mode = get_cfg_fn().get("mode", "syllable")
    mode_idx = 1
    mode_combo.addItem(i18n.tr("fp_smart"), "smart")
    for idx, (k, _lbl) in enumerate(_MODE_CHOICES, 1):
        mode_combo.addItem(i18n.tr(f"mode_{k}_opt"), k)
        if k == cur_mode:
            mode_idx = idx
    mode_combo.setCurrentIndex(0 if cfg_now.get("smart_enabled", True) else mode_idx)
    top_form.addRow(i18n.tr("fp_mode_lbl"), mode_combo)
    root.addWidget(top_card)

    tabs = QTabWidget(dlg)
    if tabs.tabBar() is not None:
        tabs.tabBar().setDrawBase(False)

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

    group_resched_cb = app_theme.make_wrap_checkbox(i18n.tr("fp_chk_resched_grp"), tab_group)
    tg_layout.addWidget(group_resched_cb)

    start_group_btn = QPushButton(app_theme.qt_text(i18n.tr("fp_btn_start_grp")), tab_group)
    start_group_btn.setObjectName("sqPrimaryBtn")
    start_group_btn.setAutoDefault(False)
    tg_layout.addWidget(start_group_btn)
    tabs.addTab(tab_group, app_theme.qt_text(i18n.tr("fp_tab_groups")))

    # Tab 2: Random free practice
    tab_rand = QWidget(dlg)
    tr_layout = QVBoxLayout(tab_rand)
    tr_layout.setContentsMargins(8, 8, 8, 8)
    tr_layout.setSpacing(10)
    tr_form = QFormLayout()
    tr_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
    tr_form.setVerticalSpacing(10)

    scope_combo = app_theme.tune_combo(QComboBox(tab_rand), min_chars=10)
    for k, tr_key in (
        ("all", "fp_sc_all"),
        ("today", "fp_sc_today"),
        ("studied", "fp_sc_studied"),
        ("new", "fp_sc_new"),
        ("mistakes", "fp_sc_mistakes"),
        ("weak", "fp_sc_weak"),
    ):
        scope_combo.addItem(i18n.tr(tr_key), k)

    count_combo = app_theme.tune_combo(QComboBox(tab_rand), min_chars=8)
    for n in (10, 20, 30, 50):
        count_combo.addItem(i18n.tr("fp_cnt_words", n=n), n)
    count_combo.setCurrentIndex(1)

    all_decks_cb = app_theme.make_wrap_checkbox(i18n.tr("fp_chk_any_deck"), tab_rand)
    rand_resched_cb = app_theme.make_wrap_checkbox(i18n.tr("fp_chk_resched"), tab_rand)

    def _scope_changed(*_args: Any) -> None:
        weak = scope_combo.currentData() == "weak"
        if weak:
            rand_resched_cb.setChecked(False)
        rand_resched_cb.setEnabled(not weak)

    qconnect(scope_combo.currentIndexChanged, _scope_changed)
    tr_form.addRow(i18n.tr("fp_lbl_scope"), scope_combo)
    tr_form.addRow(i18n.tr("fp_lbl_count"), count_combo)
    tr_layout.addLayout(tr_form)
    tr_layout.addWidget(all_decks_cb)
    tr_layout.addWidget(rand_resched_cb)
    tr_layout.addStretch(1)

    start_rand_btn = QPushButton(app_theme.qt_text(i18n.tr("fp_btn_rand")), tab_rand)
    start_rand_btn.setObjectName("sqPrimaryBtn")
    tr_layout.addWidget(start_rand_btn)
    tabs.addTab(tab_rand, app_theme.qt_text(i18n.tr("fp_tab_random")))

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
    ta_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
    ta_form.setVerticalSpacing(10)
    ahead_days_combo = app_theme.tune_combo(QComboBox(tab_ahead), min_chars=10)
    for d_val, d_key in (
        (1, "fp_days_1"),
        (3, "fp_days_3"),
        (7, "fp_days_7"),
        (14, "fp_days_14"),
        (30, "fp_days_30"),
    ):
        ahead_days_combo.addItem(i18n.tr(d_key), d_val)
    ahead_days_combo.setCurrentIndex(1)

    ahead_cnt_combo = app_theme.tune_combo(QComboBox(tab_ahead), min_chars=8)
    for n in (10, 20, 30, 50):
        ahead_cnt_combo.addItem(i18n.tr("fp_max_cards", n=n), n)
    ahead_cnt_combo.setCurrentIndex(1)

    ahead_weight_combo = app_theme.tune_combo(QComboBox(tab_ahead), min_chars=10)
    cur_w = float(get_cfg_fn().get("early_review_weight", 0.5))
    w_idx = 1
    for idx, (wv, wlbl) in enumerate(get_early_weight_choices()):
        ahead_weight_combo.addItem(wlbl, wv)
        if abs(wv - cur_w) < 0.05:
            w_idx = idx
    ahead_weight_combo.setCurrentIndex(w_idx)

    ahead_all_cb = app_theme.make_wrap_checkbox(i18n.tr("fp_chk_any_ahead"), tab_ahead, checked=True)

    ta_form.addRow(i18n.tr("fp_lbl_range"), ahead_days_combo)
    ta_form.addRow(i18n.tr("fp_lbl_rev_cnt"), ahead_cnt_combo)
    ta_form.addRow(i18n.tr("fp_lbl_weight"), ahead_weight_combo)
    ta_layout.addLayout(ta_form)
    ta_layout.addWidget(ahead_all_cb)
    ta_layout.addStretch(1)

    start_ahead_btn = QPushButton(app_theme.qt_text(i18n.tr("fp_btn_ahead")), tab_ahead)
    start_ahead_btn.setObjectName("sqPrimaryBtn")
    ta_layout.addWidget(start_ahead_btn)
    tabs.addTab(tab_ahead, app_theme.qt_text(i18n.tr("fp_tab_ahead")))
    if 0 <= initial_tab < tabs.count():
        tabs.setCurrentIndex(initial_tab)

    root.addWidget(tabs, 1)
    if not decks:
        deck_combo.setPlaceholderText(i18n.tr("toast_no_cards"))
        dlg.setMinimumSize(480, 250)
        dlg.resize(520, 260)
        top_card.hide()
        tabs.hide()
        empty = QLabel(i18n.tr("fp_empty_start"), dlg)
        empty.setObjectName("sqDlgSub")
        empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty.setWordWrap(True)
        root.addWidget(empty, 1)

    # Bottom bar
    bottom_row = QHBoxLayout()
    cleanup_btn = QPushButton(app_theme.qt_text(i18n.tr("fp_btn_cleanup")), dlg)
    cleanup_btn.setObjectName("sqWarnBtn")
    cleanup_btn.setEnabled(has_temp_practice_deck(col))
    cleanup_btn.setAutoDefault(False)
    close_btn = QPushButton(app_theme.qt_text(i18n.tr("common_close")), dlg)
    close_btn.setObjectName("sqGhostBtn")
    qconnect(close_btn.clicked, dlg.reject)
    bottom_row.addWidget(cleanup_btn)
    bottom_row.addStretch(1)
    bottom_row.addWidget(close_btn)
    root.addLayout(bottom_row)

    def _populate_groups() -> None:
        with app_theme.batch_render(group_list):
            _render_groups()

    def _render_groups() -> None:
        group_list.clear()
        start_group_btn.setEnabled(False)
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
            item.setToolTip(txt)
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
            start_group_btn.setEnabled(True)

    def _apply_mode(did: int) -> None:
        chosen_mode = mode_combo.currentData()
        if chosen_mode == "smart":
            set_smart_deck(did)
        elif chosen_mode:
            set_smart_deck()
            set_session_mode(did, str(chosen_mode))

    def _on_start_group() -> None:
        if pending_count(col):
            app_theme.show_toast(i18n.tr("practice_pending"), kind="info", period=3200, parent=dlg)
            return
        item = group_list.currentItem()
        if item is None:
            app_theme.show_toast(i18n.tr("fp_err_pick_grp"), period=1800, kind="warn", parent=dlg)
            return
        cids = item.data(Qt.ItemDataRole.UserRole) or []
        did, cnt = start_group_practice(col, cids, reschedule=group_resched_cb.isChecked())
        if cnt <= 0:
            app_theme.show_toast(i18n.tr("toast_group_empty"), period=2000, kind="warn", parent=dlg)
            return
        _apply_mode(did)
        dlg.accept()
        on_start_did_cb(did)

    def _on_start_random() -> None:
        if pending_count(col):
            app_theme.show_toast(i18n.tr("practice_pending"), kind="info", period=3200, parent=dlg)
            return
        scope = str(scope_combo.currentData() or "all")
        count = int(count_combo.currentData() or 20)
        deck_name = None
        if not all_decks_cb.isChecked():
            did = deck_combo.currentData()
            d_obj = col.decks.get(int(did), default=False) if did is not None else None
            if not d_obj or not d_obj.get("name"):
                app_theme.show_toast(i18n.tr("fp_err_empty_filter"), kind="warn", parent=dlg)
                return
            deck_name = d_obj["name"]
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
            app_theme.show_toast(i18n.tr("fp_no_weak" if scope == "weak" else "fp_err_empty_filter"), period=2200, kind="warn", parent=dlg)
            return
        _apply_mode(did)
        dlg.accept()
        on_start_did_cb(did)

    def _on_start_ahead() -> None:
        if pending_count(col):
            app_theme.show_toast(i18n.tr("practice_pending"), kind="info", period=3200, parent=dlg)
            return
        w = float(ahead_weight_combo.currentData() or 0.5)
        days = int(ahead_days_combo.currentData() or 3)
        cnt_lim = int(ahead_cnt_combo.currentData() or 20)
        deck_name = None
        if not ahead_all_cb.isChecked():
            did = deck_combo.currentData()
            d_obj = col.decks.get(int(did), default=False) if did is not None else None
            if not d_obj or not d_obj.get("name"):
                app_theme.show_toast(i18n.tr("fp_err_empty_filter"), kind="warn", parent=dlg)
                return
            deck_name = d_obj["name"]
        did, cnt = start_review_ahead(col, deck_name=deck_name, ahead_days=days, count=cnt_lim)
        if cnt <= 0:
            app_theme.show_toast(i18n.tr("fp_err_no_ahead", d=days), period=2400, kind="info", parent=dlg)
            return
        _apply_mode(did)
        if set_weight_fn is not None:
            set_weight_fn(w)
        dlg.accept()
        on_start_did_cb(did)

    def _on_cleanup() -> None:
        if not confirm_close(dlg, col):
            return
        n = cleanup_free_decks(col, get_cfg_fn())
        cleanup_btn.setEnabled(has_temp_practice_deck(col))
        on_cleanup_cb()
        if n > 0:
            app_theme.show_toast(i18n.tr("toast_temp_cleared"), period=2000, kind="success", parent=dlg)
        else:
            app_theme.show_toast(i18n.tr("toast_no_temp"), period=1800, kind="info", parent=dlg)
        _populate_groups()

    def _sync_scope(*_args: Any) -> None:
        all_selected = ((tabs.currentIndex() == 1 and all_decks_cb.isChecked()) or
                        (tabs.currentIndex() == 2 and ahead_all_cb.isChecked()))
        deck_combo.setEnabled(bool(decks) and not all_selected)

    qconnect(tabs.currentChanged, _sync_scope)
    qconnect(all_decks_cb.toggled, _sync_scope)
    qconnect(ahead_all_cb.toggled, _sync_scope)
    _sync_scope()
    qconnect(deck_combo.currentIndexChanged, lambda _i: _populate_groups())
    qconnect(start_group_btn.clicked, _on_start_group)
    qconnect(group_list.itemActivated, lambda _it: _on_start_group())
    qconnect(start_rand_btn.clicked, _on_start_random)
    qconnect(start_ahead_btn.clicked, _on_start_ahead)
    qconnect(cleanup_btn.clicked, _on_cleanup)

    _populate_groups()
    app_theme._polish_input_controls(dlg, app_theme.is_night_mode())
    dlg._sq_fp_controls = {  # type: ignore[attr-defined]
        "deck_combo": deck_combo,
        "mode_combo": mode_combo,
        "scope_combo": scope_combo,
        "reschedule": rand_resched_cb,
        "start_random": start_rand_btn,
        "tabs": tabs,
        "tg_hint": tg_hint,
        "cleanup_btn": cleanup_btn,
    }
    return dlg
