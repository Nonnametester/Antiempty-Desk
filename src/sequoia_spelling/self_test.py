"""Self-initiated random sampling quiz, mistake-book checkup, vocabulary screening, and adaptive history."""

from __future__ import annotations

import math
import datetime
import html
import json
import os
import random
import re
import time
from typing import Any, Callable

from aqt.qt import (
    QCheckBox,
    QComboBox,
    QDialog,
    QEvent,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QKeySequence,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QObject,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QTimer,
    QVBoxLayout,
    QWidget,
    Qt,
    qconnect,
)

if __package__:
    from . import desk_log as diag
    from . import app_theme, data_store, deck_registry, i18n, languages, proficiency, quick_add, tts_player
else:
    import app_theme
    import data_store
    import desk_log as diag
    import deck_registry
    import i18n
    import languages
    import proficiency
    import quick_add
    import tts_player

_DEFAULT_HISTORY_PATH = os.path.join(os.path.dirname(__file__), "quiz_history.json")
_HISTORY_PATH = _DEFAULT_HISTORY_PATH
_WORD_DECKS = (
    deck_registry.DEFAULT_VOCAB_NAME,
    deck_registry.DEFAULT_CORE_NAME,
    deck_registry.DEFAULT_ADV_NAME,
)
_CORE_DECK = deck_registry.DEFAULT_CORE_NAME
_ADV_DECK = deck_registry.DEFAULT_ADV_NAME

MODE_LABELS: dict[str, str] = {
    "studied": "已学词抽测",
    "mistakes": "错词本验收",
    "overall": "词库整体抽测",
    "vocab": "词汇量筛查",
}

STYLE_LABELS: dict[str, str] = {
    "mixed": "混合测验（全题型）",
    "en_to_cn": "英译中四选一",
    "blind_choice": "盲听选",
    "cn_to_en": "中译英",
    "blind_dict": "盲听写",
    "choice": "英译中四选一",
    "dictation": "中译英",
}


def get_mode_label(mode_key: str) -> str:
    """Return localized display label for a self-test mode key."""
    key_map = {
        "studied": "st_mode_studied",
        "mistakes": "st_mode_mistakes",
        "overall": "st_mode_overall",
        "vocab": "st_mode_vocab",
    }
    tr_key = key_map.get(str(mode_key or ""))
    return i18n.tr(tr_key) if tr_key else str(mode_key or "")


def get_style_label(style_key: str) -> str:
    """Return localized display label for a self-test question style."""
    key_map = {
        "mixed": "st_style_mixed",
        "en_to_cn": "st_style_en2zh",
        "choice": "st_style_en2zh",
        "blind_choice": "st_style_listen_mc",
        "cn_to_en": "st_style_zh2en",
        "dictation": "st_style_zh2en",
        "blind_dict": "st_style_listen_spell",
    }
    tr_key = key_map.get(str(style_key or ""))
    return i18n.tr(tr_key) if tr_key else str(style_key or "")


def get_tier_label(tier_key: str) -> str:
    """Return localized display label for a vocabulary screening tier."""
    key_map = {
        "tier1": "st_tier_1",
        "tier2": "st_tier_2",
        "tier3": "st_tier_3",
        "tier4": "st_tier_4",
        "tier5": "st_tier_5",
    }
    tr_key = key_map.get(str(tier_key or ""))
    return i18n.tr(tr_key) if tr_key else str(tier_key or "")

CHOICE_QTYPES: tuple[str, ...] = ("en_to_cn", "blind_choice", "choice")
TYPING_QTYPES: tuple[str, ...] = ("cn_to_en", "blind_dict", "dictation")

ANTI_SPAM_MS = 450
MIN_RECORDED_QUESTIONS = 10
TRAP_PROBABILITY = 0.08
EXAM_WEIGHT = 1.25
PRACTICE_WEIGHT = 1.0

# Stratified curated pools for Vocabulary Screening (0 -> 9,000 words)
_TIER_1_WORDS: tuple[tuple[str, str, str], ...] = (
    ("important", "ɪmˈpɔːrtnt", "重要的；有重大影响的"),
    ("different", "ˈdɪfrənt", "不同的；与众不同的"),
    ("develop", "dɪˈveləp", "发展；开发；培养"),
    ("believe", "bɪˈliːv", "相信；认为"),
    ("problem", "ˈprɑːbləm", "问题；难题"),
    ("possible", "ˈpɑːsəbl", "可能的；可行的"),
    ("support", "səˈpɔːrt", "支持；支撑；供养"),
    ("remember", "rɪˈmembər", "记得；牢记"),
    ("continue", "kənˈtɪnjuː", "继续；持续"),
    ("explain", "ɪkˈspleɪn", "解释；说明"),
    ("decide", "dɪˈsaɪd", "决定；下决心"),
    ("improve", "ɪmˈpruːv", "改善；提高"),
    ("compare", "kəmˈper", "比较；对比"),
    ("provide", "prəˈvaɪd", "提供；供给"),
    ("discover", "dɪˈskʌvər", "发现；发觉"),
    ("actually", "ˈæktʃuəli", "实际上；事实上"),
    ("suggest", "səˈdʒest", "建议；暗示"),
    ("prepare", "prɪˈper", "准备；预备"),
    ("protect", "prəˈtekt", "保护；防护"),
    ("consider", "kənˈsɪdər", "考虑；认为"),
    ("increase", "ɪnˈkriːs", "增加；增长"),
    ("control", "kənˈtroʊl", "控制；管理"),
    ("receive", "rɪˈsiːv", "收到；接待"),
    ("expect", "ɪkˈspekt", "期待；预料"),
)

_TIER_2_WORDS: tuple[tuple[str, str, str], ...] = (
    ("acquire", "əˈkwaɪər", "获得；学到"),
    ("ambition", "æmˈbɪʃn", "抱负；野心"),
    ("apparent", "əˈpærənt", "明显的；表面上的"),
    ("attitude", "ˈætɪtuːd", "态度；看法"),
    ("challenge", "ˈtʃælɪndʒ", "挑战；质疑"),
    ("circumstance", "ˈsɜːrkəmstæns", "环境；情况；境遇"),
    ("concentrate", "ˈkɑːnsntreɪt", "集中注意力；浓缩"),
    ("confidence", "ˈkɑːnfɪdəns", "信心；信任"),
    ("consistent", "kənˈsɪstənt", "一致的；始终如一的"),
    ("consume", "kənˈsuːm", "消耗；消费"),
    ("determine", "dɪˈtɜːrmɪn", "决定；确定；测定"),
    ("efficient", "ɪˈfɪʃnt", "高效的；有能力的"),
    ("emphasis", "ˈemfəsɪs", "强调；重点"),
    ("enormous", "ɪˈnɔːrməs", "巨大的；庞大的"),
    ("essential", "ɪˈsenʃl", "必不可少的；本质的"),
    ("estimate", "ˈestɪmeɪt", "估计；估价"),
    ("evidence", "ˈevɪdəns", "证据；证明"),
    ("flexible", "ˈfleksəbl", "灵活的；有弹性的"),
    ("guarantee", "ˌɡærənˈtiː", "保证；担保"),
    ("ignore", "ɪɡˈnɔːr", "忽视；不理睬"),
    ("maintain", "meɪnˈteɪn", "维持；坚持认为"),
    ("obvious", "ˈɑːbviəs", "明显的；显而易见的"),
    ("potential", "pəˈtenʃl", "潜在的；潜力"),
    ("strategy", "ˈstrætədʒi", "策略；战略"),
)

_TIER_3_FALLBACK: tuple[tuple[str, str, str], ...] = (
    ("abundant", "əˈbʌndənt", "丰富的；充裕的"),
    ("adequate", "ˈædɪkwət", "足够的；胜任的"),
    ("allocate", "ˈæləkeɪt", "分配；拨出"),
    ("alternative", "ɔːlˈtɜːrnətɪv", "可替代的；替代方案"),
    ("compensate", "ˈkɑːmpenseɪt", "补偿；弥补"),
    ("compromise", "ˈkɑːmprəmaɪz", "妥协；折中"),
    ("consequence", "ˈkɑːnsɪkwens", "结果；后果"),
    ("contemporary", "kənˈtempəreri", "当代的；同时代的"),
    ("crucial", "ˈkruːʃl", "至关重要的"),
    ("diminish", "dɪˈmɪnɪʃ", "减少；削弱"),
    ("distinguish", "dɪˈstɪŋɡwɪʃ", "区分；辨别"),
    ("eliminate", "ɪˈlɪmɪneɪt", "消除；淘汰"),
    ("enhance", "ɪnˈhæns", "提高；增强"),
    ("equivalent", "ɪˈkwɪvələnt", "等价的；相当于"),
    ("fluctuate", "ˈflʌktʃueɪt", "波动；起伏"),
    ("fundamental", "ˌfʌndəˈmentl", "基本的；根本的"),
    ("implement", "ˈɪmplɪment", "实施；执行"),
    ("incentive", "ɪnˈsentɪv", "激励；动机"),
    ("inevitable", "ɪnˈevɪtəbl", "不可避免的"),
    ("perspective", "pərˈspektɪv", "视角；观点"),
)

_TIER_4_FALLBACK: tuple[tuple[str, str, str], ...] = (
    ("ambiguous", "æmˈbɪɡjuəs", "模棱两可的；含糊的"),
    ("chronicle", "ˈkrɑːnɪkl", "编年史；记录"),
    ("coherent", "koʊˈhɪrənt", "连贯的；条理清楚的"),
    ("compatible", "kəmˈpætəbl", "兼容的；合得来的"),
    ("credibility", "ˌkredəˈbɪləti", "可信度；公信力"),
    ("deteriorate", "dɪˈtɪriəreɪt", "恶化；变坏"),
    ("discrepancy", "dɪˈskrepənsi", "差异；不一致"),
    ("eloquent", "ˈeləkwənt", "雄辩的；有说服力的"),
    ("feasible", "ˈfiːzəbl", "可行的；行得通的"),
    ("formidable", "ˈfɔːrmɪdəbl", "令人敬畏的；艰难的"),
    ("imminent", "ˈɪmɪnənt", "即将来临的；迫近的"),
    ("intricate", "ˈɪntrɪkət", "错综复杂的"),
    ("intrinsic", "ɪnˈtrɪnzɪk", "固有的；内在的"),
    ("jeopardize", "ˈdʒepərdaɪz", "危害；危及"),
    ("lucrative", "ˈluːkrətɪv", "利润丰厚的；赚钱的"),
    ("negligible", "ˈneɡlɪdʒəbl", "微不足道的"),
    ("paradox", "ˈpærədɑːks", "悖论；自相矛盾"),
    ("plausible", "ˈplɔːzəbl", "貌似合理的；可信的"),
    ("resilient", "rɪˈzɪliənt", "有弹性的；能迅速恢复的"),
    ("tangible", "ˈtændʒəbl", "有形的；切实的"),
)

_TIER_5_WORDS: tuple[tuple[str, str, str], ...] = (
    ("alleviate", "əˈliːvieɪt", "缓和；减轻痛苦"),
    ("anachronism", "əˈnækrənɪzəm", "时代错误；过时事物"),
    ("auspicious", "ɔːˈspɪʃəs", "吉利的；好兆头的"),
    ("benevolent", "bəˈnevələnt", "仁慈的；慈善的"),
    ("clandestine", "klænˈdestɪn", "秘密的；私下的"),
    ("corroborate", "kəˈrɑːbəreɪt", "证实；确证"),
    ("dearth", "dɜːrθ", "缺乏；短缺"),
    ("ebullient", "ɪˈbʊliənt", "热情洋溢的"),
    ("ephemeral", "ɪˈfemərəl", "短暂的；转瞬即逝的"),
    ("equivocal", "ɪˈkwɪvəkl", "模棱两可的；可疑的"),
    ("exacerbate", "ɪɡˈzæsərbeɪt", "使恶化；加剧"),
    ("fastidious", "fæˈstɪdiəs", "挑剔的；苛求的"),
    ("gregarious", "ɡrɪˈɡeriəs", "群居的；爱社交的"),
    ("harbinger", "ˈhɑːrbɪndʒər", "先驱；预兆"),
    ("immutable", "ɪˈmjuːtəbl", "不可改变的"),
    ("inadvertently", "ˌɪnədˈvɜːrtəntli", "无意中；疏忽地"),
    ("mitigate", "ˈmɪtɪɡeɪt", "缓和；减轻"),
    ("ostensibly", "ɑːˈstensəbli", "表面上；佯称"),
    ("pernicious", "pərˈnɪʃəs", "有害的；恶性的"),
    ("pragmatic", "præɡˈmætɪk", "务实的；实用主义的"),
    ("recalcitrant", "rɪˈkælsɪtrənt", "顽抗的；不服从的"),
    ("transient", "ˈtrænziənt", "短暂的；暂时的"),
    ("ubiquitous", "juːˈbɪkwɪtəs", "无所不在的"),
    ("vindicate", "ˈvɪndɪkeɪt", "证明清白；证实有理"),
)

VOCAB_TIERS: tuple[dict[str, Any], ...] = (
    {"key": "tier1", "name": "基础高频", "band": "0~2000", "weight": 2000, "pool": _TIER_1_WORDS},
    {"key": "tier2", "name": "高中过渡", "band": "2000~3500", "weight": 1500, "pool": _TIER_2_WORDS},
    {"key": "tier3", "name": "四级核心", "band": "3500~4800", "weight": 1300, "pool": _TIER_3_FALLBACK, "deck": _CORE_DECK},
    {"key": "tier4", "name": "四级进阶", "band": "4800~6500", "weight": 1700, "pool": _TIER_4_FALLBACK, "deck": _ADV_DECK},
    {"key": "tier5", "name": "六级高阶", "band": "6500~9000", "weight": 2500, "pool": _TIER_5_WORDS},
)

# Concise English glosses for all 112 curated screening anchors so non-CJK UIs never leak Hanzi
_VOCAB_TIER_EN_GLOSS: dict[str, str] = {
    # Tier 1
    "important": "of great significance or value",
    "different": "not the same; distinct",
    "develop": "grow, advance, or build gradually",
    "believe": "accept as true; hold an opinion",
    "problem": "a difficult matter needing a solution",
    "possible": "able to happen or be done",
    "support": "bear weight; give help or encouragement",
    "remember": "keep in mind; recall from memory",
    "continue": "persist or keep going without stopping",
    "explain": "make clear by describing in detail",
    "decide": "make a choice or reach a conclusion",
    "improve": "make or become better",
    "compare": "examine similarities and differences",
    "provide": "supply or make available for use",
    "discover": "find unexpectedly or for the first time",
    "actually": "in fact; really",
    "suggest": "put forward an idea for consideration",
    "prepare": "make ready beforehand",
    "protect": "keep safe from harm or injury",
    "consider": "think carefully about",
    "increase": "become or make greater in size or amount",
    "control": "direct or regulate behavior or action",
    "receive": "be given or presented with",
    "expect": "regard as likely to happen",
    # Tier 2
    "acquire": "gain or obtain through effort",
    "ambition": "a strong desire to achieve something",
    "apparent": "clearly visible or seemingly true",
    "attitude": "a settled way of thinking or feeling",
    "challenge": "a demanding task; call into question",
    "circumstance": "a condition or fact connected with an event",
    "concentrate": "focus full attention; gather together",
    "confidence": "firm trust or belief in oneself",
    "consistent": "acting or done in the same way over time",
    "consume": "use up, eat, or spend resources",
    "determine": "establish firmly; decide or ascertain",
    "efficient": "achieving maximum productivity with little waste",
    "emphasis": "special importance or prominence given",
    "enormous": "very large in size, quantity, or extent",
    "essential": "absolutely necessary; fundamental",
    "estimate": "roughly calculate or judge value",
    "evidence": "facts or signs proving something is true",
    "flexible": "able to bend or adapt easily",
    "guarantee": "a formal promise or assurance",
    "ignore": "refuse to notice or pay attention to",
    "maintain": "keep in good condition; assert strongly",
    "obvious": "easily perceived or understood; clear",
    "potential": "having the capacity to develop later",
    "strategy": "a long-term plan to achieve a goal",
    # Tier 3
    "abundant": "existing in very large quantities; plentiful",
    "adequate": "satisfactory or acceptable in quality or amount",
    "allocate": "distribute resources for a particular purpose",
    "alternative": "available as another possibility or choice",
    "compensate": "make up for loss, damage, or effort",
    "compromise": "settle a dispute by mutual concession",
    "consequence": "a result or effect of an action",
    "contemporary": "belonging to the present time; modern",
    "crucial": "decisive or critical in importance",
    "diminish": "make or become smaller or less",
    "distinguish": "recognize or treat as different",
    "eliminate": "completely remove or get rid of",
    "enhance": "intensify, increase, or further improve",
    "equivalent": "equal in value, function, or meaning",
    "fluctuate": "rise and fall irregularly in level",
    "fundamental": "forming a necessary base or core",
    "implement": "put a plan or system into effect",
    "incentive": "something that motivates or encourages action",
    "inevitable": "certain to happen; unavoidable",
    "perspective": "a particular viewpoint or way of seeing",
    # Tier 4
    "ambiguous": "open to more than one interpretation; unclear",
    "chronicle": "a factual written account of events in order",
    "coherent": "logical, well-organized, and consistent",
    "compatible": "able to exist or work together smoothly",
    "credibility": "the quality of being trusted and believed",
    "deteriorate": "become progressively worse",
    "discrepancy": "an unexpected difference between facts",
    "eloquent": "fluent, vivid, and persuasive in speech",
    "feasible": "possible and practical to accomplish",
    "formidable": "inspiring fear or respect through difficulty",
    "imminent": "about to happen very soon",
    "intricate": "very complicated or finely detailed",
    "intrinsic": "belonging naturally; essential and inherent",
    "jeopardize": "put into a situation of danger or loss",
    "lucrative": "producing a great deal of profit",
    "negligible": "so small as to be not worth considering",
    "paradox": "a seemingly self-contradictory statement",
    "plausible": "seeming reasonable or probable",
    "resilient": "able to recover quickly from difficulties",
    "tangible": "perceptible by touch; clear and concrete",
    # Tier 5
    "alleviate": "make pain or difficulty less severe",
    "anachronism": "something placed outside its proper historical period",
    "auspicious": "conducive to success; favorable",
    "benevolent": "well-meaning and kindly",
    "clandestine": "kept secret or done covertly",
    "corroborate": "confirm or give support to a statement",
    "dearth": "a scarcity or lack of something",
    "ebullient": "cheerful and full of energy",
    "ephemeral": "lasting for a very short time",
    "equivocal": "uncertain or deliberately ambiguous",
    "exacerbate": "make a problem or bad situation worse",
    "fastidious": "very attentive to detail; hard to please",
    "gregarious": "fond of company; sociable",
    "harbinger": "a sign that announces what is to come",
    "immutable": "unchanging over time; unable to be altered",
    "inadvertently": "without intention; accidentally",
    "mitigate": "make less severe, serious, or painful",
    "ostensibly": "apparently or purportedly, but perhaps not actually",
    "pernicious": "having a harmful effect in a subtle way",
    "pragmatic": "dealing with things sensibly and realistically",
    "recalcitrant": "stubbornly uncooperative toward authority",
    "transient": "lasting only for a short time; temporary",
    "ubiquitous": "present, appearing, or found everywhere",
    "vindicate": "clear of blame or prove to be right",
}

_HANZI_CHECK_RE = re.compile(r"[\u4e00-\u9fff]")


def _resolve_tier_word_gloss(word: str, zh_gloss: str, study_lang: str | None = None) -> str:
    """Resolve vocabulary screening gloss for active study_lang (never leaks Hanzi to non-CJK users)."""
    sl = i18n.normalize_lang(study_lang or i18n.get_study_lang())
    if sl == "zh_CN":
        return zh_gloss
    cached = data_store.get_cached_gloss(f"vtier:{word.strip().lower()}", sl)
    if cached and cached.get("meaning"):
        return str(cached["meaning"]).strip()
    if sl == "zh_TW":
        return zh_gloss
    return _VOCAB_TIER_EN_GLOSS.get(word.strip().lower(), zh_gloss)


def _resolve_card_quiz_meaning(
    note: Any,
    fields: dict[str, Any],
    study_lang: str | None = None,
) -> str:
    """Resolve localized meaning for a deck card honoring gloss_cache and study_lang."""
    sl = i18n.normalize_lang(study_lang or i18n.get_study_lang())
    base_sl = i18n.ui_lang_to_base_lang(sl)
    raw_m = str(fields.get("meaning_cn") or "")
    plain_m = _clean_meaning(raw_m)
    word_k = str(fields.get("word") or fields.get("english") or "").strip()
    ex_en_k = str(fields.get("example_en") or "")
    nid = int(getattr(note, "id", 0) or 0) if note is not None else 0
    if nid > 0:
        sh = data_store.compute_gloss_hash(word_k, re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", raw_m))).strip(), ex_en_k)
        cached = data_store.get_cached_gloss(nid, sl, src_hash=sh)
        if cached and cached.get("meaning"):
            return _clean_meaning(str(cached["meaning"]))
    if base_sl == "en":
        men = _clean_meaning(str(fields.get("meaning_en") or ""))
        if men and (not plain_m or not languages.text_matches_study_lang(plain_m, "en_US")):
            return men
    return plain_m


def compute_grade(score: int) -> tuple[str, str]:
    """Return (letter_grade, short_comment) for 0..100 score."""
    s = int(score)
    if s >= 92:
        return "S", i18n.tr("st_grade_s")
    if s >= 80:
        return "A", i18n.tr("st_grade_a")
    if s >= 65:
        return "B", i18n.tr("st_grade_b")
    if s >= 50:
        return "C", i18n.tr("st_grade_c")
    return "D", i18n.tr("st_grade_d")


def _active_history_path() -> str:
    return data_store.resolve_data_file("quiz_history.json", _HISTORY_PATH, _DEFAULT_HISTORY_PATH)


def _quiz_rows(path):
    try:
        with open(path, encoding="utf-8") as fh:
            data = data_store.read_record_json(fh)
    except FileNotFoundError:
        return [], True
    except (OSError, ValueError, RecursionError):
        return [], False
    if not isinstance(data, list):
        return [], False
    rows = []
    for row in data:
        if not isinstance(row, dict):
            continue
        try:
            if not math.isfinite(float(row.get("ts", 0))):
                continue
            int(row["score"])
            int(row.get("estimated_vocab", 0))
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        rows.append(row)
    return rows, len(rows) == len(data)


def load_quiz_history() -> list[dict[str, Any]]:
    return _quiz_rows(_active_history_path())[0]


def save_quiz_record(record: dict[str, Any]) -> list[dict[str, Any]]:
    """Never publish a filtered projection over a damaged original."""
    path = _active_history_path()
    with data_store.record_guard(path) as acquired:
        if acquired:
            return _append_quiz(path, record)
    app_theme.show_toast(i18n.tr("record_write_error"), period=4500, kind="warn")
    return _quiz_rows(path)[0]


def _append_quiz(path, record):
    history, intact = _quiz_rows(path)
    if intact:
        updated = (history + [record])[-100:]
        try:
            data_store.write_record_json(path, updated)
            return updated
        except (OSError, TypeError, ValueError):
            diag.warn("quiz.write", error=True)
    else:
        diag.warn("quiz.invalid")
    app_theme.show_toast(i18n.tr("record_write_error"), period=4500, kind="warn")
    return history


def compare_with_history(
    record: dict[str, Any],
    history: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compare like-for-like results, stopping at this entry in saved history."""
    mode = str(record.get("mode", ""))
    cur_ts = float(record.get("ts", 0))
    entry_id = record.get("id")
    prior_same = []
    for row in history:
        if row is record or (entry_id and row.get("id") == entry_id):
            break
        if float(row.get("ts", 0)) > cur_ts or row.get("mode") != mode:
            continue
        if bool(row.get("is_exam")) != bool(record.get("is_exam")):
            continue
        if mode != "vocab" and row.get("style") != record.get("style"):
            continue
        prior_same.append(row)

    prev_score: int | None = int(prior_same[-1]["score"]) if prior_same else None
    cur_score = int(record.get("score", 0))
    score_delta = (cur_score - prev_score) if prev_score is not None else None
    best_prev_score = max((int(r.get("score", 0)) for r in prior_same), default=0)
    is_new_best = bool(prior_same and cur_score > best_prev_score)

    prev_vocab: int | None = None
    vocab_delta: int | None = None
    is_new_best_vocab = False
    if mode == "vocab":
        cur_v = int(record.get("estimated_vocab", 0))
        vocab_priors = [r for r in prior_same if int(r.get("estimated_vocab", 0)) > 0]
        if vocab_priors:
            prev_vocab = int(vocab_priors[-1]["estimated_vocab"])
            vocab_delta = cur_v - prev_vocab
            best_prev_v = max(int(r["estimated_vocab"]) for r in vocab_priors)
            is_new_best_vocab = cur_v > best_prev_v

    return {
        "same_mode_count": len(prior_same),
        "prev_score": prev_score,
        "score_delta": score_delta,
        "is_new_best": is_new_best,
        "best_score": max(cur_score, best_prev_score),
        "prev_vocab": prev_vocab,
        "vocab_delta": vocab_delta,
        "is_new_best_vocab": is_new_best_vocab,
    }


def build_next_step_advice(record: dict[str, Any], comp: dict[str, Any]) -> str:
    """Produce a clear, non-coercive recommendation for the user's next study decision."""
    mode = str(record.get("mode", "studied"))
    score = int(record.get("score", 0))
    delta = comp.get("score_delta")
    wrong_cnt = len(record.get("missed_words") or [])

    if mode == "vocab":
        vocab = int(record.get("estimated_vocab", 0))
        v_str = f"{vocab:,}"
        if vocab < 3200:
            return i18n.tr("st_adv_v_low", v=v_str)
        if vocab < 4500:
            return i18n.tr("st_adv_v_mid", v=v_str)
        return i18n.tr("st_adv_v_high", v=v_str)

    if mode == "mistakes":
        passed_cnt = int(record.get("correct", 0))
        if score >= 85 and passed_cnt > 0:
            return i18n.tr("st_adv_err_good", s=score, c=passed_cnt)
        return i18n.tr("st_adv_err_keep")

    if score >= 90:
        trend = i18n.tr("st_adv_hi_delta", d=delta) if isinstance(delta, int) and delta > 0 else ""
        return i18n.tr("st_adv_hi", s=score, delta=trend)
    if score >= 75:
        if wrong_cnt > 0:
            return i18n.tr("st_adv_ok_err", s=score, w=wrong_cnt)
        return i18n.tr("st_adv_ok", s=score)
    return i18n.tr("st_adv_weak", w=wrong_cnt, s=score)


def _all_quiz_deck_names(col: Any, cfg: dict[str, Any] | None = None, include_phrases: bool = True) -> list[str]:
    if col is None:
        return []
    roles = deck_registry.resolve_roles(col, cfg)
    names: list[str] = []
    seen: set[str] = set()
    pool = list(roles.get("word_decks") or [])
    if include_phrases:
        pool.extend(list(roles.get("phrase_decks") or []))
    pool = deck_registry.sort_decks(pool, cfg)
    for d in pool:
        nm = str(d.get("name") or "")
        if nm and nm not in seen:
            seen.add(nm)
            names.append(nm)
    if not names:
        for d in roles.get("all_decks") or []:
            nm = str(d.get("name") or "")
            if nm and nm not in seen:
                seen.add(nm)
                names.append(nm)
    return names


def _word_deck_names(col: Any, cfg: dict[str, Any] | None = None) -> list[str]:
    if col is None:
        return []
    roles = deck_registry.resolve_roles(col, cfg)
    names = [str(d["name"]) for d in (roles.get("word_decks") or []) if d.get("name")]
    if not names:
        names = [str(d["name"]) for d in (roles.get("all_decks") or []) if d.get("name")]
    return names


def _count_studied_word_cards(col: Any, cfg: dict[str, Any] | None = None) -> int:
    if col is None:
        return 0
    total = 0
    for dname in _word_deck_names(col, cfg):
        try:
            esc = languages.escape_anki_search_val(dname)
            total += len(col.find_cards(f'deck:"{esc}" -is:new'))
        except Exception:
            pass
    return total


def compute_checkup_nudge(col: Any, mistake_tag: str = "拼写易错", cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Non-coercive adaptive checkup signal based on history scores, pace, and Easy-button ratio."""
    history = load_quiz_history()
    studied_words = _count_studied_word_cards(col, cfg)
    mistake_count = 0
    recent_easy_pct = 0.0

    if col is not None:
        tag = (mistake_tag or "拼写易错").strip()
        if tag:
            try:
                mistake_count = len(col.find_cards(languages.format_tag_search(tag)))
            except Exception:
                mistake_count = 0
        try:
            rows = col.db.all("SELECT ease FROM revlog ORDER BY id DESC LIMIT 40")
            if len(rows) >= 25:
                easy_cnt = sum(1 for (e,) in rows if int(e or 0) == 4)
                recent_easy_pct = round(100.0 * easy_cnt / len(rows), 1)
        except Exception:
            recent_easy_pct = 0.0

    non_vocab = [r for r in history if r.get("mode") != "vocab"]
    vocab_recs = [r for r in history if r.get("mode") == "vocab"]
    last_rec = history[-1] if history else None
    last_deck_rec = non_vocab[-1] if non_vocab else None

    latest_score: int | None = int(last_deck_rec["score"]) if last_deck_rec is not None else None
    latest_grade = compute_grade(latest_score)[0] if latest_score is not None else ""
    latest_vocab: int | None = int(vocab_recs[-1]["estimated_vocab"]) if vocab_recs else None

    days_since_last: int | None = None
    delta_studied = studied_words
    if last_rec is not None:
        try:
            ts = float(last_rec.get("ts", 0))
            if ts > 0:
                last_day = datetime.date.fromtimestamp(ts)
                days_since_last = max(0, (datetime.date.today() - last_day).days)
            delta_studied = max(0, studied_words - int(last_rec.get("studied_snapshot", 0)))
        except Exception:
            pass

    # Adaptive cadence driven by past performance (formal 考试 carries slightly higher weight)
    recent_weighted: float | None = None
    if non_vocab:
        tail = non_vocab[-3:]
        w_sum = sum(float(r.get("weight", PRACTICE_WEIGHT)) for r in tail)
        if w_sum > 0:
            recent_weighted = sum(
                float(r.get("score", 0)) * float(r.get("weight", PRACTICE_WEIGHT))
                for r in tail
            ) / w_sum
    plan = proficiency.get_plan_profile(cfg)
    if last_deck_rec is not None and (
        int(last_deck_rec.get("score", 0)) < 70
        or (recent_weighted is not None and recent_weighted < 72.0)
    ):
        day_threshold, word_threshold = 3, 15
    elif len(non_vocab) >= 2 and all(int(r.get("score", 0)) >= 90 for r in non_vocab[-2:]):
        day_threshold, word_threshold = 10, 50
    elif plan.get("configured"):
        day_threshold = int(plan.get("checkup_day_step", 7) or 7)
        word_threshold = int(plan.get("checkup_word_step", 30) or 30)
    else:
        day_threshold, word_threshold = 7, 30

    should_nudge = False
    reason = ""
    recommended_mode = "studied"

    if studied_words >= 20 and recent_easy_pct >= 38.0 and (
        days_since_last is None or days_since_last >= 3 or (latest_score or 0) < 85
    ):
        should_nudge = True
        recommended_mode = "studied"
        reason = i18n.tr("st_nudge_easy", r=int(round(recent_easy_pct)))
    elif last_deck_rec is not None and int(last_deck_rec.get("score", 0)) < 70 and (
        (days_since_last is not None and days_since_last >= 3) or delta_studied >= 15
    ):
        should_nudge = True
        recommended_mode = "studied"
        reason = i18n.tr("st_nudge_low", s=latest_score)
    elif studied_words >= 20 and (
        (last_rec is None) or (delta_studied >= word_threshold)
    ):
        should_nudge = True
        recommended_mode = "vocab" if last_rec is None else "studied"
        if last_rec is None:
            reason = i18n.tr("st_nudge_base", n=studied_words)
        else:
            reason = i18n.tr("st_nudge_new", n=delta_studied)
    elif mistake_count >= 10 and (days_since_last is None or days_since_last >= 3):
        should_nudge = True
        recommended_mode = "mistakes"
        reason = i18n.tr("st_nudge_err", n=mistake_count)
    elif days_since_last is not None and days_since_last >= day_threshold and studied_words >= 15:
        should_nudge = True
        recommended_mode = "studied"
        reason = i18n.tr("st_nudge_days", d=days_since_last)

    return {
        "should_nudge": should_nudge,
        "reason": reason,
        "recommended_mode": recommended_mode,
        "studied_words": studied_words,
        "mistake_count": mistake_count,
        "recent_easy_pct": recent_easy_pct,
        "days_since_last": days_since_last,
        "day_threshold": day_threshold,
        "word_threshold": word_threshold,
        "latest_score": latest_score,
        "latest_grade": latest_grade,
        "latest_vocab": latest_vocab,
        "test_count": len(history),
    }


def _clean_meaning(raw_html: str, max_len: int = 34) -> str:
    """Convert rich card HTML meaning into crisp single-line Chinese gloss."""
    if not raw_html:
        return ""
    rows = re.findall(r'<div\s+class="pos-row"[^>]*>(.*?)</div>', raw_html, flags=re.I | re.S)
    text_src = "；".join(rows[:2]) if rows else raw_html
    txt = re.sub(r"<[^>]+>", " ", text_src)
    txt = html.unescape(re.sub(r"\s+", " ", txt)).strip()
    txt = re.sub(r"\s*[;；]\s*", "；", txt).strip("；; ")
    if len(txt) > max_len:
        cut = txt[:max_len].rstrip("；;，,、 ")
        txt = (cut or txt[:max_len]) + "…"
    return txt


def _extract_audio_filename(raw_audio: str) -> str:
    m = re.search(r"\[sound:([^\]]+)\]", raw_audio or "")
    return m.group(1).strip() if m else ""


_ABBREV_WORDS = frozenset({"e.g.", "i.e.", "etc.", "vs.", "cf.", "ca.", "al.", "mr.", "mrs.", "ms.", "dr.", "prof.", "st.", "jr.", "sr."})
_TRAILING_CLOSERS = "\"'”’)]}》」』"
_SENTENCE_END_CHARS = frozenset(".?!。？！…—")
_SENTENCE_START_CHARS = frozenset("¿¡")


def classify_entry_kind(text: str) -> str:
    """Classify a study item into 'word' (单词), 'phrase' (词组), or 'sentence' (短句)."""
    clean = re.sub(r"\s+", " ", str(text or "")).strip()
    if not clean:
        return "word"
    if clean[0] in _SENTENCE_START_CHARS:
        return "sentence"
    trimmed = clean.rstrip(_TRAILING_CLOSERS).strip()
    if trimmed and trimmed[-1] in _SENTENCE_END_CHARS and trimmed.lower() not in _ABBREV_WORDS:
        return "sentence"
    if len(clean.split()) <= 1:
        return "word"
    return "phrase"


def _extract_word_item(col: Any, cid: int, entry_kind: str = "all") -> dict[str, Any] | None:
    try:
        card = col.get_card(int(cid))
        note = card.note()
    except Exception:
        return None
    fields = deck_registry.extract_note_fields(note)
    if fields["kind"] not in ("word", "phrase"):
        return None
    word = str(fields.get("word") or fields.get("english") or "").strip()
    meaning = _resolve_card_quiz_meaning(note, fields)
    if not word or not meaning or len(word) > 120:
        return None
    ek = classify_entry_kind(word)
    if entry_kind in ("word", "phrase", "sentence") and ek != entry_kind:
        return None
    lang = languages.resolve_card_language(col, card=card, note=note, primary_text=word)
    return {
        "cid": int(card.id),
        "nid": int(note.id),
        "word": word,
        "lang": lang,
        "entry_kind": ek,
        "phonetic": str(fields.get("phonetic_us") or ""),
        "meaning": meaning,
        "audio_file": str(fields.get("audio_file") or ""),
        "ivl": int(getattr(card, "ivl", 0)),
    }


def _collect_distractor_bank(
    col: Any,
    limit: int = 320,
    cfg: dict[str, Any] | None = None,
    non_cjk_only: bool = False,
) -> list[tuple[str, str]]:
    """Collect (word_lower, clean_meaning) pairs for realistic 4-option choices in active study_lang."""
    bank: list[tuple[str, str]] = []
    seen_meanings: set[str] = set()
    sl = i18n.get_study_lang()
    if col is not None:
        cids: list[int] = []
        for dname in _word_deck_names(col, cfg):
            try:
                esc = languages.escape_anki_search_val(dname)
                cids.extend(col.find_cards(f'deck:"{esc}"')[:260])
            except Exception:
                pass
        random.shuffle(cids)
        for cid in cids:
            item = _extract_word_item(col, cid)
            if item is None:
                continue
            m = item["meaning"]
            if non_cjk_only and _HANZI_CHECK_RE.search(m):
                continue
            if m not in seen_meanings:
                seen_meanings.add(m)
                bank.append((item["word"].lower(), m))
                if len(bank) >= limit:
                    break
    for pool in (_TIER_1_WORDS, _TIER_2_WORDS, _TIER_3_FALLBACK, _TIER_4_FALLBACK, _TIER_5_WORDS):
        for w, _ph, zh_m in pool:
            m = _resolve_tier_word_gloss(w, zh_m, study_lang=sl)
            if non_cjk_only and _HANZI_CHECK_RE.search(m):
                continue
            if m not in seen_meanings:
                seen_meanings.add(m)
                bank.append((w.lower(), m))
    return bank


def _make_options(
    word: str,
    correct_meaning: str,
    bank: list[tuple[str, str]],
    is_trap: bool = False,
) -> tuple[list[str], int]:
    w_low = word.strip().lower()
    cands = [m for w, m in bank if w != w_low and m != correct_meaning]
    need = 4 if is_trap else 3
    if len(cands) < need:
        cands = cands + [f"Option {i}" for i in range(1, 6) if f"Option {i}" not in cands]
    distractors = random.sample(cands, need)
    if is_trap:
        random.shuffle(distractors)
        return distractors, -1
    options = distractors + [correct_meaning]
    random.shuffle(options)
    return options, options.index(correct_meaning)


def _normalize_style(style: str) -> str:
    st = str(style or "en_to_cn")
    if st == "choice":
        return "en_to_cn"
    if st == "dictation":
        return "cn_to_en"
    if st in ("mixed", "en_to_cn", "blind_choice", "cn_to_en", "blind_dict"):
        return st
    return "en_to_cn"


def allowed_styles_for_mode(mode: str) -> list[str]:
    """Return selectable quiz styles per self-test / exam mode."""
    if mode == "vocab":
        return ["en_to_cn"]
    if mode == "mistakes":
        return ["blind_dict", "cn_to_en", "blind_choice", "en_to_cn", "mixed"]
    if mode == "studied":
        return ["mixed", "en_to_cn", "blind_choice", "cn_to_en", "blind_dict"]
    return ["en_to_cn", "blind_choice", "cn_to_en", "blind_dict", "mixed"]


def _grade_choice_answer(it: dict[str, Any], opt_idx: int) -> str:
    if it.get("is_trap"):
        return "trap_caught" if opt_idx < 0 else "trap_failed"
    if opt_idx < 0:
        return "skipped"
    return "correct" if opt_idx == int(it.get("answer_idx", -1)) else "wrong"


def _grade_typing_answer(
    it: dict[str, Any],
    raw_text: str,
    skipped: bool = False,
    lenient_accents: bool = True,
) -> str:
    if skipped:
        return "skipped"
    lang = str(it.get("lang") or "en")
    got = languages.normalize_for_match(raw_text, lang=lang, lenient=lenient_accents)
    exp = languages.normalize_for_match(str(it.get("word", "")), lang=lang, lenient=lenient_accents)
    if not got:
        return "skipped"
    return "correct" if got == exp else "wrong"


def compute_honest_score(results: list[dict[str, Any]]) -> dict[str, Any]:
    """Score tests with 1/3 blind-guess penalty, no-match trap rewards/penalties, and rush detection."""
    raw_points = 0.0
    rushed_count = 0
    trap_caught = 0
    trap_failed = 0
    for r in results:
        qtype = str(r.get("qtype", "en_to_cn"))
        outcome = str(r.get("outcome", "skipped"))
        elapsed_ms = int(r.get("elapsed_ms", 0) or 0)
        if 0 < elapsed_ms < 900:
            rushed_count += 1
        if r.get("is_trap") or outcome in ("trap_caught", "trap_failed"):
            if outcome == "trap_caught":
                raw_points += 1.5
                trap_caught += 1
            else:
                raw_points -= 1.5
                trap_failed += 1
        elif qtype in CHOICE_QTYPES:
            if outcome == "correct":
                raw_points += 1.0
            elif outcome == "wrong":
                raw_points -= 1.0 / 3.0
        else:
            if outcome == "correct":
                raw_points += 1.0
    score = max(0, min(100, round(100.0 * max(0.0, raw_points) / max(1, len(results)))))
    return {
        "score": score,
        "raw_points": raw_points,
        "rushed_count": rushed_count,
        "trap_caught": trap_caught,
        "trap_failed": trap_failed,
    }


def build_deck_quiz_items(
    col: Any,
    mode: str,
    count: int = 20,
    style: str = "en_to_cn",
    mistake_tag: str = "拼写易错",
    deck_name: str | None = None,
    trap_prob: float = TRAP_PROBABILITY,
    cfg: dict[str, Any] | None = None,
    entry_kind: str = "all",
) -> list[dict[str, Any]]:
    """Sample items for studied / mistakes / overall tests across 4 question types, content filters, and rare no-match traps."""
    if col is None:
        return []
    style = _normalize_style(style)
    allowed = allowed_styles_for_mode(mode)
    if style not in allowed:
        style = allowed[0]
    eff_ek = entry_kind if entry_kind in ("all", "word", "phrase", "sentence") else "all"
    include_phr = eff_ek != "word"
    quiz_decks = _all_quiz_deck_names(col, cfg, include_phrases=include_phr)
    raw_cids: list[int] = []
    if mode == "studied":
        seen_cids: set[int] = set()
        for dname in quiz_decks:
            try:
                if col.decks.by_name(dname) is None:
                    continue
                esc = languages.escape_anki_search_val(dname)
                for cid in col.find_cards(f'deck:"{esc}" -is:new'):
                    if int(cid) not in seen_cids:
                        seen_cids.add(int(cid))
                        raw_cids.append(int(cid))
            except Exception:
                pass
    elif mode == "mistakes":
        tag = (mistake_tag or "拼写易错").strip()
        if tag:
            raw_cids = [int(c) for c in col.find_cards(languages.format_tag_search(tag))]
    else:  # overall
        targets = [deck_name] if deck_name else quiz_decks
        seen_cids = set()
        for dname in targets:
            if not dname:
                continue
            try:
                if col.decks.by_name(dname) is None:
                    continue
                esc = languages.escape_anki_search_val(dname)
                for cid in col.find_cards(f'deck:"{esc}"'):
                    if int(cid) not in seen_cids:
                        seen_cids.add(int(cid))
                        raw_cids.append(int(cid))
            except Exception:
                pass

    if not raw_cids:
        return []

    sample_n = max(1, min(int(count), len(raw_cids)))
    scan_cap = min(len(raw_cids), max(sample_n * 8, 600))
    # In studied mode, sample broadly while slightly favoring cards with longer intervals (checking false familiarity)
    if mode == "studied" and len(raw_cids) > sample_n:
        candidates = random.sample(raw_cids, scan_cap)
        items_tmp: list[dict[str, Any]] = []
        for cid in candidates:
            it = _extract_word_item(col, cid, entry_kind=eff_ek)
            if it is not None:
                items_tmp.append(it)
                if len(items_tmp) >= sample_n * 3:
                    break
        items_tmp.sort(key=lambda x: (x["ivl"] >= 7, x["ivl"], random.random()), reverse=True)
        top_half = sample_n // 2
        picked = items_tmp[:top_half]
        rest_pool = items_tmp[top_half:]
        if len(rest_pool) > (sample_n - len(picked)):
            picked.extend(random.sample(rest_pool, sample_n - len(picked)))
        else:
            picked.extend(rest_pool)
        random.shuffle(picked)
        items = picked
    else:
        pool_cids = random.sample(raw_cids, scan_cap) if len(raw_cids) > scan_cap else list(raw_cids)
        random.shuffle(pool_cids)
        items = []
        for cid in pool_cids:
            it = _extract_word_item(col, cid, entry_kind=eff_ek)
            if it is not None:
                items.append(it)
                if len(items) >= sample_n:
                    break

    if not items:
        return []

    bank = _collect_distractor_bank(col, cfg=cfg)
    qtype_cycle = ("en_to_cn", "blind_choice", "cn_to_en", "blind_dict")
    for idx, it in enumerate(items):
        if style == "mixed":
            # For long sentences in mixed mode, favor recognition & listening choice over tedious full-sentence typing
            if it.get("entry_kind") == "sentence" and len(str(it.get("word", ""))) > 32:
                it["qtype"] = ("en_to_cn", "blind_choice")[idx % 2]
            else:
                it["qtype"] = qtype_cycle[idx % 4]
        else:
            it["qtype"] = style

    choice_indices = [i for i, it in enumerate(items) if it["qtype"] in CHOICE_QTYPES]
    trap_indices: set[int] = set()
    if choice_indices and trap_prob > 0.0:
        if trap_prob >= 1.0:
            trap_indices = set(choice_indices)
        else:
            max_traps = max(1, len(choice_indices) // 10)
            for ci in choice_indices:
                if len(trap_indices) >= max_traps:
                    break
                if random.random() < trap_prob:
                    trap_indices.add(ci)

    for idx, it in enumerate(items):
        is_trap = idx in trap_indices
        opts, ans_idx = _make_options(it["word"], it["meaning"], bank, is_trap=is_trap)
        it["is_trap"] = is_trap
        it["options"] = opts
        it["answer_idx"] = ans_idx
        it["tier_key"] = mode
    return items


def build_vocab_screening_items(
    col: Any,
    total_count: int = 35,
    cfg: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Build 5-tier stratified vocabulary screening items combining curated anchors and live decks."""
    per_tier = max(4, min(10, int(total_count) // 5))
    sl = i18n.get_study_lang()
    non_cjk = i18n.ui_lang_to_base_lang(sl) not in ("zh", "ja")
    bank = _collect_distractor_bank(col, cfg=cfg, non_cjk_only=non_cjk)
    roles = deck_registry.resolve_roles(col, cfg) if col is not None else {}
    tier_role_names = {
        "tier3": str(roles.get("core_name") or ""),
        "tier4": str(roles.get("adv_name") or ""),
    }
    items: list[dict[str, Any]] = []

    for t_idx, tier in enumerate(VOCAB_TIERS):
        tier_items: list[dict[str, Any]] = []
        used_words: set[str] = set()
        deck_name = tier_role_names.get(tier["key"]) or tier.get("deck")
        if col is not None and deck_name:
            try:
                if col.decks.by_name(deck_name) is not None:
                    esc = languages.escape_anki_search_val(deck_name)
                    cids = list(col.find_cards(f'deck:"{esc}"'))
                    if cids:
                        pick_n = min(len(cids), per_tier * 3)
                        for cid in random.sample(cids, pick_n):
                            it = _extract_word_item(col, cid)
                            if (
                                it
                                and it["word"].lower() not in used_words
                                and " " not in it["word"]
                                and (not non_cjk or not _HANZI_CHECK_RE.search(str(it.get("meaning") or "")))
                            ):
                                used_words.add(it["word"].lower())
                                it["qtype"] = "choice"
                                it["tier_key"] = tier["key"]
                                it["tier_name"] = get_tier_label(tier["key"])
                                it["tier_idx"] = t_idx
                                tier_items.append(it)
                                if len(tier_items) >= per_tier:
                                    break
            except Exception:
                pass

        if len(tier_items) < per_tier:
            fallback_pool = list(tier["pool"])
            random.shuffle(fallback_pool)
            for w, ph, zh_m in fallback_pool:
                if w.lower() in used_words:
                    continue
                used_words.add(w.lower())
                tier_items.append(
                    {
                        "cid": 0,
                        "nid": 0,
                        "word": w,
                        "phonetic": ph,
                        "meaning": _resolve_tier_word_gloss(w, zh_m, study_lang=sl),
                        "audio_file": "",
                        "ivl": 0,
                        "qtype": "choice",
                        "tier_key": tier["key"],
                        "tier_name": get_tier_label(tier["key"]),
                        "tier_idx": t_idx,
                    }
                )
                if len(tier_items) >= per_tier:
                    break

        for it in tier_items:
            opts, ans_idx = _make_options(it["word"], it["meaning"], bank)
            it["options"] = opts
            it["answer_idx"] = ans_idx
        items.extend(tier_items)

    # Interleave lightly by tier difficulty while still progressively stepping up
    return items


def estimate_vocab_from_results(results: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute blind-guess-adjusted stratified vocabulary size (0 -> 9,000) & per-tier mastery."""
    buckets: dict[str, dict[str, int]] = {
        t["key"]: {"correct": 0, "wrong": 0, "skipped": 0, "total": 0}
        for t in VOCAB_TIERS
    }
    for r in results:
        tk = str(r.get("tier_key", ""))
        if tk not in buckets:
            continue
        b = buckets[tk]
        b["total"] += 1
        outcome = str(r.get("outcome", "skipped"))
        if outcome == "correct":
            b["correct"] += 1
        elif outcome == "wrong":
            b["wrong"] += 1
        else:
            b["skipped"] += 1

    est_raw = 0.0
    breakdown: list[dict[str, Any]] = []
    for t in VOCAB_TIERS:
        tk = t["key"]
        b = buckets[tk]
        tot = b["total"]
        if tot > 0:
            # 4-choice blind guess correction: penalize wrong answers by 1/3; skips pay 0 penalty
            eff = max(0.0, min(1.0, (b["correct"] - (b["wrong"] / 3.0)) / tot))
        else:
            eff = 0.0
        est_raw += float(t["weight"]) * eff
        breakdown.append(
            {
                "key": tk,
                "name": t["name"],
                "band": t["band"],
                "correct": b["correct"],
                "wrong": b["wrong"],
                "skipped": b["skipped"],
                "total": tot,
                "pct": round(100 * eff),
            }
        )

    estimated_vocab = int(round(est_raw / 50.0) * 50)
    cet4_score = max(0, min(100, round(100 * estimated_vocab / 4500.0)))
    return {
        "estimated_vocab": estimated_vocab,
        "cet4_score": cet4_score,
        "breakdown": breakdown,
    }


def _play_audio_item(col: Any, item: dict[str, Any]) -> None:
    af = os.path.basename(str(item.get("audio_file") or "").strip())
    full_path = ""
    if af and col is not None:
        try:
            media_dir = col.media.dir()
            if media_dir:
                full_path = os.path.join(media_dir, af)
        except Exception:
            full_path = ""
    w_txt = str(item.get("word") or "").strip()
    lang = str(item.get("lang") or "en")
    try:
        from aqt import mw as _mw_ref
    except Exception:
        _mw_ref = None
    tts_player.play_local_or_tts(_mw_ref, file_path=full_path, fallback_text=w_txt, lang=lang)


class _QuizKeyFilter(QObject):
    """Route 1-4 / 0 / R shortcuts during choice quiz without breaking dictation typing."""

    def __init__(self, handler_fn: Callable[[Any], bool], parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._handler = handler_fn

    def eventFilter(self, obj: Any, event: Any) -> bool:
        if event is not None and event.type() == QEvent.Type.KeyPress:
            if self._handler(event):
                return True
        return super().eventFilter(obj, event)


def build_self_test_dialog(
    col: Any,
    parent: Any = None,
    initial_mode: str | None = None,
    exam_mode: bool = False,
    mistake_tag: str = "拼写易错",
    on_changed_cb: Callable[[], None] | None = None,
    cfg: dict[str, Any] | None = None,
) -> QDialog:
    """Build unified 3-page Self-Test & Exam dialog."""
    nudge = compute_checkup_nudge(col, mistake_tag=mistake_tag, cfg=cfg)
    if initial_mode not in MODE_LABELS:
        initial_mode = nudge.get("recommended_mode", "studied")
        if initial_mode not in MODE_LABELS:
            initial_mode = "studied"

    dlg = QDialog(parent)
    dlg.setWindowTitle(i18n.tr("quiz_exam_title") if exam_mode else i18n.tr("quiz_title"))
    dlg.setMinimumSize(580, 540)
    dlg.resize(630, 600)
    if i18n.is_rtl():
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app_theme.apply_dialog_theme(dlg)

    root = QVBoxLayout(dlg)
    root.setContentsMargins(18, 16, 18, 15)
    root.setSpacing(12)

    stack = QStackedWidget(dlg)
    root.addWidget(stack, 1)

    # ==========================================================
    # PAGE 0: Setup & Historical Comparison Hub
    # ==========================================================
    p0 = QWidget(stack)
    p0_lay = QVBoxLayout(p0)
    p0_lay.setContentsMargins(0, 0, 0, 0)
    p0_lay.setSpacing(10)

    head_lbl = QLabel(i18n.tr("quiz_exam_title") if exam_mode else i18n.tr("quiz_practice_btn"), p0)
    head_lbl.setObjectName("sqDlgTitle")
    has_nudge = bool(nudge.get("should_nudge") and nudge.get("reason"))
    nudge_lbl = QLabel(i18n.tr("st_p0_advice", r=nudge["reason"]) if has_nudge else "", p0)
    nudge_lbl.setObjectName("sqDlgSub")
    nudge_lbl.setWordWrap(True)
    nudge_lbl.setVisible(has_nudge)
    p0_lay.addWidget(head_lbl)
    p0_lay.addWidget(nudge_lbl)

    # Mode selector 2x2 grid
    mode_card = QFrame(p0)
    mode_card.setObjectName("sqCard")
    mc_lay = QVBoxLayout(mode_card)
    mc_lay.setContentsMargins(14, 11, 14, 11)
    mc_lay.setSpacing(8)

    kind_row = QHBoxLayout()
    kind_row.setSpacing(7)
    mc_title = QLabel(i18n.tr("st_lbl_mode"), mode_card)
    mc_title.setObjectName("sqSecTitle")
    practice_kind_btn = QPushButton(app_theme.qt_text(i18n.tr("quiz_practice_btn")), mode_card)
    practice_kind_btn.setObjectName("sqDayToggle")
    practice_kind_btn.setCheckable(True)
    exam_kind_btn = QPushButton(app_theme.qt_text(i18n.tr("quiz_exam_title")), mode_card)
    exam_kind_btn.setObjectName("sqDayToggle")
    exam_kind_btn.setCheckable(True)
    kind_row.addWidget(mc_title)
    kind_row.addWidget(practice_kind_btn, 1)
    kind_row.addWidget(exam_kind_btn, 1)
    mc_lay.addLayout(kind_row)

    studied_cnt = int(nudge.get("studied_words", 0))
    mistake_cnt = int(nudge.get("mistake_count", 0))
    mode_descs = {
        "studied": i18n.tr("st_opt_studied", n=studied_cnt),
        "mistakes": i18n.tr("st_opt_mistakes", n=mistake_cnt),
        "overall": i18n.tr("st_opt_overall"),
        "vocab": i18n.tr("st_opt_vocab"),
    }
    mode_btns: dict[str, QPushButton] = {}
    mode_grid = QGridLayout()
    mode_grid.setSpacing(7)
    for idx, mk in enumerate(("studied", "mistakes", "overall", "vocab")):
        b = QPushButton(app_theme.qt_text(mode_descs[mk]), mode_card)
        b.setObjectName("sqDayToggle")
        b.setCheckable(True)
        mode_btns[mk] = b
        mode_grid.addWidget(b, idx // 2, idx % 2)
    mc_lay.addLayout(mode_grid)

    def _refresh_mode_counts() -> None:
        if col is None:
            return
        try:
            s_cnt = _count_studied_word_cards(col, cfg)
            clean_m_tag = (mistake_tag or "拼写易错").strip()
            m_cnt = len(col.find_cards(languages.format_tag_search(clean_m_tag))) if clean_m_tag else 0
            mode_btns["studied"].setText(i18n.tr("st_opt_studied", n=s_cnt))
            mode_btns["mistakes"].setText(i18n.tr("st_opt_mistakes", n=m_cnt))
        except Exception:
            pass

    # Options grid (2x2): Row 0 = Count | Content Type; Row 1 = Question Style | Deck
    opt_grid = QGridLayout()
    opt_grid.setHorizontalSpacing(12)
    opt_grid.setVerticalSpacing(8)
    opt_grid.addWidget(QLabel(i18n.tr("st_lbl_cnt"), mode_card), 0, 0)
    cnt_combo = app_theme.tune_combo(QComboBox(mode_card), min_chars=8)
    opt_grid.addWidget(cnt_combo, 0, 1)

    entry_kind_lbl = QLabel(i18n.tr("st_lbl_entry_kind"), mode_card)
    opt_grid.addWidget(entry_kind_lbl, 0, 2)
    entry_kind_combo = app_theme.tune_combo(QComboBox(mode_card), min_chars=8)
    for ek_val, ek_key in (
        ("all", "st_ek_all"),
        ("word", "st_ek_word"),
        ("phrase", "st_ek_phrase"),
        ("sentence", "st_ek_sentence"),
    ):
        entry_kind_combo.addItem(i18n.tr(ek_key), ek_val)
    opt_grid.addWidget(entry_kind_combo, 0, 3)

    style_lbl = QLabel(i18n.tr("st_lbl_style"), mode_card)
    opt_grid.addWidget(style_lbl, 1, 0)
    style_combo = app_theme.tune_combo(QComboBox(mode_card), min_chars=8)
    for sk in ("mixed", "en_to_cn", "blind_choice", "cn_to_en", "blind_dict"):
        style_combo.addItem(get_style_label(sk), sk)
    opt_grid.addWidget(style_combo, 1, 1)

    deck_lbl = QLabel(i18n.tr("st_lbl_deck"), mode_card)
    opt_grid.addWidget(deck_lbl, 1, 2)
    deck_combo = app_theme.tune_combo(QComboBox(mode_card), min_chars=8)
    goal_name, _ = deck_registry.get_goal_meta(cfg)
    deck_combo.addItem(
        i18n.tr("st_all_lang_sum", goal=goal_name) if goal_name else i18n.tr("st_all_decks_sum"),
        "",
    )
    if col is not None:
        roles_st = deck_registry.resolve_roles(col, cfg)
        lang_by_name = {str(d["name"]): str(d.get("lang") or "en") for d in (roles_st.get("all_decks") or [])}
        multi_lang = len(set(lang_by_name.values())) > 1
        for dn in _all_quiz_deck_names(col, cfg, include_phrases=True):
            clean_n = deck_registry.short_deck_label(dn)
            dl = lang_by_name.get(dn, "en")
            disp = f"[{languages.get_lang_meta(dl)['short']}] {clean_n}" if (multi_lang or dl != "en") else clean_n
            deck_combo.addItem(disp, dn)
    opt_grid.addWidget(deck_combo, 1, 3)
    opt_grid.setColumnStretch(1, 1)
    opt_grid.setColumnStretch(3, 1)
    mc_lay.addLayout(opt_grid)
    p0_lay.addWidget(mode_card)

    # Historical comparison card
    hist_card = QFrame(p0)
    hist_card.setObjectName("sqCard")
    hc_lay = QVBoxLayout(hist_card)
    hc_lay.setContentsMargins(14, 11, 14, 11)
    hc_lay.setSpacing(6)
    hc_head = QHBoxLayout()
    hc_title = QLabel(i18n.tr("st_hist_title"), hist_card)
    hc_title.setObjectName("sqSecTitle")
    hc_summary_lbl = QLabel("", hist_card)
    hc_summary_lbl.setObjectName("sqDlgSub")
    hc_head.addWidget(hc_title)
    hc_summary_lbl.setAlignment(Qt.AlignmentFlag.AlignTrailing | Qt.AlignmentFlag.AlignVCenter)
    hc_head.addWidget(hc_summary_lbl, 1)
    hc_lay.addLayout(hc_head)

    hist_list = QListWidget(hist_card)
    hist_list.setMinimumHeight(94)
    hc_lay.addWidget(hist_list,1)
    hc_summary_lbl.setWordWrap(True)
    hc_title.setWordWrap(True)
    p0_lay.addWidget(hist_card, 1)

    p0_btns = QHBoxLayout()
    close0_btn = QPushButton(app_theme.qt_text(i18n.tr("st_btn_later")), p0)
    close0_btn.setObjectName("sqGhostBtn")
    start_btn = QPushButton(app_theme.qt_text(i18n.tr("quiz_start")), p0)
    start_btn.setObjectName("sqPrimaryBtn")
    p0_btns.addWidget(close0_btn)
    p0_btns.addStretch(1)
    p0_btns.addWidget(start_btn)
    p0_lay.addLayout(p0_btns)

    stack.addWidget(p0)

    # ==========================================================
    # PAGE 1: Live Quiz Runner
    # ==========================================================
    p1 = QWidget(stack)
    p1.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    p1_lay = QVBoxLayout(p1)
    p1_lay.setContentsMargins(0, 0, 0, 0)
    p1_lay.setSpacing(10)

    q_top = QHBoxLayout()
    q_prog_lbl = QLabel(i18n.tr("st_q_progress", i=1, n=20), p1)
    q_prog_lbl.setObjectName("sqDlgTitle")
    q_badge_lbl = QLabel(get_mode_label("studied"), p1)
    q_badge_lbl.setObjectName("sqPillBadge")
    finish_early_btn = QPushButton(app_theme.qt_text(i18n.tr("st_btn_submit_early")), p1)
    finish_early_btn.setObjectName("sqGhostBtn")
    finish_early_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    q_top.addWidget(q_prog_lbl)
    q_top.addWidget(q_badge_lbl)
    q_top.addStretch(1)
    q_top.addWidget(finish_early_btn)
    p1_lay.addLayout(q_top)

    q_pbar = QProgressBar(p1)
    q_pbar.setTextVisible(False)
    p1_lay.addWidget(q_pbar)

    nav_row = QHBoxLayout()
    nav_row.setSpacing(8)
    prev_q_btn = QPushButton(app_theme.qt_text(i18n.tr("st_btn_prev")), p1)
    prev_q_btn.setObjectName("sqGhostBtn")
    prev_q_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    jump_combo = app_theme.tune_combo(QComboBox(p1), min_chars=8)
    jump_combo.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    jump_combo.setMinimumWidth(140)
    nav_stat_lbl = QLabel("", p1)
    nav_stat_lbl.setObjectName("sqDlgSub")
    nav_row.addWidget(prev_q_btn)
    nav_row.addWidget(jump_combo)
    nav_row.addWidget(nav_stat_lbl, 1)
    p1_lay.addLayout(nav_row)

    prompt_card = QFrame(p1)
    prompt_card.setObjectName("sqCard")
    pc_lay = QVBoxLayout(prompt_card)
    pc_lay.setContentsMargins(16, 16, 16, 14)
    pc_lay.setSpacing(6)

    q_word_lbl = QLabel("", prompt_card)
    q_word_lbl.setStyleSheet("font-size: 26px; font-weight: 700;")
    q_word_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    q_phon_row = QHBoxLayout()
    q_phon_lbl = QLabel("", prompt_card)
    q_phon_lbl.setObjectName("sqDlgSub")
    q_play_btn = QPushButton(app_theme.qt_text(i18n.tr("st_btn_replay")), prompt_card)
    q_play_btn.setObjectName("sqSoftBtn")
    q_play_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    q_phon_row.addStretch(1)
    q_phon_row.addWidget(q_phon_lbl)
    q_phon_row.addWidget(q_play_btn)
    q_phon_row.addStretch(1)
    pc_lay.addWidget(q_word_lbl)
    pc_lay.addLayout(q_phon_row)
    p1_lay.addWidget(prompt_card)

    # Choice container
    choice_box = QWidget(p1)
    cb_lay = QVBoxLayout(choice_box)
    cb_lay.setContentsMargins(0, 0, 0, 0)
    cb_lay.setSpacing(7)
    opt_btns: list[QPushButton] = []
    for i in range(4):
        ob = QPushButton("", choice_box)
        ob.setObjectName("sqOptBtn")
        ob.setMinimumHeight(40)
        opt_btns.append(ob)
        cb_lay.addWidget(ob)
    choice_fb_lbl = QLabel("", choice_box)
    choice_fb_lbl.setWordWrap(True)
    choice_fb_lbl.setVisible(False)
    cb_lay.addWidget(choice_fb_lbl)
    skip_row = QHBoxLayout()
    skip_choice_btn = QPushButton(app_theme.qt_text(i18n.tr("st_btn_skip_mc")), choice_box)
    skip_choice_btn.setObjectName("sqGhostBtn")
    choice_next_btn = QPushButton(app_theme.qt_text(i18n.tr("st_btn_next")), choice_box)
    choice_next_btn.setObjectName("sqPrimaryBtn")
    choice_next_btn.setVisible(False)
    skip_row.addWidget(skip_choice_btn)
    skip_row.addStretch(1)
    skip_row.addWidget(choice_next_btn)
    cb_lay.addLayout(skip_row)
    p1_lay.addWidget(choice_box)

    # Dictation container
    dict_box = QFrame(p1)
    dict_box.setObjectName("sqCard")
    db_lay = QVBoxLayout(dict_box)
    db_lay.setContentsMargins(14, 14, 14, 14)
    db_lay.setSpacing(8)
    dict_hint_lbl = QLabel(i18n.tr("st_spell_prompt"), dict_box)
    dict_hint_lbl.setObjectName("sqDlgSub")
    dict_hint_lbl.setWordWrap(True)
    dict_input = QLineEdit(dict_box)
    dict_input.setPlaceholderText(i18n.tr("st_spell_ph"))
    dict_input.setStyleSheet("font-size: 16px; padding: 8px 12px;")
    dict_input.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
    dict_char_row_w = QWidget(dict_box)
    dict_char_lay = QHBoxLayout(dict_char_row_w)
    dict_char_lay.setContentsMargins(0, 0, 0, 0)
    dict_char_lay.setSpacing(5)
    dict_char_row_w.setVisible(False)
    dict_fb_lbl = QLabel("", dict_box)
    dict_fb_lbl.setWordWrap(True)
    dict_btn_row = QHBoxLayout()
    dict_skip_btn = QPushButton(app_theme.qt_text(i18n.tr("st_btn_skip")), dict_box)
    dict_skip_btn.setObjectName("sqGhostBtn")
    dict_submit_btn = QPushButton(app_theme.qt_text(i18n.tr("st_btn_submit")), dict_box)
    dict_submit_btn.setObjectName("sqPrimaryBtn")
    dict_btn_row.addWidget(dict_skip_btn)
    dict_btn_row.addStretch(1)
    dict_btn_row.addWidget(dict_submit_btn)
    db_lay.addWidget(dict_hint_lbl)
    db_lay.addWidget(dict_input)
    db_lay.addWidget(dict_char_row_w)
    db_lay.addWidget(dict_fb_lbl)
    db_lay.addLayout(dict_btn_row)
    p1_lay.addWidget(dict_box)
    p1_lay.addStretch(1)

    stack.addWidget(p1)

    # ==========================================================
    # PAGE 2: Score Report, Comparison & Adaptive Actions
    # ==========================================================
    p2 = QWidget(stack)
    p2_lay = QVBoxLayout(p2)
    p2_lay.setContentsMargins(0, 0, 0, 0)
    p2_lay.setSpacing(9)

    r_head = QHBoxLayout()
    r_title_lbl = QLabel(i18n.tr("st_rep_done"), p2)
    r_title_lbl.setObjectName("sqDlgTitle")
    r_best_badge = QLabel("", p2)
    r_best_badge.setObjectName("sqPillBadge")
    r_head.addWidget(r_title_lbl)
    r_head.addStretch(1)
    r_head.addWidget(r_best_badge)
    p2_lay.addLayout(r_head)

    kpi_row = QHBoxLayout()
    kpi_row.setSpacing(8)
    kpi_vals: list[QLabel] = []
    kpi_lbls: list[QLabel] = []
    for _ in range(3):
        tile = QFrame(p2)
        tile.setObjectName("sqStatTile")
        tl = QVBoxLayout(tile)
        tl.setContentsMargins(10, 9, 10, 9)
        tl.setSpacing(2)
        vl = QLabel("—", tile)
        vl.setObjectName("sqStatVal")
        kl = QLabel("", tile)
        kl.setObjectName("sqStatLbl")
        tl.addWidget(vl)
        tl.addWidget(kl)
        kpi_row.addWidget(tile, 1)
        kpi_vals.append(vl)
        kpi_lbls.append(kl)
    p2_lay.addLayout(kpi_row)

    # Advice box
    advice_card = QFrame(p2)
    advice_card.setObjectName("sqCard")
    ac_lay = QVBoxLayout(advice_card)
    ac_lay.setContentsMargins(12, 9, 12, 9)
    advice_lbl = QLabel("", advice_card)
    advice_lbl.setWordWrap(True)
    ac_lay.addWidget(advice_lbl)
    p2_lay.addWidget(advice_card)

    # Tier breakdown (vocab screening only)
    tier_card = QFrame(p2)
    tier_card.setObjectName("sqCard")
    tc_lay = QVBoxLayout(tier_card)
    tc_lay.setContentsMargins(12, 9, 12, 9)
    tc_lay.setSpacing(5)
    tier_title = QLabel(i18n.tr("st_rep_tier_hdr"), tier_card)
    tier_title.setObjectName("sqSecTitle")
    tc_lay.addWidget(tier_title)
    tier_bars: list[tuple[QLabel, QLabel, QProgressBar]] = []
    for t in VOCAB_TIERS:
        row_h = QHBoxLayout()
        row_h.setSpacing(8)
        nm = QLabel(f"{get_tier_label(t['key'])} ({t['band']})", tier_card)
        nm.setMinimumWidth(115)
        pb = QProgressBar(tier_card)
        pb.setRange(0, 100)
        pb.setTextVisible(False)
        pc = QLabel("0%", tier_card)
        pc.setMinimumWidth(52)
        pc.setAlignment(Qt.AlignmentFlag.AlignTrailing | Qt.AlignmentFlag.AlignVCenter)
        pc.setObjectName("sqDlgSub")
        row_h.addWidget(nm)
        row_h.addWidget(pb, 1)
        row_h.addWidget(pc)
        tc_lay.addLayout(row_h)
        tier_bars.append((nm, pc, pb))
    p2_lay.addWidget(tier_card)

    # Missed words list
    miss_title = QLabel(i18n.tr("st_rep_wrong_hdr"), p2)
    miss_title.setObjectName("sqSecTitle")
    p2_lay.addWidget(miss_title)
    miss_list = QListWidget(p2)
    miss_list.setMaximumHeight(120)
    p2_lay.addWidget(miss_list, 1)

    # Default-checked post-quiz actions (applied automatically on close unless unchecked)
    act_wrap = QVBoxLayout()
    act_wrap.setSpacing(6)
    auto_tag_cb = app_theme.make_wrap_checkbox(i18n.tr("st_chk_tag_err", n=0), p2, checked=True)
    auto_tag_cb.setToolTip(i18n.tr("st_note_quiz_opt"))
    auto_due_cb = app_theme.make_wrap_checkbox(i18n.tr("st_chk_tom_rev", n=0), p2, checked=True)
    auto_due_cb.setToolTip(i18n.tr("st_note_quiz_opt"))
    act_wrap.addWidget(auto_tag_cb)
    act_wrap.addWidget(auto_due_cb)
    act_row = QHBoxLayout()
    act_row.setSpacing(8)
    clear_pass_btn = QPushButton(app_theme.qt_text(i18n.tr("st_chk_grad", n=0)), p2)
    clear_pass_btn.setObjectName("sqSoftBtn")
    add_vocab_btn = QPushButton(app_theme.qt_text(i18n.tr("st_chk_save_new", deck="", n=0)), p2)
    add_vocab_btn.setObjectName("sqSoftBtn")
    act_row.addWidget(clear_pass_btn)
    act_row.addWidget(add_vocab_btn)
    act_row.addStretch(1)
    act_wrap.addLayout(act_row)
    p2_lay.addLayout(act_wrap)

    p2_foot = QHBoxLayout()
    again_btn = QPushButton(app_theme.qt_text(i18n.tr("st_btn_back_center")), p2)
    again_btn.setObjectName("sqGhostBtn")
    done_btn = QPushButton(app_theme.qt_text(i18n.tr("st_btn_done_close")), p2)
    done_btn.setObjectName("sqPrimaryBtn")
    p2_foot.addWidget(again_btn)
    p2_foot.addStretch(1)
    p2_foot.addWidget(done_btn)
    p2_lay.addLayout(p2_foot)

    stack.addWidget(p2)

    # ==========================================================
    # Interactive State & Controllers
    # ==========================================================
    state: dict[str, Any] = {
        "mode": initial_mode,
        "is_exam": bool(exam_mode),
        "items": [],
        "planned_total": 0,
        "idx": 0,
        "max_reached": 0,
        "locked": False,
        "enter_ready": False,
        "q_shown_ts": 0.0,
        "spam_blocks": 0,
        "answers": {},
        "last_record": None,
        "missed_items": [],
        "passed_items": [],
        "pending_proficiency": None,
        "report_actions_applied": False,
    }

    for btn_w in dlg.findChildren(QPushButton):
        btn_w.setAutoDefault(False)
        btn_w.setDefault(False)

    def _apply_kind_ui(is_exam: bool) -> None:
        state["is_exam"] = bool(is_exam)
        practice_kind_btn.blockSignals(True)
        exam_kind_btn.blockSignals(True)
        practice_kind_btn.setChecked(not is_exam)
        exam_kind_btn.setChecked(bool(is_exam))
        practice_kind_btn.blockSignals(False)
        exam_kind_btn.blockSignals(False)
        dlg.setWindowTitle(i18n.tr("quiz_exam_title") if is_exam else i18n.tr("quiz_practice_btn"))
        head_lbl.setText(i18n.tr("quiz_exam_title") if is_exam else i18n.tr("quiz_practice_btn"))
        start_btn.setText(i18n.tr("quiz_start_exam") if is_exam else i18n.tr("quiz_start"))
        finish_early_btn.setText(i18n.tr("st_btn_submit_exam") if is_exam else i18n.tr("st_btn_submit_early"))

    qconnect(practice_kind_btn.clicked, lambda: _apply_kind_ui(False))
    qconnect(exam_kind_btn.clicked, lambda: _apply_kind_ui(True))
    _apply_kind_ui(bool(exam_mode))

    def _refresh_history_panel() -> None:
        hist = load_quiz_history()
        hist_list.clear()
        if not hist:
            hc_summary_lbl.setText(i18n.tr("st_hist_empty_badge"))
            empty_it = QListWidgetItem(i18n.tr("st_hist_empty_body"))
            hist_list.addItem(empty_it)
            return

        scores = [int(r.get("score", 0)) for r in hist if r.get("mode") != "vocab"]
        vocabs = [int(r.get("estimated_vocab", 0)) for r in hist if r.get("mode") == "vocab"]
        sum_parts = [i18n.tr("st_hist_sum_n", n=len(hist))]
        if scores:
            sum_parts.append(i18n.tr("st_hist_sum_best", s=max(scores)))
        if vocabs:
            sum_parts.append(i18n.tr("st_hist_vocab_sum", v=f"{vocabs[-1]:,}"))
        hc_summary_lbl.setText(" · ".join(sum_parts))

        recent = list(reversed(hist[-6:]))
        for r in recent:
            rmode = str(r.get("mode", "studied"))
            mlabel = get_mode_label(rmode)
            if r.get("is_exam"):
                mlabel = f"{i18n.tr('st_hist_tag_exam')}{mlabel}"
            comp = compare_with_history(r, hist)
            if rmode == "vocab":
                main_v = i18n.tr("st_hist_vocab_val", v=f"{int(r.get('estimated_vocab', 0)):,}")
                vd = comp.get("vocab_delta")
                d_txt = (
                    i18n.tr("st_hist_delta", d=f"{'+' if vd >= 0 else ''}{vd}")
                    if isinstance(vd, int)
                    else i18n.tr("st_hist_base")
                )
            else:
                sc = int(r.get("score", 0))
                gr, _ = compute_grade(sc)
                main_v = i18n.tr("st_hist_score_val", s=sc, g=gr)
                sd = comp.get("score_delta")
                d_txt = (
                    f" ({'+' if sd >= 0 else ''}{sd})"
                    if isinstance(sd, int)
                    else i18n.tr("st_hist_first")
                )
            row_txt = f"{r.get('date', '')}  ·  {mlabel}  ·  {main_v}{d_txt}"
            hist_list.addItem(QListWidgetItem(row_txt))

    def _select_mode(mk: str, preserve_style: bool = True) -> None:
        state["mode"] = mk
        for k, b in mode_btns.items():
            b.blockSignals(True)
            b.setChecked(k == mk)
            b.blockSignals(False)

        cnt_combo.clear()
        if mk == "vocab":
            for n in (30, 40, 50):
                cnt_combo.addItem(i18n.tr("st_cnt_opt", n=n), n)
            cnt_combo.setCurrentIndex(0)
        elif mk == "mistakes":
            for n, lbl in (
                (15, i18n.tr("st_cnt_opt", n=15)),
                (20, i18n.tr("st_cnt_opt", n=20)),
                (30, i18n.tr("st_cnt_opt", n=30)),
                (999, i18n.tr("st_cnt_all_err")),
            ):
                cnt_combo.addItem(lbl, n)
            cnt_combo.setCurrentIndex(1)
        else:
            for n in (15, 20, 30, 50):
                cnt_combo.addItem(i18n.tr("st_cnt_opt", n=n), n)
            cnt_combo.setCurrentIndex(1)

        is_vocab = mk == "vocab"
        is_overall = mk == "overall"
        allowed = allowed_styles_for_mode(mk)
        prev_style = str(style_combo.currentData() or "")
        style_combo.blockSignals(True)
        style_combo.clear()
        for sk in allowed:
            style_combo.addItem(get_style_label(sk), sk)
        if preserve_style and prev_style in allowed:
            style_combo.setCurrentIndex(allowed.index(prev_style))
        style_combo.setEnabled(len(allowed) > 1)
        style_combo.blockSignals(False)

        entry_kind_lbl.setVisible(not is_vocab)
        entry_kind_combo.setVisible(not is_vocab)
        style_lbl.setVisible(not is_vocab)
        style_combo.setVisible(not is_vocab)
        opt_grid.removeWidget(style_combo)
        opt_grid.addWidget(style_combo,1,1,1,1 if is_overall else 3)
        deck_lbl.setVisible(is_overall)
        deck_combo.setVisible(is_overall)

    for mk, btn in mode_btns.items():
        qconnect(btn.clicked, lambda _c=False, m=mk: _select_mode(m))

    _select_mode(initial_mode, preserve_style=False)
    _refresh_history_panel()

    def _repolish_option_buttons() -> None:
        for ob in opt_btns:
            st = ob.style()
            if st is not None:
                st.unpolish(ob)
                st.polish(ob)
            ob.update()

    def _refresh_nav_bar() -> None:
        items = state["items"]
        idx = int(state["idx"])
        total_n = len(items)
        max_r = min(total_n - 1, max(int(state.get("max_reached", 0)), idx)) if total_n else 0
        answers = state["answers"]
        is_exam = bool(state.get("is_exam"))

        prev_q_btn.setEnabled(idx > 0)
        jump_combo.blockSignals(True)
        jump_combo.clear()
        for k in range(max_r + 1):
            ans = answers.get(k)
            if k == idx:
                tag = i18n.tr("st_nav_cur")
            elif ans is not None:
                if is_exam:
                    tag = i18n.tr("st_nav_skip") if ans.get("skipped") else i18n.tr("st_nav_ans")
                else:
                    out = ans.get("outcome")
                    tag = "✓" if out in ("correct", "trap_caught") else ("⊘" if out == "skipped" else "✗")
            else:
                tag = i18n.tr("st_nav_unans")
            jump_combo.addItem(i18n.tr("st_nav_tip", i=k + 1, st=tag), k)
        jump_combo.setCurrentIndex(idx)
        jump_combo.blockSignals(False)
        nav_stat_lbl.setText(i18n.tr("st_nav_done_cnt", a=len(answers), t=total_n) if is_exam else "")
        nav_stat_lbl.setVisible(is_exam)

    def _show_current_question(auto_play: bool = True) -> None:
        items = state["items"]
        idx = int(state["idx"])
        if idx >= len(items):
            _finish_quiz()
            return

        state["max_reached"] = max(int(state.get("max_reached", 0)), idx)
        state["q_shown_ts"] = time.monotonic()
        it = items[idx]
        total_n = len(items)
        is_exam = bool(state.get("is_exam"))
        saved = state["answers"].get(idx)
        qtype = str(it.get("qtype", "en_to_cn"))
        is_typing = qtype in TYPING_QTYPES
        is_last = idx + 1 >= total_n

        q_prog_lbl.setText(i18n.tr("st_q_progress", i=idx + 1, n=total_n))
        mode_tag = (
            get_tier_label(str(it.get("tier_key", "")))
            if state["mode"] == "vocab" and it.get("tier_key")
            else get_mode_label(str(state["mode"]))
        )
        q_badge_lbl.setText(f"{i18n.tr('quiz_exam_title')} · {mode_tag}" if is_exam else mode_tag)
        q_pbar.setRange(0, max(1, total_n))
        q_pbar.setValue(idx + 1)

        choice_box.setVisible(not is_typing)
        dict_box.setVisible(is_typing)

        ph = f"/{it['phonetic']}/" if it.get("phonetic") else ""
        has_audio = bool(it.get("audio_file")) or bool(it.get("word"))
        show_audio_btn = has_audio and (qtype != "cn_to_en" or (not is_exam and saved is not None))
        q_play_btn.setVisible(show_audio_btn)

        # Update special-character quick-insert bar for es/fr/de/ru typing
        while dict_char_lay.count():
            child_item = dict_char_lay.takeAt(0)
            if child_item.widget() is not None:
                child_item.widget().deleteLater()
        it_lang = str(it.get("lang") or "en")
        target_dir = Qt.LayoutDirection.RightToLeft if it_lang == "ar" else Qt.LayoutDirection.LeftToRight
        dict_input.setLayoutDirection(target_dir)
        q_word_lbl.setLayoutDirection(target_dir)
        show_chars_list: list[str] = []
        if is_typing and it_lang in ("es", "fr", "de"):
            sp_chars = languages.get_special_chars(it_lang)
            w_low = str(it.get("word", "")).lower()
            rel = [c for c in sp_chars if c in w_low]
            if rel:
                show_chars_list = rel
        elif is_typing and it_lang == "ru":
            w_low = str(it.get("word", "")).lower()
            for c in w_low:
                if ("а" <= c <= "я" or c == "ё") and c not in show_chars_list:
                    show_chars_list.append(c)
            for c in ("ё", "й", "ь", "ъ"):
                if c not in show_chars_list:
                    show_chars_list.append(c)
            show_chars_list = show_chars_list[:10]
        elif is_typing and it_lang == "ar":
            sp_chars = languages.get_special_chars("ar")
            w_raw = str(it.get("word", ""))
            rel_ar = [c for c in sp_chars if c in w_raw]
            show_chars_list = list(rel_ar if rel_ar else sp_chars[:8])
        if show_chars_list:
            for ch_s in show_chars_list:
                cb_s = QPushButton(ch_s, dict_char_row_w)
                cb_s.setObjectName("sqChipBtn")
                cb_s.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                cb_s.setAutoDefault(False)
                qconnect(cb_s.clicked, lambda _c=False, ch_val=ch_s: (dict_input.insert(ch_val), dict_input.setFocus()))
                dict_char_lay.addWidget(cb_s)
            dict_char_lay.addStretch(1)
            dict_char_row_w.setVisible(True)
        else:
            dict_char_row_w.setVisible(False)

        if is_typing:
            w = it["word"]
            mask = f"{'_ ' * min(len(w), 12)}({i18n.tr('st_letters_hint', n=len(w))})".strip()
            if not is_exam and saved is not None:
                q_word_lbl.setText(w)
                q_phon_lbl.setText(ph)
            else:
                q_word_lbl.setText(mask)
                q_phon_lbl.setText("")
            if qtype == "blind_dict" and has_audio and not (not is_exam and saved is not None):
                dict_hint_lbl.setText(i18n.tr("st_spell_listen_prompt"))
            else:
                dict_hint_lbl.setText(it["meaning"])

            if saved is not None:
                dict_input.setText(saved.get("typed_text", ""))
                if is_exam:
                    dict_input.setReadOnly(False)
                    dict_input.setEnabled(True)
                    dict_submit_btn.setText(i18n.tr("st_btn_finish_enter") if is_last else i18n.tr("st_btn_next"))
                    dict_submit_btn.setEnabled(True)
                    dict_skip_btn.setEnabled(True)
                    dict_fb_lbl.setStyleSheet(f"color: {app_theme.status_color('muted')}; font-weight: 600;")
                    dict_fb_lbl.setText(i18n.tr("st_nav_skip") if saved.get("skipped") else i18n.tr("st_fb_saved"))
                    state["locked"] = False
                    state["enter_ready"] = True
                else:
                    out = saved.get("outcome")
                    dict_input.setReadOnly(True)
                    dict_submit_btn.setText(i18n.tr("st_btn_view_score") if is_last else i18n.tr("st_btn_next"))
                    dict_submit_btn.setEnabled(True)
                    dict_skip_btn.setEnabled(False)
                    if out == "skipped":
                        dict_fb_lbl.setStyleSheet(f"color: {app_theme.status_color('warn')}; font-weight: 600;")
                        dict_fb_lbl.setText(i18n.tr("st_fb_correct_ans", w=f"{w} — {it['meaning']}"))
                    elif out == "correct":
                        dict_fb_lbl.setStyleSheet(f"color: {app_theme.status_color('ok')}; font-weight: 700;")
                        dict_fb_lbl.setText(i18n.tr("st_fb_spell_ok", w=f"{w} — {it['meaning']}"))
                    else:
                        dict_fb_lbl.setStyleSheet(f"color: {app_theme.status_color('err')}; font-weight: 600;")
                        dict_fb_lbl.setText(
                            i18n.tr("st_fb_spell_err", u=saved.get("typed_text", ""), w=f"{w} ({it['meaning']})")
                        )
                    state["locked"] = True
                    state["enter_ready"] = True
            else:
                dict_input.setReadOnly(False)
                dict_input.setEnabled(True)
                dict_input.setText("")
                dict_fb_lbl.setText("")
                dict_submit_btn.setText(i18n.tr("st_btn_save_ans") if is_exam else i18n.tr("st_btn_submit"))
                dict_submit_btn.setEnabled(True)
                dict_skip_btn.setEnabled(True)
                state["locked"] = False
                state["enter_ready"] = False
            dict_input.setFocus()
            def _focus_dict_input() -> None:
                try:
                    if dict_input.isVisible():
                        dict_input.setFocus()
                except RuntimeError:
                    pass
            QTimer.singleShot(20, _focus_dict_input)
        else:
            if qtype == "blind_choice" and not (not is_exam and saved is not None):
                if has_audio:
                    q_word_lbl.setText(i18n.tr("st_listen_mc_cue"))
                    q_phon_lbl.setText("")
                else:
                    q_word_lbl.setText(it["word"])
                    q_phon_lbl.setText(ph)
            else:
                q_word_lbl.setText(it["word"])
                q_phon_lbl.setText(ph)

            ans_idx = int(it["answer_idx"])
            for i, ob in enumerate(opt_btns):
                ob.setText(f"{i + 1}.  {it['options'][i]}")
                if saved is None:
                    ob.setObjectName("sqOptBtn")
                    ob.setEnabled(True)
                elif is_exam:
                    sel_i = int(saved.get("selected_idx", -1))
                    ob.setObjectName("sqOptBtnSel" if i == sel_i else "sqOptBtn")
                    ob.setEnabled(True)
                else:
                    sel_i = int(saved.get("selected_idx", -1))
                    out = saved.get("outcome")
                    ob.setEnabled(False)
                    if it.get("is_trap"):
                        ob.setObjectName("sqOptBtnBad" if (i == sel_i and out == "trap_failed") else "sqOptBtn")
                    else:
                        if i == ans_idx:
                            ob.setObjectName("sqOptBtnOk")
                        elif i == sel_i and out == "wrong":
                            ob.setObjectName("sqOptBtnBad")
                        else:
                            ob.setObjectName("sqOptBtn")
            _repolish_option_buttons()

            if saved is None:
                skip_choice_btn.setEnabled(True)
                choice_fb_lbl.setText("")
                choice_fb_lbl.setVisible(False)
                choice_next_btn.setVisible(False)
                choice_next_btn.setEnabled(False)
                state["locked"] = False
                state["enter_ready"] = False
            elif is_exam:
                skip_choice_btn.setEnabled(True)
                sel_i = int(saved.get("selected_idx", -1))
                choice_fb_lbl.setStyleSheet(f"color: {app_theme.status_color('muted')}; font-weight: 600;")
                choice_fb_lbl.setText(i18n.tr("st_nav_skip") if sel_i < 0 else i18n.tr("st_fb_chosen", k=sel_i + 1))
                choice_fb_lbl.setVisible(True)
                choice_next_btn.setText(i18n.tr("st_btn_finish_enter") if is_last else i18n.tr("st_btn_next"))
                choice_next_btn.setVisible(True)
                choice_next_btn.setEnabled(True)
                state["locked"] = False
                state["enter_ready"] = True
            else:
                skip_choice_btn.setEnabled(False)
                out = saved.get("outcome")
                if out == "trap_caught":
                    choice_fb_lbl.setStyleSheet(f"color: {app_theme.status_color('ok')}; font-weight: 700;")
                    choice_fb_lbl.setText(i18n.tr("st_fb_trap_ok", m=it["meaning"]))
                    choice_fb_lbl.setVisible(True)
                elif out == "trap_failed":
                    choice_fb_lbl.setStyleSheet(f"color: {app_theme.status_color('err')}; font-weight: 700;")
                    choice_fb_lbl.setText(i18n.tr("st_fb_trap_fail", m=it["meaning"]))
                    choice_fb_lbl.setVisible(True)
                elif out == "skipped":
                    choice_fb_lbl.setStyleSheet(f"color: {app_theme.status_color('warn')}; font-weight: 600;")
                    choice_fb_lbl.setText(i18n.tr("st_fb_skip_ans", m=f"{ans_idx + 1}. {it['options'][ans_idx]}"))
                    choice_fb_lbl.setVisible(True)
                else:
                    choice_fb_lbl.setText("")
                    choice_fb_lbl.setVisible(False)
                choice_next_btn.setText(i18n.tr("st_btn_view_score") if is_last else i18n.tr("st_btn_next"))
                choice_next_btn.setVisible(True)
                choice_next_btn.setEnabled(True)
                state["locked"] = True
                state["enter_ready"] = True
            p1.setFocus()
            def _focus_p1() -> None:
                try:
                    if p1.isVisible():
                        p1.setFocus()
                except RuntimeError:
                    pass
            QTimer.singleShot(20, _focus_p1)

        _refresh_nav_bar()
        if auto_play and saved is None and has_audio and qtype != "cn_to_en":
            _play_audio_item(col, it)

    def _go_prev() -> None:
        idx = int(state["idx"])
        if idx > 0:
            state["idx"] = idx - 1
            _show_current_question(auto_play=False)

    def _jump_to(target_idx: int) -> None:
        max_r = min(len(state["items"]) - 1, int(state.get("max_reached", 0)))
        if 0 <= target_idx <= max_r and target_idx != int(state["idx"]):
            state["idx"] = target_idx
            _show_current_question(auto_play=False)

    def _advance_next() -> None:
        state["idx"] = int(state["idx"]) + 1
        _show_current_question(auto_play=True)

    def _submit_choice(opt_idx: int) -> None:
        is_exam = bool(state.get("is_exam"))
        if state["locked"] and not is_exam:
            return
        items = state["items"]
        idx = int(state["idx"])
        if idx >= len(items):
            return
        elapsed_ms = max(0, int((time.monotonic() - float(state.get("q_shown_ts", 0.0))) * 1000))
        if not (is_exam and idx in state["answers"]) and elapsed_ms < ANTI_SPAM_MS:
            state["spam_blocks"] = int(state.get("spam_blocks", 0)) + 1
            app_theme.show_toast(i18n.tr("st_fb_too_fast"), period=1200, kind="info", parent=dlg)
            return
        it = items[idx]
        outcome = _grade_choice_answer(it, opt_idx)
        state["answers"][idx] = {
            "idx": idx,
            "item": it,
            "tier_key": it.get("tier_key", ""),
            "qtype": it.get("qtype", "en_to_cn"),
            "is_trap": bool(it.get("is_trap")),
            "selected_idx": int(opt_idx),
            "typed_text": "",
            "skipped": opt_idx < 0,
            "outcome": outcome,
            "elapsed_ms": elapsed_ms,
        }
        is_last = idx + 1 >= len(items)
        if is_exam:
            for i, ob in enumerate(opt_btns):
                ob.setObjectName("sqOptBtnSel" if i == opt_idx else "sqOptBtn")
                ob.setEnabled(True)
            skip_choice_btn.setEnabled(True)
            _repolish_option_buttons()
            choice_fb_lbl.setStyleSheet(f"color: {app_theme.status_color('muted')}; font-weight: 600;")
            choice_fb_lbl.setText(i18n.tr("st_nav_skip") if opt_idx < 0 else i18n.tr("st_fb_chosen", k=opt_idx + 1))
            choice_fb_lbl.setVisible(True)
            choice_next_btn.setText(i18n.tr("st_btn_finish_enter") if is_last else i18n.tr("st_btn_next"))
            choice_next_btn.setVisible(True)
            choice_next_btn.setEnabled(True)
            state["locked"] = False
            state["enter_ready"] = True
            _refresh_nav_bar()
            p1.setFocus()
            return

        state["locked"] = True
        state["enter_ready"] = True
        try:
            data_store.record_study_history(
                word=str(it.get("word") or ""),
                meaning=str(it.get("meaning") or ""),
                mode="quiz",
                outcome="quiz_ok" if outcome in ("correct", "trap_caught") else "quiz_err",
                lang=str(it.get("lang") or "en"),
                cid=int(it.get("cid") or 0),
            )
        except Exception:
            pass
        ans = int(it["answer_idx"])
        for i, ob in enumerate(opt_btns):
            ob.setEnabled(False)
            if it.get("is_trap"):
                ob.setObjectName("sqOptBtnBad" if (i == opt_idx and outcome == "trap_failed") else "sqOptBtn")
            else:
                if i == ans:
                    ob.setObjectName("sqOptBtnOk")
                elif i == opt_idx and outcome == "wrong":
                    ob.setObjectName("sqOptBtnBad")
                else:
                    ob.setObjectName("sqOptBtn")
        skip_choice_btn.setEnabled(False)
        _repolish_option_buttons()
        if outcome == "trap_caught":
            choice_fb_lbl.setStyleSheet(f"color: {app_theme.status_color('ok')}; font-weight: 700;")
            choice_fb_lbl.setText(i18n.tr("st_fb_trap_ok", m=it["meaning"]))
            choice_fb_lbl.setVisible(True)
        elif outcome == "trap_failed":
            choice_fb_lbl.setStyleSheet(f"color: {app_theme.status_color('err')}; font-weight: 700;")
            choice_fb_lbl.setText(i18n.tr("st_fb_trap_fail", m=it["meaning"]))
            choice_fb_lbl.setVisible(True)
        elif outcome == "skipped":
            choice_fb_lbl.setStyleSheet(f"color: {app_theme.status_color('warn')}; font-weight: 600;")
            choice_fb_lbl.setText(i18n.tr("st_fb_skip_ans", m=f"{ans + 1}. {it['options'][ans]}"))
            choice_fb_lbl.setVisible(True)
        else:
            choice_fb_lbl.setText("")
            choice_fb_lbl.setVisible(False)

        choice_next_btn.setText(i18n.tr("st_btn_view_score") if is_last else i18n.tr("st_btn_next"))
        choice_next_btn.setVisible(True)
        choice_next_btn.setEnabled(True)
        _refresh_nav_bar()
        p1.setFocus()

    def _submit_dictation(skip: bool = False) -> None:
        is_exam = bool(state.get("is_exam"))
        if state["locked"] and not is_exam:
            return
        items = state["items"]
        idx = int(state["idx"])
        if idx >= len(items):
            return
        it = items[idx]
        raw_txt = dict_input.text().strip()
        it_lang = str(it.get("lang") or "en")
        lenient_flag = bool((cfg or {}).get("lenient_accents", True))
        got = languages.normalize_for_match(raw_txt, lang=it_lang, lenient=True)
        if not skip and not got:
            app_theme.show_toast(i18n.tr("st_fb_need_input"), period=1400, kind="info", parent=dlg)
            return

        elapsed_ms = max(0, int((time.monotonic() - float(state.get("q_shown_ts", 0.0))) * 1000))
        outcome = _grade_typing_answer(it, raw_txt, skipped=skip, lenient_accents=lenient_flag)
        state["answers"][idx] = {
            "idx": idx,
            "item": it,
            "tier_key": it.get("tier_key", ""),
            "qtype": it.get("qtype", "cn_to_en"),
            "is_trap": False,
            "selected_idx": -1,
            "typed_text": "" if skip else raw_txt,
            "skipped": bool(skip),
            "outcome": outcome,
            "elapsed_ms": elapsed_ms,
        }
        is_last = idx + 1 >= len(items)
        if is_exam:
            dict_input.setReadOnly(False)
            dict_input.setEnabled(True)
            dict_submit_btn.setText(i18n.tr("st_btn_finish_enter") if is_last else i18n.tr("st_btn_next"))
            dict_submit_btn.setEnabled(True)
            dict_skip_btn.setEnabled(True)
            dict_fb_lbl.setStyleSheet(f"color: {app_theme.status_color('muted')}; font-weight: 600;")
            dict_fb_lbl.setText(i18n.tr("st_nav_skip") if skip else i18n.tr("st_fb_saved"))
            state["locked"] = False
            state["enter_ready"] = True
            _refresh_nav_bar()
            dict_input.setFocus()
            return

        state["locked"] = True
        state["enter_ready"] = True
        try:
            data_store.record_study_history(
                word=str(it.get("word") or ""),
                meaning=str(it.get("meaning") or ""),
                mode="quiz",
                outcome="quiz_ok" if outcome == "correct" else "quiz_err",
                lang=str(it.get("lang") or "en"),
                cid=int(it.get("cid") or 0),
            )
        except Exception:
            pass
        dict_input.setReadOnly(True)
        dict_submit_btn.setText(i18n.tr("st_btn_view_score") if is_last else i18n.tr("st_btn_next"))
        dict_submit_btn.setEnabled(True)
        dict_skip_btn.setEnabled(False)

        if skip:
            dict_fb_lbl.setStyleSheet(f"color: {app_theme.status_color('warn')}; font-weight: 600;")
            dict_fb_lbl.setText(i18n.tr("st_fb_correct_ans", w=f"{it['word']} — {it['meaning']}"))
        elif outcome == "correct":
            dict_fb_lbl.setStyleSheet(f"color: {app_theme.status_color('ok')}; font-weight: 700;")
            dict_fb_lbl.setText(i18n.tr("st_fb_spell_ok", w=f"{it['word']} — {it['meaning']}"))
        else:
            dict_fb_lbl.setStyleSheet(f"color: {app_theme.status_color('err')}; font-weight: 600;")
            dict_fb_lbl.setText(i18n.tr("st_fb_spell_err", u=raw_txt, w=f"{it['word']} ({it['meaning']})"))
        q_word_lbl.setText(it["word"])
        q_phon_lbl.setText(f"/{it['phonetic']}/" if it.get("phonetic") else "")
        if it.get("audio_file"):
            q_play_btn.setVisible(True)
        _refresh_nav_bar()
        dict_input.setFocus()

    def _finish_quiz() -> None:
        answers_map = state["answers"]
        results: list[dict[str, Any]] = []
        lenient_flag = bool((cfg or {}).get("lenient_accents", True))
        for k in sorted(answers_map.keys()):
            ans_entry = dict(answers_map[k])
            it = ans_entry["item"]
            if ans_entry.get("qtype") in TYPING_QTYPES:
                ans_entry["outcome"] = _grade_typing_answer(
                    it,
                    ans_entry.get("typed_text", ""),
                    skipped=bool(ans_entry.get("skipped")),
                    lenient_accents=lenient_flag,
                )
            else:
                ans_entry["outcome"] = _grade_choice_answer(it, int(ans_entry.get("selected_idx", -1)))
            results.append(ans_entry)

        if not results:
            stack.setCurrentIndex(0)
            return

        mk = str(state["mode"])
        is_exam = bool(state.get("is_exam"))
        if is_exam:
            for r_h in results:
                it_h = r_h.get("item") or {}
                try:
                    data_store.record_study_history(
                        word=str(it_h.get("word") or ""),
                        meaning=str(it_h.get("meaning") or ""),
                        mode="exam",
                        outcome="quiz_ok" if r_h.get("outcome") in ("correct", "trap_caught") else "quiz_err",
                        lang=str(it_h.get("lang") or "en"),
                        cid=int(it_h.get("cid") or 0),
                    )
                except Exception:
                    pass
        total_n = len(results)
        correct_n = sum(1 for r in results if r["outcome"] in ("correct", "trap_caught"))
        missed = [r["item"] for r in results if r["outcome"] not in ("correct", "trap_caught")]
        passed = [r["item"] for r in results if r["outcome"] in ("correct", "trap_caught")]
        trap_failed_entries = [r for r in results if r["outcome"] == "trap_failed"]
        trap_failed_cids = {int(r["item"].get("cid", 0)) for r in trap_failed_entries}
        state["missed_items"] = missed
        state["passed_items"] = passed
        state["report_actions_applied"] = False

        trap_caught_n = 0
        trap_failed_n = len(trap_failed_entries)
        if mk == "vocab":
            vocab_res = estimate_vocab_from_results(results)
            score = int(vocab_res["cet4_score"])
            rushed_cnt = sum(1 for r in results if 0 < int(r.get("elapsed_ms", 0) or 0) < 900)
        else:
            vocab_res = None
            sc_info = compute_honest_score(results)
            score = int(sc_info["score"])
            rushed_cnt = int(sc_info["rushed_count"])
            trap_caught_n = int(sc_info["trap_caught"])
            trap_failed_n = int(sc_info["trap_failed"])

        has_deck_misses = bool(missed and any(int(m.get("nid", 0)) > 0 for m in missed))
        show_miss_opts = mk != "vocab" and has_deck_misses

        # Compute mastery & archive immediately for mandatory Exam or when there are no opt-out miss checkboxes;
        # for Practice with missed words, defer until closing so unchecking BOTH checkboxes acts as pure practice ("纯测试玩").
        deck_results = [r for r in results if int((r.get("item") or {}).get("cid", 0)) > 0]
        defer_practice = (not is_exam) and show_miss_opts

        # Auto-boost review weight for failed no-match trap questions
        boosted_traps = 0
        if col is not None and trap_failed_entries:
            tag = (mistake_tag or "拼写易错").strip()
            boost_cids: list[int] = []
            for tr in trap_failed_entries:
                it_tr = tr["item"]
                nid_t = int(it_tr.get("nid", 0))
                cid_t = int(it_tr.get("cid", 0))
                if nid_t > 0 and tag:
                    try:
                        note_t = col.get_note(nid_t)
                        if not note_t.has_tag(tag):
                            note_t.add_tag(tag)
                            col.update_note(note_t)
                    except Exception:
                        pass
                if cid_t > 0:
                    boost_cids.append(cid_t)
            if boost_cids:
                try:
                    col.sched.set_due_date(boost_cids, "1")
                    boosted_traps = len(boost_cids)
                except Exception:
                    pass
                if on_changed_cb is not None:
                    on_changed_cb()

        grade, grade_txt = compute_grade(score)
        studied_snap = _count_studied_word_cards(col, cfg)
        planned_n = int(state.get("planned_total") or total_n)
        min_valid = min(MIN_RECORDED_QUESTIONS, planned_n)
        is_recorded = total_n >= min_valid

        record: dict[str, Any] = {
            "id": f"qt_{int(time.time() * 1000)}",
            "ts": round(time.time(), 2),
            "date": datetime.date.today().isoformat(),
            "mode": mk,
            "is_exam": is_exam,
            "weight": EXAM_WEIGHT if is_exam else PRACTICE_WEIGHT,
            "style": str(style_combo.currentData() or "en_to_cn") if mk != "vocab" else "en_to_cn",
            "total": total_n,
            "correct": correct_n,
            "score": score,
            "grade": grade,
            "trap_caught": trap_caught_n,
            "trap_failed": trap_failed_n,
            "estimated_vocab": int(vocab_res["estimated_vocab"]) if vocab_res is not None else 0,
            "studied_snapshot": studied_snap,
            "missed_words": [m["word"] for m in missed],
        }
        if defer_practice:
            state["pending_proficiency"] = {
                "deck_results": deck_results,
                "record": record,
                "is_recorded": is_recorded,
            }
            hist = load_quiz_history()
        else:
            state["pending_proficiency"] = None
            if deck_results:
                proficiency.record_quiz_batch(deck_results, is_exam=is_exam, col=col)
            hist = save_quiz_record(record) if is_recorded else load_quiz_history()
            if is_recorded and (not hist or hist[-1] is not record):
                is_recorded = False
        lp = proficiency.compute_learner_profile(col)
        comp = compare_with_history(record, hist)
        state["last_record"] = record if (is_recorded and not defer_practice) else None

        # Populate KPIs & comparison banner
        title_prefix = i18n.tr("quiz_exam_title") if is_exam else get_mode_label(mk)
        r_title_lbl.setText(i18n.tr("st_rep_title", kind=title_prefix))
        if mk == "vocab" and vocab_res is not None:
            est_v = int(vocab_res["estimated_vocab"])
            vd = comp.get("vocab_delta")
            if not is_recorded:
                r_best_badge.setText(i18n.tr("st_rep_unrec", m=min_valid))
            elif comp.get("is_new_best_vocab"):
                r_best_badge.setText(i18n.tr("st_rep_new_hi_v"))
            elif isinstance(vd, int):
                r_best_badge.setText(i18n.tr("st_rep_vocab_delta", d=f"{'+' if vd >= 0 else ''}{vd}"))
            else:
                r_best_badge.setText(i18n.tr("st_rep_first_base"))

            kpi_vals[0].setText(f"≈{est_v:,}")
            kpi_lbls[0].setText(i18n.tr("st_rep_kpi_est"))
            kpi_vals[1].setText(f"{score}%")
            kpi_lbls[1].setText(f"{goal_name} · {i18n.tr('st_rep_kpi_rate')}" if goal_name else i18n.tr("st_rep_kpi_rate"))
            if isinstance(vd, int) and is_recorded:
                kpi_vals[2].setText(f"{'+' if vd >= 0 else ''}{vd:,}")
                kpi_lbls[2].setText(i18n.tr("st_rep_kpi_delta"))
            else:
                kpi_vals[2].setText(f"{correct_n}/{total_n}")
                kpi_lbls[2].setText(i18n.tr("st_rep_kpi_right"))

            tier_card.setVisible(True)
            for (t_nm, t_pc, t_pb), row_d in zip(tier_bars, vocab_res["breakdown"]):
                t_pb.setValue(int(row_d["pct"]))
                t_pc.setText(f"{row_d['pct']}% ({row_d['correct']}/{row_d['total']})")
        else:
            sd = comp.get("score_delta")
            exam_hi_sfx = i18n.tr("st_rep_exam_hi_sfx") if is_exam else ""
            exam_sfx = i18n.tr("st_rep_exam_sfx") if is_exam else ""
            if not is_recorded:
                r_best_badge.setText(i18n.tr("st_rep_unrec", m=min_valid))
            elif comp.get("is_new_best"):
                r_best_badge.setText(i18n.tr("st_rep_new_hi_s") + exam_hi_sfx)
            elif isinstance(sd, int):
                r_best_badge.setText(
                    i18n.tr("st_rep_score_delta", g=grade_txt, d=f"{'+' if sd >= 0 else ''}{sd}") + exam_sfx
                )
            else:
                r_best_badge.setText(i18n.tr("st_rep_first_score", g=grade_txt) + exam_hi_sfx)

            kpi_vals[0].setText(i18n.tr("st_rep_kpi_score_val", s=score, g=grade))
            kpi_lbls[0].setText(i18n.tr("st_rep_kpi_exam") if is_exam else i18n.tr("st_rep_kpi_score"))
            kpi_vals[1].setText(f"{correct_n}/{total_n}")
            kpi_lbls[1].setText(i18n.tr("st_rep_kpi_right"))
            if isinstance(sd, int) and is_recorded:
                kpi_vals[2].setText(i18n.tr("st_rep_kpi_delta_val", d=f"{'+' if sd >= 0 else ''}{sd}"))
                kpi_lbls[2].setText(i18n.tr("st_rep_kpi_prev_lbl", p=comp.get("prev_score")))
            else:
                kpi_vals[2].setText(i18n.tr("st_rep_kpi_best_val", s=score))
                kpi_lbls[2].setText(i18n.tr("st_rep_kpi_best") if is_recorded else i18n.tr("st_rep_kpi_ref"))
            tier_card.setVisible(False)

        advice_txt = f"{i18n.tr('st_rep_fb_pre')}{build_next_step_advice(record, comp)}"
        if trap_caught_n > 0:
            advice_txt += i18n.tr("st_rep_trap_win", n=trap_caught_n)
        if trap_failed_n > 0:
            advice_txt += i18n.tr("st_rep_trap_lose", n=trap_failed_n)
        if not is_recorded:
            advice_txt = i18n.tr("st_rep_unrec_prefix", n=total_n, p=planned_n, m=min_valid) + advice_txt
        elif rushed_cnt >= max(3, int(total_n * 0.4)) or int(state.get("spam_blocks", 0)) >= 3:
            advice_txt += i18n.tr("st_rep_fast_warn")
        if int(lp.get("studied_words", 0)) > 0:
            advice_txt += "\n" + i18n.tr(
                "st_rep_profile_line",
                c=int(lp["composite_pct"]),
                r=int(lp["reading_pct"]),
                l=int(lp["listening_pct"]),
                s=int(lp["spelling_pct"]),
            )
            adv_info = lp.get("advice") or {}
            if adv_info.get("needed") and adv_info.get("text"):
                advice_txt += f" — {adv_info['text']}"
        advice_lbl.setText(advice_txt)

        miss_list.clear()
        if missed:
            miss_title.setText(i18n.tr("st_rep_wrong_cnt", n=len(missed)))
            for it in missed:
                ph = f" /{it['phonetic']}/" if it.get("phonetic") else ""
                trap_mark = i18n.tr("st_rep_trap_tag") if int(it.get("cid", 0)) in trap_failed_cids else ""
                miss_list.addItem(QListWidgetItem(f"{it['word']}{ph}  —  {it['meaning']}{trap_mark}"))
        else:
            miss_title.setText(i18n.tr("st_rep_perfect_t"))
            miss_list.addItem(QListWidgetItem(i18n.tr("st_rep_perfect_d")))

        # Default-checked report close options (applied automatically on close unless unchecked)
        auto_tag_cb.setVisible(show_miss_opts)
        auto_tag_cb.setEnabled(show_miss_opts)
        auto_tag_cb.setChecked(True)
        auto_tag_cb.setText(i18n.tr("st_chk_tag_err", n=len(missed)))
        auto_due_cb.setVisible(show_miss_opts)
        auto_due_cb.setEnabled(show_miss_opts)
        auto_due_cb.setChecked(True)
        auto_due_cb.setText(i18n.tr("st_chk_tom_rev", n=len(missed)))
        cb_tip = i18n.tr("st_note_exam_force") if is_exam else i18n.tr("st_note_quiz_opt")
        auto_tag_cb.setToolTip(cb_tip)
        auto_due_cb.setToolTip(cb_tip)

        clear_pass_btn.setVisible(mk == "mistakes" and len(passed) > 0)
        clear_pass_btn.setEnabled(len(passed) > 0)
        clear_pass_btn.setText(i18n.tr("st_chk_grad", n=len(passed)))

        roles_r = deck_registry.resolve_roles(col, cfg)
        v_lbl_r = str(roles_r.get("vocab_short") or deck_registry.FALLBACK_VOCAB_NAME)
        add_vocab_btn.setVisible(mk == "vocab" and len(missed) > 0)
        add_vocab_btn.setEnabled(len(missed) > 0)
        add_vocab_btn.setText(i18n.tr("st_chk_save_new", deck=v_lbl_r, n=len(missed)))

        _refresh_history_panel()
        stack.setCurrentIndex(2)

    def _on_start_quiz() -> None:
        mk = str(state["mode"])
        cnt = int(cnt_combo.currentData() or 20)
        if mk == "vocab":
            items = build_vocab_screening_items(col, total_count=cnt, cfg=cfg)
            for it in items:
                it["qtype"] = "en_to_cn"
                it["is_trap"] = False
        else:
            st_val = str(style_combo.currentData() or "en_to_cn")
            ek_val = str(entry_kind_combo.currentData() or "all")
            dname = str(deck_combo.currentData() or "") if mk == "overall" else None
            items = build_deck_quiz_items(
                col,
                mode=mk,
                count=cnt,
                style=st_val,
                mistake_tag=mistake_tag,
                deck_name=dname or None,
                cfg=cfg,
                entry_kind=ek_val,
            )

        if not items:
            ek_cur = str(entry_kind_combo.currentData() or "all")
            if mk != "vocab" and ek_cur != "all":
                empty_msg = i18n.tr("st_empty_entry_kind")
            else:
                empty_msg = {
                    "studied": i18n.tr("st_empty_studied"),
                    "mistakes": i18n.tr("st_empty_mistakes"),
                    "overall": i18n.tr("st_empty_deck"),
                }.get(mk, i18n.tr("st_empty_generic"))
            app_theme.show_toast(empty_msg, period=2200, kind="info", parent=dlg)
            return

        state["items"] = items
        state["planned_total"] = len(items)
        state["idx"] = 0
        state["max_reached"] = 0
        state["locked"] = False
        state["enter_ready"] = False
        state["spam_blocks"] = 0
        state["esc_arm_ts"] = 0.0
        state["q_shown_ts"] = time.monotonic()
        state["answers"] = {}
        state["missed_items"] = []
        state["passed_items"] = []
        stack.setCurrentIndex(1)
        _show_current_question(auto_play=True)

    def _on_tag_missed(silent: bool = False) -> int:
        if col is None:
            return 0
        tag = (mistake_tag or "拼写易错").strip()
        if not tag:
            return 0
        added = 0
        for m in state["missed_items"]:
            nid = int(m.get("nid", 0))
            if nid <= 0:
                continue
            try:
                note = col.get_note(nid)
                if not note.has_tag(tag):
                    note.add_tag(tag)
                    col.update_note(note)
                    added += 1
            except Exception:
                pass
        if not silent:
            _refresh_mode_counts()
            if on_changed_cb is not None:
                on_changed_cb()
            app_theme.show_toast(i18n.tr("st_toast_tagged", n=added, tag=tag), period=2000, kind="success", parent=dlg)
        return added

    def _on_schedule_missed_tomorrow(silent: bool = False) -> int:
        if col is None:
            return 0
        cids = [int(m["cid"]) for m in state["missed_items"] if int(m.get("cid", 0)) > 0]
        if not cids:
            return 0
        try:
            col.sched.set_due_date(cids, "1")
            if not silent:
                if on_changed_cb is not None:
                    on_changed_cb()
                app_theme.show_toast(i18n.tr("st_toast_tom_ok", n=len(cids)), period=2000, kind="success", parent=dlg)
            return len(cids)
        except Exception:
            if not silent:
                app_theme.show_toast(i18n.tr("st_toast_tom_err"), period=2000, kind="warn", parent=dlg)
            return 0

    def _apply_pending_report_actions(silent: bool = False) -> dict[str, Any]:
        """Auto-apply checked options on leaving the report; Practice skips all impact if both unchecked."""
        if state.get("report_actions_applied") or stack.currentIndex() != 2:
            return {"tagged": 0, "scheduled": 0, "proficiency_recorded": False}
        state["report_actions_applied"] = True
        is_exam = bool(state.get("is_exam"))
        pending = state.get("pending_proficiency")
        state["pending_proficiency"] = None

        if str(state.get("mode") or "") == "vocab" or not state.get("missed_items"):
            return {"tagged": 0, "scheduled": 0, "proficiency_recorded": bool(is_exam or pending is None)}
        has_deck_misses = any(int(m.get("nid", 0)) > 0 or int(m.get("cid", 0)) > 0 for m in state["missed_items"])
        if not has_deck_misses:
            return {"tagged": 0, "scheduled": 0, "proficiency_recorded": bool(is_exam or pending is None)}

        want_tag = bool(auto_tag_cb.isEnabled() and auto_tag_cb.isChecked())
        want_due = bool(auto_due_cb.isEnabled() and auto_due_cb.isChecked())

        # Pure practice opt-out: if user unchecked BOTH in Practice mode, apply zero impact
        if not is_exam and not want_tag and not want_due:
            if not silent:
                app_theme.show_toast(
                    i18n.tr("st_toast_pure"),
                    period=2000,
                    kind="info",
                    parent=parent,
                )
            return {"tagged": 0, "scheduled": 0, "proficiency_recorded": False}

        prof_recorded = True
        if pending is not None:
            d_res = pending.get("deck_results") or []
            if d_res:
                proficiency.record_quiz_batch(d_res, is_exam=False, col=col)
            if pending.get("is_recorded") and pending.get("record"):
                history = save_quiz_record(pending["record"])
                if history and history[-1] is pending["record"]:
                    state["last_record"] = pending["record"]

        tagged = _on_tag_missed(silent=True) if want_tag else 0
        scheduled = _on_schedule_missed_tomorrow(silent=True) if want_due else 0

        if want_tag or want_due or pending is not None:
            _refresh_mode_counts()
            if on_changed_cb is not None:
                on_changed_cb()

        if not silent:
            miss_cnt = sum(1 for m in state["missed_items"] if int(m.get("nid", 0)) > 0 or int(m.get("cid", 0)) > 0)
            if (want_tag or want_due) and miss_cnt > 0:
                app_theme.show_toast(
                    i18n.tr("st_toast_applied", n=miss_cnt),
                    period=2200,
                    kind="success",
                    parent=parent,
                )
            elif is_exam:
                app_theme.show_toast(
                    i18n.tr("st_toast_exam_only"),
                    period=2200,
                    kind="info",
                    parent=parent,
                )
        return {"tagged": tagged, "scheduled": scheduled, "proficiency_recorded": prof_recorded}

    def _on_clear_passed_mistakes() -> None:
        if col is None:
            return
        tag = (mistake_tag or "拼写易错").strip()
        if not tag:
            return
        removed = 0
        for p in state["passed_items"]:
            nid = int(p.get("nid", 0))
            if nid <= 0:
                continue
            try:
                note = col.get_note(nid)
                if note.has_tag(tag):
                    note.remove_tag(tag)
                    col.update_note(note)
                    removed += 1
            except Exception:
                pass
        clear_pass_btn.setEnabled(False)
        _refresh_mode_counts()
        if on_changed_cb is not None:
            on_changed_cb()
        app_theme.show_toast(i18n.tr("st_toast_grad", n=removed), period=2000, kind="success", parent=dlg)

    def _on_add_missed_to_vocab() -> None:
        if col is None:
            return
        added = 0
        for m in state["missed_items"]:
            w = str(m.get("word", "")).strip()
            cn = str(m.get("meaning", "")).strip()
            if not w or not cn:
                continue
            try:
                if deck_registry.has_existing_word(col, w):
                    continue
                ok, _ = quick_add.add_word_to_vocab_deck(
                    col,
                    word=w,
                    meaning_cn=cn,
                    phonetic_us=str(m.get("phonetic", "")),
                    fetch_audio=False,
                    cfg=cfg,
                )
                if ok:
                    added += 1
            except Exception:
                pass
        add_vocab_btn.setEnabled(False)
        if on_changed_cb is not None:
            on_changed_cb()
        roles_now = deck_registry.resolve_roles(col, cfg)
        v_lbl = str(roles_now.get("vocab_short") or deck_registry.FALLBACK_VOCAB_NAME)
        app_theme.show_toast(i18n.tr("st_toast_saved_new", deck=v_lbl, n=added), period=2200, kind="success", parent=dlg)

    def _on_enter_key() -> None:
        if stack.currentIndex() != 1:
            return
        if state["locked"] or state["enter_ready"]:
            _advance_next()
            return
        items = state["items"]
        idx = int(state["idx"])
        if idx >= len(items):
            return
        it = items[idx]
        if it.get("qtype") in TYPING_QTYPES:
            _submit_dictation(skip=False)
            return
        for i, ob in enumerate(opt_btns):
            if ob.hasFocus():
                _submit_choice(i)
                return
        app_theme.show_toast(i18n.tr("st_fb_pick_key"), period=1200, kind="info", parent=dlg)

    def _guard_mid_quiz_esc() -> bool:
        now = time.monotonic()
        prev = float(state.get("esc_arm_ts", 0.0) or 0.0)
        if now - prev > 2.5:
            state["esc_arm_ts"] = now
            app_theme.show_toast(
                i18n.tr("st_fb_esc_warn"),
                period=2200,
                kind="info",
                parent=dlg,
            )
            return True
        state["esc_arm_ts"] = 0.0
        dlg.reject()
        return True

    def _handle_key_event(ev: Any) -> bool:
        if stack.currentIndex() != 1:
            return False
        key = ev.key()
        if key == Qt.Key.Key_Escape:
            return _guard_mid_quiz_esc()
        items = state["items"]
        idx = int(state["idx"])
        if idx >= len(items):
            return False
        it = items[idx]
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if ev.isAutoRepeat():
                return True
            _on_enter_key()
            return True
        if key in (Qt.Key.Key_R, Qt.Key.Key_Tab):
            if it.get("qtype") != "cn_to_en" or state["locked"]:
                _play_audio_item(col, it)
            return True
        if it.get("qtype") not in TYPING_QTYPES:
            if key == Qt.Key.Key_Left:
                if idx > 0:
                    _go_prev()
                return True
            if key == Qt.Key.Key_Right:
                if idx < int(state.get("max_reached", 0)):
                    _jump_to(idx + 1)
                return True
        if state["locked"]:
            return False
        if it.get("qtype") in TYPING_QTYPES:
            return False
        if key in (Qt.Key.Key_1, Qt.Key.Key_2, Qt.Key.Key_3, Qt.Key.Key_4):
            _submit_choice(int(key - Qt.Key.Key_1))
            return True
        if key == Qt.Key.Key_0:
            _submit_choice(-1)
            return True
        return False

    def _on_dict_text_edited(_txt: str) -> None:
        if state.get("is_exam") and not state.get("locked"):
            state["enter_ready"] = False
            dict_submit_btn.setText(i18n.tr("st_btn_save_ans"))

    def _handle_dict_key(ev: Any) -> bool:
        mods = ev.modifiers()
        key = ev.key()
        is_paste = (
            ev.matches(QKeySequence.StandardKey.Paste)
            or (bool(mods & Qt.KeyboardModifier.ControlModifier) and key == Qt.Key.Key_V)
            or (bool(mods & Qt.KeyboardModifier.ShiftModifier) and key == Qt.Key.Key_Insert)
        )
        if is_paste:
            app_theme.show_toast(i18n.tr("st_fb_no_paste"), period=1500, kind="info", parent=dlg)
            return True
        if stack.currentIndex() == 1 and key == Qt.Key.Key_Escape:
            return _guard_mid_quiz_esc()
        if stack.currentIndex() == 1 and key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if ev.isAutoRepeat():
                return True
            _on_enter_key()
            return True
        if stack.currentIndex() == 1 and key == Qt.Key.Key_Tab:
            idx = int(state["idx"])
            if idx < len(state["items"]):
                cur_it = state["items"][idx]
                if cur_it.get("qtype") != "cn_to_en" or state["locked"]:
                    _play_audio_item(col, cur_it)
            return True
        return False

    dict_filter = _QuizKeyFilter(_handle_dict_key, dict_input)
    dict_input.installEventFilter(dict_filter)

    key_filter = _QuizKeyFilter(_handle_key_event, dlg)
    for watched in (dlg, p1, prev_q_btn, skip_choice_btn, choice_next_btn, dict_submit_btn, dict_skip_btn, *opt_btns):
        watched.installEventFilter(key_filter)

    qconnect(close0_btn.clicked, dlg.reject)
    qconnect(start_btn.clicked, _on_start_quiz)
    qconnect(finish_early_btn.clicked, _finish_quiz)
    qconnect(prev_q_btn.clicked, _go_prev)
    jump_combo.activated.connect(lambda _pos: _jump_to(int(jump_combo.currentData() or 0)))
    qconnect(q_play_btn.clicked, lambda: _play_audio_item(col, state["items"][state["idx"]]) if state["idx"] < len(state["items"]) else None)
    for i, ob in enumerate(opt_btns):
        qconnect(ob.clicked, lambda _c=False, idx=i: _submit_choice(idx))
    qconnect(skip_choice_btn.clicked, lambda: _submit_choice(-1))
    qconnect(choice_next_btn.clicked, _advance_next)
    dict_input.textEdited.connect(_on_dict_text_edited)
    qconnect(dict_submit_btn.clicked, lambda: _advance_next() if (state["locked"] or state["enter_ready"]) else _submit_dictation(skip=False))
    qconnect(dict_skip_btn.clicked, lambda: _submit_dictation(skip=True))
    qconnect(clear_pass_btn.clicked, _on_clear_passed_mistakes)
    qconnect(add_vocab_btn.clicked, _on_add_missed_to_vocab)
    qconnect(again_btn.clicked, lambda: (_apply_pending_report_actions(), _refresh_mode_counts(), _select_mode(str(state["mode"])), stack.setCurrentIndex(0)))
    qconnect(done_btn.clicked, lambda: (_apply_pending_report_actions(), dlg.accept()))
    dlg.finished.connect(lambda _res: _apply_pending_report_actions())

    dlg._sq_quiz = {  # type: ignore[attr-defined]
        "stack": stack,
        "state": state,
        "practice_kind_btn": practice_kind_btn,
        "exam_kind_btn": exam_kind_btn,
        "mode_btns": mode_btns,
        "cnt_combo": cnt_combo,
        "entry_kind_combo": entry_kind_combo,
        "deck_combo": deck_combo,
        "style_combo": style_combo,
        "dict_char_row_w": dict_char_row_w,
        "p1": p1,
        "prev_q_btn": prev_q_btn,
        "jump_combo": jump_combo,
        "finish_early_btn": finish_early_btn,
        "choice_next_btn": choice_next_btn,
        "choice_fb_lbl": choice_fb_lbl,
        "opt_btns": opt_btns,
        "dict_submit_btn": dict_submit_btn,
        "dict_input": dict_input,
        "dict_fb_lbl": dict_fb_lbl,
        "q_word_lbl": q_word_lbl,
        "q_phon_lbl": q_phon_lbl,
        "r_best_badge": r_best_badge,
        "advice_lbl": advice_lbl,
        "auto_tag_cb": auto_tag_cb,
        "auto_due_cb": auto_due_cb,
        "done_btn": done_btn,
        "refresh_mode_counts": _refresh_mode_counts,
        "start_test": _on_start_quiz,
        "submit_choice": _submit_choice,
        "submit_dictation": _submit_dictation,
        "go_prev": _go_prev,
        "jump_to": _jump_to,
        "advance_next": _advance_next,
        "finish_quiz": _finish_quiz,
        "apply_report_actions": _apply_pending_report_actions,
        "tag_missed": _on_tag_missed,
        "schedule_missed": _on_schedule_missed_tomorrow,
        "clear_passed": _on_clear_passed_mistakes,
        "add_vocab": _on_add_missed_to_vocab,
    }
    app_theme._polish_input_controls(dlg, app_theme.is_night_mode())
    return dlg
