"""One-click quick vocabulary capture into Deck 00 with online lookup & US audio."""

from __future__ import annotations

import html
import json
import os
import re
import threading
import urllib.parse
import urllib.request
from typing import Any, Callable

from aqt import mw
from aqt.qt import (
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    Qt,
    qconnect,
)

if __package__:
    from . import app_theme, deck_registry, i18n, languages, tts_player
else:
    import app_theme
    import deck_registry
    import i18n
    import languages
    import tts_player

VOCAB_DECK_NAME = deck_registry.DEFAULT_VOCAB_NAME
NOTE_TYPE_NAME = deck_registry.PREFERRED_NOTE_TYPE


def _safe_audio_filename(word: str, lang: str = "en") -> str:
    slug = re.sub(r"[^\w\-]+", "_", word.strip().lower()).strip("_") or "word"
    prefix = "us" if lang == "en" else lang
    return f"{prefix}_{slug}.mp3"


def download_word_audio(word: str, media_dir: str, lang: str = "en", timeout_sec: float = 4.0) -> str:
    """Download best pronunciation (Tier 1 real human native -> Tier 2 natural TTS) into media_dir."""
    clean = word.strip()
    eff_lang = lang if lang in languages.SUPPORTED_LANGS else "en"
    if not clean or not media_dir or not os.path.isdir(media_dir):
        return ""
    try:
        if __package__:
            from . import enricher as _enr
        else:
            import enricher as _enr

        tag, _tier = _enr.download_best_audio(clean, media_dir, lang=eff_lang, timeout_sec=timeout_sec)
        if tag:
            return tag
    except Exception:
        pass
    fname = _safe_audio_filename(clean, eff_lang)
    out_path = os.path.join(media_dir, fname)
    if os.path.exists(out_path) and os.path.getsize(out_path) > 500:
        return f"[sound:{fname}]"

    for url in tts_player.build_tts_urls(clean, lang=eff_lang):
        try:
            eff_to = min(timeout_sec, 2.8) if "google" in url else timeout_sec
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
            )
            with urllib.request.urlopen(req, timeout=eff_to) as resp:
                ct = str(resp.headers.get("Content-Type") or "").lower()
                if ct and ("text/" in ct or "html" in ct or "json" in ct):
                    continue
                data = resp.read()
            if tts_player._is_valid_mp3_bytes(data):
                tmp_path = f"{out_path}.tmp"
                with open(tmp_path, "wb") as fh:
                    fh.write(data)
                os.replace(tmp_path, out_path)
                return f"[sound:{fname}]"
        except Exception:
            continue
    return ""


def download_us_audio(word: str, media_dir: str, timeout_sec: float = 3.0) -> str:
    """Download US pronunciation MP3 from Youdao into media_dir, returning [sound:...] or ''."""
    return download_word_audio(word, media_dir, lang="en", timeout_sec=timeout_sec)


_UI_TO_GTX_TL: dict[str, str] = dict(i18n.UI_TO_GTX_TL)


def _fetch_gtx_gloss(clean: str, src_lang: str, target_tl: str, timeout: float = 4.0) -> str:
    """Fetch dictionary gloss or translation via Google Translate endpoint."""
    try:
        g_url = (
            "https://translate.googleapis.com/translate_a/single"
            f"?client=gtx&sl={urllib.parse.quote(src_lang)}&tl={urllib.parse.quote(target_tl)}"
            f"&dt=t&dt=bd&q={urllib.parse.quote(clean)}"
        )
        req = urllib.request.Request(g_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            g_data = json.loads(resp.read().decode("utf-8"))
        sep = "；" if target_tl.startswith("zh") else "; "
        glosses: list[str] = []
        if isinstance(g_data, list):
            if len(g_data) > 1 and isinstance(g_data[1], list):
                for pos_grp in g_data[1][:3]:
                    if isinstance(pos_grp, list) and len(pos_grp) >= 2:
                        pos = str(pos_grp[0] or "").strip()
                        terms = [str(x).strip() for x in (pos_grp[1] or [])[:3] if str(x).strip()]
                        if terms:
                            glosses.append(f"{pos}. {sep.join(terms)}" if pos else sep.join(terms))
            if not glosses and isinstance(g_data[0], list):
                main_tr = "".join(str(seg[0] or "") for seg in g_data[0] if isinstance(seg, list) and seg)
                if main_tr.strip():
                    glosses.append(main_tr.strip())
        return sep.join(glosses)
    except Exception:
        return ""


def _fetch_mymemory_gloss(clean: str, src_lang: str, target_tl: str, timeout: float = 3.5) -> str:
    """Fallback authoritative translation via MyMemory REST API."""
    try:
        lp = f"{src_lang}|{target_tl}"
        u = f"https://api.mymemory.translated.net/get?q={urllib.parse.quote(clean)}&langpair={urllib.parse.quote(lp)}"
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        tr_txt = str(((data.get("responseData") or {}).get("translatedText")) or "").strip()
        if tr_txt and tr_txt.lower() != clean.lower() and "MYMEMORY WARNING" not in tr_txt.upper():
            return tr_txt
    except Exception:
        pass
    return ""


def _fetch_youdao_dict(clean: str, eff_lang: str, timeout: float = 3.5) -> dict[str, str]:
    """China-direct authoritative dictionary lookup via Youdao Suggest + JSON API."""
    out = {"meaning_cn": "", "phonetic_us": "", "example_en": ""}
    le_map = {"en": "eng", "es": "es", "fr": "fr", "de": "de", "ru": "ru", "ja": "jap", "ko": "ko"}
    le = le_map.get(eff_lang, "eng")
    # 1. Youdao Suggest (fast, clean Chinese gloss across en/es/fr/de/ru)
    try:
        y_url = f"https://dict.youdao.com/suggest?q={urllib.parse.quote(clean)}&le={urllib.parse.quote(le)}&num=1&doctype=json"
        req = urllib.request.Request(y_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            y_data = json.loads(resp.read().decode("utf-8"))
        entries = (y_data.get("data") or {}).get("entries") or []
        if entries:
            explain = str(entries[0].get("explain") or "").strip()
            if explain:
                out["meaning_cn"] = explain
    except Exception:
        pass
    # 2. Youdao JSON API for phonetics & bilingual example (China-direct fallback if FreeDictionary unreachable)
    if eff_lang == "en" and (not out["phonetic_us"] or not out["example_en"] or not out["meaning_cn"]):
        try:
            j_url = f"https://dict.youdao.com/jsonapi_s?doctype=json&q={urllib.parse.quote(clean)}&le=en"
            req = urllib.request.Request(j_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                jd = json.loads(resp.read().decode("utf-8"))
            ec_w = (((jd.get("ec") or {}).get("word")) or [{}])[0] if isinstance((jd.get("ec") or {}).get("word"), list) else {}
            if isinstance(ec_w, dict):
                us_p = str(ec_w.get("usphone") or ec_w.get("ukphone") or "").strip()
                if us_p and not out["phonetic_us"]:
                    out["phonetic_us"] = us_p
                if not out["meaning_cn"]:
                    trs = ec_w.get("trs") or []
                    bits: list[str] = []
                    for tr_item in trs[:3]:
                        try:
                            s = str(tr_item["tr"][0]["l"]["i"][0]).strip()
                            if s:
                                bits.append(s)
                        except Exception:
                            pass
                    if bits:
                        out["meaning_cn"] = "；".join(bits)
            blng = ((jd.get("blng_sents_part") or {}).get("sentence-pair")) or []
            if blng and isinstance(blng[0], dict) and not out["example_en"]:
                ex_s = str(blng[0].get("sentence") or "").strip()
                if ex_s:
                    out["example_en"] = ex_s
        except Exception:
            pass
    return out


def _fetch_wiktionary_def(clean: str, eff_lang: str, timeout: float = 3.0) -> str:
    """Authoritative international Wiktionary REST definition fallback."""
    try:
        u = f"https://en.wiktionary.org/api/rest_v1/page/definition/{urllib.parse.quote(clean)}"
        req = urllib.request.Request(u, headers={"User-Agent": "AntiemptyDesk/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            wd = json.loads(resp.read().decode("utf-8"))
        sec = wd.get(eff_lang) or wd.get("en") or []
        if isinstance(sec, list) and sec:
            pos = str(sec[0].get("partOfSpeech") or "").strip()
            defs = sec[0].get("definitions") or []
            if defs:
                d_txt = re.sub(r"<[^>]+>", "", str(defs[0].get("definition") or "")).strip()
                if d_txt:
                    return f"{pos}. {d_txt}" if pos else d_txt
    except Exception:
        pass
    return ""


def lookup_word_online(
    word: str,
    timeout: float = 3.5,
    lang: str = "en",
    study_lang: str | None = None,
) -> dict[str, str]:
    """Multi-source dictionary lookup following active Study Language (L1) with monolingual & L2->L1 routing."""
    clean = word.strip()
    eff_lang = lang if lang in languages.SUPPORTED_LANGS else "en"
    result = {"meaning_cn": "", "phonetic_us": "", "meaning_en": "", "example_en": ""}
    if not clean:
        return result

    eff_study = i18n.normalize_lang(study_lang) if study_lang is not None else i18n.get_study_lang()
    target_tl = _UI_TO_GTX_TL.get(eff_study, "zh-CN")
    study_base = i18n.ui_lang_to_base_lang(eff_study)
    is_zh_l1 = target_tl.startswith("zh")
    foreign_to = min(timeout, 2.8)

    if eff_lang != "en":
        if eff_lang == study_base:
            # Monolingual L2 == L1 mode (e.g. ja_JP learning Japanese, es_ES learning Spanish)
            gloss = _fetch_wiktionary_def(clean, eff_lang, timeout=foreign_to)
            if gloss and target_tl != "en":
                tr_g = _fetch_gtx_gloss(gloss, "en", target_tl, timeout=foreign_to)
                if tr_g:
                    gloss = tr_g
            if gloss:
                result["meaning_cn"] = gloss
            return result

        # Bilingual L2 -> L1 lookup (Google GTX -> Wiktionary -> MyMemory -> Youdao ONLY if L1 is zh_*)
        gloss = _fetch_gtx_gloss(clean, eff_lang, target_tl, timeout=foreign_to)
        if not gloss and target_tl == "en":
            gloss = _fetch_wiktionary_def(clean, eff_lang, timeout=foreign_to)
        if not gloss:
            gloss = _fetch_mymemory_gloss(clean, eff_lang, target_tl, timeout=foreign_to)
        if not gloss and is_zh_l1:
            yd = _fetch_youdao_dict(clean, eff_lang, timeout=timeout)
            gloss = yd.get("meaning_cn", "")
            if gloss and eff_study == "zh_TW":
                tw_gloss = _fetch_gtx_gloss(gloss, "zh-CN", "zh-TW", timeout=foreign_to)
                if tw_gloss:
                    gloss = tw_gloss
        if gloss:
            result["meaning_cn"] = gloss
        return result

    # English study word:
    # 1. Foreign authoritative first: Free Dictionary API (phonetic, EN def, example) + Google Translate (target L1 gloss)
    try:
        f_url = f"https://api.dictionaryapi.dev/api/v2/entries/en/{urllib.parse.quote(clean)}"
        req = urllib.request.Request(f_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=foreign_to) as resp:
            f_data = json.loads(resp.read().decode("utf-8"))
        if isinstance(f_data, list) and f_data:
            item = f_data[0]
            phon = (item.get("phonetic") or "").strip()
            if not phon:
                for p in item.get("phonetics") or []:
                    if p.get("text"):
                        phon = p["text"].strip()
                        break
            result["phonetic_us"] = phon.strip("/")

            for m in item.get("meanings") or []:
                pos = (m.get("partOfSpeech") or "").strip()
                defs = m.get("definitions") or []
                if defs and not result["meaning_en"]:
                    d0 = (defs[0].get("definition") or "").strip()
                    if d0:
                        result["meaning_en"] = f"{pos}. {d0}" if pos else d0
                for d in defs:
                    ex = (d.get("example") or "").strip()
                    if ex and not result["example_en"]:
                        result["example_en"] = ex
                        break
                if result["meaning_en"] and result["example_en"]:
                    break
    except Exception:
        pass

    if not result["meaning_en"]:
        wk_def = _fetch_wiktionary_def(clean, "en", timeout=foreign_to)
        if wk_def:
            result["meaning_en"] = wk_def

    if target_tl != "en":
        gloss = _fetch_gtx_gloss(clean, "en", target_tl, timeout=foreign_to)
        if gloss:
            result["meaning_cn"] = gloss

    # 2. China-direct authoritative fallback: Youdao Dict
    #    - Fill Chinese meaning ONLY when study_lang (L1) is Chinese!
    #    - Phonetics & English example sentences are language-neutral and safe as fallback.
    if (is_zh_l1 and not result["meaning_cn"]) or not result["phonetic_us"] or not result["example_en"]:
        yd = _fetch_youdao_dict(clean, "en", timeout=timeout)
        if is_zh_l1 and not result["meaning_cn"] and yd.get("meaning_cn"):
            yd_m = yd["meaning_cn"]
            if eff_study == "zh_TW":
                tw_m = _fetch_gtx_gloss(yd_m, "zh-CN", "zh-TW", timeout=foreign_to)
                if tw_m:
                    yd_m = tw_m
            result["meaning_cn"] = yd_m
        if not result["phonetic_us"] and yd.get("phonetic_us"):
            result["phonetic_us"] = yd["phonetic_us"]
        if not result["example_en"] and yd.get("example_en"):
            result["example_en"] = yd["example_en"]

    # 3. Last-resort MyMemory translation fallback
    if not result["meaning_cn"] and target_tl != "en":
        mm = _fetch_mymemory_gloss(clean, "en", target_tl, timeout=foreign_to)
        if mm:
            result["meaning_cn"] = mm
    # 4. Monolingual English mode (en_US learning English): promote authoritative English definition!
    if not result["meaning_cn"] and result["meaning_en"] and target_tl == "en":
        result["meaning_cn"] = result["meaning_en"]
    return result


def _format_meaning_html(raw: str) -> str:
    lines = [ln.strip() for ln in re.split(r"[;\n；]+", raw.strip()) if ln.strip()]
    if not lines:
        return ""
    rows: list[str] = []
    pos_re = re.compile(r"^([a-z]{1,6}\.)\s*(.+)$", re.I)
    for ln in lines:
        m = pos_re.match(ln)
        if m:
            pos = html.escape(m.group(1))
            rest = html.escape(m.group(2))
            rows.append(f'<div class="pos-row"><span class="pos-badge">{pos}</span>{rest}</div>')
        else:
            rows.append(f'<div class="pos-row">{html.escape(ln)}</div>')
    return "".join(rows)


def _resolve_target_vocab_deck(col: Any, cfg: dict[str, Any] | None = None) -> tuple[int, str]:
    roles = deck_registry.resolve_roles(col, cfg)
    did = int(roles.get("vocab_did") or 0)
    if did > 0:
        d = col.decks.get(did)
        if d is not None:
            return did, str(d["name"])
    # Fallback: legacy deck name if present, else create clean 生词本
    d_old = col.decks.by_name(VOCAB_DECK_NAME)
    if d_old is not None:
        return int(d_old["id"]), str(d_old["name"])
    did_new = int(col.decks.id(deck_registry.FALLBACK_VOCAB_NAME))
    return did_new, deck_registry.FALLBACK_VOCAB_NAME


def add_word_to_vocab_deck(
    col: Any,
    word: str,
    meaning_cn: str,
    example_en: str = "",
    example_cn: str = "",
    phonetic_us: str = "",
    meaning_en: str = "",
    fetch_audio: bool = True,
    cfg: dict[str, Any] | None = None,
    lang: str = "en",
    out_note_info: dict[str, Any] | None = None,
) -> tuple[bool, str]:
    """Add a new word note to the resolved vocab deck using adaptive note-type/field matching."""
    clean_word = word.strip()
    clean_meaning = meaning_cn.strip()
    eff_lang = lang if lang in languages.SUPPORTED_LANGS else (languages.detect_text_language(clean_word) or "en")
    if not clean_word or not clean_meaning:
        return False, i18n.tr("qa_err_req")

    model, cls = deck_registry.find_vocab_note_model(col)
    if model is None:
        return False, i18n.tr("qa_err_model")

    did, deck_name = _resolve_target_vocab_deck(col, cfg)
    short_deck = deck_registry.short_deck_label(deck_name)
    audio_tag = ""
    if fetch_audio:
        try:
            media_dir = col.media.dir()
            audio_tag = download_word_audio(clean_word, media_dir, lang=eff_lang)
        except Exception:
            audio_tag = ""

    fmap = cls.get("fields") or {}
    is_custom_rich = str(model.get("name", "")) == NOTE_TYPE_NAME
    note = col.new_note(model)

    w_field = fmap.get("word") or fmap.get("primary") or ""
    if w_field and w_field in note:
        note[w_field] = clean_word

    m_field = fmap.get("meaning_cn") or fmap.get("back") or ""
    if m_field and m_field in note:
        note[m_field] = _format_meaning_html(clean_meaning) if is_custom_rich else html.escape(clean_meaning)

    ph_field = fmap.get("phonetic_us") or ""
    if ph_field and ph_field in note and phonetic_us.strip():
        note[ph_field] = phonetic_us.strip().strip("/")

    au_field = fmap.get("audio") or ""
    if au_field and au_field in note:
        note[au_field] = audio_tag
    elif audio_tag and w_field and w_field in note and str(model.get("name", "")) != NOTE_TYPE_NAME:
        note[w_field] = f"{clean_word} {audio_tag}"

    men_field = fmap.get("meaning_en") or ""
    if men_field and men_field in note and meaning_en.strip():
        note[men_field] = f"<div>{html.escape(meaning_en.strip())}</div>"

    ex_en_field = fmap.get("example_en") or ""
    if ex_en_field and ex_en_field in note:
        note[ex_en_field] = example_en.strip()

    ex_cn_field = fmap.get("example_cn") or ""
    if ex_cn_field and ex_cn_field in note:
        note[ex_cn_field] = example_cn.strip()

    col.add_note(note, did)
    if out_note_info is not None:
        out_note_info.update(
            {
                "nid": int(note.id),
                "word": clean_word,
                "lang": eff_lang,
                "au_field": au_field,
                "w_field": w_field,
                "is_custom_rich": is_custom_rich,
                "short_deck": short_deck,
            }
        )

    if audio_tag:
        return True, i18n.tr("qa_added_audio", w=clean_word, deck=short_deck)
    return True, i18n.tr("qa_added_tts", w=clean_word, deck=short_deck)


def _backfill_audio_async(mw_ref: Any, note_info: dict[str, Any]) -> None:
    """Download pronunciation in a daemon thread and attach it to the saved note on main thread."""
    if mw_ref is None or getattr(mw_ref, "col", None) is None:
        return
    taskman = getattr(mw_ref, "taskman", None)
    if taskman is None or not hasattr(taskman, "run_on_main"):
        return
    try:
        source_col = mw_ref.col
        media_dir = source_col.media.dir()
    except Exception:
        return
    nid = int(note_info.get("nid") or 0)
    clean_word = str(note_info.get("word") or "").strip()
    eff_lang = str(note_info.get("lang") or "en")
    au_field = str(note_info.get("au_field") or "")
    w_field = str(note_info.get("w_field") or "")
    is_custom_rich = bool(note_info.get("is_custom_rich"))
    if nid <= 0 or not clean_word:
        return

    def _apply(audio_tag: str) -> None:
        if not audio_tag:
            return
        cur_col = getattr(mw_ref, "col", None)
        if cur_col is not source_col:
            return
        try:
            note = cur_col.get_note(nid)
            if not w_field or w_field not in note or str(note[w_field]).strip() != clean_word:
                return
            changed = False
            if au_field and au_field in note and not str(note[au_field] or "").strip():
                note[au_field] = audio_tag
                changed = True
            elif (
                not au_field
                and w_field
                and w_field in note
                and not is_custom_rich
                and "[sound:" not in str(note[w_field] or "")
            ):
                note[w_field] = f"{clean_word} {audio_tag}"
                changed = True
            if changed:
                cur_col.update_note(note)
        except Exception:
            pass

    def _worker() -> None:
        try:
            tag = download_word_audio(clean_word, media_dir, lang=eff_lang)
        except Exception:
            tag = ""
        if tag:
            try:
                taskman.run_on_main(lambda t=tag: _apply(t))
            except Exception:
                pass

    threading.Thread(target=_worker, daemon=True).start()


def build_quick_add_dialog(
    parent: Any = None,
    on_saved_cb: Callable[[], None] | None = None,
    cfg: dict[str, Any] | None = None,
) -> QDialog:
    """Create cohesive Light/Dark quick-add vocabulary QDialog with 1-click online lookup."""
    dlg = QDialog(parent or mw)
    target_lbl = i18n.tr("role_vocab_default")
    plan_tl = str((cfg or {}).get("plan_target_lang") or "").strip().lower()
    default_lang = plan_tl if plan_tl in languages.SUPPORTED_LANGS else "en"
    if mw is not None and getattr(mw, "col", None) is not None:
        try:
            _, target_name = _resolve_target_vocab_deck(mw.col, cfg)
            target_lbl = deck_registry.short_deck_label(target_name)
            if target_lbl == deck_registry.FALLBACK_VOCAB_NAME and i18n.get_lang() not in ("zh_CN", "zh_TW"):
                target_lbl = i18n.tr("role_vocab_default")
            roles_qa = deck_registry.resolve_roles(mw.col, cfg)
            vocab_did_qa = int(roles_qa.get("vocab_did") or 0)
            core_did_qa = int(roles_qa.get("core_did") or 0)
            ref_did_qa = 0
            for cand_did in (vocab_did_qa, core_did_qa):
                if cand_did <= 0:
                    continue
                if languages.get_deck_lang_override(cand_did):
                    ref_did_qa = cand_did
                    break
                try:
                    c_ids = [cand_did] + [int(sid) for _, sid in mw.col.decks.children(cand_did)]
                    ph = ",".join("?" for _ in c_ids)
                    row_cnt = mw.col.db.first(f"SELECT 1 FROM cards WHERE did IN ({ph}) LIMIT 1", *c_ids)
                    if row_cnt is not None:
                        ref_did_qa = cand_did
                        break
                except Exception:
                    pass
            if ref_did_qa > 0:
                default_lang = languages.detect_deck_language(mw.col, ref_did_qa)
        except Exception:
            pass
    dlg.setWindowTitle(f"{i18n.tr('qa_title')} · {target_lbl}")
    dlg.setMinimumWidth(480)
    dlg.resize(520, 430)
    if i18n.is_rtl():
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    app_theme.apply_dialog_theme(dlg)

    root = QVBoxLayout(dlg)
    root.setContentsMargins(20, 18, 20, 16)
    root.setSpacing(12)

    title_lbl = QLabel(i18n.tr("qa_title"), dlg)
    title_lbl.setObjectName("sqDlgTitle")
    root.addWidget(title_lbl)

    intro = QLabel(i18n.tr("qa_intro"), dlg)
    intro.setObjectName("sqDlgSub")
    intro.setWordWrap(True)
    root.addWidget(intro)

    form_card = QFrame(dlg)
    form_card.setObjectName("sqCard")
    form = QFormLayout(form_card)
    form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
    form.setContentsMargins(16, 15, 16, 15)
    form.setHorizontalSpacing(14)
    form.setVerticalSpacing(10)

    lang_combo = app_theme.tune_combo(QComboBox(form_card), min_chars=10)
    l_idx = 0
    for idx, lk in enumerate(languages.SUPPORTED_LANGS):
        lm = languages.get_lang_meta(lk)
        lang_combo.addItem(f"{lm['name']} ({lk.upper()})", lk)
        if lk == default_lang:
            l_idx = idx
    lang_combo.setCurrentIndex(l_idx)

    word_row = QHBoxLayout()
    word_row.setSpacing(8)
    word_edit = QLineEdit(form_card)
    word_edit.setClearButtonEnabled(True)
    word_edit.setPlaceholderText(i18n.tr("qa_ph_word"))
    lookup_btn = QPushButton(app_theme.qt_text(i18n.tr("qa_lookup")), form_card)
    lookup_btn.setObjectName("sqSoftBtn")
    lookup_btn.setMinimumHeight(34)
    lookup_btn.setAutoDefault(False)
    lookup_btn.setDefault(False)
    word_row.addWidget(word_edit, 1)
    word_row.addWidget(lookup_btn)

    meaning_edit = QLineEdit(form_card)
    meaning_edit.setPlaceholderText(i18n.tr("qa_ph_mean"))
    phonetic_edit = QLineEdit(form_card)
    phonetic_edit.setPlaceholderText(i18n.tr("qa_ph_phon"))
    meaning_en_edit = QLineEdit(form_card)
    meaning_en_edit.setPlaceholderText(i18n.tr("qa_ph_en_def"))
    ex_en_edit = QLineEdit(form_card)
    ex_en_edit.setPlaceholderText(i18n.tr("qa_ph_ex"))
    ex_cn_edit = QLineEdit(form_card)
    ex_cn_edit.setPlaceholderText(i18n.tr("qa_ph_ex_tr"))

    form.addRow(i18n.tr("qa_lbl_lang"), lang_combo)
    form.addRow(i18n.tr("qa_lbl_word"), word_row)
    form.addRow(i18n.tr("qa_lbl_mean"), meaning_edit)
    form.addRow(i18n.tr("qa_lbl_phon"), phonetic_edit)
    form.addRow(i18n.tr("qa_lbl_en_def"), meaning_en_edit)
    form.addRow(i18n.tr("qa_lbl_ex"), ex_en_edit)
    form.addRow(i18n.tr("qa_lbl_ex_tr"), ex_cn_edit)
    root.addWidget(form_card)

    status_lbl = QLabel("", dlg)
    status_lbl.setObjectName("sqDlgSub")
    status_lbl.setWordWrap(True)
    root.addWidget(status_lbl)

    btn_row = QHBoxLayout()
    btn_row.addStretch(1)
    cancel_btn = QPushButton(app_theme.qt_text(i18n.tr("common_cancel")), dlg)
    cancel_btn.setObjectName("sqGhostBtn")
    cancel_btn.setAutoDefault(False)
    cancel_btn.setDefault(False)
    qconnect(cancel_btn.clicked, dlg.reject)
    save_btn = QPushButton(app_theme.qt_text(i18n.tr("qa_save")), dlg)
    save_btn.setObjectName("sqPrimaryBtn")
    save_btn.setAutoDefault(False)
    save_btn.setDefault(False)
    btn_row.addWidget(cancel_btn)
    btn_row.addWidget(save_btn)
    root.addLayout(btn_row)

    source_collection = getattr(mw, "col", None)
    dup_confirmed = {"word": ""}
    dialog_state = {"closed": False, "looking_up": False}
    qconnect(dlg.finished, lambda _r: dialog_state.__setitem__("closed", True))

    def _apply_lookup_result(info: dict[str, str], request: tuple[str, str], on_done: Callable[[], None] | None = None) -> None:
        dialog_state["looking_up"] = False
        if dialog_state["closed"]:
            return
        lookup_btn.setEnabled(True)
        lookup_btn.setText(app_theme.qt_text(i18n.tr("qa_lookup")))

        if (word_edit.text().strip(), str(lang_combo.currentData() or "en")) != request:
            status_lbl.clear()
            return
        filled = False
        if info.get("meaning_cn") and not meaning_edit.text().strip():
            meaning_edit.setText(info["meaning_cn"])
            filled = True
        if info.get("phonetic_us") and not phonetic_edit.text().strip():
            phonetic_edit.setText(info["phonetic_us"])
            filled = True
        if info.get("meaning_en") and not meaning_en_edit.text().strip():
            meaning_en_edit.setText(info["meaning_en"])
            filled = True
        if info.get("example_en") and not ex_en_edit.text().strip():
            ex_en_edit.setText(info["example_en"])
            filled = True
        if info.get("example_cn") and not ex_cn_edit.text().strip():
            ex_cn_edit.setText(info["example_cn"])
            filled = True

        if filled:
            status_lbl.setStyleSheet(f"color: {app_theme.status_color('ok')}; font-size: 12px;")
            status_lbl.setText(i18n.tr("qa_lookup_ok"))
        else:
            status_lbl.setStyleSheet(f"color: {app_theme.status_color('warn')}; font-size: 12px;")
            status_lbl.setText(i18n.tr("qa_lookup_miss"))
        if on_done is not None:
            on_done()

    def _on_lookup(on_done: Callable[[], None] | None = None) -> None:
        w = word_edit.text().strip()
        if not w:
            status_lbl.setStyleSheet(f"color: {app_theme.status_color('err')}; font-size: 12px;")
            status_lbl.setText(i18n.tr("qa_err_empty_lookup"))
            word_edit.setFocus()
            return
        detected = languages.detect_text_language(w)
        if detected:
            d_idx = lang_combo.findData(detected)
            if d_idx >= 0:
                lang_combo.setCurrentIndex(d_idx)
        chosen_lang = str(lang_combo.currentData() or "en")
        if dialog_state["looking_up"]:
            return
        taskman = getattr(mw, "taskman", None) if mw is not None else None
        if taskman is not None and hasattr(taskman, "run_on_main"):
            dialog_state["looking_up"] = True
            lookup_btn.setEnabled(False)
            lookup_btn.setText(app_theme.qt_text(i18n.tr("qa_looking_up")))
            status_lbl.setStyleSheet(f"color: {app_theme.status_color('muted')}; font-size: 12px;")
            status_lbl.setText(i18n.tr("qa_looking_msg"))

            def _worker() -> None:
                try:
                    if __package__:
                        from . import enricher as _enr
                    else:
                        import enricher as _enr

                    info = _enr.lookup_rich_entry(w, lang=chosen_lang)
                except Exception:
                    try:
                        info = lookup_word_online(w, lang=chosen_lang)
                    except Exception:
                        info = {}
                taskman.run_on_main(lambda: _apply_lookup_result(info, (w, chosen_lang), on_done))

            threading.Thread(target=_worker, daemon=True).start()
        else:
            info = lookup_word_online(w, lang=chosen_lang)
            _apply_lookup_result(info, (w, chosen_lang), on_done)

    def _do_save_word() -> None:
        w = word_edit.text().strip()
        m = meaning_edit.text().strip()
        chosen_lang = str(lang_combo.currentData() or "en")
        if not w or not m:
            status_lbl.setStyleSheet(f"color: {app_theme.status_color('err')}; font-size: 12px;")
            status_lbl.setText(i18n.tr("qa_err_req"))
            (word_edit if not w else meaning_edit).setFocus()
            return
        if source_collection is None or getattr(mw, "col", None) is not source_collection:
            status_lbl.setStyleSheet(f"color: {app_theme.status_color('err')}; font-size: 12px;")
            status_lbl.setText(i18n.tr("qa_err_no_col"))
            return
        has_dup = deck_registry.has_existing_word(mw.col, w)
        if dup_confirmed["word"] != w.lower() and has_dup:
            dup_confirmed["word"] = w.lower()
            status_lbl.setStyleSheet(f"color: {app_theme.status_color('warn')}; font-size: 12px;")
            status_lbl.setText(i18n.tr("qa_dup_warn", w=w))
            return
        taskman = getattr(mw, "taskman", None)
        can_async = taskman is not None and hasattr(taskman, "run_on_main")
        note_info: dict[str, Any] = {}
        ok, msg = add_word_to_vocab_deck(
            mw.col,
            word=w,
            meaning_cn=m,
            example_en=ex_en_edit.text(),
            example_cn=ex_cn_edit.text(),
            phonetic_us=phonetic_edit.text(),
            meaning_en=meaning_en_edit.text(),
            fetch_audio=(not can_async),
            cfg=cfg,
            lang=chosen_lang,
            out_note_info=note_info,
        )
        if not ok:
            status_lbl.setStyleSheet(f"color: {app_theme.status_color('err')}; font-size: 12px;")
            status_lbl.setText(msg)
            return
        if can_async and note_info.get("nid"):
            if (cfg or {}).get("auto_enrich_cards", True):
                try:
                    if __package__:
                        from . import enricher as _enr
                    else:
                        import enricher as _enr

                    queued = _enr.enqueue_note_for_enrichment(
                        mw,
                        int(note_info["nid"]),
                        explicit_lang=chosen_lang,
                        on_done_cb=on_saved_cb,
                    )
                    if not queued:
                        _backfill_audio_async(mw, note_info)
                except Exception:
                    _backfill_audio_async(mw, note_info)
            else:
                _backfill_audio_async(mw, note_info)
            msg = i18n.tr("qa_added_bg", w=w, deck=note_info.get("short_deck", target_lbl))
        dlg.accept()
        app_theme.show_toast(msg, period=2400, kind="success")
        if on_saved_cb is not None:
            on_saved_cb()

    def _on_save() -> None:
        if dialog_state["looking_up"]:
            status_lbl.setStyleSheet(f"color: {app_theme.status_color('warn')}; font-size: 12px;")
            status_lbl.setText(i18n.tr("qa_wait_lookup"))
            return
        w = word_edit.text().strip()
        m = meaning_edit.text().strip()
        if w and not m:
            _on_lookup(on_done=lambda: _do_save_word() if meaning_edit.text().strip() else meaning_edit.setFocus())
            return
        _do_save_word()

    qconnect(word_edit.textEdited, lambda _text: dup_confirmed.update(word=""))
    qconnect(lookup_btn.clicked, lambda: _on_lookup())
    qconnect(word_edit.returnPressed, lambda: _on_lookup())
    qconnect(meaning_edit.returnPressed, _on_save)
    qconnect(save_btn.clicked, _on_save)
    qconnect(ex_cn_edit.returnPressed, _on_save)
    app_theme._polish_input_controls(dlg, app_theme.is_night_mode())
    dlg._sq_quick_add = {  # type: ignore[attr-defined]
        "lang_combo": lang_combo,
        "word_edit": word_edit,
        "meaning_edit": meaning_edit,
        "save_btn": save_btn,
    }
    return dlg


def open_quick_add_dialog(
    on_saved_cb: Callable[[], None] | None = None,
    cfg: dict[str, Any] | None = None,
) -> None:
    dlg = build_quick_add_dialog(on_saved_cb=on_saved_cb, cfg=cfg)
    app_theme.exec_once(dlg)
