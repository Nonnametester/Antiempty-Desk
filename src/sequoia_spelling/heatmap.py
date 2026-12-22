"""Long-term CET-4 goal compass, weekly check-in, 7-day forecast, and permanent monthly archive."""

from __future__ import annotations

import datetime
import html
import math
import urllib.parse
from typing import Any

if __package__:
    from . import app_theme, deck_registry, i18n, proficiency
else:
    import app_theme
    import deck_registry
    import i18n
    import proficiency

_WK_KEYS = ("wk_mon", "wk_tue", "wk_wed", "wk_thu", "wk_fri", "wk_sat", "wk_sun")
_WK_S_KEYS = ("wk_s_mon", "wk_s_tue", "wk_s_wed", "wk_s_thu", "wk_s_fri", "wk_s_sat", "wk_s_sun")


def _weekdays_loc() -> tuple[str, ...]:
    return tuple(i18n.tr(k) for k in _WK_KEYS)


def _week_short_loc() -> tuple[str, ...]:
    return tuple(i18n.tr(k) for k in _WK_S_KEYS)


def _upcoming_lbl_loc() -> tuple[str, ...]:
    return (i18n.tr("day_tom"), i18n.tr("day_dat"), "+3", "+4", "+5", "+6", "+7")


_STUDY_STATS_CACHE: tuple[tuple[Any, ...], dict[str, Any]] | None = None


def invalidate_study_stats_cache() -> None:
    global _STUDY_STATS_CACHE
    _STUDY_STATS_CACHE = None


def _deck_progress_by_id(col: Any, deck_id: int) -> tuple[int, int, int, int]:
    """Return (studied, total, mature, did) for a deck ID and its subdecks via single SQL query."""
    if col is None or not deck_id:
        return 0, 0, 0, 0
    try:
        did = int(deck_id)
        d = col.decks.get(did)
        if d is None:
            return 0, 0, 0, 0
        child_ids = [did] + [int(sub_id) for _, sub_id in col.decks.children(did)]
        ph = ",".join("?" for _ in child_ids)
        row = col.db.first(
            f"""
            SELECT COUNT(*),
                   SUM(CASE WHEN type != 0 THEN 1 ELSE 0 END),
                   SUM(CASE WHEN type = 2 AND ivl >= 21 THEN 1 ELSE 0 END)
            FROM cards
            WHERE (CASE WHEN odid > 0 THEN odid ELSE did END) IN ({ph})
            """,
            *child_ids,
        )
        if not row:
            return 0, 0, 0, did
        return int(row[1] or 0), int(row[0] or 0), int(row[2] or 0), did
    except Exception:
        return 0, 0, 0, 0


def compute_study_stats(
    col: Any,
    exam_date_str: str | None = "",
    cfg: dict[str, Any] | None = None,
    roles_override: dict[str, Any] | None = None,
    progress_map: dict[int, tuple[int, int, int]] | None = None,
) -> dict[str, Any]:
    """Compute lifetime totals, adaptive goal roadmap pace, weekly check-ins, 7-day forecast, and monthly archive."""
    global _STUDY_STATS_CACHE
    today = datetime.date.today()
    cache_key: tuple[Any, ...] | None = None
    if col is not None and hasattr(col, "db"):
        try:
            rev_meta = col.db.first("SELECT COUNT(*), COALESCE(MAX(id), 0) FROM revlog") or (0, 0)
            card_meta = col.db.first("SELECT COUNT(*), COALESCE(MAX(mod), 0) FROM cards") or (0, 0)
            goal_n, goal_d = deck_registry.get_goal_meta(cfg)
            cache_key = (
                id(col),
                int(rev_meta[0] or 0),
                int(rev_meta[1] or 0),
                int(card_meta[0] or 0),
                int(card_meta[1] or 0),
                today.isoformat(),
                str(exam_date_str or ""),
                str(goal_n or ""),
                str(goal_d or ""),
                i18n.get_lang(),
                str((cfg or {}).get("core_deck_id") or ""),
                str((cfg or {}).get("adv_deck_id") or ""),
                str((cfg or {}).get("phrase_deck_id") or ""),
            )
            if _STUDY_STATS_CACHE is not None and _STUDY_STATS_CACHE[0] == cache_key:
                return dict(_STUDY_STATS_CACHE[1])
        except Exception:
            cache_key = None
    midnight_ts = datetime.datetime.combine(today, datetime.time.min).timestamp()
    rollover_delta_sec = 0.0
    if col is not None:
        try:
            day_cutoff = getattr(getattr(col, "sched", None), "day_cutoff", None)
            if isinstance(day_cutoff, (int, float)) and float(day_cutoff) > 86400.0:
                cand = (float(day_cutoff) - 86400.0) - midnight_ts
                if -43200.0 <= cand <= 43200.0:
                    rollover_delta_sec = cand
        except Exception:
            pass

    counts_by_day: dict[datetime.date, int] = {}
    cids_by_day: dict[datetime.date, set[int]] = {}
    ms_by_day: dict[datetime.date, int] = {}
    all_cids: set[int] = set()
    total_reviews = 0
    total_ms = 0

    if col is not None:
        try:
            for rid, cid, rtime in col.db.all("SELECT id, cid, time FROM revlog"):
                ts_sec = (float(rid) / 1000.0) - rollover_delta_sec
                d = datetime.datetime.fromtimestamp(ts_sec).date()
                counts_by_day[d] = counts_by_day.get(d, 0) + 1
                cid_i = int(cid or 0)
                if cid_i > 0:
                    cids_by_day.setdefault(d, set()).add(cid_i)
                    all_cids.add(cid_i)
                t_ms = max(0, int(rtime or 0))
                ms_by_day[d] = ms_by_day.get(d, 0) + t_ms
                total_reviews += 1
                total_ms += t_ms
        except Exception:
            pass

    today_reviews = int(counts_by_day.get(today, 0))
    today_words = len(cids_by_day.get(today, set()))
    today_minutes = round(float(ms_by_day.get(today, 0)) / 60000.0, 1)
    total_active_days = sum(1 for c in counts_by_day.values() if c > 0)
    total_unique_words = len(all_cids)
    total_hours = round(float(total_ms) / 3600000.0, 1)

    yesterday = today - datetime.timedelta(days=1)
    streak = 0
    cursor = today if today_reviews > 0 else yesterday
    while counts_by_day.get(cursor, 0) > 0:
        streak += 1
        cursor -= datetime.timedelta(days=1)

    # Monthly permanent archive (never washed away after 14 days)
    month_agg: dict[str, dict[str, Any]] = {}
    for d, cnt in counts_by_day.items():
        if cnt <= 0:
            continue
        ym = f"{d.year:04d}-{d.month:02d}"
        bucket = month_agg.setdefault(ym, {"ym": ym, "active_days": 0, "reviews": 0, "cids": set(), "ms": 0})
        bucket["active_days"] += 1
        bucket["reviews"] += int(cnt)
        bucket["cids"].update(cids_by_day.get(d, set()))
        bucket["ms"] += int(ms_by_day.get(d, 0))
    cur_ym = f"{today.year:04d}-{today.month:02d}"
    if cur_ym not in month_agg:
        month_agg[cur_ym] = {"ym": cur_ym, "active_days": 0, "reviews": 0, "cids": set(), "ms": 0}
    sorted_months = [month_agg[k] for k in sorted(month_agg.keys())[-6:]]
    month_max_words = max([len(m["cids"]) or m["reviews"] for m in sorted_months] + [1])
    monthly_history = [
        {
            "ym": m["ym"],
            "active_days": m["active_days"],
            "words": len(m["cids"]),
            "reviews": m["reviews"],
            "minutes": round(m["ms"] / 60000.0, 1),
            "pct": 0 if m["reviews"] <= 0 else max(8, round(100 * (len(m["cids"]) or m["reviews"]) / month_max_words)),
        }
        for m in reversed(sorted_months)
    ]

    goal_name, cfg_date = deck_registry.get_goal_meta(cfg)
    raw_date_str = cfg_date if cfg is not None else ("" if exam_date_str is None else str(exam_date_str).strip())
    has_exam_date = bool(raw_date_str)
    exam_date_iso = ""
    cet4_days_left: int | None = None
    if raw_date_str:
        try:
            exam_date = datetime.date.fromisoformat(raw_date_str)
            exam_date_iso = exam_date.isoformat()
            cet4_days_left = max(0, (exam_date - today).days)
        except Exception:
            has_exam_date = False

    # Long-term Goal deck progress (bound ID or auto-detected, rename-safe)
    roles = roles_override if roles_override is not None else deck_registry.resolve_roles(col, cfg)
    c_did_cfg = int(roles.get("core_did") or 0)
    a_did_cfg = int(roles.get("adv_did") or 0)
    p_did_cfg = int(roles.get("phrase_did") or 0)
    if progress_map is not None and c_did_cfg in progress_map:
        core_studied, core_total, core_mature = progress_map[c_did_cfg]
        core_did = c_did_cfg
    else:
        core_studied, core_total, core_mature, core_did = _deck_progress_by_id(col, c_did_cfg)
    if progress_map is not None and a_did_cfg in progress_map:
        adv_studied, adv_total, _ = progress_map[a_did_cfg]
    else:
        adv_studied, adv_total, _, _ = _deck_progress_by_id(col, a_did_cfg)
    if progress_map is not None and p_did_cfg in progress_map:
        phr_studied, phr_total, _ = progress_map[p_did_cfg]
    else:
        phr_studied, phr_total, _, _ = _deck_progress_by_id(col, p_did_cfg)
    core_short = str(roles.get("core_short") or i18n.tr("role_core_default"))
    adv_short = str(roles.get("adv_short") or i18n.tr("role_adv_default"))
    phr_short = str(roles.get("phrase_short") or i18n.tr("role_phr_default"))
    core_unstudied = max(0, core_total - core_studied)

    core_new_per_day = 20
    easy_flags = [False] * 7
    if col is not None and core_did:
        try:
            d_conf = col.decks.config_dict_for_deck_id(core_did)
            core_new_per_day = int((d_conf.get("new") or {}).get("perDay", 20))
            raw_easy = list(d_conf.get("easyDaysPercentages") or [1.0] * 7)
            easy_flags = [float(x) < 0.99 for x in (raw_easy + [1.0] * 7)[:7]]
        except Exception:
            pass

    core_est_days: int | None = None
    core_est_date = ""
    buffer_days: int | None = None
    if core_unstudied == 0 and core_total > 0:
        core_est_days = 0
        buffer_days = cet4_days_left
    elif core_unstudied > 0 and core_new_per_day > 0:
        core_est_days = int(math.ceil(core_unstudied / core_new_per_day))
        core_est_date = (today + datetime.timedelta(days=core_est_days)).strftime("%Y-%m-%d")
        if cet4_days_left is not None:
            buffer_days = cet4_days_left - core_est_days

    # Weekly check-in (Mon ~ Sun)
    easy_count = sum(1 for f in easy_flags if f)
    week_target_days = (7 - easy_count) if (1 <= easy_count <= 4) else 5
    monday = today - datetime.timedelta(days=today.weekday())
    week_days: list[dict[str, Any]] = []
    week_active_days = 0
    wk_names = _weekdays_loc()
    wk_shorts = _week_short_loc()
    up_lbls = _upcoming_lbl_loc()
    for i in range(7):
        d = monday + datetime.timedelta(days=i)
        cnt = int(counts_by_day.get(d, 0))
        words = len(cids_by_day.get(d, set()))
        if cnt > 0 and d <= today:
            week_active_days += 1
        week_days.append(
            {
                "date": d.isoformat(),
                "weekday": wk_names[i],
                "short": wk_shorts[i],
                "count": cnt,
                "words": words,
                "is_today": d == today,
                "is_future": d > today,
                "is_easy": easy_flags[i],
            }
        )

    # Near-term 7-day forecast (single SQL pass when sched.today is available; fallback to find_cards)
    upcoming_7d: list[dict[str, Any]] = []
    fc_counts: dict[int, int] | None = None
    if col is not None:
        try:
            sched_today = getattr(getattr(col, "sched", None), "today", None)
            if isinstance(sched_today, int) and hasattr(col, "db"):
                rows_fc = col.db.all(
                    "SELECT (due - ?) AS d, COUNT(*) FROM cards WHERE queue = 2 AND due > ? AND due <= ? GROUP BY d",
                    sched_today,
                    sched_today,
                    sched_today + 7,
                )
                fc_counts = {int(r[0]): int(r[1]) for r in rows_fc}
        except Exception:
            fc_counts = None
    for i in range(1, 8):
        cnt = 0
        if fc_counts is not None:
            cnt = int(fc_counts.get(i, 0))
        elif col is not None:
            try:
                cnt = len(col.find_cards(f"prop:due={i}"))
            except Exception:
                cnt = 0
        d = today + datetime.timedelta(days=i)
        upcoming_7d.append(
            {
                "date": d.isoformat(),
                "weekday": wk_names[d.weekday()],
                "label": up_lbls[i - 1],
                "count": cnt,
            }
        )
    upcoming_max = max([u["count"] for u in upcoming_7d] + [1])
    tomorrow_due = upcoming_7d[0]["count"] if upcoming_7d else 0
    upcoming_7d_total = sum(u["count"] for u in upcoming_7d)

    result_stats = {
        "streak": streak,
        "today_reviews": today_reviews,
        "today_words": today_words,
        "today_minutes": today_minutes,
        "total_active_days": total_active_days,
        "total_unique_words": total_unique_words,
        "total_reviews": total_reviews,
        "total_hours": total_hours,
        "active_days": total_active_days,
        "cet4_days_left": cet4_days_left if cet4_days_left is not None else 0,
        "has_exam_date": has_exam_date,
        "goal_name": goal_name,
        "exam_date": exam_date_iso,
        "core_did": core_did,
        "core_short": core_short,
        "adv_short": adv_short,
        "phr_short": phr_short,
        "core_studied": core_studied,
        "core_total": core_total,
        "core_mature": core_mature,
        "core_unstudied": core_unstudied,
        "core_new_per_day": core_new_per_day,
        "core_est_days": core_est_days,
        "core_est_date": core_est_date,
        "buffer_days": buffer_days,
        "adv_studied": adv_studied,
        "adv_total": adv_total,
        "phr_studied": phr_studied,
        "phr_total": phr_total,
        "week_days": week_days,
        "week_active_days": week_active_days,
        "week_target_days": week_target_days,
        "upcoming_7d": upcoming_7d,
        "upcoming_max": upcoming_max,
        "tomorrow_due": tomorrow_due,
        "upcoming_7d_total": upcoming_7d_total,
        "monthly_history": monthly_history,
    }
    if cache_key is not None:
        _STUDY_STATS_CACHE = (cache_key, dict(result_stats))
    return result_stats


def card_maturity_counts(col: Any) -> dict[str, int]:
    """Count active cards without recalculating forecasts or history."""
    mat = {"new": 0, "learn": 0, "young": 0, "mature": 0, "total": 0}
    if col is not None:
        try:
            row = col.db.first(
                """
                SELECT
                    SUM(CASE WHEN queue = 0 THEN 1 ELSE 0 END),
                    SUM(CASE WHEN queue IN (1, 3) THEN 1 ELSE 0 END),
                    SUM(CASE WHEN queue = 2 AND ivl < 21 THEN 1 ELSE 0 END),
                    SUM(CASE WHEN queue = 2 AND ivl >= 21 THEN 1 ELSE 0 END),
                    COUNT(*)
                FROM cards
                WHERE queue >= 0
                """
            )
            if row:
                mat["new"] = int(row[0] or 0)
                mat["learn"] = int(row[1] or 0)
                mat["young"] = int(row[2] or 0)
                mat["mature"] = int(row[3] or 0)
                mat["total"] = int(row[4] or 0)
        except Exception:
            pass

    return mat


def compute_detailed_charts_data(
    col: Any,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute 14/30-day scheduled reviews, 14-day study trend, and card maturity breakdown."""
    today = datetime.date.today()
    midnight_ts = datetime.datetime.combine(today, datetime.time.min).timestamp()
    rollover_delta_sec = 0.0
    next_day = None
    if col is not None:
        try:
            day_cutoff = getattr(getattr(col, "sched", None), "day_cutoff", None)
            if isinstance(day_cutoff, (int, float)) and float(day_cutoff) > 86400.0:
                next_day = datetime.datetime.fromtimestamp(day_cutoff).date()
                cand = (float(day_cutoff) - 86400.0) - midnight_ts
                if -43200.0 <= cand <= 43200.0:
                    rollover_delta_sec = cand
        except Exception:
            pass

    # One snapshot of scheduled review cards. Never treat a failed read as an empty plan.
    forecast_counts = {}
    available = False
    if col is not None:
        try:
            sched_today = int(col.sched.today)
            rows = col.db.all(
                "SELECT due, COUNT(*) FROM cards WHERE queue = 2 AND due > ? AND due <= ? GROUP BY due",
                sched_today, sched_today + 30,
            )
            forecast_counts = {int(due) - sched_today: int(count) for due, count in rows}
            available = True
        except Exception:
            forecast_counts = {}
    # Tie break by earliest day, independent of database row order.
    peak = min(forecast_counts, key=lambda d: (-forecast_counts[d], d), default=None)
    peak_date = None
    if peak is not None and next_day is not None and next_day <= datetime.date.max - datetime.timedelta(days=30):
        peak_date = (next_day + datetime.timedelta(days=peak - 1)).isoformat()
    forecast_14: list[dict[str, Any]] = []
    for off in range(1, 15):
        lbl = i18n.tr("day_tom") if off == 1 else (i18n.tr("day_dat") if off == 2 else f"+{off}")
        forecast_14.append({"offset": off, "label": lbl, "count": int(forecast_counts.get(off, 0))})
    forecast_total_14 = sum(x["count"] for x in forecast_14)
    forecast_avg_14 = round(forecast_total_14 / 14.0, 1)

    # 2. Recent 14-day study activity (oldest -> today)
    start_day = today - datetime.timedelta(days=13)
    cids_by_day: dict[datetime.date, set[int]] = {}
    rev_by_day: dict[datetime.date, int] = {}
    if col is not None:
        try:
            min_rid = int((datetime.datetime.combine(start_day, datetime.time.min).timestamp() + rollover_delta_sec - 43200) * 1000)
            for rid, cid in col.db.all("SELECT id, cid FROM revlog WHERE id >= ?", min_rid):
                ts_sec = (float(rid) / 1000.0) - rollover_delta_sec
                d = datetime.datetime.fromtimestamp(ts_sec).date()
                if start_day <= d <= today:
                    rev_by_day[d] = rev_by_day.get(d, 0) + 1
                    cid_i = int(cid or 0)
                    if cid_i > 0:
                        cids_by_day.setdefault(d, set()).add(cid_i)
        except Exception:
            pass
    recent_14: list[dict[str, Any]] = []
    for back in range(13, -1, -1):
        d = today - datetime.timedelta(days=back)
        w_cnt = len(cids_by_day.get(d, set()))
        r_cnt = int(rev_by_day.get(d, 0))
        lbl = i18n.tr("day_today") if back == 0 else f"{d.month}/{d.day}"
        recent_14.append({"date": d.isoformat(), "label": lbl, "words": w_cnt, "reviews": r_cnt})
    recent_active_days = sum(1 for x in recent_14 if x["reviews"] > 0)
    recent_total_words = sum(x["words"] for x in recent_14)

    mat = card_maturity_counts(col)

    return {
        "forecast_available": available,
        "forecast_total_30": sum(forecast_counts.values()) if available else None,
        "forecast_peak_date": peak_date,
        "forecast_peak_count": forecast_counts.get(peak),
        "forecast_14": forecast_14,
        "forecast_total_14": forecast_total_14,
        "forecast_avg_14": forecast_avg_14,
        "recent_14": recent_14,
        "recent_active_days": recent_active_days,
        "recent_total_words": recent_total_words,
        "maturity": mat,
    }


def render_heatmap_card(
    stats: dict[str, Any],
    session_stats: dict[str, Any] | None = None,
    checkup_nudge: dict[str, Any] | None = None,
    total_due: int = 0,
    mistake_cnt: int = 0,
    ahead_count: int = 0,
    learner_profile: dict[str, Any] | None = None,
    recent_history: list[dict[str, Any]] | None = None,
    cfg: dict[str, Any] | None = None,
) -> str:
    """Render collapsible Goal & Action Compass card (Roadmap + Nudge + Near-Term / Steps / Monthly)."""
    streak = int(stats.get("streak", 0))
    today_reviews = int(stats.get("today_reviews", 0))
    today_words = int(stats.get("today_words", 0))
    today_minutes = float(stats.get("today_minutes", 0.0))
    cet4_days = int(stats.get("cet4_days_left", 0))
    has_exam_date = bool(stats.get("has_exam_date", True))
    raw_goal = str(stats.get("goal_name") or "").strip()
    goal_name = html.escape(raw_goal or i18n.tr("heat_goal_default"))
    core_short = str(stats.get("core_short") or i18n.tr("role_core_default"))
    adv_short = str(stats.get("adv_short") or i18n.tr("role_adv_default"))
    phr_short = str(stats.get("phr_short") or i18n.tr("role_phr_default"))
    week_active = int(stats.get("week_active_days", 0))
    week_target = int(stats.get("week_target_days", 5))

    today_label = f'<span>{i18n.tr("heat_today_w", w=today_words)}'
    if today_minutes > 0:
        today_label += f" ({today_minutes}m)"
    today_label += "</span>"

    left_parts = [
        f'{app_theme.svg_icon("flame", 14)} {i18n.tr("heat_streak", n=streak)}',
        i18n.tr("heat_week", a=week_active, t=week_target),
        today_label,
    ]
    if isinstance(session_stats, dict) and int(session_stats.get("total", 0)) > 0:
        sp_total = int(session_stats["total"])
        sp_acc = round(100 * int(session_stats.get("first_try_pass", 0)) / sp_total)
        left_parts.append(f"<b>{sp_acc}%</b>")
    summary_left = " · ".join(left_parts)

    # Part 1: Long-Term CET-4 Roadmap Box
    core_studied = int(stats.get("core_studied", 0))
    core_total = int(stats.get("core_total", 0))
    core_mature = int(stats.get("core_mature", 0))
    core_pct = round(100.0 * core_studied / max(1, core_total), 1) if core_total > 0 else 0.0
    est_days = stats.get("core_est_days")
    est_date = str(stats.get("core_est_date") or "")
    buf_days = stats.get("buffer_days")
    new_per_day = int(stats.get("core_new_per_day", 0))

    if core_total <= 0:
        if has_exam_date:
            pace_html = f'{goal_name} · {i18n.tr("heat_pace_nodata_exam", d=cet4_days)}'
        else:
            pace_html = i18n.tr("heat_pace_nodata_daily", goal=goal_name)
    elif est_days == 0:
        if has_exam_date:
            pace_html = i18n.tr("heat_pace_all_exam", deck=html.escape(core_short), d=cet4_days)
        else:
            pace_html = i18n.tr("heat_pace_all_daily", deck=html.escape(core_short))
    elif est_days is not None:
        if buf_days is not None and buf_days >= 0:
            pace_html = i18n.tr(
                "heat_pace_ok_exam",
                spd=new_per_day,
                need=est_days,
                date=html.escape(est_date),
                buf=buf_days,
            )
        elif buf_days is not None and buf_days < 0:
            pace_html = i18n.tr("heat_pace_tight_exam", spd=new_per_day, need=est_days)
        else:
            pace_html = i18n.tr(
                "heat_pace_daily",
                spd=new_per_day,
                need=est_days,
                date=html.escape(est_date),
            )
    else:
        pace_html = i18n.tr("heat_pace_paused", deck=html.escape(core_short))

    total_active_days = int(stats.get("total_active_days", 0))
    total_unique_words = int(stats.get("total_unique_words", 0))
    total_reviews = int(stats.get("total_reviews", 0))
    total_hours = float(stats.get("total_hours", 0.0))
    adv_s, adv_t = int(stats.get("adv_studied", 0)), int(stats.get("adv_total", 0))
    phr_s, phr_t = int(stats.get("phr_studied", 0)), int(stats.get("phr_total", 0))
    stage2_bits: list[str] = []
    if adv_t > 0:
        stage2_bits.append(f"{html.escape(adv_short)} {adv_s}/{adv_t}")
    if phr_t > 0:
        stage2_bits.append(f"{html.escape(phr_short)} {phr_s}/{phr_t}")
    if isinstance(checkup_nudge, dict):
        lv = checkup_nudge.get("latest_vocab")
        ls = checkup_nudge.get("latest_score")
        lg = checkup_nudge.get("latest_grade") or ""
        if lv:
            stage2_bits.append(html.escape(i18n.tr("heat_vocab_est", v=f"{int(lv):,}")))
        elif ls is not None:
            stage2_bits.append(html.escape(i18n.tr("heat_last_quiz", s=int(ls), g=lg)))
    stage2_html = f"<span>{' · '.join(stage2_bits)}</span>" if stage2_bits else ""

    prof_strip_html = ""
    lp_adv: dict[str, Any] = {}
    bottleneck = None
    if isinstance(learner_profile, dict) and int(learner_profile.get("studied_words", 0)) > 0:
        lp_adv = dict(learner_profile.get("advice") or {})
        bottleneck = learner_profile.get("bottleneck")
        dim_cards = [
            (i18n.tr("prof_comp"), int(learner_profile.get("composite_pct", 0)), "is-comp"),
            (i18n.tr("prof_read_s"), int(learner_profile.get("reading_pct", 0)), "is-read"),
            (i18n.tr("prof_spell_s"), int(learner_profile.get("spelling_pct", 0)), "is-spell"),
            (i18n.tr("prof_listen_s"), int(learner_profile.get("listening_pct", 0)), "is-listen"),
        ]
        cells_p = "".join(
            f'<div class="sq-prof-item">'
            f'  <div class="sq-prof-head"><span>{lbl}</span><b>{val}%</b></div>'
            f'  <div class="sq-prof-track"><div class="sq-prof-fill {cls_p}" style="width:{max(0, min(100, val))}%;"></div></div>'
            f'</div>'
            for lbl, val, cls_p in dim_cards
        )
        prof_strip_html = f'<div class="sq-prof-grid">{cells_p}</div>'
        lp_summary = str(learner_profile.get("summary") or "").strip()
        if lp_summary:
            prof_strip_html += f'<div class="sq-prof-summary">{html.escape(lp_summary)}</div>'

    plan_info: dict[str, Any] = {}
    if isinstance(learner_profile, dict) and isinstance(learner_profile.get("plan"), dict):
        plan_info = dict(learner_profile["plan"])
    elif cfg is not None:
        plan_info = proficiency.get_plan_profile(cfg)

    plan_pill_html = ""
    if plan_info.get("configured"):
        sc_key = str(plan_info.get("scenario") or "exam")
        sc_name = i18n.tr(f"plan_sc_{sc_key}")
        p_mins = int(plan_info.get("daily_mins", 20) or 20)
        p_rec_new = int(plan_info.get("target_new_per_day", 18) or 18)
        w_m = plan_info.get("weights") or {"reading": 0.35, "spelling": 0.35, "listening": 0.30}
        wr = int(round(float(w_m.get("reading", 0.35)) * 100))
        ws = int(round(float(w_m.get("spelling", 0.35)) * 100))
        wl = int(round(float(w_m.get("listening", 0.30)) * 100))
        today_m_disp = int(round(today_minutes))
        plan_meta = i18n.tr(
            "heat_plan_live_meta",
            tm=today_m_disp,
            pm=p_mins,
            rec=p_rec_new,
            wr=wr,
            ws=ws,
            wl=wl,
        )
        plan_pill_html = (
            '<div class="sq-plan-pill-row">'
            '  <div class="sq-plan-pill-left">'
            f'    <span class="sq-plan-tag">{app_theme.svg_icon("compass", 11)} {html.escape(sc_name)}</span>'
            f'    <span>{html.escape(plan_meta)}</span>'
            '  </div>'
            f'  <button type="button" class="sq-plan-sync-btn" onclick="pycmd(\'sequoia:deck_plan:core\')">{html.escape(i18n.tr("heat_plan_sync_btn"))}</button>'
            '</div>'
        )

    goal_prefix = f"{html.escape(raw_goal)} · " if raw_goal else ""
    ms_tag = html.escape(i18n.tr("heat_milestone_tag"))
    ms_sep = "" if ms_tag.startswith("（") else " "
    goal_html = (
        '<div class="sq-goal-box">'
        '  <div class="sq-goal-head">'
        f'    <span class="sq-goal-name">{app_theme.svg_icon("target", 13)} {goal_prefix}{html.escape(core_short)}{ms_sep}{ms_tag}</span>'
        f'    <span class="sq-goal-nums">{i18n.tr("heat_learned_nums", s=core_studied, t=core_total, p=core_pct, m=core_mature)}</span>'
        '  </div>'
        '  <div class="sq-goal-bar">'
        f'    <div class="sq-goal-fill" style="width:{min(100.0, max(0.0, core_pct))}%;"></div>'
        '  </div>'
        f'  <div class="sq-goal-pace">{pace_html}</div>'
        f'  {plan_pill_html}'
        f'  {prof_strip_html}'
        '  <div class="sq-life-row">'
        f'    <span>{i18n.tr("heat_life_row", days=total_active_days, words=total_unique_words, revs=total_reviews, hrs=total_hours)}</span>'
        f'    {stage2_html}'
        '  </div>'
        '</div>'
    )

    today_iso = datetime.date.today().isoformat()
    nudge_bar_html = ""
    if isinstance(checkup_nudge, dict) and checkup_nudge.get("should_nudge"):
        rec_mode = str(checkup_nudge.get("recommended_mode") or "studied")
        nudge_reason = html.escape(str(checkup_nudge.get("reason") or ""))
        nudge_bar_html = (
            f'<div class="sq-nudge-bar" id="sq-nudge-bar" data-day="{today_iso}">'
            f'  <span class="sq-nudge-txt">{app_theme.svg_icon("compass", 13)} <b>{html.escape(i18n.tr("heat_advice_prefix"))}</b>{nudge_reason}</span>'
            '  <span class="sq-nudge-acts">'
            f'    <button type="button" class="sq-link-btn" onclick="pycmd(\'sequoia:open_quiz:{rec_mode}\')">{html.escape(i18n.tr("heat_go_quiz"))}</button>'
            '    <button type="button" class="sq-link-btn" onclick="window._sqDismissNudge()">×</button>'
            '  </span>'
            '</div>'
        )

    # Part 2A: Weekly Check-in (Mon-Sun)
    week_cells: list[str] = []
    for wd in stats.get("week_days", []):
        cnt = int(wd.get("count", 0))
        words = int(wd.get("words", 0))
        is_today = bool(wd.get("is_today"))
        is_easy = bool(wd.get("is_easy"))
        cls = ["sq-wk-day"]
        if cnt > 0:
            cls.append("is-done")
        if is_today:
            cls.append("is-today")
        if is_easy:
            cls.append("is-easy")
        u_w = i18n.tr("heat_unit_w")
        u_r = i18n.tr("heat_unit_r")
        u_rest = i18n.tr("heat_unit_rest")
        sub_txt = f"{words}{u_w}" if words > 0 else (f"{cnt}{u_r}" if cnt > 0 else (u_rest if is_easy else "—"))
        easy_sfx = f' · {i18n.tr("heat_easy_day")}' if is_easy else ""
        tip = i18n.tr("heat_wk_tip", ds=wd["date"], wd=wd["weekday"], w=words, r=cnt, easy=easy_sfx)
        week_cells.append(
            f'<div class="{" ".join(cls)}" title="{html.escape(tip)}">'
            f'  <span class="sq-wk-name">{html.escape(wd["short"])}</span>'
            f'  <span class="sq-wk-cnt">{html.escape(sub_txt)}</span>'
            '</div>'
        )

    # Part 2B: Next 7-Day Review Forecast
    fc_cols: list[str] = []
    up_max = max(1, int(stats.get("upcoming_max", 1)))
    for u in stats.get("upcoming_7d", []):
        cnt = int(u.get("count", 0))
        pct = 0 if cnt <= 0 else max(18, min(100, round(100 * cnt / up_max)))
        val_txt = str(cnt) if cnt > 0 else "&nbsp;"
        tip = i18n.tr("heat_fc_tip", ds=u["date"], wd=u["weekday"], c=cnt)
        fc_cols.append(
            f'<div class="sq-fc-col" title="{html.escape(tip)}">'
            f'  <span class="sq-fc-val">{val_txt}</span>'
            '  <div class="sq-fc-track">'
            f'    <div class="sq-fc-fill" style="height:{pct}%;"></div>'
            '  </div>'
            f'  <span class="sq-fc-lbl">{html.escape(u["label"])}</span>'
            '</div>'
        )
    tom_due = int(stats.get("tomorrow_due", 0))
    up_total = int(stats.get("upcoming_7d_total", 0))

    # Part 2C: Algorithm Recommended Study Steps (adapts when plan pace or skill gaps shift; steady otherwise)
    adv_key = str(lp_adv.get("key") or "steady")
    adv_needed = bool(lp_adv.get("needed"))
    steps_data: list[dict[str, Any]] = []
    if total_due > 0:
        steps_data.append(
            {
                "num": 1,
                "state": "now",
                "title": i18n.tr("step1_due_t"),
                "tag": i18n.tr("step1_due_tag"),
                "desc": i18n.tr("step1_due_d"),
                "btn": i18n.tr("step1_due_btn"),
                "cmd": "sequoia:smart_daily",
            }
        )
    elif adv_needed and adv_key == "pace_behind":
        steps_data.append(
            {
                "num": 1,
                "state": "now",
                "title": i18n.tr("step1_tight_t"),
                "tag": i18n.tr("step1_tight_tag"),
                "desc": str(lp_adv.get("text") or i18n.tr("step1_tight_d")),
                "btn": str(lp_adv.get("action_label") or i18n.tr("step1_tight_btn")),
                "cmd": str(lp_adv.get("action_cmd") or "sequoia:deck_plan"),
            }
        )
    elif adv_needed and adv_key == "plan_pace_mismatch":
        steps_data.append(
            {
                "num": 1,
                "state": "now",
                "title": i18n.tr("step1_plan_sync_t"),
                "tag": i18n.tr("step1_plan_sync_tag"),
                "desc": str(lp_adv.get("text") or ""),
                "btn": str(lp_adv.get("action_label") or i18n.tr("adv_plan_pace_btn")),
                "cmd": str(lp_adv.get("action_cmd") or "sequoia:deck_plan"),
            }
        )
    else:
        steps_data.append(
            {
                "num": 1,
                "state": "done",
                "title": i18n.tr("step1_done_t"),
                "tag": i18n.tr("step1_done_tag"),
                "desc": i18n.tr("step1_done_d", tom=tom_due),
                "btn": i18n.tr("step1_done_btn"),
                "cmd": "sequoia:open_free_picker",
            }
        )

    if adv_needed and bottleneck == "listening":
        steps_data.append(
            {
                "num": 2,
                "state": "now" if total_due == 0 else "",
                "title": i18n.tr("step2_lag_t"),
                "tag": i18n.tr("step2_lag_tag"),
                "desc": str(lp_adv.get("text") or i18n.tr("step2_lag_d")),
                "btn": str(lp_adv.get("action_label") or i18n.tr("step2_btn")),
                "cmd": str(lp_adv.get("action_cmd") or "sequoia:guide:phrase_listen"),
            }
        )
    else:
        steps_data.append(
            {
                "num": 2,
                "state": "",
                "title": i18n.tr("step2_phr_t"),
                "tag": i18n.tr("step2_phr_tag"),
                "desc": i18n.tr("step2_phr_d", deck=phr_short),
                "btn": i18n.tr("step2_btn"),
                "cmd": "sequoia:guide:phrase_listen",
            }
        )

    if adv_needed and bottleneck == "spelling":
        steps_data.append(
            {
                "num": 3,
                "state": "now" if total_due == 0 else "",
                "title": i18n.tr("step3_spell_t"),
                "tag": i18n.tr("step3_spell_tag"),
                "desc": str(lp_adv.get("text") or i18n.tr("step3_spell_d")),
                "btn": str(lp_adv.get("action_label") or i18n.tr("step3_spell_btn")),
                "cmd": str(lp_adv.get("action_cmd") or "sequoia:guide:mistakes_blind"),
            }
        )
    elif mistake_cnt > 0:
        steps_data.append(
            {
                "num": 3,
                "state": "now" if (total_due == 0 and bottleneck != "listening") else "",
                "title": i18n.tr("step3_err_t", cnt=mistake_cnt),
                "tag": i18n.tr("step3_err_tag"),
                "desc": i18n.tr("step3_err_d"),
                "btn": i18n.tr("step3_err_btn"),
                "cmd": "sequoia:guide:mistakes_blind",
            }
        )
    elif ahead_count > 0:
        steps_data.append(
            {
                "num": 3,
                "state": "",
                "title": i18n.tr("step3_ahead_t", cnt=ahead_count),
                "tag": i18n.tr("step3_ahead_tag"),
                "desc": i18n.tr("step3_ahead_d", tom=tom_due),
                "btn": i18n.tr("step3_ahead_btn"),
                "cmd": "sequoia:guide:ahead_listen",
            }
        )
    else:
        steps_data.append(
            {
                "num": 3,
                "state": "",
                "title": i18n.tr("step3_rev_t"),
                "tag": i18n.tr("step3_rev_tag"),
                "desc": i18n.tr("step3_rev_d"),
                "btn": i18n.tr("step3_rev_btn"),
                "cmd": "sequoia:guide:today_listen",
            }
        )

    if adv_needed and adv_key in ("lag_reading", "verify_exam"):
        steps_data.append(
            {
                "num": 4,
                "state": "now" if (total_due == 0 and mistake_cnt == 0 and bottleneck not in ("listening", "spelling")) else "",
                "title": i18n.tr("step4_exam_t"),
                "tag": i18n.tr("step4_exam_tag"),
                "desc": str(lp_adv.get("text") or i18n.tr("step4_exam_d")),
                "btn": str(lp_adv.get("action_label") or i18n.tr("step4_exam_btn")),
                "cmd": str(lp_adv.get("action_cmd") or "sequoia:open_exam:studied"),
            }
        )
    elif isinstance(checkup_nudge, dict) and checkup_nudge.get("should_nudge"):
        rec_m = str(checkup_nudge.get("recommended_mode") or "studied")
        steps_data.append(
            {
                "num": 4,
                "state": "now" if (total_due == 0 and mistake_cnt == 0 and not adv_needed) else "",
                "title": i18n.tr("step4_nudge_t"),
                "tag": i18n.tr("step4_nudge_tag"),
                "desc": f"{checkup_nudge.get('reason', '')}{i18n.tr('step4_nudge_suffix')}",
                "btn": i18n.tr("heat_go_quiz"),
                "cmd": f"sequoia:open_quiz:{rec_m}",
            }
        )
    else:
        est_note = i18n.tr("step4_eta_prefix", need=est_days) if est_days else ""
        goal_tail = i18n.tr("step4_goal_steady", goal=raw_goal) if raw_goal else i18n.tr("step4_vocab_steady")
        steps_data.append(
            {
                "num": 4,
                "state": "",
                "title": i18n.tr("step4_long_t"),
                "tag": i18n.tr("step4_long_tag"),
                "desc": i18n.tr("step4_long_d", eta=est_note, goal=goal_tail),
                "btn": i18n.tr("step4_long_btn"),
                "cmd": "sequoia:open_quiz:vocab",
            }
        )

    guide_rows: list[str] = []
    for st in steps_data:
        row_cls = "sq-step-row"
        if st["state"] == "now":
            row_cls += " is-now"
        elif st["state"] == "done":
            row_cls += " is-done"
        guide_rows.append(
            f'<div class="{row_cls}">'
            '  <div class="sq-step-left">'
            f'    <span class="sq-step-num">{int(st["num"])}</span>'
            '    <div class="sq-step-body">'
            f'      <div class="sq-step-title">{html.escape(st["title"])}<span class="sq-step-tag">{html.escape(st["tag"])}</span></div>'
            f'      <div class="sq-step-desc">{html.escape(st["desc"])}</div>'
            '    </div>'
            '  </div>'
            f'  <button type="button" class="sq-home-action" onclick="pycmd(\'{st["cmd"]}\')">{html.escape(st["btn"])}</button>'
            '</div>'
        )

    # Part 2D: Permanent Monthly Archive
    month_rows: list[str] = []
    for mr in stats.get("monthly_history", []):
        m_val = i18n.tr(
            "heat_month_val",
            days=int(mr["active_days"]),
            w=int(mr.get("words", 0)),
            r=int(mr["reviews"]),
            m=mr["minutes"],
        )
        month_rows.append(
            '<div class="sq-m-row">'
            f'  <span class="sq-m-lbl">{html.escape(mr["ym"])}</span>'
            '  <div class="sq-m-track">'
            f'    <div class="sq-m-fill" style="width:{int(mr["pct"])}%;"></div>'
            '  </div>'
            f'  <span class="sq-m-val">{html.escape(m_val)}</span>'
            '</div>'
        )

    # Part 2E: Real-time Recent Studied Words
    _OUT_MAP = {
        "pass": ("hist_out_pass", "is-ok"),
        "mastered": ("hist_out_pass", "is-ok"),
        "corrected": ("hist_out_corr", "is-warn"),
        "again": ("hist_out_again", "is-err"),
        "hard": ("hist_out_hard", "is-warn"),
        "good": ("hist_out_good", "is-ok"),
        "easy": ("hist_out_easy", "is-ok"),
        "quiz_ok": ("hist_out_quiz_ok", "is-ok"),
        "quiz_err": ("hist_out_quiz_err", "is-err"),
    }
    rec_rows: list[str] = []
    hist_items = list(recent_history or [])[:12]
    if not hist_items:
        rec_rows.append(f'<div class="sq-hist-empty">{html.escape(i18n.tr("hist_empty"))}</div>')
    else:
        for h_it in hist_items:
            h_word = str(h_it.get("word") or "").strip()
            if not h_word:
                continue
            h_mean = str(h_it.get("meaning") or "").strip()
            h_date = str(h_it.get("date") or "")
            h_time = str(h_it.get("time") or "")
            t_disp = h_time if h_date == today_iso else (f"{h_date[5:]} {h_time}".strip() if len(h_date) >= 10 else h_time)
            out_k, out_cls = _OUT_MAP.get(str(h_it.get("outcome") or "good"), ("hist_out_good", "is-ok"))
            h_lang = str(h_it.get("lang") or "en").strip().lower() or "en"
            spk_cmd = f"sequoia:speak_sentence:{h_lang}:{urllib.parse.quote(h_word)}"
            mean_html = f'<span class="sq-hist-mean">{html.escape(h_mean)}</span>' if h_mean else ""
            rec_rows.append(
                '<div class="sq-hist-row">'
                f'  <span class="sq-hist-time">{html.escape(t_disp)}</span>'
                '  <span class="sq-hist-main">'
                f'    <b class="sq-hist-word">{html.escape(h_word)}</b>'
                f'    {mean_html}'
                '  </span>'
                f'  <span class="sq-hist-badge {out_cls}">{html.escape(i18n.tr(out_k))}</span>'
                f'  <button type="button" class="sq-hist-spk" data-cmd="{html.escape(spk_cmd)}" onclick="pycmd(this.dataset.cmd)">{app_theme.svg_icon("volume", 12)}</button>'
                '</div>'
            )
    rec_footer = (
        '<div class="sq-hist-foot">'
        f'  <button type="button" class="sq-link-btn" onclick="pycmd(\'sequoia:open_history\')">{html.escape(i18n.tr("hist_view_all"))} →</button>'
        '</div>'
    )

    pill_lbl = html.escape(raw_goal) if raw_goal else html.escape(i18n.tr("heat_daily_label"))
    cet_pill_html = (
        f'      <span class="sq-cet-pill">{app_theme.svg_icon("target", 13)} {i18n.tr("heat_days_left", goal=html.escape(raw_goal or i18n.tr("heat_daily_label")), d=cet4_days)}</span>'
        if has_exam_date
        else f'      <span class="sq-cet-pill">{app_theme.svg_icon("target", 13)} {pill_lbl}</span>'
    )
    rtl_attr = ' dir="rtl"' if i18n.is_rtl() else ""

    return (
        f'<details class="sq-heat-fold" id="sq-heat-fold" open{rtl_attr}>'
        '  <summary class="sq-heat-summary">'
        f'    <span class="sq-heat-title">{summary_left}</span>'
        '    <span class="sq-heat-right">'
        f'{cet_pill_html}'
        f'      <span class="sq-heat-toggle">{html.escape(i18n.tr("heat_goal_progress"))} <span class="sq-chev">▾</span></span>'
        '    </span>'
        '  </summary>'
        '  <div class="sq-heat-drawer">'
        f'    {goal_html}'
        f'    {nudge_bar_html}'
        '    <div class="sq-act-head">'
        '      <div class="sq-mini-tabs">'
        f'        <button type="button" class="sq-mini-tab active" data-tab="near" onclick="window._sqGoalTab(\'near\')">{html.escape(i18n.tr("heat_tab_near"))}</button>'
        f'        <button type="button" class="sq-mini-tab" data-tab="guide" onclick="window._sqGoalTab(\'guide\')">{html.escape(i18n.tr("heat_tab_guide"))}</button>'
        f'        <button type="button" class="sq-mini-tab" data-tab="month" onclick="window._sqGoalTab(\'month\')">{html.escape(i18n.tr("heat_tab_month"))}</button>'
        f'        <button type="button" class="sq-mini-tab" data-tab="recent" onclick="window._sqGoalTab(\'recent\')">{html.escape(i18n.tr("heat_tab_recent"))}</button>'
        '      </div>'
        f'      <button type="button" class="sq-link-btn" onclick="pycmd(\'sequoia:open_stats\')">{app_theme.svg_icon("bar_chart", 13)} {html.escape(i18n.tr("heat_open_stats"))}</button>'
        '    </div>'
        '    <div class="sq-act-grid" id="sq-tab-near">'
        '      <div class="sq-sub-panel">'
        '        <div class="sq-sub-head">'
        f'          <span>{html.escape(i18n.tr("heat_wk_head"))}</span>'
        f'          <span class="sq-sub-note">{week_active}/{week_target}</span>'
        '        </div>'
        f'        <div class="sq-wk-row">{"".join(week_cells)}</div>'
        '      </div>'
        '      <div class="sq-sub-panel">'
        '        <div class="sq-sub-head">'
        f'          <span>{html.escape(i18n.tr("heat_fc_head"))}</span>'
        f'          <span class="sq-sub-note">{html.escape(i18n.tr("heat_fc_summary", tom=tom_due, tot=up_total))}</span>'
        '        </div>'
        f'        <div class="sq-fc-chart">{"".join(fc_cols)}</div>'
        '      </div>'
        '    </div>'
        f'    <div class="sq-guide-panel" id="sq-tab-guide">{"".join(guide_rows)}</div>'
        f'    <div class="sq-month-panel" id="sq-tab-month">{"".join(month_rows)}</div>'
        f'    <div class="sq-recent-panel" id="sq-tab-recent">{"".join(rec_rows)}{rec_footer}</div>'
        '  </div>'
        '</details>'
        '<script>(function(){'
        'var d=document.getElementById("sq-heat-fold");'
        'if(d){try{if(localStorage.getItem("sq_checkin_open")==="0")d.removeAttribute("open");'
        'd.addEventListener("toggle",function(){try{localStorage.setItem("sq_checkin_open",d.open?"1":"0");}catch(e){}});}catch(e){}}'
        'var nb=document.getElementById("sq-nudge-bar");'
        'if(nb){try{if(localStorage.getItem("sq_nudge_dismissed")===nb.dataset.day)nb.style.display="none";}catch(e){}}'
        'window._sqDismissNudge=function(){var n=document.getElementById("sq-nudge-bar");if(!n)return;n.style.display="none";'
        'try{localStorage.setItem("sq_nudge_dismissed",n.dataset.day||"1");}catch(e){}};'
        'window._sqGoalTab=function(tab){'
        'var near=document.getElementById("sq-tab-near"),guide=document.getElementById("sq-tab-guide"),mon=document.getElementById("sq-tab-month"),rec=document.getElementById("sq-tab-recent");'
        'if(!near||!mon)return;'
        'near.classList.toggle("hidden",tab!=="near");'
        'if(guide)guide.classList.toggle("active",tab==="guide");'
        'mon.classList.toggle("active",tab==="month");'
        'if(rec)rec.classList.toggle("active",tab==="recent");'
        'document.querySelectorAll(".sq-mini-tab").forEach(function(b){b.classList.toggle("active",b.dataset.tab===tab);});'
        'try{localStorage.setItem("sq_goal_tab",tab);}catch(e){}'
        '};'
        'try{var saved=localStorage.getItem("sq_goal_tab");if(saved==="month"||saved==="guide"||saved==="recent")window._sqGoalTab(saved);}catch(e){}'
        '})();</script>'
    )
