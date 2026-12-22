"""Complete 10-language localization engine and localized Terms/Intro HTML for Antiempty Desk."""

from __future__ import annotations

import copy
import html
import json
import os
import re
import string
import threading
import urllib.parse
import urllib.request
from typing import Any, Callable

GITHUB_REPO_URL = "https://github.com/Nonnametester/Antiempty-Desk"

UI_INTERFACE_LANGS: tuple[tuple[str, str], ...] = (
    ("zh_CN", "中文（简体）"),
    ("zh_TW", "中文（繁体）"),
    ("en_US", "英文 · English"),
    ("de_DE", "德文 · Deutsch"),
    ("fr_FR", "法文 · Français"),
    ("ru_RU", "俄文 · Русский"),
    ("ja_JP", "日文 · 日本語"),
    ("ko_KR", "韩文 · 한국어"),
    ("es_ES", "西班牙文 · Español"),
    ("ar_SA", "阿拉伯文 · العربية"),
)

ALL_LANG_CODES: tuple[str, ...] = tuple(code for code, _ in UI_INTERFACE_LANGS)

UI_TO_GTX_TL: dict[str, str] = {
    "zh_CN": "zh-CN",
    "zh_TW": "zh-TW",
    "en_US": "en",
    "de_DE": "de",
    "fr_FR": "fr",
    "ru_RU": "ru",
    "ja_JP": "ja",
    "ko_KR": "ko",
    "es_ES": "es",
    "ar_SA": "ar",
}

UI_TO_BASE_LANG: dict[str, str] = {
    "zh_CN": "zh",
    "zh_TW": "zh",
    "en_US": "en",
    "de_DE": "de",
    "fr_FR": "fr",
    "ru_RU": "ru",
    "ja_JP": "ja",
    "ko_KR": "ko",
    "es_ES": "es",
    "ar_SA": "ar",
}

_active_lang: str = "zh_CN"
_study_lang: str = ""
_SYNC_IN_FLIGHT: set[str] = set()
_SYNC_LOCK = threading.Lock()


def normalize_lang(code: str | None) -> str:
    """Normalize an interface language code into one of the exact 10 supported codes."""
    raw = str(code or "").strip()
    if raw in ALL_LANG_CODES:
        return raw
    low = raw.lower().replace("-", "_")
    prefix_map = {
        "zh_cn": "zh_CN",
        "zh_hans": "zh_CN",
        "zh_tw": "zh_TW",
        "zh_hant": "zh_TW",
        "zh_hk": "zh_TW",
        "en": "en_US",
        "de": "de_DE",
        "fr": "fr_FR",
        "ru": "ru_RU",
        "ja": "ja_JP",
        "ko": "ko_KR",
        "es": "es_ES",
        "ar": "ar_SA",
    }
    for key, mapped in prefix_map.items():
        if low == key or low.startswith(key + "_"):
            return mapped
    return "zh_CN"


def get_lang() -> str:
    """Return currently active normalized UI language code."""
    return _active_lang


def set_lang(code: str | None) -> str:
    """Set active UI language code cleanly and return the normalized value."""
    global _active_lang
    _active_lang = normalize_lang(code)
    return _active_lang


def get_study_lang() -> str:
    """Return active study/gloss mother language (L1), defaulting to the active UI language."""
    return _study_lang if _study_lang in ALL_LANG_CODES else _active_lang


def set_study_lang(code: str | None) -> str:
    """Set active study/gloss mother language (L1); empty/None resets to follow UI language."""
    global _study_lang
    raw = str(code or "").strip()
    if not raw:
        _study_lang = ""
        return _active_lang
    _study_lang = normalize_lang(raw)
    return _study_lang


def ui_lang_to_base_lang(code: str | None = None) -> str:
    """Convert a 10-language UI/study locale code into its 2-letter base language code."""
    eff = normalize_lang(code) if code is not None else get_study_lang()
    return UI_TO_BASE_LANG.get(eff, "zh")


def get_lang_display_name(code: str | None = None, ui_lang: str | None = None) -> str:
    """Return a clean, active-UI-localized display name for a UI/study language code (zero CJK bleed in non-CJK UIs)."""
    eff = normalize_lang(code) if code is not None else get_study_lang()
    eff_ui = normalize_lang(ui_lang) if ui_lang is not None else _active_lang
    if eff in ("zh_CN", "zh_TW") and eff_ui in ("zh_CN", "zh_TW"):
        if eff == "zh_CN":
            return "中文（简体）" if eff_ui == "zh_CN" else "中文（簡體）"
        return "中文（繁体）" if eff_ui == "zh_CN" else "中文（繁體）"
    base = ui_lang_to_base_lang(eff)
    key = f"study_lang_{base}"
    if key in TRANSLATIONS:
        return tr(key, lang=eff_ui)
    return dict(UI_INTERFACE_LANGS).get(eff, eff)


def is_rtl(lang: str | None = None) -> bool:
    """Return True when the target UI language writes right-to-left (Arabic)."""
    eff = normalize_lang(lang) if lang is not None else _active_lang
    return eff == "ar_SA"


def _add(
    bucket: dict[str, dict[str, str]],
    key: str,
    zh_cn: str,
    zh_tw: str,
    en: str,
    de: str,
    fr: str,
    ru: str,
    ja: str,
    ko: str,
    es: str,
    ar: str,
) -> None:
    bucket[key] = {
        "zh_CN": zh_cn,
        "zh_TW": zh_tw,
        "en_US": en,
        "de_DE": de,
        "fr_FR": fr,
        "ru_RU": ru,
        "ja_JP": ja,
        "ko_KR": ko,
        "es_ES": es,
        "ar_SA": ar,
    }


def _build_translations() -> dict[str, dict[str, str]]:
    T: dict[str, dict[str, str]] = {}

    # ---- Navigation & Toolbar ----
    _add(T, "nav_home", "首页", "首頁", "Home", "Startseite", "Accueil", "Главная", "ホーム", "홈", 'Inicio', "الرئيسية")
    _add(T, "nav_home_tip", "当前在首页（点击刷新）", "目前在首頁（點擊重新整理）", "Home (click to refresh)", "Startseite (zum Aktualisieren klicken)", "Accueil (cliquer pour actualiser)", "Главная (нажмите для обновления)", "ホーム（クリックで更新）", "홈 (클릭하여 새로고침)", 'Inicio (clic para actualizar)', "الرئيسية (انقر للتحديث)")
    _add(T, "nav_back_home", "← 返回首页", "← 返回首頁", "← Home", "← Startseite", "← Accueil", "← Главная", "← ホーム", "← 홈으로", '← Inicio', "→ الرئيسية")
    _add(T, "nav_back_home_tip", "返回首页 (D)", "返回首頁 (D)", "Back to Home (D)", "Zur Startseite (D)", "Retour à l'accueil (D)", "На главную (D)", "ホームに戻る (D)", "홈으로 돌아가기 (D)", 'Volver al inicio (D)', "العودة للرئيسية (D)")
    _add(T, "nav_stats", "统计", "統計", "Stats", "Statistik", "Statistiques", "Статистика", "統計", "통계", 'Estadísticas', "الإحصائيات")
    _add(T, "nav_stats_tip", "查看学习数据总览 (T)", "檢視學習數據總覽 (T)", "Study Overview & Stats (T)", "Lernübersicht & Statistik (T)", "Aperçu et statistiques (T)", "Обзор обучения и статистика (T)", "学習概要と統計 (T)", "학습 통계 보기 (T)", 'Resumen de estudio y estadísticas (T)', "نظرة عامة على الدراسة (T)")
    _add(T, "nav_sync", "同步", "同步", "Sync", "Sync", "Synchro", "Синхр.", "同期", "동기화", 'Sincronizar', "مزامنة")
    _add(T, "nav_sync_tip", "手动同步云端数据 / 登录 Anki 账号 (Y)", "手動同步雲端資料 / 登入 Anki 帳號 (Y)", "Manual Cloud Sync / Sign In (Y)", "Manuelle Synchronisation / Anmelden (Y)", "Synchro manuelle / Connexion (Y)", "Ручная синхронизация / Вход (Y)", "手動同期 / アカウントログイン (Y)", "수동 클라우드 동기화 / 로그인 (Y)", 'Sincronización manual / Iniciar sesión (Y)', "مزامنة يدوية / تسجيل الدخول (Y)")
    _add(T, "nav_settings", "设置", "設定", "Settings", "Einstellungen", "Paramètres", "Настройки", "設定", "설정", 'Ajustes', "الإعدادات")
    _add(T, "nav_settings_tip", "打开 Antiempty Desk 设置 (Ctrl+P)", "開啟 Antiempty Desk 設定 (Ctrl+P)", "Open Antiempty Desk Settings (Ctrl+P)", "Antiempty Desk Einstellungen öffnen (Ctrl+P)", "Ouvrir les paramètres (Ctrl+P)", "Открыть настройки Antiempty Desk (Ctrl+P)", "Antiempty Desk 設定を開く (Ctrl+P)", "Antiempty Desk 설정 열기 (Ctrl+P)", 'Abrir ajustes de Antiempty Desk (Ctrl+P)', "فتح إعدادات Antiempty Desk (Ctrl+P)")
    _add(T, "bottom_manage_decks", "词库管理", "詞庫管理", "Decks", "Stapel", "Paquets", "Колоды", "デッキ", "덱 관리", 'Mazos', "المجموعات")
    _add(T, "bottom_collapse", "收起 ◂", "收合 ◂", "Hide ◂", "Ausblenden ◂", "Masquer ◂", "Скрыть ◂", "閉じる ◂", "접기 ◂", 'Ocultar ◂', "إخفاء ▸")
    _add(T, "common_close", "关闭", "關閉", "Close", "Schließen", "Fermer", "Закрыть", "閉じる", "닫기", 'Cerrar', "إغلاق")
    _add(T, "common_cancel", "取消", "取消", "Cancel", "Abbrechen", "Annuler", "Отмена", "キャンセル", "취소", 'Cancelar', "إلغاء")
    _add(T, "common_save", "保存并生效", "儲存並生效", "Save", "Speichern", "Enregistrer", "Сохранить", "保存して適用", "저장 및 적용", 'Guardar', "حفظ وتطبيق")
    _add(T, "common_back", "上一步", "上一步", "Back", "Zurück", "Précédent", "Назад", "戻る", "이전", 'Atrás', "السابق")
    _add(T, "common_next", "下一步", "下一步", "Next", "Weiter", "Suivant", "Далее", "次へ", "다음", 'Siguiente', "التالي")
    _add(T, "common_skip", "跳过", "跳過", "Skip", "Überspringen", "Passer", "Пропустить", "スキップ", "건너뛰기", 'Omitir', "تخطي")

    # ---- Modes ----
    _add(T, "mode_syllable_short", "音节", "音節", "Syllable", "Silben", "Syllabes", "Слоги", "音節", "음절", 'Sílabas', "مقاطع")
    _add(T, "mode_syllable_name", "音节拼写", "音節拼寫", "Syllable Spelling", "Silbenschreibweise", "Orthographe par syllabes", "По слогам", "音節スペル", "음절 철자", 'Ortografía por sílabas', "تهجئة بالمقاطع")
    _add(T, "mode_syllable_opt", "音节拼写", "音節拼寫", "Syllable Spelling", "Silbenschreibweise", "Orthographe par syllabes", "По слогам", "音節スペル", "음절 철자", 'Ortografía por sílabas', "تهجئة بالمقاطع")
    _add(T, "mode_syllable_desc", "听音分段拼写，逐步记住词形", "聽音分段拼寫，逐步記住詞形", "Listen and spell one syllable at a time", "Hören und Silbe für Silbe schreiben", "Écoutez et écrivez syllabe par syllabe", "Слушайте и пишите по слогам", "音声を聞いて音節ごとに入力", "소리를 듣고 음절별로 입력", "Escucha y escribe por sílabas", "استمع واكتب مقطعًا تلو الآخر")

    _add(T, "mode_context_short", "语境", "語境", "Context", "Kontext", "Contexte", "Контекст", "穴埋め", "문맥", "Contexto", "السياق")
    _add(T, "mode_context_name", "语境填空", "語境填空", "Fill the gap", "Lückentext", "Texte à trous", "Вставить слово", "穴埋め問題", "빈칸 채우기", "Completar huecos", "ملء الفراغ")
    _add(T, "mode_context_opt", "语境填空", "語境填空", "Fill the gap", "Lückentext", "Texte à trous", "Вставить слово", "穴埋め問題", "빈칸 채우기", "Completar huecos", "ملء الفراغ")
    _add(T, "mode_context_desc", "根据例句填写原词。没有合适的例句时改用音节拼写。", "依例句填入原詞。無例句時改用音節拼寫。", "Enter the missing word. Falls back to syllables without an example.", "Fehlendes Wort ergänzen. Ohne Satz mit Silben üben.", "Complétez la phrase. Sans exemple, travail par syllabes.", "Вставьте слово. Без примера — по слогам.", "空欄に単語を入力。例文がなければ音節練習。", "빈칸을 채워요. 예문이 없으면 음절로 연습해요.", "Completa la frase. Sin ejemplo, practica por sílabas.", "أكمل الجملة. دون مثال تتدرب بالمقاطع.")
    _add(T, "bar_new", "新卡", "新卡", "New", "Neu", "Nouvelles", "Новые", "新規", "신규", "Nuevas", "جديدة")
    _add(T, "bar_learn", "学习中", "學習中", "Learning", "Lernen", "En cours", "Изучение", "学習中", "학습 중", "En curso", "قيد التعلم")
    _add(T, "bar_review", "待复习", "待複習", "Review", "Wiederholen", "À revoir", "Повтор", "復習", "복습", "Repaso", "مراجعة")
    _add(T, "bar_next", "按记忆情况评分 · 下方为预计复习间隔", "依記憶情況評分 · 下方為預計複習間隔", "Rate your recall · Time until next review", "Bewerten · Zeit bis zur Wiederholung", "Évaluez votre rappel · Délai avant révision", "Оцените ответ · Время до повторения", "自己評価・次回復習までの目安", "기억 정도 선택 · 다음 복습까지의 시간", "Valora tu respuesta · Tiempo hasta el repaso", "قيّم تذكرك · المدة حتى المراجعة التالية")
    _add(T, "context_sound", "听发音", "聽發音", "Listen", "Anhören", "Écouter", "Прослушать", "発音を聞く", "발음 듣기", "Escuchar", "استمع")
    _add(T, "round_retry", "只练本轮难词", "只練本輪難詞", "Retry tricky cards", "Schwierige wiederholen", "Revoir les difficultés", "Повторить трудные", "苦手なカードを再練習", "어려운 카드만 연습", "Repasar difíciles", "تدريب على الصعب")
    _add(T, "round_recovered", "再次答对 {n} 张", "再次答對 {n} 張", "Recovered: {n}", "Nachgeholt: {n}", "Réussies ensuite : {n}", "Исправлено: {n}", "再挑戦で正解 {n} 枚", "재도전 정답 {n}장", "Recuperadas: {n}", "إجابات مصححة: {n}")
    _add(T, "session_n", "本轮已评 {n} 张", "本輪已評 {n} 張", "Rated this session: {n}", "Bewertet: {n}", "Cartes notées : {n}", "Оценено: {n}", "今回の評価 {n} 枚", "이번 평가 {n}장", "Evaluadas: {n}", "تم تقييم {n}")
    _add(T, "session_tip", "建议练习", "建議練習", "Try", "Empfehlung", "À essayer", "Попробуйте", "おすすめ", "추천", "Prueba", "جرّب")
    _add(T, "err_drop", "漏拼", "漏拼", "Missing", "Fehlend", "Omission", "Пропуск", "文字不足", "누락", "Omisión", "نقص")
    _add(T, "err_add", "多拼", "多拼", "Extra", "Zu viel", "En trop", "Лишнее", "余分", "추가", "Sobra", "زيادة")
    _add(T, "err_swap", "字母换位", "字母換位", "Swapped", "Vertauscht", "Inversion", "Перестановка", "順序違い", "순서 오류", "Inversión", "تبديل")
    _add(T, "err_sub", "错拼", "錯拼", "Substitution", "Ersetzt", "Substitution", "Замена", "置換", "대체", "Sustitución", "استبدال")
    _add(T, "err_listen", "听辨待加强", "聽辨待加強", "Listening", "Hören", "Écoute", "Аудирование", "聞き取り", "듣기", "Escucha", "استماع")
    _add(T, "history_corrections", "已存拼写提交中经提示或纠正通过 · 7 天 {week} · 30 天 {month}", "已存拼寫提交中經提示或訂正通過 · 7 天 {week} · 30 天 {month}", "Saved spelling submissions with help or corrections · 7 days {week} · 30 days {month}", "Gespeicherte Schreibversuche mit Hilfe oder Korrektur · 7 Tage {week} · 30 Tage {month}", "Réponses écrites enregistrées avec aide ou correction · 7 jours {week} · 30 jours {month}", "Записанные ответы по правописанию с подсказкой или исправлением · 7 дней {week} · 30 дней {month}", "保存した綴りの回答のうちヒント・訂正あり · 7日 {week} · 30日 {month}", "저장된 철자 답안 중 힌트 사용 또는 수정 · 7일 {week} · 30일 {month}", "Respuestas de ortografía guardadas con ayuda o corrección · 7 días {week} · 30 días {month}", "إجابات الإملاء المحفوظة بمساعدة أو تصحيح · ٧ أيام {week} · ٣٠ يومًا {month}")
    _add(T, "history_sparse", "样本不足", "樣本不足", "Too few samples", "Zu wenige Daten", "Données insuffisantes", "Мало данных", "データ不足", "표본 부족", "Pocos datos", "بيانات غير كافية")
    _add(T, "err_confuse", "易混词", "易混詞", "Similar words", "Verwechslung", "Confusion", "Похожие слова", "混同語", "혼동 단어", "Confusión", "التباس")
    _add(T, "mode_blind_short", "盲拼", "盲拼", "Dictation", "Diktat", "Dictée", "Диктант", "ディクテ", "받아쓰기", 'Dictado', "إملاء")
    _add(T, "mode_blind_name", "纯盲拼", "純盲拼", "Blind Dictation", "Blind-Diktat", "Dictée aveugle", "Слепой диктант", "ブラインド綴り", "블라인드 받아쓰기", 'Dictado a ciegas', "إملاء أعمى")
    _add(T, "mode_blind_opt", "纯盲拼听写（进阶）", "純盲拼聽寫（進階）", "Blind Dictation (Adv.)", "Blind-Diktat (Fortg.)", "Dictée aveugle (Avancé)", "Слепой диктант (Продв.)", "ブラインド綴り（上級）", "블라인드 받아쓰기 (심화)", 'Dictado a ciegas (Avanz.)', "إملاء أعمى (متقدم)")
    _add(T, "mode_blind_desc", "错词回炉 / 深度验收 · 隐藏提示纯听写", "錯詞回爐 / 深度驗收 · 隱藏提示純聽寫", "Deep recall · Spell from audio without tiles", "Ohne Silbenhilfe rein nach Gehör schreiben", "Écrire uniquement à l'écoute sans aide", "Ввод слова на слух без подсказок", "音声のみで完全な綴りを入力", "힌트 없이 소리만 듣고 철자 입력", 'Recuerdo profundo · Escribe solo con audio sin pistas', "التهجئة من الصوت دون تلميحات")

    _add(T, "mode_shadow_short", "跟打", "跟打", "Shadow", "Nachschr.", "Copie", "Набор", "模写", "따라치기", 'Copia', "نسخ")
    _add(T, "mode_shadow_name", "看词跟打", "看詞跟打", "Visual Copy", "Sicht-Schreiben", "Copie guidée", "Списывание", "見て入力", "보고 따라치기", 'Copia guiada', "نسخ مرئي")
    _add(T, "mode_shadow_opt", "看词音节跟打（入门）", "看詞音節跟打（入門）", "Visual Copy (Starter)", "Sicht-Schreiben (Basis)", "Copie guidée (Début)", "Списывание (Нач.)", "見て入力（入門）", "보고 따라치기 (입문)", 'Copia guiada (Básico)', "نسخ مرئي (مبتدئ)")
    _add(T, "mode_shadow_desc", "长难词入门 · 对照原词逐音节建立手感", "長難詞入門 · 對照原詞逐音節建立手感", "Starter · Trace word by syllables", "Einstieg · Wort Silbe für Silbe mittippen", "Débutant · Recopier avec repères", "Для длинных слов · с подсказкой", "長単語入門 · 見本を見ながら練習", "긴 단어 입문 · 보며 음절 익히기", 'Principiante · Escribe siguiendo las sílabas', "للمبتدئين · التدرب برؤية الكلمة")

    _add(T, "mode_listen_short", "盲听", "盲聽", "Listen", "Hören", "Écoute", "Аудио", "リスニング", "듣기", 'Escucha', "استماع")
    _add(T, "mode_listen_name", "纯盲听", "純盲聽", "Blind Listening", "Reines Hören", "Écoute pure", "Аудирование", "ブラインド聴解", "순수 듣기", 'Escucha pura', "استماع صافي")
    _add(T, "mode_listen_opt", "纯盲听辨词（只听声音）", "純盲聽辨詞（只聽聲音）", "Blind Listening (Audio only)", "Reines Hören (Nur Audio)", "Écoute pure (Audio seul)", "Аудирование (Только звук)", "聴解のみ（音声だけ）", "순수 듣기 (소리만)", 'Escucha pura (Solo audio)', "استماع صافي (صوت فقط)")
    _add(T, "mode_listen_desc", "音频记忆 / 听口专项 · 不显示文字直接听音辨义", "音頻記憶 / 聽口專項 · 不顯示文字直接聽音辨義", "Ear training · Audio only before reveal", "Gehörtraining · Bedeutung nur per Audio", "Compréhension orale sans texte", "Тренировка слуха без текста", "文字を見ずに音だけで意味を想起", "글자 없이 소리만 듣고 뜻 떠올리기", 'Oído · Recuerda el significado solo escuchando', "تدريب السمع دون نص")

    _add(T, "mode_off_short", "极速", "極速", "Flash", "Schnell", "Rapide", "Быстро", "速読", "속독", 'Rápido', "سريع")
    _add(T, "mode_off_name", "极速听读", "極速聽讀", "Quick Flash", "Schnell-Lesen", "Lecture rapide", "Быстрый режим", "高速復習", "고속 학습", 'Lectura rápida', "قراءة سريعة")
    _add(T, "mode_off_opt", "关闭拼写（极速听读）", "關閉拼寫（極速聽讀）", "Flash Mode (Spelling off)", "Schnell-Modus (ohne Tippen)", "Lecture rapide (sans saisie)", "Быстрый режим (без ввода)", "スペルオフ（高速復習）", "철자 끄기 (고속 학습)", 'Lectura rápida (sin escribir)', "وضع القراءة السريعة (دون كتابة)")
    _add(T, "mode_off_desc", "短语 / 熟词速刷 · 关闭拼写直接阅读与听音", "短語 / 熟詞速刷 · 關閉拼寫直接閱讀與聽音", "Fast reading & listening without typing", "Schnelles Lesen & Hören ohne Tippen", "Lecture et audio rapides sans saisie", "Быстрое чтение и прослушивание", "入力なしで素早く読んで聞く", "입력 없이 빠르게 읽고 듣기", 'Repaso ágil de frases y vocabulario sin teclado', "قراءة واستماع سريع دون كتابة")

    # ---- Onboarding Wizard (4 Steps) ----
    _add(T, "onb_step_1", "1 语言", "1 語言", "1 Language", "1 Sprache", "1 Langue", "1 Язык", "1 言語", "1 언어", '1 Idioma', "1 اللغة")
    _add(T, "onb_step_2", "2 使用须知", "2 使用須知", "2 Notice", "2 Hinweise", "2 Notice", "2 Правила", "2 利用規約", "2 이용안내", '2 Aviso', "2 الإرشادات")
    _add(T, "onb_step_3", "3 个性化", "3 個人化", "3 Setup", "3 Profil", "3 Réglages", "3 Настройка", "3 カスタム", "3 맞춤설정", '3 Ajustes', "3 التخصيص")
    _add(T, "onb_step_4", "4 功能概览", "4 功能概覽", "4 Overview", "4 Überblick", "4 Aperçu", "4 Обзор", "4 機能紹介", "4 기능소개", '4 Resumen', "4 نظرة عامة")

    _add(T, "onb_p0_title", "欢迎使用 Antiempty Desk", "歡迎使用 Antiempty Desk", "Welcome to Antiempty Desk", "Willkommen bei Antiempty Desk", "Bienvenue dans Antiempty Desk", "Добро пожаловать в Antiempty Desk", "Antiempty Desk へようこそ", "Antiempty Desk에 오신 것을 환영합니다", 'Bienvenido a Antiempty Desk', "مرحبًا بك في Antiempty Desk")
    _add(T, "onb_p0_sub", "请选择您的界面语言", "請選擇您的介面語言", "Please select your interface language", "Bitte wählen Sie Ihre Oberflächensprache", "Veuillez choisir la langue de l'interface", "Выберите язык интерфейса", "表示言語を選択してください", "인터페이스 언어를 선택하세요", "Seleccione el idioma de la interfaz", "يرجى اختيار لغة الواجهة")

    _add(T, "onb_p1_title", "用户使用须知", "使用者須知", "User Notice", "Nutzungshinweis", "Avis à l'utilisateur", "Уведомление пользователя", "ご利用にあたって", "사용자 안내", "Aviso para el usuario", "إشعار المستخدم")
    _add(T, "onb_p1_sub", "请完整阅读下方使用须知以继续", "請完整閱讀下方使用須知以繼續", "Please read the notice below in full to continue", "Bitte lesen Sie den Hinweis unten vollständig, um fortzufahren", "Veuillez lire intégralement l'avis ci-dessous pour continuer", "Прочитайте уведомление ниже полностью, чтобы продолжить", "続行するには、下の注意事項を最後までお読みください", "계속하려면 아래 안내 사항을 끝까지 읽어 주세요", "Lea el aviso completo a continuación para continuar", "يرجى قراءة الإشعار أدناه بالكامل للمتابعة")
    _add(T, "onb_scroll_pending", "↓ 请先向下滚动完整阅读至底部后方可同意", "↓ 請先向下捲動完整閱讀至底部後方可同意", "↓ Scroll to the very bottom to unlock Agree & Continue", "↓ Bitte bis ganz nach unten scrollen", "↓ Faites défiler jusqu'en bas pour accepter", "↓ Прокрутите до конца, чтобы активировать кнопку", "↓ 一番下までスクロールすると同意ボタンが有効になります", "↓ 맨 아래까지 스크롤해야 동의할 수 있습니다", '↓ Desplázate hasta el final para habilitar Aceptar y continuar', "↓ قم بالتمرير إلى الأسفل لتفعيل زر الموافقة")
    _add(T, "onb_scroll_ready", "✓ 已完整阅读，可点击「同意并继续」", "✓ 已完整閱讀，可點擊「同意並繼續」", "✓ Reading complete — you may now Agree & Continue", "✓ Vollständig gelesen – Sie können fortfahren", "✓ Lecture terminée — vous pouvez continuer", "✓ Прочитано — можно нажать «Принять и продолжить»", "✓ 最後までお読みいただきました。次に進めます。", "✓ 모두 읽었습니다. 이제 계속할 수 있습니다.", '✓ Lectura completa — ya puedes pulsar «Aceptar y continuar»', "✓ تمت القراءة بالكامل — يمكنك الموافقة والمتابعة")
    _add(T, "onb_disagree_quit", "不同意并退出", "不同意並退出", "Disagree & Exit", "Ablehnen & Beenden", "Refuser et quitter", "Не согласен и выйти", "同意せず終了", "동의 안 함 (종료)", 'Rechazar y salir', "عدم الموافقة والخروج")
    _add(T, "onb_agree_continue", "同意并继续", "同意並繼續", "Agree & Continue", "Zustimmen & Weiter", "Accepter et continuer", "Принять и продолжить", "同意して次へ", "동의 및 계속", 'Aceptar y continuar', "موافقة ومتابعة")
    _add(T, "onb_close_warn", "请先完整阅读使用须知并点击同意（否则下次启动仍会提示）", "請先完整閱讀使用須知並點擊同意（否則下次啟動仍會提示）", "Please read the usage notice in full and click Agree (otherwise you'll be prompted again next launch)", "Bitte lies die Nutzungshinweise vollständig und klicke auf Zustimmen (sonst erscheint der Hinweis beim nächsten Start erneut)", "Veuillez lire entièrement les conditions d'utilisation et cliquer sur Accepter (sinon, la demande réapparaîtra au prochain lancement)", "Прочитайте правила использования полностью и нажмите «Принять» (иначе напоминание появится снова при следующем запуске)", "利用規約を最後までお読みのうえ「同意」をクリックしてください（同意しない場合、次回起動時にも再表示されます）", "이용 안내를 끝까지 읽고 동의를 클릭하세요(동의하지 않으면 다음 실행 시 다시 표시됩니다)", "Lee las condiciones de uso completas y pulsa Aceptar (de lo contrario, se volverá a mostrar en el próximo inicio)", "يرجى قراءة إشعار الاستخدام كاملاً والنقر على «موافق» (وإلا سيظهر التنبيه مجددًا عند التشغيل التالي)")

    _add(T, "onb_p2_title", "个性化初始配置", "個人化初始設定", "Personalize Your Setup", "Individuelle Einrichtung", "Configuration personnalisée", "Персональная настройка", "初期設定のカスタマイズ", "맞춤형 초기 설정", 'Configuración inicial', "تخصيص الإعداد الأولي")
    _add(T, "onb_p2_sub", "制定你的学习目标、外观偏好与期望称呼（随时可在「设置」内修改）", "設定你的學習目標、外觀偏好與期望稱呼（隨時可在「設定」內修改）", "Set your learning goals, appearance preferences, and preferred name (editable anytime in Settings)", "Lege Lernziele, Darstellung und Anrede fest (jederzeit in den Einstellungen änderbar)", "Définissez vos objectifs d'apprentissage, vos préférences d'apparence et votre appellation (modifiable à tout moment dans les Paramètres)", "Задайте цели обучения, оформление и желаемое обращение (можно изменить в «Настройках» в любой момент)", "学習目標・外観の好み・呼び名を設定します（「設定」でいつでも変更可能）", "학습 목표, 화면 설정, 원하는 호칭을 설정하세요(‘설정’에서 언제든 변경 가능)", "Define tus objetivos de aprendizaje, preferencias de apariencia y cómo quieres que te llamen (editable en Ajustes cuando quieras)", "حدّد أهداف التعلّم وتفضيلات المظهر والاسم المفضّل (يمكن تعديلها في الإعدادات في أي وقت)")
    _add(T, "onb_skip_cfg", "跳过此步", "跳過此步", "Skip Setup", "Überspringen", "Passer", "Пропустить", "スキップ", "건너뛰기", 'Omitir paso', "تخطي الإعداد")
    _add(T, "onb_cloud_note", "默认纯本地离线使用并关闭启动自动同步；顶部栏已显示「同步」，需要时可随时登录。", "預設純本機離線使用並關閉啟動自動同步；頂部列已顯示「同步」，需要時可隨時登入。", "Local-first by default with auto-sync disabled; use Sync on the top bar anytime.", "Standardmäßig lokal ohne Auto-Sync; oben steht jederzeit Sync bereit.", "Local par défaut sans synchro auto ; utilisez Synchro en haut quand vous voulez.", "По умолчанию локальный режим; кнопка «Синхр.» всегда доступна сверху.", "既定ではローカル保存・自動同期オフです。必要時に上部の同期ボタンから利用できます。", "기본은 로컬 오프라인 모드이며, 상단 동기화 버튼으로 언제든 연결할 수 있습니다.", 'Local por defecto sin sincronización automática; usa «Sincronizar» arriba cuando quieras.', "محلي افتراضيًا؛ يمكنك استخدام المزامنة في الشريط العلوي عند الحاجة.")
    _add(T, "onb_sync_btn", "登录 / 注册 Anki 同步账号", "登入 / 註冊 Anki 同步帳號", "Sign In / Register Anki Account", "Anki-Konto anmelden / registrieren", "Connexion / Inscription Anki", "Войти / Регистрация Anki", "Anki アカウント登録・ログイン", "Anki 계정 로그인 / 가입", 'Iniciar sesión / Registrar cuenta Anki', "تسجيل الدخول / حساب Anki")

    _add(T, "onb_p3_title", "核心功能与快速开始", "核心功能與快速開始", "Core Features & Quick Start", "Kernfunktionen & Schnellstart", "Fonctionnalités clés & Démarrage", "Основные функции и быстрый старт", "主な機能とクイックスタート", "핵심 기능 및 빠른 시작", 'Funciones clave e inicio rápido', "الميزات الأساسية والبدء السريع")
    _add(T, "onb_p3_sub", "从第一次认识单词，到能听懂、拼对、在句子里用出来。", "從初識單字，到聽懂、拼對並在句中運用。", "Learn to recognize, hear, spell and use words in context.", "Wörter erkennen, hören, schreiben und im Satz verwenden.", "Reconnaître, écouter, écrire et utiliser les mots en contexte.", "Узнавайте слова на слух, пишите их и применяйте в контексте.", "単語を覚え、聞き取り、書き、文の中で使う練習を。", "단어를 익히고 듣고 쓰며 문장 속에서 활용하세요.", "Reconoce, escucha, escribe y usa palabras en contexto.", "تعرّف على الكلمات واستمع إليها واكتبها واستخدمها في سياقها.")
    _add(T, "onb_feat1_t", "按目标安排每日学习", "依目標安排每日學習", "A plan that adapts", "Individueller Lernplan", "Un programme adapté", "Личный план", "目標に沿った学習", "맞춤 학습 계획", "Un plan a tu medida", "خطة تناسبك")
    _add(T, "onb_feat1_d", "设定目标和每日时间，智能练习根据进度和薄弱项选题。", "設定目標與每日時間，依進度與弱項選題。", "Your goals, time and weak skills guide daily practice.", "Ziele, Zeit und Schwächen bestimmen die Übungen.", "Vos objectifs, votre temps et vos lacunes guident les exercices.", "Задания с учётом цели, времени и слабых мест.", "目標や時間、進捗、苦手分野に合わせて出題。", "목표와 시간, 진도와 약점에 맞춰 출제해요.", "Ejercicios según tus metas, tiempo y dificultades.", "تدريب يومي حسب أهدافك ووقتك ونقاط ضعفك.")
    _add(T, "onb_feat2_t", "六种方式练听读与拼写", "六種方式練習聽讀與拼寫", "Six ways to practice", "Sechs Übungsformen", "Six modes de pratique", "Шесть видов практики", "6つの練習モード", "여섯 가지 연습", "Seis formas de practicar", "ست طرق للتدريب")
    _add(T, "onb_feat2_d", "音节拼写、盲拼、跟打、盲听、极速听读和语境填空，随时切换。", "音節拼寫、盲拼、跟打、盲聽、快速聽讀與語境填空。", "Syllables, dictation, copying, listening, flash reading and gap fills.", "Silben, Diktat, Abschreiben, Hören, Schnelllesen und Lückentext.", "Syllabes, dictée, copie, écoute, lecture rapide et texte à trous.", "Слоги, диктант, набор, аудирование, чтение и пропуски.", "音節、書き取り、入力、聞き取り、速読、穴埋めを切替。", "음절, 받아쓰기, 따라 쓰기, 듣기, 속독, 빈칸 채우기.", "Sílabas, dictado, copia, escucha, lectura rápida y huecos.", "مقاطع وإملاء ونسخ واستماع وقراءة سريعة وملء الفراغات.")
    _add(T, "onb_feat3_t", "间隔复习与能力追踪", "間隔複習與能力追蹤", "Spaced review", "Gezielt wiederholen", "Révisions espacées", "Интервальные повторы", "間隔をあけて復習", "간격 복습과 성장 기록", "Repaso espaciado", "مراجعة متباعدة")
    _add(T, "onb_feat3_d", "按记忆表现安排复习，分别追踪阅读、拼写和听力的进步。", "依記憶表現安排複習，追蹤閱讀、拼寫與聽力。", "Review on schedule and track reading, spelling and listening.", "Lernstand für Lesen, Schreiben und Hören getrennt verfolgen.", "Suivez vos progrès en lecture, orthographe et écoute.", "Следите за чтением, правописанием и аудированием.", "記憶に合わせて復習し、読解・綴り・聴力を記録。", "기억에 맞춰 복습하고 읽기, 철자, 듣기 실력을 확인해요.", "Sigue tu progreso en lectura, escritura y escucha.", "تابع تقدمك في القراءة والتهجئة والاستماع.")
    _add(T, "onb_feat4_t", "自测、考试与错词巩固", "自測、考試與錯詞鞏固", "Tests and targeted review", "Tests und Fehlertraining", "Tests et révisions ciblées", "Тесты и работа над ошибками", "テストと苦手対策", "시험과 오답 복습", "Pruebas y repaso", "اختبارات ومعالجة الأخطاء")
    _add(T, "onb_feat4_d", "从已学词和错词中抽题，对比历次成绩，集中练习难词。", "從已學詞與錯詞中抽題，比較成績並加練難詞。", "Test learned words, compare scores and revisit difficult items.", "Gelerntes testen, Ergebnisse vergleichen und Fehler üben.", "Testez vos acquis, comparez vos notes et revoyez vos erreurs.", "Проверяйте знания, сравнивайте баллы и учите трудные слова.", "習った語をテストし、成績を比べ、苦手な語を復習。", "배운 단어를 시험하고 성적을 비교하며 오답을 복습해요.", "Evalúa lo aprendido, compara notas y repasa errores.", "اختبر ما تعلمت وقارن نتائجك وراجع الكلمات الصعبة.")
    _add(T, "onb_import_cta", "立即导入词库", "立即匯入詞庫", "Import Deck Now", "Stapel importieren", "Importer un paquet", "Импортировать колоду", "単語帳をインポート", "단어장 가져오기", 'Importar mazo', "استيراد حزمة")
    _add(T, "onb_finish_cta", "进入主界面", "進入主介面", "Enter Antiempty Desk", "Hauptfenster öffnen", "Accéder à l'accueil", "Перейти к обучению", "メイン画面へ進む", "메인 화면으로", 'Entrar a Antiempty Desk', "الدخول إلى البرنامج")

    # ---- Home Hero / Empty / Deck Enhancements / Overview / Finished ----
    _add(T, "hero_welcome_title", "欢迎使用 Antiempty Desk", "歡迎使用 Antiempty Desk", "Welcome to Antiempty Desk", "Willkommen bei Antiempty Desk", "Bienvenue dans Antiempty Desk", "Добро пожаловать в Antiempty Desk", "Antiempty Desk へようこそ", "Antiempty Desk에 오신 것을 환영합니다", 'Bienvenido a Antiempty Desk', "مرحبًا بك في Antiempty Desk")
    _add(T, "hero_welcome_sub", "全球多语种智能记忆桌面端 · 支持 9 大学习语种，自动识别并转换 .apkg / Excel / CSV / Word / PDF / Markdown 词库", "全球多語種智慧記憶桌面端 · 支援 9 大學習語種，自動識別並轉換 .apkg / Excel / CSV / Word / PDF / Markdown 詞庫", "Global multi-language FSRS desk · 9 study languages · Auto-imports .apkg, Excel, CSV, Word, PDF & Markdown", "Globale FSRS-Lernapp · 9 Sprachen · Importiert .apkg, Excel, CSV, Word, PDF & Markdown automatisch", "App FSRS multilingue · 9 langues · Import auto de .apkg, Excel, CSV, Word, PDF et Markdown", "Глобальное обучение языкам · 9 языков · Автоимпорт .apkg, Excel, CSV, Word, PDF и Markdown", "9言語対応スマート学習 · .apkg / Excel / CSV / Word / PDF / Markdown を自動変換取込", "9개 언어 글로벌 학습 · .apkg / Excel / CSV / Word / PDF / Markdown 자동 변환 가져오기", 'App multilingüe FSRS · 9 idiomas · Autoimporta .apkg, Excel, CSV, Word, PDF y Markdown', "تطبيق تعلم لغات ذكي · 9 لغات · استيراد تلقائي لـ .apkg وExcel وCSV وWord وPDF وMarkdown")
    _add(T, "btn_import_apkg", "导入词库", "匯入詞庫", "Import Deck", "Stapel importieren", "Importer un paquet", "Импорт колоды", "単語帳を取込", "단어장 가져오기", 'Importar mazo', "استيراد مجموعة")
    _add(T, "btn_manual_quick_add", "手动记生词", "手動記生詞", "Quick Add Word", "Wort hinzufügen", "Ajouter un mot", "Добавить слово", "単語を手動追加", "단어 직접 추가", 'Añadir palabra', "إضافة كلمة يدويًا")
    _add(T, "welcome_s1_t", "导入词库", "匯入詞庫", "Import Decks", "Stapel importieren", "Importer des paquets", "Импорт колод", "単語帳の取込", "단어장 가져오기", 'Importar mazos', "استيراد المجموعات")
    _add(T, "welcome_s1_d", "支持 .apkg 及 Excel / CSV / Word / PDF / Markdown 自动识别转换", "支援 .apkg 及 Excel / CSV / Word / PDF / Markdown 自動識別轉換", "Supports .apkg plus auto-conversion from Excel, CSV, Word, PDF & Markdown", "Unterstützt .apkg sowie automatische Konvertierung von Excel, CSV, Word, PDF & Markdown", "Prend en charge .apkg et convertit automatiquement Excel, CSV, Word, PDF et Markdown", "Поддержка .apkg и автоконвертация Excel, CSV, Word, PDF и Markdown", ".apkg に加え Excel / CSV / Word / PDF / Markdown を自動変換", ".apkg 및 Excel / CSV / Word / PDF / Markdown 자동 변환 지원", 'Compatible con .apkg y conversión automática de Excel, CSV, Word, PDF y Markdown', "يدعم .apkg والتحويل التلقائي من Excel وCSV وWord وPDF وMarkdown")
    _add(T, "welcome_s2_t", "六种方式练听读与拼写", "六種方式練習聽讀與拼寫", "Six ways to practice", "Sechs Übungsformen", "Six modes de pratique", "Шесть видов практики", "6つの練習モード", "여섯 가지 연습", "Seis formas de practicar", "ست طرق للتدريب")
    _add(T, "welcome_s2_d", "音节拼写、盲拼、跟打、盲听、极速听读和语境填空，随时切换。", "音節拼寫、盲拼、跟打、盲聽、快速聽讀與語境填空。", "Syllables, dictation, copying, listening, flash reading and gap fills.", "Silben, Diktat, Abschreiben, Hören, Schnelllesen und Lückentext.", "Syllabes, dictée, copie, écoute, lecture rapide et texte à trous.", "Слоги, диктант, набор, аудирование, чтение и пропуски.", "音節、書き取り、入力、聞き取り、速読、穴埋めを切替。", "음절, 받아쓰기, 따라 쓰기, 듣기, 속독, 빈칸 채우기.", "Sílabas, dictado, copia, escucha, lectura rápida y huecos.", "مقاطع وإملاء ونسخ واستماع وقراءة سريعة وملء الفراغات.")
    _add(T, "welcome_s3_t", "FSRS 联动", "FSRS 聯動", "FSRS Powered", "FSRS-Steuerung", "Moteur FSRS", "На базе FSRS", "FSRS 連動", "FSRS 연동", 'Motor FSRS', "مدعوم بـ FSRS")
    _add(T, "welcome_s3_d", "三维掌握度实时追踪，错词自测自动补强", "三維掌握度即時追蹤，錯詞自測自動補強", "3D skill tracking & adaptive mistake checkups", "3D-Profil & automatische Fehlerverstärkung", "Suivi 3D des compétences et révision des erreurs", "3D-профиль навыков и тесты по ошибкам", "3次元習熟度と弱点の自動補強テスト", "3차원 숙련도 추적 및 오답 테스트 보강", 'Seguimiento 3D y refuerzo automático de errores', "تتبع ثلاثي الأبعاد للمهارات واختبارات")

    _add(T, "hero_today_study", "学习清单", "學習清單", "Study List", "Lernliste", "Liste d'étude", "Список для изучения", "学習リスト", "학습 목록", "Lista de estudio", "قائمة الدراسة")
    _add(T, "hero_today_sub_due", "{sub_part}今日还剩 {due} 词", "{sub_part}今日還剩 {due} 詞", "{sub_part}{due} remaining today", "{sub_part}Heute noch {due}", "{sub_part}Encore {due} aujourd’hui", "{sub_part}На сегодня осталось {due}", "{sub_part}今日は残り{due}語", "{sub_part}오늘 {due}개 남음", "{sub_part}Quedan {due} hoy", "{sub_part}متبقّي اليوم {due}")
    _add(T, "hero_today_sub_paused_note", "（另有 {rem} 词在暂停的临时练习中）", "（另有 {rem} 詞在暫停的臨時練習中）", " ({rem} more in paused practice)", " ({rem} weitere in pausierter Übung)", " ({rem} autres en pratique en pause)", " (ещё {rem} в приостановленной практике)", "（他に一時停止中の練習 {rem} 語）", " (일시정지된 임시 학습 {rem}개 별도)", " ({rem} más en práctica en pausa)", " (و{rem} أخرى في التدريب المتوقف مؤقتاً)")
    _add(T, "hero_paused_only_sub", "常规队列暂无待学，另有 {rem} 词在暂停的临时练习中", "常規佇列暫無待學，另有 {rem} 詞在暫停的臨時練習中", "No regular cards due right now; {rem} cards are in paused practice", "Derzeit keine regulären Karten fällig; {rem} Karten in pausierter Übung", "Aucune carte régulière due pour l’instant ; {rem} cartes en pratique en pause", "Обычных карточек к повторению нет; {rem} в приостановленной практике", "通常キューに予定なし。一時停止中の練習に {rem} 語あります", "정규 대기열 없음 · 일시정지된 임시 학습 {rem}개 남음", "Sin tarjetas regulares pendientes; hay {rem} en práctica en pausa", "لا بطاقات عادية مستحقة الآن؛ توجد {rem} بطاقات في التدريب المتوقف")
    _add(T, "hero_done_title", "今日计划已完成", "今日計畫已完成", "Today's Plan Complete", "Tagesziel erreicht", "Objectif du jour atteint", "План на сегодня выполнен", "今日の目標を達成", "오늘의 계획 완료", 'Plan de hoy completado', "اكتملت خطة اليوم")
    _add(T, "hero_done_mistakes", "推荐用「盲拼」回炉 {cnt} 个错词，或点右上角「自测」检验", "推薦用「盲拼」回爐 {cnt} 個錯詞，或點右上角「自測」檢驗", "Drill {cnt} mistakes with Dictation, or try a quick Self-Test", "{cnt} Fehler per Diktat üben oder Selbsttest starten", "Révisez {cnt} erreurs en dictée ou lancez un test", "Закрепите {cnt} ошибок диктантом или пройдите тест", "「ブラインド綴り」で {cnt} 個の間違いを復習、または自己テストへ", "받아쓰기로 오답 {cnt}개 복습 또는 자가 테스트 진행", 'Repasa {cnt} errores en Dictado o realiza un Autotest', "راجع {cnt} أخطاء بالإملاء أو ابدأ اختبارًا ذاتيًا")
    _add(T, "hero_done_tomorrow", "明日待复习 {cnt} 词，可用「盲听」提前分担一点或按组练", "明日待複習 {cnt} 詞，可用「盲聽」提前分擔一點或按組練", "{cnt} due tomorrow — lighten load via Ahead Review or Groups", "Morgen {cnt} fällig — vorgezogen oder gruppenweise üben", "{cnt} demain — révision anticipée ou par groupes possible", "Завтра {cnt} слов — можно заранее повторить или по группам", "明日 {cnt} 語予定 · 前倒し復習やグループ練習で負担軽減できます", "내일 복습 예정 {cnt}단어 · 선행 복습 또는 그룹 학습 추천", 'Mañana vencen {cnt} — aligera con Repaso anticipado o Grupos', "{cnt} مراجعة غدًا — يمكنك المراجعة المبكرة أو حسب المجموعات")
    _add(T, "hero_done_idle", "可随时按组加练，或点右上角「自测」做抽测与词汇量筛查", "可隨時按組加練，或點右上角「自測」做抽測與詞彙量篩查", "Practice any 20-word group or check your vocabulary size anytime", "Gruppen frei üben oder jederzeit einen Wortschatztest machen", "Entraînez-vous par groupes ou passez un test à tout moment", "Практикуйтесь по группам или проверьте словарный запас", "グループ別練習やテスト・語彙数診断をいつでも実行できます", "언제든 그룹 연습이나 자가 테스트·어휘량 측정을 해보세요", 'Practica por grupos de 20 o mide tu vocabulario cuando quieras', "تدرّب حسب المجموعات أو اختبر مفرداتك في أي وقت")

    _add(T, "hero_btn_quick_add", "记生词", "記生詞", "Add Word", "Neues Wort", "Ajouter", "Добавить", "単語追加", "단어 추가", 'Añadir', "إضافة كلمة")
    _add(T, "hero_btn_mistakes", "错词", "錯詞", "Mistakes", "Fehler", "Erreurs", "Ошибки", "苦手語", "오답노트", 'Errores', "الأخطاء")
    _add(T, "hero_btn_quiz", "自测", "自測", "Quiz", "Test", "Quiz", "Тест", "テスト", "테스트", 'Autotest', "اختبار")
    _add(T, "hero_btn_exam", "考试", "考試", "Exam", "Prüfung", "Examen", "Экзамен", "試験", "시험", 'Examen', "امتحان")
    _add(T, "hero_cta_start", "开始今日学习 ({n})", "開始今日學習 ({n})", "Start Studying ({n})", "Jetzt lernen ({n})", "Commencer ({n})", "Начать ({n})", "今日の学習を開始 ({n})", "오늘 학습 시작 ({n})", 'Estudiar hoy ({n})', "ابدأ الدراسة ({n})")
    _add(T, "hero_cta_ahead", "提前复习 ({n})", "提前複習 ({n})", "Review Ahead ({n})", "Vorziehen ({n})", "Révision anticipée ({n})", "Заранее ({n})", "前倒し復習 ({n})", "선행 복습 ({n})", 'Repasar antes ({n})', "مراجعة مبكرة ({n})")
    _add(T, "hero_cta_extend10", "加学 10 词", "加學 10 詞", "+10 New Words", "+10 Neue Wörter", "+10 Nouveaux mots", "+10 Новых слов", "+10 新規単語", "+10 새 단어", '+10 nuevas', "+10 كلمات جديدة")
    _add(T, "hero_cta_groups", "选组", "選組", "Groups", "Gruppen", "Groupes", "Группы", "グループ", "그룹", 'Grupos', "المجموعات")
    _add(T, "hero_group_tile", "第 {n} 组", "第 {n} 組", "Group {n}", "Gruppe {n}", "Groupe {n}", "Группа {n}", "第 {n} 群", "{n}그룹", 'Grupo {n}', "مجموعة {n}")
    _add(T, "hero_mode_stat_prog", "累计已练 {u} 词", "累計已練 {u} 詞", "{u} practiced total", "{u} Wörter gesamt", "{u} mots pratiqués", "Всего {u} слов", "累計 {u} 語", "누적 {u}단어", '{u} practicadas', "تم تدريب {u}")
    _add(T, "hero_mode_stat_today", "今日 {t} 词", "今日 {t} 詞", "{t} today", "{t} heute", "{t} aujourd'hui", "{t} сегодня", "本日 {t} 語", "오늘 {t}단어", '{t} hoy', "{t} اليوم")
    _add(T, "hero_mode_stat_idle", "尚未在此模式练习 · 开始后独立记录进度", "尚未在此模式練習 · 開始後獨立記錄進度", "No sessions in this mode yet · Tracks independently", "Noch keine Übung in diesem Modus · Separat erfasst", "Aucune session dans ce mode · Suivi indépendant", "Пока нет записей в этом режиме · Учитывается отдельно", "このモードの記録はまだありません（個別集計）", "아직 이 모드 학습 기록 없음 (개별 추적)", 'Sin sesiones en este modo · Seguimiento independiente', "لا توجد جلسات بهذا الوضع بعد")
    _add(T, "hero_random20", "随机20词", "隨機20詞", "Random 20", "Zufällige 20", "20 aléatoires", "Случайные 20", "ランダム20語", "무작위 20단어", '20 al azar', "20 عشوائية")
    _add(T, "hero_more_ways", "更多方式…", "更多方式…", "More Options…", "Weitere Modi…", "Plus d'options…", "Ещё варианты…", "詳細オプション…", "더 보기…", 'Más opciones…', "خيارات أكثر…")
    _add(T, "practice_pending", "已有未完成的练习，请先继续或收起它。", "已有未完成的練習，請先繼續或收合。", "Resume or close the unfinished practice first.", "Zuerst die laufende Übung fortsetzen oder beenden.", "Reprenez ou terminez la séance en cours.", "Сначала продолжите или завершите прошлое занятие.", "前回の練習を再開するか終了してください。", "이전 연습을 계속하거나 종료해 주세요.", "Continúa o cierra la práctica pendiente.", "تابع التدريب السابق أو أنهِه أولًا.")
    _add(T, "practice_close", "还剩 {n} 张卡。收起后将归还词库，保留已完成的学习记录。", "還有 {n} 張卡。收合後會歸還詞庫並保留學習記錄。", "Return {n} remaining cards to their decks? Completed work is kept.", "{n} Karten zurücklegen? Der Lernverlauf bleibt erhalten.", "Renvoyer les {n} cartes restantes à leurs paquets ? L’historique est conservé.", "Вернуть оставшиеся карточки ({n}) в колоды? История сохранится.", "残り{n}枚を元に戻しますか？学習記録は残ります。", "남은 카드 {n}개를 돌려보낼까요? 학습 기록은 유지됩니다.", "¿Devolver las {n} tarjetas restantes? Se mantiene el historial.", "هل تريد إعادة البطاقات المتبقية ({n})؟ سيُحفظ السجل.")
    _add(T, "hero_resume_rem", "上次练习还剩 {rem} 词未完成", "上次練習還剩 {rem} 詞未完成", "{rem} cards left from last session", "Noch {rem} Karten aus letzter Übung übrig", "{rem} cartes restantes de la dernière session", "Осталось {rem} слов с прошлой сессии", "前回の臨時練習が残り {rem} 語あります", "이전 임시 학습이 {rem}단어 남았습니다", 'Quedan {rem} tarjetas de la última práctica', "تبقى {rem} بطاقات من الجلسة السابقة")
    _add(T, "hero_resume_btn", "继续", "繼續", "Resume", "Fortsetzen", "Reprendre", "Продолжить", "再開", "이어하기", 'Continuar', "استئناف")
    _add(T, "hero_new_ver", "⬆ 新版本 v{ver}", "⬆ 新版本 v{ver}", "⬆ Update v{ver}", "⬆ Update v{ver}", "⬆ Version v{ver}", "⬆ Версия v{ver}", "⬆ 新版 v{ver}", "⬆ 새 버전 v{ver}", '⬆ Nueva v{ver}', "⬆ تحديث v{ver}")
    _add(T, "deck_paused", "暂不推新词", "暫不推新詞", "New paused", "Neu pausiert", "Nouveaux en pause", "Новые на паузе", "新規一時停止", "새 카드 일시정지", 'Nuevas en pausa', "إيقاف الجديد")
    _add(T, "deck_ops_tip", "词库操作", "詞庫操作", "Deck options", "Stapeloptionen", "Options du paquet", "Действия с колодой", "デッキ操作", "덱 옵션", 'Opciones del mazo', "خيارات المجموعة")
    _add(T, "deck_import_tip", "快捷导入词库（自动识别转换多格式）", "快捷匯入詞庫（自動識別轉換多格式）", "Quick import (auto-detects & converts formats)", "Schnellimport (erkennt & konvertiert Formate)", "Import rapide (détecte et convertit les formats)", "Быстрый импорт (автоконвертация форматов)", "単語帳をすぐ取込（多形式自動変換）", "빠른 가져오기 (다중 형식 자동 변환)", 'Importar mazo (convierte formatos automáticamente)', "استيراد سريع (تحويل تلقائي للصيغ)")

    # ---- Heatmap / Proficiency Compass ----
    _add(T, "prof_comp", "综合掌握", "綜合掌握", "Overall", "Gesamt", "Global", "Общий", "総合習熟", "종합 숙련", 'Global', "الإتقان العام")
    _add(T, "prof_read", "阅读能力", "閱讀能力", "Reading", "Lesen", "Lecture", "Чтение", "読解力", "읽기", 'Lectura', "القراءة")
    _add(T, "prof_spell", "拼写能力", "拼寫能力", "Spelling", "Schreiben", "Orthographe", "Письмо", "綴り力", "철자", 'Ortografía', "التهجئة")
    _add(T, "prof_listen", "听说能力", "聽說能力", "Listening", "Hören", "Écoute", "Аудирование", "聴解力", "듣기", 'Escucha', "الاستماع")
    _add(T, "prof_read_s", "阅读", "閱讀", "Reading", "Lesen", "Lecture", "Чтение", "読解", "읽기", 'Lectura', "القراءة")
    _add(T, "prof_spell_s", "拼写", "拼寫", "Spelling", "Schreiben", "Orthographe", "Письмо", "綴り", "철자", 'Ortografía', "التهجئة")
    _add(T, "prof_listen_s", "听说", "聽說", "Listening", "Hören", "Écoute", "Аудирование", "聴解", "듣기", 'Escucha', "الاستماع")
    _add(T, "prof_sum_gap", "已累计学习 {n} 词（综合 {comp}%）：{strong}相对较强（{sv}%），{weak}相对偏弱（{wv}%），建议优先按下方推荐步骤针对性补强。", "已累計學習 {n} 詞（綜合 {comp}%）：{strong}相對較強（{sv}%），{weak}相對偏弱（{wv}%），建議優先依下方推薦步驟針對性補強。", "{n} words studied ({comp}% overall): {strong} is strongest ({sv}%), while {weak} trails ({wv}%). Focus on the tailored steps below.", "{n} Wörter gelernt ({comp}% gesamt): {strong} ist am stärksten ({sv}%), {weak} liegt zurück ({wv}%). Nutze die gezielten Schritte unten.", "{n} mots étudiés ({comp}% global) : {strong} est votre point fort ({sv}%), tandis que {weak} reste en retrait ({wv}%). Suivez les conseils ci-dessous.", "Изучено {n} слов ({comp}% общий): {strong} сильнее ({sv}%), а {weak} отстаёт ({wv}%). Сфокусируйтесь на рекомендациях ниже.", "{n} 語を学習済み（総合 {comp}%）：{strong}は安定（{sv}%）、{weak}がやや弱め（{wv}%）です。下のおすすめ手順で補強しましょう。", "{n}단어 학습 (종합 {comp}%): {strong} 영역이 탄탄하고({sv}%), {weak} 영역이 다소 약합니다({wv}%). 아래 추천 단계로 집중 보완해 보세요.", "{n} palabras estudiadas ({comp}% global): {strong} destaca ({sv}%), mientras que {weak} va rezagada ({wv}%). Prioriza los pasos sugeridos abajo.", "تمت دراسة {n} كلمة (الإجمالي {comp}%): مهارة {strong} هي الأقوى ({sv}%) بينما تتراجع {weak} ({wv}%). ركّز على الخطوات المقترحة أدناه.")
    _add(T, "prof_sum_mild", "已累计学习 {n} 词（综合 {comp}%）：{strong}表现领先（{sv}%），{weak}略有提升空间（{wv}%），保持每日节奏并适度多练薄弱项即可。", "已累計學習 {n} 詞（綜合 {comp}%）：{strong}表現領先（{sv}%），{weak}略有提升空間（{wv}%），保持每日節奏並適度多練薄弱項即可。", "{n} words studied ({comp}% overall): {strong} leads ({sv}%) with slight room to grow in {weak} ({wv}%). Keep your daily pace and mix in extra practice.", "{n} Wörter gelernt ({comp}% gesamt): {strong} führt ({sv}%), bei {weak} ({wv}%) ist noch etwas Luft nach oben. Halte dein Tempo und übe gezielt nach.", "{n} mots étudiés ({comp}% global) : {strong} progresse bien ({sv}%) avec une légère marge en {weak} ({wv}%). Gardez ce rythme régulier.", "Изучено {n} слов ({comp}% общий): {strong} лидирует ({sv}%), в {weak} ({wv}%) есть небольшой запас роста. Сохраняйте темп и добавляйте практику.", "{n} 語を学習済み（総合 {comp}%）：{strong}がリード（{sv}%）、{weak}（{wv}%）に伸びしろがあります。日々のペースを保ちつつ少しずつ補いましょう。", "{n}단어 학습 (종합 {comp}%): {strong}({sv}%)가 앞서고 {weak}({wv}%)는 조금 더 끌어올릴 여지가 있습니다. 현재 페이스를 유지하며 가볍게 보완하세요.", "{n} palabras estudiadas ({comp}% global): {strong} va por delante ({sv}%) y {weak} ({wv}%) tiene margen de mejora. Mantén el ritmo diario y refuérzala poco a poco.", "تمت دراسة {n} كلمة (الإجمالي {comp}%): تتقدم {strong} ({sv}%) مع مجال بسيط لتحسين {weak} ({wv}%). حافظ على وتيرتك اليومية.")
    _add(T, "prof_sum_solid", "已累计学习 {n} 词（综合 {comp}%）：读、拼、听三维发展均衡且基础扎实，可逐步向高阶词库或正式验收迈进。", "已累計學習 {n} 詞（綜合 {comp}%）：讀、拼、聽三維發展均衡且基礎扎實，可逐步向高階詞庫或正式驗收邁進。", "{n} words studied ({comp}% overall): reading, spelling, and listening are well-balanced and solid—ready for advanced decks or a formal exam.", "{n} Wörter gelernt ({comp}% gesamt): Lesen, Schreiben und Hören sind stark und ausgewogen – bereit für Aufbaustapel oder eine Prüfung.", "{n} mots étudiés ({comp}% global) : lecture, orthographe et écoute sont solides et équilibrées. Prêt pour un niveau supérieur ou un examen.", "Изучено {n} слов ({comp}% общий): чтение, письмо и аудирование развиты ровно и уверенно — можно переходить к продвинутым колодам или экзамену.", "{n} 語を学習済み（総合 {comp}%）：読解・綴り・聴解がバランス良く定着しています。上級単語帳や本番テストに挑戦できます。", "{n}단어 학습 (종합 {comp}%): 읽기·철자·듣기가 균형 잡히고 탄탄합니다. 심화 단어장이나 정식 시험에 도전해 보세요.", "{n} palabras estudiadas ({comp}% global): lectura, ortografía y escucha están sólidas y equilibradas; ya puedes avanzar a mazos superiores o examen.", "تمت دراسة {n} كلمة (الإجمالي {comp}%): القراءة والتهجئة والاستماع متوازنة وقوية، وأنت جاهز للمستوى المتقدم أو الاختبار الرسمي.")
    _add(T, "prof_sum_steady", "已累计学习 {n} 词（综合 {comp}%）：读、拼、听三维同步稳步上升，继续保持当前每日学习节奏即可。", "已累計學習 {n} 詞（綜合 {comp}%）：讀、拼、聽三維同步穩步上升，繼續保持目前每日學習節奏即可。", "{n} words studied ({comp}% overall): reading, spelling, and listening are progressing evenly together. Keep up your current daily routine.", "{n} Wörter gelernt ({comp}% gesamt): Lesen, Schreiben und Hören wachsen gleichmäßig mit. Behalte deinen täglichen Lernrhythmus einfach bei.", "{n} mots étudiés ({comp}% global) : lecture, orthographe et écoute progressent harmonieusement. Continuez votre rythme quotidien.", "Изучено {n} слов ({comp}% общий): чтение, письмо и аудирование растут равномерно. Продолжайте заниматься в текущем ритме.", "{n} 語を学習済み（総合 {comp}%）：読解・綴り・聴解がバランス良く着実に伸びています。今の毎日のペースを続けましょう。", "{n}단어 학습 (종합 {comp}%): 읽기·철자·듣기가 고르게 성장하고 있습니다. 지금의 매일 학습 리듬을 꾸준히 이어가세요.", "{n} palabras estudiadas ({comp}% global): lectura, ortografía y escucha avanzan de forma equilibrada. Mantén tu rutina diaria actual.", "تمت دراسة {n} كلمة (الإجمالي {comp}%): تتطور القراءة والتهجئة والاستماع بتوازن وثبات. واصل روتينك اليومي الحالي.")
    _add(T, "prof_sum_start", "已起步学习 {n} 词（综合 {comp}%）：系统正在熟悉你的记忆节奏，坚持每日复盘后，推荐步骤会越来越贴合你的状态。", "已起步學習 {n} 詞（綜合 {comp}%）：系統正在熟悉你的記憶節奏，堅持每日複盤後，推薦步驟會越來越貼合你的狀態。", "{n} words studied ({comp}% overall): the system is learning your retention pattern—keep reviewing daily for increasingly tailored guidance.", "{n} Wörter gelernt ({comp}% gesamt): Das System lernt deinen Erinnerungsrhythmus kennen – tägliche Wiederholungen machen die Tipps noch treffender.", "{n} mots étudiés ({comp}% global) : le système apprend votre courbe de mémoire. Des révisions régulières affineront encore les recommandations.", "Изучено {n} слов ({comp}% общий): система изучает вашу кривую памяти — ежедневные повторения сделают рекомендации ещё точнее.", "{n} 語からスタート（総合 {comp}%）：システムが記憶ペースを学習中です。毎日の復習を重ねるほど提案があなたに最適化されます。", "{n}단어로 시작했습니다 (종합 {comp}%): 시스템이 학습 패턴을 파악 중입니다. 매일 복습을 이어갈수록 추천이 더 정교해집니다.", "{n} palabras iniciadas ({comp}% global): el sistema está aprendiendo tu ritmo de memoria; repasar a diario hará las sugerencias cada vez más precisas.", "بدأت بدراسة {n} كلمة (الإجمالي {comp}%): يتعرّف النظام على وتيرة تذكّرك، ومع المراجعة اليومية ستصبح التوصيات أكثر دقة لك.")
    _add(T, "heat_goal_progress", "目标与进度", "目標與進度", "Goals & Progress", "Ziele & Fortschritt", "Objectifs & Progrès", "Цели и прогресс", "目標と進捗", "목표 및 진행도", 'Metas y progreso', "الأهداف والتقدم")
    _add(T, "heat_tab_near", "近期行动", "近期行動", "This Week", "Diese Woche", "Cette semaine", "Неделя", "今週の予定", "이번 주", 'Esta semana', "هذا الأسبوع")
    _add(T, "heat_tab_guide", "推荐步骤", "推薦步驟", "Next Steps", "Empfehlungen", "Conseils", "Рекомендации", "おすすめ手順", "추천 단계", 'Pasos sugeridos', "الخطوات المقترحة")
    _add(T, "heat_tab_recent", "最近学过", "最近學過", "History", "Verlauf", "Historique", "История", "学習履歴", "최근 학습", "Historial", "السجل")
    _add(T, "heat_tab_month", "月度记录", "月度記錄", "Monthly", "Monatlich", "Mensuel", "По месяцам", "月別記録", "월별 기록", 'Mensual', "السجل الشهري")
    _add(T, "hist_tab_title", "学习历史", "學習歷史", "History", "Verlauf", "Historique", "История", "学習履歴", "학습 기록", "Historial", "سجل التعلم")
    _add(T, "hist_all_records", "全部记录", "全部紀錄", "All records", "Alle Einträge", "Tout", "Все записи", "すべての記録", "전체 기록", "Todo", "كل السجلات")
    _add(T, "hist_direct", "直接拼对", "直接拼對", "Spelled directly", "Direkt richtig", "Sans correction", "Сразу верно", "一度で正解", "바로 맞힘", "Sin corrección", "صحيح مباشرة")
    _add(T, "hist_assisted", "提示或纠正", "提示或訂正", "Help or correction", "Hilfe/Korrektur", "Aide ou correction", "Помощь/правка", "ヒント・訂正あり", "힌트 또는 수정", "Ayuda o corrección", "تلميح أو تصحيح")
    _add(T, "hist_more", "再显示 {n} 条", "再顯示 {n} 筆", "Show {n} more", "Weitere {n} anzeigen", "Afficher la suite ({n})", "Показать ещё {n}", "さらに{n}件表示", "{n}개 더 보기", "Mostrar {n} más", "عرض المزيد ({n})")
    _add(T, "hist_matches", "匹配 {n} 条，已显示 {shown} 条", "符合 {n} 筆，已顯示 {shown} 筆", "Showing {shown} of {n} matches", "{shown} von {n} Treffern angezeigt", "{shown} résultats affichés sur {n}", "Показано {shown} из {n} совпадений", "該当{n}件のうち{shown}件を表示", "검색 결과 {n}개 중 {shown}개 표시", "Se muestran {shown} de {n} coincidencias", "عرض {shown} من أصل {n} نتيجة")
    _add(T, "hist_clear_all", "清空全部历史", "清空全部歷史", "Clear all history", "Gesamten Verlauf löschen", "Effacer tout l’historique", "Очистить всю историю", "全履歴を消去", "모든 기록 삭제", "Borrar todo el historial", "مسح السجل بالكامل")
    _add(T, "hist_incomplete", "历史记录未能完整读取。为保护原文件，已停用清空。", "歷史紀錄未能完整讀取。為保護原檔，已停用清空功能。", "Some history could not be read. Clearing is disabled to protect the original file.", "Verlauf unvollständig geladen. Zum Schutz der Datei ist Löschen deaktiviert.", "Lecture incomplète. L’effacement est désactivé pour protéger le fichier.", "История прочитана не полностью. Очистка отключена для защиты файла.", "履歴をすべて読み込めませんでした。元のファイルを保護するため消去を無効にしました。", "기록을 모두 읽지 못했습니다. 원본 보호를 위해 삭제를 비활성화했습니다.", "No se pudo leer todo el historial. Se ha desactivado el borrado para proteger el archivo.", "تعذرت قراءة السجل بالكامل. تم تعطيل المسح لحماية الملف الأصلي.")
    _add(T, "hist_clear_failed", "历史记录已变化或无法写入，未清空。请重新打开历史页核对。", "歷史紀錄已變更或無法寫入，未清空。請重新開啟歷史頁確認。", "History changed or could not be saved. Nothing was cleared. Reopen History to check.", "Verlauf geändert oder nicht beschreibbar. Nichts gelöscht. Öffne den Verlauf erneut.", "Historique modifié ou inaccessible en écriture. Rien n’a été effacé. Rouvrez l’historique.", "История изменилась или недоступна для записи. Ничего не удалено. Откройте историю заново.", "履歴が変更されたか書き込めないため、消去しませんでした。履歴を開き直してください。", "기록이 변경되었거나 저장할 수 없어 삭제하지 않았습니다. 기록을 다시 열어 확인하세요.", "El historial cambió o no se pudo guardar. No se borró nada. Vuelve a abrirlo.", "تغيّر السجل أو تعذرت الكتابة إليه. لم يُمسح شيء. أعد فتح السجل للتحقق.")
    _add(T, "hist_search_ph", "搜索刚刚学过的单词、释义或词库…", "搜尋剛剛學過的單詞、釋義或詞庫…", "Search recent words, meanings, or decks…", "Zuletzt gelernte Wörter suchen…", "Rechercher dans l'historique récent…", "Поиск по недавно изученным словам…", "最近学習した単語・意味・デッキを検索…", "최근 학습한 단어·뜻·덱 검색…", "Buscar palabras, significados o mazos recientes…", "ابحث في الكلمات أو المعاني الأخيرة…")
    _add(T, "filter_no_results", "没有匹配的词条，请调整搜索或筛选条件。", "沒有符合的詞條，請調整搜尋或篩選條件。", "No matches. Try another search or filter.", "Keine Treffer. Suche oder Filter ändern.", "Aucun résultat. Modifiez la recherche ou le filtre.", "Совпадений нет. Измените запрос или фильтр.", "一致する項目がありません。検索条件を変更してください。", "일치하는 항목이 없습니다. 검색어나 필터를 바꿔 보세요.", "Sin resultados. Cambia la búsqueda o el filtro.", "لا توجد نتائج. جرّب تعديل البحث أو التصفية.")
    _add(T, "hist_empty", "暂无学习记录，背完或刷过单词后会实时记录在这里。", "暫無學習記錄，背完或刷過單詞後會即時記錄在這裡。", "No recent study logs yet. Words you study or review will appear here in real time.", "Noch kein Verlauf. Gelernte Wörter erscheinen hier in Echtzeit.", "Aucun historique récent. Les mots étudiés apparaîtront ici en temps réel.", "История пока пуста. Изученные слова будут появляться здесь в реальном времени.", "まだ学習履歴がありません。学習・復習した単語がリアルタイムで記録されます。", "아직 학습 기록이 없습니다. 학습한 단어가 실시간으로 여기에 표시됩니다.", "Sin historial todavía. Las palabras que estudies aparecerán aquí en tiempo real.", "لا يوجد سجل بعد. ستظهر الكلمات التي تدرسها هنا فورًا.")
    _add(T, "hist_view_all", "查看完整历史", "檢視完整歷史", "View Full History", "Gesamten Verlauf", "Tout l'historique", "Вся история", "全履歴を見る", "전체 기록 보기", "Ver historial completo", "عرض السجل الكامل")
    _add(T, "hist_count_sub", "实时本地保存 · 共 {n} 条记录（展示最近 {shown} 条）", "即時本機儲存 · 共 {n} 筆記錄（顯示最近 {shown} 筆）", "Saved locally in real time · {n} records (showing latest {shown})", "Lokal in Echtzeit gespeichert · {n} Einträge (neueste {shown})", "Enregistré localement en temps réel · {n} entrées ({shown} récentes)", "Сохранено локально · всего {n} записей (показаны {shown})", "ローカルにリアルタイム保存 · 計 {n} 件（最新 {shown} 件表示）", "로컬 실시간 저장 · 총 {n}건 (최근 {shown}건 표시)", "Guardado local en tiempo real · {n} registros (últimos {shown})", "محفوظ محليًا لحظيًا · {n} سجل (عرض أحدث {shown})")
    _add(T, "hist_clear_btn", "清空历史", "清空歷史", "Clear History", "Verlauf leeren", "Vider l'historique", "Очистить", "履歴をクリア", "기록 지우기", "Borrar historial", "مسح السجل")
    _add(T, "record_write_error", "本地学习记录未能保存，请检查文件和可用空间。", "本機學習紀錄未能儲存，請檢查檔案和可用空間。", "Could not save local study data. Check the files and free space.", "Lerndaten konnten nicht gespeichert werden. Dateien und freien Speicher prüfen.", "Échec de l’enregistrement local. Vérifiez les fichiers et l’espace libre.", "Не удалось сохранить данные обучения. Проверьте файлы и свободное место.", "学習記録を保存できません。ファイルと空き容量を確認してください。", "학습 기록을 저장할 수 없습니다. 파일과 여유 공간을 확인하세요.", "No se guardaron los datos de estudio. Revisa los archivos y el espacio libre.", "تعذر حفظ بيانات الدراسة. تحقّق من الملفات والمساحة المتاحة.")
    _add(T, "hist_cleared_toast", "已清空本地学习历史", "已清空本機學習歷史", "Local study history cleared", "Lernverlauf geleert", "Historique d'étude effacé", "История обучения очищена", "学習履歴をクリアしました", "학습 기록을 비웠습니다", "Historial de estudio borrado", "تم مسح سجل التعلم")
    _add(T, "hist_out_pass", "一次过", "一次過", "1st Try", "1. Versuch", "1er essai", "С 1-го раза", "一発正解", "1차 통과", "A la 1.ª", "من أول مرة")
    _add(T, "hist_out_corr", "重拼过", "重拼過", "Corrected", "Korrigiert", "Corrigé", "Исправлено", "再入力正解", "교정 완료", "Corregido", "تم التصحيح")
    _add(T, "hist_out_again", "重来", "重來", "Again", "Nochmal", "À revoir", "Снова", "もう一度", "다시", "Otra vez", "مجددًا")
    _add(T, "hist_out_hard", "困难", "困難", "Hard", "Schwer", "Difficile", "Трудно", "難しい", "어려움", "Difícil", "صعب")
    _add(T, "hist_out_good", "良好", "良好", "Good", "Gut", "Bien", "Хорошо", "普通", "좋음", "Bien", "جيد")
    _add(T, "hist_out_easy", "简单", "簡單", "Easy", "Einfach", "Facile", "Легко", "簡単", "쉬움", "Fácil", "سهل")
    _add(T, "hist_out_quiz_ok", "答对", "答對", "Correct", "Test ✓", "Test ✓", "Тест ✓", "テスト✓", "테스트✓", "Test ✓", "اختبار ✓")
    _add(T, "hist_out_quiz_err", "答错", "答錯", "Incorrect", "Test ✗", "Test ✗", "Тест ✗", "テスト✗", "테스트✗", "Test ✗", "اختبار ✗")
    _add(T, "heat_open_stats", "学习进度详情", "學習進度詳情", "Full Progress", "Details ansehen", "Détails complets", "Подробный отчёт", "学習詳細を見る", "학습 상세 보기", 'Detalles de progreso', "تفاصيل التقدم")
    _add(T, "heat_streak", "连续 <b>{n}</b> 天", "連續 <b>{n}</b> 天", "<b>{n}</b>d streak", "<b>{n}</b>T Serie", "<b>{n}</b>j suite", "Серия <b>{n}</b> дн.", "連続 <b>{n}</b> 日", "연속 <b>{n}</b>일", 'Racha <b>{n}</b> d.', "سلسلة <b>{n}</b> يوم")
    _add(T, "heat_week", "本周 <b>{a}/{t}</b> 天", "本週 <b>{a}/{t}</b> 天", "Week <b>{a}/{t}</b>d", "Woche <b>{a}/{t}</b>T", "Semaine <b>{a}/{t}</b>j", "Нед. <b>{a}/{t}</b>", "今週 <b>{a}/{t}</b> 日", "이번 주 <b>{a}/{t}</b>일", 'Sem. <b>{a}/{t}</b> d.', "الأسبوع <b>{a}/{t}</b>")
    _add(T, "heat_today_w", "今日 <b>{w}</b> 词", "今日 <b>{w}</b> 詞", "Today <b>{w}</b>", "Heute <b>{w}</b>", "Auj. <b>{w}</b>", "Сегодня <b>{w}</b>", "今日 <b>{w}</b> 語", "오늘 <b>{w}</b>단어", 'Hoy <b>{w}</b>', "اليوم <b>{w}</b>")
    _add(T, "heat_daily_label", "日常学习", "日常學習", "Daily Study", "Alltagsstudium", "Étude quotidienne", "Обычный режим", "日常学習", "일상 학습", 'Estudio diario', "دراسة يومية")
    _add(T, "heat_days_left", "距{goal} <b>{d}</b> 天", "距{goal} <b>{d}</b> 天", "{goal}: <b>{d}</b>d left", "{goal}: noch <b>{d}</b>T", "{goal} : J-{d}", "{goal}: ост. <b>{d}</b> д.", "{goal} まで <b>{d}</b> 日", "{goal} D-<b>{d}</b>", '{goal}: <b>{d}</b> d.', "متبقي <b>{d}</b> يوم لـ {goal}")
    _add(T, "heat_wk_head", "本周打卡（周一 ~ 周日）", "本週打卡（週一 ~ 週日）", "Weekly Check-in (Mon – Sun)", "Wochencheck (Mo – So)", "Suivi hebdomadaire (Lun – Dim)", "Активность за неделю (Пн–Вс)", "今週の学習（月〜日）", "이번 주 출석 (월~일)", 'Registro semanal (Lun – Dom)', "سجل الأسبوع (الإثنين - الأحد)")
    _add(T, "heat_fc_head", "未来 7 天复习预告", "未來 7 天複習預告", "7-Day Review Forecast", "7-Tage-Prognose", "Prévisions sur 7 jours", "Прогноз на 7 дней", "今後7日間の復習予定", "향후 7일 복습 예보", 'Previsión de 7 días', "توقعات المراجعة لـ 7 أيام")
    _add(T, "heat_fc_summary", "明日 {tom} · 共 {tot}", "明日 {tom} · 共 {tot}", "Tomorrow {tom} · Total {tot}", "Morgen {tom} · Gesamt {tot}", "Demain {tom} · Total {tot}", "Завтра {tom} · Всего {tot}", "明日 {tom} · 計 {tot}", "내일 {tom} · 총 {tot}", 'Mañana {tom} · Total {tot}', "غدًا {tom} · الإجمالي {tot}")
    _add(T, "heat_advice_prefix", "算法建议：", "演算法建議：", "Tip: ", "Tipp: ", "Conseil : ", "Совет: ", "提案：", "추천: ", 'Consejo: ', "نصيحة: ")
    _add(T, "heat_go_quiz", "去自测", "去自測", "Take Quiz", "Zum Test", "Faire le test", "Пройти тест", "テストへ", "테스트하기", 'Ir al test', "بدء الاختبار")

    # ---- Settings Dialog (3 Tabs) ----
    _add(T, "set_win_title", "设置", "設定", "Settings", "Einstellungen", "Paramètres", "Настройки", "設定", "설정", 'Ajustes', "الإعدادات")
    _add(T, "set_title", "系统与学习设置", "系統與學習設定", "System & Learning Settings", "System- & Lerneinstellungen", "Paramètres système et d'étude", "Настройки системы и обучения", "システム・学習設定", "시스템 및 학습 설정", 'Ajustes del sistema y estudio', "إعدادات النظام والتعلم")
    _add(T, "set_tab_train", "训练设置", "訓練設定", "Training", "Training", "Entraînement", "Тренировка", "トレーニング", "학습 설정", 'Entrenamiento', "التدريب")
    _add(T, "set_tab_goal", "目标与词库", "目標與詞庫", "Goals & Decks", "Ziele & Stapel", "Objectifs & Paquets", "Цели и колоды", "目標とデッキ", "목표 및 덱", 'Metas y mazos', "الأهداف والمجموعات")
    _add(T, "set_tab_sys", "系统与维护", "系統與維護", "System & Data", "System & Wartung", "Système & Données", "Система и данные", "システムと保守", "시스템 및 유지관리", 'Sistema y datos', "النظام والصيانة")
    _add(T, "set_mode_sec", "默认练习模式", "預設練習模式", "Default Training Mode", "Standard-Lernmodus", "Mode par défaut", "Режим по умолчанию", "既定の学習モード", "기본 학습 모드", 'Modo de entrenamiento predeterminado', "وضع التدريب الافتراضي")
    _add(T, "set_pref_sec", "训练偏好", "訓練偏好", "Study Preferences", "Lernoptionen", "Préférences d'étude", "Параметры тренировки", "学習オプション", "학습 세부 옵션", 'Preferencias de estudio', "تفضيلات الدراسة")
    _add(T, "set_weight_sec", "提前复习权重折算", "提前複習權重換算", "Early Review Weight Conversion", "Umrechnung des Frühwiederholungsgewichts", "Conversion du poids de révision anticipée", "Пересчёт веса досрочного повторения", "早期復習の重み換算", "조기 복습 가중치 환산", "Conversión del peso de repaso anticipado", "تحويل وزن المراجعة المبكرة")
    _add(T, "set_weight_lbl", "调度权重：", "調度權重：", "Scheduling Weight:", "Gewichtung:", "Pondération :", "Весовой коэф.:", "スケジュール重み：", "스케줄 가중치:", 'Ponderación:', "وزن الجدولة:")
    _add(T, "set_opt_meaning", "正面显示释义", "正面顯示釋義", "Show meaning hint on front", "Bedeutungshinweis vorn zeigen", "Afficher le sens au recto", "Показывать перевод спереди", "表面に意味ヒントを表示", "앞면에 뜻 힌트 표시", 'Mostrar significado en el anverso', "إظهار المعنى في الأمام")
    _add(T, "set_opt_correct", "拼错后强制重拼巩固", "拼錯後強制重拼鞏固", "Require correction on typo", "Nach Fehler neu tippen", "Forcer la correction", "Повторный ввод при ошибке", "ミス時に正しい綴りを再入力", "오타 시 재입력 교정", 'Exigir corrección tras error', "إعادة الكتابة عند الخطأ")
    _add(T, "set_opt_flip", "拼写全对后自动翻面", "拼寫全對後自動翻面", "Auto-flip when correct", "Bei Richtigkeit automatisch wenden", "Retourner auto si correct", "Автопереворот при успехе", "正解後に自動で裏返す", "정답 시 자동 뒤집기", 'Voltear automáticamente al acertar', "قلب تلقائي عند الإجابة الصحيحة")
    _add(T, "set_opt_sound", "键盘对错提示音", "鍵盤對錯提示音", "Typing sound feedback", "Tastatur-Feedback-Töne", "Sons de saisie", "Звуковой отклик ввода", "入力時の効果音", "타이핑 효과음", 'Sonidos de teclado', "أصوات تنبيه الكتابة")
    _add(T, "set_opt_tag_err", "拼错自动加入「拼写易错」", "拼錯自動加入「拼寫易錯」", "Auto-add typos to \"Spelling Mistakes\"", "Tippfehler automatisch zu „Rechtschreibfehler“ hinzufügen", "Ajouter automatiquement les fautes à « Fautes d'orthographe »", "Автодобавление опечаток в «Орфографические ошибки»", "誤入力は自動で「スペルミス」に追加", "오타를 자동으로 '철자 오류'에 추가", "Añadir errores tipográficos a «Errores de ortografía»", "إضافة الأخطاء الإملائية تلقائيًا إلى «أخطاء الإملاء»")
    _add(T, "set_opt_clear_err", "一次拼对移出「拼写易错」", "一次拼對移出「拼寫易錯」", "Auto-clear mistake tag on 1st try", "Fehlermarkierung bei erstem Erfolg entfernen", "Retirer le tag dès réussite", "Снимать метку при 1-й удаче", "一発正解で苦手タグを解除", "첫 시도 정답 시 오답 태그 해제", 'Quitar etiqueta de error al 1.er intento', "إزالة الوسم عند النجاح من أول مرة")
    _add(T, "set_opt_syl_back", "背面显示彩色音节", "背面顯示彩色音節", "Show colored syllables on back", "Farbige Silben hinten zeigen", "Syllabes colorées au verso", "Цветные слоги на обороте", "裏面にカラー音節を表示", "뒷면에 색상 음절 표시", 'Mostrar sílabas en color en el reverso', "إظهار المقاطع الملونة في الخلف")
    _add(T, "set_opt_fold_back", "背面默认折叠拓展内容（防滚屏）", "背面預設折疊拓展內容（防捲動）", "Fold extra sections on back", "Zusatzinfos hinten einklappen", "Replier les détails au verso", "Сворачивать доп. блоки", "裏面の詳細情報を折りたたむ", "뒷면 부가 정보 접기", 'Plegar detalles adicionales en el reverso', "طي التفاصيل الإضافية في الخلف")
    _add(T, "set_opt_accents", "宽容重音输入（匹配外文输入法）", "寬容重音輸入（匹配外文輸入法）", "Lenient accent matching", "Tolerante Akzentprüfung", "Tolérance des accents", "Терпимость к диакритике", "アクセント記号の入力を寛容判定", "악센트 기호 관대하게 판정", 'Tolerancia de acentos al escribir', "تسامح في علامات التشكيل")
    _add(T, "set_opt_heatmap", "首页显示打卡记录与倒计时", "首頁顯示打卡記錄與倒數計時", "Show check-in compass on Home", "Lernkompass auf Startseite zeigen", "Afficher le tableau de bord", "Показывать панель прогресса", "ホームに目標・進捗パネル表示", "홈에 출석 및 목표 패널 표시", 'Mostrar panel de progreso en Inicio', "إظهار لوحة التقدم في الرئيسية")
    _add(T, "set_auto_enrich", "导入词库或手动加词时，后台自动补全缺失释义、例句与真人发音", "匯入詞庫或手動加詞時，背景自動補全缺失釋義、例句與真人發音", "Auto-fill missing meanings, examples & native audio in background on import/add", "Fehlende Bedeutungen, Beispiele & Audio beim Import/Hinzufügen automatisch ergänzen", "Compléter auto sens, exemples et audio natif en arrière-plan à l'import/ajout", "Автодополнение переводов, примеров и озвучки в фоне при импорте и добавлении", "取込・単語追加時に不足する訳・例文・ネイティブ音声をバックグラウンド補完", "가져오기/단어 추가 시 누락된 뜻·예문·원어민 발음을 백그라운드 자동 보완", "Completar auto significados, ejemplos y audio nativo en segundo plano al importar/añadir", "إكمال المعاني والأمثلة والنطق الأصلي تلقائيًا في الخلفية عند الاستيراد أو الإضافة")
    _add(T, "enr_start_batch", "检测到 {n} 个新词条缺少释义/音标/例句或发音，正在后台自动补全…", "偵測到 {n} 個新詞條缺少釋義/音標/例句或發音，正在背景自動補全…", "Found {n} imported cards missing translation/example/audio — filling in background…", "{n} importierte Karten ohne Übersetzung/Beispiel/Audio – werden im Hintergrund ergänzt…", "{n} cartes importées incomplètes — enrichissement en arrière-plan…", "Найдено {n} неполных карточек — автодополнение в фоновом режиме…", "{n} 枚の取込カードに不足情報を検出 — バックグラウンドで自動補完中…", "가져온 카드 {n}장의 누락 항목 감지 — 백그라운드에서 자동 보완 중…", "Se detectaron {n} tarjetas incompletas — completando en segundo plano…", "تم اكتشاف {n} بطاقة ناقصة — جارٍ الإكمال التلقائي في الخلفية…")
    _add(T, "enr_done_batch", "后台自动补全完成：已补充 {n} 个词条（含 {h} 条真人发音）", "背景自動補全完成：已補充 {n} 個詞條（含 {h} 條真人發音）", "Background fill complete: enriched {n} cards ({h} native human recordings)", "Hintergrund-Ergänzung fertig: {n} Karten ergänzt ({h} Original-Aufnahmen)", "Enrichissement terminé : {n} cartes complétées ({h} voix natives)", "Фоновое дополнение завершено: {n} карт ({h} живых озвучек)", "バックグラウンド補完完了：{n} 枚を補充（ネイティブ真人音声 {h} 件）", "백그라운드 보완 완료: {n}장 보완 (원어민 육성 {h}건 포함)", "Completado en segundo plano: {n} tarjetas ({h} grabaciones nativas)", "اكتمل الإكمال التلقائي: تم إثراء {n} بطاقة ({h} تسجيل بشري أصلي)")
    _add(T, "enr_done_one", "已后台自动补全「{w}」的缺失词条与发音", "已背景自動補全「{w}」的缺失詞條與發音", 'Auto-filled missing details & audio for "{w}"', 'Fehlende Infos & Audio für „{w}“ ergänzt', 'Détails et audio complétés pour « {w} »', 'Данные и озвучка для «{w}» дополнены', "「{w}」の不足項目と音声を自動補完しました", "'{w}'의 누락 항목과 발음을 자동 보완했습니다", 'Se completaron los datos y el audio de «{w}»', 'تم إكمال البيانات والنطق تلقائيًا لـ «{w}»')
    _add(T, "set_manual_enrich_btn", "手动补全词库音频与释义…", "手動補全詞庫音訊與釋義…", "Manually Enrich Decks…", "Stapel manuell ergänzen…", "Enrichir les paquets manuellement…", "Дополнить колоды вручную…", "デッキを手動補完…", "덱 수동 보완…", "Completar mazos manualmente…", "إثراء المجموعات يدويًا…")
    _add(T, "dmenu_enrich", "✨ 补全缺失音频与释义…", "✨ 補全缺失音訊與釋義…", "✨ Enrich Missing Audio & Info…", "✨ Fehlende Audio & Infos ergänzen…", "✨ Compléter audio et infos…", "✨ Дополнить аудио и переводы…", "✨ 不足音声・訳を補完…", "✨ 누락 발음·뜻 보완…", "✨ Completar audio y datos…", "✨ إكمال النطق والبيانات…")
    _add(T, "enr_dlg_title", "手动补全词库音频与词条", "手動補全詞庫音訊與詞條", "Enrich Deck Audio & Entries", "Stapel-Audio & Einträge ergänzen", "Enrichir l'audio et les fiches", "Ручное дополнение аудио и карточек", "デッキ音声・項目の手動補完", "덱 발음 및 항목 수동 보완", "Completar audio y fichas de mazos", "إثراء نطق وبيانات المجموعات")
    _add(T, "enr_dlg_sub", "扫描所选词库中缺少发音、释义、音标或例句的词卡并联网补齐。", "掃描所選詞庫中缺少發音、釋義、音標或例句的詞卡，並連網補齊。", "Scan the selected deck for cards missing audio, definitions, phonetics, or example sentences, and fill them in online.", "Durchsucht das gewählte Deck nach Karten ohne Audio, Definition, Lautschrift oder Beispielsatz und ergänzt sie online.", "Analyse le paquet sélectionné pour trouver les cartes sans audio, définition, phonétique ou exemple, puis les complète en ligne.", "Сканирует выбранную колоду на карточки без аудио, определений, транскрипции или примеров и дополняет их онлайн.", "選択したデッキ内で音声・意味・発音記号・例文が欠けているカードをスキャンし、オンラインで補完します。", "선택한 덱에서 발음, 뜻, 발음 기호 또는 예문이 없는 카드를 스캔하여 온라인으로 채웁니다.", "Analiza el mazo seleccionado en busca de tarjetas sin audio, definición, transcripción fonética o ejemplos y los completa en línea.", "يفحص المجموعة المحددة بحثًا عن البطاقات التي تفتقر إلى الصوت أو التعريف أو النطق الصوتي أو الأمثلة، ثم يكملها عبر الإنترنت.")
    _add(T, "enr_dlg_scope", "选择范围：", "選擇範圍：", "Target Scope:", "Zielbereich:", "Cible :", "Область:", "対象範囲：", "대상 범위:", "Alcance:", "النطاق:")
    _add(T, "enr_dlg_all_decks", "全部词库", "全部詞庫", "All Decks", "Alle Stapel", "Tous les paquets", "Все колоды", "すべてのデッキ", "모든 덱", "Todos los mazos", "جميع المجموعات")
    _add(T, "enr_opt_audio", "补全缺失或损坏的发音资源", "補全缺失或損壞的發音資源", "Fill in missing or damaged audio resources", "Fehlende oder beschädigte Audiodateien ergänzen", "Compléter les ressources audio manquantes ou endommagées", "Дополнить отсутствующие или повреждённые аудиоресурсы", "不足または破損した音声リソースを補完", "누락되거나 손상된 발음 리소스 보완", "Completar recursos de audio faltantes o dañados", "استكمال موارد النطق المفقودة أو التالفة")
    _add(T, "enr_opt_text", "补全缺失的释义、音标与双语例句", "補全缺少的釋義、音標與雙語例句", "Fill in missing definitions, phonetics, and bilingual examples", "Fehlende Definitionen, Lautschrift und zweisprachige Beispiele ergänzen", "Compléter les définitions, la phonétique et les exemples bilingues manquants", "Дополнить недостающие определения, транскрипцию и двуязычные примеры", "不足している語義・発音記号・対訳例文を補完", "누락된 뜻풀이, 발음기호, 이중 언어 예문 보완", "Completar definiciones, transcripción fonética y ejemplos bilingües faltantes", "إكمال التعريفات والرموز الصوتية والأمثلة ثنائية اللغة الناقصة")
    _add(T, "enr_scan_summary", "已扫描 {total} 张词卡：发现 {need} 张待补全（缺音频 {aud}、缺释义 {mean}、缺例句 {ex}）", "已掃描 {total} 張詞卡：發現 {need} 張待補全（缺音訊 {aud}、缺釋義 {mean}、缺例句 {ex}）", "Scanned {total} cards: {need} need enrichment ({aud} audio, {mean} meaning, {ex} example)", "{total} Karten gescannt: {need} zu ergänzen ({aud} Audio, {mean} Bedeutung, {ex} Beispiel)", "{total} cartes analysées : {need} à enrichir ({aud} audio, {mean} sens, {ex} exemple)", "Проверено {total} карт: к дополнению {need} (аудио: {aud}, перевод: {mean}, примеры: {ex})", "{total} 枚をスキャン：補完対象 {need} 枚（音声 {aud}・訳 {mean}・例文 {ex}）", "{total}장 스캔 완료: 보완 필요 {need}장 (발음 {aud}, 뜻 {mean}, 예문 {ex})", "Escaneadas {total} tarjetas: {need} por completar ({aud} audio, {mean} significado, {ex} ejemplo)", "تم فحص {total} بطاقة: {need} تحتاج إكمال ({aud} نطق، {mean} معنى، {ex} مثال)")
    _add(T, "enr_scan_clean", "已扫描 {total} 张词卡：全部内容与发音均已完整，无需补全。", "已掃描 {total} 張詞卡：全部內容與發音均已完整，無需補全。", "Scanned {total} cards: all entries and audio are already complete!", "{total} Karten gescannt: Alle Einträge und Audiodateien sind vollständig!", "{total} cartes analysées : toutes les fiches et l'audio sont déjà complets !", "Проверено {total} карт: все карточки и озвучка уже заполнены!", "{total} 枚をスキャン：すべての項目と音声が揃っています。", "{total}장 스캔 완료: 모든 항목과 발음이 이미 완비되어 있습니다.", "Escaneadas {total} tarjetas: todas las fichas y audios ya están completos.", "تم فحص {total} بطاقة: جميع البطاقات والصوتيات مكتملة بالفعل.")
    _add(T, "audio_incomplete", "仍有 {n} 条未取得发音，请检查网络后重试。", "仍有 {n} 條未取得發音，請檢查網路後重試。", "Audio missing for {n} entries. Check your connection and retry.", "Audio fehlt bei {n} Einträgen. Verbindung prüfen und erneut versuchen.", "Audio manquant pour {n} entrées. Vérifiez le réseau et réessayez.", "Нет аудио для {n} записей. Проверьте сеть и повторите.", "音声未取得 {n} 件。接続を確認して再試行してください。", "발음 누락 {n}건. 연결을 확인하고 다시 시도하세요.", "Falta audio en {n} entradas. Comprueba la conexión y reintenta.", "ينقص الصوت في {n} من المدخلات. تحقق من الاتصال وأعد المحاولة.")
    _add(T, "enr_preview", "预览补全结果", "預覽補全結果", "Preview changes", "Änderungen prüfen", "Aperçu des ajouts", "Просмотр изменений", "変更を確認", "변경 미리보기", "Revisar cambios", "معاينة التغييرات")
    _add(T, "health_title", '词库体检', '詞庫體檢', 'Deck check', 'Stapelprüfung', 'Diagnostic', 'Проверка колоды', 'デッキ診断', '덱 진단', 'Diagnóstico', 'فحص المجموعة')
    _add(T, "health_fields", '字段或模板无法识别', '欄位或模板無法識別', 'Unsupported fields or templates', 'Unbekannte Felder oder Vorlagen', 'Champs ou modèles non reconnus', 'Неизвестные поля или шаблоны', '未対応のフィールド・テンプレート', '인식할 수 없는 필드 또는 서식', 'Campos o plantillas no reconocidos', 'حقول أو قوالب غير معروفة')
    _add(T, "health_language", '语种待确认', '語種待確認', 'Check language', 'Sprache prüfen', 'Langue à vérifier', 'Уточните язык', '言語の確認が必要', '언어 확인 필요', 'Revisar idioma', 'تحقق من اللغة')
    _add(T, "health_missing", '缺少词音', '缺少詞音', 'Missing word audio', 'Wortaudio fehlt', 'Prononciation absente', 'Нет произношения', '単語音声なし', '단어 음성 없음', 'Falta pronunciación', 'نطق مفقود')
    _add(T, "health_invalid", '音频文件缺失或无效', '音訊檔案缺失或無效', 'Missing or invalid files', 'Dateien fehlen oder sind ungültig', 'Fichiers absents ou invalides', 'Файл отсутствует или повреждён', '音声ファイルなし・無効', '파일 누락 또는 손상', 'Archivos ausentes o no válidos', 'ملفات مفقودة أو غير صالحة')
    _add(T, "health_template", '模板未引用词音字段', '模板未引用詞音欄位', 'Audio field absent from template', 'Audiofeld fehlt in Vorlage', 'Champ audio absent du modèle', 'В шаблоне нет поля аудио', 'テンプレートに音声欄なし', '서식에서 음성 필드 미사용', 'Campo de audio fuera de la plantilla', 'حقل الصوت غير مستخدم في القالب')
    _add(T, "health_failed", '未下载到有效音频', '未下載到有效音訊', 'Audio download failed', 'Audiodownload fehlgeschlagen', 'Échec du téléchargement audio', 'Не удалось загрузить звук', '音声の取得失敗', '음성 다운로드 실패', 'Error de descarga de audio', 'تعذر تنزيل الصوت')
    _add(T, "health_repair", '只补本类缺音', '只補本類缺音', 'Repair audio in category', 'Kategorie vertonen', 'Compléter ce groupe', 'Озвучить категорию', 'この分類の音声を補完', '이 분류 음성 보충', 'Completar audio del grupo', 'إكمال صوت هذه الفئة')
    _add(T, "health_scanned", '已检查 {n} 条', '已檢查 {n} 條', 'Checked {n} entries', '{n} Einträge geprüft', '{n} entrées vérifiées', 'Проверено записей {n}', '{n} 件を確認', '{n}개 확인', '{n} entradas revisadas', 'تم فحص {n}')
    _add(T, "health_next", '继续学习', '繼續學習', 'Continue studying', 'Weiterlernen', 'Continuer', 'Продолжить', '学習を続ける', '학습 계속', 'Seguir estudiando', 'متابعة الدراسة')
    _add(T, "health_round", '本轮完成', '本輪完成', 'Round complete', 'Runde beendet', 'Série terminée', 'Раунд завершён', '今回の学習が完了', '이번 학습 완료', 'Ronda completada', 'اكتملت الجولة')
    _add(T, "health_result", "补齐 {done} · 跳过 {skipped} · 仍缺 {left}", "補齊 {done} · 略過 {skipped} · 仍缺 {left}", "Added {done} · Skipped {skipped} · Missing {left}", "Ergänzt {done} · Übersprungen {skipped} · Fehlend {left}", "Ajoutés {done} · Ignorés {skipped} · Manquants {left}", "Добавлено {done} · Пропущено {skipped} · Нет звука {left}", "追加 {done} · スキップ {skipped} · 未取得 {left}", "추가 {done} · 건너뜀 {skipped} · 누락 {left}", "Añadidos {done} · Omitidos {skipped} · Pendientes {left}", "أضيف {done} · تم تخطي {skipped} · مفقود {left}")
    _add(T, "enr_scope", "词条修改可批量撤销。已下载的媒体和本地翻译缓存不随词条撤销。", "詞條修改可批次復原。媒體和翻譯快取不隨詞條復原。", "Undo applies to note edits only. Downloads and local translations are separate.", "Rückgängig betrifft nur Notizen, nicht Downloads oder lokale Übersetzungen.", "L’annulation concerne les notes, hors fichiers et traductions locales.", "Отмена касается записей, но не загрузок и переводов.", "取り消せるのはノートの変更のみです。メディアと翻訳キャッシュは対象外です。", "노트 변경만 취소됩니다. 다운로드 및 번역 캐시는 제외됩니다.", "Deshacer solo afecta a las notas, no a archivos ni traducciones.", "التراجع يشمل الملاحظات فقط دون التنزيلات والترجمات.")
    _add(T, "enr_more", "缺音标 {ipa} · 缺原文释义 {orig}（同一张可缺多项）", "缺音標 {ipa} · 缺原文釋義 {orig}（可重疊）", "Phonetics {ipa} · Original definitions {orig} (may overlap)", "Lautschrift {ipa} · Originaldefinition {orig} (Mehrfachzählung möglich)", "Phonétique {ipa} · Définition originale {orig} (cumul possible)", "Транскрипция {ipa} · Исходное значение {orig} (возможны пересечения)", "発音記号 {ipa} · 原語の意味 {orig}（重複あり）", "발음 기호 {ipa} · 원어 뜻 {orig} (중복 가능)", "Fonética {ipa} · Definición original {orig} (pueden coincidir)", "الرموز الصوتية {ipa} · التعريف الأصلي {orig} (قد تتداخل)")
    _add(T, "enr_timeout", "连接超时或连续请求失败。请检查网络，稍后重试。", "連線逾時或多次失敗，請檢查網路後重試。", "Timeout or repeated failures. Check your connection and retry.", "Zeitüberschreitung oder mehrere Fehler. Netzwerk prüfen und erneut versuchen.", "Délai dépassé ou échecs répétés. Vérifiez le réseau et réessayez.", "Тайм-аут или сбои. Проверьте сеть и повторите.", "タイムアウトまたは連続失敗。接続を確認して再試行してください。", "시간 초과 또는 연속 실패. 연결을 확인하고 다시 시도하세요.", "Tiempo agotado o varios fallos. Comprueba la red y reintenta.", "انتهت المهلة أو تكرر الفشل. تحقق من الاتصال وأعد المحاولة.")
    _add(T, "fill_audio", "发音", "發音", "Audio", "Audio", "Audio", "Аудио", "音声", "발음", "Audio", "الصوت")
    _add(T, "fill_pick", '选择词条和字段', '選擇詞條與欄位', 'Choose words and fields', 'Wörter und Felder', 'Mots et champs', 'Слова и поля', '単語と項目を選択', '단어 및 필드 선택', 'Palabras y campos', 'اختر الكلمات والحقول')
    _add(T, "fill_before", '原内容', '原內容', 'Before', 'Vorher', 'Avant', 'Было', '変更前', '변경 전', 'Antes', 'قبل')
    _add(T, "fill_after", '补全后', '補全後', 'After', 'Nachher', 'Après', 'Станет', '変更後', '변경 후', 'Después', 'بعد')
    _add(T, "fill_field", '字段', '欄位', 'Field', 'Feld', 'Champ', 'Поле', '項目', '필드', 'Campo', 'الحقل')
    _add(T, "fill_all", '全选匹配项', '全選符合項', 'Select matches', 'Treffer wählen', 'Tout cocher', 'Выбрать найденные', '一致を全選択', '검색 결과 선택', 'Marcar resultados', 'تحديد النتائج')
    _add(T, "fill_none", '取消匹配项', '取消符合項', 'Clear matches', 'Treffer abwählen', 'Tout décocher', 'Снять выбор', '一致を解除', '선택 해제', 'Desmarcar resultados', 'إلغاء تحديد النتائج')
    _add(T, "fill_retry", '重试未完成项', '重試未完成項', 'Retry remaining', 'Rest erneut versuchen', 'Réessayer le reste', 'Повторить оставшиеся', '残りを再試行', '남은 항목 재시도', 'Reintentar pendientes', 'إعادة محاولة المتبقي')
    _add(T, "fill_more", '继续补全', '繼續補全', 'Continue', 'Weiter', 'Continuer', 'Продолжить', '続ける', '계속', 'Continuar', 'متابعة')
    _add(T, "fill_done", '所选范围已完成', '所選範圍已完成', 'Selection complete', 'Vollständig', 'Terminé', 'Готово', '完了', '완료', 'Completado', 'اكتمل')
    _add(T, "fill_result", '已保存 {n} 张 · 跳过 {s} 张 · 未取得结果 {f} 张', '已儲存 {n} 張 · 跳過 {s} 張 · 無結果 {f} 張', 'Saved {n} · Skipped {s} · No result {f}', 'Gespeichert {n} · Übersprungen {s} · Ohne Ergebnis {f}', 'Enregistrées {n} · Ignorées {s} · Sans résultat {f}', 'Сохранено {n} · Пропущено {s} · Нет данных {f}', '保存 {n} · スキップ {s} · 結果なし {f}', '저장 {n} · 건너뜀 {s} · 결과 없음 {f}', 'Guardadas {n} · Omitidas {s} · Sin resultado {f}', 'تم الحفظ {n} · تخطي {s} · بلا نتيجة {f}')
    _add(T, "fill_selected", '已选 {n} 项', '已選 {n} 項', 'Selected {n}', 'Ausgewählt {n}', 'Sélection {n}', 'Выбрано {n}', '選択 {n} 件', '선택 {n}개', 'Selección {n}', 'المحدد {n}')
    _add(T, "fill_saving", '正在核对并保存…', '正在核對並儲存…', 'Checking and saving…', 'Prüfen und speichern…', 'Vérification et enregistrement…', 'Проверка и сохранение…', '確認・保存中…', '확인 및 저장 중…', 'Verificando y guardando…', 'جارٍ التحقق والحفظ…')
    _add(T, "enr_failed", "未能完成补全，请重新扫描。", "未能完成，請重新掃描。", "Could not finish. Scan again.", "Nicht abgeschlossen. Erneut prüfen.", "Échec. Relancez l’analyse.", "Сбой. Повторите проверку.", "完了できません。再スキャンしてください。", "완료하지 못했습니다. 다시 검사하세요.", "No se completó. Vuelve a analizar.", "تعذر الإكمال. أعد الفحص.")
    _add(T, "enr_btn_start", "开始补全", "開始補全", "Start Enrichment", "Ergänzung starten", "Lancer l'enrichissement", "Начать дополнение", "補完を開始", "보완 시작", "Iniciar completado", "بدء الإكمال")
    _add(T, "enr_btn_stop", "停止", "停止", "Stop", "Stoppen", "Arrêter", "Остановить", "停止", "중지", "Detener", "إيقاف")
    _add(T, "enr_btn_rescan", "重新扫描", "重新掃描", "Rescan", "Neu scannen", "Réanalyser", "Пересканировать", "再スキャン", "다시 스캔", "Reescanear", "إعادة الفحص")
    _add(T, "enr_prog_working", "正在补全 ({cur}/{tot})：{w} · {lname}", "正在補全 ({cur}/{tot})：{w} · {lname}", "Enriching ({cur}/{tot}): {w} · {lname}", "Ergänze ({cur}/{tot}): {w} · {lname}", "Enrichissement ({cur}/{tot}) : {w} · {lname}", "Дополнение ({cur}/{tot}): {w} · {lname}", "補完中 ({cur}/{tot})：{w} · {lname}", "보완 중 ({cur}/{tot}): {w} · {lname}", "Completando ({cur}/{tot}): {w} · {lname}", "جارٍ الإكمال ({cur}/{tot}): {w} · {lname}")
    _add(T, "enr_prog_done", "补全完成：已更新 {upd}/{tot} 个词条（真人发音 {h} 条，自然 TTS {t} 条）", "補全完成：已更新 {upd}/{tot} 個詞條（真人發音 {h} 條，自然 TTS {t} 條）", "Finished: updated {upd}/{tot} cards ({h} native human audio, {t} natural TTS)", "Fertig: {upd}/{tot} Karten aktualisiert ({h} Original-Audio, {t} TTS)", "Terminé : {upd}/{tot} cartes mises à jour ({h} voix natives, {t} TTS)", "Готово: обновлено {upd}/{tot} карт (живых озвучек: {h}, TTS: {t})", "補完完了：{upd}/{tot} 枚を更新（ネイティブ真人 {h} 件・自然TTS {t} 件）", "보완 완료: {upd}/{tot}장 업데이트 (원어민 육성 {h}건, 자연 TTS {t}건)", "Finalizado: {upd}/{tot} tarjetas actualizadas ({h} audio nativo, {t} TTS)", "اكتمل: تم تحديث {upd}/{tot} بطاقة ({h} نطق أصلي، {t} TTS)")
    _add(T, "enr_prog_stopped", "已停止（已保存前 {upd} 个词条的补全结果）", "已停止（已儲存前 {upd} 個詞條的補全結果）", "Stopped (saved {upd} enriched cards so far)", "Gestoppt ({upd} ergänzte Karten wurden gespeichert)", "Arrêté ({upd} cartes enrichies enregistrées)", "Остановлено (сохранено {upd} дополненных карт)", "停止しました（{upd} 枚の補完結果を保存済み）", "중지됨 ({upd}장 보완 결과 저장 완료)", "Detenido ({upd} tarjetas completadas guardadas)", "تم الإيقاف (تم حفظ {upd} بطاقة مكتملة)")

    _add(T, "set_goal_sec", "长期目标与考试倒计时", "長期目標與考試倒數計時", "Long-Term Goal & Exam Countdown", "Lernziel & Prüfungs-Countdown", "Objectif & Compte à rebours", "Цель и отсчёт до экзамена", "長期目標と試験カウントダウン", "장기 목표 및 시험 디데이", 'Objetivo a largo plazo y cuenta atrás', "الهدف طويل المدى والعد التنازلي")
    _add(T, "set_goal_name", "学习目标：", "學習目標：", "Goal Name:", "Lernziel:", "Objectif :", "Цель:", "学習目標：", "학습 목표:", 'Objetivo:', "اسم الهدف:")
    _add(T, "set_goal_date", "达成日期：", "達成日期：", "Target date:", "Zieldatum:", "Date d'objectif :", "Дата достижения:", "達成日：", "목표 날짜:", "Fecha objetivo:", "تاريخ الإنجاز:")
    _add(T, "set_goal_ph", "例如：四级 / 雅思 / 德语 B1 / 西语 DELE / 日常词汇", "例如：四級 / 雅思 / 德語 B1 / 西語 DELE / 日常詞彙", "e.g., IELTS / DELE B2 / Daily Vocabulary", "z. B. Goethe B2 / TOEFL / Alltagswortschatz", "ex. : DELF B2 / TOEIC / Vocabulaire", "напр.: IELTS / DELE / Повседневная лексика", "例：TOEIC / 英語検定 / ドイツ語B1", "예: 토익 / 텝스 / 스페인어 DELE", 'ej.: DELE B2 / IELTS / Vocabulario diario', "مثال: آيلتس / مفردات يومية")
    _add(T, "set_date_ph", "YYYY-MM-DD（留空则仅显示目标名，不显示倒计时）", "YYYY-MM-DD（留空則僅顯示目標名，不顯示倒數）", "YYYY-MM-DD (leave blank for no countdown)", "YYYY-MM-DD (leer lassen ohne Countdown)", "AAAA-MM-JJ (laisser vide sans décompte)", "ГГГГ-ММ-ДД (пусто — без отсчёта)", "YYYY-MM-DD（空欄ならカウントダウン非表示）", "YYYY-MM-DD (비워두면 디데이 미표시)", 'AAAA-MM-DD (vacío para ocultar cuenta atrás)', "YYYY-MM-DD (اتركه فارغًا بدون عد تنازلي)")
    _add(T, "set_bind_sec", "词库角色绑定", "詞庫角色綁定", "Deck Role Binding", "Deck-Rollenbindung", "Liaison de rôle de paquet", "Привязка ролей колод", "デッキ役割の紐付け", "덱 역할 연결", "Vinculación de rol de mazo", "ربط أدوار المجموعات")
    _add(T, "set_role_core", "主攻核心词库：", "主攻核心詞庫：", "Core Deck:", "Hauptstapel:", "Paquet principal :", "Основная колода:", "メイン単語帳：", "핵심 단어장:", 'Mazo principal:', "المجموعة الرئيسية:")
    _add(T, "set_role_vocab", "我的生词本：", "我的生詞本：", "Vocab Notebook:", "Vokabelheft:", "Carnet de mots :", "Словарь новых слов:", "マイ単語帳：", "내 단어장:", 'Cuaderno de vocabulario:', "دفتر الكلمات:")
    _add(T, "set_role_phrase", "口语短语库：", "口語短語庫：", "Phrases Deck:", "Phrasen-Stapel:", "Paquet d'expressions :", "Разговорные фразы:", "フレーズ集：", "회화 표현집:", 'Mazo de frases:', "مجموعة العبارات:")
    _add(T, "set_role_adv", "进阶拓展词库：", "進階拓展詞庫：", "Advanced Deck:", "Aufbaustapel:", "Paquet avancé :", "Продвинутая колода:", "上級単語帳：", "심화 단어장:", 'Mazo avanzado:', "المجموعة المتقدمة:")

    _add(T, "set_deck_sort_sec", "导入词库排序", "匯入詞庫排序", "Deck Display Order", "Stapelsortierung", "Ordre des paquets", "Сортировка колод", "デッキの表示順", "덱 정렬 순서", 'Orden de los mazos', "ترتيب المجموعات")
    _add(T, "set_deck_sort_lbl", "排序方式：", "排序方式：", "Sort by:", "Sortieren nach:", "Trier par :", "Сортировка:", "並び替え：", "정렬 기준:", 'Ordenar por:', "الترتيب حسب:")
    _add(T, "set_deck_sort_lang", "按目标语言（默认）", "依目標語言（預設）", "By target language (default)", "Nach Zielsprache (Standard)", "Par langue cible (par défaut)", "По целевому языку (по умолчанию)", "対象言語順（デフォルト）", "대상 언어순(기본값)", "Por idioma objetivo (predeterminado)", "حسب اللغة الهدف (افتراضي)")
    _add(T, "set_deck_sort_name", "按词库名称（A–Z）", "按詞庫名稱（A–Z）", "By Deck Name (A–Z)", "Nach Stapelname (A–Z)", "Par nom de paquet (A–Z)", "По названию колоды (А–Я / A–Z)", "デッキ名順（A–Z）", "덱 이름순 (A–Z)", 'Por nombre del mazo (A–Z)', "حسب اسم المجموعة (A–Z)")
    _add(T, "set_deck_sort_custom", "自定义顺序（手动调整）", "自訂順序（手動調整）", "Custom Order (Manual)", "Benutzerdefiniert (Manuell)", "Ordre personnalisé (manuel)", "Свой порядок (вручную)", "カスタム順（手動調整）", "사용자 지정 순서 (수동 조정)", 'Orden personalizado (manual)', "ترتيب مخصص (يدوي)")
    _add(T, "set_deck_sort_hint", "目标语言排序为英→德→法→俄→中→日→韩→西→阿", "目標語言排序為英→德→法→俄→中→日→韓→西→阿", "Target language order: EN→DE→FR→RU→ZH→JA→KO→ES→AR", "Zielsprachen-Reihenfolge: EN→DE→FR→RU→ZH→JA→KO→ES→AR", "Ordre des langues cibles : EN→DE→FR→RU→ZH→JA→KO→ES→AR", "Порядок целевых языков: EN→DE→FR→RU→ZH→JA→KO→ES→AR", "対象言語の並び順：英→独→仏→露→中→日→韓→西→亜", "대상 언어 순서: 영→독→프→러→중→일→한→스→아", "Orden de idiomas objetivo: EN→DE→FR→RU→ZH→JA→KO→ES→AR", "ترتيب اللغات المستهدفة: EN→DE→FR→RU→ZH→JA→KO→ES→AR")
    _add(T, "set_deck_sort_up", "上移", "上移", "Move Up", "Nach oben", "Monter", "Вверх", "上へ", "위로", 'Subir', "للأعلى")
    _add(T, "set_deck_sort_down", "下移", "下移", "Move Down", "Nach unten", "Descendre", "Вниз", "下へ", "아래로", 'Bajar', "للأسفل")
    _add(T, "set_deck_sort_reset", "按语言重置", "按語言重設", "Reset by Language", "Nach Sprache zurücksetzen", "Réinitialiser par langue", "Сбросить по языкам", "言語順に戻す", "언어순 초기화", 'Restablecer por idioma', "إعادة حسب اللغة")
    _add(T, "set_deck_sort_empty", "当前暂无已导入词库", "目前尚無已匯入詞庫", "No imported decks yet", "Noch keine Stapel importiert", "Aucun paquet importé", "Нет импортированных колод", "インポート済みのデッキがありません", "가져온 덱이 없습니다", 'Aún no hay mazos importados', "لا توجد مجموعات مستوردة بعد")

    _add(T, "set_ota_sec", "外观主题与版本更新", "外觀主題與版本更新", "Appearance, Language & Updates", "Erscheinungsbild, Sprache & Updates", "Apparence, langue et mises à jour", "Тема, язык и обновления", "外観・言語とアップデート", "테마·언어 및 업데이트", 'Apariencia, idioma y actualizaciones', "المظهر واللغة والتحديثات")
    _add(T, "set_theme_lbl", "界面外观：", "介面外觀：", "Appearance:", "Erscheinungsbild:", "Apparence :", "Тема оформления:", "外観テーマ：", "화면 테마:", 'Apariencia:', "المظهر:")
    _add(T, "set_theme_follow", "跟随系统", "跟隨系統", "Follow System", "Systemstandard", "Suivre le système", "Как в системе", "システムに従う", "시스템 설정 따름", 'Seguir al sistema', "اتباع النظام")
    _add(T, "set_theme_light", "浅色模式", "淺色模式", "Light", "Hell", "Clair", "Светлая", "ライト", "라이트 모드", 'Claro', "فاتح")
    _add(T, "set_theme_dark", "深色模式", "深色模式", "Dark", "Dunkel", "Sombre", "Тёмная", "ダーク", "다크 모드", 'Oscuro', "داكن")
    _add(T, "set_opt_holiday_theme", "启用节日主题（圣诞节）", "啟用節日主題（聖誕節）", "Enable holiday theme (Christmas)", "Feiertagsdesign aktivieren (Weihnachten)", "Activer le thème festif (Noël)", "Включить праздничную тему (Рождество)", "ホリデーテーマを有効にする（クリスマス）", "홀리데이 테마 사용 (크리스마스)", "Activar tema festivo (Navidad)", "تفعيل سمة الأعياد (عيد الميلاد)")
    _add(T, "holiday_xmas_greet", "圣诞快乐", "聖誕快樂", "Merry Christmas", "Frohe Weihnachten", "Joyeux Noël", "С Рождеством", "メリークリスマス", "메리 크리스마스", "¡Feliz Navidad!", "عيد ميلاد سعيد")
    _add(T, "set_lang_lbl", "界面语言：", "介面語言：", "Language:", "Sprache:", "Langue :", "Язык интерфейса:", "表示言語：", "인터페이스 언어:", 'Idioma:', "لغة الواجهة:")
    _add(T, "set_cur_ver", "当前版本：v{v}", "目前版本：v{v}", "Current Version: v{v}", "Aktuelle Version: v{v}", "Version actuelle : v{v}", "Текущая версия: v{v}", "現在のバージョン：v{v}", "현재 버전: v{v}", 'Versión actual: v{v}', "الإصدار الحالي: v{v}")
    _add(T, "set_btn_upd", "检查 / 安装更新…", "檢查 / 安裝更新…", "Check / Install Updates…", "Nach Updates suchen…", "Vérifier les mises à jour…", "Проверить обновления…", "更新を確認 / 適用…", "업데이트 확인 / 설치…", 'Buscar / instalar actualizaciones…', "التحقق من التحديثات…")
    _add(T, "set_auto_chk_upd", "启动时自动检查版本更新", "啟動時自動檢查版本更新", "Automatically check for updates on startup", "Beim Start automatisch nach Updates suchen", "Rechercher automatiquement les mises à jour au démarrage", "Автоматически проверять обновления при запуске", "起動時に自動でバージョン更新を確認", "시작 시 자동으로 버전 업데이트 확인", "Buscar actualizaciones automáticamente al iniciar", "التحقق تلقائيًا من تحديثات الإصدار عند بدء التشغيل")
    _add(T, "set_upd_url_lbl", "更新源：", "更新來源：", "Update URL:", "Update-URL:", "URL de mise à jour :", "Источник обновлений:", "更新元 URL：", "업데이트 URL:", 'Fuente:', "رابط التحديث:")
    _add(T, "set_upd_url_ph", "填写更新源的 version.json 地址", "填寫更新來源的 version.json 網址", "Enter the version.json URL of the update source", "URL der version.json der Update-Quelle eingeben", "Saisissez l'URL du version.json de la source de mise à jour", "Укажите URL файла version.json источника обновлений", "更新元の version.json の URL を入力", "업데이트 소스의 version.json 주소 입력", "Introduce la URL del version.json de la fuente de actualización", "أدخل عنوان version.json لمصدر التحديثات")

    _add(T, "set_pol_sec", "云端设置与同步接口", "雲端設定與同步介面", "Cloud settings & sync API", "Cloud-Einstellungen & Sync-Schnittstelle", "Paramètres cloud et interface de synchro", "Облачные настройки и интерфейс синхронизации", "クラウド設定と同期インターフェース", "클라우드 설정 및 동기화 인터페이스", "Ajustes en la nube e interfaz de sincronización", "إعدادات السحابة وواجهة المزامنة")
    _add(T, "set_block_off", "默认关闭官方软件及内置插件自动更新（推荐）", "預設關閉官方軟體及內建外掛自動更新（推薦）", "Disable upstream Anki & bundled add-on auto-updates (Rec.)", "Offizielle Anki- & Add-on-Auto-Updates deaktivieren (Empf.)", "Désactiver les mises à jour auto officielles Anki (Rec.)", "Отключить автообновления Anki и плагинов (Рек.)", "公式 Anki と内蔵アドオンの自動更新を無効化（推奨）", "공식 Anki 및 내장 애드온 자동 업데이트 차단 (추천)", 'Desactivar actualizaciones automáticas oficiales de Anki (Rec.)', "تعطيل تحديثات Anki الرسمية التلقائية (موصى به)")
    _add(T, "set_show_sync", "在顶部栏显示快捷云同步按钮（AnkiWeb）", "在頂部列顯示快速雲端同步按鈕（AnkiWeb）", "Show quick cloud sync button in top bar (AnkiWeb)", "Schnelle Cloud-Synchronisierung in der oberen Leiste anzeigen (AnkiWeb)", "Afficher le bouton de synchronisation cloud rapide dans la barre supérieure (AnkiWeb)", "Показывать кнопку быстрой облачной синхронизации в верхней панели (AnkiWeb)", "上部バーにクイッククラウド同期ボタンを表示（AnkiWeb）", "상단 표시줄에 빠른 클라우드 동기화 버튼 표시(AnkiWeb)", "Mostrar botón de sincronización rápida en la nube en la barra superior (AnkiWeb)", "إظهار زر المزامنة السحابية السريعة في الشريط العلوي (AnkiWeb)")
    _add(T, "set_auto_sync", "启动与退出时自动进行云端同步（推荐关闭）", "啟動與結束時自動進行雲端同步（建議關閉）", "Auto cloud sync on launch and exit (recommended: off)", "Automatische Cloud-Synchronisierung beim Start und Beenden (empfohlen: aus)", "Synchronisation cloud automatique au démarrage et à la fermeture (recommandé : désactivé)", "Автосинхронизация с облаком при запуске и выходе (рекомендуется: выкл.)", "起動時と終了時にクラウドへ自動同期（オフ推奨）", "시작 및 종료 시 클라우드 자동 동기화(끄기 권장)", "Sincronización automática con la nube al iniciar y salir (recomendado: desactivado)", "مزامنة سحابية تلقائية عند البدء والخروج (يُوصى بإيقافها)")
    _add(T, "set_sync_url_lbl", "自建云端：", "自建雲端：", "Custom cloud:", "Eigene Cloud:", "Cloud personnalisé :", "Своё облако:", "自前クラウド：", "자체 클라우드:", "Nube propia:", "سحابة مخصصة:")
    _add(T, "set_sync_url_ph", "填写你的自建同步服务器地址，留空则仅使用 AnkiWeb 同步", "填寫你的自建同步伺服器位址，留空則僅使用 AnkiWeb 同步", "Enter your self-hosted sync server URL; leave blank to use AnkiWeb sync only", "URL deines eigenen Sync-Servers eingeben; leer lassen für nur AnkiWeb-Sync", "Saisissez l’URL de votre serveur de synchronisation auto-hébergé ; laissez vide pour utiliser uniquement AnkiWeb", "Укажите адрес собственного сервера синхронизации; оставьте пустым, чтобы использовать только AnkiWeb", "自前の同期サーバーのURLを入力。空欄の場合はAnkiWeb同期のみ使用", "자체 동기화 서버 주소를 입력하세요. 비워 두면 AnkiWeb 동기화만 사용합니다", "Introduce la URL de tu servidor de sincronización propio; déjalo vacío para usar solo AnkiWeb", "أدخل عنوان خادم المزامنة الخاص بك؛ اتركه فارغًا لاستخدام مزامنة AnkiWeb فقط")
    _add(T, "set_sync_logged_in", "已登录云端账号：{uname}", "已登入雲端帳號：{uname}", "Signed in to cloud account: {uname}", "Bei Cloud-Konto angemeldet: {uname}", "Connecté au compte cloud : {uname}", "Выполнен вход в облачную учётную запись: {uname}", "クラウドアカウントにログイン済み：{uname}", "클라우드 계정 로그인됨: {uname}", "Sesión iniciada en la cuenta en la nube: {uname}", "تم تسجيل الدخول إلى حساب السحابة: {uname}")
    _add(T, "set_sync_logged_in_noname", "已登录云端账号", "已登入雲端帳號", "Signed in to cloud account", "Bei Cloud-Konto angemeldet", "Connecté au compte cloud", "Вход в облачный аккаунт выполнен", "クラウドアカウントにログイン済み", "클라우드 계정에 로그인됨", "Sesión iniciada en la cuenta en la nube", "تم تسجيل الدخول إلى حساب السحابة")
    _add(T, "set_sync_logged_out", "当前未登录 Anki 账号（纯本地离线）", "目前未登入 Anki 帳號（純本機離線）", "Not signed in (local offline mode)", "Nicht angemeldet (lokal offline)", "Non connecté (mode hors ligne local)", "Вход не выполнен (локальный режим)", "未ログイン（ローカルオフライン）", "로그인 안 됨 (로컬 오프라인 모드)", 'Sin iniciar sesión (modo local sin conexión)', "غير مسجل الدخول (وضع محلي)")
    _add(T, "set_sync_do_sync", "同步数据", "同步資料", "Sync Now", "Jetzt synchronisieren", "Synchroniser", "Синхронизировать", "今すぐ同期", "데이터 동기화", 'Sincronizar ahora', "مزامنة الآن")
    _add(T, "set_sync_do_login", "登录账号", "登入帳號", "Sign In", "Anmelden", "Se connecter", "Войти", "ログイン", "로그인", 'Iniciar sesión', "تسجيل الدخول")
    _add(T, "set_sync_do_reg", "注册账号", "註冊帳號", "Register", "Registrieren", "Créer un compte", "Регистрация", "新規登録", "계정 만들기", 'Registrarse', "إنشاء حساب")
    _add(T, "set_sync_do_logout", "退出登录", "登出", "Sign Out", "Abmelden", "Déconnexion", "Выйти", "ログアウト", "로그아웃", 'Cerrar sesión', "تسجيل الخروج")

    _add(T, "set_tools_sec", "导入备份与维护工具", "匯入備份與維護工具", "Import, Backup & Maintenance Tools", "Import, Sicherung & Wartung", "Import, sauvegarde et outils", "Импорт, бэкап и обслуживание", "インポート・バックアップ・保守ツール", "가져오기·백업 및 유지관리 도구", 'Importación, copias y mantenimiento', "أدوات الاستيراد والنسخ الاحتياطي والصيانة")
    _add(T, "tool_import", "导入词库", "匯入詞庫", "Import Deck", "Stapel importieren", "Importer", "Импорт колоды", "単語帳取込", "가져오기", 'Importar mazo', "استيراد")
    _add(T, "tool_export", "导出/备份", "匯出/備份", "Export/Backup", "Export/Sicherung", "Exporter", "Экспорт/Бэкап", "書出/バックアップ", "내보내기/백업", 'Exportar/Copia', "تصدير/نسخ")
    _add(T, "group_jump", "输入页码后按回车跳转", "輸入頁碼後按 Enter 跳轉", "Enter a page number and press Enter", "Seitenzahl eingeben und Eingabetaste drücken", "Saisissez la page puis appuyez sur Entrée", "Введите номер страницы и нажмите Enter", "ページ番号を入力して Enter", "페이지 번호 입력 후 Enter", "Escribe el número de página y pulsa Intro", "اكتب رقم الصفحة واضغط Enter")
    _add(T, "br_duplicates", "疑似重复词", "疑似重複詞", "Possible duplicates", "Mögliche Duplikate", "Doublons possibles", "Возможные дубли", "重複候補", "중복 후보", "Posibles duplicados", "تكرارات محتملة")
    _add(T, "br_checking", "正在核对…", "正在核對…", "Checking…", "Prüfe…", "Vérification…", "Проверка…", "確認中…", "확인 중…", "Comprobando…", "جارٍ التحقق…")
    _add(T, "br_no_duplicates", "未找到重复词", "未找到重複詞", "No duplicates found", "Keine Duplikate", "Aucun doublon", "Дублей нет", "重複なし", "중복 없음", "Sin duplicados", "لا تكرارات")
    _add(T, "br_retry", "请重新选择后重试", "請重新選擇後重試", "Reselect to retry", "Erneut auswählen", "Resélectionnez", "Выберите снова", "再選択してください", "다시 선택하세요", "Vuelve a elegir", "اختر مجددًا")
    _add(T, "snap_title", "备份与恢复", "備份與還原", "Backup & recovery", "Sichern und Wiederherstellen", "Sauvegarde et restauration", "Копии и восстановление", "バックアップと復元", "백업 및 복원", "Copia y recuperación", "النسخ الاحتياطي والاستعادة")
    _add(T, "snap_create", "创建便携备份", "建立可攜式備份", "Create portable backup", "Portable Sicherung erstellen", "Créer une sauvegarde portable", "Создать переносную копию", "持ち運び用バックアップを作成", "휴대용 백업 만들기", "Crear copia portátil", "إنشاء نسخة محمولة")
    _add(T, "snap_inspect", "校验备份文件", "驗證備份檔", "Verify backup file", "Sicherungsdatei prüfen", "Vérifier une sauvegarde", "Проверить файл копии", "バックアップを検証", "백업 파일 검증", "Verificar archivo", "التحقق من النسخة")
    _add(T, "snap_restore", "恢复到新文件夹", "還原到新資料夾", "Restore to a new folder", "In neuen Ordner entpacken", "Restaurer dans un nouveau dossier", "Восстановить в новой папке", "新しいフォルダーに復元", "새 폴더에 복원", "Restaurar en una carpeta nueva", "الاستعادة إلى مجلد جديد")
    _add(T, "snap_intro", "便携备份包含词库、媒体、本机学习记录和学习偏好。文件未加密，请妥善保管。", "可攜式備份包含詞庫、媒體、本機學習記錄和學習偏好。檔案未加密，請妥善保管。", "Includes decks, media, local history and study preferences. Keep this unencrypted file private.", "Enthält Sammlungen, Medien, Lernverlauf und Lernoptionen. Die Datei ist unverschlüsselt. Sicher aufbewahren.", "Paquets, médias, historique et préférences d’étude sont inclus. Protégez ce fichier non chiffré.", "Включает колоды, медиа, историю и настройки занятий. Файл не зашифрован, храните его в надёжном месте.", "単語帳、メディア、学習履歴と学習設定を含みます。暗号化されないため、安全な場所で保管してください。", "단어장, 미디어, 학습 기록 및 학습 환경설정이 포함됩니다. 암호화되지 않으니 안전하게 보관하세요.", "Incluye mazos, multimedia, historial y preferencias de estudio. Protege el archivo, que no está cifrado.", "تشمل المجموعات والوسائط وسجل الدراسة والتفضيلات. احفظ الملف في مكان آمن فهو غير مشفر.")
    _add(T, "snap_safe", "只恢复可信来源的文件。副本与当前学习档分开保存，不会自动导入。", "只還原可信來源的檔案。副本與目前的學習檔分開儲存，不會自動匯入。", "Use trusted files only. A restored copy stays separate and is never imported automatically.", "Nur vertrauenswürdige Dateien verwenden. Die Kopie bleibt separat und wird nicht automatisch importiert.", "Utilisez des fichiers fiables. La copie reste séparée, sans import automatique.", "Используйте только проверенные источники. Копия сохраняется отдельно, без автоматического импорта.", "信頼できるファイルのみ使用してください。別の場所に復元し、自動で取り込みません。", "신뢰할 수 있는 파일만 사용하세요. 복사본은 별도로 저장하며 자동으로 가져오지 않습니다.", "Usa solo archivos de confianza. La copia se guarda aparte sin importación automática.", "استخدم ملفات موثوقة فقط. تُحفظ النسخة منفصلة ولا تُستورد تلقائيًا.")
    _add(T, "snap_work", "正在处理，请稍候…", "處理中，請稍候…", "Working…", "Wird verarbeitet…", "Traitement en cours…", "Обработка…", "処理中…", "처리 중…", "Procesando…", "جارٍ العمل…")
    _add(T, "snap_created", "已创建便携备份", "已建立可攜式備份", "Portable backup created", "Portable Sicherung erstellt", "Sauvegarde portable créée", "Переносная копия создана", "バックアップを作成しました", "휴대용 백업을 만들었습니다", "Copia portátil creada", "تم إنشاء نسخة احتياطية محمولة")
    _add(T, "snap_restored", "已恢复到新文件夹，当前学习档未更改", "已還原至新資料夾，目前的學習檔未變更", "Restored to a new folder. Current profile unchanged.", "In neuem Ordner wiederhergestellt. Aktuelles Profil unverändert.", "Copie restaurée dans un nouveau dossier. Profil actuel inchangé.", "Копия восстановлена в новой папке. Текущий профиль не изменён.", "新しいフォルダーに復元しました。現在のプロファイルは変更されていません。", "새 폴더에 복원했습니다. 현재 프로필은 변경되지 않았습니다.", "Copia restaurada en una carpeta nueva. El perfil actual no ha cambiado.", "تمت الاستعادة في مجلد جديد دون تغيير الملف الشخصي الحالي.")
    _add(T, "snap_ok", "校验通过 · 媒体 {n} 个 · 词条 {r} 条 · {size} MB", "驗證通過 · 媒體 {n} 個 · 詞條 {r} 條 · {size} MB", "Verified · {n} media · {r} entries · {size} MB", "Geprüft · {n} Medien · {r} Einträge · {size} MB", "Vérifié · {n} médias · {r} entrées · {size} Mo", "Проверено · Медиа {n} · Записи {r} · {size} МБ", "検証済み · メディア {n} 件 · 項目 {r} 件 · {size} MB", "검증 완료 · 미디어 {n}개 · 항목 {r}개 · {size} MB", "Verificado · {n} medios · {r} entradas · {size} MB", "تم التحقق · {n} وسائط · {r} إدخالات · {size} MB")
    _add(T, "snap_error", "操作未完成。请检查文件、权限和可用空间后重试。", "操作未完成。請檢查檔案、權限及可用空間後重試。", "Could not finish. Check the file, permissions and free space.", "Datei, Zugriffsrechte und Speicherplatz prüfen und erneut versuchen.", "Vérifiez le fichier, les autorisations et l’espace disponible.", "Проверьте файл, права доступа и свободное место.", "ファイル、権限、空き容量を確認してください。", "파일, 권한 및 여유 공간을 확인하세요.", "Revisa el archivo, los permisos y el espacio disponible.", "تحقق من الملف والأذونات والمساحة المتاحة.")
    _add(T, "snap_invalid", "校验失败。文件不完整或格式不受支持。", "驗證失敗。檔案不完整或格式不支援。", "Verification failed. Incomplete or unsupported file.", "Prüfung fehlgeschlagen. Unvollständige oder nicht unterstützte Datei.", "Échec de vérification. Fichier incomplet ou incompatible.", "Файл повреждён или не поддерживается.", "検証失敗。ファイルが不完全か未対応です。", "검증 실패. 파일이 불완전하거나 지원되지 않습니다.", "Verificación fallida. Archivo incompleto o incompatible.", "فشل التحقق. الملف غير مكتمل أو غير مدعوم.")
    _add(T, "snap_changed", "数据发生变化，请等待同步或编辑结束后重试。", "資料已變更，請在同步或編輯結束後重試。", "Data changed. Retry after editing or sync finishes.", "Daten geändert. Nach Bearbeitung oder Synchronisierung erneut versuchen.", "Données modifiées. Réessayez après la modification ou la synchronisation.", "Данные изменились. Повторите после редактирования или синхронизации.", "データが変わりました。編集や同期の終了後に再試行してください。", "데이터가 변경되었습니다. 편집 또는 동기화 후 다시 시도하세요.", "Los datos cambiaron. Reintenta al terminar la edición o sincronización.", "تغيرت البيانات. أعد المحاولة بعد التحرير أو المزامنة.")
    _add(T, "snap_location", "请在学习档之外选择一个新位置。", "請在學習檔之外選擇新位置。", "Choose a new location outside the profile.", "Anderen Speicherort außerhalb des Profils wählen.", "Choisissez un autre emplacement hors du profil.", "Выберите новое место вне профиля.", "プロファイル外の新しい場所を選択してください。", "프로필 외부의 새 위치를 선택하세요.", "Elige otra ubicación fuera del perfil.", "اختر موقعًا جديدًا خارج الملف الشخصي.")
    _add(T, "snap_space", "磁盘空间不足，请更换保存位置。", "磁碟空間不足，請更換儲存位置。", "Not enough disk space. Choose another location.", "Zu wenig Speicherplatz. Anderen Ort wählen.", "Espace insuffisant. Choisissez un autre emplacement.", "Недостаточно места. Выберите другой диск.", "空き容量が足りません。保存先を変更してください。", "공간이 부족합니다. 다른 위치를 선택하세요.", "Espacio insuficiente. Elige otra ubicación.", "المساحة غير كافية. اختر موقعًا آخر.")
    _add(T, "snap_unchanged", "没有新变化，已保留上次备份。", "沒有新變更，已保留上次備份。", "No changes. Previous backup retained.", "Keine Änderungen. Letzte Sicherung beibehalten.", "Aucun changement. Sauvegarde précédente conservée.", "Нет изменений. Сохранена предыдущая копия.", "変更なし。前回のバックアップを保持しました。", "변경 없음. 이전 백업이 유지됩니다.", "Sin cambios. Se conserva la copia anterior.", "لا تغييرات. تم الاحتفاظ بالنسخة السابقة.")
    _add(T, "snap_cancelled", "操作已取消", "已取消操作", "Cancelled", "Abgebrochen", "Annulé", "Отменено", "キャンセルしました", "취소됨", "Cancelado", "أُلغيت العملية")
    _add(T, "tool_backup_now", "立即本地备份", "立即本機備份", "Backup Now", "Jetzt sichern", "Sauvegarder", "Создать бэкап", "今すぐバックアップ", "즉시 로컬 백업", 'Copia local ahora', "نسخ احتياطي الآن")
    _add(T, "tool_open_data", "打开数据目录", "開啟資料目錄", "Open Data Folder", "Datenordner öffnen", "Ouvrir dossier", "Папка данных", "データフォルダ", "데이터 폴더 열기", 'Carpeta de datos', "فتح مجلد البيانات")
    _add(T, "tool_fsrs", "FSRS 助手", "FSRS 助手", "FSRS Helper", "FSRS-Helfer", "Assistant FSRS", "Помощник FSRS", "FSRS ヘルパー", "FSRS 도우미", 'Asistente FSRS', "مساعد FSRS")
    _add(T, "tool_check_db", "检查数据库", "檢查資料庫", "Check DB", "Datenbank prüfen", "Vérifier BD", "Проверить БД", "DB をチェック", "DB 검사", 'Comprobar BD', "فحص القاعدة")
    _add(T, "tool_check_media", "清理媒体", "清理媒體", "Check Media", "Medien prüfen", "Vérifier médias", "Очистка медиа", "メディア整理", "미디어 정리", 'Comprobar medios', "فحص الوسائط")
    _add(T, "tool_note_types", "笔记模板", "筆記模板", "Note Types", "Notiztypen", "Types de notes", "Типы записей", "ノートタイプ", "노트 유형", 'Tipos de nota', "أنواع الملاحظات")
    _add(T, "tool_switch_profile", "账户管理器", "帳戶管理員", "Account Manager", "Kontoverwaltung", "Gestionnaire de comptes", "Диспетчер учётных записей", "アカウントマネージャー", "계정 관리자", "Gestor de cuentas", "مدير الحسابات")
    _add(T, "tool_engine_prefs", "底层引擎设置", "底層引擎設定", "Engine Prefs", "Basis-Einstellungen", "Préférences moteur", "Настройки движка", "エンジン設定", "엔진 기본 설정", 'Ajustes del motor', "إعدادات المحرك")
    _add(T, "tool_onboarding", "使用须知与引导", "使用須知與引導", "Usage Notes & Guide", "Hinweise & Einführung", "Consignes et guide", "Инструкция и руководство", "利用案内とガイド", "사용 안내 및 가이드", "Avisos y guía de uso", "إرشادات الاستخدام والدليل")
    _add(T, "set_show_menubar", "显示传统顶部菜单栏（Ctrl+Shift+M）", "顯示傳統頂部選單列（Ctrl+Shift+M）", "Show classic top menu bar (Ctrl+Shift+M)", "Klassische obere Menüleiste anzeigen (Ctrl+Shift+M)", "Afficher la barre de menus classique en haut (Ctrl+Shift+M)", "Показывать классическую верхнюю строку меню (Ctrl+Shift+M)", "従来の上部メニューバーを表示（Ctrl+Shift+M）", "기존 상단 메뉴 막대 표시(Ctrl+Shift+M)", "Mostrar barra de menú superior clásica (Ctrl+Shift+M)", "إظهار شريط القوائم العلوي التقليدي (Ctrl+Shift+M)")
    _add(T, "set_data_dir_lbl", "独立学习数据目录：{path}", "獨立學習資料目錄：{path}", "Portable Data Folder: {path}", "Lern-Datenordner: {path}", "Dossier de données : {path}", "Папка данных: {path}", "学習データフォルダ：{path}", "학습 데이터 폴더: {path}", 'Carpeta de datos local: {path}', "مجلد البيانات: {path}")
    _add(T, "set_agpl_lbl", "Antiempty Desk基于开源项目Anki（GNU AGPLv3）与FSRS算法构建，遵循AGPL-3.0协议。", "Antiempty Desk 基於開源專案 Anki（GNU AGPLv3）與 FSRS 演算法建構，遵循 AGPL-3.0 協議。", "Built on open-source Anki (GNU AGPLv3) & FSRS algorithm, licensed under AGPL-3.0.", "Basiert auf Open-Source Anki (GNU AGPLv3) & FSRS, lizenziert unter AGPL-3.0.", "Basé sur Anki (GNU AGPLv3) et l'algorithme FSRS, sous licence AGPL-3.0.", "Основано на Anki (GNU AGPLv3) и алгоритме FSRS под лицензией AGPL-3.0.", "オープンソース Anki (GNU AGPLv3) と FSRS に基づき構築（AGPL-3.0）。", "오픈소스 Anki (GNU AGPLv3)와 FSRS 알고리즘 기반으로 구축 (AGPL-3.0).", 'Basado en Anki (GNU AGPLv3) y FSRS, licenciado bajo AGPL-3.0.', "مبني على مشروع Anki مفتوح المصدر (GNU AGPLv3) وخوارزمية FSRS.")
    _add(T, "set_mistake_book", "错词本", "錯詞本", "Mistakes", "Fehlerbuch", "Erreurs", "Ошибки", "苦手語リスト", "오답노트", 'Errores', "دفتر الأخطاء")
    _add(T, "set_mistake_book_n", "错词本 ({n})", "錯詞本 ({n})", "Mistakes ({n})", "Fehlerbuch ({n})", "Erreurs ({n})", "Ошибки ({n})", "苦手語 ({n})", "오답노트 ({n})", 'Errores ({n})', "الأخطاء ({n})")

    # ---- Software Update Dialog ----
    _add(T, "upd_win_title", "检查与推送更新", "檢查與推播更新", "Software Updates", "Software-Updates", "Mises à jour", "Обновления программы", "ソフトウェア更新", "소프트웨어 업데이트", 'Actualizaciones de software', "تحديثات البرنامج")
    _add(T, "upd_title", "Antiempty Desk 软件更新", "Antiempty Desk 軟體更新", "Antiempty Desk Updates", "Antiempty Desk Updates", "Mises à jour Antiempty Desk", "Обновления Antiempty Desk", "Antiempty Desk アップデート", "Antiempty Desk 소프트웨어 업데이트", 'Actualizaciones de Antiempty Desk', "تحديثات Antiempty Desk")
    _add(T, "upd_local_ver", "本地版本：v{v}", "本機版本：v{v}", "Local version: v{v}", "Lokale Version: v{v}", "Version locale : v{v}", "Локальная версия: v{v}", "ローカルバージョン：v{v}", "로컬 버전: v{v}", "Versión local: v{v}", "الإصدار المحلي: v{v}")
    _add(T, "upd_btn_check", "立即检查更新", "立即檢查更新", "Check for Updates", "Auf Updates prüfen", "Vérifier les mises à jour", "Проверить обновления", "今すぐ更新を確認", "지금 업데이트 확인", 'Buscar actualizaciones', "التحقق من التحديثات الآن")
    _add(T, "upd_btn_apply", "一键下载并更新", "一鍵下載並更新", "Download & Install", "Herunterladen & Installieren", "Télécharger et installer", "Скачать и обновить", "ダウンロードして更新", "다운로드 및 업데이트", 'Descargar e instalar', "تنزيل وتثبيت التحديث")
    _add(T, "upd_btn_local", "安装本地更新包 (.zip)", "安裝本機更新包 (.zip)", "Install Local Package (.zip)", "Lokales Paket (.zip) installieren", "Installer un paquet local (.zip)", "Установить из локального .zip", "ローカル更新 (.zip) を適用", "로컬 패키지 설치 (.zip)", 'Instalar paquete local (.zip)', "تثبيت حزمة محلية (.zip)")
    _add(T, "upd_no_url", "尚未配置更新源，请先在「设置 → 系统与维护」填写 version.json 地址，或使用右侧安装本地更新包。", "尚未設定更新來源，請先在「設定 → 系統與維護」填寫 version.json 位址，或使用右側安裝本機更新包。", "No update URL configured. Add version.json in Settings → System & Data, or install a local .zip package.", "Keine Update-URL konfiguriert. In Einstellungen → System eintragen oder lokales .zip installieren.", "Aucune URL configurée. Indiquez version.json dans Paramètres ou installez un .zip local.", "Источник обновлений не настроен. Укажите version.json в настройках или выберите локальный .zip.", "更新元 URL が未設定です。「設定 → システムと保守」で設定するかローカル .zip を適用してください。", "업데이트 URL이 설정되지 않았습니다. 설정에서 입력하거나 로컬 .zip을 설치하세요.", 'No hay URL de actualización configurada. Añade version.json en Ajustes → Sistema o instala un .zip local.', "لم يتم تكوين رابط التحديث. أضفه في الإعدادات أو ثبّت ملف .zip محليًا.")
    _add(T, "upd_checking", "正在检查远程更新清单…", "正在檢查遠端更新清單…", "Checking remote update manifest…", "Prüfe Update-Manifest…", "Vérification du manifeste distant…", "Проверка удалённого манифеста…", "リモート更新を確認中…", "원격 업데이트 목록 확인 중…", 'Comprobando manifiesto remoto…', "جارٍ التحقق من التحديثات…")
    _add(T, "upd_is_latest", "当前 v{v} 已是最新版本。", "目前 v{v} 已是最新版本。", "You are up to date (v{v}).", "Sie verwenden bereits die neueste Version (v{v}).", "Votre version v{v} est à jour.", "У вас актуальная версия (v{v}).", "現在の v{v} は最新バージョンです。", "현재 v{v}는 최신 버전입니다.", 'Tu versión v{v} está actualizada.', "أنت تستخدم أحدث إصدار (v{v}).")
    _add(T, "upd_is_latest_remote", "当前 v{v} 已是最新版本（远程：v{r}）。", "目前 v{v} 已是最新版本（遠端：v{r}）。", "Up to date: v{v} (latest remote: v{r}).", "Aktuell: v{v} (Remote: v{r}).", "À jour : v{v} (distant : v{r}).", "Актуальная версия v{v} (на сервере: v{r}).", "v{v} は最新です（リモート：v{r}）。", "최신 버전입니다: v{v} (원격: v{r}).", 'Actualizado: v{v} (remoto: v{r}).', "الإصدار محدث: v{v} (المتوفر: v{r}).")
    _add(T, "upd_found", "发现新版本 v{r}（仅更新插件代码，不会影响你的词库与进度）", "發現新版本 v{r}（僅更新外掛程式碼，不會影響你的詞庫與進度）", "New version v{r} available (code only; your decks and progress stay intact).", "Neue Version v{r} verfügbar (nur Code; Daten bleiben erhalten).", "Nouvelle version v{r} disponible (vos données restent intactes).", "Доступна версия v{r} (личные данные сохранятся).", "新バージョン v{r} が見つかりました（単語帳・進捗は安全に保持されます）。", "새 버전 v{r} 발견 (단어장과 학습 기록은 안전하게 유지됩니다).", 'Nueva versión v{r} disponible (solo código; tus mazos permanecen intactos).', "يتوفر إصدار جديد v{r} (بياناتك وتقدمك بأمان).")
    _add(T, "upd_net_err", "无法连接更新源，请检查网络或更新源地址。", "無法連線更新來源，請檢查網路或更新來源位址。", "Could not reach update source. Check network or manifest URL.", "Update-Quelle nicht erreichbar. Bitte Netzwerk oder URL prüfen.", "Impossible de joindre la source de mise à jour.", "Не удалось подключиться к источнику обновлений.", "更新元に接続できませんでした。ネットワークや URL を確認してください。", "업데이트 서버에 연결할 수 없습니다.", 'No se pudo conectar con la fuente de actualizaciones. Revisa tu red o URL.', "تعذر الاتصال بمصدر التحديثات.")
    _add(T, "upd_downloading", "正在下载并校验更新包，请稍候…", "正在下載並校驗更新包，請稍候…", "Downloading and verifying update package…", "Update-Paket wird heruntergeladen und geprüft…", "Téléchargement et vérification…", "Загрузка и проверка обновления…", "更新パッケージをダウンロード・検証中…", "업데이트 패키지 다운로드 및 검증 중…", 'Descargando y verificando el paquete…', "جارٍ تنزيل حزمة التحديث والتحقق منها…")
    _add(T, "upd_pick_zip", "选择本地更新包 (.zip)", "選擇本機更新包 (.zip)", "Select Local Update Package (.zip)", "Lokales Update-Paket (.zip) wählen", "Choisir un paquet de mise à jour (.zip)", "Выбрать локальный пакет (.zip)", "ローカル更新パッケージ (.zip) を選択", "로컬 업데이트 패키지 (.zip) 선택", 'Seleccionar paquete de actualización (.zip)', "اختر حزمة التحديث المحلية (.zip)")

    # ---- Sync Login Dialog ----
    _add(T, "sync_dlg_title", "登录 Anki 同步账号", "登入 Anki 同步帳號", "Sign In to Anki Sync", "Bei Anki Sync anmelden", "Connexion à Anki Sync", "Вход в Anki Sync", "Anki 同期アカウントにログイン", "Anki 동기화 계정 로그인", 'Iniciar sesión en Anki Sync', "تسجيل الدخول إلى مزامنة Anki")
    _add(T, "sync_dlg_sub", "登录后可在需要时手动同步词库进度，默认关闭启动自动同步。", "登入後可在需要時手動同步詞庫進度，預設關閉啟動自動同步。", "Sign in for manual cloud sync anytime (startup auto-sync stays off by default).", "Anmelden für manuelle Cloud-Synchronisation (Auto-Sync bleibt deaktiviert).", "Connectez-vous pour synchroniser manuellement à tout moment.", "Войдите для ручной синхронизации при необходимости.", "ログイン後は必要なときに手動同期できます（自動同期は既定オフ）。", "로그인 후 필요 시 수동으로 동기화할 수 있습니다 (자동 동기화는 기본 꺼짐).", 'Inicia sesión para sincronizar manualmente cuando quieras (la autosincronización sigue apagada).', "سجّل الدخول للمزامنة اليدوية عند الحاجة (المزامنة التلقائية معطلة).")
    _add(T, "sync_user_lbl", "账号：", "帳號：", "Account:", "Konto:", "Compte :", "Аккаунт:", "アカウント：", "계정:", 'Cuenta:', "الحساب:")
    _add(T, "sync_pass_lbl", "密码：", "密碼：", "Password:", "Passwort:", "Mot de passe :", "Пароль:", "パスワード：", "비밀번호:", 'Contraseña:', "كلمة المرور:")
    _add(T, "sync_user_ph", "AnkiWeb 邮箱 / 账号", "AnkiWeb 電子郵件 / 帳號", "AnkiWeb email / username", "AnkiWeb E-Mail / Benutzername", "E-mail ou identifiant AnkiWeb", "Email или логин AnkiWeb", "AnkiWeb メール / ID", "AnkiWeb 이메일 / 아이디", 'Correo o usuario de AnkiWeb', "بريد أو اسم مستخدم AnkiWeb")
    _add(T, "sync_pass_ph", "密码", "密碼", "Password", "Passwort", "Mot de passe", "Пароль", "パスワード", "비밀번호", 'Contraseña', "كلمة المرور")
    _add(T, "sync_reg_btn", "注册 Anki 账号", "註冊 Anki 帳號", "Register Anki Account", "Anki-Konto registrieren", "Créer un compte Anki", "Создать аккаунт Anki", "Anki アカウント登録", "Anki 계정 가입", 'Crear cuenta Anki', "تسجيل حساب Anki")

    # ---- Reviewer Front/Back/Phrase Card UI ----
    _add(T, "card_back_to_syl", "⌨ 切回音节拼写", "⌨ 切回音節拼寫", "⌨ Switch to Syllable Spelling", "⌨ Zu Silbenschreibweise", "⌨ Passer en mode Syllabes", "⌨ К вводу по слогам", "⌨ 音節スペルに戻す", "⌨ 음절 철자로 전환", '⌨ Volver a Sílabas', "⌨ العودة للتهجئة بالمقاطع")
    _add(T, "card_hint_toggle", "释义", "釋義", "Hint", "Hinweis", "Indice", "Смысл", "意味", "뜻", 'Pista', "تلميح")
    _add(T, "card_meta_syl_let", "{s} 音节 · {l} 字母", "{s} 音節 · {l} 字母", "{s} syllables · {l} letters", "{s} Silben · {l} Buchst.", "{s} syllabes · {l} lettres", "{s} слог. · {l} букв", "{s} 音節 · {l} 文字", "{s}음절 · {l}글자", '{s} sílabas · {l} letras', "{s} مقاطع · {l} حروف")
    _add(T, "card_meta_blind", "盲拼听写 · 听音写完整单词", "盲拼聽寫 · 聽音寫完整單詞", "Blind Dictation · Spell what you hear", "Blind-Diktat · Gehörtes Wort eintippen", "Dictée aveugle · Épelez le mot entendu", "Слепой диктант · Введите слово на слух", "ブラインド綴り · 音声を聞いて単語を入力", "받아쓰기 · 들리는 대로 철자 입력", 'Dictado a ciegas · Escribe lo que escuchas', "إملاء أعمى · اكتب الكلمة التي تسمعها")
    _add(T, "card_blind_ph", "输入完整单词后按 Enter 校验…", "輸入完整單詞後按 Enter 校驗…", "Type the full word & press Enter…", "Vollständiges Wort eintippen & Enter drücken…", "Tapez le mot entier puis Entrée…", "Введите слово целиком и нажмите Enter…", "単語全体を入力して Enter…", "전체 단어를 입력 후 Enter…", 'Escribe la palabra completa y pulsa Enter…', "اكتب الكلمة كاملة واضغط Enter…")
    _add(T, "card_btn_hint1", "💡 提示字母 (F1)", "💡 提示字母 (F1)", "💡 Hint (F1)", "💡 Hinweis (F1)", "💡 Indice (F1)", "💡 Подсказка (F1)", "💡 ヒント (F1)", "💡 힌트 (F1)", '💡 Pista (F1)', "💡 تلميح (F1)")
    _add(T, "card_btn_peek", "👁 看一眼 (Alt)", "👁 看一眼 (Alt)", "👁 Peek (Alt)", "👁 Spicken (Alt)", "👁 Aperçu (Alt)", "👁 Подглядеть (Alt)", "👁 少し見る (Alt)", "👁 살짝 보기 (Alt)", '👁 Mirar (Alt)', "👁 نظرة سريعة (Alt)")
    _add(T, "card_btn_skip", "查看答案 (Space)", "查看答案 (Space)", "⏭ Flip Card (Space)", "⏭ Umdrehen (Space)", "⏭ Retourner (Space)", "⏭ Ответ (Space)", "⏭ めくる (Space)", "⏭ 넘기기 (Space)", '⏭ Voltear (Space)', "⏭ تخطي للوجه الخلفي (Space)")
    _add(T, "card_listen_title", "纯盲听训练 · 听音反应词义", "純盲聽訓練 · 聽音反應詞義", "Blind Listening · Recall meaning from audio", "Hörtraining · Bedeutung nur per Audio abrufen", "Écoute pure · Retrouvez le sens à l'oral", "Аудирование · Вспомните значение на слух", "リスニング練習 · 音だけで意味を想起", "순수 듣기 · 소리만으로 뜻 떠올리기", 'Escucha pura · Recuerda el significado', "استماع صافي · تذكّر المعنى من الصوت")
    _add(T, "card_listen_sub", "不看拼写和中文，直接听声音想出意思", "不看拼寫和中文，直接聽聲音想出意思", "Recall the meaning straight from sound alone", "Ohne Text direkt aus dem Klang erschließen", "Devinez le sens sans texte affiché", "Вспомните перевод без текста и подсказок", "文字を見ずに音だけで意味を思い出しましょう", "철자와 뜻 없이 소리만 듣고 떠올려 보세요", 'Recuerda el significado solo a partir del audio', "تذكر المعنى مباشرة من الصوت دون نص")
    _add(T, "card_listen_replay", "🔊 重播 (R)", "🔊 重播 (R)", "🔊 Replay (R)", "🔊 Wiederholen (R)", "🔊 Réécouter (R)", "🔊 Повтор (R)", "🔊 再再生 (R)", "🔊 다시 듣기 (R)", '🔊 Repetir (R)', "🔊 إعادة (R)")
    _add(T, "card_listen_flip", "👁 翻面验证 (Space)", "👁 翻面驗證 (Space)", "👁 Check Answer (Space)", "👁 Antwort zeigen (Space)", "👁 Vérifier (Space)", "👁 Проверить (Space)", "👁 答えを見る (Space)", "👁 정답 확인 (Space)", '👁 Ver respuesta (Space)', "👁 عرض الإجابة (Space)")
    _add(T, "card_kbd_lbl", "⌨ 快捷键 ▾", "⌨ 快捷鍵 ▾", "⌨ Shortcuts ▾", "⌨ Kürzel ▾", "⌨ Raccourcis ▾", "⌨ Клавиши ▾", "⌨ ショートカット ▾", "⌨ 단축키 ▾", '⌨ Atajos ▾', "⌨ الاختصارات ▾")
    _add(T, "card_back_syl", "音节", "音節", "Syllables", "Silben", "Syllabes", "Слоги", "音節", "음절", 'Sílabas', "المقاطع")
    _add(T, "card_res_mastered", "🎉 已攻克 · 移出错词本", "🎉 已攻克 · 移出錯詞本", "🎉 Mastered · Cleared from Mistakes", "🎉 Gemeistert · Aus Fehlerbuch entfernt", "🎉 Maîtrisé · Retiré des erreurs", "🎉 Освоено · Убрано из ошибок", "🎉 習得 · 苦手リスト解除", "🎉 정복 완료 · 오답노트 해제", '🎉 Dominada · Quitada de Errores', "🎉 تم الإتقان · أزيل من الأخطاء")
    _add(T, "card_res_copy", "✓ 跟打完成", "✓ 跟打完成", "✓ Copy practice complete", "✓ Abschreibübung abgeschlossen", "✓ Copie terminée", "✓ Списывание завершено", "✓ 見ながら入力完了", "✓ 따라 쓰기 완료", "✓ Copia completada", "✓ اكتمل تدريب النسخ")
    _add(T, "card_res_pass", "✅ 一次拼写全对", "✅ 一次拼寫全對", "✅ Nailed on 1st Try", "✅ Sofort richtig", "✅ Réussi du 1er coup", "✅ Верно с 1-й попытки", "✅ 一発正解", "✅ 첫 시도 정답", '✅ Perfecto al 1.er intento', "✅ إتقان من المحاولة الأولى")
    _add(T, "card_res_corr", "🔁 已纠错巩固", "🔁 已糾錯鞏固", "🔁 Corrected", "🔁 Korrigiert", "🔁 Corrigé", "🔁 Исправлено", "🔁 修正完了", "🔁 교정 완료", '🔁 Corregida', "🔁 تم التصحيح")
    _add(T, "card_fsrs_tip", "建议按 1 重来 / 2 困难", "建議按 1 重來 / 2 困難", "Tip: Rate Again (1) / Hard (2)", "Tipp: Nochmals (1) / Schwer (2)", "Conseil : À revoir (1) / Difficile (2)", "Совет: Снова (1) / Трудно (2)", "おすすめ評価：1 もう一度 / 2 難しい", "추천 평가: 1 다시 / 2 어려움", 'Sugerencia: Otra vez (1) / Difícil (2)', "نصيحة: أعد (1) أو صعب (2)")

    # ---- Browser UI ----
    _add(T, "br_col_mastery", "综合掌握", "綜合掌握", "Mastery", "Beherrschung", "Maîtrise", "Освоение", "総合習熟", "종합 숙련", 'Dominio', "الإتقان")
    _add(T, "br_unstudied", "未学", "未學", "New", "Neu", "Nouveau", "Новое", "未学習", "미학습", 'Nuevo', "جديد")
    _add(T, "br_filter", "筛选:", "篩選:", "Filter:", "Filter:", "Filtre :", "Фильтр:", "絞込:", "필터:", 'Filtro:', "تصفية:")
    _add(T, "br_all_decks", "全部词库", "全部詞庫", "All Decks", "Alle Stapel", "Tous paquets", "Все колоды", "全デッキ", "전체 덱", 'Todos los mazos', "كل المجموعات")
    _add(T, "br_pick_deck_first", "先选词库", "先選詞庫", "Pick Deck First", "Erst Stapel wählen", "Choisir un paquet", "Выберите колоду", "先にデッキ選択", "먼저 덱 선택", 'Elige un mazo', "اختر مجموعة أولاً")
    _add(T, "br_all_groups", "全部分组", "全部分組", "All Groups", "Alle Gruppen", "Tous groupes", "Все группы", "全グループ", "전체 그룹", 'Todos los grupos', "كل المجموعات")
    _add(T, "br_studied", "已学词汇", "已學詞彙", "Studied", "Gelernt", "Étudiés", "Изучено", "学習済み", "학습 완료", 'Estudiadas', "تمت دراستها")
    _add(T, "br_detail", "单词详情", "單詞詳情", "Word Detail", "Wortdetails", "Détail mot", "О слове", "単語詳細", "단어 상세", 'Detalle', "تفاصيل الكلمة")
    _add(T, "br_editor", "编辑框", "編輯框", "Editor", "Editor", "Éditeur", "Редактор", "編集欄", "편집기", 'Editor', "المحرر")
    _add(T, "br_ctx_detail", "查看单词掌握详情", "檢視單詞掌握詳情", "View Word Mastery Details", "Wortbeherrschung ansehen", "Voir détails de maîtrise", "Подробности освоения", "単語の習熟度詳細を見る", "단어 숙련도 상세 보기", 'Ver detalles de dominio', "عرض تفاصيل إتقان الكلمة")
    _add(T, "br_view_mix_display", "混合显示单词、词组与短句", "混合顯示單詞、片語與短句", "Mix Words, Phrases & Sentences", "Wörter, Wendungen & Sätze mischen", "Mélanger mots, expressions et phrases", "Смешивать слова, фразы и предложения", "単語・熟語・短文を混在表示", "단어·숙어·문장 혼합 표시", "Mezclar palabras, frases y oraciones", "خلط الكلمات والعبارات والجمل")
    _add(T, "br_det_title", "{word} · 掌握详情", "{word} · 掌握詳情", "{word} · Mastery Details", "{word} · Beherrschung", "{word} · Maîtrise", "{word} · Освоение", "{word} · 習熟詳細", "{word} · 숙련 상세", '{word} · Detalle de dominio', "{word} · تفاصيل الإتقان")
    _add(T, "br_det_sec_skills", "能力掌握详情", "能力掌握詳情", "Skill Mastery Breakdown", "Fähigkeitsaufschlüsselung", "Détail des compétences", "Навыки по слову", "スキル別習熟度", "능력별 숙련도 상세", 'Desglose de habilidades', "تفصيل المهارات")
    _add(T, "br_det_sec_mean", "释义与例句", "釋義與例句", "Meanings & Examples", "Bedeutung & Beispiele", "Définitions et exemples", "Значение и примеры", "意味と例文", "뜻 및 예문", 'Significados y ejemplos', "المعاني والأمثلة")

    # ---- Deck Context Menu & Tools Menu ----
    _add(T, "dmenu_groups", "按组选练此词库", "按組選練此詞庫", "Practice by 20-Word Group", "In 20er-Gruppen üben", "Pratiquer par groupes", "По группам (20 слов)", "20語グループ別練習", "20단어 그룹별 학습", 'Practicar en grupos de 20', "التدرب بمجموعات 20 كلمة")
    _add(T, "dmenu_plus10", "今日加学 10 新词", "今日加學 10 新詞", "Add +10 New Words Today", "+10 Neue Wörter heute", "+10 Nouveaux mots auj.", "+10 Новых слов сегодня", "今日 +10 新規単語を追加", "오늘 새 단어 +10개 추가", '+10 nuevas hoy', "إضافة 10 كلمات جديدة اليوم")
    _add(T, "dmenu_plan", "调整学习计划…", "調整學習計畫…", "Adjust Study Plan…", "Lernplan anpassen…", "Plan d'étude…", "План обучения…", "学習プラン設定…", "학습 계획 조정…", 'Plan de estudio…', "تعديل خطة الدراسة…")
    _add(T, "dmenu_rename", "重命名", "重新命名", "Rename", "Umbenennen", "Renommer", "Переименовать", "名前を変更", "이름 바꾸기", 'Renombrar', "إعادة التسمية")
    _add(T, "dmenu_export", "导出词库", "匯出詞庫", "Export Deck", "Exportieren", "Exporter", "Экспорт", "エクスポート", "내보내기", 'Exportar mazo', "تصدير")
    _add(T, "dmenu_delete", "删除词库", "刪除詞庫", "Delete Deck", "Löschen", "Supprimer", "Удалить", "削除", "삭제", 'Eliminar mazo', "حذف")

    # ---- Stats Overview / Self-Test / Free Practice / Quick Add ----
    _add(T, "stats_title", "学习数据与进度总览", "學習數據與進度總覽", "Learning Overview & Analytics", "Lernübersicht & Analyse", "Aperçu et analyses", "Обзор обучения", "学習データ概要", "학습 데이터 및 진행 현황", 'Resumen de estudio y análisis', "نظرة عامة على التعلم")
    _add(T, "stats_tab_ov", "学习总览", "學習總覽", "Overview", "Übersicht", "Aperçu", "Обзор", "学習概要", "학습 개요", 'Resumen', "نظرة عامة")
    _add(T, "stats_tab_charts", "详细图表", "詳細圖表", "Charts", "Diagramme", "Graphiques", "Графики", "詳細グラフ", "상세 차트", 'Gráficos', "رسوم بيانية")
    _add(T, "stats_native_btn", "高级统计报表", "進階統計報表", "Advanced FSRS Report", "Erweiterte FSRS-Statistik", "Rapports FSRS avancés", "Расширенная статистика", "詳細 FSRS レポート", "고급 FSRS 통계", 'Informes FSRS avanzados', "تقرير FSRS المتقدم")

    _add(T, "quiz_title", "自主抽测与词汇量筛查", "自主抽測與詞彙量篩查", "Self-Test & Vocab Check", "Selbsttest & Wortschatz", "Auto-test & Vocabulaire", "Самотест и словарный запас", "自己テストと語彙数診断", "자가 테스트 및 어휘력 진단", 'Autotest y nivel de vocabulario', "اختبار ذاتي ومقياس المفردات")
    _add(T, "quiz_exam_title", "考试", "考試", "Exam", "Prüfung", "Examen", "Экзамен", "試験", "시험", 'Examen', "امتحان")
    _add(T, "quiz_practice_btn", "自主测试", "自主測試", "Self-Test", "Selbsttest", "Auto-test", "Самотест", "自己テスト", "자가 테스트", 'Autotest', "اختبار ذاتي")
    _add(T, "quiz_start", "开始自测", "開始自測", "Start Quiz", "Test starten", "Démarrer le test", "Начать тест", "テスト開始", "테스트 시작", 'Iniciar test', "بدء الاختبار")
    _add(T, "quiz_start_exam", "开始考试", "開始考試", "Start Exam", "Prüfung starten", "Démarrer l'examen", "Начать экзамен", "試験開始", "시험 시작", 'Iniciar examen', "بدء الامتحان")

    _add(T, "fp_title", "自由练习 & 按组自选", "自由練習 & 按組自選", "Free Practice & Groups", "Freies Üben & Gruppen", "Pratique libre & Groupes", "Свободная практика", "自由練習・グループ選択", "자유 학습 및 그룹 선택", 'Práctica libre y grupos', "تدريب حر ومجموعات")
    _add(T, "qa_title", "快速记生词", "快速記生詞", "Quick Add Word", "Schnell Wort hinzufügen", "Ajout rapide de mot", "Быстро добавить слово", "単語クイック追加", "단어 빠른 추가", 'Añadir palabra rápido', "إضافة سريعة لكلمة")
    _add(T, "qa_lookup", "🔍 自动查词", "🔍 自動查詞", "🔍 Auto Lookup", "🔍 Nachschlagen", "🔍 Rechercher", "🔍 Автопоиск", "🔍 自動検索", "🔍 자동 검색", '🔍 Buscar', "🔍 بحث تلقائي")
    _add(T, "qa_save", "保存并自动配音", "儲存並自動配音", "Save & Fetch Audio", "Speichern & Audio laden", "Enregistrer + Audio", "Сохранить + озвучка", "保存して音声取得", "저장 및 발음 가져오기", 'Guardar y audio', "حفظ وجلب النطق")

    _build_extended_translations(T)
    _add(T, "set_close_action_lbl", "点击窗口关闭按钮时：", "點擊視窗關閉按鈕時：", "When closing the window:", "Beim Schließen des Fensters:", "À la fermeture de la fenêtre :", "При закрытии окна:", "ウィンドウを閉じるとき：", "창을 닫을 때:", "Al cerrar la ventana:", "عند إغلاق النافذة:")
    _add(T, "set_close_action_exit", "退出程序", "結束程式", "Quit the app", "Programm beenden", "Quitter l’application", "Выйти из программы", "アプリを終了", "프로그램 종료", "Salir de la aplicación", "إنهاء التطبيق")
    _add(T, "set_close_action_tray", "最小化到系统托盘（后台运行）", "最小化到系統匣（背景執行）", "Minimize to system tray (keep running)", "In den Infobereich minimieren (läuft weiter)", "Réduire dans la zone de notification (reste actif)", "Свернуть в трей (продолжить работу)", "システムトレイに最小化（常駐）", "시스템 트레이로 최소화 (백그라운드 실행)", "Minimizar a la bandeja del sistema (sigue activo)", "تصغير إلى شريط النظام (يستمر بالعمل)")
    _add(T, "tray_open", "打开 Antiempty Desk", "開啟 Antiempty Desk", "Open Antiempty Desk", "Antiempty Desk öffnen", "Ouvrir Antiempty Desk", "Открыть Antiempty Desk", "Antiempty Desk を開く", "Antiempty Desk 열기", "Abrir Antiempty Desk", "فتح Antiempty Desk")
    _add(T, "tray_exit", "退出", "結束", "Quit", "Beenden", "Quitter", "Выход", "終了", "종료", "Salir", "إنهاء")
    _add(T, "tray_hint", "Antiempty Desk 仍在后台运行，点击托盘图标即可重新打开；在托盘菜单中选择「退出」可完全关闭。", "Antiempty Desk 仍在背景執行，點擊系統匣圖示即可重新開啟；在選單中選擇「結束」可完全關閉。", "Antiempty Desk is still running in the background. Click the tray icon to reopen it, or choose Quit from the tray menu to exit completely.", "Antiempty Desk läuft weiter im Hintergrund. Klicke auf das Symbol im Infobereich, um es zu öffnen, oder wähle „Beenden“, um es ganz zu schließen.", "Antiempty Desk continue de fonctionner en arrière-plan. Cliquez sur l’icône de la zone de notification pour le rouvrir, ou choisissez « Quitter » pour le fermer complètement.", "Antiempty Desk продолжает работать в фоне. Нажмите на значок в трее, чтобы открыть его снова, или выберите «Выход», чтобы закрыть полностью.", "Antiempty Desk はバックグラウンドで動作中です。トレイのアイコンをクリックすると再度開き、メニューの「終了」で完全に閉じます。", "Antiempty Desk가 백그라운드에서 계속 실행 중입니다. 트레이 아이콘을 클릭하면 다시 열 수 있고, 메뉴의 「종료」로 완전히 닫을 수 있습니다.", "Antiempty Desk sigue en ejecución en segundo plano. Haz clic en el icono de la bandeja para abrirlo de nuevo, o elige «Salir» para cerrarlo por completo.", "ما زال Antiempty Desk يعمل في الخلفية. انقر على أيقونة شريط النظام لإعادة فتحه، أو اختر «إنهاء» لإغلاقه تمامًا.")
    _add(T, "onb_support_note", "如果本软件对你的生活学习有所帮助，欢迎前往「设置 → 关于」或仓库主页赞助一杯咖啡，支持作者持续维护与迭代。", "如果本軟體對你的生活學習有所幫助，歡迎前往「設定 → 關於」或倉庫主頁贊助一杯咖啡，支持作者持續維護與迭代。", "If this app helps your life and studies, you are welcome to buy the author a coffee via Settings → About or the repository page to support ongoing maintenance and updates.", "Wenn dir diese App im Alltag und beim Lernen hilft, kannst du den Autor über „Einstellungen → Über“ oder die Repository-Seite mit einem Kaffee unterstützen – für laufende Pflege und Weiterentwicklung.", "Si cette application vous aide au quotidien et dans vos études, vous pouvez offrir un café à l’auteur via « Réglages → À propos » ou la page du dépôt, pour soutenir sa maintenance et ses évolutions.", "Если приложение помогает вам в жизни и учёбе, вы можете угостить автора кофе через «Настройки → О программе» или страницу репозитория — это поддержит развитие и поддержку проекта.", "このアプリが生活や学習の助けになったら、「設定 → 概要」またはリポジトリのページから、コーヒー1杯分の支援で継続的なメンテナンスと改善を応援していただけると嬉しいです。", "이 앱이 생활과 학습에 도움이 되었다면 「설정 → 정보」 또는 저장소 페이지에서 커피 한 잔으로 지속적인 유지보수와 개선을 응원해 주세요.", "Si esta aplicación te ayuda en tu vida y tus estudios, puedes invitar al autor a un café desde «Ajustes → Acerca de» o la página del repositorio para apoyar su mantenimiento y mejora continua.", "إذا كان هذا التطبيق مفيدًا لحياتك ودراستك، يمكنك دعم المطوّر بفنجان قهوة عبر «الإعدادات ← حول» أو صفحة المستودع لدعم الصيانة والتطوير المستمر.")

    return T


def _build_extended_translations(T: dict[str, dict[str, str]]) -> None:
    """Populate complete 10-language translations for all secondary views, dialogs & runtime prompts."""

    # ---- Study Languages & Bottom Bar & Native Browser Overrides ----
    _add(T, "study_lang_en", "英语", "英語", "English", "Englisch", "Anglais", "Английский", "英語", "영어", "Inglés", "الإنجليزية")
    _add(T, "study_lang_es", "西班牙语", "西班牙語", "Spanish", "Spanisch", "Espagnol", "Испанский", "スペイン語", "스페인어", "Español", "الإسبانية")
    _add(T, "study_lang_fr", "法语", "法語", "French", "Französisch", "Français", "Французский", "フランス語", "프랑스어", "Francés", "الفرنسية")
    _add(T, "study_lang_de", "德语", "德語", "German", "Deutsch", "Allemand", "Немецкий", "ドイツ語", "독일어", "Alemán", "الألمانية")
    _add(T, "study_lang_ru", "俄语", "俄語", "Russian", "Russisch", "Russe", "Русский", "ロシア語", "러시아어", "Ruso", "الروسية")
    _add(T, "study_lang_en_short", "英", "英", "EN", "EN", "EN", "EN", "英", "EN", "EN", "EN")
    _add(T, "study_lang_es_short", "西", "西", "ES", "ES", "ES", "ES", "西", "ES", "ES", "ES")
    _add(T, "study_lang_fr_short", "法", "法", "FR", "FR", "FR", "FR", "仏", "FR", "FR", "FR")
    _add(T, "study_lang_de_short", "德", "德", "DE", "DE", "DE", "DE", "独", "DE", "DE", "DE")
    _add(T, "study_lang_ru_short", "俄", "俄", "RU", "RU", "RU", "RU", "露", "RU", "RU", "RU")

    _add(T, "bottom_deck_options", "词库选项", "詞庫選項", "Deck Options", "Stapeloptionen", "Options du paquet", "Опции колоды", "デッキ設定", "덱 옵션", "Opciones", "خيارات المجموعة")
    _add(T, "br_sidebar_filter", "侧边栏筛选条件", "側邊欄篩選條件", "Sidebar filter", "Seitenleistenfilter", "Filtre de la barre latérale", "Фильтр боковой панели", "サイドバーフィルタ", "사이드바 필터", "Filtro de barra lateral", "تصفية الشريط الجانبي")
    _add(T, "br_col_sort_field", "排序字段", "排序欄位", "Sort Field", "Sortierfeld", "Champ de tri", "Поле сортировки", "ソートフィールド", "정렬 필드", "Campo de orden", "حقل الفرز")
    _add(T, "br_col_card_template", "词条模板", "詞條範本", "Card", "Karte", "Carte", "Карточка", "カード", "카드", "Tarjeta", "البطاقة")
    _add(T, "br_col_due", "到期", "到期", "Due", "Fällig", "Échéance", "Срок", "期日", "예정", "Vencimiento", "الاستحقاق")
    _add(T, "br_col_deck", "词库", "詞庫", "Deck", "Stapel", "Paquet", "Колода", "デッキ", "덱", "Mazo", "المجموعة")
    _add(T, "br_col_tags", "标签", "標籤", "Tags", "Schlagwörter", "Étiquettes", "Метки", "タグ", "태그", "Etiquetas", "الوسوم")
    _add(T, "br_col_notetype", "笔记模板", "筆記範本", "Note Type", "Notiztyp", "Type de note", "Тип записи", "ノートタイプ", "노트 유형", "Tipo de nota", "نوع الملاحظة")
    _add(T, "br_col_ivl", "间隔", "間隔", "Interval", "Intervall", "Intervalle", "Интервал", "間隔", "간격", "Intervalo", "الفاصل")
    _add(T, "br_col_ease", "简易度", "簡易度", "Ease", "Leichtigkeit", "Facilité", "Лёгкость", "易しさ", "난이도", "Facilidad", "السهولة")
    _add(T, "br_col_lapses", "遗忘", "遺忘", "Lapses", "Fehlschläge", "Oublis", "Провалы", "忘却", "오답", "Fallos", "الأخطاء")
    _add(T, "br_col_reps", "复习", "複習", "Reviews", "Wiederholungen", "Révisions", "Повторы", "復習回数", "복습", "Repasos", "المراجعات")
    _add(T, "br_due_new_fmt", "新词 #{n}", "新詞 #{n}", "New #{n}", "Neu #{n}", "Nouvelle #{n}", "Новая #{n}", "新規 #{n}", "새 카드 #{n}", "Nueva #{n}", "جديدة #{n}")

    # ---- Weekdays & Short Dates ----
    _add(T, "wk_mon", "周一", "週一", "Mon", "Mo", "Lun", "Пн", "月曜", "월요일", "Lun", "الإثنين")
    _add(T, "wk_tue", "周二", "週二", "Tue", "Di", "Mar", "Вт", "火曜", "화요일", "Mar", "الثلاثاء")
    _add(T, "wk_wed", "周三", "週三", "Wed", "Mi", "Mer", "Ср", "水曜", "수요일", "Mié", "الأربعاء")
    _add(T, "wk_thu", "周四", "週四", "Thu", "Do", "Jeu", "Чт", "木曜", "목요일", "Jue", "الخميس")
    _add(T, "wk_fri", "周五", "週五", "Fri", "Fr", "Ven", "Пт", "金曜", "금요일", "Vie", "الجمعة")
    _add(T, "wk_sat", "周六", "週六", "Sat", "Sa", "Sam", "Сб", "土曜", "토요일", "Sáb", "السبت")
    _add(T, "wk_sun", "周日", "週日", "Sun", "So", "Dim", "Вс", "日曜", "일요일", "Dom", "الأحد")
    _add(T, "wk_s_mon", "一", "一", "M", "M", "L", "П", "月", "월", "L", "ن")
    _add(T, "wk_s_tue", "二", "二", "T", "D", "M", "В", "火", "화", "M", "ث")
    _add(T, "wk_s_wed", "三", "三", "W", "M", "M", "С", "水", "수", "X", "ر")
    _add(T, "wk_s_thu", "四", "四", "T", "D", "J", "Ч", "木", "목", "J", "خ")
    _add(T, "wk_s_fri", "五", "五", "F", "F", "V", "П", "金", "금", "V", "ج")
    _add(T, "wk_s_sat", "六", "六", "S", "S", "S", "С", "土", "토", "S", "س")
    _add(T, "wk_s_sun", "日", "日", "S", "S", "D", "В", "日", "일", "D", "ح")
    _add(T, "day_tom", "明", "明", "Tom", "Mrg", "Dem", "Звт", "明日", "내일", "Mañ", "غدًا")
    _add(T, "day_dat", "后", "後", "+2d", "+2T", "J+2", "+2д", "明後", "모레", "+2d", "+2ي")
    _add(T, "day_today", "今", "今", "Tod", "Hte", "Auj", "Сег", "今日", "오늘", "Hoy", "اليوم")

    # ---- Heatmap / Goal Compass / Recommended Steps ----
    _add(T, "role_core_default", "主攻核心词", "主攻核心詞", "Core Deck", "Hauptstapel", "Paquet principal", "Основная колода", "メイン単語帳", "핵심 단어장", "Mazo principal", "المجموعة الرئيسية")
    _add(T, "role_adv_default", "进阶词", "進階詞", "Advanced Deck", "Aufbaustapel", "Paquet avancé", "Продвинутая", "上級単語帳", "심화 단어장", "Mazo avanzado", "المجموعة المتقدمة")
    _add(T, "role_phr_default", "口语短语", "口語短語", "Phrases Deck", "Phrasen", "Expressions", "Фразы", "フレーズ集", "회화 표현집", "Frases", "العبارات")
    _add(T, "role_vocab_default", "我的生词本", "我的生詞本", "Vocabulary Notebook", "Vokabelheft", "Carnet de vocabulaire", "Мой словарь", "マイ単語帳", "나의 단어장", "Mi vocabulario", "دفتر المفردات")
    _add(T, "heat_goal_default", "学习目标", "學習目標", "Study Goal", "Lernziel", "Objectif", "Цель обучения", "学習目標", "학습 목표", "Objetivo", "هدف الدراسة")
    _add(T, "heat_milestone_tag", "（长期里程碑）", "（長期里程碑）", "(Long-Term Milestone)", "(Langfristiges Ziel)", "(Objectif long terme)", "(Долгосрочная цель)", "（長期マイルストーン）", "(장기 목표)", "(Meta a largo plazo)", "(هدف طويل المدى)")
    _add(T, "heat_learned_nums", "已学 <b>{s}</b> / {t} 词 ({p}%) · 稳固 <b>{m}</b> 词", "已學 <b>{s}</b> / {t} 詞 ({p}%) · 穩固 <b>{m}</b> 詞", "Studied <b>{s}</b> / {t} ({p}%) · Mature <b>{m}</b>", "Gelernt <b>{s}</b> / {t} ({p}%) · Gefestigt <b>{m}</b>", "Étudiés <b>{s}</b> / {t} ({p}%) · Acquis <b>{m}</b>", "Изучено <b>{s}</b> / {t} ({p}%) · Закрепл. <b>{m}</b>", "学習済 <b>{s}</b> / {t} 語 ({p}%) · 定着 <b>{m}</b> 語", "학습 <b>{s}</b> / {t} ({p}%) · 정착 <b>{m}</b>", "Estudiadas <b>{s}</b> / {t} ({p}%) · Maduras <b>{m}</b>", "مدروس <b>{s}</b> / {t} ({p}%) · راسخ <b>{m}</b>")
    _add(T, "heat_pace_nodata_exam", "倒计时 <b>{d}</b> 天 · 保持每日复习与拼写节奏", "倒數計時 <b>{d}</b> 天 · 保持每日複習與拼寫節奏", "<b>{d}</b> days left · Keep up daily reviews & spelling", "Noch <b>{d}</b> Tage · Täglichen Lernrhythmus halten", "J-<b>{d}</b> · Gardez votre rythme quotidien", "Осталось <b>{d}</b> дн. · Держите ежедневный темп", "残り <b>{d}</b> 日 · 毎日の復習リズムを維持", "남은 <b>{d}</b>일 · 매일 복습 리듬 유지", "Quedan <b>{d}</b> días · Mantén tu ritmo diario", "متبقي <b>{d}</b> يومًا · حافظ على المراجعة اليومية")
    _add(T, "heat_pace_nodata_daily", "{goal} · 保持每日复习与拼写节奏（可在设置中绑定词库）", "{goal} · 保持每日複習與拼寫節奏（可在設定中綁定詞庫）", "{goal} · Keep up daily study (bind a deck in Settings)", "{goal} · Täglichen Rhythmus halten (Stapel in Einstellungen zuordnen)", "{goal} · Maintenez le rythme (associez un paquet dans Paramètres)", "{goal} · Держите ежедневный темп (привяжите колоду в настройках)", "{goal} · 毎日の学習を維持（設定でデッキを紐付け可能）", "{goal} · 매일 학습 유지 (설정에서 단어장 연결 가능)", "{goal} · Mantén tu ritmo diario (asigna un mazo en Ajustes)", "{goal} · حافظ على الدراسة اليومية (اربط مجموعة في الإعدادات)")
    _add(T, "heat_pace_all_exam", "「{deck}」已全部开启！考前还有 <b>{d}</b> 天巩固冲刺", "「{deck}」已全部開啟！考前還有 <b>{d}</b> 天鞏固衝刺", '"{deck}" all unlocked! <b>{d}</b> days left to consolidate', '„{deck}“ komplett gestartet! Noch <b>{d}</b> Tage zum Festigen', '« {deck} » entièrement entamé ! <b>{d}</b> jours pour consolider', 'Колода «{deck}» открыта целиком! До экзамена <b>{d}</b> дн.', "「{deck}」は全て開始済！試験まであと <b>{d}</b> 日で総仕上げ", "'{deck}' 전체 시작 완료! 시험까지 <b>{d}</b>일 집중 복습", '«{deck}» desbloqueado. Quedan <b>{d}</b> días para consolidar', 'تم فتح «{deck}» بالكامل! متبقي <b>{d}</b> يومًا للترسيخ')
    _add(T, "heat_pace_all_daily", "「{deck}」已全部开启！保持每日复习巩固", "「{deck}」已全部開啟！保持每日複習鞏固", '"{deck}" all unlocked! Keep reviewing daily', '„{deck}“ komplett gestartet! Täglich weiter festigen', '« {deck} » entièrement entamé ! Continuez les révisions', 'Колода «{deck}» открыта! Продолжайте ежедневные повторы', "「{deck}」は全て開始済！毎日の復習を続けましょう", "'{deck}' 전체 시작 완료! 매일 복습을 유지하세요", '«{deck}» desbloqueado. Sigue repasando a diario', 'تم فتح «{deck}» بالكامل! واصل المراجعة اليومية')
    _add(T, "heat_pace_ok_exam", "按当前 <b>{spd}</b> 词/天：预计 <b>{need}</b> 天学完（{date}），考前留 <b>{buf}</b> 天全面冲刺", "按目前 <b>{spd}</b> 詞/天：預計 <b>{need}</b> 天學完（{date}），考前留 <b>{buf}</b> 天全面衝刺", "At <b>{spd}</b>/day: finishes in <b>{need}</b>d ({date}), leaving <b>{buf}</b>d buffer", "Bei <b>{spd}</b>/Tag: fertig in <b>{need}</b>T ({date}), <b>{buf}</b>T Puffer", "À <b>{spd}</b>/jour : fini en <b>{need}</b>j ({date}), marge de <b>{buf}</b>j", "При темпе <b>{spd}</b>/день: финиш через <b>{need}</b> дн. ({date}), запас <b>{buf}</b> дн.", "現在 <b>{spd}</b> 語/日：あと <b>{need}</b> 日で完了（{date}）、試験前余裕 <b>{buf}</b> 日", "현재 <b>{spd}</b>/일 기준: <b>{need}</b>일 후 완료 ({date}), 시험 전 <b>{buf}</b>일 여유", "A <b>{spd}</b>/día: listo en <b>{need}</b> d. ({date}), margen de <b>{buf}</b> d.", "بمعدل <b>{spd}</b>/يوم: ينتهي خلال <b>{need}</b> يومًا ({date}) مع هامش <b>{buf}</b> يومًا")
    _add(T, "heat_pace_tight_exam", "按当前 <b>{spd}</b> 词/天预计需 <b>{need}</b> 天，建议在「学习计划」适当提高每日新词", "按目前 <b>{spd}</b> 詞/天預計需 <b>{need}</b> 天，建議在「學習計畫」適當提高每日新詞", "At <b>{spd}</b>/day it takes <b>{need}</b>d — consider raising daily new limit", "Bei <b>{spd}</b>/Tag dauert es <b>{need}</b>T – Tagesziel ggf. erhöhen", "À <b>{spd}</b>/jour il faut <b>{need}</b>j — augmentez le quota quotidien", "При <b>{spd}</b>/день нужно <b>{need}</b> дн. — стоит увеличить дневной лимит", "<b>{spd}</b> 語/日では <b>{need}</b> 日必要です。学習プランで新規上限を上げましょう", "<b>{spd}</b>/일로는 <b>{need}</b>일 소요 — 학습 계획에서 일일 새 단어를 늘려보세요", "A <b>{spd}</b>/día tomará <b>{need}</b> d. — sube el límite diario en Plan", "بمعدل <b>{spd}</b>/يوم يلزم <b>{need}</b> يومًا — يفضل رفع الحد اليومي")
    _add(T, "heat_pace_daily", "按当前 <b>{spd}</b> 词/天：预计 <b>{need}</b> 天学完（{date}）", "按目前 <b>{spd}</b> 詞/天：預計 <b>{need}</b> 天學完（{date}）", "At <b>{spd}</b>/day: finishes in <b>{need}</b>d ({date})", "Bei <b>{spd}</b>/Tag: fertig in <b>{need}</b>T ({date})", "À <b>{spd}</b>/jour : terminé en <b>{need}</b>j ({date})", "При <b>{spd}</b>/день: финиш через <b>{need}</b> дн. ({date})", "現在 <b>{spd}</b> 語/日：あと <b>{need}</b> 日で完了（{date}）", "현재 <b>{spd}</b>/일 기준: <b>{need}</b>일 후 완료 ({date})", "A <b>{spd}</b>/día: listo en <b>{need}</b> d. ({date})", "بمعدل <b>{spd}</b>/يوم: ينتهي خلال <b>{need}</b> يومًا ({date})")
    _add(T, "heat_pace_paused", "当前暂停推新，可在「{deck}」学习计划调整每日新词", "目前暫停推新，可在「{deck}」學習計畫調整每日新詞", 'New cards paused — adjust daily limit in "{deck}" Study Plan', 'Neue Karten pausiert – im Lernplan von „{deck}“ anpassbar', 'Nouveaux en pause — ajustez dans le plan de « {deck} »', 'Новые на паузе — измените лимит в плане колоды «{deck}»', "新規は停止中です。「{deck}」の学習プランから変更できます", "새 단어 일시정지 중 — '{deck}' 학습 계획에서 조정 가능", 'Nuevas en pausa — ajústalo en el plan de «{deck}»', 'الكلمات الجديدة متوقفة — عدّلها في خطة «{deck}»')
    _add(T, "heat_life_row", "累计打卡 <b>{days}</b> 天 · 实学 <b>{words}</b> 词（{revs} 次作答） · 专注 <b>{hrs}</b> 小时", "累計打卡 <b>{days}</b> 天 · 實學 <b>{words}</b> 詞（{revs} 次作答） · 專注 <b>{hrs}</b> 小時", "<b>{days}</b> active days · <b>{words}</b> words ({revs} reviews) · <b>{hrs}</b>h focused", "<b>{days}</b> Lerntage · <b>{words}</b> Wörter ({revs} Wdh.) · <b>{hrs}</b> Std.", "<b>{days}</b> j actifs · <b>{words}</b> mots ({revs} rép.) · <b>{hrs}</b> h", "Всего <b>{days}</b> дн. · <b>{words}</b> слов ({revs} отв.) · <b>{hrs}</b> ч.", "累計 <b>{days}</b> 日 · <b>{words}</b> 語（{revs} 回回答） · <b>{hrs}</b> 時間", "누적 <b>{days}</b>일 · <b>{words}</b>단어 ({revs}회 응답) · <b>{hrs}</b>시간", "<b>{days}</b> días · <b>{words}</b> palabras ({revs} repasos) · <b>{hrs}</b> h", "<b>{days}</b> يومًا · <b>{words}</b> كلمة ({revs} إجابة) · <b>{hrs}</b> ساعة")
    _add(T, "heat_vocab_est", "词汇量 ≈{v}", "詞彙量 ≈{v}", "Vocab ≈{v}", "Wortschatz ≈{v}", "Vocabulaire ≈{v}", "Словарный запас ≈{v}", "推定語彙 ≈{v}", "추정 어휘 ≈{v}", "Vocabulario ≈{v}", "المفردات ≈{v}")
    _add(T, "heat_last_quiz", "上次自测 {s}分({g})", "上次自測 {s}分({g})", "Last Quiz {s} ({g})", "Letzter Test {s} ({g})", "Dernier test {s} ({g})", "Посл. тест {s} ({g})", "前回テスト {s}点({g})", "최근 테스트 {s}점({g})", "Último test {s} ({g})", "آخر اختبار {s} ({g})")
    _add(T, "heat_unit_w", "词", "詞", "w", "W", "m", "сл.", "語", "어", "p", "ك")
    _add(T, "heat_unit_r", "次", "次", "r", "×", "r", "×", "回", "회", "r", "×")
    _add(T, "heat_unit_rest", "休", "休", "Rest", "Frei", "Repos", "Отд.", "休", "휴식", "Desc.", "راحة")
    _add(T, "heat_easy_day", "轻松日", "輕鬆日", "Easy day", "Leichter Tag", "Jour léger", "Лёгкий день", "ゆとり日", "여유일", "Día ligero", "يوم خفيف")
    _add(T, "heat_wk_tip", "{ds}（{wd}）：学练 {w} 词（共 {r} 次作答）{easy}", "{ds}（{wd}）：學練 {w} 詞（共 {r} 次作答）{easy}", "{ds} ({wd}): {w} words ({r} reviews){easy}", "{ds} ({wd}): {w} Wörter ({r} Wdh.){easy}", "{ds} ({wd}) : {w} mots ({r} rép.){easy}", "{ds} ({wd}): {w} слов ({r} отв.){easy}", "{ds}（{wd}）：{w} 語（計 {r} 回）{easy}", "{ds} ({wd}): {w}단어 ({r}회 응답){easy}", "{ds} ({wd}): {w} palabras ({r} repasos){easy}", "{ds} ({wd}): {w} كلمة ({r} مراجعة){easy}")
    _add(T, "heat_fc_tip", "{ds}（{wd}）：预计到期 {c} 词", "{ds}（{wd}）：預計到期 {c} 詞", "{ds} ({wd}): {c} due", "{ds} ({wd}): {c} fällig", "{ds} ({wd}) : {c} dues", "{ds} ({wd}): ожидается {c}", "{ds}（{wd}）：予定 {c} 語", "{ds} ({wd}): 예정 {c}단어", "{ds} ({wd}): {c} previstas", "{ds} ({wd}): متوقع {c}")
    _add(T, "heat_month_val", "打卡 {days} 天 · {w} 词 ({r}次) · {m}分", "打卡 {days} 天 · {w} 詞 ({r}次) · {m}分", "{days}d · {w}w ({r}r) · {m}m", "{days}T · {w}W ({r}×) · {m}m", "{days}j · {w}m ({r}r) · {m}m", "{days} дн. · {w} сл. ({r}) · {m} мин", "{days}日 · {w}語 ({r}回) · {m}分", "{days}일 · {w}어 ({r}회) · {m}분", "{days} d. · {w} p. ({r}) · {m}m", "{days}ي · {w}ك ({r}) · {m}د")

    # Recommended Steps 1-4
    _add(T, "step1_due_t", "主线新词与复习（每日优先）", "主線新詞與複習（每日優先）", "Daily Main Queue (Top Priority)", "Tägliche Hauptwarteschlange", "File principale du jour (Priorité)", "Основная очередь (Приоритет)", "メイン新規と復習（最優先）", "오늘의 핵심 학습 (최우선)", "Cola principal diaria (Prioridad)", "القائمة الرئيسية اليومية (أولوية)")
    _add(T, "step1_due_tag", "当前优先", "目前優先", "Priority", "Priorität", "Prioritaire", "Приоритет", "最優先", "최우선", "Prioridad", "أولوية")
    _add(T, "step1_due_d", "按今日计划学习新词和复习到期词，题型会随每个词的掌握度调整。", "依今日計畫學新詞和複習到期詞，題型隨熟練度調整。", "Study today’s new and due words with exercises tailored to each word.", "Neue und fällige Wörter mit passenden Übungen lernen.", "Étudiez les mots du jour avec un exercice adapté à chacun.", "Занимайтесь по плану дня с заданиями для каждого слова.", "今日の新出語と復習語を習熟度に合わせて練習します。", "오늘의 새 단어와 복습 단어를 숙련도에 맞춰 연습하세요.", "Estudia las palabras de hoy con ejercicios adaptados a cada una.", "تدرّب على كلمات اليوم الجديدة والمستحقة حسب إتقانك لكل كلمة.")
    _add(T, "step1_due_btn", "智能练习", "智慧練習", "Smart practice", "Adaptiv üben", "Pratique ciblée", "Умная тренировка", "おまかせ練習", "맞춤 연습", "Práctica guiada", "تدريب ذكي")
    _add(T, "step1_tight_t", "主线配额预警（建议微调）", "主線配額預警（建議微調）", "Daily Quota Alert (Pace Tight)", "Tagesziel-Warnung (Zeit knapp)", "Alerte de rythme (Quota serré)", "Предупреждение темпа", "学習ペース警告（調整推奨）", "학습 속도 주의 (조정 권장)", "Alerta de ritmo (Plazo ajustado)", "تنبيه وتيرة الدراسة")
    _add(T, "step1_tight_tag", "进度提醒", "進度提醒", "Pace Alert", "Tempo-Hinweis", "Rythme", "Темп", "進捗注意", "진도 알림", "Ritmo", "تنبيه الوتيرة")
    _add(T, "step1_tight_d", "当前考前缓冲天数偏紧，建议在设置或学习计划中微调每日新词。", "目前考前緩衝天數偏緊，建議在設定或學習計畫中微調每日新詞。", "Your pre-exam buffer is tight; consider raising daily new words in Study Plan.", "Ihr Puffer vor der Prüfung ist knapp – passen Sie das Tagesziel im Lernplan an.", "Votre marge avant l'examen est courte ; ajustez le quota dans le plan d'étude.", "Запас дней до экзамена невелик — скорректируйте дневной лимит в плане.", "試験までの余裕が少なめです。学習プランで1日の新規語数を調整しましょう。", "시험 전 여유가 빠듯합니다. 학습 계획에서 일일 새 단어를 늘려보세요.", "El margen antes del examen es justo; ajusta el límite diario en Plan.", "الهامش قبل الامتحان ضيق؛ يُنصح برفع الحد اليومي في خطة الدراسة.")
    _add(T, "step1_tight_btn", "调整计划", "調整計畫", "Adjust Plan", "Plan anpassen", "Ajuster le plan", "Изменить план", "プラン調整", "계획 조정", "Ajustar plan", "تعديل الخطة")
    _add(T, "step1_done_t", "主线新词与复习（今日已清）", "主線新詞與複習（今日已清）", "Main Queue Complete Today", "Tagespensum erledigt", "File du jour terminée", "Основной план выполнен", "今日のメイン学習は完了", "오늘의 핵심 학습 완료", "Cola principal completada hoy", "اكتملت قائمة اليوم")
    _add(T, "step1_done_tag", "已完成", "已完成", "Done", "Erledigt", "Terminé", "Готово", "完了", "완료", "Listo", "مكتمل")
    _add(T, "step1_done_d", "今日计划已全部达标！明天预计到期 {tom} 词，FSRS 会在最佳遗忘临界点自动推送。", "今日計畫已全部達標！明天預計到期 {tom} 詞，FSRS 會在最佳遺忘臨界點自動推播。", "All daily goals met! {tom} cards are scheduled for tomorrow by FSRS.", "Alle Tagesziele erreicht! Morgen stehen {tom} Karten an.", "Objectifs du jour atteints ! {tom} cartes prévues demain par FSRS.", "План на сегодня выполнен! Завтра по FSRS ожидается {tom} слов.", "今日の計画を達成！明日は {tom} 語が FSRS により出題されます。", "오늘 목표를 모두 달성했습니다! 내일 {tom}단어가 FSRS로 출제됩니다.", "¡Meta diaria cumplida! Mañana FSRS programará {tom} tarjetas.", "تحقق هدف اليوم! غدًا ستظهر {tom} بطاقة عبر FSRS.")
    _add(T, "step1_done_btn", "选组加练", "選組加練", "Practice Groups", "Gruppen üben", "Groupes", "По группам", "グループ練習", "그룹 추가 학습", "Grupos", "تدريب بالمجموعات")
    _add(T, "step2_lag_t", "补齐听说能力（短板优先）", "補齊聽說能力（短板優先）", "Boost Listening (Weakest Skill)", "Hörverstehen stärken", "Renforcer l'écoute (Point faible)", "Усилить аудирование", "聴解力を補強（弱点優先）", "듣기 능력 보강 (약점 우선)", "Reforzar escucha (Punto débil)", "تقوية الاستماع (أولوية)")
    _add(T, "step2_lag_tag", "听说滞后", "聽說滯後", "Listening Lag", "Hören schwach", "Écoute en retard", "Слабый слух", "聴解補強", "듣기 약세", "Escucha baja", "الاستماع أضعف")
    _add(T, "step2_lag_d", "听说能力低于阅读，建议切至「盲听」或练一组口语短语提升听力反应。", "聽說能力低於閱讀，建議切至「盲聽」或練一組口語短語提升聽力反應。", "Listening trails Reading; try Blind Listening or a phrase session to sharpen ear recall.", "Hören liegt hinter Lesen – üben Sie im Hör-Modus oder mit Phrasen.", "L'écoute est en retrait ; essayez le mode Écoute pure ou les expressions.", "Аудирование отстаёт от чтения — попробуйте режим «Аудио» или фразы.", "聴解が読解より低めです。「聴解」モードやフレーズ集で耳を鍛えましょう。", "듣기가 읽기보다 낮습니다. 순수 듣기나 회화 표현집을 연습해 보세요.", "Tu escucha va por detrás de lectura; prueba Escucha pura o frases.", "الاستماع أقل من القراءة؛ جرّب الاستماع الصافي أو العبارات.")
    _add(T, "step2_phr_t", "日常口语语感（看视频 / 碎片时间）", "日常口語語感（看影片 / 碎片時間）", "Daily Spoken Phrases (Quick Sessions)", "Alltagsphrasen (Zwischendurch)", "Expressions orales quotidiennes", "Разговорные фразы (на каждый день)", "日常フレーズで耳慣らし", "일상 회화 감각 (자투리 시간)", "Frases cotidianas (Ratos libres)", "العبارات اليومية (أوقات الفراغ)")
    _add(T, "step2_phr_tag", "听读提效", "聽讀提效", "Ear Fluency", "Hörfluss", "Fluidité", "На слух", "耳慣らし", "청취 강화", "Fluidez", "طلاقة سمعية")
    _add(T, "step2_phr_d", "「{deck}」重在听声音直接理解，建议用「极速」或「盲听」过一遍；遇生词按 Ctrl+Shift+W 收词。", "「{deck}」重在聽聲音直接理解，建議用「極速」或「盲聽」過一遍；遇生詞按 Ctrl+Shift+W 收詞。", 'Practice "{deck}" in Flash or Listen mode for direct audio comprehension; press Ctrl+Shift+W to capture new words.', 'Üben Sie „{deck}“ im Schnell- oder Hör-Modus; neue Wörter per Strg+Umschalt+W speichern.', 'Parcourez « {deck} » en mode Rapide ou Écoute ; Ctrl+Maj+W pour ajouter un mot.', 'Слушайте «{deck}» в быстром или аудио-режиме; Ctrl+Shift+W — добавить слово.', "「{deck}」は「速読」や「聴解」で音のまま理解する練習に最適（Ctrl+Shift+W で単語登録）。", "'{deck}'은 속독이나 순수 듣기로 소리에 익숙해지세요 (Ctrl+Shift+W로 단어 추가).", 'Practica «{deck}» en modo Rápido o Escucha; pulsa Ctrl+Shift+W para guardar palabras.', 'تدرّب على «{deck}» بالوضع السريع أو الاستماع، واضغط Ctrl+Shift+W لحفظ كلمات جديدة.')
    _add(T, "step2_btn", "盲听练口语", "盲聽練口語", "Listen Phrases", "Phrasen hören", "Écouter phrases", "Слушать фразы", "フレーズ聴解", "회화 듣기", "Escuchar frases", "استمع للعبارات")
    _add(T, "step3_spell_t", "补齐拼写能力（盲拼提纯）", "補齊拼寫能力（盲拼提純）", "Strengthen Spelling (Dictation)", "Schreibtraining (Blind-Diktat)", "Renforcer l'orthographe (Dictée)", "Укрепить письмо (Диктант)", "綴り力を強化（ブラインド綴り）", "철자 능력 보강 (받아쓰기)", "Reforzar ortografía (Dictado)", "تقوية التهجئة (إملاء)")
    _add(T, "step3_spell_tag", "拼写偏弱", "拼寫偏弱", "Spelling Lag", "Schreiben schwach", "Orthographe", "Слабое письмо", "綴り補強", "철자 약세", "Ortografía baja", "التهجئة أضعف")
    _add(T, "step3_spell_d", "拼写得分落后于阅读，建议用「盲拼」或做一组中译英巩固词形输出。", "拼寫得分落後於閱讀，建議用「盲拼」或做一組中譯英鞏固詞形輸出。", "Spelling trails Reading; run Blind Dictation or a spelling quiz to lock in word forms.", "Schreiben liegt hinter Lesen – nutzen Sie Blind-Diktat zur Festigung.", "L'orthographe est en retard ; lancez une dictée aveugle pour ancrer la forme.", "Письмо отстаёт от чтения — закрепите написание слепым диктантом.", "綴りスコアが読解より低めです。「ブラインド綴り」で出力を鍛えましょう。", "철자가 읽기보다 약합니다. 받아쓰기나 철자 테스트로 다져보세요.", "La ortografía va detrás de lectura; usa Dictado a ciegas para fijar la forma.", "التهجئة أقل من القراءة؛ استخدم الإملاء الأعمى لتثبيت الكلمات.")
    _add(T, "step3_spell_btn", "盲拼补拼写", "盲拼補拼寫", "Drill Spelling", "Diktat üben", "Dictée", "Диктант", "綴り特訓", "받아쓰기 보강", "Practicar dictado", "تدريب إملاء")
    _add(T, "step3_err_t", "晚间巩固：盲拼清错词（{cnt} 词）", "晚間鞏固：盲拼清錯詞（{cnt} 詞）", "Clear Mistakes via Dictation ({cnt})", "Fehler per Diktat klären ({cnt})", "Corriger les erreurs ({cnt})", "Разбор ошибок диктантом ({cnt})", "苦手単語を盲書きで克服（{cnt} 語）", "오답노트 받아쓰기 정리 ({cnt}단어)", "Limpiar errores con dictado ({cnt})", "مراجعة الأخطاء بالإملاء ({cnt})")
    _add(T, "step3_err_tag", "睡前推荐", "睡前推薦", "Evening Drill", "Abend-Tipp", "Recommandé", "На вечер", "夜におすすめ", "저녁 추천", "Recomendado", "موصى به مساءً")
    _add(T, "step3_err_d", "睡前或学完主线后，用「盲拼」把错词本过一遍；脱离提示一次拼对就会自动移出，留存率最高。", "睡前或學完主線後，用「盲拼」把錯詞本過一遍；脫離提示一次拼對就會自動移出，留存率最高。", "Review your Mistake Book in Blind Dictation; nailing a word on the 1st try removes it automatically.", "Gehen Sie das Fehlerbuch per Diktat durch; beim ersten Treffer wird ein Wort entfernt.", "Passez vos erreurs en dictée aveugle ; une réussite du 1er coup les retire automatiquement.", "Пройдите ошибки диктантом — верный ввод с 1-й попытки автоматически снимет метку.", "苦手単語をブラインド綴りで確認。一発正解すれば自動でリストから解除されます。", "오답노트를 받아쓰기로 점검하세요. 첫 시도 정답 시 자동으로 목록에서 해제됩니다.", "Repasa tus errores en Dictado; acertar al 1.er intento los elimina automáticamente.", "راجع أخطاءك بالإملاء الأعمى؛ الإجابة الصحيحة من أول مرة تزيلها تلقائيًا.")
    _add(T, "step3_err_btn", "盲拼清错词", "盲拼清錯詞", "Drill Mistakes", "Fehler üben", "Corriger erreurs", "Учить ошибки", "苦手語を復習", "오답 받아쓰기", "Repasar errores", "تدرّب على الأخطاء")
    _add(T, "step3_ahead_t", "晚间复习分流（未来到期 {cnt} 词）", "晚間複習分流（未來到期 {cnt} 詞）", "Lighten Tomorrow's Load ({cnt} upcoming)", "Morgige Last verteilen ({cnt} bald fällig)", "Alléger demain ({cnt} à venir)", "Разгрузить завтра ({cnt} скоро)", "今後の復習を少し前倒し（{cnt} 語）", "내일 복습 미리 분산 ({cnt}단어)", "Aligerar carga futura ({cnt})", "تخفيف حمل الغد ({cnt} قادمة)")
    _add(T, "step3_ahead_tag", "轻量巩固", "輕量鞏固", "Light Review", "Leichtes Üben", "Léger", "Лёгкий повтор", "軽量復習", "가벼운 복습", "Repaso ligero", "مراجعة خفيفة")
    _add(T, "step3_ahead_d", "明日预计到期 {tom} 词，可用「盲听」做 50% 低权重提前复习，既练耳朵又能平滑分担明天压力。", "明日預計到期 {tom} 詞，可用「盲聽」做 50% 低權重提前複習，既練耳朵又能平滑分擔明天壓力。", "{tom} due tomorrow — run a 50%-weight Blind Listening review ahead to smooth tomorrow's queue.", "Morgen {tom} fällig – mit 50%-Gewicht vorgezogen hören entlastet morgen.", "{tom} prévues demain — une révision anticipée à 50 % allège la charge.", "Завтра {tom} слов — раннее аудирование с весом 50% плавно снизит нагрузку.", "明日 {tom} 語予定。50%重みの「聴解」前倒し復習で耳を鍛えつつ負荷分散できます。", "내일 {tom}단어 예정 — 50% 가중치 순수 듣기 선행 복습으로 부담을 줄이세요.", "Mañana vencen {tom} — adelanta con Escucha al 50% para suavizar la carga.", "غدًا {tom} بطاقة — راجع مبكرًا بالاستماع بوزن 50% لتخفيف العبء.")
    _add(T, "step3_ahead_btn", "盲听提前复习", "盲聽提前複習", "Listen Ahead", "Vorgezogen hören", "Écoute anticipée", "Аудио заранее", "聴解で前倒し", "듣기 선행복습", "Escuchar antes", "استماع مبكر")
    _add(T, "step3_rev_t", "晚间复习：盲听重练今日新词", "晚間複習：盲聽重練今日新詞", "Evening Recall: Listen to Today's Words", "Abend-Check: Heutige Wörter hören", "Rappel du soir : réécouter les mots du jour", "Вечернее аудио по словам дня", "夜の復習：今日の単語を聴解で再確認", "저녁 복습: 오늘 배운 단어 듣기 점검", "Repaso nocturno: escuchar palabras de hoy", "مراجعة المساء: استمع لكلمات اليوم")
    _add(T, "step3_rev_tag", "睡前 5 分钟", "睡前 5 分鐘", "5-Min Recap", "5-Min-Check", "5 min le soir", "5 мин вечером", "寝る前5分", "취침 전 5분", "5 min", "5 دقائق مساءً")
    _add(T, "step3_rev_d", "学完当天用「盲听」重放一遍今日学过的词（不改排期），检验能否听声音直接理解词义。", "學完當天用「盲聽」重放一遍今日學過的詞（不改排期），檢驗能否聽聲音直接理解詞義。", "Replay today's studied words in Blind Listening (no schedule change) to test instant ear comprehension.", "Heutige Wörter im Hör-Modus wiederholen (ohne FSRS-Änderung) für direktes Verstehen.", "Réécoutez les mots du jour sans modifier le planning pour tester votre réflexe auditif.", "Повторите сегодняшние слова на слух без изменения расписания FSRS.", "今日学んだ単語を「聴解」で振り返り（スケジュール不変）、音だけで意味が浮かぶか確認。", "오늘 배운 단어를 순수 듣기로 가볍게 복습해 소리만으로 뜻이 떠오르는지 확인하세요.", "Reproduce hoy en Escucha pura (sin alterar FSRS) para comprobar comprensión directa.", "أعد سماع كلمات اليوم بالاستماع الصافي دون تغيير الجدول لاختبار الفهم الفوري.")
    _add(T, "step3_rev_btn", "盲听重练今日", "盲聽重練今日", "Replay Today", "Heute wiederholen", "Revoir aujourd'hui", "Повторить день", "今日分を聴解", "오늘 단어 듣기", "Repasar hoy", "أعد كلمات اليوم")
    _add(T, "step4_exam_t", "阶段验收与短板校准", "階段驗收與短板校準", "Milestone Check & Skill Calibration", "Meilenstein-Prüfung & Kalibrierung", "Bilan d'étape et calibration", "Контрольная проверка навыков", "実力チェックと弱点キャリブレーション", "단계 점검 및 약점 보정", "Evaluación y calibración de nivel", "اختبار مرحلي ومعايرة المهارات")
    _add(T, "step4_exam_tag", "算法建议", "演算法建議", "Adaptive Tip", "Algorithmus-Tipp", "Suggestion", "Совет алгоритма", "アルゴリズム提案", "알고리즘 제안", "Sugerencia", "توصية ذكية")
    _add(T, "step4_exam_d", "建议做一次自主抽测或考试，让算法校准三维真实熟练度。", "建議做一次自主抽測或考試，讓演算法校準三維真實熟練度。", "Take a short self-test or exam so the engine can calibrate your true 3D mastery.", "Machen Sie einen kurzen Test, um Ihr 3D-Profil genau zu kalibrieren.", "Faites un court examen pour calibrer précisément votre maîtrise 3D.", "Пройдите короткий экзамен для калибровки 3D-профиля навыков.", "短いテストや試験を受けて、3次元習熟度を正確にキャリブレーションしましょう。", "짧은 테스트나 시험으로 3차원 숙련도 프로필을 정밀 보정해 보세요.", "Realiza un examen breve para calibrar tu perfil 3D real.", "أجرِ اختبارًا قصيرًا لمعايرة ملف المهارات الثلاثي بدقة.")
    _add(T, "step4_exam_btn", "去考试", "去考試", "Take Exam", "Zur Prüfung", "Passer l'examen", "К экзамену", "試験へ", "시험 보기", "Ir al examen", "الذهاب إلى الاختبار")
    _add(T, "step4_nudge_t", "阶段自测检验（防“眼熟假掌握”）", "階段自測檢驗（防「眼熟假掌握」）", "Periodic Self-Test (Avoid Recognition Illusion)", "Selbsttest (echte Beherrschung prüfen)", "Auto-test périodique (Vérifier l'acquis)", "Периодическая самопроверка", "定期テスト（見覚えだけの錯覚防止）", "단계 자가 테스트 (진짜 암기 확인)", "Autotest periódico (Evitar falsa familiaridad)", "اختبار دوري (تجنب وهم المعرفة)")
    _add(T, "step4_nudge_tag", "算法提醒", "演算法提醒", "Checkup", "Erinnerung", "Rappel", "Напоминание", "チェック提案", "점검 알림", "Revisión", "تذكير فحص")
    _add(T, "step4_nudge_suffix", "——不强制，想测时点右侧即可，成绩自动记录并对比进步。", "——不強制，想測時點右側即可，成績自動記錄並對比進步。", " — optional anytime; scores are saved automatically to track progress.", " – optional jederzeit; Ergebnisse werden automatisch verglichen.", " — facultatif ; les résultats sont enregistrés pour suivre vos progrès.", " — по желанию; результаты сохраняются для отслеживания роста.", " — 任意でいつでも実行でき、スコア推移が自動記録されます。", " — 선택 사항이며 점수는 자동 기록되어 성장 추이를 비교할 수 있습니다.", " — opcional; las puntuaciones se guardan para comparar tu progreso.", " — اختياري؛ تُحفظ النتائج تلقائيًا لمتابعة تقدمك.")
    _add(T, "step4_eta_prefix", "预计约 {need} 天学完主攻词库后可开拓展词；", "預計約 {need} 天學完主攻詞庫後可開拓展詞；", "Core deck finishes in ~{need}d, then expand to advanced words; ", "Hauptstapel in ca. {need}T fertig, danach Aufbaustapel; ", "Paquet principal fini dans ~{need}j, puis passez au niveau avancé ; ", "Основная колода завершится через ~{need} дн.; ", "約 {need} 日でメイン完了後、上級単語へ拡張可能。", "약 {need}일 후 핵심 완료 시 심화 단어장 확장 가능. ", "El mazo principal terminará en ~{need} d.; ", "تنتهي المجموعة الرئيسية خلال ~{need} يومًا؛ ")
    _add(T, "step4_goal_steady", "稳步达标「{goal}」", "穩步達標「{goal}」", 'steadily reach "{goal}"', 'Ziel „{goal}“ sicher erreichen', 'atteignez sereinement « {goal} »', 'уверенно идите к цели «{goal}»', "「{goal}」を着実に達成しましょう", "'{goal}' 목표를 차근차근 달성하세요", 'alcanza «{goal}» paso a paso', 'حقق هدف «{goal}» بثبات')
    _add(T, "step4_vocab_steady", "稳步扩大词汇量", "穩步擴大詞彙量", "steadily grow your vocabulary", "Wortschatz stetig ausbauen", "élargissez votre vocabulaire", "уверенно расширяйте словарь", "着実に語彙力を伸ばしましょう", "꾸준히 어휘력을 넓혀보세요", "amplía tu vocabulario constantemente", "وسّع حصيلتك اللغوية بثبات")
    _add(T, "step4_long_t", "长期路线与定期词汇量筛查", "長期路線與定期詞彙量篩查", "Long-Term Roadmap & Vocab Size Check", "Langzeit-Plan & Wortschatz-Check", "Cap long terme & Test de vocabulaire", "Долгосрочный план и оценка словаря", "長期ロードマップと語彙数診断", "장기 로드맵 및 정기 어휘량 측정", "Hoja de ruta y test de vocabulario", "الخطة طويلة المدى وقياس المفردات")
    _add(T, "step4_long_tag", "长期节奏", "長期節奏", "Long-Term", "Langfristig", "Long terme", "Долгосрочно", "長期計画", "장기 리듬", "Largo plazo", "طويل المدى")
    _add(T, "step4_long_d", "{eta}每 1~2 周可做一次「词汇量筛查」看曲线上升，{goal}。", "{eta}每 1~2 週可做一次「詞彙量篩查」看曲線上升，{goal}。", "{eta}Run a Vocab Check every 1–2 weeks to see growth and {goal}.", "{eta}Alle 1–2 Wochen den Wortschatz testen und {goal}.", "{eta}Faites un bilan vocabulaire toutes les 1–2 semaines pour {goal}.", "{eta}Проверяйте словарный запас раз в 1–2 недели, чтобы {goal}.", "{eta}1〜2週間ごとに「語彙数診断」で成長を確認し、{goal}。", "{eta}1~2주마다 어휘량 진단으로 성장 곡선을 확인하며 {goal}.", "{eta}Haz un test de vocabulario cada 1–2 semanas para {goal}.", "{eta}أجرِ فحص المفردات كل أسبوعين لمتابعة التقدم و{goal}.")
    _add(T, "step4_long_btn", "词汇筛查", "詞彙篩查", "Vocab Check", "Wortschatztest", "Test vocab.", "Оценка словаря", "語彙数診断", "어휘량 진단", "Medir vocab.", "قياس المفردات")

    # ---- Proficiency Adaptive Advice ----
    _add(T, "adv_pace_behind", "按当前进度考前缓冲仅 {buf} 天，建议将核心词新词调至约 {rec} 词/天。", "按目前進度考前緩衝僅 {buf} 天，建議將核心詞新詞調至約 {rec} 詞/天。", "Only {buf}d buffer before exam; consider setting core daily new cards to ~{rec}/day.", "Nur {buf}T Puffer bis zur Prüfung – Tagesziel auf ca. {rec}/Tag erhöhen.", "Seulement {buf}j de marge avant l'examen ; visez ~{rec} nouveaux mots/jour.", "До экзамена запас лишь {buf} дн. — поднимите лимит примерно до {rec} слов/день.", "試験前余裕は {buf} 日のみ。新規上限を約 {rec} 語/日に調整するのがおすすめです。", "시험 전 여유가 {buf}일뿐입니다. 일일 새 단어를 약 {rec}개로 올려보세요.", "Solo {buf} d. de margen antes del examen; sube a ~{rec} nuevas/día.", "الهامش قبل الامتحان {buf} يومًا فقط؛ يُنصح برفع الحد إلى ~{rec} كلمة/يوم.")
    _add(T, "adv_lag_listen", "听说 ({l}%) 明显落后于阅读 ({r}%)，建议用「盲听」或「{phr}」补齐听力反应。", "聽說 ({l}%) 明顯落後於閱讀 ({r}%)，建議用「盲聽」或「{phr}」補齊聽力反應。", 'Listening ({l}%) trails Reading ({r}%) — use Blind Listening or "{phr}" to catch up.', 'Hören ({l}%) liegt hinter Lesen ({r}%) – mit Hör-Modus oder „{phr}“ aufholen.', 'Écoute ({l} %) en retard sur Lecture ({r} %) — utilisez Écoute pure ou « {phr} ».', 'Аудирование ({l}%) ниже чтения ({r}%) — попрактикуйте «Аудио» или «{phr}».', "聴解 ({l}%) が読解 ({r}%) より低めです。「聴解」や「{phr}」で補強しましょう。", "듣기({l}%)가 읽기({r}%)보다 낮습니다. 순수 듣기나 '{phr}'으로 보강하세요.", 'Escucha ({l}%) va detrás de Lectura ({r}%) — usa Escucha pura o «{phr}».', 'الاستماع ({l}%) أقل من القراءة ({r}%) — استخدم الاستماع الصافي أو «{phr}».')
    _add(T, "adv_lag_listen_btn", "盲听练听说", "盲聽練聽說", "Train Listening", "Hören üben", "Travailler l'écoute", "Тренировать слух", "聴解を練習", "듣기 연습", "Practicar escucha", "تدريب الاستماع")
    _add(T, "adv_lag_spell", "拼写 ({s}%) 偏弱（阅读 {r}%），建议切到「盲拼」或做一组中译英抽测巩固词形。", "拼寫 ({s}%) 偏弱（閱讀 {r}%），建議切到「盲拼」或做一組中譯英抽測鞏固詞形。", "Spelling ({s}%) trails Reading ({r}%) — switch to Blind Dictation or a spelling quiz.", "Schreiben ({s}%) schwächer als Lesen ({r}%) – Blind-Diktat oder Test empfohlen.", "Orthographe ({s} %) en retrait (Lecture {r} %) — lancez une dictée aveugle.", "Письмо ({s}%) слабее чтения ({r}%) — закрепите диктантом или тестом.", "綴り ({s}%) が弱め（読解 {r}%）。「ブラインド綴り」で強化しましょう。", "철자({s}%)가 약합니다(읽기 {r}%). 받아쓰기나 철자 테스트로 다져보세요.", "Ortografía ({s}%) baja frente a Lectura ({r}%) — prueba Dictado a ciegas.", "التهجئة ({s}%) أضعف من القراءة ({r}%) — استخدم الإملاء الأعمى.")
    _add(T, "adv_lag_read", "阅读辨义 ({r}%) 偏低，建议先用「极速」或「释义抽测」快速过一遍词义。", "閱讀辨義 ({r}%) 偏低，建議先用「極速」或「釋義抽測」快速過一遍詞義。", "Reading ({r}%) is low — do a quick Flash pass or multiple-choice quiz first.", "Lesen ({r}%) ist niedrig – erst im Schnell-Modus oder Quiz Bedeutungen festigen.", "Lecture ({r} %) faible — commencez par une passe Rapide ou un QCM.", "Чтение ({r}%) низкое — начните с быстрого режима или теста по значениям.", "読解 ({r}%) が低めです。「速読」や4択テストで意味を素早く確認しましょう。", "읽기({r}%)가 낮습니다. 고속 학습이나 의미 객관식 테스트로 먼저 익히세요.", "Lectura ({r}%) baja — haz una pasada en modo Rápido o un test de opción múltiple.", "القراءة ({r}%) منخفضة — ابدأ بالقراءة السريعة أو اختبار اختيار من متعدد.")
    _add(T, "adv_lag_read_btn", "去抽测", "去抽測", "Take Quiz", "Zum Quiz", "Faire un quiz", "Пройти тест", "テストへ", "테스트하기", "Hacer test", "بدء الاختبار")
    _add(T, "adv_verify_exam", "建议做一次简短考试检验近期真实掌握度。", "建議做一次簡短考試檢驗近期真實掌握度。", "Take a brief exam to verify your true retention across all skills.", "Eine kurze Prüfung hilft, Ihre echte Beherrschung zu überprüfen.", "Passez un court examen pour vérifier votre maîtrise réelle.", "Пройдите короткий экзамен для проверки реального уровня.", "短い試験で最近の定着度を客観的に確認しましょう。", "짧은 시험으로 최근 학습의 실제 숙련도를 검증해 보세요.", "Realiza un examen breve para comprobar tu retención real.", "أجرِ امتحانًا قصيرًا للتحقق من مدى إتقانك الحقيقي.")

    # ---- Overview Stats Dialog (Tab 1 & Tab 2) ----
    _add(T, "ov_badge_exam", "距{goal} {d} 天", "距{goal} {d} 天", "{goal} · {d}d left", "{goal} · noch {d}T", "{goal} · J-{d}", "{goal} · ост. {d} д.", "{goal} まで {d} 日", "{goal} D-{d}", "{goal} · {d} d.", "متبقي {d}ي لـ {goal}")
    _add(T, "ov_sub_line", "累计打卡 {days} 天 · 实学 {words} 词（{revs} 次作答） · 专注 {hrs} 小时 · 模式：{mode}", "累計打卡 {days} 天 · 實學 {words} 詞（{revs} 次作答） · 專注 {hrs} 小時 · 模式：{mode}", "{days} days · {words} words ({revs} reviews) · {hrs}h · Mode: {mode}", "{days} Tage · {words} Wörter ({revs} Wdh.) · {hrs} Std. · Modus: {mode}", "{days} j · {words} mots ({revs} rép.) · {hrs} h · Mode : {mode}", "{days} дн. · {words} слов ({revs} отв.) · {hrs} ч. · Режим: {mode}", "累計 {days} 日 · {words} 語（{revs} 回） · {hrs} 時間 · モード：{mode}", "누적 {days}일 · {words}단어 ({revs}회) · {hrs}시간 · 모드: {mode}", "{days} d. · {words} pal. ({revs} rep.) · {hrs} h · Modo: {mode}", "{days} يومًا · {words} كلمة ({revs} إجابة) · {hrs} س · الوضع: {mode}")
    _add(T, "ov_kpi_today", "今日学词", "今日學詞", "Today's Words", "Heute gelernt", "Mots du jour", "Слов сегодня", "今日の学習", "오늘 학습", "Palabras hoy", "كلمات اليوم")
    _add(T, "ov_kpi_time", "今日用时", "今日用時", "Study Time", "Lernzeit heute", "Temps du jour", "Время сегодня", "今日の時間", "오늘 시간", "Tiempo hoy", "وقت اليوم")
    _add(T, "ov_kpi_streak", "连续打卡", "連續打卡", "Day Streak", "Tage in Folge", "Série active", "Серия дней", "連続学習", "연속 출석", "Racha", "سلسلة الأيام")
    _add(T, "ov_kpi_acc", "首拼正确率", "首拼正確率", "1st-Try Accuracy", "Erstversuch-Quote", "Précision 1er coup", "Точность с 1-й", "一発正解率", "첫 시도 정답률", "Precisión 1.º", "دقة المحاولة 1")
    _add(T, "ov_val_words", "{n} 词", "{n} 詞", "{n}", "{n}", "{n}", "{n}", "{n} 語", "{n}어", "{n}", "{n}")
    _add(T, "ov_val_min", "{m} 分", "{m} 分", "{m}m", "{m}m", "{m} min", "{m} мин", "{m} 分", "{m}분", "{m} min", "{m} د")
    _add(T, "ov_val_days", "{d} 天", "{d} 天", "{d}d", "{d}T", "{d} j", "{d} дн.", "{d} 日", "{d}일", "{d} d.", "{d} ي")
    _add(T, "ov_na", "暂无", "暫無", "N/A", "–", "–", "–", "なし", "없음", "–", "–")
    _add(T, "ov_3d_title", "三维能力掌握度（FSRS 联动评估）", "三維能力掌握度（FSRS 聯動評估）", "3D Skill Mastery (FSRS-Linked)", "3D-Kompetenzprofil (FSRS-gekoppelt)", "Maîtrise 3D (liée à FSRS)", "3D-мастерство навыков (FSRS)", "3次元習熟度（FSRS 連動評価）", "3차원 능력 숙련도 (FSRS 연동)", "Dominio 3D (vinculado a FSRS)", "إتقان المهارات ثلاثي الأبعاد (FSRS)")
    _add(T, "ov_3d_cover", "覆盖 {n} 词", "涵蓋 {n} 詞", "{n} words tracked", "{n} Wörter erfasst", "{n} mots suivis", "Охват: {n} слов", "対象 {n} 語", "{n}단어 분석", "{n} palabras", "يغطي {n} كلمة")
    _add(T, "ov_3d_obs_fmt", "读{r}/拼{s}/听{l}", "讀{r}/拼{s}/聽{l}", "R{r}/S{s}/L{l}", "L{r}/S{s}/H{l}", "L{r}/O{s}/É{l}", "Ч{r}/П{s}/А{l}", "読{r}/綴{s}/聴{l}", "읽{r}/철{s}/듣{l}", "L{r}/O{s}/E{l}", "ق{r}/ت{s}/س{l}")
    _add(T, "ov_3d_weak", "待补强：", "待補強：", "Needs work: ", "Zu festigen: ", "À renforcer : ", "Подтянуть: ", "要補強：", "보강 필요: ", "A reforzar: ", "بحاجة لتقوية: ")
    _add(T, "ov_3d_advice", "建议：", "建議：", "Advice: ", "Empfehlung: ", "Conseil : ", "Совет: ", "提案：", "추천: ", "Consejo: ", "نصيحة: ")
    _add(T, "ov_mode_title", "各训练模式独立进度", "各訓練模式獨立進度", "Separate progress per training mode", "Eigener Fortschritt je Trainingsmodus", "Progression distincte par mode d'entraînement", "Отдельный прогресс для каждого режима", "トレーニングモードごとに個別の進捗", "훈련 모드별 개별 진행률", "Progreso independiente por modo de entrenamiento", "تقدّم مستقل لكل وضع تدريب")
    _add(T, "ov_mode_fam", "熟悉度", "熟悉度", "Familiar", "Vertraut", "Familier", "Знакомо", "定着度", "친숙도", "Familiar", "مألوف")
    _add(T, "ov_mode_first", "首次拼对", "首次拼對", "1st-Try", "1. Vers.", "1er coup", "С 1-й", "一発", "첫시도", "1.º", "الأولى")
    _add(T, "ov_mode_row", "{u} 词（今日 {t}）", "{u} 詞（今日 {t}）", "{u} ({t} today)", "{u} ({t} heute)", "{u} ({t} auj.)", "{u} (сег. {t})", "{u} 語（今日 {t}）", "{u}단어 (오늘 {t})", "{u} ({t} hoy)", "{u} ({t} اليوم)")
    _add(T, "ov_mode_row_acc", "{u} 词（今日 {t} · {lbl} {acc}%）", "{u} 詞（今日 {t} · {lbl} {acc}%）", "{u} ({t} today · {lbl} {acc}%)", "{u} ({t} heute · {lbl} {acc}%)", "{u} ({t} auj. · {lbl} {acc}%)", "{u} (сег. {t} · {lbl} {acc}%)", "{u} 語（今日 {t} · {lbl} {acc}%）", "{u}단어 (오늘 {t} · {lbl} {acc}%)", "{u} ({t} hoy · {lbl} {acc}%)", "{u} ({t} اليوم · {lbl} {acc}%)")
    _add(T, "ov_decks_title", "各词库掌握进度", "各詞庫掌握進度", "Deck Progress", "Stapel-Fortschritt", "Progression par paquet", "Прогресс по колодам", "デッキ別進捗", "단어장별 진행도", "Progreso por mazo", "تقدم المجموعات")
    _add(T, "ov_decks_empty", "暂无词库数据", "暫無詞庫資料", "No deck data yet", "Noch keine Stapeldaten", "Aucune donnée de paquet", "Нет данных по колодам", "デッキデータがありません", "단어장 데이터가 없습니다", "Sin datos de mazos", "لا توجد بيانات مجموعات")
    _add(T, "ov_deck_stat", "{s} / {t} 词 ({p}%)", "{s} / {t} 詞 ({p}%)", "{s} / {t} ({p}%)", "{s} / {t} ({p}%)", "{s} / {t} ({p}%)", "{s} / {t} ({p}%)", "{s} / {t} 語 ({p}%)", "{s} / {t} ({p}%)", "{s} / {t} ({p}%)", "{s} / {t} ({p}%)")
    _add(T, "ov_fc14_title", "未来 14 天复习预测", "未來 14 天複習預測", "14-Day Review Forecast", "14-Tage-Prognose", "Prévisions sur 14 jours", "Прогноз на 14 дней", "今後14日間の復習予測", "향후 14일 복습 예측", "Previsión de 14 días", "توقعات المراجعة لـ 14 يومًا")
    _add(T, "ov_due30", "未来 30 天共 {n} 张", "未來 30 天共 {n} 張", "Next 30 days: {n} cards", "Nächste 30 Tage: {n} Karten", "30 prochains jours : {n} cartes", "За следующие 30 дней: {n} карт.", "今後30日間で計{n}枚", "향후 30일간 총 {n}장", "Próximos 30 días: {n} tarjetas", "البطاقات خلال 30 يومًا: {n}")
    _add(T, "ov_peak30", "最忙的一天 {date}，{n} 张", "最忙的一天 {date}，{n} 張", "Busiest day: {date} ({n})", "Höchstwert am {date} ({n})", "Pic le {date} ({n})", "Пик: {date} ({n})", "最多日 {date}（{n}枚）", "가장 많은 날 {date} ({n}장)", "Máximo el {date} ({n})", "أكثر الأيام ازدحامًا: \u2066{date}\u2069 ({n})")
    _add(T, "ov_due_scope", "从下个学习日算起，只统计已排期的复习卡。新学和再次作答会改变实际数量。", "從下個學習日起，只計算已排程的複習卡。新學和再次作答會改變實際數量。", "Only scheduled reviews from the next study day are counted. New cards and later answers can change the totals.", "Gezählt werden nur geplante Wiederholungen ab dem nächsten Lerntag. Neue Karten und Antworten können die Zahlen ändern.", "Seules les révisions prévues dès le prochain jour d’étude sont comptées. Les nouvelles cartes et les réponses peuvent modifier ces chiffres.", "Учтены только запланированные повторения со следующего учебного дня. Новые карточки и ответы могут изменить итог.", "次の学習日からの予定済みの復習カードのみを集計しています。新規学習や解答により枚数は変わります。", "다음 학습일부터 예정된 복습 카드만 집계합니다. 새 카드와 답변에 따라 수량이 달라질 수 있습니다.", "Solo se cuentan los repasos programados a partir del próximo día de estudio. Las tarjetas nuevas y las respuestas pueden cambiar las cifras.", "يشمل العدد بطاقات المراجعة المجدولة فقط بدءًا من يوم الدراسة التالي. قد يتغير العدد مع البطاقات الجديدة والإجابات.")
    _add(T, "ov_due_failed", "无法读取复习排期，请重新打开统计页。", "無法讀取複習排程，請重新開啟統計頁。", "Could not load scheduled reviews. Reopen statistics to retry.", "Wiederholungsplan nicht verfügbar. Öffne die Statistik erneut.", "Impossible de charger les révisions. Rouvrez les statistiques.", "Не удалось загрузить расписание повторений. Откройте статистику заново.", "復習予定を読み込めませんでした。統計を開き直してください。", "복습 일정을 불러오지 못했습니다. 통계를 다시 열어 주세요.", "No se pudo cargar el calendario de repasos. Vuelve a abrir las estadísticas.", "تعذر تحميل جدول المراجعة. أعد فتح الإحصاءات.")
    _add(T, "ov_fc14_sub", "共 {tot} 张 · 日均 {avg} 张", "共 {tot} 張 · 日均 {avg} 張", "Total {tot} · Avg {avg}/day", "Gesamt {tot} · Ø {avg}/Tag", "Total {tot} · Moy. {avg}/j", "Всего {tot} · Ср. {avg}/д", "計 {tot} 枚 · 1日平均 {avg} 枚", "총 {tot} · 일평균 {avg}", "Total {tot} · Prom. {avg}/d", "الإجمالي {tot} · المعدل {avg}/يوم")
    _add(T, "ov_tr14_title", "近 14 天学习趋势", "近 14 天學習趨勢", "Last 14 Days Activity", "Aktivität der letzten 14 Tage", "Tendance des 14 derniers jours", "Активность за 14 дней", "直近14日間の学習推移", "최근 14일 학습 추이", "Actividad de últimos 14 días", "نشاط آخر 14 يومًا")
    _add(T, "ov_tr14_sub", "活跃 {act}/14 天 · 累计 {tot} 词次", "活躍 {act}/14 天 · 累計 {tot} 詞次", "Active {act}/14d · {tot} reviews", "Aktiv {act}/14T · {tot} Wdh.", "Actif {act}/14j · {tot} rép.", "Активно {act}/14 дн. · {tot} отв.", "学習 {act}/14 日 · 計 {tot} 回", "활동 {act}/14일 · 총 {tot}회", "Activo {act}/14 d. · {tot} rep.", "نشط {act}/14ي · {tot} مراجعة")
    _add(T, "ov_stage_title", "词库记忆阶段分布", "詞庫記憶階段分佈", "Card Maturity Breakdown", "Karten-Reifegrade", "Répartition des stades de mémoire", "Распределение карточек по этапам", "記憶ステージ分布", "기억 단계별 분포", "Distribución de madurez", "توزيع مراحل الذاكرة")
    _add(T, "ov_stage_sub", "总计 {tot} 个词条", "總計 {tot} 個詞條", "{tot} cards total", "Gesamt {tot} Karten", "{tot} cartes au total", "Всего {tot} карточек", "計 {tot} 枚", "총 {tot}장", "{tot} tarjetas en total", "إجمالي {tot} بطاقة")
    _add(T, "ov_stage_new", "未学习", "未學習", "Unseen", "Neu", "Nouvelles", "Новые", "未学習", "미학습", "Nuevas", "جديدة")
    _add(T, "ov_stage_learn", "学习中", "學習中", "Learning", "Lernen", "En cours", "Изучаются", "学習中", "학습 중", "Aprendiendo", "قيد التعلم")
    _add(T, "ov_stage_young", "巩固中 (<21天)", "鞏固中 (<21天)", "Young (<21d)", "Jung (<21T)", "Jeunes (<21j)", "Молодые (<21д)", "定着中 (<21日)", "정착 중 (<21일)", "Jóvenes (<21d)", "قيد التثبيت (<21ي)")
    _add(T, "ov_stage_mature", "已稳固 (≥21天)", "已穩固 (≥21天)", "Mature (≥21d)", "Reif (≥21T)", "Mûres (≥21j)", "Зрелые (≥21д)", "定着済 (≥21日)", "완전 정착 (≥21일)", "Maduras (≥21d)", "راسخة (≥21ي)")
    _add(T, "ov_hist_title", "近期自测与考试档案", "近期自測與考試檔案", "Recent Quizzes & Exams", "Letzte Tests & Prüfungen", "Historique des tests et examens", "История тестов и экзаменов", "最近のテスト・試験履歴", "최근 테스트 및 시험 기록", "Historial de tests y exámenes", "سجل الاختبارات والامتحانات")
    _add(T, "home_exam", "正式考试", "正式考試", "Formal Exam", "Prüfung", "Examen", "Экзамен", "本試験", "모의고사", "Examen formal", "امتحان رسمي")
    _add(T, "ov_hist_empty", "尚未产生入档自测或考试记录，可随时在首页点击「自测 / 考试」检验掌握度。", "尚未產生入檔自測或考試記錄，可隨時在首頁點擊「自測 / 考試」檢驗掌握度。", "No recorded quizzes or exams yet. Click Quiz or Exam on Home anytime.", "Noch keine Einträge. Starten Sie jederzeit einen Test oder eine Prüfung.", "Aucun test ou examen enregistré. Lancez-en un depuis l'accueil.", "Записей пока нет. Запустите тест или экзамен на главной странице.", "まだ記録がありません。ホームの「テスト / 試験」からいつでも受験できます。", "기록이 없습니다. 홈에서 테스트 또는 시험을 시작해 보세요.", "Aún no hay registros. Inicia un Autotest o Examen desde Inicio.", "لا توجد سجلات بعد. ابدأ اختبارًا أو امتحانًا من الرئيسية.")
    _add(T, "ov_hist_row_vocab", "≈ {v} 词（{c}/{t} 题）", "≈ {v} 詞（{c}/{t} 題）", "≈ {v} words ({c}/{t})", "≈ {v} Wörter ({c}/{t})", "≈ {v} mots ({c}/{t})", "≈ {v} слов ({c}/{t})", "≈ {v} 語（{c}/{t} 問）", "≈ {v}어 ({c}/{t})", "≈ {v} pal. ({c}/{t})", "≈ {v} كلمة ({c}/{t})")
    _add(T, "ov_hist_row_score", "{s} 分 · {g}（{c}/{t} 题）", "{s} 分 · {g}（{c}/{t} 題）", "{s} pts · {g} ({c}/{t})", "{s} Pkt · {g} ({c}/{t})", "{s} pts · {g} ({c}/{t})", "{s} б. · {g} ({c}/{t})", "{s} 点 · {g}（{c}/{t} 問）", "{s}점 · {g} ({c}/{t})", "{s} pts · {g} ({c}/{t})", "{s} نقطة · {g} ({c}/{t})")
    _add(T, "ov_native_tip", "打开 Anki 原生高级统计报表", "開啟 Anki 原生進階統計報表", "Open Anki's native advanced statistics report", "Ankis native Berichte mit erweiterten Statistiken öffnen", "Ouvrir les statistiques avancées natives d'Anki", "Открыть встроенный расширенный отчёт статистики Anki", "Anki 標準の詳細統計レポートを開く", "Anki 기본 고급 통계 보고서 열기", "Abrir el informe de estadísticas avanzadas nativo de Anki", "فتح تقرير الإحصاءات المتقدمة الأصلي في Anki")

    # ---- FSRS Helper Dialog ----
    _add(T, "fsrs_sub", "全局调度微调、异常修复与常用自动选项", "全域排程微調、異常修復與常用自動選項", "Global scheduling tuning, anomaly repair, and common automation options", "Globale Planungsfeinabstimmung, Fehlerbehebung und gängige Automatikoptionen", "Réglage global de la planification, réparation des anomalies et options d'automatisation courantes", "Глобальная настройка планирования, исправление сбоев и общие параметры автоматизации", "全体スケジュールの微調整、異常修復、よく使う自動オプション", "전역 스케줄링 미세 조정, 이상 복구 및 자주 쓰는 자동 옵션", "Ajuste global de la planificación, reparación de anomalías y opciones de automatización habituales", "ضبط دقيق للجدولة الشاملة وإصلاح الأعطال وخيارات الأتمتة الشائعة")
    _add(T, "fsrs_sec_batch", "批量调度工具", "批次排程工具", "Batch Scheduling Tools", "Stapel-Planungstools", "Outils de planification par lot", "Пакетное планирование", "一括スケジュールツール", "일괄 스케줄링 도구", "Herramientas por lotes", "أدوات الجدولة الجماعية")
    _add(T, "fsrs_sec_fix", "异常修复与维护", "異常修復與維護", "Fixes & Maintenance", "Korrekturen & Wartung", "Corrections et maintenance", "Исправления и уход", "修復とメンテナンス", "오류 복구 및 유지관리", "Reparación y mantenimiento", "الإصلاح والصيانة")
    _add(T, "fsrs_sec_auto", "常用自动选项", "常用自動選項", "Automation Options", "Automatik-Optionen", "Options automatiques", "Автоматические опции", "自動オプション", "자동화 옵션", "Opciones automáticas", "خيارات تلقائية")
    _add(T, "fsrs_btn_resched_all", "重排全部词条", "重排全部詞條", "Reschedule All Cards", "Alle Karten neu planen", "Replanifier tout", "Перепланировать всё", "全カードを再スケジュール", "전체 카드 재조정", "Reprogramar todas", "إعادة جدولة الكل")
    _add(T, "fsrs_btn_resched_rec", "重排近 {d} 天词条", "重排近 {d} 天詞條", "Reschedule Last {d}d", "Letzte {d}T neu planen", "Replanifier ({d}j)", "Перепланировать ({d} д.)", "直近 {d} 日分を再調整", "최근 {d}일 카드 재조정", "Reprogramar ({d} d.)", "إعادة جدولة آخر {d}ي")
    _add(T, "fsrs_btn_free_days", "安排休息日", "安排休息日", "Set Free Days", "Freie Tage festlegen", "Jours de repos", "Дни отдыха", "休養日を設定", "휴식일 설정", "Días libres", "تحديد أيام الراحة")
    _add(T, "fsrs_btn_postpone", "推迟复习", "延後複習", "Postpone Reviews", "Verschieben", "Reporter", "Отложить", "復習を延期", "복습 미루기", "Posponer repasos", "تأجيل المراجعات")
    _add(T, "fsrs_btn_advance", "提前复习", "提前複習", "Advance Reviews", "Vorziehen", "Avancer", "Приблизить", "復習を前倒し", "복습 앞당기기", "Adelantar repasos", "تقديم المراجعات")
    _add(T, "fsrs_btn_flatten", "展平未来负载", "展平未來負載", "Flatten Future Load", "Last glätten", "Lisser la charge", "Выровнять нагрузку", "今後の負荷を平滑化", "향후 복습량 평탄화", "Suavizar carga futura", "توزيع الحمل المستقبلي")
    _add(T, "fsrs_btn_disperse", "分散关联词条", "分散關聯詞條", "Disperse Siblings", "Geschwister verteilen", "Disperser les cartes liées", "Разнести связанные", "関連カードを分散", "연관 카드 분산", "Dispersar tarjetas hermanas", "تفريق البطاقات المرتبطة")
    _add(T, "fsrs_btn_easy_days", "应用轻松日", "套用輕鬆日", "Apply Easy Days", "Leichte Tage anwenden", "Appliquer jours légers", "Применить лёгкие дни", "ゆとり日を適用", "여유일 적용", "Aplicar días ligeros", "تطبيق الأيام الخفيفة")
    _add(T, "fsrs_btn_fix_hard", "修复「困难」误用记录", "修復「困難」誤用記錄", 'Remedy "Hard" Misuse', '„Schwer“-Fehlnutzung beheben', 'Corriger abus de « Difficile »', 'Исправить «Трудно»', "「難しい」誤用を修復", "'어려움' 오용 기록 복구", 'Corregir abuso de «Difícil»', 'إصلاح إساءة «صعب»')
    _add(T, "fsrs_btn_undo_hard", "撤销「困难」误用修复", "撤銷「困難」誤用修復", 'Undo "Hard" Remedy', '„Schwer“-Korrektur rückgängig', 'Annuler correction « Difficile »', 'Отменить испр. «Трудно»', "「難しい」修復を取消", "'어려움' 복구 취소", 'Deshacer corr. «Difícil»', 'التراجع عن إصلاح «صعب»')
    _add(T, "fsrs_btn_del_red", "删除冗余重排记录", "刪除冗餘重排記錄", "Remove Redundant Reschedules", "Redundante Einträge löschen", "Supprimer entrées redondantes", "Удалить лишние записи", "重複スケジュール履歴を削除", "중복 재조정 기록 삭제", "Eliminar registros redundantes", "حذف سجلات الجدولة المكررة")
    _add(T, "fsrs_btn_clear_custom", "清除自定义调度数据", "清除自訂排程資料", "Clear Custom Data", "Benutzerdaten löschen", "Effacer données perso", "Очистить custom-данные", "カスタムデータを消去", "사용자 지정 데이터 삭제", "Borrar datos personalizados", "مسح البيانات المخصصة")
    _add(T, "fsrs_chk_sync", "同步后自动重排词条", "同步後自動重排詞條", "Auto-reschedule cards reviewed on other devices after sync", "Nach Sync automatisch neu planen", "Replanifier auto après synchro", "Автоперепланирование после синхр.", "同期後に他端末の復習分を自動再調整", "동기화 후 카드 자동 재조정", "Reprogramar auto tras sincronizar", "إعادة جدولة تلقائية بعد المزامنة")
    _add(T, "fsrs_chk_disperse", "复习时自动分散关联词条", "複習時自動分散關聯詞條", "Auto-disperse siblings when reviewed", "Geschwister beim Lernen automatisch verteilen", "Disperser auto les cartes liées", "Авторазнос связанных карточек", "復習時に関連カードを自動分散", "복습 시 연관 카드 자동 분산", "Dispersar tarjetas hermanas auto", "تفريق تلقائي عند المراجعة")
    _add(T, "fsrs_chk_true_ret", "统计中显示真实保留率", "統計中顯示真實保留率", "Show True Retention in Stats", "Echte Behaltensquote in Statistik zeigen", "Afficher la rétention réelle", "Показывать реальное удержание", "統計に真の定着率を表示", "통계에 실제 기억 유지율 표시", "Mostrar retención real en estadísticas", "إظهار الاحتفاظ الحقيقي في الإحصائيات")
    _add(T, "fsrs_chk_dsr", "复习时显示记忆状态 (DSR)", "複習時顯示記憶狀態 (DSR)", "Display Memory State (DSR) during review", "Speicherzustand (DSR) beim Lernen zeigen", "Afficher l'état mémoire (DSR)", "Показывать состояние памяти (DSR)", "復習時に記憶状態 (DSR) を表示", "복습 시 기억 상태(DSR) 표시", "Mostrar estado de memoria (DSR)", "إظهار حالة الذاكرة (DSR)")
    _add(T, "fsrs_missing", "未检测到 FSRS 功能：{name}", "未偵測到 FSRS 功能：{name}", "FSRS action not found: {name}", "FSRS-Funktion fehlt: {name}", "Fonction FSRS introuvable : {name}", "Функция FSRS не найдена: {name}", "FSRS 機能が見つかりません：{name}", "FSRS 기능을 찾을 수 없음: {name}", "Función FSRS no encontrada: {name}", "وظيفة FSRS غير متوفرة: {name}")
    _add(T, "fsrs_op_fail", "操作失败：{err}", "操作失敗：{err}", "Action failed: {err}", "Aktion fehlgeschlagen: {err}", "Échec de l'opération : {err}", "Ошибка операции: {err}", "操作に失敗しました：{err}", "작업 실패: {err}", "Error en la operación: {err}", "فشلت العملية: {err}")
    _add(T, "fsrs_addon_missing", "未检测到 FSRS 助手插件", "未偵測到 FSRS 助手外掛", "FSRS Helper add-on not detected", "FSRS-Helfer nicht gefunden", "Module FSRS Helper introuvable", "Модуль FSRS Helper не найден", "FSRS Helper アドオンが見つかりません", "FSRS 도우미 애드온을 찾을 수 없습니다", "Complemento FSRS Helper no detectado", "لم يتم العثور على إضافة FSRS Helper")

    # ---- Deck Study Plan Dialog ----
    _add(T, "plan_cur_deck", "当前词库", "目前詞庫", "Current Deck", "Aktueller Stapel", "Paquet actuel", "Текущая колода", "現在のデッキ", "현재 단어장", "Mazo actual", "المجموعة الحالية")
    _add(T, "plan_title", "学习计划 · {name}", "學習計畫 · {name}", "Study Plan · {name}", "Lernplan · {name}", "Plan d'étude · {name}", "План обучения · {name}", "学習プラン · {name}", "학습 계획 · {name}", "Plan de estudio · {name}", "خطة الدراسة · {name}")
    _add(T, "plan_preset_sec", "学习方案", "學習方案", "Study Plan", "Lernplan", "Plan d'étude", "План обучения", "学習プラン", "학습 계획", "Plan de estudio", "خطة الدراسة")
    _add(T, "plan_preset_fmt", "方案 {id}", "方案 {id}", "Preset {id}", "Vorlage {id}", "Préréglage {id}", "Пресет {id}", "プリセット {id}", "프리셋 {id}", "Preajuste {id}", "قالب {id}")
    _add(T, "plan_preset_default", "系统默认", "系統預設", "Default", "Standard", "Par défaut", "По умолчанию", "デフォルト", "기본값", "Predeterminado", "افتراضي")
    _add(T, "plan_pace_sec", "每日节奏", "每日節奏", "Daily Pace", "Tagesrhythmus", "Rythme quotidien", "Ежедневный темп", "1日のペース", "일일 학습 리듬", "Ritmo diario", "الوتيرة اليومية")
    _add(T, "plan_new_limit", "每日新词上限", "每日新詞上限", "New cards / day", "Neue / Tag", "Nouvelles / jour", "Новых / день", "1日の新規上限", "일일 새 단어", "Nuevas / día", "الجديدة / يوم")
    _add(T, "plan_rev_limit", "每日复习上限", "每日複習上限", "Max reviews / day", "Max. Wdh. / Tag", "Max révisions / jour", "Макс. повторов / день", "1日の復習上限", "일일 복습 한도", "Máx. repasos / día", "أقصى مراجعات / يوم")
    _add(T, "plan_new_sfx", " 词/天", " 詞/天", " /day", " /Tag", " /jour", " /день", " 語/日", " 개/일", " /día", " /يوم")
    _add(T, "plan_rev_sfx", " 次/天", " 次/天", " /day", " /Tag", " /jour", " /день", " 回/日", " 회/일", " /día", " /يوم")
    _add(T, "plan_rev_hint", "建议 100~200", "建議 100~200", "Suggested 100–200", "Empfohlen 100–200", "Suggéré 100–200", "Рекомендуется 100–200", "推奨 100～200", "권장 100~200", "Sugerido 100–200", "مقترح 100–200")
    _add(T, "plan_ret_lbl", "记忆保留率", "記憶保留率", "Desired Retention", "Ziel-Behaltensquote", "Rétention visée", "Целевое удержание", "目標定着率", "목표 기억 유지율", "Retención deseada", "معدل الاحتفاظ المطلوب")
    _add(T, "plan_lang_lbl", "词库语种", "詞庫語種", "Deck Language", "Stapelsprache", "Langue du paquet", "Язык колоды", "デッキ言語", "덱 언어", "Idioma del mazo", "لغة المجموعة")
    _add(T, "plan_lang_auto", "自动识别（当前：{name}）", "自動識別（目前：{name}）", "Auto-detect ({name})", "Automatisch ({name})", "Auto ({name})", "Авто ({name})", "自動判別（現在：{name}）", "자동 감지 (현재: {name})", "Automático ({name})", "تلقائي ({name})")
    _add(T, "plan_ret_85", "85% · 轻松省力", "85% · 輕鬆省力", "85% · Easy & relaxed", "85 % · Mühelos", "85 % · Sans effort", "85 % · Легко и просто", "85%・らくらく", "85% · 편안하게", "85 % · Sin esfuerzo", "85% · بسهولة ويسر")
    _add(T, "plan_ret_90", "90% · 平衡推荐", "90% · 均衡推薦", "90% · Balanced", "90 % · Ausgewogen", "90 % · Équilibré", "90% · Сбалансированный", "90%・バランス推奨", "90% · 균형 추천", "90 % · Equilibrado", "90% · موصى به متوازن")
    _add(T, "plan_ret_93", "93% · 考前冲刺", "93% · 考前衝刺", "93% · Exam Sprint", "93 % · Prüfungs-Endspurt", "93 % · Sprint avant examen", "93 % · Рывок перед экзаменом", "93% · 試験直前対策", "93% · 시험 직전 스퍼트", "93 % · Sprint preexamen", "93% · اندفاع ما قبل الاختبار")
    _add(T, "plan_ret_custom", "{p}% · 当前方案自定义", "{p}% · 目前方案自訂", "{p}% · Custom preset value", "{p}% · Benutzerdefiniert", "{p} % · Personnalisé", "{p}% · Своё значение", "{p}% · カスタム設定", "{p}% · 사용자 지정", "{p}% · Personalizado", "{p}% · قيمة مخصصة")
    _add(T, "plan_easy_sec", "每周轻松日", "每週輕鬆日", "Weekly Easy Day", "Wöchentlicher Leicht-Tag", "Journée facile hebdo", "Лёгкий день недели", "週1の軽めの日", "주간 가벼운 날", "Día fácil semanal", "يوم خفيف أسبوعي")
    _add(T, "plan_share_only", "当前仅本词库使用此学习方案", "目前僅此詞庫使用此學習方案", "Only this deck uses this study plan", "Nur dieses Deck nutzt diesen Lernplan", "Seul ce paquet utilise ce plan d'étude", "Этот план обучения используется только этой колодой", "この学習プランはこのデッキのみで使用中", "이 학습 계획은 이 덱에서만 사용 중", "Solo este mazo usa este plan de estudio", "هذه المجموعة فقط تستخدم خطة الدراسة هذه")
    _add(T, "plan_share_multi", "此方案当前被 {n} 个词库共用（{names}）", "此方案目前由 {n} 個詞庫共用（{names}）", "This plan is currently shared by {n} decks ({names})", "Dieser Plan wird derzeit von {n} Deck-Sammlungen geteilt ({names})", "Ce plan est actuellement partagé par {n} banques de mots ({names})", "Этот план сейчас используется в {n} колодах ({names})", "このプランは現在 {n} 個の単語帳で共有されています（{names}）", "이 플랜은 현재 {n}개의 단어장에서 공유 중입니다({names})", "Este plan se comparte actualmente en {n} mazos ({names})", "تتم مشاركة هذه الخطة حاليًا بين {n} من مجموعات المفردات ({names})")
    _add(T, "plan_share_default", "修改将同步更新此方案下的每日配额", "修改將同步更新此方案下的每日配額", "Saving updates daily quotas for this preset", "Speichern aktualisiert diese Vorlage", "Enregistrer met à jour ce préréglage", "Сохранение обновит этот пресет", "保存するとこのプリセットの設定が更新されます", "저장 시 이 프리셋의 일일 한도가 업데이트됩니다", "Al guardar se actualizará este preajuste", "الحفظ يحدّث الحصص اليومية لهذا القالب")
    _add(T, "plan_native_btn", "原生完整设置", "原生完整設定", "Native Deck Options", "Native Stapeloptionen", "Options natives", "Нативные опции", "詳細設定 (Anki)", "기본 전체 옵션", "Opciones nativas", "خيارات Anki الكاملة")
    _add(T, "plan_saved_toast", "已保存学习计划（每日 {n} 新词 · 复习上限 {r}）", "已儲存學習計畫（每日 {n} 新詞 · 複習上限 {r}）", "Study plan saved ({n} new/day · {r} max reviews)", "Lernplan gespeichert ({n} neu/Tag · {r} max. Wdh.)", "Plan enregistré ({n} nouv./j · {r} max rép.)", "План сохранён ({n} новых/д · макс. {r})", "学習プランを保存（新規 {n} / 復習上限 {r}）", "학습 계획 저장됨 (새 단어 {n} · 복습 한도 {r})", "Plan guardado ({n} nuevas/d · máx. {r})", "تم حفظ الخطة ({n} جديدة · أقصى مراجعة {r})")

    # ---- Mistake Book / Today Stats / Sync / Backup / Menus / Toasts ----
    _add(T, "err_title", "拼写错词本", "拼寫錯詞本", "Mistake Book", "Fehlerbuch", "Carnet d'erreurs", "Книга ошибок", "苦手単語帳", "오답노트", "Cuaderno de errores", "دفتر الأخطاء")
    _add(T, "err_cnt_badge", "{n} 个词条", "{n} 個詞條", "{n} cards", "{n} Karten", "{n} cartes", "{n} карт.", "{n} 枚", "{n}장", "{n} tarjetas", "{n} بطاقة")
    _add(T, "err_desc", "当前共有 {n} 个拼写易错词条（标签：{tag}）。\n建议点击「立即回炉特训」，在自由练习中一次拼对后将自动移出错词本。", "目前共有 {n} 個拼寫易錯詞條（標籤：{tag}）。\n建議點擊「立即回炉特訓」，在自由練習中一次拼對後將自動移出錯詞本。", "{n} cards in your Mistake Book (tag: {tag}).\nStart a drill below — nailing a word on the 1st try removes it automatically.", "{n} Karten im Fehlerbuch (Tag: {tag}).\nÜben Sie jetzt – beim ersten Treffer wird ein Wort automatisch entfernt.", "{n} cartes dans votre carnet d'erreurs (tag : {tag}).\nLancez la session — une réussite du 1er coup les retire automatiquement.", "{n} карточек в книге ошибок (метка: {tag}).\nЗапустите тренировку — ввод с 1-й попытки автоматически снимет метку.", "苦手単語が {n} 枚あります（タグ：{tag}）。\n下のボタンで特訓開始。一発正解すると自動で解除されます。", "오답노트에 {n}장의 카드가 있습니다 (태그: {tag}).\n특훈을 시작해 첫 시도에 맞추면 자동으로 목록에서 제거됩니다.", "Tienes {n} tarjetas en Errores (etiqueta: {tag}).\nInicia la práctica — acertar al 1.er intento las elimina automáticamente.", "لديك {n} بطاقة في دفتر الأخطاء (الوسم: {tag}).\nابدأ التدريب — الإجابة من أول محاولة تزيلها تلقائيًا.")
    _add(T, "err_btn_browse", "在浏览器中查看", "在瀏覽器中檢視", "Open in Browser", "Im Browser öffnen", "Voir dans Parcourir", "Открыть в браузере", "ブラウザで表示", "브라우저에서 보기", "Ver en el explorador", "عرض في المتصفح")
    _add(T, "err_btn_drill", "立即回炉特训", "立即回爐特訓", "Start Mistake Drill", "Fehler-Drill starten", "Lancer la révision", "Начать разбор", "今すぐ特訓開始", "지금 오답 특훈", "Iniciar repaso", "ابدأ تدريب الأخطاء")
    _add(T, "err_empty_toast", "目前还没有拼写易错词，继续保持", "目前還沒有拼寫易錯詞，繼續保持", "No mistakes recorded yet — keep it up!", "Noch keine Fehler – weiter so!", "Aucune erreur pour l'instant, bravo !", "Ошибок пока нет — так держать!", "現在、苦手単語はありません。その調子！", "아직 오답 단어가 없습니다. 잘하고 계세요!", "Aún no hay errores — ¡sigue así!", "لا توجد أخطاء مسجلة بعد — استمر!")

    _add(T, "today_stats_win", "拼写训练 · 今日统计", "拼寫訓練 · 今日統計", "Today's Spelling Stats", "Heutige Schreibstatistik", "Statistiques du jour", "Статистика за сегодня", "今日のスペル統計", "오늘의 철자 통계", "Estadísticas de hoy", "إحصائيات اليوم")
    _add(T, "today_stats_hdr", "今日拼写统计", "今日拼寫統計", "Today's Spelling", "Heutiges Training", "Orthographe du jour", "Диктант за сегодня", "今日のスペル記録", "오늘의 철자 기록", "Ortografía de hoy", "إملاء اليوم")
    _add(T, "today_stats_sub", "{date} · 当前模式：{mode}", "{date} · 目前模式：{mode}", "{date} · Mode: {mode}", "{date} · Modus: {mode}", "{date} · Mode : {mode}", "{date} · Режим: {mode}", "{date} · モード：{mode}", "{date} · 모드: {mode}", "{date} · Modo: {mode}", "{date} · الوضع: {mode}")
    _add(T, "today_stats_done", "今日完成拼写", "今日完成拼寫", "Completed Today", "Heute geübt", "Terminés aujourd'hui", "Пройдено сегодня", "本日完了", "오늘 완료", "Completadas hoy", "مكتمل اليوم")
    _add(T, "today_stats_pass", "一次拼写全对", "一次拼寫全對", "1st-Try Perfect", "Sofort richtig", "Réussis du 1er coup", "Верно с 1-й попытки", "一発正解", "첫 시도 정답", "Aciertos al 1.º", "صحيح من أول مرة")
    _add(T, "today_stats_corr", "纠错 / 错词 ({tag})", "糾錯 / 錯詞 ({tag})", "Corrected / Mistakes ({tag})", "Korrigiert / Fehler ({tag})", "Corrigés / Erreurs ({tag})", "Исправл. / Ошибки ({tag})", "修正 / 苦手 ({tag})", "교정 / 오답 ({tag})", "Corregidas / Errores ({tag})", "مصححة / أخطاء ({tag})")
    _add(T, "today_stats_ok", "知道了", "知道了", "Got it", "Verstanden", "Compris", "Понятно", "閉じる", "확인", "Entendido", "حسنًا")

    _add(T, "sync_btn_login", "登录", "登入", "Sign In", "Anmelden", "Connexion", "Войти", "ログイン", "로그인", "Iniciar sesión", "دخول")
    _add(T, "sync_logging_in", "登录中…", "登入中…", "Signing in…", "Anmelden…", "Connexion…", "Вход…", "ログイン中…", "로그인 중…", "Iniciando…", "جارٍ الدخول…")
    _add(T, "sync_checking", "正在连接同步服务器校验账号…", "正在連線同步伺服器校驗帳號…", "Verifying credentials with sync server…", "Anmeldedaten werden geprüft…", "Vérification auprès du serveur…", "Проверка учётных данных…", "同期サーバーで認証中…", "동기화 서버 인증 중…", "Verificando credenciales…", "جارٍ التحقق من الحساب…")
    _add(T, "sync_need_cred", "请输入 AnkiWeb 账号和密码。", "請輸入 AnkiWeb 帳號和密碼。", "Please enter your AnkiWeb account and password.", "Bitte Konto und Passwort eingeben.", "Veuillez saisir votre identifiant et mot de passe.", "Введите логин и пароль AnkiWeb.", "アカウントとパスワードを入力してください。", "계정과 비밀번호를 입력하세요.", "Introduce tu cuenta y contraseña de AnkiWeb.", "يرجى إدخال الحساب وكلمة المرور.")
    _add(T, "sync_no_col", "当前未打开本地词库，无法执行登录。", "目前未開啟本機詞庫，無法執行登入。", "No active collection open.", "Keine Sammlung geöffnet.", "Aucune collection ouverte.", "Коллекция не открыта.", "コレクションが開かれていません。", "열린 컬렉션이 없습니다.", "No hay ninguna colección abierta.", "لا توجد مجموعة مفتوحة حاليًا.")
    _add(T, "sync_ok_toast", "已登录云端账号：{u}，需要时点击「同步数据」即可", "已登入雲端帳號：{u}，需要時點擊「同步資料」即可", "Signed in to cloud account: {u}. Click \"Sync Data\" whenever needed.", "Bei Cloud-Konto angemeldet: {u}. Klicken Sie bei Bedarf auf „Daten synchronisieren“.", "Connecté au compte cloud : {u}. Cliquez sur « Synchroniser les données » si nécessaire.", "Вы вошли в облачную учётную запись: {u}. При необходимости нажмите «Синхронизировать данные».", "クラウドアカウントにログイン済み：{u}。必要に応じて「データを同期」をクリックしてください。", "클라우드 계정에 로그인됨: {u}. 필요할 때 \"데이터 동기화\"를 클릭하세요.", "Sesión iniciada en la cuenta en la nube: {u}. Haz clic en «Sincronizar datos» cuando sea necesario.", "تم تسجيل الدخول إلى حساب السحابة: {u}. انقر على «مزامنة البيانات» عند الحاجة.")
    _add(T, "sync_fail_cred", "账号或密码错误，或网络无法连接 AnkiWeb", "帳號或密碼錯誤，或網路無法連線 AnkiWeb", "Invalid credentials or unable to reach AnkiWeb", "Ungültige Daten oder keine Verbindung zu AnkiWeb", "Identifiants invalides ou AnkiWeb inaccessible", "Неверный логин/пароль или нет связи с AnkiWeb", "認証エラー、または AnkiWeb に接続できません", "계정/비밀번호 오류 또는 AnkiWeb 연결 불가", "Credenciales incorrectas o sin conexión a AnkiWeb", "بيانات غير صحيحة أو تعذر الاتصال بـ AnkiWeb")
    _add(T, "sync_fail_prefix", "登录失败：{msg}", "登入失敗：{msg}", "Sign-in failed: {msg}", "Anmeldung fehlgeschlagen: {msg}", "Échec de connexion : {msg}", "Ошибка входа: {msg}", "ログイン失敗：{msg}", "로그인 실패: {msg}", "Error al iniciar sesión: {msg}", "فشل تسجيل الدخول: {msg}")
    _add(T, "sync_logout_toast", "已退出 Anki 同步账号（本地词库与进度完好保留）", "已登出 Anki 同步帳號（本機詞庫與進度完好保留）", "Signed out (local decks & progress remain intact)", "Abgemeldet (lokale Daten bleiben erhalten)", "Déconnecté (vos données locales restent intactes)", "Выход выполнен (локальные данные сохранены)", "ログアウトしました（ローカルデータは安全に保持）", "로그아웃됨 (로컬 데이터는 안전하게 유지됩니다)", "Sesión cerrada (tus datos locales permanecen intactos)", "تم تسجيل الخروج (بياناتك المحلية محفوظة)")

    _add(T, "set_auto_detect", "自动识别（{name}）", "自動識別（{name}）", "Auto-detect ({name})", "Automatisch ({name})", "Auto ({name})", "Авто ({name})", "自動検出（{name}）", "자동 인식 ({name})", "Automático ({name})", "تلقائي ({name})")
    _add(T, "set_auto_detect_none", "自动识别（未检测到）", "自動識別（未偵測到）", "Auto-detect (None)", "Automatisch (Keine)", "Auto (Aucun)", "Авто (Не найдено)", "自動検出（なし）", "자동 인식 (없음)", "Automático (Ninguno)", "تلقائي (لا يوجد)")
    _add(T, "set_date_err", "请填写有效的完整日期，例如 2027-06-12（单月/单日无需补 0，也可留空）", "請填寫有效的完整日期，例如 2027-06-12（單月/單日無需補 0，也可留空）", "Enter a valid full date (e.g., 2027-06-12; single-digit month/day allowed) or leave blank", "Gültiges vollständiges Datum eingeben (z. B. 2027-06-12) oder leer lassen", "Saisissez une date complète valide (ex. 2027-06-12) ou laissez vide", "Введите корректную полную дату (напр. 2027-06-12) или оставьте пустым", "有効な日付を入力してください（例：2027-06-12、空欄も可）", "유효한 전체 날짜를 입력하거나(예: 2027-06-12) 비워 두세요", "Introduce una fecha completa válida (ej. 2027-06-12) o déjala vacía", "أدخل تاريخًا كاملاً صالحًا (مثل 2027-06-12) أو اتركه فارغًا")
    _add(T, "bak_done_toast", "已完成一次本地集合备份", "已完成一次本機集合備份", "Local collection backup created", "Lokale Sicherung erstellt", "Sauvegarde locale créée", "Локальная резервная копия создана", "ローカルバックアップを作成しました", "로컬 컬렉션 백업이 완료되었습니다", "Copia de seguridad local creada", "تم إنشاء نسخة احتياطية محلية")
    _add(T, "bak_import", "导入词库（支持多格式自动转换）", "匯入詞庫（支援多格式自動轉換）", "Import Deck (Auto-Convert Formats)", "Stapel importieren (Auto-Konvertierung)", "Importer un paquet (conversion auto)", "Импорт колоды (автоконвертация)", "単語帳を取込（多形式自動変換）", "단어장 가져오기 (자동 형식 변환)", "Importar mazo (conversión automática)", "استيراد حزمة (تحويل تلقائي)")
    _add(T, "bak_export", "导出词库 / 备份 (.apkg / .colpkg)", "匯出詞庫 / 備份 (.apkg / .colpkg)", "Export Deck / Backup (.apkg / .colpkg)", "Export / Sicherung (.apkg / .colpkg)", "Exporter / Sauvegarder (.apkg / .colpkg)", "Экспорт / Бэкап (.apkg / .colpkg)", "エクスポート / バックアップ", "내보내기 / 백업 (.apkg / .colpkg)", "Exportar / Copia (.apkg / .colpkg)", "تصدير / نسخ احتياطي")
    _add(T, "bak_now", "立即创建本地备份", "立即建立本機備份", "Create Local Backup Now", "Lokale Sicherung jetzt erstellen", "Créer une sauvegarde locale", "Создать локальный бэкап", "今すぐローカルバックアップ", "지금 로컬 백업 생성", "Crear copia local ahora", "إنشاء نسخة محلية الآن")
    _add(T, "bak_open_dir", "打开学习数据目录", "開啟學習資料目錄", "Open Data Folder", "Datenordner öffnen", "Ouvrir le dossier de données", "Открыть папку данных", "データフォルダを開く", "학습 데이터 폴더 열기", "Abrir carpeta de datos", "فتح مجلد البيانات")

    _add(T, "toast_mode_switched", "已切换为「{name}」", "已切換為「{name}」", "Switched to {name}", "Gewechselt zu {name}", "Mode : {name}", "Режим: {name}", "「{name}」に切替ました", "'{name}' 모드로 전환됨", "Modo cambiado a {name}", "تم التبديل إلى {name}")
    _add(T, "toast_temp_cleared", "已将词条安全归还并收起临时练习", "已將詞條安全歸還並收合臨時練習", "Temporary practice closed & cards returned safely", "Temporäre Übung beendet & Karten zurückgelegt", "Session temporaire fermée et cartes remises", "Временная практика закрыта, карточки возвращены", "臨時練習を終了しカードを元に戻しました", "임시 연습을 종료하고 카드를 안전하게 복귀했습니다", "Práctica temporal cerrada; tarjetas devueltas", "تم إغلاق التدريب المؤقت وإرجاع البطاقات")
    _add(T, "toast_no_temp", "当前没有需要收起的临时练习", "目前沒有需要收合的臨時練習", "No active temporary practice to close", "Keine aktive temporäre Übung vorhanden", "Aucune session temporaire active", "Нет активной временной практики", "終了する臨時練習はありません", "정리할 임시 연습이 없습니다", "No hay ninguna práctica temporal activa", "لا يوجد تدريب مؤقت نشط")
    _add(T, "toast_main_done", "今日主线已完成，可选组自由加练", "今日主線已完成，可選組自由加練", "Today's main queue is done — try Groups for extra practice", "Heutiges Pensum erledigt – nutze Gruppen zum Weiterüben", "File principale terminée — essayez les Groupes", "Основной план выполнен — можно практиковаться по группам", "今日のメインは完了です。グループ練習もどうぞ", "오늘 핵심 학습 완료! 그룹 학습을 이용해 보세요", "Cola principal lista — practica por Grupos", "انتهت قائمة اليوم — جرّب المجموعات")
    _add(T, "toast_no_phrase", "未找到口语短语词库，可在设置→目标与词库指定", "未找到口語短語詞庫，可在設定→目標與詞庫指定", "No phrases deck found — bind one in Settings → Goals & Decks", "Kein Phrasen-Stapel gefunden – in Einstellungen zuordnen", "Aucun paquet d'expressions — définissez-le dans Paramètres", "Колода фраз не найдена — укажите её в настройках", "フレーズ集が見つかりません（設定→目標とデッキで指定）", "회화 단어장이 없습니다 (설정→목표 및 덱에서 지정)", "No se halló mazo de frases — asígnalo en Ajustes", "لا توجد مجموعة عبارات — عيّنها في الإعدادات")
    _add(T, "toast_no_ahead_30", "未来 30 天暂无已学到期词条", "未來 30 天暫無已學到期詞條", "No studied cards due within the next 30 days", "Keine gelernten Karten in den nächsten 30 Tagen fällig", "Aucune carte étudiée prévue sous 30 jours", "Нет изученных карточек со сроком в ближайшие 30 дней", "今後30日間に予定された復習カードはありません", "향후 30일 내 복습 예정 카드가 없습니다", "No hay tarjetas previstas en los próximos 30 días", "لا توجد بطاقات مستحقة خلال 30 يومًا")
    _add(T, "toast_no_today_words", "今天还没有学过的词，先学几个再来盲听检验", "今天還沒有學過的詞，先學幾個再來盲聽檢驗", "No words studied today yet — study a few first", "Heute noch keine Wörter gelernt – erst einige lernen", "Aucun mot étudié aujourd'hui pour le moment", "Сегодня ещё нет изученных слов", "今日学んだ単語がまだありません", "오늘 학습한 단어가 아직 없습니다", "Aún no has estudiado palabras hoy", "لم تدرس كلمات اليوم بعد")
    _add(T, "toast_all_done", "今日学习任务已全部完成", "今日學習任務已全部完成", "All study tasks for today are complete!", "Alle Aufgaben für heute erledigt!", "Toutes les tâches du jour sont terminées !", "Все задачи на сегодня выполнены!", "今日の学習タスクは全て完了しました", "오늘의 모든 학습이 완료되었습니다", "¡Todas las tareas de hoy están completas!", "اكتملت جميع مهام اليوم!")
    _add(T, "toast_no_unfinished", "暂无未完成的练习", "暫無未完成的練習", "No unfinished session to resume", "Keine offene Übung vorhanden", "Aucune session en cours", "Нет незавершённой практики", "未完了の練習はありません", "미완료된 연습이 없습니다", "No hay sesiones pendientes", "لا توجد جلسة غير مكتملة")
    _add(T, "toast_group_empty", "该组暂无可练习词条", "該組暫無可練習詞條", "No cards available in this group", "Keine Karten in dieser Gruppe", "Aucune carte dans ce groupe", "В этой группе нет карточек", "このグループに練習可能なカードがありません", "이 그룹에 연습할 카드가 없습니다", "No hay tarjetas en este grupo", "لا توجد بطاقات في هذه المجموعة")
    _add(T, "toast_no_ahead_hint", "未来 30 天暂无已学到期词条，可点「选组」自由练", "未來 30 天暫無已學到期詞條，可點「選組」自由練", "No cards due in 30 days — use Groups to practice freely", "Keine Karten in 30 Tagen fällig – nutze Gruppen", "Aucune carte sous 30 jours — essayez les Groupes", "Нет карточек на 30 дней — попробуйте «Группы»", "30日以内に復習予定なし。「グループ」から練習できます", "30일 내 복습 카드 없음 — 그룹 학습을 이용해 보세요", "Sin repasos en 30 días — prueba Grupos", "لا بطاقات خلال 30 يومًا — استخدم المجموعات")
    _add(T, "toast_no_today_hint", "今天还没有学过的词，先点「随机20词」或「选组」吧", "今天還沒有學過的詞，先點「隨機20詞」或「選組」吧", "No words studied today — try Random 20 or Groups", "Heute noch nichts gelernt – probiere Zufällige 20 oder Gruppen", "Aucun mot étudié aujourd'hui — essayez 20 aléatoires ou Groupes", "Сегодня нет изученных слов — выберите «Случайные 20» или «Группы»", "今日学んだ単語がありません。「ランダム20語」や「グループ」をどうぞ", "오늘 학습 기록 없음 — 무작위 20단어나 그룹을 선택해 보세요", "Sin palabras hoy — prueba 20 al azar o Grupos", "لم تدرس اليوم بعد — جرّب 20 عشوائية أو المجموعات")
    _add(T, "toast_no_cards", "暂无可用词条", "暫無可用詞條", "No cards available", "Keine Karten verfügbar", "Aucune carte disponible", "Нет доступных карточек", "利用可能なカードがありません", "사용 가능한 카드가 없습니다", "No hay tarjetas disponibles", "لا توجد بطاقات متاحة")
    _add(T, "toast_deck_no_cards", "当前词库暂无可用词条", "目前詞庫暫無可用詞條", "No cards available in this deck", "Keine Karten in diesem Stapel", "Aucune carte dans ce paquet", "В этой колоде нет карточек", "このデッキにカードがありません", "현재 단어장에 카드가 없습니다", "No hay tarjetas en este mazo", "لا توجد بطاقات في هذه المجموعة")
    _add(T, "toast_session_saved", "本轮练习已保存，已回到首页", "本輪練習已儲存，已回到首頁", "Session saved — back to Home", "Sitzung gespeichert – zurück zur Startseite", "Session enregistrée — retour à l'accueil", "Сессия сохранена — возврат на главную", "練習を保存しホームへ戻りました", "연습이 저장되어 홈으로 돌아왔습니다", "Sesión guardada — vuelta al inicio", "تم حفظ الجلسة والعودة للرئيسية")
    _add(T, "toast_no_core", "未找到主攻核心词库，可在设置→目标与词库指定", "未找到主攻核心詞庫，可在設定→目標與詞庫指定", "No core deck found — bind one in Settings → Goals & Decks", "Kein Hauptstapel gefunden – in Einstellungen zuordnen", "Aucun paquet principal — définissez-le dans Paramètres", "Основная колода не найдена — укажите в настройках", "メイン単語帳が見つかりません（設定→目標とデッキで指定）", "핵심 단어장이 없습니다 (설정→목표 및 덱에서 지정)", "No se halló mazo principal — asígnalo en Ajustes", "لا توجد مجموعة رئيسية — عيّنها في الإعدادات")
    _add(T, "toast_no_due_days", "未来 {d} 天暂无待复习词条，试试点「选组」自由练", "未來 {d} 天暫無待複習詞條，試試點「選組」自由練", "No reviews due in {d} days — try Groups", "Keine Karten in {d} Tagen fällig – nutze Gruppen", "Aucune révision sous {d} jours — essayez les Groupes", "Нет повторов на {d} дн. — попробуйте «Группы»", "今後 {d} 日間に復習予定なし。「グループ」をお試しください", "향후 {d}일간 복습 카드 없음 — 그룹 학습을 이용해 보세요", "Sin repasos en {d} días — prueba Grupos", "لا مراجعات خلال {d} يومًا — جرّب المجموعات")
    _add(T, "toast_deck_no_ahead", "该词库未来 {d} 天暂无已学到期词条", "該詞庫未來 {d} 天暫無已學到期詞條", "No cards due in this deck for the next {d} days", "In diesem Stapel sind {d} Tage keine Karten fällig", "Aucune carte prévue dans ce paquet sous {d} jours", "В этой колоде нет сроков на ближайшие {d} дн.", "このデッキの今後 {d} 日間に復習予定はありません", "이 덱의 향후 {d}일간 복습 예정 카드가 없습니다", "Sin tarjetas previstas en este mazo en {d} días", "لا بطاقات مستحقة بهذه المجموعة خلال {d} يومًا")
    _add(T, "toast_deck_new_done", "该词库的新词已全部学完，可点击「选组」或「提前复习」巩固", "該詞庫的新詞已全部學完，可點擊「選組」或「提前複習」鞏固", "All new words in this deck are done — try Groups or Review Ahead", "Alle neuen Wörter gelernt – nutze Gruppen oder Vorziehen", "Tous les nouveaux mots sont vus — essayez Groupes ou Anticipée", "Все новые слова изучены — используйте «Группы» или «Заранее»", "このデッキの新規単語は全て完了。グループ練習や前倒し復習へどうぞ", "이 덱의 새 단어를 모두 학습했습니다 — 그룹이나 선행 복습을 이용하세요", "Todas las nuevas completadas — usa Grupos o Repaso anticipado", "اكتملت كل الكلمات الجديدة — جرّب المجموعات أو المراجعة المبكرة")

    # ---- Tools Submenu Labels ----
    _add(T, "menu_root", "拼写训练", "拼寫訓練", "Spelling & Desk", "Schreibtraining", "Orthographe & Desk", "Тренажёр", "スペル学習", "철자 학습", "Ortografía y Desk", "تدريب التهجئة")
    _add(T, "menu_toggle_spell", "快速开关拼写训练", "快速開關拼寫訓練", "Toggle Spelling Training", "Schreibtraining umschalten", "Activer/désactiver la saisie", "Вкл/выкл диктант", "スペル入力のオン/オフ", "철자 입력 켜기/끄기", "Activar/desactivar escritura", "تبديل تدريب التهجئة")
    _add(T, "menu_vocab_search", "搜索全部词库…", "搜尋全部詞庫…", "Search all decks…", "Alle Sammlungen durchsuchen…", "Rechercher dans tous les paquets…", "Поиск по всем колодам…", "すべての単語帳を検索…", "모든 단어장 검색…", "Buscar en todos los mazos…", "البحث في كل المجموعات…")
    _add(T, "menu_quick_add", "快速记生词...", "快速記生詞...", "Quick Add Word…", "Schnell Wort hinzufügen…", "Ajout rapide…", "Добавить слово…", "単語クイック追加…", "빠른 단어 추가…", "Añadir palabra…", "إضافة سريعة…")
    _add(T, "menu_free_practice", "自由练习与按组自选...", "自由練習與按組自選...", "Free Practice & Groups…", "Freies Üben & Gruppen…", "Pratique libre & Groupes…", "Свободная практика…", "自由練習・グループ選択…", "자유 학습 및 그룹…", "Práctica libre y grupos…", "تدريب حر ومجموعات…")
    _add(T, "menu_self_test", "自主抽测与词汇量筛查...", "自主抽測與詞彙量篩查...", "Self-Test & Vocab Check…", "Selbsttest & Wortschatz…", "Auto-test & Vocabulaire…", "Самотест и словарь…", "自己テスト・語彙数診断…", "자가 테스트 및 어휘량…", "Autotest y vocabulario…", "اختبار ذاتي ومفردات…")
    _add(T, "menu_toggle_bar", "显示/隐藏顶部菜单栏", "顯示/隱藏頂部選單列", "Show/Hide Classic Menu Bar", "Menüleiste ein-/ausblenden", "Afficher/masquer barre de menus", "Показать/скрыть меню", "メニューバーの表示切替", "메뉴바 표시/숨기기", "Mostrar/ocultar menú clásico", "إظهار/إخفاء شريط القوائم")
    _add(T, "menu_clear_temp", "清理未完成的临时练习", "清理未完成的臨時練習", "Close Temporary Practice", "Temporäre Übung schließen", "Fermer session temporaire", "Закрыть временную практику", "臨時練習を片付ける", "임시 연습 정리", "Cerrar práctica temporal", "إغلاق التدريب المؤقت")
    _add(T, "menu_settings", "打开设置面板...", "開啟設定面板...", "Open Settings…", "Einstellungen öffnen…", "Ouvrir les paramètres…", "Открыть настройки…", "設定を開く…", "설정 열기…", "Abrir ajustes…", "فتح الإعدادات…")
    _add(T, "menu_mistakes", "打开「拼写错词本」", "開啟「拼寫錯詞本」", "Open Mistake Book", "Fehlerbuch öffnen", "Ouvrir le carnet d'erreurs", "Открыть книгу ошибок", "苦手単語帳を開く", "오답노트 열기", "Abrir cuaderno de errores", "فتح دفتر الأخطاء")
    _add(T, "menu_overview", "学习数据总览", "學習數據總覽", "Learning Overview", "Lernübersicht", "Aperçu et analyses", "Обзор обучения", "学習データ概要", "학습 데이터 개요", "Resumen de estudio", "نظرة عامة على التعلم")
    _add(T, "menu_hide_menubar", "默认隐藏顶部传统菜单栏", "預設隱藏頂部傳統選單列", "Hide Classic Menu Bar by Default", "Klassische Menüleiste standardmäßig ausblenden", "Masquer la barre de menus par défaut", "Скрывать классическое меню по умолчанию", "既定で従来のメニューバーを隠す", "기본으로 상단 메뉴바 숨기기", "Ocultar barra de menú clásica por defecto", "إخفاء شريط القوائم الكلاسيكي افتراضيًا")


    # ---- Onboarding Step 4 Prominent Import Banner ----
    _add(T, "onb_import_banner_t", "已有词库文件？一键导入自动识别转换", "已有詞庫檔案？一鍵匯入自動識別轉換", "Have a deck or wordlist? Import with auto-conversion", "Schon einen Stapel oder eine Wortliste? Direkt importieren", "Vous avez un paquet ou une liste ? Import avec conversion auto", "Есть колода или список слов? Автоимпорт и конвертация", "単語帳・語彙リストを自動変換インポート", "단어장 파일이 있나요? 자동 변환 가져오기", "¿Tienes un mazo o lista? Importación con conversión automática", "هل لديك حزمة أو قائمة كلمات؟ استيراد بتحويل تلقائي")
    _add(T, "onb_import_banner_d", "支持九种学习语言，可导入 .apkg、Excel、CSV、Word、PDF、Markdown 和 Quizlet，按需补全发音与释义", "支援 .apkg 與 Excel / CSV / Word / PDF / Markdown / Quizlet 自動識別，涵蓋全球 9 大語種並自動補全發音與釋義", "Supports .apkg plus Excel, CSV, Word, PDF, Markdown & Quizlet across 9 global languages with auto audio & meanings", "Unterstützt .apkg sowie Excel, CSV, Word, PDF, Markdown & Quizlet für 9 Sprachen inkl. Audio & Übersetzung", "Prend en charge .apkg, Excel, CSV, Word, PDF, Markdown et Quizlet sur 9 langues avec audio et traduction auto", "Поддержка .apkg, Excel, CSV, Word, PDF, Markdown и Quizlet для 9 языков с автоозвучкой и переводом", ".apkg に加え Excel / CSV / Word / PDF / Markdown 等を自動変換し、9言語の音声・意味を補完", ".apkg 및 Excel / CSV / Word / PDF / Markdown 자동 변환, 9개 언어 발음·뜻 보완", "Compatible con .apkg, Excel, CSV, Word, PDF, Markdown y Quizlet en 9 idiomas con audio y traducción", "يدعم .apkg وExcel وCSV وWord وPDF وMarkdown وQuizlet عبر 9 لغات مع الصوت والمعاني")

    # ---- App Theme: Overview Actions & Finished Overview ----
    _add(T, "ov_act_finish", "完成并返回首页", "完成並返回首頁", "Finish & Return Home", "Beenden & Startseite", "Terminer et accueil", "Завершить на главную", "終了してホームへ", "완료 및 홈으로", "Finalizar e ir al inicio", "إنهاء والعودة للرئيسية")
    _add(T, "ov_act_next_grp", "换一组继续练", "換一組繼續練", "Try Another Group", "Andere Gruppe wählen", "Autre groupe", "Другая группа", "別のグループへ", "다른 그룹 학습", "Probar otro grupo", "مجموعة أخرى")
    _add(T, "ov_act_more", "更多练习方式（按组选词 · 提前复习 · 加学新词）", "更多練習方式（按組選詞 · 提前複習 · 加學新詞）", "More Practice Options (Groups · Ahead · +New)", "Weitere Übungsmodi (Gruppen · Vorziehen · +Neu)", "Plus d'options (Groupes · Anticipée · +Nouveaux)", "Ещё варианты (Группы · Заранее · +Новые)", "その他の練習（グループ・前倒し・新規追加）", "더 많은 학습 (그룹 · 선행 복습 · 새 단어 추가)", "Más opciones (Grupos · Anticipado · +Nuevas)", "خيارات أكثر (مجموعات · مبكر · +جديدة)")
    _add(T, "ov_act_groups", "按组选词", "按組選詞", "Pick Group", "Gruppe wählen", "Choisir groupe", "Выбрать группу", "グループ選択", "그룹 선택", "Elegir grupo", "اختيار مجموعة")
    _add(T, "ov_act_ahead", "提前复习本词库", "提前複習本詞庫", "Review Deck Ahead", "Stapel vorziehen", "Réviser ce paquet", "Повторить заранее", "このデッキを前倒し", "이 덱 선행 복습", "Repasar mazo antes", "مراجعة مبكرة")
    _add(T, "ov_act_plus10", "本词库 +10 新词", "本詞庫 +10 新詞", "+10 New in Deck", "+10 Neu im Stapel", "+10 Nouveaux ici", "+10 Новых здесь", "このデッキ +10 語", "이 덱 +10 새 단어", "+10 nuevas aquí", "+10 جديدة هنا")
    _add(T, "ov_act_rand20", "随机练 20 词", "隨機練 20 詞", "Random 20", "Zufällige 20", "20 aléatoires", "Случайные 20", "ランダム20語", "무작위 20단어", "20 al azar", "20 عشوائية")
    _add(T, "fin_prog_lbl", "词库总进度：", "詞庫總進度：", "Deck Progress: ", "Stapel-Fortschritt: ", "Progression : ", "Прогресс колоды: ", "デッキ進捗：", "단어장 진도: ", "Progreso del mazo: ", "تقدم المجموعة: ")
    _add(T, "fin_prog_val", "已学 <b>{s}</b> / {t} 词（{p}%）", "已學 <b>{s}</b> / {t} 詞（{p}%）", "Studied <b>{s}</b> / {t} ({p}%)", "Gelernt <b>{s}</b> / {t} ({p}%)", "Étudiés <b>{s}</b> / {t} ({p}%)", "Изучено <b>{s}</b> / {t} ({p}%)", "学習済 <b>{s}</b> / {t} 語（{p}%）", "학습 <b>{s}</b> / {t} ({p}%)", "Estudiadas <b>{s}</b> / {t} ({p}%)", "مدروس <b>{s}</b> / {t} ({p}%)")
    _add(T, "fin_unlearned", "未学 <b>{u}</b> 词", "未學 <b>{u}</b> 詞", "<b>{u}</b> unseen", "<b>{u}</b> neu", "<b>{u}</b> restantes", "Новых: <b>{u}</b>", "未学習 <b>{u}</b> 語", "미학습 <b>{u}</b>", "<b>{u}</b> sin ver", "متبقي <b>{u}</b>")
    _add(T, "fin_today_cnt", "今日累计 <b>{r}</b> 次", "今日累計 <b>{r}</b> 次", "<b>{r}</b> reviews today", "Heute <b>{r}</b> Wdh.", "<b>{r}</b> rép. aujourd'hui", "Сегодня <b>{r}</b> отв.", "本日 <b>{r}</b> 回", "오늘 <b>{r}</b>회", "<b>{r}</b> repasos hoy", "<b>{r}</b> مراجعة اليوم")
    _add(T, "fin_streak", "连续学习 <b>{d}</b> 天", "連續學習 <b>{d}</b> 天", "<b>{d}</b>-day streak", "<b>{d}</b>T Serie", "Série de <b>{d}</b>j", "Серия <b>{d}</b> дн.", "連続 <b>{d}</b> 日", "연속 <b>{d}</b>일", "Racha de <b>{d}</b> d.", "سلسلة <b>{d}</b> يوم")
    _add(T, "fin_plus10", "再背 10 个新词", "再背 10 個新詞", "+10 More New Words", "+10 Neue Wörter", "+10 Nouveaux mots", "+10 Новых слов", "さらに 10 語学ぶ", "새 단어 10개 더", "+10 palabras nuevas", "+10 كلمات جديدة")
    _add(T, "fin_plus20", "再背 20 个新词", "再背 20 個新詞", "+20 More New Words", "+20 Neue Wörter", "+20 Nouveaux mots", "+20 Новых слов", "さらに 20 語学ぶ", "새 단어 20개 더", "+20 palabras nuevas", "+20 كلمة جديدة")
    _add(T, "fin_ahead", "提前复习 ({n})", "提前複習 ({n})", "Review Ahead ({n})", "Vorziehen ({n})", "Anticipée ({n})", "Заранее ({n})", "前倒し復習 ({n})", "선행 복습 ({n})", "Repasar antes ({n})", "مراجعة مبكرة ({n})")
    _add(T, "fin_badge", "今日任务已全部完成", "今日任務已全部完成", "Today's Tasks Complete", "Tagesaufgaben erledigt", "Tâches du jour terminées", "Задачи на сегодня выполнены", "本日の予定はすべて完了", "오늘의 학습 완료", "Tareas de hoy completadas", "اكتملت مهام اليوم")
    _add(T, "fin_sub", "今日已学 {r} 次 · 连续打卡 {d} 天", "今日已學 {r} 次 · 連續打卡 {d} 天", "{r} reviews today · {d}-day streak", "Heute {r} Wdh. · {d} Tage Serie", "{r} révisions aujourd'hui · série de {d} j", "Сегодня {r} отв. · серия {d} дн.", "本日 {r} 回 · 連続 {d} 日", "오늘 {r}회 학습 · 연속 {d}일", "{r} repasos hoy · racha de {d} d.", "{r} مراجعة اليوم · سلسلة {d} يوم")
    _add(T, "fin_home", "返回首页", "返回首頁", "Back to Home", "Zur Startseite", "Retour à l'accueil", "На главную", "ホームへ戻る", "홈으로", "Volver al inicio", "العودة للرئيسية")
    _add(T, "fin_more", "更多选项", "更多選項", "More Options", "Weitere Optionen", "Plus d'options", "Ещё опции", "詳細オプション", "더 보기", "Más opciones", "خيارات إضافية")
    _add(T, "fin_rand20_deck", "随机自由练本词库 20 词", "隨機自由練本詞庫 20 詞", "Random 20 from This Deck", "20 Zufällige aus diesem Stapel", "20 aléatoires de ce paquet", "20 случайных из этой колоды", "このデッキからランダム20語", "이 덱에서 무작위 20단어", "20 al azar de este mazo", "20 عشوائية من هذه المجموعة")
    _add(T, "fin_plan", "学习计划", "學習計畫", "Study Plan", "Lernplan", "Plan d'étude", "План обучения", "学習プラン", "학습 계획", "Plan de estudio", "خطة الدراسة")
    _add(T, "fin_custom", "原生自定义学习", "原生自訂學習", "Custom Study", "Benutzerdef. Lernen", "Étude personnalisée", "Своё обучение", "カスタム学習", "사용자 지정 학습", "Estudio personalizado", "دراسة مخصصة")
    _add(T, "home_bar_title", "训练", "訓練", "Mode", "Modus", "Mode", "Режим", "モード", "모드", "Modo", "الوضع")
    _add(T, "home_bar_err_tip", "当前有 {n} 个拼写易错词，点击回炉特训", "目前有 {n} 個拼寫易錯詞，點擊回爐特訓", "{n} words in Mistake Book — click to drill", "{n} Fehler im Fehlerbuch – zum Üben klicken", "{n} erreurs — cliquez pour réviser", "{n} ошибок — нажмите для тренировки", "苦手単語 {n} 語（クリックで特訓）", "오답 {n}단어 — 클릭하여 특훈", "{n} errores — clic para repasar", "{n} أخطاء — انقر للتدريب")
    _add(T, "home_bar_err_idle_tip", "错词回炉特训 / 查看错词本", "錯詞回爐特訓 / 檢視錯詞本", "Mistake drill / Open Mistake Book", "Fehler-Drill / Fehlerbuch", "Réviser / Ouvrir carnet d'erreurs", "Разбор ошибок / Книга ошибок", "苦手単語特訓 / リストを開く", "오답 특훈 / 오답노트 보기", "Repasar / abrir cuaderno de errores", "تدريب / فتح دفتر الأخطاء")
    _add(T, "home_ahead_tip", "提前复习未来 {d} 天内到期词条（计入正式进度，按 {w}% 低权重折算）", "提前複習未來 {d} 天內到期詞條（計入正式進度，按 {w}% 低權重折算）", "Review cards due in {d} days (counts toward FSRS at {w}% weight)", "Karten der nächsten {d} Tage vorziehen ({w}% FSRS-Gewicht)", "Réviser les cartes sous {d}j (poids FSRS {w} %)", "Повторить карточки на {d} дн. вперёд (вес FSRS {w}%)", "今後 {d} 日以内のカードを前倒し（FSRS 重み {w}%）", "향후 {d}일 내 카드 선행 복습 (FSRS 가중치 {w}%)", "Adelantar tarjetas de {d} días (peso FSRS {w}%)", "مراجعة بطاقات {d} أيام قادمة (وزن {w}%)")
    _add(T, "home_retrain_today", "🔁 重练今日已学", "🔁 重練今日已學", "🔁 Replay Today", "🔁 Heute wiederholen", "🔁 Revoir aujourd'hui", "🔁 Повторить сегодня", "🔁 今日分を再練習", "🔁 오늘 단어 복습", "🔁 Repasar hoy", "🔁 إعادة اليوم")
    _add(T, "home_cleanup_btn", "收起临时练习", "收合臨時練習", "Close Temp Session", "Temp. Übung schließen", "Fermer session temp.", "Закрыть временную", "臨時練習を閉じる", "임시 연습 닫기", "Cerrar sesión temp.", "إغلاق المؤقت")

    # ---- Browser Word Detail Dialog ----
    _add(T, "br_det_fallback_word", "词卡详情", "詞卡詳情", "Card Detail", "Kartendetails", "Détail carte", "О карточке", "カード詳細", "카드 상세", "Detalle de tarjeta", "تفاصيل البطاقة")
    _add(T, "br_det_unstudied", "未学习", "未學習", "Unstudied", "Ungelernt", "Non étudié", "Не изучено", "未学習", "미학습", "Sin estudiar", "غير مدروس")
    _add(T, "br_det_comp", "综合 {v}%", "綜合 {v}%", "Overall {v}%", "Gesamt {v}%", "Global {v} %", "Общий {v}%", "総合 {v}%", "종합 {v}%", "Global {v}%", "العام {v}%")
    _add(T, "br_us", "美 ", "美 ", "US ", "US ", "US ", "US ", "米 ", "미국 ", "US ", "أمر ")
    _add(T, "br_uk", "英 ", "英 ", "UK ", "UK ", "UK ", "UK ", "英 ", "영국 ", "UK ", "بر ")
    _add(T, "br_det_speak", "🔊 发音", "🔊 發音", "🔊 Pronounce", "🔊 Vorlesen", "🔊 Prononcer", "🔊 Озвучить", "🔊 発音", "🔊 발음 듣기", "🔊 Pronunciar", "🔊 نطق")
    _add(T, "br_det_revs", "复习 {n} 次", "複習 {n} 次", "{n} reviews", "{n} Wdh.", "{n} révisions", "{n} повторов", "復習 {n} 回", "복습 {n}회", "{n} repasos", "{n} مراجعات")
    _add(T, "br_det_obs", "观测 读{r} / 拼{s} / 听{l}", "觀測 讀{r} / 拼{s} / 聽{l}", "Obs. R{r} / S{s} / L{l}", "Beob. L{r} / S{s} / H{l}", "Obs. L{r} / O{s} / É{l}", "Набл. Ч{r} / П{s} / А{l}", "観測 読{r} / 綴{s} / 聴{l}", "관측 읽{r} / 철{s} / 듣{l}", "Obs. L{r} / O{s} / E{l}", "ملاحظة ق{r} / ت{s} / س{l}")
    _add(T, "br_det_fsrs_line", "FSRS 稳定性 {stab} 天 · 难度 {diff} · 间隔 {ivl} 天 · {extra}", "FSRS 穩定性 {stab} 天 · 難度 {diff} · 間隔 {ivl} 天 · {extra}", "FSRS Stability {stab}d · Difficulty {diff} · Interval {ivl}d · {extra}", "FSRS Stabilität {stab}T · Schwierigkeit {diff} · Intervall {ivl}T · {extra}", "FSRS Stabilité {stab}j · Difficulté {diff} · Intervalle {ivl}j · {extra}", "FSRS Стабильность {stab} д. · Сложность {diff} · Интервал {ivl} д. · {extra}", "FSRS 安定性 {stab} 日 · 難易度 {diff} · 間隔 {ivl} 日 · {extra}", "FSRS 안정성 {stab}일 · 난이도 {diff} · 간격 {ivl}일 · {extra}", "FSRS Estabilidad {stab} d. · Dificultad {diff} · Intervalo {ivl} d. · {extra}", "ثبات FSRS {stab}ي · الصعوبة {diff} · الفاصل {ivl}ي · {extra}")
    _add(T, "br_det_new_hint", "尚未学习，开始背诵或自测后会自动计算三维熟练度", "尚未學習，開始背誦或自測後會自動計算三維熟練度", "Not studied yet — 3D mastery calculates automatically once you study or test it.", "Noch nicht gelernt – 3D-Profil wird nach dem ersten Üben berechnet.", "Pas encore étudié — la maîtrise 3D sera calculée après la première session.", "Ещё не изучалось — 3D-мастерство появится после первого повторения.", "未学習です。学習やテストを行うと3次元習熟度が自動算出されます。", "아직 미학습 단어입니다. 학습 또는 테스트 후 3차원 숙련도가 자동 계산됩니다.", "Aún sin estudiar — el dominio 3D se calculará al estudiarla o evaluarla.", "لم تُدرس بعد — سيُحسب الإتقان الثلاثي تلقائيًا بعد الدراسة.")
    _add(T, "br_det_streak", "（连错 {n} 次）", "（連錯 {n} 次）", " ({n} misses in a row)", " ({n}× in Folge falsch)", " ({n} erreurs de suite)", " ({n} ошибок подряд)", "（{n} 連続ミス）", " (연속 오답 {n}회)", " ({n} fallos seguidos)", " ({n} أخطاء متتالية)")
    _add(T, "br_det_weak_line", "薄弱维度：{dims}{streak} · 建议针对性巩固", "薄弱維度：{dims}{streak} · 建議針對性鞏固", "Weak area: {dims}{streak} · Focus practice recommended", "Schwäche: {dims}{streak} · Gezieltes Üben empfohlen", "Point faible : {dims}{streak} · Renforcement conseillé", "Слабое место: {dims}{streak} · Рекомендуется закрепление", "弱点スキル：{dims}{streak} · 重点補強がおすすめ", "취약 영역: {dims}{streak} · 집중 보강 추천", "Área débil: {dims}{streak} · Se recomienda refuerzo", "نقطة ضعف: {dims}{streak} · يُنصح بالتركيز عليها")
    _add(T, "br_det_orig", "原句：{text}", "原句：{text}", "Sentence: {text}", "Satz: {text}", "Phrase : {text}", "Фраза: {text}", "原文：{text}", "원문: {text}", "Frase: {text}", "الجملة: {text}")
    _add(T, "br_det_note", "解析：{text}", "解析：{text}", "Notes: {text}", "Hinweis: {text}", "Notes : {text}", "Пояснение: {text}", "解説：{text}", "해설: {text}", "Notas: {text}", "ملاحظة: {text}")
    _add(T, "br_det_ex", "例句：{text}", "例句：{text}", "Example: {text}", "Beispiel: {text}", "Exemple : {text}", "Пример: {text}", "例文：{text}", "예문: {text}", "Ejemplo: {text}", "مثال: {text}")
    _add(T, "br_det_no_extra", "暂无补充释义", "暫無補充釋義", "No extra notes or examples", "Keine weiteren Hinweise", "Aucune note supplémentaire", "Нет дополнительных примеров", "補足情報はありません", "추가 해설이 없습니다", "Sin notas adicionales", "لا توجد ملاحظات إضافية")
    _add(T, "br_det_add_err", "加入错词本", "加入錯詞本", "Add to Mistakes", "Ins Fehlerbuch", "Ajouter aux erreurs", "В книгу ошибок", "苦手リストへ追加", "오답노트에 추가", "Añadir a errores", "إضافة للأخطاء")
    _add(T, "br_det_rem_err", "移出错词本", "移出錯詞本", "Remove from Mistakes", "Aus Fehlerbuch entfernen", "Retirer des erreurs", "Убрать из ошибок", "苦手リストから解除", "오답노트에서 제거", "Quitar de errores", "إزالة من الأخطاء")
    _add(T, "br_det_toast_rem", "已移出错词本", "已移出錯詞本", "Removed from Mistake Book", "Aus dem Fehlerbuch entfernt", "Retiré du carnet d'erreurs", "Убрано из книги ошибок", "苦手リストから解除しました", "오답노트에서 제거되었습니다", "Quitado del cuaderno de errores", "أزيلت من دفتر الأخطاء")
    _add(T, "br_det_toast_add", "已加入错词本「{tag}」", "已加入錯詞本「{tag}」", 'Added to Mistake Book ("{tag}")', 'Zum Fehlerbuch hinzugefügt („{tag}“)', "Ajouté au carnet d'erreurs (« {tag} »)", 'Добавлено в ошибки («{tag}»)', "苦手リスト「{tag}」に追加しました", "오답노트('{tag}')에 추가되었습니다", 'Añadido a errores («{tag}»)', 'أضيفت إلى دفتر الأخطاء («{tag}»)')
    _add(T, "br_det_open_ed", "打开编辑框", "開啟編輯框", "Toggle Editor", "Editor öffnen", "Ouvrir l'éditeur", "Открыть редактор", "編集欄を開く", "편집기 열기", "Abrir editor", "فتح المحرر")
    _add(T, "br_select_first", "请先在列表中点击选中一个单词", "請先在列表中點擊選中一個單詞", "Please select a word in the list first", "Bitte zuerst ein Wort in der Liste auswählen", "Sélectionnez d'abord un mot dans la liste", "Сначала выберите слово в списке", "先に一覧から単語を選択してください", "먼저 목록에서 단어를 선택하세요", "Selecciona primero una palabra de la lista", "يرجى تحديد كلمة من القائمة أولاً")
    _add(T, "br_group_opt", "第 {idx:02d} 组 ({s}~{e})", "第 {idx:02d} 組 ({s}~{e})", "Group {idx:02d} ({s}–{e})", "Gruppe {idx:02d} ({s}–{e})", "Groupe {idx:02d} ({s}–{e})", "Группа {idx:02d} ({s}–{e})", "第 {idx:02d} 群 ({s}〜{e})", "{idx:02d}그룹 ({s}~{e})", "Grupo {idx:02d} ({s}–{e})", "مجموعة {idx:02d} ({s}–{e})")

    # ---- Free Practice Dialog ----
    _add(T, "fp_w30", "30%（温和）", "30%（溫和）", "30% (Gentle)", "30 % (Sanft)", "30 % (Doux)", "30 % (мягко)", "30%（やさしめ）", "30%(완만)", "30 % (Suave)", "30% (لطيف)")
    _add(T, "fp_w50", "50%（推荐）", "50%（推薦）", "50% (Recommended)", "50 % (empfohlen)", "50 % (recommandé)", "50 % (рекомендуется)", "50%（推奨）", "50%(권장)", "50 % (recomendado)", "50% (موصى به)")
    _add(T, "fp_w70", "70%（正常）", "70%（正常）", "70% (Normal)", "70 % (Normal)", "70 % (Normal)", "70% (норма)", "70%（正常）", "70%(정상)", "70 % (Normal)", "70% (عادي)")
    _add(T, "fp_w100", "100%（原生FSRS）", "100%（原生FSRS）", "100% (native FSRS)", "100 % (natives FSRS)", "100 % (FSRS natif)", "100 % (нативный FSRS)", "100%（ネイティブFSRS）", "100%(네이티브 FSRS)", "100 % (FSRS nativo)", "100% (FSRS أصلي)")
    _add(T, "fp_deck_lbl", "选择词库：", "選擇詞庫：", "Deck:", "Stapel:", "Paquet :", "Колода:", "デッキ：", "단어장:", "Mazo:", "المجموعة:")
    _add(T, "fp_deck_cnt", "{name} ({n}张)", "{name} ({n}張)", "{name} ({n})", "{name} ({n})", "{name} ({n})", "{name} ({n})", "{name} ({n}枚)", "{name} ({n}장)", "{name} ({n})", "{name} ({n})")
    _add(T, "fp_mode_lbl", "练习模式：", "練習模式：", "Mode:", "Modus:", "Mode :", "Режим:", "モード：", "학습 모드:", "Modo:", "الوضع:")
    _add(T, "fp_tab_groups", "📚 按组自选（20词/组）", "📚 按組自選（20詞/組）", "📚 20-Word Groups", "📚 20er-Gruppen", "📚 Groupes (20 mots)", "📚 Группы (по 20)", "📚 グループ選択 (20語)", "📚 그룹별 선택 (20단어)", "📚 Grupos (20 pal.)", "📚 مجموعات (20 كلمة)")
    _add(T, "fp_tab_random", "🎲 随机自由练", "🎲 隨機自由練", "🎲 Random Practice", "🎲 Zufälliges Üben", "🎲 Pratique aléatoire", "🎲 Случайная практика", "🎲 ランダム練習", "🎲 무작위 자유 학습", "🎲 Práctica al azar", "🎲 تدريب عشوائي")
    _add(T, "fp_tab_ahead", "⏩ 提前复习（低权重）", "⏩ 提前複習（低權重）", "⏩ Review Ahead", "⏩ Vorgezogen üben", "⏩ Révision anticipée", "⏩ Повтор заранее", "⏩ 前倒し復習", "⏩ 선행 복습 (가중치)", "⏩ Repaso anticipado", "⏩ مراجعة مبكرة")
    _add(T, "fp_empty_start", "还没有可练习的词条。请先导入词库或添加单词。", "還沒有可練習的詞條。請先匯入詞庫或新增單字。", "Import a deck or add a word to start practicing.", "Importiere einen Stapel oder füge ein Wort hinzu, um zu üben.", "Importez un paquet ou ajoutez un mot pour commencer.", "Импортируйте колоду или добавьте слово для тренировки.", "練習するには単語帳を読み込むか、単語を追加してください。", "연습하려면 단어장을 가져오거나 단어를 추가하세요.", "Importa un mazo o añade una palabra para practicar.", "استورد مجموعة أو أضف كلمة لبدء التدريب.")
    _add(T, "fp_grp_hint", "双击任意一组，或选中后点击下方按钮开始练习（每组 20 词，默认不改 FSRS 排期）：", "雙擊任意一組，或選中後點擊下方按鈕開始練習（每組 20 詞，預設不改 FSRS 排期）：", "Double-click any group or select and press Start (20 words/group; FSRS unchanged by default):", "Gruppe doppelklicken oder auswählen und starten (20 Wörter, FSRS standardmäßig unverändert):", "Double-cliquez sur un groupe ou cliquez sur Démarrer (20 mots, FSRS inchangé par défaut) :", "Дважды кликните группу или нажмите кнопку ниже (по 20 слов, без изменения FSRS):", "グループをダブルクリックまたは選択して開始（各20語・既定では FSRS 排期不変）：", "그룹을 더블 클릭하거나 선택 후 시작하세요 (20단어/그룹, 기본 FSRS 미변경):", "Haz doble clic en un grupo o pulsa Iniciar (20 palabras; FSRS sin cambios por defecto):", "انقر مرتين على مجموعة أو اختر واضغط بدء (20 كلمة، لا يغيّر FSRS افتراضيًا):")
    _add(T, "fp_chk_resched_grp", "计入正式 FSRS 排期（不勾选 = 纯自由练习/测试，不影响原有复习计划）", "計入正式 FSRS 排期（不勾選 = 純自由練習/測試，不影響原有複習計畫）", "Update FSRS schedule (unchecked = pure practice without affecting schedule)", "FSRS-Plan aktualisieren (ohne Haken = reines Üben)", "Mettre à jour FSRS (décoché = pratique libre sans impact)", "Обновлять расписание FSRS (без галочки — чистая практика)", "FSRS スケジュールに反映する（オフ = 予定に影響しない自由練習）", "정식 FSRS 일정에 반영 (해제 시 기존 일정에 영향 없음)", "Actualizar calendario FSRS (sin marcar = práctica libre)", "تحديث جدول FSRS (دون تحديد = تدريب حر فقط)")
    _add(T, "fp_btn_start_grp", "开始练选中这一组", "開始練選中這一組", "Start Selected Group", "Gewählte Gruppe starten", "Lancer ce groupe", "Начать группу", "選択グループを開始", "선택한 그룹 시작", "Iniciar grupo", "بدء المجموعة المحددة")
    _add(T, "fp_sc_all", "该词库全部单词", "該詞庫全部單詞", "All words in deck", "Alle Wörter im Stapel", "Tous les mots du paquet", "Все слова колоды", "このデッキの全単語", "해당 단어장 전체", "Todas las palabras", "كل كلمات المجموعة")
    _add(T, "fp_sc_today", "今天刚学过的词 (rated:1)", "今天剛學過的詞 (rated:1)", "Studied today (rated:1)", "Heute gelernt (rated:1)", "Étudiés aujourd'hui (rated:1)", "Изученные сегодня (rated:1)", "今日学んだ単語 (rated:1)", "오늘 학습한 단어 (rated:1)", "Estudiadas hoy (rated:1)", "مدروسة اليوم (rated:1)")
    _add(T, "fp_sc_studied", "所有已学过的词 (-is:new)", "所有已學過的詞 (-is:new)", "All studied words (-is:new)", "Alle gelernten Wörter (-is:new)", "Tous les mots étudiés (-is:new)", "Все изученные (-is:new)", "学習済み全て (-is:new)", "학습 완료 전체 (-is:new)", "Todas las estudiadas (-is:new)", "كل المدروسة (-is:new)")
    _add(T, "fp_sc_new", "还没学过的新词 (is:new)", "還沒學過的新詞 (is:new)", "Unseen new words (is:new)", "Ungelernte neue Wörter (is:new)", "Nouveaux mots (is:new)", "Новые слова (is:new)", "未学習の新規単語 (is:new)", "미학습 새 단어 (is:new)", "Palabras nuevas (is:new)", "كلمات جديدة (is:new)")
    _add(T, "smart_desc", "按学习计划、进度和薄弱项自动安排", "依學習計畫、進度和弱項自動安排", "Adapts to your plan, progress and weak skills", "Nach Lernplan, Fortschritt und Schwächen", "Selon votre programme, vos progrès et vos difficultés", "По плану, прогрессу и слабым местам", "計画・進捗・苦手分野に合わせて調整", "계획과 진도, 약점에 맞춰 조정", "Según tu plan, progreso y dificultades", "حسب خطتك وتقدّمك ونقاط ضعفك")
    _add(T, "smart_more", "开始巩固练习", "開始鞏固練習", "Start extra practice", "Zusätzlich üben", "Entraînement ciblé", "Закрепить изученное", "追加練習を開始", "보충 연습 시작", "Iniciar refuerzo", "بدء تدريب إضافي")
    _add(T, "recall_title", "智能练习依据", "智慧練習依據", "Smart practice data", "Grundlage der Übung", "Données de pratique", "Данные тренировки", "練習の判断材料", "맞춤 연습 근거", "Datos de práctica", "بيانات التدريب الذكي")
    _add(T, "recall_band", "字母数", "字母數", "Letters", "Buchstaben", "Lettres", "Буквы", "文字数", "글자 수", "Letras", "عدد الحروف")
    _add(T, "recall_recent", "近期拼写", "近期拼寫", "Recent spelling", "Rechtschreibung", "Orthographe", "Написание", "最近のつづり", "최근 철자", "Ortografía reciente", "الإملاء الأخير")
    _add(T, "recall_later", "隔日回忆", "隔日回憶", "Delayed recall", "Späterer Abruf", "Rappel différé", "Позднее припоминание", "翌日の想起", "다음 날 회상", "Recuerdo diferido", "التذكر المؤجل")
    _add(T, "recall_note", "拼对词数 / 样本词数。每栏按词长分别保留最近 64 个不同词。隔日统计间隔 20–48 小时后的首次拼写，每组满 8 词才用于调整新词首题。", "拼對詞數 / 樣本詞數。每欄按詞長分別保留最近 64 個不同詞。隔日統計間隔 20–48 小時後的首次拼寫，每組滿 8 詞才用於調整新詞首題。", "Correct / sampled words. Each cell keeps up to 64 distinct recent words. First attempts after 20–48 hours count toward delayed recall. At least 8 words per band are needed to adjust the first task.", "Richtig / erfasst. Jedes Feld enthält bis zu 64 verschiedene Wörter. Der erste Versuch nach 20–48 Stunden zählt für den späteren Abruf. Ab 8 Wörtern pro Gruppe kann er die erste Aufgabe beeinflussen.", "Réussis / observés. Chaque case retient les 64 derniers mots distincts au maximum. Le premier essai après 20 à 48 h compte pour le rappel différé. Il faut 8 mots par groupe pour adapter le premier exercice.", "Верно / всего. В ячейке до 64 разных слов. Для отсроченного припоминания берётся первая попытка через 20–48 часов. Для изменения первого задания нужно от 8 слов в группе.", "正解数 / 対象語数。各欄は直近の異なる最大64語です。20～48時間後の初回解答を翌日の想起として記録し、各区分で8語以上になると初回の練習に反映します。", "정답 / 표본 단어 수. 각 칸에는 최근 서로 다른 단어를 최대 64개 보관합니다. 20~48시간 후 첫 시도를 다음 날 회상으로 집계하며 그룹별 8단어부터 첫 문제 조정에 반영합니다.", "Aciertos / palabras. Cada celda conserva hasta 64 palabras distintas recientes. El primer intento tras 20–48 h cuenta para el recuerdo diferido. Se necesitan 8 palabras por grupo para ajustar el primer ejercicio.", "الصحيح / مجموع الكلمات. تضم كل خانة آخر 64 كلمة مختلفة كحد أقصى. يُحسب أول اختبار بعد 20–48 ساعة للتذكر المؤجل. يلزم 8 كلمات في المجموعة لتعديل التمرين الأول.")
    _add(T, "why_delayed_help", "同长度组的隔日回忆较难，增加提示", "同長度組的隔日回憶較難，增加提示", "More cues after difficult delayed recall for this word length", "Mehr Hilfen nach schwierigem Abruf bei dieser Wortlänge", "Plus d’indices après un rappel difficile pour cette longueur", "Больше подсказок после трудностей со словами такой длины", "同じ長さの語の翌日成績に応じてヒントを追加", "같은 길이 그룹의 다음 날 회상이 어려워 힌트 추가", "Más pistas por dificultades de recuerdo en este grupo", "تلميحات أكثر لصعوبة تذكر كلمات بهذا الطول")
    _add(T, "why_delayed_challenge", "同长度组的隔日回忆较好，提高首题难度", "同長度組的隔日回憶較好，提高首題難度", "A harder first task after strong delayed recall for this word length", "Schwerere erste Aufgabe nach gutem Abruf bei dieser Wortlänge", "Premier exercice plus difficile après un bon rappel pour cette longueur", "Первое задание сложнее благодаря хорошему припоминанию слов такой длины", "同じ長さの語の翌日成績が良いため難易度を上げました", "같은 길이 그룹의 다음 날 회상이 좋아 첫 문제 난이도 상향", "Primer ejercicio más difícil por buen recuerdo en este grupo", "تمرين أول أصعب بفضل تذكر كلمات بهذا الطول جيدًا")
    _add(T, "why_sparse", "同语言、同长度组的拼写样本还少，先跟打", "同語言、同長度組的拼寫樣本還少，先跟打", "Few spelling samples for this language and length, so start by copying", "Wenige Beispiele für Sprache und Länge, zuerst abschreiben", "Peu de données pour cette langue et cette longueur, commencer par copier", "Мало данных для этого языка и длины слова, начните с переписывания", "この言語と長さの記録が少ないため、まずは模写", "이 언어와 길이의 표본이 적어 따라 치기로 시작", "Pocas muestras en este idioma y longitud, empieza copiando", "عينات قليلة لهذه اللغة والطول، ابدأ بالنسخ")
    _add(T, "why_new", "按新词初次练习安排", "按新詞初次練習安排", "First practice with a new card", "Erste Übung mit einer neuen Karte", "Premier exercice avec une nouvelle carte", "Первое упражнение с новой карточкой", "新しいカードの初回練習", "새 카드 첫 연습", "Primera práctica con una tarjeta nueva", "أول تدريب على بطاقة جديدة")
    _add(T, "why_light", "本轮降低了练习强度", "本輪降低了練習強度", "Lighter practice this round", "Leichtere Übung in dieser Runde", "Exercice allégé pour cette série", "Облегчённое задание в этом раунде", "今回は負荷を抑えた練習", "이번 회차는 가볍게 연습", "Práctica más ligera en esta ronda", "تدريب أخف في هذه الجولة")
    _add(T, "why_listen", "上次听辨出错，重练听辨", "上次聽辨出錯，重練聽辨", "Practise listening after a listening error", "Hörverständnis nach einem Hörfehler üben", "Retravailler l’écoute après une erreur", "Повтор аудирования после ошибки", "聞き取りのミスをもう一度練習", "듣기 오류 후 다시 듣기 연습", "Repaso tras un error de comprensión auditiva", "تدريب على الاستماع بعد خطأ في السمع")
    _add(T, "why_confuse", "复习容易混淆的词", "複習容易混淆的詞", "Review easily confused words", "Leicht verwechselbare Wörter üben", "Revoir les mots souvent confondus", "Повтор похожих слов", "混同しやすい単語を復習", "헷갈리기 쉬운 단어 복습", "Repasar palabras que se confunden", "مراجعة الكلمات المتشابهة")
    _add(T, "why_spell", "针对上次拼写错误再练一次", "針對上次拼寫錯誤再練一次", "Practise again after a spelling error", "Nach einem Schreibfehler erneut üben", "Reprendre après une faute d’orthographe", "Повтор после ошибки в написании", "つづりのミスをもう一度練習", "철자 오류 후 다시 연습", "Repaso tras un error de ortografía", "تدريب إضافي بعد خطأ إملائي")
    _add(T, "why_recall", "预计回忆有难度，增加提示", "預計回憶有難度，增加提示", "Extra cues because recall may be difficult", "Mehr Hilfen bei voraussichtlich schwierigem Abruf", "Indices supplémentaires si le rappel semble difficile", "Дополнительные подсказки при сложном припоминании", "思い出しにくいと予測し、ヒントを追加", "기억하기 어려울 수 있어 힌트 추가", "Más pistas si parece difícil recordar", "تلميحات إضافية لاحتمال صعوبة التذكر")
    _add(T, "why_context", "用例句练习回忆", "用例句練習回憶", "Practise recall in a sentence", "Abruf im Satz üben", "Travailler le rappel en contexte", "Вспомнить слово в контексте", "例文で思い出す練習", "예문으로 떠올리기 연습", "Practicar en contexto", "تدريب على التذكر ضمن جملة")
    _add(T, "why_plan", "按当前学习计划和可用提示选择", "按目前學習計畫和可用提示選擇", "Based on your plan and available cues", "Nach Lernplan und verfügbaren Hilfen", "Selon le programme et les indices disponibles", "По плану и доступным подсказкам", "学習プランと使えるヒントに合わせて選択", "학습 계획과 사용 가능한 힌트에 따라 선택", "Según el plan y las pistas disponibles", "حسب الخطة والتلميحات المتاحة")
    _add(T, "why_mixed", "多项表现接近，轮换题型", "多項表現接近，輪換題型", "Varying tasks with similar scores", "Aufgabenwechsel bei ähnlichen Werten", "Alternance entre compétences de niveau proche", "Чередование заданий с близкими оценками", "成績が近い項目を交互に練習", "점수가 비슷한 항목을 번갈아 연습", "Alternancia entre puntuaciones similares", "تنويع التمارين عند تقارب الدرجات")
    _add(T, "why_support", "近期盲拼表现不稳，先给音节提示", "近期盲拼表現不穩，先給音節提示", "Syllable cues after recent dictation difficulties", "Silbenhilfe nach Schwierigkeiten beim Diktat", "Aide syllabique après des difficultés en dictée", "Подсказки по слогам после трудностей с диктантом", "最近の書き取り成績に応じて音節を表示", "최근 받아쓰기 결과에 따라 음절 힌트 제공", "Ayuda silábica tras dificultades de dictado", "تلميحات بالمقاطع بعد صعوبات في الإملاء")
    _add(T, "why_fallback", "练习信息不完整，使用基础题型", "練習資訊不完整，使用基礎題型", "Basic task because practice data is incomplete", "Grundübung bei unvollständigen Daten", "Exercice de base faute de données complètes", "Базовое задание при неполных данных", "情報が不足しているため基本練習", "정보가 부족해 기본 연습 사용", "Ejercicio básico por datos incompletos", "تمرين أساسي لعدم اكتمال البيانات")
    _add(T, "smart_title", "智能练习", "智慧練習", "Smart practice", "Adaptiv üben", "Pratique ciblée", "Умная тренировка", "おまかせ練習", "맞춤 연습", "Práctica guiada", "تدريب ذكي")
    _add(T, "group_spell", "拼写", "拼寫", "Spelling", "Schreiben", "Écriture", "Письмо", "スペル", "철자", "Escritura", "التهجئة")
    _add(T, "group_read", "听读", "聽讀", "Listen & read", "Hören & Lesen", "Écoute et lecture", "Слух и чтение", "聞く・読む", "듣기·읽기", "Oír y leer", "استماع وقراءة")
    _add(T, "smart_daily", "今日计划优先", "今日計畫優先", "Daily plan first", "Tagesplan zuerst", "Programme du jour", "Сначала план дня", "今日の予定を優先", "오늘 일정 우선", "Plan diario primero", "الخطة اليومية أولًا")
    _add(T, "smart_mix", "弱项混练 · {n} 词", "弱項混練 · {n} 詞", "Weakness mix · {n} words", "Schwächenmix · {n} Wörter", "Révision ciblée · {n} mots", "Слабые места · {n} слов", "苦手中心・{n}語", "취약 단어 중심 · {n}개", "Refuerzo · {n} palabras", "تدريب مختلط · {n} كلمة")
    _add(T, "smart_shuffle", "打乱练习 · {n} 词", "打亂練習 · {n} 詞", "Shuffle · {n} words", "Zufällig · {n} Wörter", "Aléatoire · {n} mots", "Вразброс · {n} слов", "ランダム・{n}語", "무작위 · {n}개", "Al azar · {n} palabras", "عشوائي · {n} كلمة")
    _add(T, "smart_groups", "连续 {n} 组 · 每组 20 词", "連續 {n} 組 · 每組 20 詞", "{n} groups of 20", "{n} Gruppen à 20", "{n} groupes de 20", "{n} группы по 20", "20語 × {n}組", "20개씩 {n}그룹", "{n} grupos de 20", "{n} مجموعات من 20")
    _add(T, "smart_extra", "加练不改复习日期", "加練不改複習日期", "Extra practice keeps review dates", "Zusatzübungen ohne Terminänderung", "Entraînement sans replanification", "Без переноса повторений", "復習日を変更しない追加練習", "복습일 유지", "Práctica sin reprogramar", "تدريب دون تغيير المواعيد")
    _add(T, "fp_smart", "智能练习（按词切换）", "智慧練習（依詞切換）", "Adaptive by word", "Adaptiv pro Wort", "Adapté à chaque mot", "По навыкам для слова", "単語ごとに自動選択", "단어별 맞춤 연습", "Adaptativo por palabra", "تدريب حسب الكلمة")
    _add(T, "fp_sc_weak", "薄弱词优先", "弱項優先", "Weak words first", "Schwächen zuerst", "Mots fragiles en priorité", "Сначала трудные слова", "苦手な単語を優先", "취약 단어 우선", "Primero las difíciles", "الكلمات الصعبة أولًا")
    _add(T, "fp_no_weak", "此范围内暂无可练的薄弱词", "此範圍內暫無可練的弱項", "No weak words available in this selection", "Keine Schwächen in dieser Auswahl", "Aucun mot à renforcer ici", "В этой выборке нет трудных слов", "この範囲には練習できる苦手な単語がありません", "이 범위에 연습할 취약 단어가 없습니다", "No hay palabras difíciles disponibles aquí", "لا توجد كلمات صعبة متاحة في هذا النطاق")
    _add(T, "fp_sc_mistakes", "拼写易错词", "拼寫易錯詞", "Mistake Book words", "Wörter aus Fehlerbuch", "Mots du carnet d'erreurs", "Слова из книги ошибок", "苦手単語リスト", "오답노트 단어", "Palabras con errores", "كلمات دفتر الأخطاء")
    _add(T, "fp_cnt_words", "{n} 词", "{n} 詞", "{n} words", "{n} Wörter", "{n} mots", "{n} слов", "{n} 語", "{n}단어", "{n} palabras", "{n} كلمة")
    _add(T, "fp_chk_any_deck", "不限词库（从全部分类里随机抽取）", "不限詞庫（從全部分類裡隨機抽取）", "All decks (draw across entire collection)", "Alle Stapel einbeziehen", "Tous les paquets", "Все колоды", "全デッキからランダム抽出", "전체 단어장에서 무작위 추출", "Todos los mazos", "كل المجموعات")
    _add(T, "fp_chk_resched", "计入正式 FSRS 排期（不勾选 = 纯自由练习）", "計入正式 FSRS 排期（不勾選 = 純自由練習）", "Update FSRS schedule (unchecked = pure practice)", "FSRS aktualisieren (sonst reines Üben)", "Mettre à jour FSRS (décoché = libre)", "Обновлять FSRS (без галочки — свободно)", "FSRS に反映（オフ = 純自由練習）", "정식 FSRS 일정 반영 (해제 시 자유 연습)", "Actualizar FSRS (sin marcar = libre)", "تحديث FSRS (دون تحديد = تدريب حر)")
    _add(T, "fp_lbl_scope", "抽题范围：", "抽題範圍：", "Scope:", "Bereich:", "Portée :", "Диапазон:", "出題範囲：", "추출 범위:", "Alcance:", "النطاق:")
    _add(T, "fp_lbl_count", "抽取数量：", "抽取數量：", "Count:", "Anzahl:", "Nombre :", "Количество:", "出題数：", "추출 개수:", "Cantidad:", "العدد:")
    _add(T, "fp_btn_rand", "🎲 立即随机开练", "🎲 立即隨機開練", "🎲 Start Random Practice", "🎲 Zufällige Übung starten", "🎲 Lancer pratique aléatoire", "🎲 Начать случайную", "🎲 ランダム練習開始", "🎲 무작위 학습 시작", "🎲 Iniciar al azar", "🎲 بدء التدريب العشوائي")
    _add(T, "fp_ahead_intro", "把未来几天即将到期的已学单词提前拉出来复习，记录进正式学习统计与 FSRS 历史，但按你设定的较低权重折算间隔增幅（忘记按 1 重来仍走标准 FSRS）。", "把未來幾天即將到期的已學單詞提前拉出來複習，記錄進正式學習統計與 FSRS 歷史，但按你設定的較低權重折算間隔增幅（忘記按 1 重來仍走標準 FSRS）。", "Pull upcoming due cards forward with reduced FSRS interval scaling (rating Again still resets normally).", "Zieht bald fällige Karten mit reduziertem FSRS-Gewicht vor (Nochmal setzt normal zurück).", "Avance les cartes bientôt dues avec un poids FSRS réduit (À revoir reste standard).", "Повторяет скорые карточки заранее со сниженным весом FSRS (оценка «Снова» работает штатно).", "今後数日の予定カードを低重み FSRS で前倒し復習できます（忘却時の 1 は標準通り動作）。", "향후 예정된 복습 카드를 낮은 FSRS 가중치로 미리 복습합니다 (1 다시는 표준 반영).", "Adelanta tarjetas próximas con peso FSRS reducido (Otra vez funciona normalmente).", "قدّم البطاقات المستحقة قريبًا بوزن FSRS مخفض (الإعادة 1 تعمل بشكل قياسي).")
    _add(T, "fp_days_1", "未来 1 天内到期", "未來 1 天內到期", "Due within 1 day", "Fällig in 1 Tag", "Sous 1 jour", "В ближайший 1 день", "1日以内に期限", "1일 내 복습 예정", "Vence en 1 día", "مستحقة خلال يوم")
    _add(T, "fp_days_3", "未来 3 天内到期（推荐）", "未來 3 天內到期（推薦）", "Due within 3 days (Rec.)", "Fällig in 3 Tagen (Empf.)", "Sous 3 jours (Rec.)", "В ближайшие 3 дня (Рек.)", "3日以内（推奨）", "3일 내 예정 (추천)", "En 3 días (Rec.)", "خلال 3 أيام (موصى به)")
    _add(T, "fp_days_7", "未来 7 天内到期", "未來 7 天內到期", "Due within 7 days", "Fällig in 7 Tagen", "Sous 7 jours", "В ближайшие 7 дней", "7日以内", "7일 내 예정", "En 7 días", "خلال 7 أيام")
    _add(T, "fp_days_14", "未来 14 天内到期", "未來 14 天內到期", "Due within 14 days", "Fällig in 14 Tagen", "Sous 14 jours", "В ближайшие 14 дней", "14日以内", "14일 내 예정", "En 14 días", "خلال 14 يومًا")
    _add(T, "fp_days_30", "未来 30 天内到期", "未來 30 天內到期", "Due within 30 days", "Fällig in 30 Tagen", "Sous 30 jours", "В ближайшие 30 дней", "30日以内", "30일 내 예정", "En 30 días", "خلال 30 يومًا")
    _add(T, "fp_max_cards", "最多 {n} 张", "最多 {n} 張", "Up to {n}", "Max. {n}", "Max {n}", "До {n}", "最大 {n} 枚", "최대 {n}장", "Hasta {n}", "حتى {n}")
    _add(T, "fp_chk_any_ahead", "不限词库（汇总所有词库未来几天的待复习词）", "不限詞庫（彙總所有詞庫未來幾天的待複習詞）", "All decks (combine upcoming reviews across decks)", "Alle Stapel (alle fälligen Karten bündeln)", "Tous les paquets (combiner les révisions)", "Все колоды (объединить повторы)", "全デッキ対象（今後の復習を合算）", "전체 단어장 통합", "Todos los mazos", "كل المجموعات")
    _add(T, "fp_lbl_range", "提前范围：", "提前範圍：", "Window:", "Zeitraum:", "Horizon :", "Период:", "対象期間：", "선행 범위:", "Ventana:", "النطاق:")
    _add(T, "fp_lbl_rev_cnt", "复习数量：", "複習數量：", "Limit:", "Limit:", "Limite :", "Лимит:", "枚数上限：", "복습 수량:", "Límite:", "الحد:")
    _add(T, "fp_lbl_weight", "调度权重：", "調度權重：", "Weight:", "Gewicht:", "Poids :", "Вес:", "重み係数：", "가중치:", "Peso:", "الوزن:")
    _add(T, "fp_btn_ahead", "⏩ 开始提前复习", "⏩ 開始提前複習", "⏩ Start Review Ahead", "⏩ Vorgezogen starten", "⏩ Lancer anticipée", "⏩ Начать заранее", "⏩ 前倒し復習を開始", "⏩ 선행 복습 시작", "⏩ Iniciar anticipado", "⏩ بدء المراجعة المبكرة")
    _add(T, "fp_btn_cleanup", "🧹 收起临时练习词库", "🧹 收合臨時練習詞庫", "🧹 Close Temporary Practice", "🧹 Temporäre Übung schließen", "🧹 Fermer session temporaire", "🧹 Закрыть временную практику", "🧹 臨時練習を閉じる", "🧹 임시 연습 덱 정리", "🧹 Cerrar práctica temporal", "🧹 إغلاق التدريب المؤقت")
    _add(T, "fp_grp_item", "第 {idx:02d} 组 ({s}~{e})   [已学 {st}/{tot}]   {prev}", "第 {idx:02d} 組 ({s}~{e})   [已學 {st}/{tot}]   {prev}", "Group {idx:02d} ({s}–{e})   [{st}/{tot} studied]   {prev}", "Gruppe {idx:02d} ({s}–{e})   [{st}/{tot} gelernt]   {prev}", "Groupe {idx:02d} ({s}–{e})   [{st}/{tot} étudiés]   {prev}", "Группа {idx:02d} ({s}–{e})   [{st}/{tot} изуч.]   {prev}", "第 {idx:02d} 群 ({s}〜{e})   [学習済 {st}/{tot}]   {prev}", "{idx:02d}그룹 ({s}~{e})   [학습 {st}/{tot}]   {prev}", "Grupo {idx:02d} ({s}–{e})   [{st}/{tot} est.]   {prev}", "مجموعة {idx:02d} ({s}–{e})   [{st}/{tot}]   {prev}")
    _add(T, "fp_err_pick_grp", "请先选择一组单词", "請先選擇一組單詞", "Please select a group first", "Bitte zuerst eine Gruppe wählen", "Veuillez choisir un groupe", "Сначала выберите группу", "先にグループを選択してください", "먼저 그룹을 선택하세요", "Selecciona un grupo primero", "يرجى اختيار مجموعة أولاً")
    _add(T, "fp_err_empty_filter", "当前筛选条件下没有符合的词条，换个范围试试", "目前篩選條件下沒有符合的詞條，換個範圍試試", "No cards match this filter — try a different scope", "Keine passenden Karten – anderen Bereich wählen", "Aucune carte pour ce filtre — essayez une autre portée", "Нет подходящих карточек — смените диапазон", "条件に合うカードがありません。範囲を変更してください", "조건에 맞는 카드가 없습니다. 다른 범위를 시도해 보세요", "Ninguna tarjeta coincide — prueba otro alcance", "لا توجد بطاقات مطابقة — جرّب نطاقًا آخر")
    _add(T, "fp_err_no_ahead", "未来 {d} 天暂无已学到期词条，试试扩大天数或按组选练", "未來 {d} 天暫無已學到期詞條，試試擴大天數或按組選練", "No studied cards due in {d} days — try a wider window or Groups", "Keine Karten in {d} Tagen fällig – Zeitraum erweitern", "Aucune carte sous {d} jours — élargissez la période", "Нет карточек на {d} дн. — увеличьте период", "今後 {d} 日間に予定カードなし。日数を広げてください", "향후 {d}일간 복습 카드 없음 — 기간을 늘려보세요", "Sin tarjetas en {d} días — amplía el rango o usa Grupos", "لا بطاقات خلال {d} يومًا — وسّع النطاق أو اختر مجموعة")

    # ---- Quick Add Dialog ----
    _add(T, "qa_intro", "选择语种并输入单词后点「🔍 自动查词」，自动补全释义与原声发音（支持全球 9 大语种）：", "選擇語種並輸入單詞後點「🔍 自動查詞」，自動補全釋義與原聲發音（支援全球 9 大語種）：", "Pick a language, type a word, and click Auto Lookup to fetch definitions & audio (9 global languages):", "Sprache wählen, Wort eingeben & Nachschlagen für Definition und Audio (9 Sprachen):", "Choisissez la langue, saisissez un mot puis cliquez sur Rechercher (9 langues) :", "Выберите язык, введите слово и нажмите «Автопоиск» для значения и озвучки (9 языков):", "言語を選び単語を入力後「🔍 自動検索」で意味と音声を自動補完（9言語対応）：", "언어를 선택하고 단어를 입력한 뒤 '자동 검색'을 누르면 뜻과 발음을 채워줍니다 (9개 언어):", "Elige idioma, escribe la palabra y pulsa Buscar para completar significado y audio (9 idiomas):", "اختر اللغة واكتب الكلمة ثم اضغط بحث تلقائي لجلب المعنى والنطق (9 لغات):")
    _add(T, "qa_lbl_lang", "学习语种", "學習語種", "Language", "Sprache", "Langue", "Язык", "学習言語", "학습 언어", "Idioma", "اللغة")
    _add(T, "qa_lbl_word", "外语单词 *", "外語單詞 *", "Word *", "Wort *", "Mot *", "Слово *", "単語 *", "단어 *", "Palabra *", "الكلمة *")
    _add(T, "qa_lbl_mean", "释义 *", "釋義 *", "Meaning *", "Bedeutung *", "Sens *", "Значение *", "意味 *", "뜻 *", "Significado *", "المعنى *")
    _add(T, "qa_lbl_phon", "音标备注", "音標備註", "Phonetics", "Lautschrift", "Phonétique", "Транскрипция", "発音記号", "발음 기호", "Fonética", "النطق الصوتي")
    _add(T, "qa_lbl_en_def", "外文释义", "外文釋義", "Definition", "Definition", "Définition", "Определение", "原語定義", "원어 정의", "Definición", "التعريف")
    _add(T, "qa_lbl_ex", "外文例句", "外文例句", "Example", "Beispielsatz", "Exemple", "Пример", "例文", "예문", "Ejemplo", "مثال")
    _add(T, "qa_lbl_ex_tr", "例句翻译", "例句翻譯", "Translation", "Übersetzung", "Traduction", "Перевод", "例文訳", "예문 해석", "Traducción", "ترجمة المثال")
    _add(T, "qa_ph_word", "例如：overwhelmed / corazón / bonjour / Danke / привет", "例如：overwhelmed / corazón / bonjour / Danke / привет", "e.g. overwhelmed / corazón / bonjour / Danke / привет", "z. B. overwhelmed / corazón / bonjour / Danke / привет", "ex. overwhelmed / corazón / bonjour / Danke / привет", "напр. overwhelmed / corazón / bonjour / Danke / привет", "例：overwhelmed / corazón / bonjour / Danke / привет", "예: overwhelmed / corazón / bonjour / Danke / привет", "ej. overwhelmed / corazón / bonjour / Danke / привет", "مثال: overwhelmed / corazón / bonjour / Danke / привет")
    _add(T, "qa_ph_mean", "填写释义（多个义项可用分号隔开）", "填寫釋義（多個義項可用分號隔開）", "Enter definition (separate multiple senses with ;)", "Bedeutung eingeben (mehrere mit ; trennen)", "Saisissez le sens (séparez par ;)", "Введите значение (несколько через ;)", "意味を入力（複数は ; で区切り）", "뜻 입력 (여러 뜻은 ;로 구분)", "Introduce significado (separa con ;)", "أدخل المعنى (افصل المعاني بـ ;)")
    _add(T, "qa_ph_phon", "可选 / 自动填充音标", "可選 / 自動填充音標", "Optional / auto-filled", "Optional / automatisch", "Optionnel / auto", "Необязательно / авто", "任意・自動補完", "선택 / 자동 입력", "Opcional / automático", "اختياري / تلقائي")
    _add(T, "qa_ph_en_def", "可选，外语补充释义", "可選，外語補充釋義", "Optional target-language definition", "Optional, Erklärung in Zielsprache", "Optionnel, définition", "Необязательно, определение", "任意・原語での補足定義", "선택, 원어 보조 설명", "Opcional, definición", "اختياري، تعريف إضافي")
    _add(T, "qa_ph_ex", "可选，例句原文", "可選，例句原文", "Optional example sentence", "Optionaler Beispielsatz", "Phrase d'exemple (optionnel)", "Пример предложения (необяз.)", "任意・例文", "선택, 예문 원문", "Oración de ejemplo (opcional)", "جملة مثال (اختياري)")
    _add(T, "qa_ph_ex_tr", "可选，例句翻译", "可選，例句翻譯", "Optional example translation", "Optionale Übersetzung", "Traduction de l'exemple (opt.)", "Перевод примера (необяз.)", "任意・例文訳", "선택, 예문 번역", "Traducción del ejemplo (opc.)", "ترجمة المثال (اختياري)")
    _add(T, "qa_err_req", "请填写外语单词和释义。", "請填寫外語單詞和釋義。", "Please enter both the word and its meaning.", "Bitte Wort und Bedeutung eingeben.", "Veuillez saisir le mot et son sens.", "Введите слово и его значение.", "単語と意味を入力してください。", "단어와 뜻을 모두 입력하세요.", "Introduce la palabra y su significado.", "يرجى إدخال الكلمة والمعنى.")
    _add(T, "qa_err_model", "未找到可用的外语词卡模板（需包含 Word 或 Front 字段）。", "未找到可用的外語詞卡範本（需包含 Word 或 Front 欄位）。", "No compatible note type found (requires Word or Front field).", "Kein kompatibler Notiztyp gefunden (Word oder Front benötigt).", "Aucun type de note compatible trouvé (champ Word ou Front requis).", "Подходящий тип записи не найден (нужно поле Word или Front).", "対応するノートタイプが見つかりません（Word または Front が必要）。", "사용 가능한 노트 유형이 없습니다 (Word 또는 Front 필드 필요).", "No se halló tipo de nota compatible (requiere Word o Front).", "لم يُعثر على نوع ملاحظة متوافق.")
    _add(T, "qa_err_no_col", "当前未打开词库集合。", "目前未開啟詞庫集合。", "No collection is currently open.", "Keine Sammlung geöffnet.", "Aucune collection ouverte.", "Коллекция не открыта.", "コレクションが開かれていません。", "열린 컬렉션이 없습니다.", "No hay colección abierta.", "لا توجد مجموعة مفتوحة.")
    _add(T, "qa_err_empty_lookup", "请先输入要查询的单词。", "請先輸入要查詢的單詞。", "Please type a word to look up first.", "Bitte zuerst ein Wort eingeben.", "Saisissez d'abord un mot à rechercher.", "Сначала введите слово для поиска.", "先に検索する単語を入力してください。", "먼저 검색할 단어를 입력하세요.", "Escribe primero una palabra para buscar.", "أدخل كلمة للبحث أولاً.")
    _add(T, "qa_looking_up", "查询中…", "查詢中…", "Searching…", "Suche…", "Recherche…", "Поиск…", "検索中…", "검색 중…", "Buscando…", "جارٍ البحث…")
    _add(T, "qa_looking_msg", "正在联网查询释义…", "正在聯網查詢釋義…", "Looking up online dictionary…", "Schlage im Online-Wörterbuch nach…", "Recherche dans le dictionnaire en ligne…", "Поиск в онлайн-словаре…", "オンライン辞書を検索中…", "온라인 사전 검색 중…", "Consultando diccionario en línea…", "جارٍ البحث في القاموس…")
    _add(T, "qa_lookup_ok", "✅ 已自动填充释义与音标，可直接保存（也可微调后再保存）。", "✅ 已自動填充釋義與音標，可直接儲存（也可微調後再儲存）。", "✅ Definition & phonetics filled — ready to save (or edit first).", "✅ Bedeutung & Lautschrift ausgefüllt – bereit zum Speichern.", "✅ Sens et phonétique remplis — prêt à enregistrer.", "✅ Значение и транскрипция заполнены — можно сохранять.", "✅ 意味と発音記号を自動入力しました。そのまま保存できます。", "✅ 뜻과 발음 기호가 입력되었습니다. 바로 저장할 수 있습니다.", "✅ Significado y fonética completados — listo para guardar.", "✅ تم ملء المعنى والنطق — جاهز للحفظ.")
    _add(T, "qa_lookup_miss", "未能从在线词典查到新内容，可手动填写释义后保存。", "未能從線上詞典查到新內容，可手動填寫釋義後儲存。", "No online entry found — please enter the meaning manually.", "Kein Online-Eintrag gefunden – bitte manuell eintragen.", "Aucun résultat en ligne — saisissez le sens manuellement.", "В словаре не найдено — введите значение вручную.", "オンライン辞書で見つかりませんでした。手動で意味を入力してください。", "온라인 사전에서 찾지 못했습니다. 뜻을 직접 입력해 저장하세요.", "Sin resultados en línea — introduce el significado manualmente.", "لم يُعثر على نتيجة — أدخل المعنى يدويًا.")
    _add(T, "qa_dup_warn", "词库里已有「{w}」，再点一次「保存并自动配音」仍可强制添加。", "詞庫裡已有「{w}」，再點一次「儲存並自動配音」仍可強制新增。", '"{w}" already exists — click Save again to add anyway.', '„{w}“ existiert bereits – erneut klicken zum Erzwingen.', '« {w} » existe déjà — cliquez encore pour ajouter quand même.', '«{w}» уже есть — нажмите «Сохранить» ещё раз для добавления.', "「{w}」は既に存在します。もう一度押すと重複追加します。", "'{w}' 단어가 이미 있습니다. 한 번 더 누르면 강제 추가됩니다.", '«{w}» ya existe — pulsa Guardar otra vez para añadirlo igual.', '«{w}» موجودة بالفعل — اضغط حفظ مرة أخرى للإضافة.')
    _add(T, "qa_wait_lookup", "正在查词，请稍候 1 秒再保存…", "正在查詞，請稍候 1 秒再儲存…", "Lookup in progress — wait a moment before saving…", "Suche läuft – bitte kurz warten…", "Recherche en cours — patientez un instant…", "Идёт поиск — подождите секунду…", "検索中です。1秒待ってから保存してください…", "검색 중입니다. 잠시 후 저장하세요…", "Búsqueda en curso — espera un momento…", "البحث جارٍ — انتظر لحظة قبل الحفظ…")
    _add(T, "qa_added_audio", "已将「{w}」加入 {deck}（已配自然发音）", "已將「{w}」加入 {deck}（已配自然發音）", 'Added "{w}" to {deck} (with audio)', '„{w}“ zu {deck} hinzugefügt (mit Audio)', '« {w} » ajouté à {deck} (avec audio)', '«{w}» добавлено в {deck} (с озвучкой)', "「{w}」を {deck} に追加（音声取得済）", "'{w}' → {deck} 추가됨 (발음 포함)", '«{w}» añadido a {deck} (con audio)', 'أُضيفت «{w}» إلى {deck} (مع النطق)')
    _add(T, "qa_added_tts", "已将「{w}」加入 {deck}（将使用在线/离线 TTS 朗读）", "已將「{w}」加入 {deck}（將使用線上/離線 TTS 朗讀）", 'Added "{w}" to {deck} (TTS audio on review)', '„{w}“ zu {deck} hinzugefügt (TTS bei Abfrage)', '« {w} » ajouté à {deck} (TTS lors des révisions)', '«{w}» добавлено в {deck} (озвучка TTS)', "「{w}」を {deck} に追加（TTS 発音を使用）", "'{w}' → {deck} 추가됨 (TTS 발음 사용)", '«{w}» añadido a {deck} (audio TTS)', 'أُضيفت «{w}» إلى {deck} (نطق TTS)')
    _add(T, "qa_added_bg", "已将「{w}」加入 {deck}（后台自动配音中）", "已將「{w}」加入 {deck}（背景自動配音中）", 'Added "{w}" to {deck} (fetching audio in background)', '„{w}“ zu {deck} hinzugefügt (Audio lädt im Hintergrund)', '« {w} » ajouté à {deck} (téléchargement audio en cours)', '«{w}» добавлено в {deck} (загрузка озвучки в фоне)', "「{w}」を {deck} に追加（音声をバックグラウンド取得中）", "'{w}' → {deck} 추가됨 (백그라운드 발음 다운로드 중)", '«{w}» añadido a {deck} (descargando audio)', 'أُضيفت «{w}» إلى {deck} (جارٍ جلب الصوت)')

    # ---- Self-Test & Formal Exam ----
    _add(T, "st_mode_studied", "已学词抽测", "已學詞抽測", "Studied Words Quiz", "Gelernte Wörter", "Mots étudiés", "Изученные слова", "学習済みテスト", "학습 단어 테스트", "Palabras estudiadas", "اختبار الكلمات المدروسة")
    _add(T, "st_mode_mistakes", "错词本验收", "錯詞本驗收", "Mistake Checkup", "Fehlerbuch-Check", "Contrôle des erreurs", "Проверка ошибок", "苦手単語テスト", "오답노트 검증", "Control de errores", "مراجعة دفتر الأخطاء")
    _add(T, "st_mode_overall", "词库整体抽测", "詞庫整體抽測", "Full Deck Spot-Check", "Gesamter Stapel", "Tout le paquet", "Вся колода", "デッキ全体テスト", "전체 단어장 추출", "Mazo completo", "اختبار المجموعة كاملة")
    _add(T, "st_mode_vocab", "词汇量筛查", "詞彙量篩查", "Vocabulary Size Check", "Wortschatz-Test", "Test de vocabulaire", "Оценка словаря", "語彙数診断", "어휘량 진단", "Nivel de vocabulario", "مقياس حجم المفردات")
    _add(T, "st_style_mixed", "混合测验（全题型）", "混合測驗（全題型）", "Mixed (All Types)", "Gemischt (Alle)", "Mixte (Tous types)", "Смешанный (Все типы)", "ミックス（全形式）", "혼합 (전 유형)", "Mixto (Todos)", "مختلط (الكل)")
    _add(T, "st_style_en2zh", "看词选义（四选一）", "看詞選義（四選一）", "Word → Meaning (MC)", "Wort → Bedeutung", "Mot → Sens (QCM)", "Слово → Значение", "単語 → 意味 (4択)", "단어 → 뜻 (4지선다)", "Palabra → Significado", "كلمة ← معنى (اختيار)")
    _add(T, "st_style_listen_mc", "盲听选义", "盲聽選義", "Listen → Meaning", "Hören → Bedeutung", "Écoute → Sens", "На слух → Значение", "聴解 → 意味 (4択)", "듣고 뜻 고르기", "Escucha → Significado", "استماع ← معنى")
    _add(T, "st_style_zh2en", "看义拼词", "看義拼詞", "Meaning → Spell", "Bedeutung → Tippen", "Sens → Orthographe", "Значение → Ввод", "意味 → スペル入力", "뜻 보고 철자 쓰기", "Significado → Escribir", "معنى ← تهجئة")
    _add(T, "st_style_listen_spell", "盲听写", "盲聽寫", "Listen → Spell", "Hören → Diktat", "Dictée audio", "Диктант на слух", "聴解ディクテーション", "듣고 받아쓰기", "Dictado por audio", "إملاء سمعي")
    _add(T, "st_tier_1", "基础高频", "基礎高頻", "Core Basics", "Grundwortschatz", "Bases", "Базовый", "基礎頻出", "기초 빈출", "Básico", "أساسي")
    _add(T, "st_tier_2", "进阶常用", "進階常用", "Intermediate", "Mittelstufe", "Intermédiaire", "Средний", "中級常用", "중급 상용", "Intermedio", "متوسط")
    _add(T, "st_tier_3", "核心高频", "核心高頻", "Upper-Int.", "Aufbaustufe", "Avancé I", "Выше среднего", "中上級", "핵심 빈출", "Intermedio alto", "متوسط متقدم")
    _add(T, "st_tier_4", "高阶拓展", "高階拓展", "Advanced", "Fortgeschritten", "Avancé II", "Продвинутый", "上級", "고급 확장", "Avanzado", "متقدم")
    _add(T, "st_tier_5", "专业精通", "專業精通", "Mastery", "Experte", "Maîtrise", "Эксперт", "最上級", "최상급", "Dominio", "إتقان")
    _add(T, "st_grade_s", "表现优秀", "表現優秀", "Excellent", "Gemeistert", "Maîtrisé", "Отлично", "完全定着", "완벽 숙달", "Dominado", "متقن تمامًا")
    _add(T, "st_grade_a", "掌握良好", "掌握良好", "Strong", "Sehr gut", "Solide", "Хорошо", "良好", "우수", "Muy bien", "جيد جدًا")
    _add(T, "st_grade_b", "基本过关", "基本過關", "Solid Pass", "Bestanden", "Acquis", "Уверенно", "合格水準", "기본 통과", "Aprobado", "مقبول")
    _add(T, "st_grade_c", "建议巩固", "建議鞏固", "Needs Review", "Festigen", "À consolider", "Закрепить", "要復習", "보강 권장", "Reforzar", "يحتاج مراجعة")
    _add(T, "st_grade_d", "重点回炉", "重點回爐", "Focus Drill", "Intensiv üben", "À retravailler", "Нужен разбор", "重点強化", "집중 복습", "Repaso intenso", "تدريب مكثف")

    _add(T, "st_nudge_easy", "近期「简单」占比 {r}%，有空可抽测 20 词确认是否真稳固", "近期「簡單」占比 {r}%，有空可抽測 20 詞確認是否真穩固", "Recent Easy rate is {r}% — try a 20-word check to confirm real recall", "Zuletzt {r}% „Einfach“ – 20-Wort-Test zur Kontrolle empfohlen", "{r} % de réponses « Facile » — vérifiez avec un quiz de 20 mots", "Доля «Легко» {r}% — проверьте реальное знание тестом на 20 слов", "最近の「簡単」率が {r}%。20語テストで本当の定着を確認しましょう", "최근 '쉬움' 비율 {r}% — 20단어 테스트로 실제 암기 확인 추천", "{r}% de respuestas «Fácil» — comprueba tu retención con 20 palabras", "نسبة «سهل» {r}% مؤخرًا — اختبر 20 كلمة للتأكد من الثبات")
    _add(T, "st_nudge_low", "上次自测 {s} 分，已新学或间隔数日，有空可复测检验巩固效果", "上次自測 {s} 分，已新學或間隔數日，有空可複測檢驗鞏固效果", "Last quiz was {s} — retake anytime to verify your recent gains", "Letzter Test: {s} Pkt. – erneuter Test zeigt Ihren Fortschritt", "Dernier test : {s} pts — refaites un test pour mesurer vos progrès", "Прошлый тест: {s} б. — пересдайте для проверки прогресса", "前回テスト {s} 点。復習の成果を再テストで確認してみましょう", "지난 테스트 {s}점 — 복습 효과를 재테스트로 확인해 보세요", "Último test: {s} pts — repite el test para medir tu mejora", "آخر اختبار {s} — أعد الاختبار لقياس تحسنك")
    _add(T, "st_nudge_base", "已学 {n} 词且还未做过基线测试，可随时做一次抽测或词汇量筛查", "已學 {n} 詞且還未做過基線測試，可隨時做一次抽測或詞彙量篩查", "{n} words studied with no baseline yet — try a quick quiz or Vocab Check", "{n} Wörter gelernt ohne Basis-Test – jetzt ersten Check starten", "{n} mots étudiés sans bilan initial — lancez un premier test", "Изучено {n} слов без базового теста — пройдите первую проверку", "{n} 語学習済・初回テスト未実施。いつでも実力チェックできます", "{n}단어 학습 완료 — 기준선 자가 테스트나 어휘량 진단을 해보세요", "{n} palabras estudiadas sin evaluación base — haz un primer test", "درست {n} كلمة دون اختبار أساسي — ابدأ اختبارك الأول")
    _add(T, "st_nudge_new", "距上次自测又学了 {n} 个新词，适合轻量抽测检验", "距上次自測又學了 {n} 個新詞，適合輕量抽測檢驗", "{n} new words learned since last quiz — great time for a quick check", "{n} neue Wörter seit dem letzten Test – ideal für einen Kurzcheck", "{n} nouveaux mots depuis le dernier test — moment idéal pour vérifier", "+{n} новых слов с прошлого теста — пора сделать лёгкую проверку", "前回テストから {n} 語新たに学習しました。軽いテストに最適です", "지난 테스트 이후 {n}단어 추가 학습 — 가볍게 점검해 보세요", "{n} palabras nuevas desde el último test — buen momento para evaluar", "درست {n} كلمة جديدة منذ آخر اختبار — وقت مناسب للفحص")
    _add(T, "st_nudge_err", "错词本已有 {n} 词，可随时一键验收、清空已掌握的词", "錯詞本已有 {n} 詞，可隨時一鍵驗收、清空已掌握的詞", "{n} words in Mistake Book — run a checkup to graduate mastered ones", "{n} Wörter im Fehlerbuch – prüfen und gemeisterte entfernen", "{n} mots dans les erreurs — testez pour retirer ceux acquis", "{n} слов в книге ошибок — проверьте и уберите освоенные", "苦手単語が {n} 語あります。テストで習得済みを一気に解除できます", "오답노트에 {n}단어 — 테스트로 마스터한 단어를 정리해 보세요", "{n} palabras en errores — comprueba y limpia las dominadas", "{n} كلمة في الأخطاء — اختبرها لإزالة المتقنة منها")
    _add(T, "st_nudge_days", "距上次自测已过 {d} 天，有空可顺手做一次阶段抽测", "距上次自測已過 {d} 天，有空可順手做一次階段抽測", "{d} days since your last quiz — try a quick milestone check", "Seit {d} Tagen kein Test – Zeit für einen kurzen Zwischencheck", "{d} jours depuis votre dernier test — faites un point rapide", "Прошло {d} дн. с прошлого теста — время для короткой проверки", "前回のテストから {d} 日経過しました。定期チェックにどうぞ", "마지막 테스트 후 {d}일 경과 — 단계 점검 테스트를 추천합니다", "Han pasado {d} días desde tu último test — haz un repaso rápido", "مرّ {d} يومًا منذ آخر اختبار — وقت مناسب لمراجعة سريعة")

    _add(T, "st_adv_v_low", "当前估算词汇量约 {v} 词，建议每天稳步推进主攻核心词库并搭配音节拼写巩固基础。", "目前估算詞彙量約 {v} 詞，建議每天穩步推進主攻核心詞庫並搭配音節拼寫鞏固基礎。", "Estimated vocabulary ~{v} words. Build daily momentum on your Core Deck with Syllable Spelling.", "Geschätzter Wortschatz ~{v}. Täglich mit dem Hauptstapel und Silbenschreibweise festigen.", "Vocabulaire estimé ~{v} mots. Avancez chaque jour sur votre paquet principal en mode Syllabes.", "Оценка словаря ~{v} слов. Ежедневно проходите основную колоду в режиме слогов.", "推定語彙数 約 {v} 語。メイン単語帳と音節スペルで基礎を固めましょう。", "추정 어휘 약 {v}어. 핵심 단어장과 음절 철자로 기초를 다져보세요.", "Vocabulario estimado ~{v} palabras. Avanza a diario en el mazo principal con Sílabas.", "المفردات المقدرة ~{v} كلمة. واصل يوميًا في المجموعة الرئيسية بالتهجئة.")
    _add(T, "st_adv_v_mid", "当前估算约 {v} 词，坚持刷完主攻核心词即可稳定打牢核心词汇基础。", "目前估算約 {v} 詞，堅持刷完主攻核心詞即可穩定打牢核心詞彙基礎。", "Estimated ~{v} words — finish your Core Deck to lock in a strong foundation.", "Geschätzt ~{v} Wörter – schließen Sie den Hauptstapel für eine solide Basis ab.", "Estimé à ~{v} mots — terminez le paquet principal pour consolider vos bases.", "Оценка ~{v} слов — завершите основную колоду для прочного фундамента.", "推定 約 {v} 語。メイン単語帳を完了すれば盤石な基礎ができます。", "추정 약 {v}어 — 핵심 단어장을 완주하면 탄탄한 기반이 완성됩니다.", "Estimado ~{v} palabras — completa el mazo principal para una base sólida.", "تقدير ~{v} كلمة — أكمل المجموعة الرئيسية لتثبيت أساسك.")
    _add(T, "st_adv_v_high", "当前估算约 {v} 词，基础词汇扎实！可保持每日复习，并逐步拓展进阶词或口语短语。", "目前估算約 {v} 詞，基礎詞彙紮實！可保持每日複習，並逐步拓展進階詞或口語短語。", "Strong ~{v} vocabulary! Keep daily reviews and expand into Advanced words or Phrases.", "Starke ~{v} Wörter! Tägliche Wiederholungen halten und Aufbaustapel/Phrasen erkunden.", "Solide base de ~{v} mots ! Maintenez vos révisions et explorez le niveau avancé.", "Отличный уровень (~{v} слов)! Поддерживайте повторы и добавляйте фразы.", "約 {v} 語の確かな語彙力！日々の復習を保ちつつ上級語・フレーズへ広げましょう。", "약 {v}어로 탄탄한 어휘력! 매일 복습하며 심화 단어장이나 회화로 확장해 보세요.", "¡Sólido nivel de ~{v} palabras! Mantén repasos y amplía con frases o nivel avanzado.", "حصيلة قوية ~{v} كلمة! حافظ على المراجعة وتوسع نحو المتقدم والعبارات.")
    _add(T, "st_adv_err_good", "错词回炉表现出色（{s} 分），下方可一键将本次答对的 {c} 个词移出错词本。", "錯詞回爐表現出色（{s} 分），下方可一鍵將本次答對的 {c} 個詞移出錯詞本。", "Great mistake recovery ({s} pts)! You can clear {c} mastered words below.", "Starkes Ergebnis ({s} Pkt.)! Unten können {c} gemeisterte Wörter entfernt werden.", "Excellent rattrapage ({s} pts) ! Retirez {c} mots maîtrisés ci-dessous.", "Отличный разбор ошибок ({s} б.)! Ниже можно убрать {c} освоенных слов.", "素晴らしい克服結果（{s} 点）！下で正解した {c} 語を苦手リストから解除できます。", "오답 복습 성과가 훌륭합니다({s}점)! 아래에서 맞힌 {c}단어를 오답노트에서 해제하세요.", "¡Gran repaso de errores ({s} pts)! Puedes quitar {c} palabras dominadas abajo.", "أداء رائع في الأخطاء ({s})! يمكنك إزالة {c} كلمة متقنة أدناه.")
    _add(T, "st_adv_err_keep", "还有部分顽固错词没完全稳住，关闭时将默认为你安排明日重点复习。", "還有部分頑固錯詞沒完全穩住，關閉時將預設為你安排明日重點複習。", "Some stubborn mistakes remain — they'll be scheduled for priority review tomorrow on close.", "Einige Fehler sitzen noch nicht – sie werden beim Schließen für morgen eingeplant.", "Certaines erreurs persistent — elles seront programmées pour demain à la fermeture.", "Часть трудных слов ещё не закреплена — они будут назначены на завтра.", "まだ不安定な苦手語があります。閉じると明日の優先復習に組み込まれます。", "아직 불안정한 오답이 남아 있어 닫을 때 내일 우선 복습으로 예약됩니다.", "Quedan algunos errores difíciles — se programarán para mañana al cerrar.", "لا تزال بعض الأخطاء صعبة — ستُجدول للمراجعة غدًا عند الإغلاق.")
    _add(T, "st_adv_hi_delta", "（较上次提升 {d} 分）", "（較上次提升 {d} 分）", " (+{d} vs last)", " (+{d} zum letzten)", " (+{d} pts)", " (+{d} б.)", "（前回比 +{d} 点）", " (이전 대비 +{d}점)", " (+{d} pts)", " (+{d} نقطة)")
    _add(T, "st_adv_hi", "抽测成绩 {s} 分{delta}，说明近期 FSRS 记忆很扎实，算法会自动拉长下次抽测提醒间隔。", "抽測成績 {s} 分{delta}，說明近期 FSRS 記憶很紮實，演算法會自動拉長下次抽測提醒間隔。", "Scored {s}{delta} — strong FSRS retention! The next checkup reminder will be spaced out.", "{s} Pkt.{delta} – starkes FSRS-Gedächtnis! Nächster Test-Hinweis wird gestreckt.", "Score de {s}{delta} — excellente rétention FSRS ! Le prochain rappel sera espacé.", "Результат {s} б.{delta} — отличное удержание FSRS! Следующая проверка позже.", "{s} 点{delta}！FSRS の定着が非常に良好なため次回テスト間隔を延長します。", "{s}점{delta} — 최근 FSRS 기억이 탄탄해 다음 점검 간격을 늘려드립니다.", "{s} pts{delta} — ¡gran retención FSRS! Espaciaremos el próximo recordatorio.", "النتيجة {s}{delta} — احتفاظ قوي بـ FSRS وسيتم تمديد موعد الفحص القادم.")
    _add(T, "st_adv_ok_err", "整体掌握较好（{s} 分），关闭时默认将本次答错的 {w} 个词标入错词本并安排明日巩固。", "整體掌握較好（{s} 分），關閉時預設將本次答錯的 {w} 個詞標入錯詞本並安排明日鞏固。", "Solid score ({s}). On close, {w} missed words will be tagged and scheduled for tomorrow.", "Gutes Ergebnis ({s} Pkt.). {w} verfehlte Wörter werden vorgemerkt.", "Bon score ({s}). Les {w} mots ratés seront ajoutés aux erreurs pour demain.", "Хороший результат ({s} б.). {w} ошибок добавятся в книгу и на завтра.", "良好な結果（{s} 点）。閉じると誤答 {w} 語を苦手登録し明日復習に回します。", "전반적으로 양호합니다({s}점). 오답 {w}단어는 오답노트와 내일 복습에 추가됩니다.", "Buen resultado ({s}). Al cerrar, {w} errores pasarán al cuaderno y a mañana.", "نتيجة جيدة ({s}). ستُضاف {w} أخطاء لدفتر الأخطاء ومراجعة الغد.")
    _add(T, "st_adv_ok", "抽测成绩 {s} 分，保持现有每日配额即可。", "抽測成績 {s} 分，保持現有每日配額即可。", "Scored {s} — keep your current daily study pace.", "{s} Pkt. – behalten Sie Ihr aktuelles Tagespensum bei.", "Score de {s} — gardez votre rythme quotidien actuel.", "Результат {s} б. — сохраняйте текущий темп.", "{s} 点。現在の学習ペースを維持しましょう。", "{s}점 — 현재 일일 학습량을 유지하세요.", "Resultado {s} — mantén tu ritmo diario actual.", "النتيجة {s} — حافظ على وتيرتك اليومية الحالية.")
    _add(T, "st_adv_weak", "这次抽测暴露出 {w} 个薄弱词（{s} 分），关闭时将默认把错词加入错词本并安排明日复习，算法也会在 3 天后提醒复查。", "這次抽測暴露出 {w} 個薄弱詞（{s} 分），關閉時將預設把錯詞加入錯詞本並安排明日複習，演算法也會在 3 天後提醒複查。", "Found {w} weak words ({s} pts). On close they'll be added to Mistakes & tomorrow's review, with a re-check in 3 days.", "{w} schwache Wörter entdeckt ({s} Pkt.). Sie werden vorgemerkt und in 3 Tagen erneut geprüft.", "{w} mots fragiles détectés ({s} pts). Ils seront ajoutés aux erreurs pour demain (contrôle dans 3 j).", "Выявлено {w} слабых слов ({s} б.). Они попадут в ошибки и на завтра, повторная проверка через 3 дн.", "{w} 語の弱点が見つかりました（{s} 点）。苦手登録・明日復習に加え3日後に再確認を提案します。", "취약 단어 {w}개 발견({s}점). 오답노트와 내일 복습에 추가되며 3일 후 재점검을 안내합니다.", "{w} palabras débiles ({s} pts). Se añadirán a errores y a mañana, con revisión en 3 días.", "تم رصد {w} كلمات ضعيفة ({s}). ستُضاف للأخطاء ومراجعة الغد مع إعادة فحص بعد 3 أيام.")

    # Self-Test Page 0 / Page 1 / Page 2 Chrome
    _add(T, "st_p0_advice", "建议：{r}", "建議：{r}", "Tip: {r}", "Tipp: {r}", "Conseil : {r}", "Совет: {r}", "提案：{r}", "추천: {r}", "Consejo: {r}", "نصيحة: {r}")
    _add(T, "st_lbl_mode", "模式", "模式", "Mode", "Modus", "Mode", "Режим", "モード", "모드", "Modo", "الوضع")
    _add(T, "st_lbl_cnt", "题数", "題數", "Items", "Anzahl", "Questions", "Вопросы", "問題数", "문항 수", "Preguntas", "الأسئلة")
    _add(T, "st_lbl_entry_kind", "内容", "內容", "Content", "Inhalt", "Contenu", "Тип", "対象", "유형", "Tipo", "النوع")
    _add(T, "st_ek_all", "全部类型", "全部類型", "All Types", "Alle Typen", "Tous types", "Все типы", "すべて", "전체 유형", "Todos los tipos", "كل الأنواع")
    _add(T, "st_ek_word", "仅单词", "僅單詞", "Words Only", "Nur Wörter", "Mots uniquement", "Только слова", "単語のみ", "단어만", "Solo palabras", "كلمات فقط")
    _add(T, "st_ek_phrase", "仅词组", "僅片語", "Phrases Only", "Nur Wendungen", "Expressions", "Только фразы", "熟語のみ", "숙어만", "Solo frases", "عبارات فقط")
    _add(T, "st_ek_sentence", "仅短句", "僅短句", "Sentences Only", "Nur Sätze", "Phrases complètes", "Только предложения", "短文のみ", "문장만", "Solo oraciones", "جمل فقط")
    _add(T, "st_empty_entry_kind", "当前范围内没有符合所选类型（单词/词组/短句）的词条", "目前範圍內沒有符合所選類型（單詞/片語/短句）的詞條", "No cards match the selected content type in this scope", "Keine Karten für den gewählten Inhaltstyp gefunden", "Aucune carte ne correspond au type sélectionné", "Нет карточек выбранного типа в этом диапазоне", "選択した種類（単語/熟語/短文）に該当するカードがありません", "선택한 유형(단어/숙어/문장)에 해당하는 카드가 없습니다", "No hay tarjetas del tipo seleccionado en este rango", "لا توجد بطاقات تطابق النوع المحدد في هذا النطاق")
    _add(T, "st_lbl_style", "题型", "題型", "Format", "Format", "Format", "Формат", "出題形式", "유형", "Formato", "النوع")
    _add(T, "st_lbl_deck", "词库", "詞庫", "Deck", "Stapel", "Paquet", "Колода", "デッキ", "단어장", "Mazo", "المجموعة")
    _add(T, "st_opt_studied", "已学词抽测（当前 {n} 词）", "已學詞抽測（目前 {n} 詞）", "Studied Words ({n} available)", "Gelernte Wörter ({n} verfügbar)", "Mots étudiés ({n} dispo)", "Изученные слова ({n} шт.)", "学習済みテスト（現在 {n} 語）", "학습 단어 추출 (현재 {n}어)", "Palabras estudiadas ({n} disp.)", "الكلمات المدروسة ({n})")
    _add(T, "st_opt_mistakes", "错词本验收（当前 {n} 词）", "錯詞本驗收（目前 {n} 詞）", "Mistake Checkup ({n} available)", "Fehlerbuch ({n} verfügbar)", "Erreurs ({n} dispo)", "Книга ошибок ({n} шт.)", "苦手単語テスト（現在 {n} 語）", "오답노트 검증 (현재 {n}어)", "Control de errores ({n} disp.)", "دفتر الأخطاء ({n})")
    _add(T, "st_opt_overall", "词库整体抽测（随机摸底）", "詞庫整體抽測（隨機摸底）", "Full Deck Spot-Check (Random)", "Gesamter Stapel (Zufällig)", "Tout le paquet (Aléatoire)", "Вся колода (Случайно)", "デッキ全体テスト（ランダム）", "단어장 전체 (무작위)", "Mazo completo (Al azar)", "المجموعة كاملة (عشوائي)")
    _add(T, "st_opt_vocab", "词汇量筛查（0~9000 分层估测）", "詞彙量篩查（0~9000 分層估測）", "Vocab Size Check (0–9,000 tiered)", "Wortschatz-Test (0–9000 Stufen)", "Test vocabulaire (0–9000 niveaux)", "Оценка словаря (0–9000)", "語彙数診断（0〜9000 階層推定）", "어휘량 진단 (0~9000 계층 추정)", "Nivel de vocabulario (0–9000)", "قياس المفردات (0–9000)")
    _add(T, "st_all_decks_sum", "全部词库汇总", "全部詞庫彙總", "All Decks Combined", "Alle Stapel gesamt", "Tous les paquets", "Все колоды вместе", "全デッキ合算", "전체 단어장 통합", "Todos los mazos", "كل المجموعات معًا")
    _add(T, "st_all_lang_sum", "{goal}词库汇总", "{goal}詞庫彙總", "All {goal} Decks", "Alle {goal}-Stapel", "Tous paquets ({goal})", "Все колоды ({goal})", "{goal}デッキ合算", "{goal} 단어장 통합", "Todos los mazos ({goal})", "كل مجموعات {goal}")
    _add(T, "st_hist_title", "成绩记录", "成績記錄", "Past Quiz & Exam History", "Bisherige Ergebnisse", "Historique des tests", "История тестов", "テスト履歴アーカイブ", "지난 테스트 성적 기록", "Historial de resultados", "سجل النتائج السابقة")
    _add(T, "st_btn_later", "取消", "取消", "Not Now", "Später", "Plus tard", "Позже", "あとで", "나중에", "Ahora no", "ليس الآن")
    _add(T, "st_q_progress", "第 {i} / {n} 题", "第 {i} / {n} 題", "Q {i} / {n}", "Frage {i} / {n}", "Q {i} / {n}", "Вопрос {i} / {n}", "第 {i} / {n} 問", "{i} / {n}번", "P {i} / {n}", "س {i} / {n}")
    _add(T, "st_btn_submit_early", "提前交卷", "提前交卷", "Finish Early", "Vorzeitig abgeben", "Terminer tôt", "Сдать досрочно", "途中提出", "조기 제출", "Entregar ya", "إنهاء مبكر")
    _add(T, "st_btn_submit_exam", "交卷", "交卷", "Submit Exam", "Abgeben", "Soumettre", "Сдать", "提出する", "제출하기", "Entregar", "تسليم")
    _add(T, "st_btn_prev", "← 上一题", "← 上一題", "← Previous", "← Zurück", "← Précédent", "← Назад", "← 前の問題", "← 이전 문제", "← Anterior", "→ السابق")
    _add(T, "st_btn_replay", "重听发音 (R)", "重聽發音 (R)", "Replay Audio (R)", "Audio wiederholen (R)", "Réécouter (R)", "Повторить звук (R)", "音声再生 (R)", "다시 듣기 (R)", "Repetir audio (R)", "إعادة الصوت (R)")
    _add(T, "st_btn_skip_mc", "跳过 / 无匹配 (0)", "跳過 / 無匹配 (0)", "Skip / No Match (0)", "Überspringen / Kein Treffer (0)", "Passer / Aucune (0)", "Пропуск / Нет пары (0)", "スキップ / 該当なし (0)", "건너뛰기 / 일치 없음 (0)", "Omitir / Sin coincidencia (0)", "تخطي / لا تطابق (0)")
    _add(T, "st_btn_next", "下一题 (Enter)", "下一題 (Enter)", "Next (Enter)", "Weiter (Enter)", "Suivant (Entrée)", "Далее (Enter)", "次へ (Enter)", "다음 문제 (Enter)", "Siguiente (Enter)", "التالي (Enter)")
    _add(T, "st_btn_view_score", "查看成绩 (Enter)", "檢視成績 (Enter)", "View Results (Enter)", "Ergebnis ansehen (Enter)", "Voir résultats (Entrée)", "Итоги (Enter)", "結果を見る (Enter)", "결과 보기 (Enter)", "Ver resultados (Enter)", "عرض النتائج (Enter)")
    _add(T, "st_btn_finish_enter", "交卷 (Enter)", "交卷 (Enter)", "Submit (Enter)", "Abgeben (Enter)", "Soumettre (Entrée)", "Сдать (Enter)", "提出 (Enter)", "제출 (Enter)", "Entregar (Enter)", "تسليم (Enter)")
    _add(T, "st_spell_prompt", "请根据释义与发音拼写完整单词：", "請根據釋義與發音拼寫完整單詞：", "Type the full word from the cue and audio:", "Tippen Sie das vollständige Wort:", "Écrivez le mot complet d'après l'indice et l'audio :", "Введите слово целиком по подсказке и звуку:", "ヒントと音声を参考に単語を入力：", "힌트와 발음을 듣고 단어를 입력하세요:", "Escribe la palabra completa según la pista y audio:", "اكتب الكلمة كاملة من التلميح والصوت:")
    _add(T, "st_spell_listen_prompt", "请听发音拼写单词", "請聽發音拼寫單詞", "Listen carefully and spell the word", "Hören und das Wort eintippen", "Écoutez et épelez le mot", "Прослушайте и введите слово", "音声を聞いて単語を綴ってください", "발음을 듣고 단어를 입력하세요", "Escucha y deletrea la palabra", "استمع واكتب الكلمة")
    _add(T, "st_spell_ph", "输入对应外语单词，Enter 提交", "輸入對應外語單詞，Enter 提交", "Type the word, press Enter to submit", "Wort eingeben, Enter zum Prüfen", "Tapez le mot, Entrée pour valider", "Введите слово и нажмите Enter", "単語を入力して Enter で送信", "단어 입력 후 Enter 제출", "Escribe la palabra y pulsa Enter", "اكتب الكلمة واضغط Enter")
    _add(T, "st_btn_skip", "跳过", "跳過", "Skip", "Überspringen", "Passer", "Пропустить", "スキップ", "건너뛰기", "Omitir", "تخطي")
    _add(T, "st_btn_submit", "提交 (Enter)", "提交 (Enter)", "Submit (Enter)", "Prüfen (Enter)", "Valider (Entrée)", "Проверить (Enter)", "送信 (Enter)", "제출 (Enter)", "Enviar (Enter)", "إرسال (Enter)")
    _add(T, "st_btn_save_ans", "暂存本题 (Enter)", "暫存本題 (Enter)", "Save Answer (Enter)", "Antwort merken (Enter)", "Mémoriser (Entrée)", "Сохранить ответ (Enter)", "回答を保存 (Enter)", "답안 임시저장 (Enter)", "Guardar respuesta (Enter)", "حفظ الإجابة (Enter)")
    _add(T, "st_listen_mc_cue", "🔊 听音选义", "🔊 聽音選義", "🔊 Listen & Choose Meaning", "🔊 Hören & Bedeutung wählen", "🔊 Écouter et choisir le sens", "🔊 Выберите значение на слух", "🔊 音声を聞いて意味を選択", "🔊 듣고 알맞은 뜻 선택", "🔊 Escucha y elige el significado", "🔊 استمع واختر المعنى")
    _add(T, "st_letters_hint", "{n} 字母", "{n} 字母", "{n} letters", "{n} Buchst.", "{n} lettres", "{n} букв", "{n} 文字", "{n}글자", "{n} letras", "{n} حروف")
    _add(T, "st_nav_cur", "当前", "目前", "Current", "Aktuell", "Actuelle", "Текущий", "現在", "현재", "Actual", "الحالي")
    _add(T, "st_nav_ans", "已答", "已答", "Answered", "Beantwortet", "Répondu", "Отвечено", "回答済", "답변됨", "Respondida", "مُجاب")
    _add(T, "st_nav_skip", "已跳过", "已跳過", "Skipped", "Übersprungen", "Passé", "Пропущено", "スキップ", "건너뜀", "Omitida", "تم تخطيه")
    _add(T, "st_nav_unans", "未答", "未答", "Unanswered", "Offen", "Sans réponse", "Без ответа", "未回答", "미응답", "Sin responder", "بلا إجابة")
    _add(T, "st_nav_tip", "第 {i} 题 ({st})", "第 {i} 題 ({st})", "Q{i} ({st})", "Frage {i} ({st})", "Q{i} ({st})", "№{i} ({st})", "第{i}問 ({st})", "{i}번 ({st})", "P{i} ({st})", "س{i} ({st})")
    _add(T, "st_nav_done_cnt", "已答 {a}/{t}", "已答 {a}/{t}", "Answered {a}/{t}", "Beantwortet {a}/{t}", "Répondu {a}/{t}", "Отвечено {a}/{t}", "回答済 {a}/{t}", "답변 {a}/{t}", "Respondidas {a}/{t}", "أُجيب {a}/{t}")
    _add(T, "st_cnt_opt", "{n} 题", "{n} 題", "{n} items", "{n} Fragen", "{n} questions", "{n} вопр.", "{n} 問", "{n}문항", "{n} preg.", "{n} سؤال")
    _add(T, "st_cnt_all_err", "全部错词", "全部錯詞", "All Mistakes", "Alle Fehler", "Toutes erreurs", "Все ошибки", "全苦手語", "전체 오답", "Todos los errores", "كل الأخطاء")
    _add(T, "st_hist_empty_badge", "暂无记录，完成一次即可开始对比", "暫無記錄，完成一次即可開始對比", "No history yet — complete one to start tracking", "Noch keine Einträge", "Aucun historique pour l'instant", "История пуста", "記録なし（初回完了で比較開始）", "기록 없음 (첫 완료 후 비교 시작)", "Sin historial aún", "لا يوجد سجل بعد")
    _add(T, "st_hist_empty_body", "完成首次抽测或词汇量筛查后，这里会自动累计对比你的进步轨迹", "完成首次抽測或詞彙量篩查後，這裡會自動累計對比你的進步軌跡", "Your score history and growth trend will appear here automatically.", "Ihr Fortschritt wird nach dem ersten Test automatisch angezeigt.", "Votre progression apparaîtra ici après votre premier test.", "После первого теста здесь появится динамика вашего прогресса.", "初回のテストまたは語彙数診断を完了すると、成長の推移がここに記録されます。", "첫 테스트를 완료하면 성장 추이가 자동으로 누적 비교됩니다.", "Tu progreso aparecerá aquí automáticamente tras el primer test.", "ستظهر نتائجك وتطورك هنا تلقائيًا بعد أول اختبار.")
    _add(T, "st_hist_sum_n", "累计 {n} 次", "累計 {n} 次", "{n} runs", "{n} Tests", "{n} essais", "Всего: {n}", "累計 {n} 回", "누적 {n}회", "{n} pruebas", "إجمالي {n}")
    _add(T, "st_hist_sum_best", "最高 {s} 分", "最高 {s} 分", "Best {s}", "Bestwert {s}", "Record {s}", "Рекорд {s}", "最高 {s} 点", "최고 {s}점", "Mejor {s}", "الأعلى {s}")
    _add(T, "st_hist_tag_exam", "[考试] ", "[考試] ", "[Exam] ", "[Prüf.] ", "[Exam] ", "[Экз.] ", "[試験] ", "[시험] ", "[Exam] ", "[امتحان] ")
    _add(T, "st_hist_base", " (基线)", " (基線)", " (Baseline)", " (Basis)", " (Base)", " (База)", " (初回基準)", " (기준선)", " (Base)", " (أساس)")
    _add(T, "st_hist_first", " (首次)", " (首次)", " (First)", " (Erst.)", " (1er)", " (1-й)", " (初回)", " (첫 회)", " (1.º)", " (الأول)")
    _add(T, "st_hist_delta", " (较上次 {d})", " (較上次 {d})", " ({d} vs last)", " ({d})", " ({d})", " ({d})", " (前回比 {d})", " (이전 대비 {d})", " ({d})", " ({d})")
    _add(T, "st_fb_saved", "已暂存", "已暫存", "Saved", "Gespeichert", "Mémorisé", "Сохранено", "保存済", "임시저장됨", "Guardada", "محفوظة")
    _add(T, "st_fb_chosen", "已选 {k}", "已選 {k}", "Selected {k}", "Gewählt: {k}", "Choisi : {k}", "Выбрано: {k}", "選択済：{k}", "선택됨: {k}", "Elegida: {k}", "مختار: {k}")
    _add(T, "st_fb_correct_ans", "正确答案：{w}", "正確答案：{w}", "Correct answer: {w}", "Richtige Antwort: {w}", "Bonne réponse : {w}", "Правильный ответ: {w}", "正解：{w}", "정답: {w}", "Respuesta correcta: {w}", "الإجابة الصحيحة: {w}")
    _add(T, "st_fb_spell_ok", "拼写正确：{w}", "拼寫正確：{w}", "Correct spelling: {w}", "Richtig geschrieben: {w}", "Orthographe exacte : {w}", "Написано верно: {w}", "正解：{w}", "철자 정답: {w}", "Ortografía correcta: {w}", "تهجئة صحيحة: {w}")
    _add(T, "st_fb_spell_err", "你输入：{u}  →  正确：{w}", "你輸入：{u}  →  正確：{w}", "You typed: {u}  →  Correct: {w}", "Eingabe: {u}  →  Richtig: {w}", "Saisi : {u}  →  Correct : {w}", "Ваш ввод: {u}  →  Верно: {w}", "入力：{u}  →  正解：{w}", "입력: {u}  →  정답: {w}", "Escribiste: {u}  →  Correcto: {w}", "كتبت: {u}  →  الصحيح: {w}")
    _add(T, "st_fb_trap_ok", "判断正确！无匹配选项（词义：{m}）", "判斷正確！無匹配選項（詞義：{m}）", "Spot on! None matched (Meaning: {m})", "Richtig erkannt! Kein Treffer (Bedeutung: {m})", "Bien vu ! Aucune correspondance (Sens : {m})", "Верно! Ловушка распознана (Значение: {m})", "正解！該当なしを見抜きました（意味：{m}）", "정확합니다! 일치 없음 함정 간파 (뜻: {m})", "¡Bien visto! Sin coincidencia (Significado: {m})", "صحيح! لا يوجد تطابق (المعنى: {m})")
    _add(T, "st_fb_trap_fail", "无匹配陷阱题！正确释义：{m}", "無匹配陷阱題！正確釋義：{m}", "No-match trap! Actual meaning: {m}", "Falle ohne Treffer! Richtige Bedeutung: {m}", "Piège sans correspondance ! Vrai sens : {m}", "Ловушка без пары! Верное значение: {m}", "該当なしの罠問題でした！正しい意味：{m}", "일치 없음 함정 문제! 정확한 뜻: {m}", "¡Trampa sin coincidencia! Significado real: {m}", "سؤال فخ! المعنى الصحيح: {m}")
    _add(T, "st_fb_skip_ans", "已跳过 · 正确：{m}", "已跳過 · 正確：{m}", "Skipped · Correct: {m}", "Übersprungen · Richtig: {m}", "Passé · Correct : {m}", "Пропущено · Верно: {m}", "スキップ · 正解：{m}", "건너뜀 · 정답: {m}", "Omitida · Correcto: {m}", "تم التخطي · الصحيح: {m}")
    _add(T, "st_fb_too_fast", "请先看清词义再作答（防误触/连点）", "請先看清詞義再作答（防誤觸/連點）", "Please read carefully before answering", "Bitte erst sorgfältig lesen", "Lisez attentivement avant de répondre", "Не торопитесь, прочитайте варианты", "誤操作防止のため少し確認してから回答してください", "오터치 방지: 보기를 확인한 뒤 답하세요", "Lee con atención antes de responder", "يرجى القراءة بتمعن قبل الإجابة")
    _add(T, "st_fb_need_input", "请输入拼写，或点「跳过」", "請輸入拼寫，或點「跳過」", "Please type your answer or click Skip", "Bitte Antwort eintippen oder Überspringen wählen", "Tapez votre réponse ou cliquez sur Passer", "Введите ответ или нажмите «Пропустить»", "スペルを入力するか「スキップ」を押してください", "철자를 입력하거나 건너뛰기를 누르세요", "Escribe tu respuesta o pulsa Omitir", "أدخل التهجئة أو اضغط تخطي")
    _add(T, "st_fb_no_paste", "测试模式禁止粘贴，请手动拼写", "測試模式禁止貼上，請手動拼寫", "Pasting is disabled during tests — please type manually", "Einfügen im Test deaktiviert – bitte manuell tippen", "Le collage est désactivé pendant les tests", "Вставка в тесте отключена — введите вручную", "テスト中は貼り付けできません。手動で入力してください", "테스트 중에는 붙여넣기가 제한됩니다. 직접 입력해 주세요", "Pegar está desactivado en tests — escribe manualmente", "اللصق معطل أثناء الاختبار — اكتب يدويًا")
    _add(T, "st_fb_pick_key", "请先按 1~4 选择答案，或按 0 跳过", "請先按 1~4 選擇答案，或按 0 跳過", "Press 1–4 to choose, or 0 to skip", "Drücken Sie 1–4 zur Auswahl oder 0 zum Überspringen", "Appuyez sur 1–4 pour choisir ou 0 pour passer", "Нажмите 1–4 для выбора или 0 для пропуска", "1〜4 で選択、または 0 でスキップしてください", "1~4 키로 선택하거나 0으로 건너뛰세요", "Pulsa 1–4 para elegir o 0 para omitir", "اضغط 1–4 للاختيار أو 0 للتخطي")
    _add(T, "st_fb_esc_warn", "正在作答中：2.5 秒内再按一次 Esc 退出，或点击「提前交卷」", "正在作答中：2.5 秒內再按一次 Esc 退出，或點擊「提前交卷」", "Test in progress: press Esc again within 2.5s to exit, or click Finish Early", "Test läuft: Esc erneut drücken zum Abbrechen oder vorzeitig abgeben", "Test en cours : appuyez encore sur Échap pour quitter", "Тест идёт: нажмите Esc ещё раз для выхода", "テスト中：2.5秒以内にもう一度 Esc で終了、または途中提出", "진행 중: 2.5초 내 Esc를 한 번 더 누르거나 조기 제출을 누르세요", "En curso: pulsa Esc de nuevo para salir o Entregar ya", "الاختبار جارٍ: اضغط Esc مجددًا للخروج")

    # Self-Test Page 2 Report
    _add(T, "st_rep_done", "自测完成", "自測完成", "Test Complete", "Test abgeschlossen", "Test terminé", "Тест завершён", "テスト完了", "테스트 완료", "Test completado", "اكتمل الاختبار")
    _add(T, "st_rep_title", "{kind} · 成绩报告", "{kind} · 成績報告", "{kind} · Results", "{kind} · Ergebnis", "{kind} · Résultats", "{kind} · Отчёт", "{kind} · 成績レポート", "{kind} · 성적 보고서", "{kind} · Resultados", "{kind} · التقرير")
    _add(T, "st_rep_tier_hdr", "各词频阶梯掌握度", "各詞頻階梯掌握度", "Mastery by Frequency Tier", "Beherrschung je Stufe", "Maîtrise par palier", "Освоение по уровням", "語彙レベル別習熟度", "빈도 단계별 숙련도", "Dominio por nivel", "الإتقان حسب المستوى")
    _add(T, "st_rep_wrong_hdr", "答错 / 待巩固词汇", "答錯 / 待鞏固詞彙", "Missed / Skipped Words", "Fehler / Übersprungen", "Mots ratés / passés", "Ошибки / Пропуски", "誤答・スキップ単語", "오답 / 건너뛴 단어", "Errores / Omitidas", "الأخطاء / المتخطاة")
    _add(T, "st_rep_wrong_cnt", "答错 / 跳过词汇（{n} 个）", "答錯 / 跳過詞彙（{n} 個）", "Missed / Skipped Words ({n})", "Fehler / Übersprungen ({n})", "Mots ratés / passés ({n})", "Ошибки / Пропуски ({n})", "誤答・スキップ単語（{n} 語）", "오답 / 건너뛴 단어 ({n}개)", "Errores / Omitidas ({n})", "الأخطاء / المتخطاة ({n})")
    _add(T, "st_rep_perfect_t", "全对零失误", "全對零失誤", "Flawless 100%!", "Fehlerfrei!", "Sans faute !", "Безупречно!", "全問正解！", "전 문항 정답!", "¡Perfecto, sin fallos!", "إجابات صحيحة 100%!")
    _add(T, "st_rep_perfect_d", "本次全部答对。隔几天再试一次，看看还能记住多少。", "本次全部答對。隔幾天再試一次，看看還能記住多少。", "Every single tested word was answered accurately!", "Alle geprüften Wörter wurden sicher beherrscht.", "Tous les mots testés ont été parfaitement maîtrisés.", "Все проверенные слова освоены без единой ошибки.", "出題された全単語を完璧に習得できています。", "출제된 모든 단어를 완벽하게 맞혔습니다.", "Dominaste todas las palabras evaluadas sin errores.", "أتقنت جميع الكلمات المختبرة دون أي خطأ.")
    _add(T, "st_rep_trap_tag", "  [陷阱题误选·已加复习权重]", "  [陷阱題誤選·已加複習權重]", "  [Trap missed · boosted]", "  [Falle verfehlt · priorisiert]", "  [Piège raté · priorisé]", "  [Ловушка · приоритет]", "  [罠誤答・復習優先]", "  [함정 오답·복습 가중]", "  [Trampa fallada · priorizada]", "  [فخ خاطئ · أولوية]")
    _add(T, "st_rep_unrec", "未满 {m} 题 · 仅作练习未入档", "未滿 {m} 題 · 僅作練習未入檔", "Under {m} items · Practice only (unrecorded)", "Unter {m} Fragen · Nicht gewertet", "Moins de {m} Q · Non archivé", "Меньше {m} вопр. · Не в архиве", "{m} 問未満・練習扱い（記録外）", "{m}문항 미만 · 기록 미반영", "Menos de {m} preg. · Sin archivar", "أقل من {m} · تدريب غير مسجل")
    _add(T, "st_rep_new_hi_v", "刷新个人词汇量新高", "刷新個人詞彙量新高", "New Personal Vocab Record!", "Neuer Wortschatz-Rekord!", "Nouveau record de vocabulaire !", "Новый рекорд словаря!", "自己ベスト語彙数を更新！", "개인 최고 어휘량 경신!", "¡Nuevo récord de vocabulario!", "رقم قياسي جديد للمفردات!")
    _add(T, "st_rep_new_hi_s", "刷新同项最高分", "刷新同項最高分", "New Personal Best!", "Neuer Bestwert!", "Nouveau record !", "Новый рекорд!", "自己最高スコア更新！", "개인 최고 점수 경신!", "¡Nueva mejor puntuación!", "أعلى درجة جديدة!")
    _add(T, "st_rep_first_base", "首次词汇基线", "首次詞彙基線", "First Vocab Baseline", "Erste Basislinie", "Première référence", "Базовый замер", "初回ベースライン", "첫 기준선 기록", "Primera referencia", "القياس الأساسي الأول")
    _add(T, "st_rep_kpi_est", "估算词汇量", "估算詞彙量", "Est. Vocabulary", "Gesch. Wortschatz", "Vocabulaire estimé", "Оценка словаря", "推定語彙数", "추정 어휘량", "Vocabulario est.", "المفردات المقدرة")
    _add(T, "st_rep_kpi_rate", "目标达标率", "目標達標率", "Goal Progress", "Zielquote", "Objectif atteint", "Выполнение цели", "目標達成率", "목표 달성률", "Avance objetivo", "نسبة الهدف")
    _add(T, "st_rep_kpi_delta", "对比上次变化", "對比上次變化", "vs. Last Run", "ggü. letztem", "vs précédent", "К прошлому", "前回比", "이전 대비", "vs. anterior", "عن السابق")
    _add(T, "st_rep_kpi_right", "答对题数", "答對題數", "Correct", "Richtig", "Correctes", "Верно", "正解数", "정답 수", "Aciertos", "الصحيحة")
    _add(T, "st_rep_kpi_score", "本次评分", "本次評分", "Score", "Punktzahl", "Score", "Оценка", "スコア", "점수", "Puntuación", "النتيجة")
    _add(T, "st_rep_kpi_exam", "考试评分", "考試評分", "Exam Score", "Prüfung", "Note examen", "Экзамен", "試験スコア", "시험 점수", "Nota examen", "درجة الامتحان")
    _add(T, "st_rep_kpi_best", "个人最高", "個人最高", "Personal Best", "Bestwert", "Record", "Рекорд", "自己ベスト", "개인 최고", "Récord", "الأفضل")
    _add(T, "st_rep_kpi_ref", "未入档参考", "未入檔參考", "Practice Ref.", "Referenz", "Référence", "Справочно", "参考値", "참고용", "Referencia", "مرجعي")
    _add(T, "st_rep_fb_pre", "算法反馈：", "演算法反饋：", "Feedback: ", "Feedback: ", "Analyse : ", "Отзыв: ", "フィードバック：", "피드백: ", "Análisis: ", "تحليل: ")
    _add(T, "st_rep_trap_win", " 成功识破 {n} 道无匹配陷阱题（已额外加分）。", " 成功識破 {n} 道無匹配陷阱題（已額外加分）。", " Spotted {n} no-match trap(s) (+bonus).", " {n} Falle(n) richtig erkannt (+Bonus).", " {n} piège(s) déjoué(s) (+bonus).", " Распознано ловушек: {n} (+бонус).", " 該当なし罠 {n} 問を見破りました（加点）。", " 함정 {n}문항 간파 (가산점).", " Detectaste {n} trampa(s) (+bono).", " كشفت {n} سؤال فخ (+مكافأة).")
    _add(T, "st_rep_trap_lose", " 误选了 {n} 道无匹配陷阱题（已扣分并加重明日复习）。", " 誤選了 {n} 道無匹配陷阱題（已扣分並加重明日複習）。", " Fell for {n} no-match trap(s) (penalty & boosted review).", " {n} Falle(n) verfehlt (Abzug & priorisiert).", " {n} piège(s) manqué(s) (pénalité et priorité).", " Попаданий в ловушки: {n} (штраф и приоритет).", " 罠 {n} 問を誤選（減点・明日優先復習）。", " 함정 {n}문항 오답 (감점 및 우선 복습).", " Caíste en {n} trampa(s) (penalización y prioridad).", " وقعت في {n} فخ (خصم ومراجعة مبكرة).")
    _add(T, "st_rep_fast_warn", "（检测到多题作答过快，建议下次放慢核对以保证评估准确）", "（偵測到多題作答過快，建議下次放慢核對以保證評估準確）", " (Fast answering detected — slow down slightly for accurate scoring.)", " (Sehr schnelles Tippen erkannt – langsamer für genaue Bewertung.)", " (Réponses très rapides — prenez un instant pour la précision.)", " (Обнаружены слишком быстрые ответы — проверяйте внимательнее.)", "（回答が非常に速い問題がありました。精度のため少し落ち着いてご確認ください）", " (매우 빠른 응답이 감지됨 — 정확한 평가를 위해 천천히 확인하세요)", " (Respuestas muy rápidas — tómate un segundo para mayor precisión.)", " (رُصدت إجابات سريعة جدًا — تمهل قليلاً لدقة التقييم.)")
    _add(T, "st_rep_profile_line", "实时能力画像：综合 {c}%（阅读 {r}% · 听说 {l}% · 拼写 {s}%）", "即時能力畫像：綜合 {c}%（閱讀 {r}% · 聽說 {l}% · 拼寫 {s}%）", "Live 3D Profile: Overall {c}% (Read {r}% · Listen {l}% · Spell {s}%)", "Live-Profil: Gesamt {c}% (Lesen {r}% · Hören {l}% · Schreiben {s}%)", "Profil 3D : Global {c} % (Lect. {r} % · Écoute {l} % · Ortho. {s} %)", "3D-профиль: Общий {c}% (Чт. {r}% · Аудио {l}% · Письмо {s}%)", "3次元習熟度：総合 {c}%（読解 {r}% · 聴解 {l}% · 綴り {s}%）", "실시간 능력: 종합 {c}% (읽기 {r}% · 듣기 {l}% · 철자 {s}%)", "Perfil 3D: Global {c}% (Lect. {r}% · Esc. {l}% · Ort. {s}%)", "الملف الثلاثي: العام {c}% (قراءة {r}% · استماع {l}% · تهجئة {s}%)")
    _add(T, "st_chk_tag_err", "关闭时加入错词本 ({n})", "關閉時加入錯詞本 ({n})", "Add missed to Mistakes on close ({n})", "Fehler beim Schließen markieren ({n})", "Ajouter aux erreurs ({n})", "Добавить в ошибки ({n})", "閉じるとき苦手登録 ({n})", "닫을 때 오답노트 추가 ({n})", "Añadir a errores ({n})", "إضافة للأخطاء ({n})")
    _add(T, "st_chk_tom_rev", "关闭时加入明日复习计划 ({n})", "關閉時加入明日複習計畫 ({n})", "Schedule for tomorrow on close ({n})", "Für morgen einplanen ({n})", "Planifier pour demain ({n})", "Назначить на завтра ({n})", "閉じるとき明日復習へ ({n})", "닫을 때 내일 복습 추가 ({n})", "Programar para mañana ({n})", "جدولة للغد ({n})")
    _add(T, "st_chk_grad", "移出本次答对的词 ({n})", "移出本次答對的詞 ({n})", "Remove correct answers from Mistakes ({n})", "Gemeisterte entfernen ({n})", "Retirer les acquis ({n})", "Убрать освоенные ({n})", "習得済みを解除 ({n})", "마스터 단어 해제 ({n})", "Quitar dominadas ({n})", "إزالة المتقنة ({n})")
    _add(T, "st_chk_save_new", "生词收入「{deck}」({n})", "生詞收入「{deck}」({n})", 'Save new words to "{deck}" ({n})', 'Neue Wörter in „{deck}“ ({n})', 'Ajouter à « {deck} » ({n})', 'Сохранить в «{deck}» ({n})', "「{deck}」へ追加 ({n})", "'{deck}'에 새 단어 저장 ({n})", 'Guardar en «{deck}» ({n})', 'حفظ في «{deck}» ({n})')
    _add(T, "st_note_exam_force", "正式考试结果会强制计入三维掌握度；取消勾选仅跳过错词本或明日复习计划", "正式考試結果會強制計入三維掌握度；取消勾選僅跳過錯詞本或明日複習計畫", "Formal exam scores always update 3D mastery; unchecking only skips Mistake Book / tomorrow review.", "Prüfungsergebnisse fließen immer ins 3D-Profil ein.", "Les examens mettent toujours à jour le profil 3D.", "Результаты экзамена всегда учитываются в 3D-профиле.", "正式試験の結果は常に3次元習熟度へ反映されます。", "정식 시험 결과는 항상 3차원 숙련도에 반영됩니다.", "Los exámenes siempre actualizan el perfil 3D.", "تُحدّث نتائج الامتحان الملف الثلاثي دائمًا.")
    _add(T, "st_note_quiz_opt", "默认关闭时计入并更新掌握度；若两项都取消勾选，则仅作纯测试不产生任何影响", "預設關閉時計入並更新掌握度；若兩項都取消勾選，則僅作純測試不產生任何影響", "Updates mastery on close by default; uncheck both for a no-impact practice run.", "Aktualisiert standardmäßig beim Schließen; ohne Haken reiner Übungslauf.", "Met à jour la maîtrise à la fermeture ; décochez tout pour un test neutre.", "Обновляет профиль при закрытии; снимите обе галочки для нейтрального теста.", "既定では閉じた際に習熟度を更新します（両方オフで影響なしの純練習）。", "기본은 닫을 때 숙련도 반영 (모두 해제 시 순수 연습).", "Actualiza dominio al cerrar; desmarca ambas para práctica neutra.", "يُحدّث الإتقان عند الإغلاق؛ أزل التحديد للتدريب المحايد.")
    _add(T, "st_btn_back_center", "返回自测中心", "返回自測中心", "Back to Hub", "Zur Übersicht", "Retour au centre", "К выбору теста", "テスト一覧へ", "테스트 홈으로", "Volver al centro", "العودة للمركز")
    _add(T, "st_btn_done_close", "完成关闭", "完成關閉", "Done & Close", "Fertig", "Terminer", "Готово", "完了して閉じる", "완료 및 닫기", "Listo y cerrar", "إنهاء وإغلاق")
    _add(T, "st_empty_studied", "还没有已学过的词卡，先背几个新词再来抽测", "還沒有已學過的詞卡，先背幾個新詞再來抽測", "No studied cards yet — study a few words first", "Noch keine gelernten Karten vorhanden", "Aucune carte étudiée pour le moment", "Пока нет изученных карточек", "学習済みカードがありません。先にいくつか学習しましょう", "아직 학습한 카드가 없습니다", "Aún no hay tarjetas estudiadas", "لا توجد بطاقات مدروسة بعد")
    _add(T, "st_empty_mistakes", "错词本当前是空的，继续保持", "錯詞本目前是空的，繼續保持", "Your Mistake Book is empty — great job!", "Das Fehlerbuch ist leer – weiter so!", "Votre carnet d'erreurs est vide, bravo !", "Книга ошибок пуста — отлично!", "苦手リストは空です。素晴らしい！", "오답노트가 비어 있습니다!", "Tu cuaderno de errores está vacío", "دفتر الأخطاء فارغ حاليًا")
    _add(T, "st_empty_deck", "当前选定词库下没有可用词卡", "目前選定詞庫下沒有可用詞卡", "No usable cards in the selected deck", "Keine nutzbaren Karten in diesem Stapel", "Aucune carte utilisable dans ce paquet", "В выбранной колоде нет подходящих карточек", "選択したデッキに利用可能なカードがありません", "선택한 단어장에 사용 가능한 카드가 없습니다", "No hay tarjetas disponibles en este mazo", "لا توجد بطاقات متاحة في المجموعة المحددة")
    _add(T, "st_empty_generic", "暂无可用题目", "暫無可用題目", "No questions available", "Keine Fragen verfügbar", "Aucune question disponible", "Нет доступных вопросов", "出題できる問題がありません", "사용 가능한 문항이 없습니다", "No hay preguntas disponibles", "لا توجد أسئلة متاحة")
    _add(T, "st_toast_pure", "本次自测未计入错词本、复习计划与掌握度（纯练习模式）", "本次自測未計入錯詞本、複習計畫與掌握度（純練習模式）", "Practice only — no changes made to Mistakes, schedule, or mastery", "Nur Übung – keine Änderungen vorgenommen", "Pratique libre — aucune modification appliquée", "Чистая практика — данные не изменены", "純練習として終了しました（データ未変更）", "순수 연습으로 종료됨 (데이터 미변경)", "Solo práctica — sin cambios aplicados", "تدريب فقط — لم تتغير البيانات")
    _add(T, "st_toast_exam_only", "正式考试结果已强制计入三维掌握度（未加入错词本与明日复习）", "正式考試結果已強制計入三維掌握度（未加入錯詞本與明日複習）", "Exam result recorded to 3D mastery (Mistakes & tomorrow review skipped)", "Prüfungsergebnis im 3D-Profil gespeichert", "Résultat d'examen enregistré dans le profil 3D", "Результат экзамена учтён в 3D-профиле", "試験結果を3次元習熟度に記録しました", "시험 결과가 3차원 숙련도에 반영되었습니다", "Resultado del examen guardado en el perfil 3D", "تم تسجيل نتيجة الامتحان في الملف الثلاثي")
    _add(T, "st_toast_applied", "已处理 {n} 个错词（已计入掌握度）", "已處理 {n} 個錯詞（已計入掌握度）", "Updated {n} missed words & recorded mastery", "{n} Fehler aktualisiert & Profil gespeichert", "{n} erreurs traitées et maîtrise mise à jour", "Обработано ошибок: {n} (профиль обновлён)", "誤答 {n} 語を処理し習熟度を更新しました", "오답 {n}단어 반영 및 숙련도 업데이트 완료", "{n} errores actualizados y dominio guardado", "تمت معالجة {n} أخطاء وتحديث الإتقان")
    _add(T, "st_toast_grad", "已从错词本移出 {n} 个本次答对的词", "已從錯詞本移出 {n} 個本次答對的詞", "Removed {n} correctly answered words from Mistakes", "{n} gemeisterte Wörter entfernt", "{n} mots acquis retirés des erreurs", "Убрано из ошибок: {n}", "習得済みの {n} 語を苦手リストから解除しました", "마스터한 {n}단어를 오답노트에서 제거했습니다", "{n} palabras dominadas quitadas de errores", "أُزيلت {n} كلمات متقنة من الأخطاء")
    _add(T, "st_toast_saved_new", "已收进「{deck}」{n} 个新词", "已收進「{deck}」{n} 個新詞", 'Saved {n} new words to "{deck}"', '{n} neue Wörter in „{deck}“ gespeichert', '{n} nouveaux mots ajoutés à « {deck} »', 'Сохранено {n} новых слов в «{deck}»', "「{deck}」に {n} 語を追加しました", "'{deck}'에 새 단어 {n}개 저장됨", '{n} palabras guardadas en «{deck}»', 'تم حفظ {n} كلمات جديدة في «{deck}»')

    # ---- Web Assets / Reviewer / Updater / TTS ----
    _add(T, "wa_cloze_btn", "📝 查看挖空例句", "📝 檢視挖空例句", "📝 Show Cloze Sentence", "📝 Lückensatz zeigen", "📝 Voir phrase à trous", "📝 Пример с пропуском", "📝 穴埋め例文を見る", "📝 빈칸 예문 보기", "📝 Ver frase con hueco", "📝 عرض جملة المثال")
    _add(T, "wa_replay_tip", "点击重播发音", "點擊重播發音", "Click to replay audio", "Zum Wiederholen klicken", "Cliquer pour réécouter", "Нажмите для повтора", "クリックで音声再再生", "클릭하여 다시 듣기", "Clic para repetir audio", "انقر لإعادة النطق")
    _add(T, "wa_online_audio", "在线发音", "線上發音", "Online audio", "Online-Audio", "Audio en ligne", "Онлайн-озвучка", "オンライン音声", "온라인 발음", "Audio en línea", "صوت عبر الإنترنت")
    _add(T, "wa_tts_natural", "🎙 自然朗读", "🎙 自然朗讀", "🎙 Natural Voice", "🎙 Natürliche Stimme", "🎙 Voix naturelle", "🎙 Естественная озвучка", "🎙 自然音声", "🎙 자연 발음", "🎙 Voz natural", "🎙 نطق طبيعي")
    _add(T, "wa_tts_us", "🎙 自然美音", "🎙 自然美音", "🎙 Natural US Voice", "🎙 Natürliche US-Stimme", "🎙 Voix US naturelle", "🎙 Естественный US", "🎙 自然な米国発音", "🎙 자연 미국 발음", "🎙 Voz US natural", "🎙 نطق أمريكي طبيعي")
    _add(T, "wa_tts_tip", "联网生成自然语音并本地缓存", "聯網生成自然語音並本機快取", "Generate & cache natural online voice", "Natürliche Stimme laden & cachen", "Générer et mettre en cache l'audio", "Загрузить и кешировать озвучку", "自然音声を生成してローカル保存", "자연 음성 생성 및 로컬 캐시", "Generar y guardar audio natural", "توليد وحفظ النطق الطبيعي")
    _add(T, "wa_sec_coll", "高频搭配", "高頻搭配", "Collocations", "Kollokationen", "Collocations", "Словосочетания", "頻出コロケーション", "자주 쓰는 연어", "Colocaciones", "التراكيب الشائعة")
    _add(T, "wa_sec_exam", "真题例句", "真題例句", "Example Sentences", "Beispielsätze", "Exemples en contexte", "Примеры", "実践例文", "기출 예문", "Oraciones de ejemplo", "أمثلة سياقية")
    _add(T, "wa_sec_mnem", "词根 / 助记", "詞根 / 助記", "Roots / Mnemonics", "Wortstamm / Merkhilfe", "Racines / Mémo", "Корни / Мнемоника", "語源・覚え方", "어원 / 암기 팁", "Raíces / Mnemotecnia", "الجذور / الحفظ")
    _add(T, "wa_sec_fam", "同根词", "同根詞", "Word Family", "Wortfamilie", "Famille de mots", "Однокоренные", "同語族", "파생어", "Familia léxica", "عائلة الكلمة")
    _add(T, "wa_sec_mean", "释义", "釋義", "Meaning", "Bedeutung", "Signification", "Значение", "意味", "뜻", "Significado", "المعنى")
    _add(T, "wa_sec_en_def", "外文释义", "外文釋義", "Definition", "Definition", "Définition", "Определение", "原語定義", "원어 정의", "Definición", "التعريف")
    _add(T, "wa_more_details", "📖 拓展详情", "📖 拓展詳情", "📖 More Details", "📖 Mehr Details", "📖 Plus de détails", "📖 Подробнее", "📖 詳細情報", "📖 추가 상세", "📖 Más detalles", "📖 مزيد من التفاصيل")
    _add(T, "wa_phrase_blind", "盲听口语短语 · 点击或按 R 重听", "盲聽口語短語 · 點擊或按 R 重聽", "Blind Listening Phrase · Click or press R to replay", "Hör-Phrase · Klicken oder R zum Wiederholen", "Écoute de phrase · Cliquez ou R pour réécouter", "Фраза на слух · Клик или R для повтора", "フレーズ聴解 · クリックまたは R で再再生", "회화 듣기 · 클릭 또는 R로 다시 듣기", "Frase en escucha · Clic o pulsa R para repetir", "عبارة استماع · انقر أو اضغط R للإعادة")
    _add(T, "wa_js_pass", "✅ 一次拼写全对！", "✅ 一次拼寫全對！", "✅ Perfect on 1st try!", "✅ Sofort richtig!", "✅ Réussi du 1er coup !", "✅ Верно с 1-й попытки!", "✅ 一発正解！", "✅ 첫 시도 정답!", "✅ ¡Perfecto al 1.er intento!", "✅ صحيح من المحاولة الأولى!")
    _add(T, "wa_js_typo", "对照上方提示，再拼一次", "對照上方提示，再拼一次", "🔁 Typo — retype once to lock it in", "🔁 Tippfehler – einmal richtig nachschreiben", "🔁 Erreur — retapez une fois pour mémoriser", "🔁 Ошибка — введите слово ещё раз правильно", "🔁 ミスあり・正しい綴りをもう一度入力", "🔁 오타 — 올바른 철자를 한 번 더 입력하세요", "🔁 Error — vuelve a escribirla para fijarla", "🔁 خطأ إملائي — أعد الكتابة للتثبيت")
    _add(T, "set_spelling_grade", "按拼写表现预选评分", "按拼寫表現預選評分", "Suggest a grade from spelling", "Bewertung nach Rechtschreibung", "Proposer une note selon l’orthographe", "Оценка по правописанию", "綴りに応じて評価を選択", "철자에 따라 평가 미리 선택", "Sugerir nota según la ortografía", "اقتراح تقييم حسب التهجئة")
    _add(T, "bar_confirm", "Enter / 空格确认高亮评分 · 1–4 直接评分", "Enter / 空格確認醒目評分 · 1–4 直接評分", "Enter / Space confirms · 1–4 to rate", "Enter / Leertaste bestätigt · 1–4 bewerten", "Entrée / Espace confirme · 1–4 pour noter", "Enter / Пробел — подтвердить · 1–4 — оценка", "Enter / 空白で確定 · 1–4 で評価", "Enter / 스페이스로 확인 · 1–4 평가", "Intro / Espacio confirma · 1–4 para valorar", "Enter / مسافة للتأكيد · 1–4 للتقييم")
    _add(T, "retry_home", "学习队列暂时不可用，点击重试", "學習佇列暫時無法使用，點擊重試", "Study queue unavailable. Retry", "Lernliste nicht verfügbar. Erneut versuchen", "File indisponible. Réessayer", "Очередь недоступна. Повторить", "学習リストを取得できません。再試行", "학습 목록을 불러올 수 없습니다. 다시 시도", "Cola no disponible. Reintentar", "قائمة الدراسة غير متاحة. أعد المحاولة")
    _add(T, "smart_single_group", "智能加练只练一个组", "智慧加練只練一組", "Limit smart extra practice to one group", "Zusatzübung auf eine Gruppe beschränken", "Limiter la séance supplémentaire à un groupe", "Только одна группа в дополнительной практике", "追加練習は1グループのみ", "추가 연습은 한 그룹만", "Limitar el refuerzo a un grupo", "مجموعة واحدة فقط في التدريب الإضافي")
    _add(T, "quick_review", "约 5 分钟 · 巩固 {n} 张", "約 5 分鐘 · 鞏固 {n} 張", "Quick review · {n} cards (~5 min)", "Kurz üben · {n} Karten (ca. 5 Min.)", "Révision express · {n} cartes (≈ 5 min)", "Повторить {n} карт (≈ 5 мин)", "約5分で復習 · {n}枚", "약 5분 복습 · {n}장", "Repaso rápido · {n} tarjetas (≈ 5 min)", "مراجعة {n} بطاقة في نحو 5 دقائق")
    _add(T, "smart_guided", "智能练习新词始终先跟打", "智慧練習新詞一律先跟打", "Always copy new words first in Smart Practice", "Neue Wörter im Smart-Modus zuerst abschreiben", "Toujours recopier les nouveaux mots en mode intelligent", "Умный режим: сначала повторять новые слова по образцу", "スマート練習の新出語は必ず見ながら入力", "스마트 연습에서 새 단어는 먼저 보고 쓰기", "Copiar primero las palabras nuevas en modo inteligente", "نسخ الكلمات الجديدة أولاً في التدريب الذكي")
    _add(T, "smart_focus", "智能练习减少题型切换", "智慧練習減少題型切換", "Reduce task changes in Smart Practice", "Weniger Aufgabenwechsel im Smart-Modus", "Limiter les changements en mode intelligent", "Реже менять задания в умном режиме", "スマート練習で出題形式の変更を減らす", "스마트 연습에서 유형 전환 줄이기", "Variar menos los ejercicios inteligentes", "تقليل تغيير نوع التمرين الذكي")
    _add(T, "smart_explore", "智能加练穿插一个后续组新词", "智慧加練穿插一個後續組新詞", "Include one later word in smart extra practice", "Ein späteres Wort in der Zusatzübung", "Inclure un mot à venir dans la séance supplémentaire", "Одно новое слово из следующих групп в дополнительной практике", "追加練習で先のグループから新出語を1つ出題", "추가 연습에 뒤 그룹 새 단어 하나 포함", "Incluir una palabra de grupos posteriores en el refuerzo", "إضافة كلمة من مجموعة لاحقة في التدريب الإضافي")
    _add(T, "spell_pending", "还没完成拼写，可以继续输入。", "還沒完成拼寫，可以繼續輸入。", "Spelling unfinished. Keep typing or reveal the answer.", "Noch nicht fertig. Du kannst weiterschreiben.", "Saisie incomplète. Vous pouvez continuer.", "Слово не дописано. Продолжайте ввод.", "入力が未完了です。続けて入力できます。", "아직 입력을 마치지 않았어요. 계속 입력하세요.", "Puedes seguir escribiendo la palabra.", "لم تكتمل التهجئة. يمكنك متابعة الكتابة.")
    _add(T, "spell_reveal", "仍看答案", "仍看答案", "Reveal anyway", "Trotzdem anzeigen", "Voir la réponse", "Показать ответ", "答えを見る", "정답 보기", "Ver respuesta", "عرض الإجابة")
    _add(T, "spell_again", "将预选「重来」", "將預選「重來」", "Again will be selected", "„Nochmal“ wird vorausgewählt", "« À revoir » sera présélectionné", "Будет выбрано «Снова»", "「もう一度」を選択", "‘다시’가 선택됩니다", "Se preseleccionará «Otra vez»", "سيتم اختيار «مجدداً»")
    _add(T, "retry_here", "再拼一次", "再拼一次", "Try again", "Noch einmal", "Réessayer", "Ещё раз", "もう一度", "다시 쓰기", "Reintentar", "حاول مجددًا")
    _add(T, "wa_js_syl", "音节：", "音節：", "Syllables: ", "Silben: ", "Syllabes : ", "Слоги: ", "音節：", "음절: ", "Sílabas: ", "المقاطع: ")
    _add(T, "wa_js_ime_warn", "⌨️ 检测到中文输入法，按 Shift 切回英文拼写更流畅", "⌨️ 偵測到中文輸入法，按 Shift 切回英文拼寫更流暢", "⌨️ IME composition active — press Shift to switch to direct typing", "⌨️ IME aktiv – Shift drücken für direkte Eingabe", "⌨️ Saisie IME active — appuyez sur Maj pour taper directement", "⌨️ Активен ввод IME — переключите раскладку для набора", "⌨️ IME入力が有効です。半角英数に切り替えると入力しやすくなります", "⌨️ IME 조합 입력 중 — 영문 입력으로 전환하세요", "⌨️ IME activo — cambia a entrada directa para escribir mejor", "⌨️ محرر IME نشط — بدّل إلى لوحة المفاتيح المباشرة")
    _add(T, "wa_js_corr_retry", "看清拼写后，按 Enter 再拼一次", "看清拼寫後，按 Enter 再拼一次", "Review the spelling, then press Enter to retry", "Schreibweise prüfen und mit Enter erneut versuchen", "Vérifiez le mot puis appuyez sur Entrée pour réessayer", "Проверьте написание и нажмите Enter для повтора", "綴りを確認して Enter でもう一度", "철자를 확인하고 Enter로 다시 쓰기", "Revisa la palabra y pulsa Intro para reintentar", "راجع التهجئة ثم اضغط Enter للمحاولة مجددًا")
    _add(T, "wa_js_corr_done", "🔁 纠错巩固完成！", "🔁 糾錯鞏固完成！", "🔁 Correction complete!", "🔁 Korrektur abgeschlossen!", "🔁 Correction terminée !", "🔁 Закрепление выполнено!", "🔁 修正練習完了！", "🔁 교정 복습 완료!", "🔁 ¡Corrección completada!", "🔁 اكتمل التصحيح!")
    _add(T, "wa_js_blind_pass", "✅ 盲拼一次全对！", "✅ 盲拼一次全對！", "✅ Blind dictation perfect!", "✅ Blinddiktat sofort richtig!", "✅ Dictée réussie du 1er coup !", "✅ Слепой диктант верен с 1-й попытки!", "✅ ブラインド入力一発正解！", "✅ 블라인드 받아쓰기 한 번에 정답!", "✅ ¡Dictado perfecto al 1.er intento!", "✅ إملاء سمعي صحيح من أول محاولة!")
    _add(T, "wa_js_blind_corr", "🔁 盲拼纠错完成！", "🔁 盲拼糾錯完成！", "🔁 Blind correction complete!", "🔁 Blinddiktat korrigiert!", "🔁 Correction de dictée terminée !", "🔁 Ошибка диктанта исправлена!", "🔁 ブラインド修正完了！", "🔁 블라인드 교정 완료!", "🔁 ¡Corrección de dictado lista!", "🔁 اكتمل تصحيح الإملاء!")
    _add(T, "wa_phrase_reveal", "查看原句", "檢視原句", "Show Sentence", "Satz anzeigen", "Voir la phrase", "Показать фразу", "原文を見る", "원문 보기", "Ver frase", "عرض الجملة")

    # ---- Extra Self-Test Report / History Micro-Strings ----
    _add(T, "st_hist_vocab_val", "约 {v} 词", "約 {v} 詞", "~{v} words", "~{v} Wörter", "~{v} mots", "~{v} слов", "約 {v} 語", "약 {v}어", "~{v} palabras", "~{v} كلمة")
    _add(T, "st_hist_vocab_sum", "词汇量 ≈{v}", "詞彙量 ≈{v}", "Vocab ~{v}", "Wortschatz ~{v}", "Vocab ~{v}", "Словарь ~{v}", "語彙 ≈{v}", "어휘 ≈{v}", "Vocab ~{v}", "المفردات ≈{v}")
    _add(T, "st_hist_score_val", "{s} 分 ({g})", "{s} 分 ({g})", "{s} ({g})", "{s} Pkt. ({g})", "{s} ({g})", "{s} б. ({g})", "{s} 点 ({g})", "{s}점 ({g})", "{s} pts ({g})", "{s} ({g})")
    _add(T, "st_rep_exam_sfx", " · 考试", " · 考試", " · Exam", " · Prüfung", " · Examen", " · Экзамен", " · 試験", " · 시험", " · Examen", " · امتحان")
    _add(T, "st_rep_exam_hi_sfx", " · 高权重考试", " · 高權重考試", " · Weighted Exam", " · Gewichtete Prüfung", " · Examen pondéré", " · Экзамен (вес)", " · 高重み試験", " · 고가중치 시험", " · Examen ponderado", " · امتحان مرجّح")
    _add(T, "st_rep_vocab_delta", "较上次 {d} 词", "較上次 {d} 詞", "{d} vs last", "{d} ggü. letztem", "{d} vs précédent", "{d} к прошлому", "前回比 {d} 語", "이전 대비 {d}어", "{d} vs anterior", "{d} عن السابق")
    _add(T, "st_rep_score_delta", "{g} · 较上次 {d} 分", "{g} · 較上次 {d} 分", "{g} · {d} vs last", "{g} · {d} Pkt.", "{g} · {d} pts", "{g} · {d} б.", "{g} · 前回比 {d} 点", "{g} · 이전 대비 {d}점", "{g} · {d} pts", "{g} · {d}")
    _add(T, "st_rep_first_score", "{g} · 首次基线", "{g} · 首次基線", "{g} · First Baseline", "{g} · Erste Basis", "{g} · 1re référence", "{g} · Первый замер", "{g} · 初回基準", "{g} · 첫 기준선", "{g} · 1.ª referencia", "{g} · القياس الأول")
    _add(T, "st_rep_kpi_score_val", "{s}分 ({g})", "{s}分 ({g})", "{s} ({g})", "{s} ({g})", "{s} ({g})", "{s} ({g})", "{s}点 ({g})", "{s}점 ({g})", "{s} ({g})", "{s} ({g})")
    _add(T, "st_rep_kpi_delta_val", "{d}分", "{d}分", "{d}", "{d}", "{d}", "{d}", "{d}点", "{d}점", "{d}", "{d}")
    _add(T, "st_rep_kpi_prev_lbl", "对比上次 ({p}分)", "對比上次 ({p}分)", "vs. Last ({p})", "ggü. letztem ({p})", "vs précédent ({p})", "К прошлому ({p})", "前回比 ({p}点)", "이전 대비 ({p}점)", "vs. anterior ({p})", "عن السابق ({p})")
    _add(T, "st_rep_kpi_best_val", "{s}分", "{s}分", "{s}", "{s}", "{s}", "{s}", "{s}点", "{s}점", "{s}", "{s}")
    _add(T, "st_rep_unrec_prefix", "（本次仅完成 {n}/{p} 题，未满 {m} 题不计入历史档案）", "（本次僅完成 {n}/{p} 題，未滿 {m} 題不計入歷史檔案）", "({n}/{p} items completed — under {m}, not archived) ", "({n}/{p} Fragen — unter {m}, nicht archiviert) ", "({n}/{p} questions — sous {m}, non archivé) ", "(Пройдено {n}/{p} — меньше {m}, без архива) ", "（{n}/{p} 問完了・{m} 問未満のため記録外）", "({n}/{p}문항 완료 — {m}문항 미만 미기록) ", "({n}/{p} preguntas — menos de {m}, sin archivar) ", "(أُكمل {n}/{p} — أقل من {m}، لم يُسجل) ")
    _add(T, "st_toast_tagged", "已将 {n} 个薄弱词标入「{tag}」", "已將 {n} 個薄弱詞標入「{tag}」", 'Tagged {n} weak words with "{tag}"', '{n} Wörter mit „{tag}“ markiert', '{n} mots marqués « {tag} »', 'Помечено {n} слов меткой «{tag}»', "弱点 {n} 語を「{tag}」に登録しました", "취약 단어 {n}개를 '{tag}'에 추가했습니다", '{n} palabras etiquetadas con «{tag}»', 'تم وسم {n} كلمات بـ «{tag}»')
    _add(T, "st_toast_tom_ok", "已把 {n} 个错词安排到明天优先复习", "已把 {n} 個錯詞安排到明天優先複習", "Scheduled {n} missed words for tomorrow's priority review", "{n} Fehler für morgen priorisiert eingeplant", "{n} erreurs programmées pour demain", "{n} ошибок назначены на завтра", "誤答 {n} 語を明日の優先復習に組み込みました", "오답 {n}단어를 내일 우선 복습으로 예약했습니다", "{n} errores programados para mañana", "تمت جدولة {n} أخطاء للمراجعة غدًا")
    _add(T, "st_toast_tom_err", "调整复习日期失败，可改用错词本特训", "調整複習日期失敗，可改用錯詞本特訓", "Could not reschedule — try Mistake Book drill instead", "Umplanung fehlgeschlagen – nutzen Sie den Fehler-Drill", "Replanification impossible — essayez le carnet d'erreurs", "Не удалось перенести дату — используйте книгу ошибок", "日程調整に失敗しました。苦手特訓をお試しください", "복습 일정 조정 실패 — 오답노트 특훈을 이용해 보세요", "No se pudo reprogramar — prueba el repaso de errores", "تعذر إعادة الجدولة — جرّب تدريب دفتر الأخطاء")

    _add(T, "upd_err_empty", "更新包内容为空", "更新包內容為空", "Update package is empty", "Update-Paket ist leer", "Le paquet de mise à jour est vide", "Пакет обновления пуст", "更新パッケージが空です", "업데이트 패키지가 비어 있습니다", "El paquete de actualización está vacío", "حزمة التحديث فارغة")
    _add(T, "upd_err_sha", "更新包 SHA256 校验失败，已中止覆盖", "更新包 SHA256 校驗失敗，已中止覆寫", "SHA256 verification failed — update aborted", "SHA256-Prüfung fehlgeschlagen – abgebrochen", "Échec de vérification SHA256 — annulé", "Ошибка проверки SHA256 — отменено", "SHA256 検証に失敗したため中止しました", "SHA256 검증 실패로 중단되었습니다", "Error de verificación SHA256 — cancelado", "فشل التحقق من SHA256 — تم الإلغاء")
    _add(T, "upd_err_zip", "更新包不是有效的 ZIP 文件：{err}", "更新包不是有效的 ZIP 檔案：{err}", "Invalid ZIP archive: {err}", "Ungültiges ZIP-Archiv: {err}", "Archive ZIP invalide : {err}", "Некорректный ZIP-архив: {err}", "無効な ZIP ファイルです：{err}", "유효한 ZIP 파일이 아닙니다: {err}", "Archivo ZIP no válido: {err}", "ملف ZIP غير صالح: {err}")
    _add(T, "upd_err_unsafe", "检测到不安全路径，已拒绝更新：{p}", "偵測到不安全路徑，已拒絕更新：{p}", "Unsafe path rejected: {p}", "Unsicherer Pfad abgelehnt: {p}", "Chemin non sûr rejeté : {p}", "Небезопасный путь отклонён: {p}", "不正なパスを拒否しました：{p}", "안전하지 않은 경로 거부됨: {p}", "Ruta insegura rechazada: {p}", "تم رفض مسار غير آمن: {p}")
    _add(T, "upd_err_no_files", "更新包中未包含有效文件", "更新包中未包含有效檔案", "No valid files found in package", "Keine gültigen Dateien im Paket", "Aucun fichier valide dans le paquet", "В пакете нет допустимых файлов", "有効なファイルが含まれていません", "패키지에 유효한 파일이 없습니다", "No hay archivos válidos en el paquete", "لا توجد ملفات صالحة في الحزمة")
    _add(T, "upd_err_syntax", "代码语法校验未通过（{f}）：{err}", "程式碼語法校驗未通過（{f}）：{err}", "Syntax check failed ({f}): {err}", "Syntaxprüfung fehlgeschlagen ({f}): {err}", "Erreur de syntaxe ({f}) : {err}", "Ошибка синтаксиса ({f}): {err}", "構文チェック失敗（{f}）：{err}", "구문 검사 실패 ({f}): {err}", "Error de sintaxis ({f}): {err}", "فشل فحص الصياغة ({f}): {err}")
    _add(T, "upd_err_no_code", "更新包中没有可应用的插件代码文件", "更新包中沒有可套用的外掛程式碼檔案", "No applicable plugin files in package", "Keine anwendbaren Plugin-Dateien enthalten", "Aucun fichier de plugin applicable", "Нет файлов плагина для обновления", "適用可能なコードが含まれていません", "적용할 플러그인 파일이 없습니다", "No hay archivos aplicables en el paquete", "لا توجد ملفات برمجية قابلة للتطبيق")
    _add(T, "upd_ok_applied", "已更新至 v{v}（共写入 {n} 个文件），重启 Antiempty Desk 后生效", "已更新至 v{v}（共寫入 {n} 個檔案），重啟 Antiempty Desk 後生效", "Updated to v{v} ({n} files written). Restart Antiempty Desk to apply.", "Auf v{v} aktualisiert ({n} Dateien). Bitte neu starten.", "Mis à jour vers v{v} ({n} fichiers). Redémarrez pour appliquer.", "Обновлено до v{v} (файлов: {n}). Перезапустите программу.", "v{v} へ更新完了（{n} ファイル）。再起動後に反映されます。", "v{v} 업데이트 완료 ({n}개 파일). 재시작 후 적용됩니다.", "Actualizado a v{v} ({n} archivos). Reinicia para aplicar.", "تم التحديث إلى v{v} ({n} ملفات). أعد التشغيل للتطبيق.")
    _add(T, "upd_err_no_url", "更新清单缺少下载链接（download_url）", "更新清單缺少下載連結（download_url）", "Update manifest missing download_url", "Manifest enthält keine download_url", "download_url manquant dans le manifeste", "В манифесте отсутствует download_url", "マニフェストに download_url がありません", "매니페스트에 download_url이 없습니다", "Falta download_url en el manifiesto", "رابط التنزيل مفقود في البيان")
    _add(T, "upd_err_dl", "下载更新包失败：{err}", "下載更新包失敗：{err}", "Download failed: {err}", "Download fehlgeschlagen: {err}", "Échec du téléchargement : {err}", "Ошибка загрузки: {err}", "ダウンロード失敗：{err}", "다운로드 실패: {err}", "Error de descarga: {err}", "فشل التنزيل: {err}")
    _add(T, "upd_err_missing", "未找到所选更新包文件", "未找到所選更新包檔案", "Selected update file not found", "Ausgewählte Datei nicht gefunden", "Fichier sélectionné introuvable", "Выбранный файл не найден", "選択した更新ファイルが見つかりません", "선택한 업데이트 파일을 찾을 수 없습니다", "Archivo de actualización no encontrado", "ملف التحديث المحدد غير موجود")
    _add(T, "upd_err_read", "读取更新包失败：{err}", "讀取更新包失敗：{err}", "Failed to read package: {err}", "Paket konnte nicht gelesen werden: {err}", "Impossible de lire le paquet : {err}", "Не удалось прочитать пакет: {err}", "パッケージ読込失敗：{err}", "패키지 읽기 실패: {err}", "Error al leer el paquete: {err}", "فشل قراءة الحزمة: {err}")
    _add(T, "audio_cache_error", "无法保存音频，请检查缓存目录权限和可用空间。", "無法儲存音訊，請檢查快取目錄權限和可用空間。", "Could not save audio. Check cache permissions and free space.", "Audio nicht gespeichert. Cache-Berechtigungen und freien Speicher prüfen.", "Enregistrement audio impossible. Vérifiez les droits du cache et l’espace libre.", "Не удалось сохранить аудио. Проверьте доступ к кэшу и свободное место.", "音声を保存できません。キャッシュの権限と空き容量を確認してください。", "오디오를 저장할 수 없습니다. 캐시 권한과 여유 공간을 확인하세요.", "No se pudo guardar el audio. Revisa los permisos de la caché y el espacio libre.", "تعذر حفظ الصوت. تحقق من أذونات مجلد التخزين المؤقت والمساحة المتاحة.")
    _add(T, "tts_offline_msg", "当前离线，请点击旁边的系统离线朗读按钮播放", "目前離線，請點擊旁邊的系統離線朗讀按鈕播放", "Currently offline — use the local pronunciation button instead", "Derzeit offline – bitte lokale Aussprache verwenden", "Hors ligne — utilisez la prononciation locale", "Нет сети — используйте локальную озвучку", "オフラインのためローカル発音をご利用ください", "오프라인 상태입니다. 로컬 발음 버튼을 이용해 주세요", "Sin conexión — usa la pronunciación local", "غير متصل — استخدم النطق المحلي")
    _add(T, "enr_scanning", "正在快速扫描词库…", "正在快速掃描詞庫…", "Scanning decks…", "Stapel werden gescannt…", "Analyse des paquets…", "Сканирование колод…", "デッキをスキャン中…", "덱 스캔 중…", "Escaneando mazos…", "جارٍ فحص المجموعات…")

    # ---- Global Multilingual Study Languages (East Asian & Arabic) & L1 Localization ----
    _add(T, "study_lang_zh", "中文", "中文", "Chinese", "Chinesisch", "Chinois", "Китайский", "中国語", "중국어", "Chino", "الصينية")
    _add(T, "study_lang_zh_short", "中文", "中文", "ZH", "ZH", "ZH", "ZH", "中国語", "중국어", "ZH", "صينية")
    _add(T, "study_lang_ja", "日语", "日語", "Japanese", "Japanisch", "Japonais", "Японский", "日本語", "일본어", "Japonés", "اليابانية")
    _add(T, "study_lang_ja_short", "日语", "日語", "JA", "JA", "JA", "JA", "日本語", "일본어", "JA", "يابانية")
    _add(T, "study_lang_ko", "韩语", "韓語", "Korean", "Koreanisch", "Coréen", "Корейский", "韓国語", "한국어", "Coreano", "الكورية")
    _add(T, "study_lang_ko_short", "韩语", "韓語", "KO", "KO", "KO", "KO", "韓国語", "한국어", "KO", "كورية")
    _add(T, "study_lang_ar", "阿拉伯语", "阿拉伯語", "Arabic", "Arabisch", "Arabe", "Арабский", "アラビア語", "아랍어", "Árabe", "العربية")
    _add(T, "study_lang_ar_short", "阿语", "阿語", "AR", "AR", "AR", "AR", "アラビア語", "아랍어", "AR", "عربية")
    _add(T, "set_study_lang_lbl", "学习语言:", "學習語言:", "Study Language:", "Lernsprache:", "Langue d'étude :", "Язык обучения:", "学習言語:", "학습 언어:", "Idioma de estudio:", "لغة التعلّم:")
    _add(T, "set_study_lang_tip", "学习语言应为你所熟练使用的语言，用以增强词库本地化和使用体验", "學習語言應為你熟練使用的語言，用以強化詞庫在地化與使用體驗", "Set your study language to one you're fluent in to improve vocabulary localization and your experience.", "Wähle als Lernsprache eine Sprache, die du fließend beherrschst, um Lokalisierung und Nutzungserlebnis des Wortschatzes zu verbessern.", "Choisissez comme langue d'étude une langue que vous maîtrisez pour améliorer la localisation du vocabulaire et votre expérience.", "Выберите языком обучения тот, которым вы свободно владеете, чтобы улучшить локализацию словаря и удобство работы.", "学習言語は、語彙のローカライズと使い勝手を高めるため、習熟している言語を設定してください。", "학습 언어는 어휘 현지화와 사용 경험을 높이기 위해 능숙하게 사용하는 언어로 설정하세요.", "Elige como idioma de estudio uno que domines para mejorar la localización del vocabulario y tu experiencia.", "اختر لغة دراسة تتقنها لتحسين توطين المفردات وتجربة الاستخدام.")
    _add(T, "enr_opt_localize", "将卡片释义与例句本地化为当前学习语言（{lname}）", "將卡片釋義與例句本地化為目前的學習語言（{lname}）", "Localize card definitions and example sentences into the current learning language ({lname})", "Kartendefinitionen und Beispielsätze in die aktuelle Lernsprache ({lname}) lokalisieren", "Localiser les définitions et exemples des cartes dans la langue d'apprentissage actuelle ({lname})", "Локализовать определения и примеры на карточках на текущий изучаемый язык ({lname})", "カードの語義と例文を現在の学習言語（{lname}）にローカライズ", "카드 뜻풀이와 예문을 현재 학습 언어({lname})로 현지화", "Localizar las definiciones y frases de ejemplo de las tarjetas al idioma de aprendizaje actual ({lname})", "توطين تعريفات البطاقات والأمثلة إلى لغة التعلم الحالية ({lname})")
    _add(T, "enr_scan_summary_loc", "共扫描 {total} 条词卡：需处理 {need} 条（缺发音 {aud} · 缺释义 {mean} · 缺例句 {ex} · 待本地化 {loc}）", "共掃描 {total} 條詞卡：需處理 {need} 條（缺發音 {aud} · 缺釋義 {mean} · 缺例句 {ex} · 待本地化 {loc}）", "Scanned {total} notes: {need} to update (missing audio {aud} · meaning {mean} · example {ex} · localize {loc})", "{total} Karten geprüft: {need} zu aktualisieren (Audio {aud} · Bedeutung {mean} · Beispiel {ex} · Übersetzen {loc})", "{total} cartes analysées : {need} à traiter (audio {aud} · sens {mean} · exemple {ex} · traduire {loc})", "Проверено {total}: к обработке {need} (аудио {aud} · перевод {mean} · пример {ex} · локализ. {loc})", "{total} 件スキャン：対象 {need} 件（音声 {aud} · 意味 {mean} · 例文 {ex} · 翻訳 {loc}）", "{total}개 스캔: {need}개 처리 필요 (음성 {aud} · 뜻 {mean} · 예문 {ex} · 번역 {loc})", "{total} tarjetas: {need} pendientes (audio {aud} · significado {mean} · ejemplo {ex} · traducir {loc})", "تم فحص {total} بطاقة: {need} للتحديث (صوت {aud} · معنى {mean} · مثال {ex} · ترجمة {loc})")
    _add(T, "enr_loc_prompt_title", "词库语言本地化提示", "詞庫語言本地化提示", "Localize Deck Meanings?", "Stapel-Bedeutungen übersetzen?", "Traduire les définitions ?", "Перевести колоды?", "デッキの意味を翻訳しますか？", "단어장 뜻을 번역할까요?", "¿Traducir significados de mazos?", "ترجمة معاني المجموعات؟")
    _add(T, "enr_loc_prompt_body", "检测到当前词库中约有 {n} 张词卡释义并非你的学习语言「{lname}」。\n是否立即打开“补全缺失音频与释义”联网翻译并存入本地缓存？", "偵測到目前詞庫中約有 {n} 張詞卡釋義並非你的學習語言「{lname}」。\n是否立即開啟「補全缺失音頻與釋義」聯網翻譯並存入本機快取？", "About {n} cards in your decks do not yet have meanings in {lname}.\nOpen Enrich & Localize now to translate them into your local cache?", "Etwa {n} Karten enthalten noch keine Bedeutungen auf {lname}.\nJetzt das Ergänzungs- und Übersetzungstool öffnen, um sie lokal zwischenzuspeichern?", "Environ {n} cartes n'ont pas encore de définitions en {lname}.\nOuvrir l'outil d'enrichissement pour les traduire dans votre cache local ?", "Около {n} карточек ещё не переведены на язык обучения ({lname}).\nОткрыть инструмент локального перевода, чтобы сохранить их в кеш?", "現在の学習言語「{lname}」の訳がまだないカードが約 {n} 枚見つかりました。\n今すぐ補完・翻訳ツールを開いてローカルキャッシュへ翻訳しますか？", "현재 학습 언어({lname}) 뜻이 아직 없는 카드가 약 {n}장 감지되었습니다.\n지금 보완/번역 도구를 열어 로컬 캐시에 번역할까요?", "Unas {n} tarjetas aún no tienen significados en {lname}.\n¿Abrir ahora la herramienta de traducción para guardarlos en la caché local?", "يوجد نحو {n} بطاقة لا تحتوي بعد على معانٍ بلغة التعلّم ({lname}).\nهل تريد فتح أداة الإكمال والترجمة الآن لحفظها في الذاكرة المحلية؟")
    _add(T, "enr_loc_prompt_go", "立即翻译词库…", "立即翻譯詞庫…", "Translate Decks Now…", "Jetzt übersetzen…", "Traduire maintenant…", "Перевести сейчас…", "今すぐ翻訳する…", "지금 번역하기…", "Traducir ahora…", "ترجمة الآن…")
    _add(T, "enr_loc_prompt_later", "稍后再说", "稍後再說", "Later", "Später", "Plus tard", "Позже", "あとで", "나중에", "Más tarde", "لاحقًا")
    _add(T, "i18n_sync_done", "已联网补全 {n} 条界面翻译并写入本地缓存", "已聯網補全 {n} 條介面翻譯並寫入本機快取", "Synced {n} missing UI translations to local cache", "{n} fehlende UI-Übersetzungen lokal gespeichert", "{n} traductions d'interface synchronisées en cache local", "Загружено недостающих переводов интерфейса: {n}", "不足していた UI 翻訳 {n} 件を同期・保存しました", "누락된 UI 번역 {n}건을 동기화하여 저장했습니다", "Se sincronizaron {n} traducciones de interfaz", "تمت مزامنة {n} ترجمة واجهة مفقودة محليًا")
    _add(T, "wa_loc_badge", "本地化释义", "本地化釋義", "Localized Gloss", "Lokale Übersetzung", "Traduction locale", "Локальный перевод", "ローカル翻訳", "로컬 번역", "Traducción local", "ترجمة محلية")

    # ---- Onboarding Reopen + Personalized Study Plan Builder ----
    _add(T, "onb_p1_reopen_ready", "✓ 您之前已同意本须知内容，可直接点击「同意并继续」查看后续配置", "✓ 您先前已同意本須知內容，可直接點擊「同意並繼續」查看後續設定", "✓ You've already agreed to this notice. Click \"Agree and Continue\" to view the remaining setup.", "✓ Sie haben diesem Hinweis bereits zugestimmt. Klicken Sie auf „Zustimmen und weiter“, um die weitere Einrichtung anzuzeigen.", "✓ Vous avez déjà accepté cet avis. Cliquez sur « Accepter et continuer » pour voir la suite de la configuration.", "✓ Вы уже приняли это уведомление. Нажмите «Принять и продолжить», чтобы перейти к дальнейшей настройке.", "✓ この注意事項にはすでに同意済みです。「同意して続行」をクリックすると、以降の設定を確認できます。", "✓ 이미 이 안내 사항에 동의하셨습니다. 「동의하고 계속」을 클릭하면 다음 설정을 확인할 수 있습니다.", "✓ Ya aceptó este aviso. Haga clic en «Aceptar y continuar» para ver el resto de la configuración.", "✓ لقد وافقت على هذا الإشعار مسبقًا. انقر على «موافقة ومتابعة» لعرض بقية الإعدادات.")
    _add(T, "onb_plan_sec", "学习目标与计划", "學習目標與計畫", "Learning Goals & Plan", "Lernziele & Plan", "Objectifs et plan d'apprentissage", "Цели и план обучения", "学習目標と計画", "학습 목표 및 계획", "Objetivos y plan de estudio", "أهداف التعلم والخطة")
    _add(T, "onb_plan_tlang_lbl", "目标语言：", "目標語言：", "Target Language:", "Zielsprache:", "Langue cible :", "Изучаемый язык:", "目標言語：", "목표 언어:", "Idioma objetivo:", "اللغة المستهدفة:")
    _add(T, "onb_plan_scene_lbl", "学习目的：", "學習目的：", "Main Goal:", "Hauptziel:", "Objectif principal :", "Главная цель:", "学習目的：", "학습 목적:", "Objetivo principal:", "الهدف الرئيسي:")
    _add(T, "onb_plan_sub_lbl", "细分方向：", "細分方向：", "Focus Area:", "Schwerpunkt:", "Spécialité :", "Направление:", "詳細分野：", "세부 분야:", "Enfoque:", "المجال الفرعي:")
    _add(T, "onb_plan_mins_lbl", "每日空闲：", "每日空閒：", "Daily Time:", "Zeit pro Tag:", "Temps / jour :", "Время в день:", "1日の時間：", "일일 학습 시간:", "Tiempo diario:", "الوقت اليومي:")
    _add(T, "onb_plan_level_lbl", "期望成果：", "期望成果：", "Target Level:", "Zielniveau:", "Niveau visé :", "Целевой уровень:", "目標レベル：", "목표 수준:", "Nivel meta:", "المستوى المستهدف:")
    _add(T, "onb_plan_date_lbl", "预期达成日：", "預期達成日：", "Target Date:", "Zieldatum:", "Date cible :", "Целевая дата:", "達成予定日：", "목표 달성일:", "Fecha objetivo:", "التاريخ المستهدف:")
    _add(T, "onb_plan_auto_date", "推荐日期", "推薦日期", "Auto Date", "Vorschlagen", "Suggérer", "Автодата", "推奨日を計算", "추천일 계산", "Sugerir fecha", "تاريخ مقترح")
    _add(T, "onb_plan_advice_title", "智能节奏建议与可行性评估", "智慧節奏建議與可行性評估", "Personalized Plan & Feasibility", "Lernempfehlung & Machbarkeit", "Conseil personnalisé et faisabilité", "Персональный совет и оценка", "おすすめペースと達成度評価", "맞춤 추천 및 달성 가능성 평가", "Consejo y viabilidad del plan", "توصية الخطة وتقييم الجدوى")
    _add(T, "onb_plan_prefs_sec", "外观与默认模式", "外觀與預設模式", "Appearance & Default Mode", "Design & Standardmodus", "Apparence et mode par défaut", "Тема и режим по умолчанию", "外観と基本モード", "외관 및 기본 학습 모드", "Apariencia y modo predeterminado", "المظهر والوضع الافتراضي")

    _add(T, "plan_sc_exam", "考试升学 / 考证", "考試升學 / 考證", "Exams & Certifications", "Prüfungen & Zertifikate", "Examens & Certifications", "Экзамены и сертификаты", "試験・資格対策", "시험·자격증 대비", "Exámenes y certificaciones", "الاختبارات والشهادات")
    _add(T, "plan_sc_work", "职场办公 / 学术", "職場辦公 / 學術", "Career, Business & Tech", "Beruf, Business & Technik", "Travail, affaires & tech", "Работа, бизнес и наука", "ビジネス・専門・学術", "직장·비즈니스·학술", "Trabajo, negocios y academia", "العمل والأعمال والأكاديمية")
    _add(T, "plan_sc_travel", "旅游出行 / 留学生活", "旅遊出行 / 留學生活", "Travel & Living Abroad", "Reisen & Leben im Ausland", "Voyage & Vie à l'étranger", "Путешествия и переезд", "旅行・海外生活", "여행·해외 생활", "Viajes y vida en el extranjero", "السفر والعيش بالخارج")
    _add(T, "plan_sc_social", "交友交流 / 口语表达", "交友交流 / 口語表達", "Socializing & Speaking", "Freunde & Konversation", "Rencontres & Conversation", "Общение и разговорная речь", "交流・会話力アップ", "교류·회화 표현", "Socializar y conversación", "التعارف والمحادثة")
    _add(T, "plan_sc_hobby", "兴趣爱好 / 影视阅读", "興趣愛好 / 影視閱讀", "Hobbies, Media & Culture", "Hobbys, Medien & Kultur", "Loisirs, médias & culture", "Хобби, фильмы и чтение", "趣味・映画・読書", "취미·영상·독서", "Aficiones, medios y lectura", "الهوايات والأفلام والقراءة")

    # Cascading sub-focus options
    _add(T, "plan_sub_exam_cet", "四六级 / 考研 / 校内考试", "四六級 / 考研 / 校內考試", "University & Entrance Exams", "Hochschul- & Aufnahmeprüfungen", "Examens universitaires", "Вузовские и вступительные", "大学入試・定期試験", "대학·편입·수능 시험", "Exámenes universitarios", "الاختبارات الجامعية")
    _add(T, "plan_sub_exam_ielts", "雅思 / 托福 / GRE / SAT", "雅思 / 托福 / GRE / SAT", "IELTS / TOEFL / GRE / SAT", "IELTS / TOEFL / GRE / SAT", "IELTS / TOEFL / GRE / SAT", "IELTS / TOEFL / GRE / SAT", "IELTS / TOEFL / GRE / SAT", "IELTS / TOEFL / GRE / SAT", "IELTS / TOEFL / GRE / SAT", "IELTS / TOEFL / GRE / SAT")
    _add(T, "plan_sub_exam_en_biz", "托业 / BEC / 剑桥英语", "多益 / BEC / 劍橋英語", "TOEIC / BEC / Cambridge", "TOEIC / BEC / Cambridge", "TOEIC / BEC / Cambridge", "TOEIC / BEC / Cambridge", "TOEIC / BEC / ケンブリッジ英検", "TOEIC / BEC / 캠브리지 영어", "TOEIC / BEC / Cambridge", "TOEIC / BEC / Cambridge")
    _add(T, "plan_sub_exam_ja_base", "JLPT N5–N3（基础与进阶）", "JLPT N5–N3（基礎與進階）", "JLPT N5–N3 (Foundation)", "JLPT N5–N3 (Grundlagen)", "JLPT N5–N3 (Bases)", "JLPT N5–N3 (Базовый)", "JLPT N5〜N3（基礎・中級）", "JLPT N5~N3 (기초·중급)", "JLPT N5–N3 (Base)", "JLPT N5–N3 (الأساسي)")
    _add(T, "plan_sub_exam_ja_adv", "JLPT N2–N1（高阶与留学）", "JLPT N2–N1（高階與留學）", "JLPT N2–N1 (Advanced)", "JLPT N2–N1 (Fortgeschritten)", "JLPT N2–N1 (Avancé)", "JLPT N2–N1 (Продвинутый)", "JLPT N2〜N1（上級・留学）", "JLPT N2~N1 (고급·유학)", "JLPT N2–N1 (Avanzado)", "JLPT N2–N1 (المتقدم)")
    _add(T, "plan_sub_exam_ja_eju", "EJU 留考 / 考研日语 / J.TEST", "EJU 留考 / 考研日語 / J.TEST", "EJU / J.TEST / Academic", "EJU / J.TEST / Studium", "EJU / J.TEST / Universitaire", "EJU / J.TEST / Академический", "EJU / J.TEST / 大学入試", "EJU / J.TEST / 대학 입시", "EJU / J.TEST / Académico", "EJU / J.TEST / أكاديمي")
    _add(T, "plan_sub_exam_ko_1", "TOPIK I（1–2 级基础）", "TOPIK I（1–2 級基礎）", "TOPIK I (Levels 1–2)", "TOPIK I (Stufen 1–2)", "TOPIK I (Niveaux 1–2)", "TOPIK I (Уровни 1–2)", "TOPIK I（1〜2 級）", "TOPIK I (1~2급 초급)", "TOPIK I (Niveles 1–2)", "TOPIK I (المستوى 1–2)")
    _add(T, "plan_sub_exam_ko_2", "TOPIK II（3–6 级进阶）", "TOPIK II（3–6 級進階）", "TOPIK II (Levels 3–6)", "TOPIK II (Stufen 3–6)", "TOPIK II (Niveaux 3–6)", "TOPIK II (Уровни 3–6)", "TOPIK II（3〜6 級）", "TOPIK II (3~6급 중·고급)", "TOPIK II (Niveles 3–6)", "TOPIK II (المستوى 3–6)")
    _add(T, "plan_sub_exam_ko_uni", "韩国留学 / 校内韩语考试", "韓國留學 / 校內韓語考試", "University / Study-in-Korea", "Studium / Uni-Prüfung", "Études / Examens univ.", "Учёба в Корее / Вуз", "韓国留学・大学試験", "한국 유학·교내 시험", "Universidad / Estudios", "الدراسة والاختبارات الجامعية")
    _add(T, "plan_sub_exam_de_goethe", "歌德证书 A1–C2", "歌德證書 A1–C2", "Goethe-Zertifikat A1–C2", "Goethe-Zertifikat A1–C2", "Goethe-Zertifikat A1–C2", "Goethe-Zertifikat A1–C2", "ゲーテ検定 A1〜C2", "괴테 인증 A1~C2", "Goethe-Zertifikat A1–C2", "Goethe-Zertifikat A1–C2")
    _add(T, "plan_sub_exam_de_daf", "TestDaF 德福 / DSH / APS", "TestDaF 德福 / DSH / APS", "TestDaF / DSH / telc", "TestDaF / DSH / telc", "TestDaF / DSH / telc", "TestDaF / DSH / telc", "TestDaF / DSH / telc", "TestDaF / DSH / telc", "TestDaF / DSH / telc", "TestDaF / DSH / telc")
    _add(T, "plan_sub_exam_de_uni", "德语专业四八级 / 校内考试", "德語專業四八級 / 校內考試", "University German Exams", "Hochschulprüfungen", "Examens universitaires", "Вузовские экзамены", "大学・専門ドイツ語試験", "대학·전공 독일어 시험", "Exámenes universitarios", "الاختبارات الجامعية")
    _add(T, "plan_sub_exam_fr_delf", "DELF / DALF（A1–C2）", "DELF / DALF（A1–C2）", "DELF / DALF (A1–C2)", "DELF / DALF (A1–C2)", "DELF / DALF (A1–C2)", "DELF / DALF (A1–C2)", "DELF / DALF（A1〜C2）", "DELF / DALF (A1~C2)", "DELF / DALF (A1–C2)", "DELF / DALF (A1–C2)")
    _add(T, "plan_sub_exam_fr_tcf", "TCF / TEF（留学与移民）", "TCF / TEF（留學與移民）", "TCF / TEF", "TCF / TEF", "TCF / TEF", "TCF / TEF", "TCF / TEF（留学・移住）", "TCF / TEF (유학·이민)", "TCF / TEF", "TCF / TEF")
    _add(T, "plan_sub_exam_fr_uni", "法语专业四八级 / 校内考试", "法語專業四八級 / 校內考試", "University French Exams", "Hochschulprüfungen", "Examens universitaires", "Вузовские экзамены", "大学・専門フランス語試験", "대학·전공 프랑스어 시험", "Exámenes universitarios", "الاختبارات الجامعية")
    _add(T, "plan_sub_exam_es_dele", "DELE / SIELE（A1–C2）", "DELE / SIELE（A1–C2）", "DELE / SIELE (A1–C2)", "DELE / SIELE (A1–C2)", "DELE / SIELE (A1–C2)", "DELE / SIELE (A1–C2)", "DELE / SIELE（A1〜C2）", "DELE / SIELE (A1~C2)", "DELE / SIELE (A1–C2)", "DELE / SIELE (A1–C2)")
    _add(T, "plan_sub_exam_es_uni", "西语专业四八级 / 校内考试", "西語專業四八級 / 校內考試", "University Spanish Exams", "Hochschulprüfungen", "Examens universitaires", "Вузовские экзамены", "大学・専門スペイン語試験", "대학·전공 스페인어 시험", "Exámenes universitarios", "الاختبارات الجامعية")
    _add(T, "plan_sub_exam_ru_trki", "ТРКИ / TORFL 俄语等级考试", "ТРКИ / TORFL 俄語等級考試", "TRKI / TORFL (A1–C2)", "TRKI / TORFL (A1–C2)", "TRKI / TORFL (A1–C2)", "ТРКИ (A1–C2)", "TRKI / TORFL（A1〜C2）", "TRKI / TORFL (A1~C2)", "TRKI / TORFL (A1–C2)", "TRKI / TORFL (A1–C2)")
    _add(T, "plan_sub_exam_ru_uni", "俄语专业四八级 / 考研俄语", "俄語專業四八級 / 考研俄語", "University Russian Exams", "Hochschulprüfungen", "Examens universitaires", "Вузовские экзамены", "大学・専門ロシア語試験", "대학·전공 러시아어 시험", "Exámenes universitarios", "الاختبارات الجامعية")
    _add(T, "plan_sub_exam_zh_base", "HSK 1–3 级（入门基础）", "HSK 1–3 級（入門基礎）", "HSK 1–3 (Beginner)", "HSK 1–3 (Grundstufe)", "HSK 1–3 (Débutant)", "HSK 1–3 (Базовый)", "HSK 1〜3 級（初級）", "HSK 1~3급 (초급)", "HSK 1–3 (Básico)", "HSK 1–3 (المبتدئ)")
    _add(T, "plan_sub_exam_zh_adv", "HSK 4–6 级 / 高等", "HSK 4–6 級 / 高等", "HSK 4–6 / Advanced", "HSK 4–6 / Oberstufe", "HSK 4–6 / Avancé", "HSK 4–6 / Продвинутый", "HSK 4〜6 級・上級", "HSK 4~6급 / 고급", "HSK 4–6 / Avanzado", "HSK 4–6 / متقدم")
    _add(T, "plan_sub_exam_zh_uni", "校内汉语 / 学术中文考试", "校內漢語 / 學術中文考試", "Academic / University Chinese", "Akademisches Chinesisch", "Chinois universitaire", "Академический китайский", "大学・学術中国語試験", "대학·학술 중국어 시험", "Chino académico", "الصينية الأكاديمية والجامعية")
    _add(T, "plan_sub_exam_ar_cert", "ALPT / 阿拉伯语能力等级考试", "ALPT / 阿拉伯語能力等級考試", "ALPT / Arabic Proficiency", "ALPT / Arabisch-Zertifikat", "ALPT / Certification arabe", "ALPT / Сертификация", "ALPT・アラビア語検定", "ALPT / 아랍어 능력시험", "ALPT / Certificación árabe", "ALPT / اختبار الكفاءة")
    _add(T, "plan_sub_exam_ar_uni", "阿拉伯语专业 / 校内考试", "阿拉伯語專業 / 校內考試", "University Arabic Exams", "Hochschulprüfungen", "Examens universitaires", "Вузовские экзамены", "大学・専門アラビア語試験", "대학·전공 아랍어 시험", "Exámenes universitarios", "الاختبارات الجامعية")
    _add(T, "plan_sub_exam_jlpt", "JLPT 日语 / TOPIK 韩语 / HSK", "JLPT 日語 / TOPIK 韓語 / HSK", "JLPT / TOPIK / HSK", "JLPT / TOPIK / HSK", "JLPT / TOPIK / HSK", "JLPT / TOPIK / HSK", "JLPT / TOPIK / HSK", "JLPT / TOPIK / HSK", "JLPT / TOPIK / HSK", "JLPT / TOPIK / HSK")
    _add(T, "plan_sub_exam_euro", "DELE / DELF / TestDaF / TRKI", "DELE / DELF / TestDaF / TRKI", "DELE / DELF / TestDaF / TRKI", "DELE / DELF / TestDaF / TRKI", "DELE / DELF / TestDaF / TRKI", "DELE / DELF / TestDaF / TRKI", "DELE / DELF / TestDaF / TRKI", "DELE / DELF / TestDaF / TRKI", "DELE / DELF / TestDaF / TRKI", "DELE / DELF / TestDaF / TRKI")
    _add(T, "plan_sub_exam_other", "其他专业考证 / 行业考试", "其他專業考證 / 行業考試", "Other Professional Exams", "Sonstige Fachprüfungen", "Autres certifications", "Другие экзамены", "その他資格試験", "기타 전문 자격시험", "Otros exámenes oficiales", "اختبارات مهنية أخرى")
    _add(T, "plan_goal_ph_tpl", "例如：{ex} / 日常词汇", "例如：{ex} / 日常詞彙", "e.g. {ex} / Daily Vocab", "z. B. {ex} / Alltagswortschatz", "ex. {ex} / Vocabulaire courant", "напр. {ex} / Базовая лексика", "例：{ex} / 日常語彙", "예: {ex} / 일상 어휘", "ej. {ex} / Vocabulario diario", "مثال: {ex} / مفردات يومية")

    _add(T, "plan_sub_work_biz", "商务邮件与跨国会议", "商務郵件與跨國會議", "Business Emails & Meetings", "Geschäftsmails & Meetings", "E-mails pro et réunions", "Деловая переписка и встречи", "ビジネスメール・会議", "비즈니스 이메일·회의", "Correos y reuniones", "رسائل واجتماعات العمل")
    _add(T, "plan_sub_work_trade", "外贸 / 跨境电商 / 客户沟通", "外貿 / 跨境電商 / 客戶溝通", "Global Trade & Clients", "Außenhandel & Kundenkontakt", "Commerce international", "ВЭД и работа с клиентами", "貿易・海外顧客対応", "무역·해외 고객 소통", "Comercio internacional", "التجارة الدولية والعملاء")
    _add(T, "plan_sub_work_tech", "IT 编程 / 工程技术文档", "IT 程式設計 / 工程技術文件", "Software & Technical Docs", "IT & Technische Doku", "IT & Documentation technique", "IT и техдокументация", "IT・技術ドキュメント", "IT·기술 문서 독해", "TI y documentación técnica", "البرمجة والوثائق التقنية")
    _add(T, "plan_sub_work_acad", "学术论文读写与科研汇报", "學術論文讀寫與科研匯報", "Academic Papers & Research", "Wissenschaft & Forschung", "Articles académiques", "Научные статьи и доклады", "学術論文・研究発表", "학술 논문·연구 발표", "Artículos académicos", "الأبحاث والأوراق العلمية")
    _add(T, "plan_sub_work_interview", "外企求职与外语面试", "外企求職與外語面試", "Job Interviews & Presentations", "Vorstellungsgespräche", "Entretiens d'embauche", "Собеседования и резюме", "外資系転職・面接対策", "외국계 취업·면접", "Entrevistas de trabajo", "مقابلات العمل والعروض")

    _add(T, "plan_sub_travel_basic", "机场 / 酒店 / 交通问路", "機場 / 飯店 / 交通問路", "Airports, Hotels & Transit", "Flughafen, Hotel & Verkehr", "Aéroport, hôtel et trajets", "Аэропорт, отель и транспорт", "空港・ホテル・交通案内", "공항·호텔·교통 길찾기", "Aeropuerto, hotel y transporte", "المطار والفنادق والمواصلات")
    _add(T, "plan_sub_travel_food", "餐厅点餐 / 购物与打卡", "餐廳點餐 / 購物與打卡", "Dining, Shopping & Sightseeing", "Essen, Einkaufen & Kultur", "Restaurants et shopping", "Рестораны и покупки", "飲食・買い物・観光", "식당 주문·쇼핑·관광", "Restaurantes y compras", "المطاعم والتسوق والسياحة")
    _add(T, "plan_sub_travel_solo", "自由行应急与深度交流", "自由行應急與深度交流", "Independent Travel & Emergencies", "Individualreisen & Notfälle", "Voyage solo et urgences", "Самостоятельные поездки", "個人旅行・トラブル対応", "자유여행·긴급 상황 대응", "Viaje libre y emergencias", "السفر الحر والطوارئ")
    _add(T, "plan_sub_travel_abroad", "海外留学 / 长期定居生活", "海外留學 / 長期定居生活", "Studying or Living Abroad", "Studium / Leben im Ausland", "Études ou vie à l'étranger", "Учёба и жизнь за рубежом", "留学・海外移住生活", "해외 유학·장기 체류", "Estudiar o vivir fuera", "الدراسة أو الإقامة بالخارج")

    _add(T, "plan_sub_social_daily", "日常寒暄与生活闲聊", "日常寒暄與生活閒聊", "Everyday Small Talk", "Alltagsgespräche", "Discussions du quotidien", "Повседневное общение", "日常会話・雑談", "일상 인사 및 스몰토크", "Charla cotidiana", "الأحاديث اليومية")
    _add(T, "plan_sub_social_friends", "结交外国朋友 / 语言交换", "結交外國朋友 / 語言交換", "Making Friends & Exchange", "Freunde finden & Tandem", "Amis internationaux & tandem", "Друзья и языковой обмен", "国際交流・言語交換", "외국인 친구·언어 교환", "Hacer amigos e intercambio", "صداقات وتبادل لغوي")
    _add(T, "plan_sub_social_speak", "地道口语表达与听力反应", "道地口語表達與聽力反應", "Natural Speaking & Listening", "Flüssiges Sprechen & Hören", "Oral naturel et écoute", "Живая речь и понимание на слух", "自然な口語とリスニング", "자연스러운 회화·청취", "Habla natural y escucha", "التحدث الطبيعي والاستماع")
    _add(T, "plan_sub_social_sns", "海外社媒 / 评论区互动", "海外社媒 / 留言區互動", "Social Media & Communities", "Social Media & Communities", "Réseaux sociaux & forums", "Соцсети и сообщества", "SNS・海外コミュニティ", "해외 SNS·커뮤니티 소통", "Redes sociales y foros", "التواصل الاجتماعي والمنتديات")

    _add(T, "plan_sub_hobby_media", "无字幕追剧 / 看电影 / 动漫", "無字幕追劇 / 看電影 / 動漫", "Movies, Series & Anime", "Filme, Serien & Anime", "Films, séries et animés", "Фильмы, сериалы и аниме", "映画・ドラマ・アニメ", "영화·드라마·애니메이션", "Películas, series y anime", "الأفلام والمسلسلات والأنمي")
    _add(T, "plan_sub_hobby_read", "原版小说 / 漫画 / 资讯阅读", "原版小說 / 漫畫 / 資訊閱讀", "Novels, Comics & News", "Romane, Comics & News", "Romans, BD et actualités", "Книги, комиксы и новости", "原書小説・漫画・ニュース", "원서 소설·만화·뉴스", "Novelas, cómics y noticias", "الروايات والقصص والأخبار")
    _add(T, "plan_sub_hobby_game", "外服游戏与玩家社区", "外服遊戲與玩家社群", "Gaming & Online Worlds", "Games & Gaming-Communities", "Jeux vidéo en VO", "Игры на языке оригинала", "海外ゲーム・攻略", "해외 게임·커뮤니티", "Videojuegos en versión original", "الألعاب ومجتمعات اللاعبين")
    _add(T, "plan_sub_hobby_music", "外语歌曲 / 播客 / 文化探索", "外語歌曲 / 播客 / 文化探索", "Music, Podcasts & Culture", "Musik, Podcasts & Kultur", "Musique, podcasts et culture", "Музыка, подкасты и культура", "音楽・ポッドキャスト・文化", "음악·팟캐스트·문화 탐구", "Música, pódcasts y cultura", "الموسيقى والبودكاست والثقافة")

    # Daily study time & outcome level
    _add(T, "plan_mins_10", "10 分钟/天（碎片轻量）", "10 分鐘/天（碎片輕量）", "10 min/day (Light)", "10 Min./Tag (Leicht)", "10 min/jour (Léger)", "10 мин/день (Лёгкий)", "10 分/日（スキマ時間）", "하루 10분 (가볍게)", "10 min/día (Ligero)", "10 دقائق/يوم (خفيف)")
    _add(T, "plan_mins_20", "20 分钟/天（稳健推荐）", "20 分鐘/天（穩健推薦）", "20 min/day (Balanced)", "20 Min./Tag (Ausgewogen)", "20 min/jour (Équilibré)", "20 мин/день (Оптимально)", "20 分/日（バランス推奨）", "하루 20분 (균형 추천)", "20 min/día (Equilibrado)", "20 دقيقة/يوم (متوازن)")
    _add(T, "plan_mins_30", "30 分钟/天（高效推进）", "30 分鐘/天（高效推進）", "30 min/day (Steady)", "30 Min./Tag (Zügig)", "30 min/jour (Soutenu)", "30 мин/день (Уверенный)", "30 分/日（しっかり推進）", "하루 30분 (꾸준한 추진)", "30 min/día (Constante)", "30 دقيقة/يوم (ثابت)")
    _add(T, "plan_mins_45", "45 分钟/天（强化提升）", "45 分鐘/天（強化提升）", "45 min/day (Intensive)", "45 Min./Tag (Intensiv)", "45 min/jour (Intensif)", "45 мин/день (Интенсив)", "45 分/日（集中強化）", "하루 45분 (집중 강화)", "45 min/día (Intensivo)", "45 دقيقة/يوم (مكثف)")
    _add(T, "plan_mins_60", "60+ 分钟/天（全力冲刺）", "60+ 分鐘/天（全力衝刺）", "60+ min/day (Sprint)", "60+ Min./Tag (Sprint)", "60+ min/jour (Sprint)", "60+ мин/день (Спринт)", "60分+/日（全力スパート）", "하루 60분+ (집중 스퍼트)", "60+ min/día (Sprint)", "60+ دقيقة/يوم (مكثف جدًا)")

    _add(T, "plan_lvl_survival", "基础沟通（约 1,000 核心词）", "基礎溝通（約 1,000 核心詞）", "Everyday Basics (~1,000 words)", "Basis-Kommunikation (~1.000 Wörter)", "Bases courantes (~1 000 mots)", "Базовое общение (~1 000 слов)", "基礎コミュニケーション（約 1,000 語）", "기초 소통 (약 1,000단어)", "Comunicación básica (~1000 palabras)", "تواصل أساسي (~1,000 كلمة)")
    _add(T, "plan_lvl_fluent", "流利应用（约 3,000 高频词）", "流利應用（約 3,000 高頻詞）", "Fluent Usage (~3,000 words)", "Flüssige Anwendung (~3.000 Wörter)", "Usage courant (~3 000 mots)", "Уверенный уровень (~3 000 слов)", "流暢な活用（約 3,000 語）", "유창한 활용 (약 3,000단어)", "Uso fluido (~3000 palabras)", "استخدام سلس (~3,000 كلمة)")
    _add(T, "plan_lvl_pro", "深度精通（约 5,500+ 进阶词）", "深度精通（約 5,500+ 進階詞）", "Advanced Mastery (~5,500+ words)", "Hohes Niveau (~5.500+ Wörter)", "Maîtrise avancée (~5 500+ mots)", "Продвинутый уровень (~5 500+ слов)", "高度な習得（約 5,500+ 語）", "심화 마스터 (약 5,500+단어)", "Dominio avanzado (~5500+ palabras)", "إتقان متقدم (~5,500+ كلمة)")

    # Live advice & feasibility evaluation
    _add(T, "plan_eval_relaxed", "节奏从容 · 达成率极高", "節奏從容 · 達成率極高", "Comfortable Pace · High Success", "Entspanntes Tempo · Sehr realistisch", "Rythme serein · Très réaliste", "Комфортный темп · Высокий шанс", "余裕のあるペース・達成見込み高", "여유로운 페이스 · 달성률 높음", "Ritmo cómodo · Alta viabilidad", "وتيرة مريحة · احتمال نجاح عالٍ")
    _add(T, "plan_eval_balanced", "节奏均衡 · 黄金配速", "節奏均衡 · 黃金配速", "Balanced Pace · Ideal Rhythm", "Ausgewogenes Tempo · Ideal", "Rythme équilibré · Idéal", "Сбалансированный темп", "理想的なバランスペース", "균형 잡힌 이상적 페이스", "Ritmo equilibrado · Ideal", "وتيرة متوازنة ومثالية")
    _add(T, "plan_eval_tight", "时间偏紧 · 建议加时或延后日期", "時間偏緊 · 建議加時或延後日期", "Tight Schedule · Add Time or Extend Date", "Knapper Zeitplan · Mehr Zeit empfohlen", "Délai serré · Ajustez temps ou date", "Плотный график · Лучше продлить срок", "やや過密 · 時間増加か日付延長を推奨", "일정이 빠듯함 · 시간 추가/날짜 조정 권장", "Plazo ajustado · Añade tiempo o fecha", "جدول ضيق · يُنصح بزيادة الوقت أو تمديد الموعد")
    _add(T, "plan_eval_open", "按每日节奏稳步推进", "按每日節奏穩步推進", "Steady Daily Progression", "Stetiger Tagesfortschritt", "Progression quotidienne régulière", "Плавное ежедневное продвижение", "毎日のペースで着実に前進", "매일 페이스로 꾸준히 전진", "Avance diario constante", "تقدم يومي ثابت")
    _add(T, "plan_advice_body", "目标约 {target} 词，距目标日还有 {days} 天：建议每天新学约 {daily} 词（约需 {need_mins} 分钟），推荐优先使用「{mode}」模式。{tip}", "目標約 {target} 詞，距目標日還有 {days} 天：建議每天新學約 {daily} 詞（約需 {need_mins} 分鐘），推薦優先使用「{mode}」模式。{tip}", "Target ~{target} words over {days} days: aim for ~{daily} new words/day (~{need_mins} min) with {mode}. {tip}", "Ziel ~{target} Wörter in {days} Tagen: ca. {daily} neue/Tag (~{need_mins} Min.) im Modus {mode}. {tip}", "Objectif ~{target} mots en {days} jours : visez ~{daily} nouveaux/jour (~{need_mins} min) en mode {mode}. {tip}", "Цель ~{target} слов за {days} дн.: ~{daily} новых/день (~{need_mins} мин), режим «{mode}». {tip}", "目標 約 {target} 語（残り {days} 日）：1日約 {daily} 語（目安 {need_mins} 分）、おすすめは「{mode}」。{tip}", "목표 약 {target}단어 ({days}일 남음): 하루 약 {daily}단어(약 {need_mins}분), 추천 모드는 '{mode}'입니다. {tip}", "Meta ~{target} palabras en {days} días: ~{daily} nuevas/día (~{need_mins} min) con {mode}. {tip}", "الهدف ~{target} كلمة خلال {days} يومًا: نحو {daily} كلمة جديدة/يوم (~{need_mins} د) بوضع {mode}. {tip}")
    _add(T, "plan_advice_open_body", "按每天 {mins} 分钟估算，每天可稳步掌握约 {daily} 词，预计约 {days} 天达成 {target} 词目标（约 {rec_date}），推荐优先使用「{mode}」模式。", "按每天 {mins} 分鐘估算，每天可穩步掌握約 {daily} 詞，預計約 {days} 天達成 {target} 詞目標（約 {rec_date}），推薦優先使用「{mode}」模式。", "At {mins} min/day you can learn ~{daily} new words/day and reach ~{target} words in ~{days} days (around {rec_date}). Recommended mode: {mode}.", "Mit {mins} Min./Tag schaffen Sie ~{daily} neue Wörter/Tag und erreichen ~{target} Wörter in ~{days} Tagen (ca. {rec_date}). Empfohlen: {mode}.", "À {mins} min/jour, comptez ~{daily} nouveaux mots/jour pour atteindre ~{target} mots en ~{days} jours (vers le {rec_date}). Mode conseillé : {mode}.", "При {mins} мин/день: ~{daily} новых слов/день, цель ~{target} слов за ~{days} дн. (к {rec_date}). Режим: «{mode}».", "1日 {mins} 分なら毎日約 {daily} 語ペースで、約 {days} 日後（{rec_date} 頃）に {target} 語達成見込み。おすすめ：「{mode}」。", "하루 {mins}분 기준 일 약 {daily}단어 학습으로 약 {days}일({rec_date}경) 내 {target}단어 달성 예상. 추천 모드: '{mode}'.", "Con {mins} min/día aprenderás ~{daily} palabras/día y llegarás a ~{target} en ~{days} días (hacia {rec_date}). Modo sugerido: {mode}.", "بمعدل {mins} دقيقة/يوم ستتقن ~{daily} كلمة/يوم وتصل إلى ~{target} كلمة خلال ~{days} يومًا (قرب {rec_date}). الوضع المقترح: {mode}.")
    _add(T, "plan_tip_ok", "保持 FSRS 每日复习即可轻松消化，每周可留 1 天轻松日防倦怠。", "保持 FSRS 每日複習即可輕鬆消化，每週可留 1 天輕鬆日防倦怠。", "Daily FSRS reviews will keep retention high with comfortable breathing room.", "Tägliche FSRS-Wiederholungen halten das Wissen entspannt frisch.", "Les révisions FSRS quotidiennes assureront une mémorisation durable.", "Ежедневные повторы FSRS обеспечат комфортное усвоение без перегрузки.", "毎日の FSRS 復習で無理なく定着できます。", "매일 FSRS 복습으로 부담 없이 탄탄하게 정착시킬 수 있습니다.", "Los repasos diarios de FSRS fijarán el vocabulario sin sobrecarga.", "المراجعة اليومية بـ FSRS تضمن ترسيخًا مريحًا دون إرهاق.")
    _add(T, "plan_tip_tight", "当前每日所需时间高于你的空闲时长，可点「推荐日期」拉长周期或适当提高每日时长。", "目前每日所需時間高於你的空閒時長，可點「推薦日期」拉長週期或適當提高每日時長。", "Required daily pace exceeds your free time — click Auto Date or increase daily minutes.", "Der Bedarf liegt über Ihrer freien Zeit – nutzen Sie „Vorschlagen“ oder mehr Zeit.", "Le rythme dépasse votre temps libre — cliquez sur Suggérer ou augmentez la durée.", "Темп выше вашего свободного времени — нажмите «Автодата» или увеличьте время.", "必要時間が空き時間を上回っています。「推奨日を計算」か時間調整をおすすめします。", "필요 시간이 여유 시간보다 많습니다. '추천일 계산'을 누르거나 일일 시간을 늘려보세요.", "El ritmo supera tu tiempo libre — pulsa Sugerir fecha o añade tiempo diario.", "الوتيرة المطلوبة تتجاوز وقتك المتاح — اضغط «تاريخ مقترح» أو زد وقتك اليومي.")

    # ---- Universal Deck Format Converter & Smart Import ----
    _add(T, "conv_dlg_title", "词库格式转换工具", "詞庫格式轉換工具", "Deck Format Converter", "Stapel-Formatkonverter", "Convertisseur de paquets", "Конвертер форматов колод", "単語帳フォーマット変換", "단어장 형식 변환기", "Conversor de formatos", "محوّل صيغ المجموعات")
    _add(T, "conv_dlg_sub", "自动识别 Excel (.xlsx) / CSV / TSV / TXT / Word (.docx) / PDF / Markdown / Quizlet / 墨墨 / 欧路 / 有道 XML / JSON / 含音视频 ZIP，一键预览并导入或导出为 .apkg。", "自動識別 Excel (.xlsx) / CSV / TSV / TXT / Word (.docx) / PDF / Markdown / Quizlet / 墨墨 / 歐路 / 有道 XML / JSON / 含音視訊 ZIP，一鍵預覽並匯入或匯出為 .apkg。", "Auto-detects Excel (.xlsx), CSV, TSV, TXT, Word (.docx), PDF, Markdown, Quizlet, Youdao XML, JSON & ZIP media bundles — preview, import directly, or export as .apkg.", "Erkennt Excel (.xlsx), CSV, TSV, TXT, Word (.docx), PDF, Markdown, Quizlet, XML, JSON & ZIP-Pakete – Vorschau, Direktimport oder .apkg-Export.", "Détecte Excel (.xlsx), CSV, TSV, TXT, Word (.docx), PDF, Markdown, Quizlet, XML, JSON et ZIP — prévisualisez, importez ou exportez en .apkg.", "Автоопределение Excel (.xlsx), CSV, TSV, TXT, Word (.docx), PDF, Markdown, Quizlet, XML, JSON и ZIP — предпросмотр, импорт или экспорт в .apkg.", "Excel (.xlsx)・CSV・TSV・TXT・Word (.docx)・PDF・Markdown・JSON・XML・ZIP を自動判別して直接取込または .apkg 出力します。", "Excel (.xlsx)·CSV·TSV·TXT·Word (.docx)·PDF·Markdown·JSON·XML·ZIP을 자동 인식해 바로 가져오거나 .apkg로 변환합니다.", "Detecta Excel (.xlsx), CSV, TSV, TXT, Word (.docx), PDF, Markdown, Quizlet, XML, JSON y ZIP — previsualiza, importa o exporta a .apkg.", "يتعرف تلقائيًا على Excel وCSV وTSV وTXT وWord وPDF وMarkdown وJSON وXML وZIP للمعاينة والاستيراد المباشر أو التصدير كـ .apkg.")
    _add(T, "conv_path_ph", "选择任意外部词库文件 (.xlsx / .csv / .txt / .docx / .pdf / .md / .json / .xml / .zip)…", "選擇任意外部詞庫檔案 (.xlsx / .csv / .txt / .docx / .pdf / .md / .json / .xml / .zip)…", "Select a deck file (.xlsx / .csv / .txt / .docx / .pdf / .md / .json / .xml / .zip)…", "Datei wählen (.xlsx / .csv / .txt / .docx / .pdf / .md / .json / .xml / .zip)…", "Choisir un fichier (.xlsx / .csv / .txt / .docx / .pdf / .md / .json / .xml / .zip)…", "Выберите файл (.xlsx / .csv / .txt / .docx / .pdf / .md / .json / .xml / .zip)…", "変換元の詞庫ファイルを選択（.xlsx / .csv / .txt / .docx / .pdf / .md / .json / .xml / .zip）…", "변환할 파일 선택 (.xlsx / .csv / .txt / .docx / .pdf / .md / .json / .xml / .zip)…", "Selecciona un archivo (.xlsx / .csv / .txt / .docx / .pdf / .md / .json / .xml / .zip)…", "اختر ملفًا (.xlsx / .csv / .txt / .docx / .pdf / .md / .json / .xml / .zip)…")
    _add(T, "conv_btn_pick", "选择文件…", "選擇檔案…", "Choose File…", "Datei wählen…", "Choisir un fichier…", "Выбрать файл…", "ファイル選択…", "파일 선택…", "Elegir archivo…", "اختر ملفًا…")
    _add(T, "conv_deck_lbl", "目标词库名：", "目標詞庫名：", "Deck Name:", "Stapelname:", "Nom du paquet :", "Название колоды:", "出力デッキ名：", "대상 덱 이름:", "Nombre del mazo:", "اسم المجموعة:")
    _add(T, "conv_deck_ph", "输入导入或导出后的词库名称", "輸入匯入或匯出後的詞庫名稱", "Enter target deck name", "Ziel-Stapelnamen eingeben", "Nom du paquet cible", "Введите название колоды", "作成するデッキ名を入力", "생성할 단어장 이름 입력", "Nombre del mazo de destino", "أدخل اسم المجموعة المستهدفة")
    _add(T, "conv_swap_cb", "将释义放在正面，单词放在背面", "將釋義放在正面，單詞放在背面", "Swap Front / Back", "Vorder-/Rückseite tauschen", "Inverser recto/verso", "Поменять стороны", "表裏を入れ替え", "앞면/뒷면 바꾸기", "Invertir frente/reverso", "تبديل الوجهين")
    _add(T, "conv_status_idle", "支持自动识别格式与编码；导入纯词表后还可自动联网补全发音、音标与例句。", "支援自動識別格式與編碼；匯入純詞表後還可自動聯網補全發音、音標與例句。", "Auto-detects format & encoding; bare wordlists can be auto-enriched with audio & meanings after import.", "Erkennt Format & Kodierung automatisch; reine Wortlisten werden nach Import mit Audio & Bedeutung ergänzt.", "Détecte format et encodage ; les listes simples sont enrichies automatiquement après import.", "Автоопределение формата и кодировки; списки слов можно сразу дообогатить аудио и переводом.", "形式と文字コードを自動判別。単語のみのリストも取込後に音声・意味を自動補完できます。", "형식과 인코딩을 자동 감지하며, 단어만 있는 목록도 가져오기 후 발음과 뜻을 자동 보완합니다.", "Detecta formato y codificación; las listas simples se completan con audio y significados al importar.", "يكتشف الصيغة والترميز تلقائيًا؛ ويمكن إكمال الصوت والمعاني بعد الاستيراد.")
    _add(T, "conv_repeated_rows", "文件内有 {n} 条重复词头，导入时会全部保留。", "檔案內有 {n} 筆重複詞頭，匯入時會全部保留。", "Repeated headwords in this file: {n}. All entries will be kept.", "Wiederholte Stichwörter in der Datei: {n}. Alle Einträge bleiben erhalten.", "Mots-vedettes répétés dans ce fichier : {n}. Toutes les entrées seront conservées.", "Повторов заглавных слов в файле: {n}. Все записи будут сохранены.", "ファイル内の重複見出し語は{n}件です。すべて取り込みます。", "파일 내 중복 표제어는 {n}개입니다. 모두 가져옵니다.", "Palabras repetidas en el archivo: {n}. Se conservarán todas las entradas.", "عدد الكلمات المكررة في الملف: {n}. سيتم الاحتفاظ بكل المدخلات.")
    _add(T, "conv_media_conflict", "同名媒体内容不同，未导入。请更改源文件名和词表中的引用后重新选择文件。", "同名媒體內容不同，未匯入。請更改來源檔名和詞表中的引用後重新選擇檔案。", "Different media share a name. Nothing was imported. Rename the source file, update its references and select the list again.", "Gleicher Medienname, anderer Inhalt. Nichts importiert. Quelldatei umbenennen, Verweise ändern und Liste neu wählen.", "Même nom de média mais contenu différent. Aucun import. Renommez le fichier source, adaptez les références et rouvrez la liste.", "Медиафайлы с одинаковым именем различаются. Импорт отменён. Измените имя файла и ссылки, затем откройте список заново.", "同名のメディアの内容が異なるため、取り込みませんでした。元のファイル名と参照先を変更し、ファイルを選び直してください。", "이름이 같은 미디어의 내용이 달라 가져오지 않았습니다. 원본 이름과 참조를 변경한 후 파일을 다시 선택하세요.", "Hay medios distintos con el mismo nombre. No se importó nada. Cambia el nombre y las referencias y vuelve a seleccionar el archivo.", "تختلف محتويات ملفات الوسائط التي تحمل الاسم نفسه. لم يتم الاستيراد. غيّر اسم الملف ومراجعه ثم اختر القائمة مجددًا.")
    _add(T, "conv_bundle_conflict", "压缩包内有同名但内容不同的文件。请改名并更新引用后重试。", "壓縮檔內有同名但內容不同的檔案。請改名並更新引用後重試。", "The archive contains different files with the same name. Rename them and update references before retrying.", "Im Archiv haben unterschiedliche Dateien denselben Namen. Bitte umbenennen und Verweise anpassen.", "Des fichiers différents portent le même nom dans l’archive. Renommez-les et corrigez les références.", "В архиве разные файлы с одинаковым именем. Переименуйте их и обновите ссылки.", "圧縮ファイル内に同名で内容の異なるファイルがあります。名前と参照先を変更してください。", "압축 파일에 이름이 같은 서로 다른 파일이 있습니다. 이름과 참조를 변경하세요.", "Hay archivos distintos con el mismo nombre en el paquete. Cambia los nombres y actualiza las referencias.", "يحتوي الأرشيف على ملفات مختلفة بالاسم نفسه. غيّر الأسماء وحدّث المراجع.")
    _add(T, "conv_status_ready", "已识别为 {fmt}：提取到 {n} 条有效词条（含 {m} 个媒体文件）", "已識別為 {fmt}：擷取到 {n} 條有效詞條（含 {m} 個媒體檔案）", "Detected {fmt}: extracted {n} valid entries ({m} media files)", "Erkannt als {fmt}: {n} gültige Einträge ({m} Mediendateien)", "Détecté ({fmt}) : {n} entrées valides ({m} fichiers médias)", "Распознано ({fmt}): {n} записей (медиафайлов: {m})", "{fmt} を検出：{n} 件の有効項目を抽出（メディア {m} 件）", "{fmt} 인식됨: 유효 항목 {n}개 추출 (미디어 {m}개)", "Detectado {fmt}: {n} entradas válidas ({m} archivos multimedia)", "تم التعرف على {fmt}: استُخرجت {n} بطاقة صالحة ({m} ملفات وسائط)")
    _add(T, "conv_already_apkg", "✓ 检测到标准 {fmt} 格式，无需转换，请直接使用「导入词库」导入即可。", "✓ 偵測到標準 {fmt} 格式，無需轉換，請直接使用「匯入詞庫」匯入即可。", "✓ Already standard {fmt} — no conversion needed; import directly via Import Deck.", "✓ Bereits Standard-{fmt} – keine Konvertierung nötig, direkt importierbar.", "✓ Déjà au format standard {fmt} — aucune conversion requise, importez directement.", "✓ Это уже стандартный формат {fmt} — конвертация не нужна, импортируйте напрямую.", "✓ 標準の {fmt} 形式です。変換不要でそのまま「単語帳を取込」からインポートできます。", "✓ 이미 표준 {fmt} 형식입니다. 변환 없이 '단어장 가져오기'로 바로 가져오세요.", "✓ Ya es formato estándar {fmt} — no requiere conversión, impórtalo directamente.", "✓ صيغة {fmt} قياسية بالفعل — لا حاجة للتحويل، استوردها مباشرة.")
    _add(T, "conv_col_word", "正面 / 词汇", "正面 / 詞彙", "Front / Word", "Vorderseite / Wort", "Recto / Mot", "Слово / Вопрос", "表面 / 単語", "앞면 / 단어", "Frente / Palabra", "الوجه / الكلمة")
    _add(T, "conv_col_meaning", "背面 / 释义", "背面 / 釋義", "Back / Meaning", "Rückseite / Bedeutung", "Verso / Sens", "Значение / Ответ", "裏面 / 意味", "뒷면 / 뜻", "Reverso / Significado", "الخلف / المعنى")
    _add(T, "conv_col_phon", "音标", "音標", "Phonetic", "Lautschrift", "Phonétique", "Транскрипция", "発音記号", "발음 기호", "Fonética", "الصوتيات")
    _add(T, "conv_col_ex", "例句 / 备注", "例句 / 備註", "Example / Notes", "Beispiel / Notiz", "Exemple / Notes", "Пример / Заметка", "例文 / 備考", "예문 / 메모", "Ejemplo / Notas", "مثال / ملاحظات")
    _add(T, "conv_btn_export_csv", "导出 CSV", "匯出 CSV", "Export CSV", "Als CSV", "Exporter CSV", "Экспорт CSV", "CSV 出力", "CSV 내보내기", "Exportar CSV", "تصدير CSV")
    _add(T, "conv_btn_export_apkg", "转换为 .apkg…", "轉換為 .apkg…", "Save as .apkg…", "Als .apkg speichern…", "Enregistrer .apkg…", "Сохранить .apkg…", ".apkg に変換保存…", ".apkg로 저장…", "Guardar como .apkg…", "حفظ كـ .apkg…")
    _add(T, "conv_btn_import_now", "立即导入到词库", "立即匯入到詞庫", "Import Into Library", "Direkt importieren", "Importer maintenant", "Импортировать сейчас", "このまま取り込む", "지금 바로 가져오기", "Importar ahora", "استيراد الآن")
    _add(T, "conv_file_filter", "全部支持的词库格式 (*.apkg *.colpkg *.xlsx *.csv *.tsv *.txt *.md *.markdown *.docx *.pdf *.json *.xml *.zip);;Anki 词库 (*.apkg *.colpkg);;表格与文本 (*.xlsx *.csv *.tsv *.txt);;文档与笔记 (*.docx *.pdf *.md *.markdown);;JSON / XML / ZIP (*.json *.xml *.zip);;所有文件 (*.*)", "全部支援的詞庫格式 (*.apkg *.colpkg *.xlsx *.csv *.tsv *.txt *.md *.markdown *.docx *.pdf *.json *.xml *.zip);;Anki 詞庫 (*.apkg *.colpkg);;表格與文字 (*.xlsx *.csv *.tsv *.txt);;文件與筆記 (*.docx *.pdf *.md *.markdown);;JSON / XML / ZIP (*.json *.xml *.zip);;所有檔案 (*.*)", "All Supported Decks (*.apkg *.colpkg *.xlsx *.csv *.tsv *.txt *.md *.markdown *.docx *.pdf *.json *.xml *.zip);;Anki Decks (*.apkg *.colpkg);;Spreadsheets & Text (*.xlsx *.csv *.tsv *.txt);;Documents & Notes (*.docx *.pdf *.md *.markdown);;JSON / XML / ZIP (*.json *.xml *.zip);;All Files (*.*)", "Alle unterstützten Formate (*.apkg *.colpkg *.xlsx *.csv *.tsv *.txt *.md *.markdown *.docx *.pdf *.json *.xml *.zip);;Anki-Stapel (*.apkg *.colpkg);;Tabellen & Text (*.xlsx *.csv *.tsv *.txt);;Dokumente & Notizen (*.docx *.pdf *.md *.markdown);;JSON / XML / ZIP (*.json *.xml *.zip);;Alle Dateien (*.*)", "Tous formats pris en charge (*.apkg *.colpkg *.xlsx *.csv *.tsv *.txt *.md *.markdown *.docx *.pdf *.json *.xml *.zip);;Paquets Anki (*.apkg *.colpkg);;Tableurs & Texte (*.xlsx *.csv *.tsv *.txt);;Documents & Notes (*.docx *.pdf *.md *.markdown);;JSON / XML / ZIP (*.json *.xml *.zip);;Tous les fichiers (*.*)", "Все поддерживаемые (*.apkg *.colpkg *.xlsx *.csv *.tsv *.txt *.md *.markdown *.docx *.pdf *.json *.xml *.zip);;Колоды Anki (*.apkg *.colpkg);;Таблицы и текст (*.xlsx *.csv *.tsv *.txt);;Документы и заметки (*.docx *.pdf *.md *.markdown);;JSON / XML / ZIP (*.json *.xml *.zip);;Все файлы (*.*)", "対応フォーマット全て (*.apkg *.colpkg *.xlsx *.csv *.tsv *.txt *.md *.markdown *.docx *.pdf *.json *.xml *.zip);;Anki 形式 (*.apkg *.colpkg);;表・テキスト (*.xlsx *.csv *.tsv *.txt);;文書・ノート (*.docx *.pdf *.md *.markdown);;JSON / XML / ZIP (*.json *.xml *.zip);;すべてのファイル (*.*)", "지원되는 모든 형식 (*.apkg *.colpkg *.xlsx *.csv *.tsv *.txt *.md *.markdown *.docx *.pdf *.json *.xml *.zip);;Anki 덱 (*.apkg *.colpkg);;표/텍스트 (*.xlsx *.csv *.tsv *.txt);;문서/노트 (*.docx *.pdf *.md *.markdown);;JSON / XML / ZIP (*.json *.xml *.zip);;모든 파일 (*.*)", "Todos los formatos (*.apkg *.colpkg *.xlsx *.csv *.tsv *.txt *.md *.markdown *.docx *.pdf *.json *.xml *.zip);;Mazos Anki (*.apkg *.colpkg);;Hojas y texto (*.xlsx *.csv *.tsv *.txt);;Documentos y notas (*.docx *.pdf *.md *.markdown);;JSON / XML / ZIP (*.json *.xml *.zip);;Todos (*.*)", "كل الصيغ المدعومة (*.apkg *.colpkg *.xlsx *.csv *.tsv *.txt *.md *.markdown *.docx *.pdf *.json *.xml *.zip);;حزم Anki (*.apkg *.colpkg);;جداول ونصوص (*.xlsx *.csv *.tsv *.txt);;مستندات وملاحظات (*.docx *.pdf *.md *.markdown);;JSON / XML / ZIP (*.json *.xml *.zip);;كل الملفات (*.*)")
    _add(T, "vb_partial_load", "生词本未能全部加载。请重新打开后重试。", "生詞本未能全部載入。請重新開啟後再試。", "Some vocabulary entries could not be loaded. Reopen the list to try again.", "Nicht alle Vokabeln konnten geladen werden. Öffne die Liste erneut.", "Certains mots n’ont pas pu être chargés. Rouvrez la liste pour réessayer.", "Не все слова удалось загрузить. Откройте список заново.", "一部の単語を読み込めませんでした。単語帳を開き直してください。", "일부 단어를 불러오지 못했습니다. 단어장을 다시 열어 주세요.", "No se pudieron cargar todas las palabras. Vuelve a abrir la lista.", "تعذر تحميل بعض الكلمات. أعد فتح القائمة للمحاولة مرة أخرى.")
    _add(T, "stats_conflict", "统计文件已变化或无法读取。为保护原文件，本次统计未保存。", "統計檔案已變更或無法讀取。為保護原檔，本次統計未儲存。", "The statistics file changed or could not be read. This update was not saved to protect the original.", "Die Statistikdatei wurde geändert oder ist nicht lesbar. Zum Schutz der Datei wurde die Änderung nicht gespeichert.", "Le fichier de statistiques a changé ou est illisible. Pour préserver l’original, les nouvelles données n’ont pas été enregistrées.", "Файл статистики изменён или недоступен для чтения. Чтобы сохранить исходный файл, новые данные не записаны.", "統計ファイルが変更されたか、読み取れません。元のファイルを保護するため、今回の統計は保存されませんでした。", "통계 파일이 변경되었거나 읽을 수 없습니다. 원본 보호를 위해 이번 통계는 저장되지 않았습니다.", "El archivo de estadísticas ha cambiado o no se puede leer. Para proteger el original, no se guardaron los cambios.", "تغيّر ملف الإحصاءات أو تعذرت قراءته. لم تُحفظ التغييرات لحماية الملف الأصلي.")
    _add(T, "stats_save_failed", "学习统计未保存。请检查文件占用和可用空间。", "學習統計未儲存。請檢查檔案是否被占用及可用空間。", "Study statistics were not saved. Check whether the file is in use and there is enough free space.", "Lernstatistik nicht gespeichert. Prüfe, ob die Datei in Verwendung ist und genug Speicherplatz frei ist.", "Statistiques non enregistrées. Vérifiez que le fichier est disponible et que l’espace disque est suffisant.", "Статистика не сохранена. Проверьте, не занят ли файл и достаточно ли места на диске.", "学習統計を保存できませんでした。ファイルの使用状況と空き容量を確認してください。", "학습 통계를 저장하지 못했습니다. 파일 사용 여부와 여유 공간을 확인하세요.", "No se guardaron las estadísticas. Comprueba si el archivo está en uso y si hay espacio suficiente.", "تعذر حفظ إحصاءات الدراسة. تحقق مما إذا كان الملف قيد الاستخدام ومن توفر مساحة كافية.")
    _add(T, "conv_collection_changed", "词库已切换或关闭，未导入。请重新选择文件并核对预览。", "詞庫已切換或關閉，未匯入。請重新選擇檔案並確認預覽。", "The collection changed or closed. Nothing was imported. Select the file again and check the preview.", "Die Sammlung wurde gewechselt oder geschlossen. Es wurde nichts importiert. Wähle die Datei erneut und prüfe die Vorschau.", "La collection a changé ou a été fermée. Aucun élément importé. Sélectionnez à nouveau le fichier et vérifiez l’aperçu.", "Коллекция изменилась или закрыта. Ничего не импортировано. Выберите файл заново и проверьте предпросмотр.", "コレクションが切り替わったか閉じられたため、インポートしませんでした。ファイルを選び直してプレビューを確認してください。", "컬렉션이 변경되었거나 닫혀서 가져오지 않았습니다. 파일을 다시 선택하고 미리보기를 확인하세요.", "La colección cambió o se cerró. No se importó nada. Vuelve a seleccionar el archivo y revisa la vista previa.", "تغيّرت المجموعة أو أُغلقت. لم يتم استيراد أي شيء. اختر الملف مجددًا وراجع المعاينة.")
    _add(T, "conv_export_failed", "导出失败。请检查可用空间，或换个文件名重试。", "匯出失敗。請檢查可用空間，或更換檔名後重試。", "Export failed. Check free space or try another file name.", "Export fehlgeschlagen. Prüfe den freien Speicherplatz oder wähle einen anderen Dateinamen.", "Échec de l’exportation. Vérifiez l’espace libre ou essayez un autre nom de fichier.", "Не удалось экспортировать. Проверьте свободное место или выберите другое имя файла.", "エクスポートできませんでした。空き容量を確認するか、別のファイル名でお試しください。", "내보내기에 실패했습니다. 여유 공간을 확인하거나 다른 파일 이름으로 다시 시도하세요.", "No se pudo exportar. Comprueba el espacio libre o prueba con otro nombre de archivo.", "تعذر التصدير. تحقق من المساحة المتاحة أو جرّب اسم ملف آخر.")
    _add(T, "conv_import_io_error", "导入中断。请检查媒体文件、写入权限和可用空间，重试前核对已导入内容。", "匯入中斷。請檢查媒體檔案、寫入權限和可用空間，重試前確認已匯入的內容。", "Import interrupted. Check media files, write access and free space. Review imported items before retrying.", "Import unterbrochen. Mediendateien, Schreibrechte und freien Speicher prüfen. Vor dem nächsten Versuch bereits importierte Einträge prüfen.", "Importation interrompue. Vérifiez les fichiers multimédias, les droits d’écriture et l’espace libre. Vérifiez les éléments déjà importés avant de réessayer.", "Импорт прерван. Проверьте медиафайлы, права на запись и свободное место. Перед повтором проверьте уже импортированные записи.", "インポートが中断されました。メディアファイル、書き込み権限、空き容量を確認し、取り込み済みの内容を確認してから再試行してください。", "가져오기가 중단되었습니다. 미디어 파일, 쓰기 권한 및 여유 공간을 확인하고 이미 가져온 항목을 확인한 후 다시 시도하세요.", "Importación interrumpida. Comprueba los archivos multimedia, los permisos de escritura y el espacio libre. Revisa lo importado antes de volver a intentarlo.", "توقف الاستيراد. تحقق من ملفات الوسائط وأذونات الكتابة والمساحة المتاحة. راجع العناصر المستوردة قبل إعادة المحاولة.")
    _add(T, "conv_import_ok", "已自动转换 {fmt} 并导入 {n} 条词卡至「{deck}」", "已自動轉換 {fmt} 並匯入 {n} 條詞卡至「{deck}」", "Auto-converted {fmt} and imported {n} cards into \"{deck}\"", "{fmt} automatisch konvertiert und {n} Karten in „{deck}“ importiert", "{fmt} converti automatiquement : {n} cartes importées dans « {deck} »", "Автоконвертация {fmt}: импортировано {n} карточек в «{deck}»", "{fmt} を自動変換し「{deck}」へ {n} 件インポートしました", "{fmt} 자동 변환 완료: '{deck}'에 {n}장 가져옴", "Convertido {fmt} e importadas {n} tarjetas en «{deck}»", "تم تحويل {fmt} تلقائيًا واستيراد {n} بطاقة إلى «{deck}»")
    _add(T, "conv_export_ok", "已导出 {n} 条词条至 {path}", "已匯出 {n} 條詞條至 {path}", "Exported {n} entries to {path}", "{n} Einträge nach {path} exportiert", "{n} entrées exportées vers {path}", "Экспортировано {n} записей в {path}", "{n} 件を {path} に出力しました", "{n}개 항목을 {path}로 내보냈습니다", "Exportadas {n} entradas a {path}", "تم تصدير {n} بطاقة إلى {path}")
    _add(T, "conv_err_unsupported", "无法识别的文件格式：请导入 .apkg 或常见词表（Excel / CSV / TXT / Word / PDF / Markdown / JSON / XML / ZIP）。", "無法識別的檔案格式：請匯入 .apkg 或常見詞表（Excel / CSV / TXT / Word / PDF / Markdown / JSON / XML / ZIP）。", "Unrecognized file format. Please choose an .apkg or wordlist (Excel, CSV, TXT, Word, PDF, Markdown, JSON, XML, or ZIP).", "Unbekanntes Dateiformat. Bitte .apkg oder Excel, CSV, TXT, Word, PDF, Markdown, JSON, XML oder ZIP wählen.", "Format non reconnu. Choisissez un fichier .apkg, Excel, CSV, TXT, Word, PDF, Markdown, JSON, XML ou ZIP.", "Неподдерживаемый формат. Выберите .apkg, Excel, CSV, TXT, Word, PDF, Markdown, JSON, XML или ZIP.", "非対応の形式です。.apkg または Excel / CSV / TXT / Word / PDF / Markdown / JSON / XML / ZIP を選択してください。", "지원하지 않는 형식입니다. .apkg 또는 Excel / CSV / TXT / Word / PDF / Markdown / JSON / XML / ZIP 파일을 선택하세요.", "Formato no compatible. Elige .apkg, Excel, CSV, TXT, Word, PDF, Markdown, JSON, XML o ZIP.", "صيغة ملف غير مدعومة. اختر .apkg أو Excel أو CSV أو TXT أو Word أو PDF أو Markdown أو JSON أو XML أو ZIP.")
    _add(T, "conv_err_no_entries", "未能从该文件中提取到可用的词汇内容，请确认文件非空且包含单词或双列词表。", "未能從該檔案中擷取到可用的詞彙內容，請確認檔案非空且包含單詞或雙列詞表。", "No usable vocabulary entries found in this file. Please ensure it is not empty and contains words or term/meaning pairs.", "Keine verwertbaren Vokabeleinträge gefunden. Bitte prüfen Sie, ob die Datei Wörter oder Spalten enthält.", "Aucune entrée exploitable trouvée dans ce fichier. Vérifiez qu'il contient des mots ou paires terme/sens.", "В файле не найдено подходящих словарных записей. Проверьте, что файл не пуст.", "このファイルから有効な語彙データが見つかりませんでした。内容をご確認ください。", "파일에서 유효한 단어 항목을 찾지 못했습니다. 파일이 비어 있지 않은지 확인하세요.", "No se encontraron entradas de vocabulario útiles en el archivo.", "لم يتم العثور على مفردات صالحة في هذا الملف.")
    _add(T, "conv_err_pdf_scanned", "未在该 PDF 中检测到可提取文本（可能是纯图片扫描件），建议先 OCR 转文字或导出为 Excel/CSV 再导入。", "未在該 PDF 中偵測到可擷取文字（可能是純圖片掃描件），建議先 OCR 轉文字或匯出為 Excel/CSV 再匯入。", "No selectable text found in this PDF (it may be a scanned image). Please OCR it or export to Excel/CSV first.", "Kein extrahierbarer Text in dieser PDF (evtl. Scan). Bitte zuerst OCR durchführen oder als Excel/CSV speichern.", "Aucun texte extractible dans ce PDF (probablement scanné). Utilisez l'OCR ou exportez en Excel/CSV.", "В этом PDF нет текстового слоя (возможно, это скан). Сначала выполните OCR или сохраните в Excel/CSV.", "この PDF からテキストを抽出できませんでした（スキャン画像の可能性があります）。OCR または Excel/CSV 化してお試しください。", "이 PDF에서 추출할 텍스트가 없습니다(스캔 이미지일 수 있음). OCR 후 또는 Excel/CSV로 변환해 주세요.", "No hay texto extraíble en este PDF (puede ser un escaneo). Pásalo por OCR o expórtalo a Excel/CSV.", "لا يوجد نص قابل للاستخراج في هذا الـ PDF (ربما يكون ممسوحًا ضوئيًا). يرجى تحويله إلى نص أو Excel/CSV أولاً.")
    _add(T, "conv_err_parse_failed", "解析该文件失败，文件可能已损坏或受密码保护。", "解析該檔案失敗，檔案可能已損毀或受密碼保護。", "Failed to parse this file — it may be corrupted or password-protected.", "Datei konnte nicht gelesen werden (evtl. beschädigt oder geschützt).", "Échec de l'analyse du fichier (peut-être endommagé ou protégé).", "Не удалось разобрать файл — возможно, он повреждён или защищён паролем.", "ファイルの解析に失敗しました（破損またはパスワード保護の可能性があります）。", "파일을 분석하지 못했습니다(손상되었거나 암호로 보호되어 있을 수 있음).", "No se pudo analizar el archivo (puede estar dañado o protegido).", "فشل تحليل الملف (قد يكون تالفًا أو محميًا بكلمة مرور).")
    _add(T, "tool_converter", "格式转换工具", "格式轉換工具", "Format Converter", "Formatkonverter", "Convertisseur", "Конвертер форматов", "フォーマット変換", "형식 변환 도구", "Conversor", "محوّل الصيغ")
    _add(T, "bak_converter", "词库格式转换工具…", "詞庫格式轉換工具…", "Deck Format Converter…", "Stapel-Formatkonverter…", "Convertisseur de paquets…", "Конвертер форматов колод…", "単語帳フォーマット変換…", "단어장 형식 변환 도구…", "Conversor de formatos…", "محوّل صيغ المجموعات…")
    _add(T, "menu_smart_import", "导入词库（支持多格式自动转换）…", "匯入詞庫（支援多格式自動轉換）…", "Import Deck (Auto-Convert)…", "Stapel importieren (Auto-Konvert.)…", "Importer un paquet (auto)…", "Импорт колоды (автоконвертация)…", "単語帳を取込（多形式自動変換）…", "단어장 가져오기 (자동 변환)…", "Importar mazo (auto)…", "استيراد مجموعة (تحويل تلقائي)…")
    _add(T, "menu_deck_converter", "词库格式转换工具…", "詞庫格式轉換工具…", "Deck Format Converter…", "Stapel-Formatkonverter…", "Convertisseur de paquets…", "Конвертер форматов колод…", "単語帳フォーマット変換…", "단어장 형식 변환 도구…", "Conversor de formatos…", "محوّل صيغ المجموعات…")
    _add(T, "onb_convert_cta", "格式转换工具…", "格式轉換工具…", "Format Converter…", "Formatkonverter…", "Convertisseur…", "Конвертер…", "形式変換ツール…", "형식 변환기…", "Conversor…", "محوّل الصيغ…")
    _add(T, "btn_deck_converter", "格式转换", "格式轉換", "Convert Format", "Konvertieren", "Convertir", "Конвертер", "形式変換", "형식 변환", "Convertir", "تحويل الصيغة")
    _add(T, "smart_import_title", "导入词库（支持 .apkg 及常见词表自动转换）", "匯入詞庫（支援 .apkg 及常見詞表自動轉換）", "Import Deck (.apkg or Auto-Convert Wordlist)", "Stapel importieren (.apkg oder Wortliste)", "Importer un paquet (.apkg ou liste)", "Импорт колоды (.apkg или список слов)", "単語帳を取込（.apkg / 各種語彙リスト自動変換）", "단어장 가져오기 (.apkg 또는 다중 형식 자동 변환)", "Importar mazo (.apkg o lista de palabras)", "استيراد حزمة (.apkg أو قائمة كلمات)")
    _add(T, "smart_import_err_title", "无法导入此词库文件", "無法匯入此詞庫檔案", "Cannot Import Deck File", "Import fehlgeschlagen", "Importation impossible", "Не удалось импортировать файл", "ファイルをインポートできません", "파일을 가져올 수 없음", "No se pudo importar el archivo", "تعذر استيراد الملف")

    # ---- Empty-Deck Enrichment State & Real-Time Plan Coaching ----
    _add(T, "enr_scan_empty", "当前范围内暂无可扫描的词卡，请先导入词库后再使用。", "目前範圍內暫無可掃描的詞卡，請先匯入詞庫後再使用。", "No cards found in this scope yet. Import a deck first to enrich audio and entries.", "In diesem Bereich sind noch keine Karten vorhanden. Importieren Sie zuerst einen Stapel.", "Aucune carte dans cette sélection pour le moment. Importez d'abord un paquet.", "В выбранной области пока нет карточек. Сначала импортируйте колоду.", "対象範囲にカードがまだありません。先に単語帳をインポートしてください。", "선택한 범위에 스캔할 카드가 아직 없습니다. 먼저 단어장을 가져와 주세요.", "Aún no hay tarjetas en este ámbito. Importa un mazo primero.", "لا توجد بطاقات للفحص في هذا النطاق بعد. استورد مجموعة أولاً.")
    _add(T, "adv_plan_pace_sync", "个人计划为每天 {mins} 分钟（建议每日约 {rec} 新词），当前词库设为 {cur} 词/天，建议同步节奏以保持最佳吸收。", "個人計畫為每天 {mins} 分鐘（建議每日約 {rec} 新詞），目前詞庫設為 {cur} 詞/天，建議同步節奏以維持最佳吸收。", "Your plan targets {mins} min/day (~{rec} new/day), while your deck is set to {cur}/day. Syncing deck pace will keep learning balanced.", "Ihr Plan sieht {mins} Min./Tag (~{rec} neu/Tag) vor, der Stapel steht auf {cur}/Tag. Synchronisieren empfohlen.", "Votre plan vise {mins} min/jour (~{rec} nouveaux/jour), alors que le paquet est à {cur}/jour. Pensez à synchroniser.", "Ваш план — {mins} мин/день (~{rec} новых/день), а в колоде сейчас {cur}/день. Рекомендуем синхронизировать темп.", "学習プランは1日 {mins} 分（目安 {rec} 新語/日）ですが、現在の単語帳は {cur} 語/日です。ペース同期をおすすめします。", "학습 계획은 하루 {mins}분(권장 일 {rec}개)인데 현재 단어장은 {cur}개/일입니다. 페이스를 맞추는 것을 권장합니다.", "Tu plan prevé {mins} min/día (~{rec} nuevas/día), pero el mazo está en {cur}/día. Conviene sincronizar el ritmo.", "تستهدف خطتك {mins} دقيقة/يوم (~{rec} كلمة/يوم)، بينما المجموعة مضبوطة على {cur}/يوم. يُنصح بمزامنة الوتيرة.")
    _add(T, "adv_plan_pace_date", "按你设定的目标日期（剩余约 {days} 天），建议每日约 {rec} 新词，当前词库设为 {cur} 词/天，建议同步节奏以按期达成。", "依你設定的目標日期（剩餘約 {days} 天），建議每日約 {rec} 新詞，目前詞庫設為 {cur} 詞/天，建議同步節奏以如期達成。", "Based on your target date ({days} days left), ~{rec} new/day is recommended, while your deck is set to {cur}/day. Syncing deck pace will keep you on schedule.", "Für Ihr Zieldatum (noch {days} Tage) werden ~{rec} neu/Tag empfohlen; der Stapel steht auf {cur}/Tag.", "D'après votre date cible ({days} j restants), ~{rec} nouv./j sont conseillés (paquet réglé sur {cur}/j).", "По вашей целевой дате (осталось {days} дн.) рекомендуется ~{rec} новых/день; в колоде сейчас {cur}/день.", "目標日（残り約 {days} 日）に合わせて1日約 {rec} 新語が目安ですが、現在は {cur} 語/日です。ペース同期をおすすめします。", "설정한 목표일(약 {days}일 남음) 기준으로 일 약 {rec}개가 권장되나 현재 {cur}개/일입니다. 페이스 동기화를 권장합니다.", "Según tu fecha objetivo (quedan {days} días), se recomiendan ~{rec} nuevas/día y el mazo está en {cur}/día.", "وفقًا لتاريخك المستهدف (متبقي {days} يومًا)، يُنصح بنحو {rec} كلمة/يوم بينما المجموعة على {cur}/يوم.")
    _add(T, "adv_plan_pace_btn", "同步词库节奏", "同步詞庫節奏", "Sync Deck Pace", "Tempo anpassen", "Ajuster le rythme", "Настроить темп", "ペースを同期", "페이스 동기화", "Ajustar ritmo", "مزامنة الوتيرة")
    _add(T, "heat_plan_live_meta", "今日 {tm}/{pm} 分 · 建议 {rec} 新词/天 · 权重 读{wr}% 拼{ws}% 听{wl}%", "今日 {tm}/{pm} 分 · 建議 {rec} 新詞/天 · 權重 讀{wr}% 拼{ws}% 聽{wl}%", "Today {tm}/{pm}m · Target {rec} new/d · Weights R{wr}% S{ws}% L{wl}%", "Heute {tm}/{pm} Min. · Ziel {rec} neu/T · Gew. L{wr}% S{ws}% H{wl}%", "Aujourd'hui {tm}/{pm}m · {rec} nouv./j · Poids L{wr}% É{ws}% A{wl}%", "Сегодня {tm}/{pm}м · Цель {rec}/д · Веса Ч{wr}% П{ws}% С{wl}%", "今日 {tm}/{pm}分 · 推奨 {rec}語/日 · 重み 読{wr}% 綴{ws}% 聴{wl}%", "오늘 {tm}/{pm}분 · 권장 {rec}개/일 · 비중 읽{wr}% 철{ws}% 듣{wl}%", "Hoy {tm}/{pm}m · Meta {rec}/d · Pesos L{wr}% E{ws}% A{wl}%", "اليوم {tm}/{pm}د · الهدف {rec}/يوم · الأوزان ق{wr}% إ{ws}% س{wl}%")
    _add(T, "heat_plan_sync_btn", "调整节奏", "調整節奏", "Tune Pace", "Anpassen", "Ajuster", "Темп", "ペース調整", "페이스 조정", "Ajustar", "ضبط الوتيرة")
    _add(T, "step1_plan_sync_t", "按个人计划同步每日新词配额", "依個人計畫同步每日新詞配額", "Sync Daily Quota to Your Plan", "Tageslimit an Lernplan anpassen", "Synchroniser le quota quotidien", "Синхронизировать дневную норму", "学習プランに合わせて日次上限を同期", "학습 계획에 맞춰 일일 새 단어 동기화", "Sincronizar cuota diaria con tu plan", "مزامنة الحصة اليومية مع خطتك")
    _add(T, "step1_plan_sync_tag", "计划联动", "計畫聯動", "Plan Sync", "Plan-Sync", "Plan actif", "По плану", "プラン連動", "계획 연동", "Plan activo", "مزامنة الخطة")
    _add(T, "plan_algo_preview", "算法实时联动：推荐每日 {new_n} 新词 · FSRS 保留率 {ret}% · 3D 评估权重 读 {wr}% / 拼 {ws}% / 听 {wl}%", "演算法即時聯動：推薦每日 {new_n} 新詞 · FSRS 保留率 {ret}% · 3D 評估權重 讀 {wr}% / 拼 {ws}% / 聽 {wl}%", "Live algorithm linkage: ~{new_n} new/day · FSRS retention {ret}% · 3D weights Read {wr}% / Spell {ws}% / Listen {wl}%", "Algorithmus-Kopplung: ~{new_n} neu/Tag · FSRS {ret}% · 3D-Gewichte Lesen {wr}% / Schreiben {ws}% / Hören {wl}%", "Algorithme actif : ~{new_n} nouv./j · Rétention FSRS {ret}% · Poids 3D Lecture {wr}% / Orth. {ws}% / Écoute {wl}%", "Алгоритм: ~{new_n} новых/день · FSRS {ret}% · Веса 3D Чтение {wr}% / Письмо {ws}% / Слух {wl}%", "アルゴリズム連動：推奨 {new_n} 新語/日 · FSRS 記憶率 {ret}% · 3D重み 読 {wr}% / 綴 {ws}% / 聴 {wl}%", "알고리즘 실시간 연동: 권장 일 {new_n}개 · FSRS 기억률 {ret}% · 3D 비중 읽기 {wr}% / 철자 {ws}% / 듣기 {wl}%", "Algoritmo activo: ~{new_n} nuevas/día · FSRS {ret}% · Pesos 3D Lectura {wr}% / Escritura {ws}% / Escucha {wl}%", "ربط الخوارزمية: ~{new_n} كلمة/يوم · احتفاظ FSRS {ret}% · أوزان القراءة {wr}% / الإملاء {ws}% / الاستماع {wl}%")
    _add(T, "plan_deck_rec_hint", "「{sc}」：每日约 {new_n} 新词 · 保留率 {ret}%", "「{sc}」：每日約 {new_n} 個新詞 · 保留率 {ret}%", "\"{sc}\": ~{new_n} new words/day · retention {ret}%", "„{sc}“: ca. {new_n} neue Wörter/Tag · Behaltensrate {ret}%", "« {sc} » : env. {new_n} nouveaux mots/jour · rétention {ret}%", "«{sc}»: ~{new_n} новых слов/день · удержание {ret}%", "「{sc}」：1日あたり約 {new_n} 新語 · 保持率 {ret}%", "'{sc}': 하루 약 {new_n}개 새 단어 · 유지율 {ret}%", "«{sc}»: ~{new_n} palabras nuevas/día · retención {ret}%", "«{sc}»: نحو {new_n} كلمة جديدة يوميًا · نسبة الاحتفاظ {ret}%")
    _add(T, "plan_deck_apply_btn", "一键按计划填充", "一鍵依計畫填入", "Apply Plan", "Übernehmen", "Appliquer", "Применить", "プランを適用", "계획 적용", "Aplicar plan", "تطبيق الخطة")

    # ---- Date Picker & Strict Target Date Validation ----
    _add(T, "common_ok", "确定", "確定", "OK", "OK", "OK", "ОК", "OK", "확인", "Aceptar", "حسنًا")
    _add(T, "plan_pick_date_btn", "选择日期", "選擇日期", "Calendar", "Kalender", "Calendrier", "Календарь", "日付を選択", "날짜 선택", "Calendario", "التقويم")
    _add(T, "plan_pick_date_title", "选择目标达成日期", "選擇目標達成日期", "Choose Target Date", "Zieldatum wählen", "Choisir la date cible", "Выберите целевую дату", "目標達成日を選択", "목표 달성일 선택", "Elegir fecha objetivo", "اختر التاريخ المستهدف")
    _add(T, "plan_pick_date_clear", "清空日期", "清空日期", "Clear Date", "Leeren", "Effacer", "Очистить", "クリア", "지우기", "Borrar", "مسح")
    _add(T, "plan_date_bad_badge", "日期无效 · 请检查", "日期無效 · 請檢查", "Invalid Date", "Ungültiges Datum", "Date invalide", "Неверная дата", "無効な日付", "잘못된 날짜", "Fecha no válida", "تاريخ غير صالح")
    _add(T, "plan_date_bad_body", "「{raw}」不是有效的完整日期，请填写正确的年-月-日（单月/单日无需补 0），或点击「选择日期」/「推荐日期」（建议 {rec}）。", "「{raw}」不是有效的完整日期，請填寫正確的年-月-日（單月/單日無需補 0），或點擊「選擇日期」/「推薦日期」（建議 {rec}）。", "\"{raw}\" is not a valid calendar date (use YYYY-MM-DD or click Calendar). Recommended date: {rec}.", "„{raw}“ ist kein gültiges Datum (Format JJJJ-MM-TT oder Kalender wählen). Vorschlag: {rec}.", "« {raw} » n'est pas une date valide (AAAA-MM-JJ ou Calendrier). Suggestion : {rec}.", "«{raw}» — некорректная дата (ГГГГ-ММ-ДД или выберите в календаре). Рекомендуется: {rec}.", "「{raw}」は無効な日付です（YYYY-MM-DD 形式または「日付を選択」をご利用ください）。推奨日：{rec}。", "'{raw}'은(는) 올바른 날짜가 아닙니다 (YYYY-MM-DD 입력 또는 날짜 선택). 추천일: {rec}.", "«{raw}» no es una fecha válida (usa AAAA-MM-DD o Calendario). Sugerencia: {rec}.", "«{raw}» ليس تاريخًا صالحًا (استخدم YYYY-MM-DD أو اختر من التقويم). المقترح: {rec}.")
    _add(T, "plan_date_past_badge", "日期已过去", "日期已過去", "Date in the Past", "Datum liegt zurück", "Date dépassée", "Дата в прошлом", "過去の日付です", "지난 날짜입니다", "Fecha pasada", "تاريخ في الماضي")
    _add(T, "plan_date_past_body", "目标日期 {date} 已经过去（必须晚于今天）。请点击「选择日期」重新挑选，或点击「推荐日期」（{rec}）。", "目標日期 {date} 已經過去（必須晚於今天）。請點擊「選擇日期」重新挑選，或點擊「推薦日期」（{rec}）。", "Target date {date} is already in the past (must be tomorrow or later). Pick a future date or use Auto Date ({rec}).", "Das Zieldatum {date} liegt in der Vergangenheit (mindestens morgen). Bitte neues Datum wählen oder Vorschlag ({rec}) nutzen.", "La date {date} est déjà passée (elle doit être ultérieure à aujourd'hui). Choisissez une date future ou {rec}.", "Дата {date} уже прошла (нужна дата не раньше завтра). Выберите будущую дату или нажмите «Автодата» ({rec}).", "目標日 {date} は過去の日付です（明日以降を指定してください）。「日付を選択」か推奨日（{rec}）をご利用ください。", "목표일 {date}은(는) 이미 지난 날짜입니다(내일 이후만 가능). 날짜를 다시 선택하거나 추천일({rec})을 눌러주세요.", "La fecha {date} ya pasó (debe ser posterior a hoy). Elige una fecha futura o pulsa Sugerir ({rec}).", "التاريخ {date} قد مضى بالفعل (يجب أن يكون بعد اليوم). اختر تاريخًا مستقبليًا أو اضغط المقترح ({rec}).")
    _add(T, "plan_date_far_badge", "日期超出范围", "日期超出範圍", "Date Too Far", "Datum zu fern", "Date trop lointaine", "Слишком далеко", "期間が長すぎます", "날짜 범위 초과", "Fecha muy lejana", "تاريخ بعيد جدًا")
    _add(T, "plan_date_far_body", "目标日期 {date} 超过 20 年，建议设置一个更具体的阶段性目标日期，或留空按每日节奏学习。", "目標日期 {date} 超過 20 年，建議設定一個更具體的階段性目標日期，或留空按每日節奏學習。", "Target date {date} is more than 20 years away. Choose a nearer milestone date or leave it blank for steady daily progress.", "Das Datum {date} liegt über 20 Jahre entfernt. Wählen Sie ein näheres Ziel oder lassen Sie das Feld leer.", "La date {date} dépasse 20 ans. Choisissez un objectif plus proche ou laissez vide.", "Дата {date} дальше 20 лет. Выберите более близкую цель или оставьте поле пустым.", "目標日 {date} は20年以上先です。より現実的な目標日を設定するか、空欄のままにしてください。", "목표일 {date}은(는) 20년 이후입니다. 더 가까운 목표일을 선택하거나 비워 두세요.", "La fecha {date} supera los 20 años. Elige una meta más cercana o déjala vacía.", "التاريخ {date} يتجاوز 20 عامًا. اختر هدفًا أقرب أو اتركه فارغًا.")
    _add(T, "plan_date_past_toast", "目标日期必须晚于今天，请重新选择或清空留空", "目標日期必須晚於今天，請重新選擇或清空留空", "Target date must be in the future (tomorrow or later), or leave it blank.", "Das Zieldatum muss in der Zukunft liegen (ab morgen) oder leer bleiben.", "La date cible doit être ultérieure à aujourd'hui, ou laissée vide.", "Целевая дата должна быть позже сегодняшнего дня (или оставьте поле пустым).", "目標日は明日以降の日付を指定するか、空欄にしてください。", "목표 날짜는 내일 이후여야 합니다. 다시 선택하거나 비워 두세요.", "La fecha objetivo debe ser posterior a hoy, o quedar vacía.", "يجب أن يكون التاريخ المستهدف بعد اليوم، أو اتركه فارغًا.")
    _add(T, "plan_date_far_toast", "目标日期请设置在 20 年以内，或留空按每日节奏推进", "目標日期請設定在 20 年以內，或留空按每日節奏推進", "Please pick a target date within 20 years, or leave it blank.", "Bitte wählen Sie ein Datum innerhalb von 20 Jahren oder lassen Sie es leer.", "Choisissez une date dans les 20 prochaines années, ou laissez vide.", "Выберите дату в пределах 20 лет или оставьте поле пустым.", "目標日は20年以内に設定するか、空欄にしてください。", "목표 날짜는 20년 이내로 설정하거나 비워 두세요.", "Elige una fecha dentro de los próximos 20 años o déjala vacía.", "يرجى اختيار تاريخ خلال 20 عامًا أو تركه فارغًا.")

    # ---- Personalized Local Account, Greetings, Profile Manager & Engine Advanced Settings ----
    _add(T, "onb_local_acct_sec", "本地账户与称呼", "本機帳戶與稱呼", "Local Account & Name", "Lokales Konto & Anrede", "Compte local et appellation", "Локальный аккаунт и обращение", "ローカルアカウントと呼び名", "로컬 계정 및 호칭", "Cuenta local y nombre", "الحساب المحلي والاسم")
    _add(T, "onb_local_acct_desc", "学习数据默认保存在本地，支持创建多个独立本地学习档并随时切换。", "學習資料預設儲存在本機，支援建立多個獨立的本機學習檔並隨時切換。", "Study data is stored locally by default. You can create multiple independent local study profiles and switch between them anytime.", "Lerndaten werden standardmäßig lokal gespeichert. Sie können mehrere unabhängige lokale Lernprofile erstellen und jederzeit wechseln.", "Les données d'étude sont enregistrées localement par défaut. Vous pouvez créer plusieurs profils d'étude locaux indépendants et basculer entre eux à tout moment.", "Данные обучения по умолчанию хранятся локально. Можно создавать несколько независимых локальных профилей обучения и переключаться между ними в любое время.", "学習データは既定でローカルに保存されます。複数の独立したローカル学習プロファイルを作成し、いつでも切り替えられます。", "학습 데이터는 기본적으로 로컬에 저장됩니다. 여러 개의 독립적인 로컬 학습 프로필을 만들고 언제든지 전환할 수 있습니다.", "Los datos de estudio se guardan localmente de forma predeterminada. Puedes crear varios perfiles de estudio locales independientes y cambiar entre ellos en cualquier momento.", "تُحفظ بيانات الدراسة محليًا افتراضيًا. يمكنك إنشاء عدة ملفات تعريف دراسة محلية مستقلة والتبديل بينها في أي وقت.")
    _add(T, "onb_display_name_lbl", "怎么称呼你：", "怎麼稱呼你：", "Your Name:", "Ihr Name:", "Votre nom :", "Как к вам обращаться:", "お名前（呼称）：", "호칭 / 이름:", "Tu nombre:", "اسمك:")
    _add(T, "onb_display_name_ph", "输入你的名字或昵称（可选，如 Alex / 小林）", "輸入你的名字或暱稱（選填，如 Alex / 小林）", "Enter your name or nickname (optional)", "Namen oder Spitznamen eingeben (optional)", "Entrez votre prénom ou pseudo (facultatif)", "Введите имя или никнейм (необязательно)", "お名前またはニックネーム（任意）", "이름 또는 닉네임 입력 (선택)", "Escribe tu nombre o apodo (opcional)", "أدخل اسمك أو لقبك (اختياري)")
    _add(T, "onb_cur_profile_lbl", "当前本地账户：{pname}", "目前本機帳戶：{pname}", "Current local account: {pname}", "Aktuelles lokales Konto: {pname}", "Compte local actuel : {pname}", "Текущая локальная учётная запись: {pname}", "現在のローカルアカウント：{pname}", "현재 로컬 계정: {pname}", "Cuenta local actual: {pname}", "الحساب المحلي الحالي: {pname}")
    _add(T, "onb_manage_profile_btn", "新建 / 切换本地账户", "新建 / 切換本機帳戶", "Create / Switch Local Account", "Lokales Konto erstellen / wechseln", "Créer / changer de compte local", "Создать / сменить локальный профиль", "ローカルアカウント作成・切替", "로컬 계정 생성 / 전환", "Crear / cambiar cuenta local", "إنشاء / تبديل حساب محلي")
    _add(T, "onb_cloud_sec", "设置你的云端同步账号", "設定你的雲端同步帳號", "Set up your cloud sync account", "Cloud-Sync-Konto einrichten", "Configurer votre compte de synchronisation cloud", "Настройте аккаунт облачной синхронизации", "クラウド同期アカウントを設定", "클라우드 동기화 계정 설정", "Configura tu cuenta de sincronización en la nube", "إعداد حساب المزامنة السحابية")
    _add(T, "onb_p3_title_named", "准备就绪，{name}！查看核心功能并快速开始", "準備就緒，{name}！查看核心功能並快速開始", "You're all set, {name}! Explore key features and get started fast", "Alles bereit, {name}! Kernfunktionen ansehen und schnell loslegen", "Tout est prêt, {name} ! Découvrez les fonctions clés et démarrez vite", "Всё готово, {name}! Посмотрите основные функции и быстро начните", "準備完了、{name}さん！主要機能を確認してすぐに始めましょう", "준비 완료, {name}님! 핵심 기능을 살펴보고 빠르게 시작하세요", "¡Todo listo, {name}! Descubre las funciones clave y empieza rápido", "كل شيء جاهز، {name}! استعرض الميزات الأساسية وابدأ بسرعة")
    _add(T, "onb_sync_connected", "已连接云端账号：{uname}（点击顶部「同步」更新数据）", "已連接雲端帳號：{uname}（點擊頂部「同步」更新資料）", "Cloud sync connected: {uname} (click Sync on top bar anytime)", "Cloud verbunden: {uname} (oben synchronisieren)", "Synchro connectée : {uname} (cliquez sur Synchro en haut)", "Облако подключено: {uname} (нажмите «Синхр.» сверху)", "クラウド同期接続済み：{uname}（上部の「同期」からいつでも同期可能）", "클라우드 계정 연결됨: {uname} (상단 버튼으로 동기화)", "Sincronización conectada: {uname} (usa Sincronizar arriba)", "تم ربط المزامنة السحابية: {uname} (انقر على مزامنة بالأعلى)")

    _add(T, "greet_morning", "早上好，{name}", "早安，{name}", "Good morning, {name}", "Guten Morgen, {name}", "Bonjour, {name}", "Доброе утро, {name}", "おはようございます、{name}さん", "좋은 아침이에요, {name}님", "Buenos días, {name}", "صباح الخير، {name}")
    _add(T, "greet_afternoon", "下午好，{name}", "午安，{name}", "Good afternoon, {name}", "Guten Tag, {name}", "Bon après-midi, {name}", "Добрый день, {name}", "こんにちは、{name}さん", "좋은 오후예요, {name}님", "Buenas tardes, {name}", "مساء الخير، {name}")
    _add(T, "greet_evening", "晚上好，{name}", "晚安，{name}", "Good evening, {name}", "Guten Abend, {name}", "Bonsoir, {name}", "Добрый вечер, {name}", "こんばんは、{name}さん", "좋은 저녁이에요, {name}님", "Buenas noches, {name}", "مساء النور، {name}")
    _add(T, "hero_welcome_named", "欢迎使用 Antiempty Desk，{name}", "歡迎使用 Antiempty Desk，{name}", "Welcome to Antiempty Desk, {name}", "Willkommen bei Antiempty Desk, {name}", "Bienvenue dans Antiempty Desk, {name}", "Добро пожаловать в Antiempty Desk, {name}", "Antiempty Desk へようこそ、{name}さん", "Antiempty Desk에 오신 것을 환영합니다, {name}님", "Bienvenido a Antiempty Desk, {name}", "مرحبًا بك في Antiempty Desk يا {name}")

    _add(T, "pm_title", "本地账户管理", "本機帳戶管理", "Local Accounts", "Lokale Konten", "Comptes locaux", "Локальные профили", "ローカルアカウント管理", "로컬 계정 관리", "Cuentas locales", "إدارة الحسابات المحلية")
    _add(T, "pm_sub", "每个本地账户拥有独立的学习记录、词库与个性化设置，全部保存在本机。", "每個本機帳戶擁有獨立的學習紀錄、詞庫與個人化設定，全部儲存在本機。", "Each local account keeps its own decks, history, and preferences privately on this device.", "Jedes lokale Konto speichert Stapel, Verlauf und Einstellungen getrennt auf diesem Gerät.", "Chaque compte local conserve ses propres paquets, son historique et ses réglages sur cet appareil.", "Каждый локальный профиль хранит колоды, историю и настройки отдельно на этом устройстве.", "各ローカルアカウントは単語帳・履歴・設定をそれぞれ独立してローカル保存します。", "각 로컬 계정은 단어장, 학습 기록, 설정을 기기에 독립적으로 저장합니다.", "Cada cuenta local guarda sus propios mazos, historial y ajustes en este dispositivo.", "يحتفظ كل حساب محلي بمجموعاته وسجلّه وإعداداته بشكل مستقل على هذا الجهاز.")
    _add(T, "pm_name_sec", "个人称呼", "個人稱呼", "Display Name", "Anzeigename", "Nom d'affichage", "Отображаемое имя", "表示名（呼称）", "표시 이름 (호칭)", "Nombre para mostrar", "الاسم المعروض")
    _add(T, "pm_name_lbl", "我的称呼：", "我的稱呼：", "Your Name:", "Ihr Name:", "Votre nom :", "Ваше имя:", "呼称：", "내 이름:", "Tu nombre:", "اسمك:")
    _add(T, "pm_name_save", "保存称呼", "儲存稱呼", "Save Name", "Speichern", "Enregistrer", "Сохранить", "名前を保存", "이름 저장", "Guardar", "حفظ الاسم")
    _add(T, "pm_name_saved", "已更新称呼为「{name}」", "已更新稱呼為「{name}」", "Display name updated to \"{name}\"", "Name aktualisiert: „{name}“", "Nom mis à jour : « {name} »", "Имя обновлено: «{name}»", "呼称を「{name}」に更新しました", "이름이 '{name}'(으)로 저장되었습니다", "Nombre actualizado a «{name}»", "تم تحديث الاسم إلى «{name}»")
    _add(T, "pm_name_cleared", "已清空自定义称呼", "已清空自訂稱呼", "Custom display name cleared", "Benutzerdefinierter Name gelöscht", "Nom personnalisé effacé", "Пользовательское имя очищено", "カスタム呼称をクリアしました", "사용자 지정 이름이 초기화되었습니다", "Nombre personalizado borrado", "تم مسح الاسم المخصص")
    _add(T, "pm_list_sec", "本机学习档列表", "本機學習檔清單", "Local Profiles on This Device", "Lokale Profile auf diesem Gerät", "Profils locaux sur cet appareil", "Локальные профили на устройстве", "この端末のローカルプロファイル", "이 기기의 로컬 프로필 목록", "Perfiles locales en este dispositivo", "الملفات المحلية على هذا الجهاز")
    _add(T, "pm_active_tag", "当前使用", "目前使用", "Active", "Aktiv", "Actif", "Активен", "使用中", "사용 중", "Activo", "نشط")
    _add(T, "pm_btn_switch", "切换并打开", "切換並開啟", "Switch & Open", "Wechseln", "Basculer", "Переключить", "切り替えて開く", "전환 및 열기", "Cambiar y abrir", "تبديل وفتح")
    _add(T, "pm_btn_create", "新建账户", "新建帳戶", "New Account", "Neu erstellen", "Nouveau compte", "Создать", "新規作成", "새 계정", "Nueva cuenta", "حساب جديد")
    _add(T, "pm_btn_rename", "重命名", "重新命名", "Rename", "Umbenennen", "Renommer", "Переименовать", "名前変更", "이름 변경", "Renombrar", "إعادة تسمية")
    _add(T, "pm_btn_delete", "删除", "刪除", "Delete", "Löschen", "Supprimer", "Удалить", "削除", "삭제", "Eliminar", "حذف")
    _add(T, "pm_btn_backups", "打开备份目录", "開啟備份目錄", "Backups Folder", "Sicherungsordner", "Dossier sauvegardes", "Папка резервных копий", "バックアップフォルダ", "백업 폴더 열기", "Carpeta de copias", "مجلد النسخ الاحتياطي")
    _add(T, "pm_create_title", "新建本地账户", "新建本機帳戶", "Create Local Account", "Neues lokales Konto", "Créer un compte local", "Новый локальный профиль", "新規ローカルアカウント", "새 로컬 계정 만들기", "Crear cuenta local", "إنشاء حساب محلي")
    _add(T, "pm_create_prompt", "请输入新本地账户名称（将同时作为独立学习档名称）：", "請輸入新本機帳戶名稱（將同時作為獨立學習檔名稱）：", "Enter a name for the new local account:", "Namen für das neue lokale Konto eingeben:", "Entrez un nom pour le nouveau compte local :", "Введите имя нового локального профиля:", "新しいローカルアカウント名を入力してください：", "새 로컬 계정 이름을 입력하세요:", "Introduce un nombre para la nueva cuenta local:", "أدخل اسمًا للحساب المحلي الجديد:")
    _add(T, "pm_create_ph", "例如：Alex、德语专攻、备考档", "例如：Alex、德語專攻、備考檔", "e.g., Alex, German Study, Exam Prep", "z. B. Alex, Deutsch, Prüfung", "ex. Alex, Allemand, Examen", "Напр.: Alex, Немецкий, Экзамен", "例：Alex、ドイツ語用、試験対策", "예: Alex, 독일어 공부, 시험 대비", "Ej.: Alex, Alemán, Examen", "مثال: Alex أو دراسة الألمانية")
    _add(T, "pm_rename_title", "重命名本地账户", "重新命名本機帳戶", "Rename Local Account", "Lokales Konto umbenennen", "Renommer le compte local", "Переименовать профиль", "ローカルアカウント名を変更", "로컬 계정 이름 변경", "Renombrar cuenta local", "إعادة تسمية الحساب المحلي")
    _add(T, "pm_rename_prompt", "将本地账户「{old}」重命名为：", "將本機帳戶「{old}」重新命名為：", "Rename local account \"{old}\" to:", "Lokales Konto „{old}“ umbenennen in:", "Renommer le compte « {old} » en :", "Новое имя для профиля «{old}»:", "ローカルアカウント「{old}」の新しい名前：", "로컬 계정 '{old}'의 새 이름:", "Renombrar cuenta «{old}» a:", "إعادة تسمية الحساب «{old}» إلى:")
    _add(T, "pm_err_empty", "账户名称不能为空", "帳戶名稱不能為空", "Account name cannot be empty", "Kontoname darf nicht leer sein", "Le nom ne peut pas être vide", "Имя профиля не может быть пустым", "アカウント名は空にできません", "계정 이름은 비워 둘 수 없습니다", "El nombre no puede estar vacío", "لا يمكن أن يكون الاسم فارغًا")
    _add(T, "pm_err_invalid", "账户名称不能包含特殊路径字符（<>:\"/\\|?*）或使用保留名", "帳戶名稱不能包含特殊路徑字元（<>:\"/\\|?*）或使用保留名", "Name cannot contain path characters (<>:\"/\\|?*) or reserved names", "Ungültige Zeichen (<>:\"/\\|?*) oder reservierter Name", "Caractères interdits (<>:\"/\\|?*) ou nom réservé", "Недопустимые символы (<>:\"/\\|?*) или системное имя", "使用できない記号（<>:\"/\\|?*）または予約名が含まれています", "허용되지 않는 문자(<>:\"/\\|?*) 또는 예약된 이름입니다", "Caracteres no permitidos (<>:\"/\\|?*) o nombre reservado", "يحتوي الاسم على رموز غير مسموحة أو اسم محجوز")
    _add(T, "pm_err_exists", "已存在同名的本地账户", "已存在同名的本機帳戶", "A local account with this name already exists", "Ein Konto mit diesem Namen existiert bereits", "Un compte portant ce nom existe déjà", "Профиль с таким именем уже существует", "同じ名前のローカルアカウントが既に存在します", "이미 같은 이름의 로컬 계정이 존재합니다", "Ya existe una cuenta local con ese nombre", "يوجد حساب محلي بهذا الاسم بالفعل")
    _add(T, "pm_del_title", "删除本地账户", "刪除本機帳戶", "Delete Local Account", "Lokales Konto löschen", "Supprimer le compte local", "Удалить локальный профиль", "ローカルアカウントを削除", "로컬 계정 삭제", "Eliminar cuenta local", "حذف الحساب المحلي")
    _add(T, "pm_del_confirm", "确定永久删除本地账户「{name}」及其所有词库和学习记录吗？此操作无法撤销。", "確定永久刪除本機帳戶「{name}」及其所有詞庫和學習紀錄嗎？此操作無法復原。", "Permanently delete local account \"{name}\" and all of its decks and history? This cannot be undone.", "Lokales Konto „{name}“ samt aller Stapel und Daten dauerhaft löschen? Nicht rückgängig machbar.", "Supprimer définitivement le compte « {name} » ainsi que tous ses paquets et données ?", "Удалить локальный профиль «{name}» со всеми колодами и историей? Действие необратимо.", "ローカルアカウント「{name}」とすべての単語帳・履歴を完全に削除しますか？元に戻せません。", "로컬 계정 '{name}' 및 모든 단어장과 기록을 영구 삭제할까요? 되돌릴 수 없습니다.", "¿Eliminar permanentemente la cuenta «{name}» con todos sus mazos e historial?", "هل تريد حذف الحساب المحلي «{name}» وجميع مجموعاته وسجلاته نهائيًا؟ لا يمكن التراجع.")
    _add(T, "pm_switch_after_create", "已创建本地账户「{name}」，是否立即切换过去？", "已建立本機帳戶「{name}」，是否立即切換過去？", "Created local account \"{name}\". Switch to it now?", "Konto „{name}“ erstellt. Jetzt dorthin wechseln?", "Compte « {name} » créé. Basculer maintenant ?", "Профиль «{name}» создан. Переключиться сейчас?", "ローカルアカウント「{name}」を作成しました。今すぐ切り替えますか？", "로컬 계정 '{name}'이(가) 생성되었습니다. 지금 전환할까요?", "Cuenta «{name}» creada. ¿Cambiar a ella ahora?", "تم إنشاء الحساب المحلي «{name}». هل تريد التبديل إليه الآن؟")
    _add(T, "pm_created_toast", "已创建本地账户「{name}」", "已建立本機帳戶「{name}」", "Local account \"{name}\" created", "Konto „{name}“ erstellt", "Compte « {name} » créé", "Профиль «{name}» создан", "ローカルアカウント「{name}」を作成しました", "로컬 계정 '{name}' 생성 완료", "Cuenta «{name}» creada", "تم إنشاء الحساب المحلي «{name}»")
    _add(T, "pm_renamed_toast", "已重命名为「{name}」", "已重新命名為「{name}」", "Renamed to \"{name}\"", "Umbenannt in „{name}“", "Renommé en « {name} »", "Переименовано в «{name}»", "「{name}」に名前を変更しました", "'{name}'(으)로 이름이 변경되었습니다", "Renombrado a «{name}»", "تمت إعادة التسمية إلى «{name}»")
    _add(T, "pm_deleted_toast", "已删除本地账户「{name}」", "已刪除本機帳戶「{name}」", "Deleted local account \"{name}\"", "Konto „{name}“ gelöscht", "Compte « {name} » supprimé", "Профиль «{name}» удалён", "ローカルアカウント「{name}」を削除しました", "로컬 계정 '{name}' 삭제됨", "Cuenta «{name}» eliminada", "تم حذف الحساب المحلي «{name}»")
    _add(T, "pm_switching_toast", "正在切换到「{name}」…", "正在切換到「{name}」…", "Switching to \"{name}\"…", "Wechsle zu „{name}“…", "Passage à « {name} »…", "Переключение на «{name}»…", "「{name}」へ切り替えています…", "'{name}'(으)로 전환 중…", "Cambiando a «{name}»…", "جارٍ التبديل إلى «{name}»…")

    _add(T, "eng_title", "底层引擎高级设置", "底層引擎進階設定", "Advanced Engine Settings", "Erweiterte Engine-Einstellungen", "Paramètres avancés du moteur", "Расширенные настройки движка", "エンジン詳細設定", "고급 엔진 설정", "Ajustes avanzados del motor", "إعدادات المحرك المتقدمة")
    _add(T, "eng_sub", "管理图形渲染驱动、全局界面缩放、调度日程切分与本地自动备份策略", "管理圖形渲染驅動、全域介面縮放、排程日程切分與本機自動備份策略", "Configure graphics driver, UI scaling, scheduling rollover, and local auto-backup retention", "Grafiktreiber, UI-Skalierung, Tageswechsel und lokale Sicherungsregeln konfigurieren", "Configurer le pilote graphique, l'échelle UI, le changement de jour et les sauvegardes automatiques", "Настройка графического драйвера, масштаба, смены дня и автосохранения", "描画ドライバ・UI倍率・日付切替・自動バックアップ設定を管理します", "그래픽 드라이버, UI 배율, 날짜 전환 및 로컬 자동 백업 정책을 관리합니다", "Configura el controlador gráfico, escala UI, cambio de día y copias automáticas", "إدارة محرك العرض وتكبير الواجهة وتبديل اليوم وسياسة النسخ الاحتياطي التلقائي")
    _add(T, "eng_sec_display", "显示与图形渲染", "顯示與圖形渲染", "Display & Graphics", "Anzeige & Grafik", "Affichage et rendu", "Отображение и графика", "表示とグラフィック描画", "디스플레이 및 그래픽", "Pantalla y gráficos", "العرض والرسوميات")
    _add(T, "eng_video_lbl", "显示驱动：", "顯示驅動：", "Video Driver:", "Grafiktreiber:", "Pilote vidéo :", "Видеодрайвер:", "描画ドライバ：", "비디오 드라이버:", "Controlador de vídeo:", "محرك العرض:")
    _add(T, "eng_video_d3d", "Direct3D（Windows 默认）", "Direct3D（Windows 預設）", "Direct3D (Windows Default)", "Direct3D (Windows-Standard)", "Direct3D (Windows par défaut)", "Direct3D (по умолчанию Windows)", "Direct3D（Windows 既定）", "Direct3D (Windows 기본)", "Direct3D (predeterminado)", "Direct3D (افتراضي)")
    _add(T, "eng_video_gl", "OpenGL（兼容模式）", "OpenGL（相容模式）", "OpenGL (Compatibility)", "OpenGL (Kompatibilität)", "OpenGL (Compatibilité)", "OpenGL (совместимость)", "OpenGL（互換モード）", "OpenGL (호환 모드)", "OpenGL (compatibilidad)", "OpenGL (التوافق)")
    _add(T, "eng_video_angle", "ANGLE", "ANGLE", "ANGLE", "ANGLE", "ANGLE", "ANGLE", "ANGLE", "ANGLE", "ANGLE", "ANGLE")
    _add(T, "eng_video_vulkan", "Vulkan", "Vulkan", "Vulkan", "Vulkan", "Vulkan", "Vulkan", "Vulkan", "Vulkan", "Vulkan", "Vulkan")
    _add(T, "eng_video_sw", "软件渲染（低功耗 / 排错）", "軟體渲染（低功耗 / 排錯）", "Software (Safe Fallback)", "Software-Rendering (Sicher)", "Rendu logiciel (Secours)", "Программный (безопасный)", "ソフトウェア描画（安全）", "소프트웨어 렌더링 (안전)", "Software (seguro)", "عرض برمجي (آمن)")
    _add(T, "eng_scale_lbl", "界面缩放：", "介面縮放：", "UI Scale:", "UI-Skalierung:", "Échelle de l'interface :", "Масштаб интерфейса:", "UI 拡大率：", "UI 배율:", "Escala de interfaz:", "حجم الواجهة:")
    _add(T, "eng_reduce_motion", "减少界面动效（降低过渡动画，适合低性能设备）", "減少介面動效（降低過渡動畫，適合低效能裝置）", "Reduce motion (minimal transitions for lighter performance)", "Bewegungen reduzieren (weniger Animationen)", "Réduire les animations de l'interface", "Уменьшить анимации интерфейса", "モーションを減らす（アニメーションを最小化）", "애니메이션 줄이기 (저사양 기기 권장)", "Reducir animaciones de la interfaz", "تقليل حركات الواجهة")
    _add(T, "eng_reset_win", "重置所有窗口位置与大小", "重設所有視窗位置與大小", "Reset Window Sizes & Positions", "Fenstergrößen zurücksetzen", "Réinitialiser la taille des fenêtres", "Сбросить размеры и позиции окон", "ウィンドウサイズと位置をリセット", "모든 창 크기 및 위치 초기화", "Restablecer tamaño de ventanas", "إعادة ضبط أحجام النوافذ")
    _add(T, "eng_reset_win_ok", "已重置窗口位置与大小，下次打开窗口将恢复默认布局", "已重設視窗位置與大小，下次開啟視窗將恢復預設版面", "Window sizes and positions reset to defaults", "Fenstergrößen wurden zurückgesetzt", "Tailles et positions des fenêtres réinitialisées", "Размеры и позиции окон сброшены", "ウィンドウサイズと位置をリセットしました", "창 크기와 위치가 기본값으로 초기화되었습니다", "Tamaño y posición de ventanas restablecidos", "تمت إعادة ضبط أحجام ومواقع النوافذ")
    _add(T, "eng_sec_sched", "记忆调度与专注引擎", "記憶排程與專注引擎", "Scheduling & Review Engine", "Zeitplanung & Lern-Engine", "Planification et moteur d'étude", "Планировщик и движок повторения", "スケジューリングと学習エンジン", "스케줄링 및 복습 엔진", "Motor de programación y estudio", "محرك الجدولة والمراجعة")
    _add(T, "eng_rollover_lbl", "新一天切换时间：", "新一天切換時間：", "Next Day Starts At:", "Neuer Tag beginnt um:", "Nouveau jour à partir de :", "Начало нового дня:", "日付の切替時刻：", "하루 시작 시각:", "El nuevo día empieza a las:", "بداية اليوم الجديد:")
    _add(T, "eng_rollover_sfx", " 点（午夜后小时）", " 點（午夜後小時）", " h past midnight", " Uhr nach Mitternacht", " h après minuit", " ч после полуночи", " 時（深夜0時基準）", "시 (자정 기준)", " h tras medianoche", " ساعة بعد منتصف الليل")
    _add(T, "eng_learnahead_lbl", "提前学习上限：", "提前學習上限：", "Learn Ahead Limit:", "Vorauslernen-Limit:", "Limite d'apprentissage anticipé :", "Лимит опережающего изучения:", "先取り学習の上限：", "미리 학습 제한:", "Límite de adelanto:", "حد التعلّم المسبق:")
    _add(T, "eng_min_sfx", " 分钟", " 分鐘", " min", " Min.", " min", " мин", " 分", "분", " min", " دقيقة")
    _add(T, "eng_timebox_lbl", "单次专注计时：", "單次專注計時：", "Timebox Limit (0 = off):", "Zeitlimit (0 = aus):", "Minuteur de session (0 = désactivé) :", "Таймер сессии (0 = выкл):", "タイムボックス（0で無効）：", "집중 타이머 (0 = 끔):", "Límite de tiempo (0 = desact.):", "مؤقت التركيز (0 = إيقاف):")
    _add(T, "eng_interrupt_audio", "翻面或作答时自动打断当前正在播放的语音", "翻面或作答時自動打斷目前正在播放的語音", "Interrupt current audio playback when answering", "Laufendes Audio beim Antworten unterbrechen", "Interrompre l'audio en cours lors de la réponse", "Прерывать текущее аудио при ответе", "解答時に再生中の音声を自動停止する", "답변 시 재생 중인 음성 자동 중단", "Interrumpir el audio actual al responder", "إيقاف الصوت الجاري عند الإجابة")
    _add(T, "eng_sec_backup", "本地自动备份策略", "本機自動備份策略", "Local Automatic Backups", "Lokale automatische Sicherungen", "Sauvegardes automatiques locales", "Локальное авторезервирование", "ローカル自動バックアップ設定", "로컬 자동 백업 정책", "Copias de seguridad automáticas", "النسخ الاحتياطي التلقائي المحلي")
    _add(T, "eng_bk_interval_lbl", "最小备份间隔：", "最小備份間隔：", "Minimum Interval:", "Mindestintervall:", "Intervalle minimal :", "Минимальный интервал:", "最小バックアップ間隔：", "최소 백업 간격:", "Intervalo mínimo:", "الفاصل الزمني الأدنى:")
    _add(T, "eng_bk_daily_lbl", "每日保留：", "每日保留：", "Daily:", "Täglich:", "Quotidiens :", "Дневных:", "日次保持：", "일간 보관:", "Diarias:", "يوميًا:")
    _add(T, "eng_bk_weekly_lbl", "每周保留：", "每週保留：", "Weekly:", "Wöchentlich:", "Hebdo :", "Недельных:", "週次保持：", "주간 보관:", "Semanales:", "أسبوعيًا:")
    _add(T, "eng_bk_monthly_lbl", "每月保留：", "每月保留：", "Monthly:", "Monatlich:", "Mensuels :", "Месячных:", "月次保持：", "월간 보관:", "Mensuales:", "شهريًا:")
    _add(T, "eng_restart_note", "部分底层设置将在重启 Antiempty Desk 后生效。", "部分底層設定將在重啟 Antiempty Desk 後生效。", "Some engine settings take effect after restarting Antiempty Desk.", "Einige Einstellungen werden nach einem Neustart von Antiempty Desk wirksam.", "Certains paramètres prendront effet après le redémarrage d'Antiempty Desk.", "Некоторые настройки вступят в силу после перезапуска Antiempty Desk.", "一部の設定は Antiempty Desk の再起動後に反映されます。", "일부 엔진 설정은 Antiempty Desk를 다시 시작한 후 적용됩니다.", "Algunos ajustes surtirán efecto tras reiniciar Antiempty Desk.", "تسري بعض إعدادات المحرك بعد إعادة تشغيل Antiempty Desk.")
    _add(T, "eng_saved_toast", "底层引擎设置已保存", "底層引擎設定已儲存", "Engine settings saved", "Engine-Einstellungen gespeichert", "Paramètres du moteur enregistrés", "Настройки движка сохранены", "エンジン設定を保存しました", "엔진 설정이 저장되었습니다", "Ajustes del motor guardados", "تم حفظ إعدادات المحرك")

    # ---- v1.0.06: Deck Rhythm Dialog Upgrade, Finished Overview Word Preview, Stats Vocab Book & Unified Terminology ----
    _add(T, "appearance_language", "外观、语言与词库补全", "外觀、語言與詞庫補全", "Appearance, languages and enrichment", "Darstellung, Sprachen und Ergänzungen", "Apparence, langues et enrichissement", "Оформление, языки и дополнение", "外観・言語・デッキ補完", "화면, 언어 및 덱 보완", "Apariencia, idiomas y contenido", "المظهر واللغات وإكمال المحتوى")
    _add(T, "version_updates", "版本更新", "版本更新", "Updates", "Updates", "Mises à jour", "Обновления", "アップデート", "업데이트", "Actualizaciones", "التحديثات")
    _add(T, "series_option", "连续加练 · 从所选组起，跨组补足 20 张", "連續加練 · 從所選組開始，跨組補足 20 張", "Continue across groups · Up to 20 cards from the selected group onward", "Gruppenübergreifend üben · Ab der gewählten Gruppe bis zu 20 Karten", "Enchaîner les groupes · Jusqu’à 20 cartes à partir du groupe choisi", "Подряд до 20 карточек, начиная с выбранной группы", "連続練習 · 選択したグループから順に最大20枚", "연속 연습 · 선택한 그룹부터 순서대로 최대 20장", "Práctica continua · Hasta 20 tarjetas desde el grupo elegido", "تدريب متواصل · حتى 20 بطاقة بدءًا من المجموعة المختارة")
    _add(T, "series_next", "下一轮 · {n} 张", "下一輪 · {n} 張", "Next round · {n} cards", "Nächste Runde · {n} Karten", "Série suivante · {n} cartes", "Далее · {n} карт.", "次のラウンド · {n} 枚", "다음 연습 · {n}장", "Siguiente ronda · {n} tarjetas", "الجولة التالية · {n} بطاقة")
    _add(T, "recall_hide", "遮住试拼", "遮住試拼", "Hide and spell", "Verdecken und üben", "Masquer le mot", "Скрыть слово", "隠して入力", "가리고 쓰기", "Ocultar y escribir", "إخفاء الكلمة وكتابتها")
    _add(T, "recall_show", "显示原词", "顯示原詞", "Show word", "Wort zeigen", "Afficher le mot", "Показать слово", "単語を表示", "단어 보기", "Ver palabra", "إظهار الكلمة")
    _add(T, "contributors", '贡献者名单', '貢獻者名單', 'Contributors', 'Mitwirkende', 'Contributeurs', 'Участники', '貢献者一覧', '기여자 목록', 'Colaboradores', 'المساهمون')
    _add(T, "individual_support", '个人 · 赞助 120 美元', '個人 · 贊助 120 美元', 'Individual · US$120 sponsored', 'Privatperson · 120 US-Dollar gespendet', 'Particulier · Don de 120 $ US', 'Частное лицо · Поддержка 120 долл. США', '個人 · 120米ドルの支援', '개인 · 미화 120달러 후원', 'Particular · Aporte de 120 USD', 'فرد · دعم بقيمة 120 دولارًا أمريكيًا')
    _add(T, "contribution_work", '软件现代化设计、重构与开发\n实用功能新增与优化\n测试与审校\n算法优化', '軟體現代化設計、重構與開發\n實用功能新增與優化\n測試與審校\n演算法優化', 'Modern design, refactoring and development\nNew features and improvements\nTesting and proofreading\nAlgorithm optimization', 'Modernes Design, Refactoring und Entwicklung\nNeue und verbesserte Funktionen\nTests und Korrekturlesen\nOptimierung der Algorithmen', 'Modernisation, refonte et développement\nAjout et amélioration de fonctionnalités\nTests et relecture\nOptimisation des algorithmes', 'Обновление дизайна, рефакторинг и разработка\nНовые функции и улучшения\nТестирование и вычитка\nОптимизация алгоритмов', 'デザインの刷新、リファクタリングと開発\n便利な機能の追加と改善\nテストと校正\nアルゴリズムの最適化', '디자인 현대화, 리팩터링 및 개발\n실용 기능 추가 및 개선\n테스트 및 교정\n알고리즘 최적화', 'Diseño moderno, refactorización y desarrollo\nNuevas funciones y mejoras\nPruebas y revisión\nOptimización de algoritmos', 'تحديث التصميم وإعادة هيكلة البرنامج وتطويره\nإضافة ميزات عملية وتحسينها\nالاختبار والتدقيق\nتحسين الخوارزميات')
    _add(T, "health_filter", '按词条、语种代码或编号筛选', '依詞條、語言代碼或編號篩選', 'Filter by entry, language code or ID', 'Nach Eintrag, Sprachcode oder ID filtern', 'Filtrer par entrée, code de langue ou ID', 'Слово, код языка или номер', '単語、言語コード、ID で絞り込み', '단어, 언어 코드 또는 ID로 검색', 'Filtrar por palabra, código de idioma o ID', 'تصفية حسب الكلمة أو رمز اللغة أو الرقم')
    _add(T, "health_matches", '补齐匹配项缺音', '補齊符合項缺音', 'Repair matching audio', 'Treffer vertonen', 'Compléter les résultats', 'Озвучить найденные', '検索結果の音声を補完', '검색 결과 음성 추가', 'Completar resultados', 'إكمال صوت النتائج')
    _add(T, "get_decks", "获取词库", "取得詞庫", "Get decks", "Stapel entdecken", "Obtenir des paquets", "Найти колоды", "デッキを入手", "덱 가져오기", "Obtener mazos", "الحصول على مجموعات")
    _add(T, "queue_new", "新词", "新詞", "New", "Neu", "Inédits", "Новые", "新規", "신규", "Nuevas", "جديد")
    _add(T, "queue_learning", "学习中", "學習中", "Learning", "Lernen", "En cours", "Учим", "学習中", "학습 중", "En curso", "قيد التعلم")
    _add(T, "queue_review", "待复习", "待複習", "Review", "Fällig", "À revoir", "Повтор", "復習", "복습", "Repaso", "مراجعة")
    _add(T, "deck_hdr_vocab_lib", "词库", "詞庫", "Vocabulary Decks", "Wortschatz", "Listes de vocabulaire", "Словари", "単語帳", "단어장", "Mazos de vocabulario", "قوائم المفردات")
    _add(T, "plan_dlg_heading", "学习节奏与计划", "學習節奏與計畫", "Study Pace & Schedule", "Lerntempo & Zeitplan", "Rythme et plan d'étude", "Темп и план обучения", "学習ペースとスケジュール", "학습 페이스 및 계획", "Ritmo y plan de estudio", "وتيرة وخطة الدراسة")
    _add(T, "plan_deck_lbl", "当前词库：", "目前詞庫：", "Target Deck:", "Aktueller Stapel:", "Paquet ciblé :", "Текущий словарь:", "対象単語帳：", "대상 단어장:", "Mazo actual:", "المجموعة الحالية:")
    _add(T, "plan_preset_lbl", "排期方案：", "排期方案：", "Schedule Preset:", "Zeitplan-Vorlage:", "Modèle de plan :", "Схема расписания:", "スケジュール案：", "스케줄 프리셋:", "Plan de horarios:", "نموذج الجدولة:")
    _add(T, "plan_clone_preset_btn", "创建独立方案", "建立獨立方案", "Dedicated Preset", "Eigene Vorlage", "Modèle dédié", "Отдельная схема", "独立プラン作成", "독립 프리셋", "Plan independiente", "نموذج مستقل")
    _add(T, "plan_cloned_toast", "已为「{name}」创建独立排期方案，修改参数不会影响其他词库", "已為「{name}」建立獨立排期方案，修改參數不會影響其他詞庫", "Created dedicated preset for \"{name}\" — edits won't affect other decks", "Eigene Vorlage für „{name}“ erstellt – andere Stapel bleiben unberührt", "Modèle dédié créé pour « {name} » — les autres paquets restent inchangés", "Создана отдельная схема для «{name}» — другие словари не затронуты", "「{name}」専用の独立プランを作成しました（他の単語帳に影響しません）", "'{name}' 전용 독립 프리셋을 생성했습니다 (다른 단어장에 영향 없음)", "Plan independiente creado para «{name}» sin afectar otros mazos", "تم إنشاء نموذج مستقل لـ «{name}» دون التأثير على المجموعات الأخرى")
    _add(T, "plan_adv_btn", "高级排期参数…", "進階排期參數…", "Advanced Scheduling…", "Erweiterte Planung…", "Paramètres avancés…", "Расширенные параметры…", "高度なスケジュール設定…", "고급 스케줄 설정…", "Ajustes avanzados…", "إعدادات الجدولة المتقدمة…")
    _add(T, "plan_adv_title", "高级排期与 FSRS 参数", "進階排期與 FSRS 參數", "Advanced Scheduling & FSRS", "Erweiterte Planung & FSRS", "Planification avancée et FSRS", "Расширенная планировка FSRS", "高度なスケジュール・FSRS設定", "고급 스케줄 및 FSRS 설정", "Programación avanzada y FSRS", "الجدولة المتقدمة وFSRS")
    _add(T, "plan_adv_sub", "精细调节方案与排期「{preset}」", "精細調整方案與排程「{preset}」", "Fine-tune the plan and schedule for \"{preset}\"", "Plan und Zeitplan für „{preset}“ feinjustieren", "Ajuster finement le plan et le calendrier « {preset} »", "Тонкая настройка плана и расписания «{preset}»", "プランとスケジュール「{preset}」を細かく調整", "계획 및 일정 「{preset}」 세부 조정", "Ajustar con precisión el plan y la programación de «{preset}»", "ضبط دقيق للخطة والجدول الزمني «{preset}»")
    _add(T, "plan_adv_learn_steps", "新词学习步骤（分钟）：", "新詞學習步驟（分鐘）：", "Learning Steps (min):", "Lernschritte (Min.):", "Étapes d'apprentissage (min) :", "Шаги изучения (мин):", "新規学習ステップ（分）：", "새 단어 학습 단계 (분):", "Pasos aprendizaje (min):", "خطوات التعلّم (دقيقة):")
    _add(T, "plan_adv_relearn_steps", "遗忘重学步骤（分钟）：", "遺忘重學步驟（分鐘）：", "Relearning Steps (min):", "Wiederlernschritte (Min.):", "Étapes de réapprentissage (min) :", "Шаги переучивания (мин):", "再学習ステップ（分）：", "재학습 단계 (분):", "Pasos reaprendizaje (min):", "خطوات إعادة التعلّم (دقيقة):")
    _add(T, "plan_adv_steps_ph", "例如 1 10（多个数字用空格隔开）", "例如 1 10（多個數字用空格隔開）", "e.g., 1 10 (space-separated minutes)", "z. B. 1 10 (Minuten mit Leerzeichen)", "ex. 1 10 (minutes séparées par espace)", "Напр. 1 10 (минуты через пробел)", "例：1 10（スペース区切り・分単位）", "예: 1 10 (공백으로 구분, 분 단위)", "Ej.: 1 10 (minutos separados por espacio)", "مثال: 1 10 (دقائق مفصولة بمسافة)")
    _add(T, "plan_adv_max_ivl", "最长复习间隔（天）：", "最長複習間隔（天）：", "Maximum Interval (days):", "Max. Intervall (Tage):", "Intervalle maximum (jours) :", "Макс. интервал (дней):", "最大復習間隔（日）：", "최대 복습 간격 (일):", "Intervalo máximo (días):", "أقصى فاصل مراجعة (أيام):")
    _add(T, "plan_adv_leech_fails", "顽固词遗忘阈值（次）：", "頑固詞遺忘閾值（次）：", "Leech Threshold (lapses):", "Lernbremse nach (Fehlern):", "Seuil de sangsue (oublis) :", "Порог трудного слова:", "苦手語しきい値（忘却回数）：", "어려운 단어 임계값 (오답 수):", "Umbral de dificultad (fallos):", "حد الكلمة الصعبة (أخطاء):")
    _add(T, "plan_adv_new_order", "新词推送顺序：", "新詞推送順序：", "New Word Order:", "Reihenfolge neuer Wörter:", "Ordre des nouveaux mots :", "Порядок новых слов:", "新規単語の出題順：", "새 단어 출제 순서:", "Orden de palabras nuevas:", "ترتيب الكلمات الجديدة:")
    _add(T, "plan_adv_order_added", "按词库顺序（推荐）", "按詞庫順序（推薦）", "Deck Order (Recommended)", "Stapel-Reihenfolge (Empfohlen)", "Ordre du paquet (Conseillé)", "По порядку словаря (Реком.)", "単語帳の順番通り（推奨）", "단어장 순서대로 (권장)", "Orden del mazo (Recomendado)", "حسب ترتيب المجموعة (موصى به)")
    _add(T, "plan_adv_order_random", "随机打乱顺序", "隨機打亂順序", "Random Order", "Zufällige Reihenfolge", "Ordre aléatoire", "Случайный порядок", "ランダム順", "무작위 순서", "Orden aleatorio", "ترتيب عشوائي")
    _add(T, "plan_adv_bury_new", "同日自动分散同一词条的新词兄弟项", "同日自動分散同一詞條的新詞兄弟項", "Bury related new siblings until next day", "Verwandte neue Karten bis morgen aussetzen", "Reporter les cartes sœurs nouvelles au lendemain", "Разносить связанные новые слова по дням", "関連する新規カードを翌日に自動分散する", "연관된 새 단어를 다음 날로 자동 분산", "Posponer tarjetas nuevas relacionadas al día siguiente", "تأجيل الكلمات الجديدة المرتبطة لليوم التالي")
    _add(T, "plan_adv_bury_rev", "同日自动分散同一词条的复习兄弟项", "同日自動分散同一詞條的複習兄弟項", "Bury related review siblings until next day", "Verwandte Wiederholungen bis morgen aussetzen", "Reporter les révisions sœurs au lendemain", "Разносить связанные повторения по дням", "関連する復習カードを翌日に自動分散する", "연관된 복습 단어를 다음 날로 자동 분산", "Posponer repasos relacionados al día siguiente", "تأجيل المراجعات المرتبطة لليوم التالي")
    _add(T, "plan_adv_saved_toast", "高级排期参数已更新，点击「保存并生效」写入方案", "進階排期參數已更新，點擊「儲存並生效」寫入方案", "Advanced parameters updated — click Save to apply", "Erweiterte Parameter aktualisiert – zum Anwenden speichern", "Paramètres avancés prêts — cliquez sur Enregistrer", "Параметры обновлены — нажмите «Сохранить»", "高度設定を更新しました。「保存して適用」で反映されます", "고급 설정이 반영되었습니다. '저장 및 적용'을 눌러 확정하세요", "Parámetros actualizados — pulsa Guardar para aplicar", "تم تحديث الإعدادات المتقدمة — انقر حفظ للتطبيق")
    _add(T, "plan_filtered_toast", "当前为临时练习会话，请在上方切换至正式词库进行节奏调整", "目前為臨時練習會話，請在上方切換至正式詞庫進行節奏調整", "Temporary practice session active — switch to a regular deck to edit pace", "Temporäre Übung aktiv – wählen Sie einen regulären Stapel", "Session temporaire active — choisissez un paquet standard", "Активна временная сессия — выберите обычный словарь", "臨時練習中です。通常の単語帳を選んでペース調整してください", "임시 연습 중입니다. 일반 단어장을 선택해 페이스를 조정하세요", "Sesión temporal activa — elige un mazo normal para ajustar el ritmo", "جلسة مؤقتة نشطة — اختر مجموعة عادية لضبط الوتيرة")

    _add(T, "ov_bot_plan", "调整学习节奏", "調整學習節奏", "Tune Study Pace", "Lerntempo anpassen", "Ajuster le rythme", "Настроить темп", "ペース調整", "학습 페이스 조정", "Ajustar ritmo", "ضبط الوتيرة")
    _add(T, "ov_bot_practice", "按组与自由练习", "按組與自由練習", "Groups & Free Practice", "Gruppen & Freies Üben", "Groupes & Pratique libre", "Группы и практика", "グループ・自由練習", "그룹 및 자유 학습", "Grupos y práctica libre", "المجموعات والتدريب الحر")
    _add(T, "ov_bot_enrich", "补全发音与释义", "補全發音與釋義", "Enrich Audio & Info", "Audio & Infos ergänzen", "Compléter audio & sens", "Дополнить аудио и смысл", "音声・訳を補完", "발음 및 뜻 보완", "Completar audio y datos", "إكمال النطق والبيانات")

    _add(T, "fin_rebrush", "重刷一遍", "重刷一遍", "Replay Deck", "Noch einmal üben", "Revoir la liste", "Повторить заново", "もう一度おさらい", "한 번 더 복습", "Repasar de nuevo", "إعادة المراجعة")
    _add(T, "fin_rebrush_tip", "不修改 FSRS 正式记忆排期，立即把本词库再过一遍", "不修改 FSRS 正式記憶排期，立即把本詞庫再過一遍", "Quickly drill this deck again without changing your FSRS schedule", "Diesen Stapel sofort wiederholen ohne den FSRS-Zeitplan zu ändern", "Réviser ce paquet immédiatement sans modifier votre planning FSRS", "Быстро пройти этот словарь ещё раз без изменения расписания FSRS", "FSRS スケジュールを変えずに、この単語帳をもう一度復習します", "FSRS 일정을 변경하지 않고 이 단어장을 바로 한 번 더 연습합니다", "Repasa este mazo al instante sin alterar tu calendario FSRS", "تدرّب على هذه المجموعة مجددًا فورًا دون تغيير جدولة FSRS")
    _add(T, "fin_words_title", "词库速览", "詞庫速覽", "Quick Word Review", "Wort-Schnellübersicht", "Aperçu rapide des mots", "Быстрый просмотр слов", "単語クイック確認", "단어 빠른 훑어보기", "Vista rápida de palabras", "استعراض سريع للكلمات")
    _add(T, "fin_tab_today", "今日已学", "今日已學", "Studied Today", "Heute gelernt", "Étudiés aujourd'hui", "Изучено сегодня", "今日学んだ単語", "오늘 학습", "Estudiadas hoy", "دُرست اليوم")
    _add(T, "fin_tab_tomorrow", "明日计划", "明日計畫", "Due Tomorrow", "Morgen fällig", "Prévus demain", "План на завтра", "明日の予定", "내일 예정", "Para mañana", "خطة الغد")
    _add(T, "fin_tab_all", "全部单词", "全部單詞", "All Words", "Alle Wörter", "Tous les mots", "Все слова", "すべての単語", "전체 단어", "Todas las palabras", "كل الكلمات")
    _add(T, "fin_words_search_ph", "快速筛选词条或释义…", "快速篩選詞條或釋義…", "Filter words or meanings…", "Wörter oder Bedeutungen filtern…", "Filtrer mots ou définitions…", "Фильтр слов и значений…", "単語・意味で絞り込み…", "단어 또는 뜻 검색…", "Filtrar palabras o significados…", "تصفية الكلمات أو المعاني…")
    _add(T, "fin_words_empty_today", "今天还没有在此词库产生复习记录，可切换到「明日计划」或「全部单词」快速浏览。", "今天還沒有在此詞庫產生複習記錄，可切換到「明日計畫」或「全部單詞」快速瀏覽。", "No reviews logged in this deck today — switch to Due Tomorrow or All Words to browse.", "Heute noch keine Wiederholungen in diesem Stapel – wechseln Sie zu Morgen oder Alle Wörter.", "Aucune révision aujourd'hui dans ce paquet — consultez Demain ou Tous les mots.", "Сегодня в этом словаре нет повторений — откройте «План на завтра» или «Все слова».", "今日の復習記録はまだありません。「明日の予定」や「すべての単語」をご覧ください。", "오늘 이 단어장의 복습 기록이 없습니다. '내일 예정'이나 '전체 단어'를 확인해 보세요.", "Sin repasos hoy en este mazo — cambia a Para mañana o Todas las palabras.", "لا توجد مراجعات اليوم في هذه المجموعة — انتقل إلى خطة الغد أو كل الكلمات.")
    _add(T, "fin_words_empty_tomorrow", "明日暂无待复习词条，可切换「全部单词」浏览或点击上方「重刷一遍」。", "明日暫無待複習詞條，可切換「全部單詞」瀏覽或點擊上方「重刷一遍」。", "No words scheduled for tomorrow — browse All Words or click Replay Deck above.", "Morgen keine Wörter fällig – schauen Sie in Alle Wörter oder klicken Sie Noch einmal üben.", "Aucun mot prévu demain — parcourez Tous les mots ou cliquez sur Revoir la liste.", "На завтра повторений нет — откройте «Все слова» или нажмите «Повторить заново».", "明日の復習予定はありません。「すべての単語」か「もう一度おさらい」をご利用ください。", "내일 복습 예정 단어가 없습니다. '전체 단어'를 보거나 '한 번 더 복습'을 눌러보세요.", "Sin palabras previstas mañana — explora Todas las palabras o pulsa Repasar de nuevo.", "لا توجد كلمات مجدولة للغد — تصفح كل الكلمات أو اضغط إعادة المراجعة.")
    _add(T, "fin_words_empty_all", "当前词库暂无词条。", "目前詞庫暫無詞條。", "No words in this deck yet.", "Noch keine Wörter in diesem Stapel.", "Aucun mot dans ce paquet.", "В этом словаре пока нет слов.", "この単語帳にはまだ単語がありません。", "이 단어장에 아직 단어가 없습니다.", "Aún no hay palabras en este mazo.", "لا توجد كلمات في هذه المجموعة بعد.")
    _add(T, "fin_words_more", "展开更多词条（还有 {n} 词）", "展開更多詞條（還有 {n} 詞）", "Show More ({n} remaining)", "Mehr anzeigen (noch {n})", "Afficher plus ({n} restants)", "Показать ещё (осталось {n})", "さらに表示（残り {n} 語）", "더 보기 ({n}개 남음)", "Mostrar más ({n} restantes)", "عرض المزيد (متبقي {n})")
    _add(T, "fin_words_tip", "点击词条查看详情 · 点击 🔊 朗读", "點擊詞條檢視詳情 · 點擊 🔊 朗讀", "Click any word for details · Click 🔊 to listen", "Wort anklicken für Details · 🔊 zum Anhören", "Cliquez sur un mot pour les détails · 🔊 pour écouter", "Нажмите на слово для деталей · 🔊 для озвучки", "単語クリックで詳細表示 · 🔊 で発音再生", "단어 클릭 시 상세 보기 · 🔊 클릭 시 발음", "Clic en una palabra para detalles · 🔊 para escuchar", "انقر على كلمة للتفاصيل · 🔊 للاستماع")
    _add(T, "fin_state_new", "未学", "未學", "New", "Neu", "Nouveau", "Новое", "未学習", "미학습", "Nueva", "جديدة")
    _add(T, "fin_state_learn", "学习中", "學習中", "Learning", "Lernen", "En cours", "Учу", "学習中", "학습 중", "En curso", "قيد التعلم")
    _add(T, "fin_state_mature", "已巩固", "已鞏固", "Mastered", "Gefestigt", "Maîtrisé", "Усвоено", "定着済", "정착됨", "Dominada", "مُتقنة")
    _add(T, "fin_state_lapse", "易错", "易錯", "Tricky", "Knifflig", "Difficile", "Сложное", "苦手", "오답 주의", "Difícil", "صعبة")

    _add(T, "stats_tab_vocab", "生词本", "生詞本", "Vocab Book", "Vokabelheft", "Carnet de mots", "Словарь", "マイ単語帳", "생어장", "Vocabulario", "دفتر الكلمات")
    _add(T, "vb_search_ph", "搜索生词、音标、释义或来源词库…", "搜尋生詞、音標、釋義或來源詞庫…", "Search saved words, phonetics, meanings, or deck…", "Gespeicherte Wörter, Bedeutung oder Stapel suchen…", "Rechercher dans le carnet de mots…", "Поиск по словарю новых слов…", "保存した単語・意味・単語帳を検索…", "저장된 생어, 뜻, 단어장 검색…", "Buscar palabras guardadas, significados o mazo…", "ابحث في الكلمات المحفوظة أو المعاني…")
    _add(T, "vb_filter_all", "全部生词", "全部生詞", "All Saved", "Alle", "Tous", "Все слова", "すべて", "전체", "Todas", "الكل")
    _add(T, "vb_filter_new", "未学", "未學", "Unseen", "Neu", "Nouveaux", "Новые", "未学習", "미학습", "Sin ver", "غير مدروسة")
    _add(T, "vb_filter_learn", "学习中", "學習中", "Learning", "Lernen", "En cours", "Изучаются", "学習中", "학습 중", "Aprendiendo", "قيد التعلم")
    _add(T, "vb_filter_mature", "已巩固", "已鞏固", "Mastered", "Gefestigt", "Maîtrisés", "Усвоенные", "定着済", "정착됨", "Dominadas", "مُتقنة")
    _add(T, "vb_filter_lapse", "易错 / 需重点复习", "易錯 / 需重點複習", "Tricky / Lapsed", "Knifflig", "Difficiles", "Сложные", "苦手・要復習", "오답 주의", "Difíciles", "صعبة / تحتاج مراجعة")
    _add(T, "vb_kpi_total", "收录生词", "收錄生詞", "Saved Words", "Gespeichert", "Mots enregistrés", "Всего слов", "登録単語", "등록 생어", "Palabras", "الكلمات المحفوظة")
    _add(T, "vb_kpi_mature", "已巩固", "已鞏固", "Mastered", "Gefestigt", "Maîtrisés", "Усвоено", "定着済", "정착됨", "Dominadas", "مُتقنة")
    _add(T, "vb_kpi_learn", "学习中", "學習中", "In Progress", "In Arbeit", "En cours", "В процессе", "学習中", "학습 중", "En curso", "قيد التعلّم")
    _add(T, "vb_kpi_mastery", "平均掌握", "平均掌握", "Avg Mastery", "Ø Beherrsch.", "Maîtrise moy.", "Ср. освоение", "平均定着度", "평균 숙련도", "Dominio med.", "متوسط الإتقان")
    _add(T, "vb_btn_add", "+ 记生词", "+ 記生詞", "+ Quick Add", "+ Wort merken", "+ Ajouter", "+ Добавить", "+ 単語追加", "+ 생어 추가", "+ Añadir", "+ إضافة كلمة")
    _add(T, "vb_btn_study", "背诵生词本", "背誦生詞本", "Study Vocab Book", "Vokabelheft üben", "Étudier le carnet", "Учить словарь", "マイ単語帳を学習", "생어장 학습하기", "Estudiar cuaderno", "دراسة دفتر الكلمات")
    _add(T, "vb_empty", "生词本目前为空。点击右上角「+ 记生词」或标记重点生词，即可在此随时查看掌握度并一键复习。", "生詞本目前為空。點擊右上角「+ 記生詞」或標記重點生詞，即可在此隨時檢視掌握度並一鍵複習。", "Your Vocab Book is empty. Click \"+ Quick Add\" or mark words to track mastery and drill them here.", "Ihr Vokabelheft ist leer. Nutzen Sie „+ Wort merken“ oder markieren Sie Wörter zur Nachverfolgung.", "Votre carnet est vide. Cliquez sur « + Ajouter » ou marquez des mots pour suivre leur maîtrise ici.", "Ваш словарь пуст. Нажмите «+ Добавить» или отметьте слова, чтобы отслеживать их усвоение здесь.", "マイ単語帳はまだ空です。「+ 単語追加」やマークした単語の定着度をここで一覧管理できます。", "생어장이 비어 있습니다. '+ 생어 추가' 또는 단어 표시로 숙련도를 한눈에 추적해 보세요.", "Tu cuaderno está vacío. Pulsa «+ Añadir» o marca palabras para seguir su dominio aquí.", "دفتر الكلمات فارغ حاليًا. اضغط «+ إضافة كلمة» أو ضع علامة على الكلمات لمتابعة إتقانها هنا.")
    _add(T, "vb_count_sub", "共 {tot} 词 · 显示 {shown} 词。双击查看详情，点扬声器朗读。", "共 {tot} 詞 · 顯示 {shown} 詞。按兩下查看詳情，點喇叭朗讀。", "{shown} of {tot} words · Double-click for details or use the speaker to listen.", "{shown} von {tot} Wörtern · Doppelklick für Details, Lautsprecher zum Anhören.", "{shown} mots sur {tot} · Double-cliquez pour les détails ou utilisez le haut-parleur.", "Показано {shown} из {tot} · Двойной щелчок — детали, динамик — озвучка.", "全{tot}語中{shown}語を表示 · ダブルクリックで詳細、スピーカーで発音を再生", "총 {tot}개 중 {shown}개 표시 · 더블클릭으로 상세 보기, 스피커로 발음 듣기", "{shown} de {tot} palabras · Haz doble clic para ver detalles o usa el altavoz para escuchar.", "يُعرض {shown} من {tot} · انقر مرتين للتفاصيل أو على مكبر الصوت للاستماع.")
    _add(T, "vb_ov_card_title", "生词本与掌握情况", "生詞本與掌握情況", "Vocab Book & Mastery", "Vokabelheft & Fortschritt", "Carnet de mots et maîtrise", "Словарь и усвоение", "マイ単語帳と定着状況", "생어장 및 숙련도 현황", "Cuaderno de vocabulario", "دفتر الكلمات والإتقان")
    _add(T, "vb_ov_card_btn", "查看生词本", "檢視生詞本", "Open Vocab Book", "Vokabelheft öffnen", "Ouvrir le carnet", "Открыть словарь", "マイ単語帳を開く", "생어장 보기", "Abrir cuaderno", "فتح دفتر الكلمات")
    _add(T, "vb_ov_card_stat", "已收录 {tot} 词 · 已巩固 {mat} 词 · 平均掌握 {pct}%", "已收錄 {tot} 詞 · 已鞏固 {mat} 詞 · 平均掌握 {pct}%", "{tot} saved · {mat} mastered · {pct}% avg mastery", "{tot} gespeichert · {mat} gefestigt · Ø {pct}%", "{tot} enregistrés · {mat} maîtrisés · {pct}% moy.", "Слов: {tot} · усвоено: {mat} · ср. {pct}%", "登録 {tot} 語 · 定着 {mat} 語 · 平均定着 {pct}%", "등록 {tot}개 · 정착 {mat}개 · 평균 {pct}%", "{tot} guardadas · {mat} dominadas · {pct}%", "محفوظ {tot} · متقن {mat} · متوسط {pct}%")

    # ---- v1.1.x: Settings About & Donate Tab ----
    _add(T, "set_tab_about", "关于", "關於", "About", "Über", "À propos", "О программе", "このソフトについて", "정보", "Acerca de", "حول")
    _add(T, "set_about_title", "关于 Antiempty Desk", "關於 Antiempty Desk", "About Antiempty Desk", "Über Antiempty Desk", "À propos d'Antiempty Desk", "О Antiempty Desk", "Antiempty Desk について", "Antiempty Desk 소개", "Acerca de Antiempty Desk", "حول Antiempty Desk")
    _add(T, "set_about_p1", "本软件是一款面向 Windows 桌面端的外语单词与短语学习软件，重构了 Anki 原版交互逻辑与界面设计，保留原生兼容性支持的同时，垂直聚焦于语言学习板块，优化了全局算法的同时增加了一些新的功能，以实现更精准的科学记忆调度和更现代化的使用体验。", "本軟體是一款面向 Windows 桌面端的外語單詞與短語學習軟體，重構了 Anki 原版互動邏輯與介面設計，保留原生相容性支援的同時，垂直聚焦於語言學習板塊，最佳化了全域演算法的同時增加了一些新的功能，以實現更精準的科學記憶排程與更現代化的使用體驗。", "Antiempty Desk is a Windows desktop vocabulary and phrase learning application. Rebuilt with modern interaction design while retaining full native Anki compatibility, it focuses deeply on language learning with enhanced global algorithms and practical features for sharper memory scheduling and a cleaner experience.", "Antiempty Desk ist eine Windows-Desktop-App zum Lernen von Vokabeln und Redewendungen. Sie vereint modernes Design mit voller Anki-Kompatibilität, fokussiert sich auf Sprachlernen und optimiert globale Algorithmen für präzisere Lernplanung.", "Antiempty Desk est une application Windows dédiée à l'apprentissage du vocabulaire et des expressions. Elle repense l'interface d'Anki tout en conservant sa compatibilité native, avec des algorithmes optimisés pour une mémorisation plus précise.", "Antiempty Desk — настольное приложение для Windows для изучения слов и фраз. Оно сочетает обновлённый интерфейс с полной совместимостью Anki и улучшенными алгоритмами научного интервального повторения.", "Antiempty Desk は Windows 向けの外国語単語・フレーズ学習アプリです。Anki の互換性を保ちながら UI と操作性を刷新し、言語学習に特化したアルゴリズム改善と新機能で効率的な記憶定着を実現します。", "Antiempty Desk는 Windows 데스크톱용 외국어 단어·표현 학습 앱입니다. Anki의 네이티브 호환성을 유지하면서 UI와 학습 알고리즘을 전면 개선해 더 정밀한 과학적 암기 스케줄링을 제공합니다.", "Antiempty Desk es una aplicación de escritorio de Windows para aprender vocabulario y frases. Rediseña la experiencia manteniendo compatibilidad nativa con Anki y algoritmos optimizados para una memorización científica más precisa.", "Antiempty Desk هو تطبيق لسطح مكتب Windows لتعلّم المفردات والعبارات، يعيد تصميم تجربة Anki مع الحفاظ على التوافق الأصلي وتحسين الخوارزميات لجدولة ذاكرة أدق وتجربة استخدام عصرية.")
    _add(T, "set_about_p2", "本软件基于开源项目 Anki（GNU AGPLv3）与 FSRS 算法构建，遵循 AGPL-3.0 开源协议。", "本軟體基於開源專案 Anki（GNU AGPLv3）與 FSRS 演算法建構，遵循 AGPL-3.0 開源協議。", "Built on open-source Anki (GNU AGPLv3) and the FSRS algorithm, licensed under GNU AGPL-3.0.", "Basiert auf dem Open-Source-Projekt Anki (GNU AGPLv3) und dem FSRS-Algorithmus unter der AGPL-3.0-Lizenz.", "Basé sur le projet open source Anki (GNU AGPLv3) et l'algorithme FSRS, sous licence GNU AGPL-3.0.", "Основано на открытом проекте Anki (GNU AGPLv3) и алгоритме FSRS, распространяется по лицензии AGPL-3.0.", "オープンソースの Anki（GNU AGPLv3）と FSRS アルゴリズムに基づいて構築され、AGPL-3.0 ライセンスに従います。", "오픈소스 Anki(GNU AGPLv3)와 FSRS 알고리즘을 기반으로 구축되었으며 AGPL-3.0 라이선스를 따릅니다.", "Basado en el proyecto de código abierto Anki (GNU AGPLv3) y el algoritmo FSRS, bajo licencia AGPL-3.0.", "مبني على مشروع Anki مفتوح المصدر (GNU AGPLv3) وخوارزمية FSRS، ويخضع لترخيص AGPL-3.0.")
    _add(T, "set_about_github_btn", "GitHub 开源仓库 ↗", "GitHub 開源倉庫 ↗", "GitHub Repository ↗", "GitHub-Repository ↗", "Dépôt GitHub ↗", "Репозиторий GitHub ↗", "GitHub リポジトリ ↗", "GitHub 저장소 ↗", "Repositorio en GitHub ↗", "مستودع GitHub ↗")
    _add(T, "set_donate_title", "请作者喝杯咖啡", "請作者喝杯咖啡", "Buy the Author a Coffee", "Dem Autor einen Kaffee spendieren", "Offrir un café à l'auteur", "Угостить автора кофе", "開発者にコーヒーを贈る", "개발자에게 커피 한 잔 사주기", "Invitar un café al autor", "ادعم المطوّر بفنجان قهوة")
    _add(T, "set_donate_sub", "Antiempty Desk 免费开源。如果它对你有帮助，欢迎支持后续开发与维护。", "Antiempty Desk 完全開源免費。如果它為你的學習帶來了幫助，歡迎自願贊助支持持續維護與功能迭代。", "Antiempty Desk is completely free and open source. If it helps your studies, voluntary support is warmly appreciated.", "Antiempty Desk ist kostenlos und Open Source. Wenn es dir beim Lernen hilft, freue ich mich über freiwillige Unterstützung.", "Antiempty Desk est gratuit et open source. S'il vous aide dans vos études, votre soutien volontaire est très apprécié.", "Antiempty Desk полностью бесплатен и открыт. Если он помогает вам в учёбе, вы можете добровольно поддержать автора.", "Antiempty Desk は完全無料のオープンソースです。学習のお役に立てたなら、任意のサポートをいただけると励みになります。", "Antiempty Desk는 완전 무료 오픈소스입니다. 학습에 도움이 되었다면 자발적 후원으로 지속적인 개발을 응원해 주세요.", "Antiempty Desk es totalmente gratuito y de código abierto. Si te ayuda en tus estudios, cualquier apoyo voluntario se agradece mucho.", "تطبيق Antiempty Desk مجاني ومفتوح المصدر بالكامل. إذا ساعدك في دراستك، فإن دعمك الطوعي محل تقدير كبير.")
    _add(T, "set_donate_wechat", "微信赞赏", "微信讚賞", "WeChat Pay", "WeChat Pay", "WeChat Pay", "WeChat Pay", "WeChat Pay", "WeChat Pay", "WeChat Pay", "WeChat Pay")
    _add(T, "set_donate_wechat_hint", "微信「扫一扫」赞赏", "微信「掃一掃」讚賞", "Scan with WeChat", "Mit WeChat scannen", "Scanner avec WeChat", "Сканировать в WeChat", "WeChat でスキャン", "WeChat으로 스캔", "Escanear con WeChat", "امسح عبر WeChat")
    _add(T, "set_donate_alipay", "支付宝", "支付寶", "Alipay", "Alipay", "Alipay", "Alipay", "Alipay", "Alipay", "Alipay", "Alipay")
    _add(T, "set_donate_alipay_hint", "支付宝「扫一扫」支持", "支付寶「掃一掃」支持", "Scan with Alipay", "Mit Alipay scannen", "Scanner avec Alipay", "Сканировать в Alipay", "Alipay でスキャン", "Alipay로 스캔", "Escanear con Alipay", "امسح عبر Alipay")
    _add(T, "set_donate_kofi_btn", "Ko-fi 支持（海外支付）↗", "Ko-fi 贊助（PayPal / 信用卡）↗", "Support on Ko-fi ↗", "Auf Ko-fi unterstützen ↗", "Soutenir sur Ko-fi ↗", "Поддержать на Ko-fi ↗", "Ko-fi で支援する ↗", "Ko-fi로 후원하기 ↗", "Apoyar en Ko-fi ↗", "ادعم عبر Ko-fi ↗")
    _add(T, "set_donate_kofi_desc", "支持 PayPal、国际信用卡、Apple Pay 与 Google Pay（无需注册即可打赏）", "支援 PayPal、國際信用卡、Apple Pay 與 Google Pay（無需註冊即可贊助）", "Supports PayPal, Credit/Debit Cards, Apple Pay & Google Pay — no account required", "Unterstützt PayPal, Kreditkarte, Apple Pay & Google Pay – ohne Konto möglich", "Compatible PayPal, carte bancaire, Apple Pay et Google Pay — sans compte requis", "Поддержка PayPal, банковских карт, Apple Pay и Google Pay — регистрация не требуется", "PayPal・クレジットカード・Apple Pay・Google Pay 対応（登録不要）", "PayPal, 해외 카드, Apple Pay, Google Pay 지원 (가입 불필요)", "Compatible con PayPal, tarjetas, Apple Pay y Google Pay — sin registro", "يدعم PayPal والبطاقات الدولية وApple Pay وGoogle Pay دون الحاجة لحساب")
    _add(T, "set_donate_afdian_btn", "爱发电主页 ↗", "愛發電主頁 ↗", "Afdian ↗", "Afdian ↗", "Afdian ↗", "Afdian ↗", "Afdian（愛発電）↗", "Afdian (아이파뎬) ↗", "Afdian ↗", "Afdian ↗")
    _add(T, "set_donate_more_cn", "其他方式（爱发电 / 海外支付）：", "其他方式（愛發電 / 國際支付）：", "More options:", "Weitere Optionen:", "Autres options :", "Другие способы:", "その他の支援方法：", "기타 후원 방법:", "Otras opciones:", "خيارات أخرى:")
    _add(T, "set_donate_more_intl", "国内支付方式（微信赞赏 / 支付宝）：", "其他方式（微信讚賞 / 支付寶）：", "Other options (WeChat Pay & Alipay):", "Weitere Optionen (WeChat Pay & Alipay):", "Autres options (WeChat Pay et Alipay) :", "Другие способы (WeChat Pay и Alipay):", "その他の方法（WeChat Pay・Alipay）：", "기타 방법 (WeChat Pay · Alipay):", "Otras opciones (WeChat Pay y Alipay):", "خيارات أخرى (WeChat Pay وAlipay):")
    _add(T, "set_donate_quote", "“真诚感谢你的关怀，祝你天天开心，学业有成～”", "「真誠感謝你的關懷，祝你天天開心，學業有成～」", "“Thank you sincerely for your support — wishing you joy every day and great success in your studies!”", "„Herzlichen Dank für deine Unterstützung – viel Freude jeden Tag und viel Erfolg beim Lernen!“", "« Merci sincèrement pour votre soutien — je vous souhaite bonheur et pleine réussite dans vos études ! »", "«Искренне благодарю за поддержку! Желаю радости каждый день и больших успехов в учёбе!»", "「温かいご支援に心より感謝いたします。毎日が楽しく、学業が実り多いものになりますように！」", "“따뜻한 응원에 진심으로 감사드립니다. 매일 행복하시고 학업 성취하시길 바랍니다!”", "«¡Muchas gracias por tu apoyo! Te deseo alegría cada día y mucho éxito en tus estudios.»", "«شكرًا جزيلًا لدعمك، أتمنى لك السعادة كل يوم والنجاح والتفوق في دراستك!»")

    return T


TRANSLATIONS: dict[str, dict[str, str]] = _build_translations()


_HANZI_RE = re.compile(r"[\u4E00-\u9FFF]")
_FMT_PH_RE = re.compile(r"\{[a-zA-Z0-9_]+(?:![rsa])?(?::[^{}]+)?\}")
_NON_HANZI_UI_LANGS = frozenset({"en_US", "de_DE", "fr_FR", "ru_RU", "ko_KR", "es_ES", "ar_SA"})


def load_persisted_i18n_cache(mw_ref: Any = None) -> int:
    """Merge persisted runtime UI translation overrides from ui_i18n_cache.json into TRANSLATIONS."""
    try:
        if __package__:
            from . import data_store as _ds
        else:
            import data_store as _ds
        cached = _ds.load_ui_i18n_cache(mw_ref=mw_ref)
    except Exception:
        return 0
    merged = 0
    for l_code, entries in cached.items():
        norm_l = normalize_lang(l_code)
        for key, val in entries.items():
            if not key or not val:
                continue
            bucket = TRANSLATIONS.setdefault(key, {})
            bucket[norm_l] = val
            merged += 1
    return merged


def find_missing_translations(lang: str | None = None) -> list[str]:
    """Return translation keys missing or containing untranslated Hanzi for the target UI language."""
    eff = normalize_lang(lang) if lang is not None else _active_lang
    missing: list[str] = []
    check_hanzi = eff in _NON_HANZI_UI_LANGS
    for key, entry in TRANSLATIONS.items():
        val = str(entry.get(eff) or "").strip()
        if not val:
            missing.append(key)
        elif check_hanzi and _HANZI_RE.search(val):
            missing.append(key)
    return missing


def _translate_ui_text_online(text: str, dst_tl: str, src_tl: str = "en", timeout: float = 3.0) -> str:
    """Translate a UI string online while preserving {placeholder} tokens intact."""
    raw = str(text or "").strip()
    if not raw or not dst_tl or dst_tl == src_tl:
        return ""
    placeholders: list[str] = []

    def _mask(m: re.Match[str]) -> str:
        idx = len(placeholders)
        placeholders.append(m.group(0))
        return f"__SQV{idx}__"

    masked = _FMT_PH_RE.sub(_mask, raw)
    translated = ""
    try:
        u = (
            "https://translate.googleapis.com/translate_a/single?client=gtx"
            f"&sl={urllib.parse.quote(src_tl)}&tl={urllib.parse.quote(dst_tl)}&dt=t&q={urllib.parse.quote(masked)}"
        )
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if isinstance(data, list) and data and isinstance(data[0], list):
            parts = [str(seg[0]) for seg in data[0] if isinstance(seg, list) and seg and seg[0]]
            translated = "".join(parts).strip()
    except Exception:
        translated = ""

    if not translated:
        try:
            u2 = (
                "https://api.mymemory.translated.net/get"
                f"?q={urllib.parse.quote(masked)}&langpair={urllib.parse.quote(src_tl)}|{urllib.parse.quote(dst_tl)}"
            )
            req2 = urllib.request.Request(u2, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req2, timeout=timeout) as resp2:
                d2 = json.loads(resp2.read().decode("utf-8"))
            cand = str((d2.get("responseData") or {}).get("translatedText") or "").strip()
            if cand and "MYMEMORY WARNING" not in cand.upper():
                translated = cand
        except Exception:
            translated = ""

    if not translated:
        return ""

    for idx, orig_ph in enumerate(placeholders):
        token = f"__SQV{idx}__"
        if token in translated:
            translated = translated.replace(token, orig_ph)
        else:
            translated = re.sub(rf"__\s*SQV\s*{idx}\s*__", orig_ph, translated, flags=re.I)
    return translated.strip()


def sync_missing_translations_async(
    lang: str | None = None,
    mw_ref: Any = None,
    on_done_cb: Callable[[int], None] | None = None,
) -> int:
    """Check active UI language for missing/untranslated keys and sync them online in a background thread."""
    eff = normalize_lang(lang) if lang is not None else _active_lang
    load_persisted_i18n_cache(mw_ref=mw_ref)
    missing = find_missing_translations(eff)
    if not missing:
        return 0
    dst_tl = UI_TO_GTX_TL.get(eff, "en")

    with _SYNC_LOCK:
        if eff in _SYNC_IN_FLIGHT:
            return len(missing)
        _SYNC_IN_FLIGHT.add(eff)

    def _worker() -> None:
        synced: dict[str, str] = {}
        try:
            for key in missing:
                entry = TRANSLATIONS.get(key) or {}
                src_txt = str(entry.get("en_US") or "").strip()
                src_tl = "en"
                if not src_txt or _HANZI_RE.search(src_txt):
                    src_txt = str(entry.get("zh_CN") or "").strip()
                    src_tl = "zh-CN"
                if not src_txt:
                    continue
                if dst_tl == src_tl:
                    tr_val = src_txt
                else:
                    tr_val = _translate_ui_text_online(src_txt, dst_tl=dst_tl, src_tl=src_tl, timeout=3.0)
                if tr_val:
                    if eff in _NON_HANZI_UI_LANGS and _HANZI_RE.search(tr_val):
                        continue
                    synced[key] = tr_val
                    TRANSLATIONS.setdefault(key, {})[eff] = tr_val
            if synced:
                try:
                    if __package__:
                        from . import data_store as _ds
                    else:
                        import data_store as _ds
                    _ds.save_ui_i18n_cache(eff, synced, mw_ref=mw_ref)
                except Exception:
                    pass
        finally:
            with _SYNC_LOCK:
                _SYNC_IN_FLIGHT.discard(eff)

        if synced and callable(on_done_cb):
            taskman = getattr(mw_ref, "taskman", None) if mw_ref is not None else None
            if taskman is not None and hasattr(taskman, "run_on_main"):
                try:
                    taskman.run_on_main(lambda n=len(synced): on_done_cb(n))
                    return
                except Exception:
                    pass
            try:
                on_done_cb(len(synced))
            except Exception:
                pass

    threading.Thread(target=_worker, name=f"AntiemptyI18nSync-{eff}", daemon=True).start()
    return len(missing)


def tr(key: str, lang: str | None = None, **kwargs: Any) -> str:
    """Return localized string for key in active (or specified) language."""
    eff = normalize_lang(lang) if lang is not None else _active_lang
    entry = TRANSLATIONS.get(key)
    if entry is None:
        return key
    val = entry.get(eff) or entry.get("en_US") or entry.get("zh_CN") or key
    if kwargs:
        try:
            return val.format(**kwargs)
        except Exception:
            return val
    return val


_TERMS_COPY: dict[str, dict[str, Any]] = {
    "zh_CN": {
        "title": "Antiempty Desk",
        "lead": (
            "Antiempty Desk（以下简称“本软件”）基于开源项目 Anki（GNU AGPLv3）与 FSRS 算法构建，遵循 <b>AGPL-3.0</b> 协议。"
        ),
        "p2": (
            "本软件是一款面向 Windows 桌面端的外语单词与短语学习软件（当前版本 <code>v{ver}</code>），重构了 Anki 原版交互逻辑与界面设计，"
            "并在优化全局算法的同时增加了一些新的功能，以实现更精准的科学记忆调度和更现代化的使用体验。"
        ),
        "p3_pre": "本软件完全开源免费，如有学习需求可前往：",
        "p3_post": "，以便调用代码、查看往期版本，或者提交 Issue。",
        "h_feat": "产品特性",
        "feats": [
            ("现代化界面与交互重构", "优化了 Anki 官方版本界面布局与操作逻辑，提供多种学习模式、浏览界面与错词回炉等实用功能，以提升学习体验。"),
            ("原生支持九种目标语言学习", "目前本软件原生支持英文（en）、德文（de）、法文（fr）、俄文（ru）、中文（zh）、日文（ja）、韩文（ko）、西班牙文（es）与阿拉伯文（ar）的学习、导入与按语言自动排序。"),
            ("记忆调度与学习计划优化", "结合 FSRS 稳态复习负荷模型与三维熟练度算法调优，提升画像分析与每日配额建议精准度。"),
            ("独立桌面发行", "面向 Windows 桌面端构建，默认关闭自动更新与数据同步机制以增强稳定性，如有需要，可自行配置。"),
            ("界面语言支持", "简体中文（zh_CN）、繁体中文（zh_HK）、英文·English（en_US）、德文·Deutsch（de_DE）、法文·Français（fr_FR）、俄文·Русский（ru_RU）、日文·日本語（ja_JP）、韩文·한국어（ko_KR）、西班牙文·Español（es_ES）、阿拉伯文·العربية（ar_SA）。"),
        ],
        "h_use": "获取与使用",
        "uses": [
            '前往仓库页面 <a href="{url}">{url}</a> 下载对应版本的安装包。',
            "在 Windows 环境下完成安装或运行构建后的程序。注意：目前尚未测试 Windows 11 26H2 版本之前的运行兼容性。",
            "如需从源码自行构建与运行修改版本，请参考仓库中的构建说明与依赖配置。",
        ],
        "h_feed": "反馈与参与",
        "feeds": [
            ("往期版本", "可在仓库 Releases / 历史提交中查看与下载往期版本或查看源码。"),
            ("提交 Issue", "使用中遇到 Bug，或有交互、功能相关的想法与建议，欢迎通过 GitHub Issues 反馈。当前正处于早期开发与测试阶段。"),
            ("支持作者", "如本产品对你有所帮助或者你愿意，欢迎点亮 Star 进行支持，感激不尽。"),
        ],
        "h_lic": "开源协议",
        "lics": [
            "本项目基于 GNU AGPL-3.0 协议开源（<code>LICENSE</code> 文件）。由于上游 Anki 采用 AGPLv3 协议，本项目及后续任何修改版本同样须遵守 AGPL-3.0 的相关条款。",
            "本软件为独立桌面衍生发行版，与 Anki 官方团队及 AnkiWeb 服务无官方隶属关系，请勿将本软件混淆为 Anki 官方版本。",
            "用户自行导入的词库与音频资源版权归原权利人所有，请仅用于个人学习用途。",
        ],
    },
    "zh_TW": {
        "title": "Antiempty Desk",
        "lead": "Antiempty Desk（以下簡稱「本軟體」）基於開源專案 Anki（GNU AGPLv3）與 FSRS 演算法建構，遵循 <b>AGPL-3.0</b> 協議。",
        "p2": "本軟體是一款面向 Windows 桌面端的外語單詞與短語學習軟體（目前版本 <code>v{ver}</code>），重構了 Anki 原版互動邏輯與介面設計，並在最佳化全域演算法的同時增加了一些新功能，以實現更精準的科學記憶排程與更現代化的使用體驗。",
        "p3_pre": "本軟體完全開源免費，如有學習與開發需求可前往：",
        "p3_post": "，以便調用程式碼、查看往期版本或提交 Issue。",
        "h_feat": "產品特性",
        "feats": [
            ("現代化介面與互動重構", "最佳化了 Anki 官方版本介面佈局與操作邏輯，提供多種學習模式、瀏覽介面與錯詞回爐等實用功能，以提升學習體驗。"),
            ("原生支援九種目標語言學習", "目前本軟體原生支援英文（en）、德文（de）、法文（fr）、俄文（ru）、中文（zh）、日文（ja）、韓文（ko）、西班牙文（es）與阿拉伯文（ar）的學習與匯入。"),
            ("記憶排程最佳化", "結合 FSRS 演算法與全域增強三維演算法調校，提升學習畫像分析精準度，提供更好的學習效果。"),
            ("獨立桌面發行", "面向 Windows 桌面端建構，預設關閉自動更新與資料同步機制以增強穩定性，如有需要，可自行設定。"),
            ("介面語言支援", "簡體中文（zh_CN）、繁體中文（zh_HK）、英文·English（en_US）、德文·Deutsch（de_DE）、法文·Français（fr_FR）、俄文·Русский（ru_RU）、日文·日本語（ja_JP）、韓文·한국어（ko_KR）、西班牙文·Español（es_ES）、阿拉伯文·العربية（ar_SA）。"),
        ],
        "h_use": "取得與使用",
        "uses": [
            '前往倉庫頁面 <a href="{url}">{url}</a> 下載對應版本的安裝包。',
            "在 Windows 環境下完成安裝或執行建構後的程式。注意：目前尚未測試 Windows 11 26H2 版本之前的執行相容性。",
            "如需從原始碼自行建構與執行修改版本，請參考倉庫中的建構說明與相依設定。",
        ],
        "h_feed": "回饋與參與",
        "feeds": [
            ("往期版本", "可在倉庫 Releases / 歷史提交中查看與下載往期版本或查閱原始碼。"),
            ("提交 Issue", "使用中遇到 Bug，或有互動、功能相關的想法與建議，歡迎透過 GitHub Issues 回饋。目前正處於早期開發與測試階段。"),
            ("支持作者", "若本產品對你有所幫助，歡迎在 GitHub 點亮 Star 支持，感激不盡。"),
        ],
        "h_lic": "開源協議",
        "lics": [
            "本專案基於 GNU AGPL-3.0 協議開源（<code>LICENSE</code> 檔案）。由於上游 Anki 採用 AGPLv3 協議，本專案及後續任何修改版本同樣須遵守 AGPL-3.0 相關條款。",
            "本軟體為獨立桌面衍生發行版，與 Anki 官方團隊及 AnkiWeb 服務無官方隸屬關係，請勿混淆為 Anki 官方版本。",
            "使用者自行匯入的詞庫與音頻資源版權歸原權利人所有，請僅用於個人學習用途。",
        ],
    },
    "en_US": {
        "title": "Antiempty Desk",
        "lead": "Antiempty Desk is built upon the open-source Anki project (GNU AGPLv3) and the FSRS algorithm under the <b>AGPL-3.0</b> license.",
        "p2": "Designed as a modern Windows desktop application for foreign-language vocabulary and phrase mastery (current version <code>v{ver}</code>), it reimagines Anki's interaction flow and visual design while enhancing global scheduling and multi-dimensional proficiency tracking.",
        "p3_pre": "This software is completely free and open source. Visit ",
        "p3_post": " to browse source code, check releases, or submit Issues.",
        "h_feat": "Key Features",
        "feats": [
            ("Modern Interface & Interaction Overhaul", "Streamlined layouts and workflow with multiple study modes, enhanced card browser, and mistake-book consolidation."),
            ("9 Native Study Languages", "Out-of-the-box support for English (en), German (de), French (fr), Russian (ru), Chinese (zh), Japanese (ja), Korean (ko), Spanish (es), and Arabic (ar) decks and pronunciation."),
            ("Optimized Memory Scheduling", "Combines FSRS with a 3D proficiency engine (Reading, Spelling, Listening) for smarter adaptive study advice."),
            ("Standalone Desktop Edition", "Built for Windows desktop with automatic official updates and startup cloud sync turned off by default for stability; configurable anytime."),
            ("10 Interface Languages", "zh_CN, zh_HK/zh_TW, en_US, de_DE, fr_FR, ru_RU, ja_JP, ko_KR, es_ES, and ar_SA."),
        ],
        "h_use": "Download & Usage",
        "uses": [
            'Download the latest release package from <a href="{url}">{url}</a>.',
            "Run on Windows. Note: compatibility on Windows builds earlier than Windows 11 26H2 has not yet been tested.",
            "Refer to repository build instructions if compiling from source.",
        ],
        "h_feed": "Feedback & Contributions",
        "feeds": [
            ("Previous Releases", "View past versions and source commits in GitHub Releases."),
            ("Submit Issues", "Bug reports and feature suggestions are welcome via GitHub Issues (currently in early development & testing)."),
            ("Support", "If you find this project helpful, starring the repository on GitHub is greatly appreciated."),
        ],
        "h_lic": "Open-Source License & Notice",
        "lics": [
            "Open-sourced under GNU AGPL-3.0 (<code>LICENSE</code>). Any derivative or modified distribution must also comply with AGPL-3.0.",
            "Antiempty Desk is an independent derivative distribution and has no official affiliation with the Anki team or AnkiWeb.",
            "All user-imported decks and audio media remain the copyright of their respective owners and are for personal study only.",
        ],
    },
    "de_DE": {
        "title": "Antiempty Desk",
        "lead": "Antiempty Desk basiert auf dem Open-Source-Projekt Anki (GNU AGPLv3) und dem FSRS-Algorithmus unter der Lizenz <b>AGPL-3.0</b>.",
        "p2": "Diese Windows-Desktop-App zum Erlernen fremdsprachiger Vokabeln und Redewendungen (Version <code>v{ver}</code>) überarbeitet die Benutzeroberfläche sowie Interaktionslogik von Anki und ergänzt wissenschaftliche Lernsteuerung.",
        "p3_pre": "Vollständig kostenlos und Open Source unter ",
        "p3_post": " für Quellcode, frühere Versionen und Issue-Meldungen.",
        "h_feat": "Produktmerkmale",
        "feats": [
            ("Modernisiertes UI & Interaktion", "Optimiertes Layout mit flexiblen Lernmodi, erweitertem Kartenbrowser und Fehlerbuch."),
            ("Native Unterstützung für 9 Lernsprachen", "Englisch (en), Deutsch (de), Französisch (fr), Russisch (ru), Chinesisch (zh), Japanisch (ja), Koreanisch (ko), Spanisch (es) und Arabisch (ar)."),
            ("Optimierte Gedächtnisplanung", "FSRS kombiniert mit 3D-Kompetenzprofil (Lesen, Schreiben, Hören)."),
            ("Eigenständige Desktop-Ausgabe", "Stabilitätsorientiert: offizielle Auto-Updates & Start-Sync standardmäßig deaktiviert, jederzeit anpassbar."),
            ("10 Oberflächensprachen", "zh_CN, zh_HK/zh_TW, en_US, de_DE, fr_FR, ru_RU, ja_JP, ko_KR, es_ES, ar_SA."),
        ],
        "h_use": "Bezug & Nutzung",
        "uses": [
            'Laden Sie das Paket unter <a href="{url}">{url}</a> herunter.',
            "Installation/Start unter Windows. Hinweis: Versionen vor Windows 11 26H2 wurden noch nicht getestet.",
            "Hinweise zum Selbstbau finden Sie im Repository.",
        ],
        "h_feed": "Feedback & Mitwirkung",
        "feeds": [
            ("Frühere Versionen", "Unter GitHub Releases einsehbar."),
            ("Issues melden", "Fehler oder Vorschläge bitte über GitHub Issues einreichen (frühe Entwicklungsphase)."),
            ("Unterstützung", "Über einen Stern auf GitHub freuen wir uns sehr."),
        ],
        "h_lic": "Open-Source-Lizenz",
        "lics": [
            "Lizenziert unter GNU AGPL-3.0 (<code>LICENSE</code>). Abgeleitete Versionen müssen ebenfalls AGPL-3.0 einhalten.",
            "Unabhängiges Derivat ohne offizielle Verbindung zum Anki-Team oder AnkiWeb.",
            "Urheberrechte importierter Stapel und Audiodateien verbleiben bei den jeweiligen Rechteinhabern (nur zum Selbststudium).",
        ],
    },
    "fr_FR": {
        "title": "Antiempty Desk",
        "lead": "Antiempty Desk repose sur le projet open source Anki (GNU AGPLv3) et l'algorithme FSRS sous licence <b>AGPL-3.0</b>.",
        "p2": "Conçu pour Windows (version <code>v{ver}</code>), ce logiciel repense l'ergonomie d'Anki pour l'apprentissage des langues étrangères avec une planification mémorielle affinée.",
        "p3_pre": "Entièrement gratuit et open source sur ",
        "p3_post": " pour le code, les versions et les signalements.",
        "h_feat": "Fonctionnalités",
        "feats": [
            ("Interface modernisée", "Nouvelle ergonomie avec des modes adaptés, navigateur enrichi et carnet d'erreurs."),
            ("9 langues natives", "Anglais (en), allemand (de), français (fr), russe (ru), chinois (zh), japonais (ja), coréen (ko), espagnol (es) et arabe (ar)."),
            ("Planification optimisée", "FSRS allié au profil de maîtrise 3D (lecture, écriture, écoute)."),
            ("Édition autonome", "Mises à jour officielles et synchro auto désactivées par défaut pour la stabilité."),
            ("10 langues d'interface", "zh_CN, zh_HK/zh_TW, en_US, de_DE, fr_FR, ru_RU, ja_JP, ko_KR, es_ES, ar_SA."),
        ],
        "h_use": "Téléchargement et utilisation",
        "uses": [
            'Téléchargez l\'installateur sur <a href="{url}">{url}</a>.',
            "Exécutez sous Windows (compatibilité avant Windows 11 26H2 non encore testée).",
            "Consultez le dépôt pour la compilation depuis les sources.",
        ],
        "h_feed": "Retours et contribution",
        "feeds": [
            ("Versions précédentes", "Disponibles dans GitHub Releases."),
            ("Signaler un bug", "Ouvrez une Issue sur GitHub (phase de développement initial)."),
            ("Soutenir", "N'hésitez pas à ajouter une étoile (Star) sur GitHub."),
        ],
        "h_lic": "Licence Open Source",
        "lics": [
            "Publié sous licence GNU AGPL-3.0 (<code>LICENSE</code>).",
            "Distribution dérivée indépendante, sans affiliation officielle avec l'équipe Anki ou AnkiWeb.",
            "Les droits des paquets et audios importés appartiennent à leurs auteurs respectifs (usage personnel uniquement).",
        ],
    },
    "ru_RU": {
        "title": "Antiempty Desk",
        "lead": "Antiempty Desk создан на базе открытого проекта Anki (GNU AGPLv3) и алгоритма FSRS под лицензией <b>AGPL-3.0</b>.",
        "p2": "Настольное приложение для Windows (версия <code>v{ver}</code>) для глубокого изучения иностранной лексики и фраз с обновлённым интерфейсом и улучшенными алгоритмами планирования.",
        "p3_pre": "Полностью бесплатно и с открытым исходным кодом: ",
        "p3_post": " — код, прошлые релизы и отправка Issue.",
        "h_feat": "Особенности продукта",
        "feats": [
            ("Современный интерфейс и логика", "Улучшенная компоновка, гибкий выбор упражнений, обновлённый браузер слов и книга ошибок."),
            ("Нативная поддержка 9 языков", "Английский (en), немецкий (de), французский (fr), русский (ru), китайский (zh), японский (ja), корейский (ko), испанский (es) и арабский (ar)."),
            ("Оптимизация памяти", "Алгоритм FSRS и 3D-оценка навыков (чтение, письмо, аудирование)."),
            ("Независимая сборка", "Автообновления Anki и автосинхронизация отключены по умолчанию для стабильности."),
            ("10 языков интерфейса", "zh_CN, zh_HK/zh_TW, en_US, de_DE, fr_FR, ru_RU, ja_JP, ko_KR, es_ES, ar_SA."),
        ],
        "h_use": "Установка и использование",
        "uses": [
            'Скачайте сборку со страницы <a href="{url}">{url}</a>.',
            "Запустите в Windows (совместимость со сборками старше Windows 11 26H2 пока не тестировалась).",
            "Инструкции по сборке из исходников смотрите в репозитории.",
        ],
        "h_feed": "Обратная связь",
        "feeds": [
            ("Прошлые версии", "Доступны в разделе GitHub Releases."),
            ("Сообщить об ошибке", "Создайте Issue на GitHub (ранняя стадия разработки)."),
            ("Поддержать автора", "Будем благодарны за звезду (Star) на GitHub."),
        ],
        "h_lic": "Открытая лицензия",
        "lics": [
            "Распространяется под GNU AGPL-3.0 (файл <code>LICENSE</code>).",
            "Независимый форк без официальной связи с командой Anki и сервисом AnkiWeb.",
            "Права на импортированные колоды и аудио принадлежат их правообладателям (только для личного обучения).",
        ],
    },
    "ja_JP": {
        "title": "Antiempty Desk",
        "lead": "Antiempty Desk はオープンソースの Anki（GNU AGPLv3）と FSRS アルゴリズムを基盤とし、<b>AGPL-3.0</b> ライセンスに準拠しています。",
        "p2": "Windows デスクトップ向けの外国語単語・フレーズ学習ソフト（現在 <code>v{ver}</code>）として、UI と操作導線を刷新し、精密な忘却曲線スケジューリングと学習体験を提供します。",
        "p3_pre": "完全無料・オープンソースで公開中です：",
        "p3_post": "（ソースコード参照・旧版確認・Issue 投稿）。",
        "h_feat": "主な特長",
        "feats": [
            ("モダンな UI と操作性", "複数の学習モード、単語ブラウザ、苦手単語帳などを統合し学習効率を向上。"),
            ("9言語ネイティブ学習対応", "英語（en）・ドイツ語（de）・フランス語（fr）・ロシア語（ru）・中国語（zh）・日本語（ja）・韓国語（ko）・スペイン語（es）・アラビア語（ar）を標準サポート。"),
            ("記憶スケジュール最適化", "FSRS と 3次元習熟度評価（読解・綴り・聴解）の連携分析。"),
            ("独立デスクトップ版", "安定性のため自動更新と起動時同期は既定オフ。必要に応じて設定可能。"),
            ("10種類の表示言語", "zh_CN, zh_HK/zh_TW, en_US, de_DE, fr_FR, ru_RU, ja_JP, ko_KR, es_ES, ar_SA。"),
        ],
        "h_use": "入手と利用方法",
        "uses": [
            'リポジトリ <a href="{url}">{url}</a> からインストーラ等を入手してください。',
            "Windows 環境で実行してください（注：Windows 11 26H2 以前の互換性は未検証です）。",
            "ソースからのビルド手順はリポジトリを参照してください。",
        ],
        "h_feed": "フィードバックと参加",
        "feeds": [
            ("過去のバージョン", "GitHub Releases より確認・取得できます。"),
            ("Issue の投稿", "不具合報告やご要望は GitHub Issues へお寄せください（初期開発テスト段階）。"),
            ("作者を応援", "お役に立ちましたら GitHub で Star を付けていただけると励みになります。"),
        ],
        "h_lic": "オープンソースライセンス",
        "lics": [
            "GNU AGPL-3.0 ライセンス（<code>LICENSE</code>）の下で公開されています。派生物にも同条項が適用されます。",
            "本ソフトは独立した派生版であり、Anki 公式チームおよび AnkiWeb とは公式な関係はありません。",
            "利用者が取り込んだ単語帳・音声データの著作権は各権利者に帰属します（個人学習用途のみ）。",
        ],
    },
    "ko_KR": {
        "title": "Antiempty Desk",
        "lead": "Antiempty Desk는 오픈소스 프로젝트 Anki(GNU AGPLv3)와 FSRS 알고리즘을 기반으로 구축되었으며 <b>AGPL-3.0</b> 라이선스를 따릅니다.",
        "p2": "Windows 데스크톱용 외국어 단어 및 문장 학습 프로그램(현재 <code>v{ver}</code>)으로, 기존 Anki의 인터페이스와 학습 흐름을 재설계하여 정밀한 기억 스케줄링과 쾌적한 학습 환경을 제공합니다.",
        "p3_pre": "완전 무료 오픈소스입니다. 저장소 주소: ",
        "p3_post": " 에서 소스 코드, 이전 버전, Issue 등록을 이용할 수 있습니다.",
        "h_feat": "제품 특징",
        "feats": [
            ("현대적 UI/UX 재구성", "다양한 학습 모드, 단어 브라우저, 오답노트 등 실용적인 학습 동선을 제공합니다."),
            ("9개 국어 네이티브 지원", "영어(en), 독일어(de), 프랑스어(fr), 러시아어(ru), 중국어(zh), 일본어(ja), 한국어(ko), 스페인어(es), 아랍어(ar) 학습 및 가져오기 지원."),
            ("기억 스케줄 최적화", "FSRS 알고리즘과 3차원 숙련도 분석을 결합해 정밀한 학습 지표를 제공합니다."),
            ("독립 데스크톱 배포판", "안정성을 위해 자동 업데이트와 자동 동기화가 기본 꺼져 있으며 필요 시 직접 켜고 설정할 수 있습니다."),
            ("10개 인터페이스 언어", "zh_CN, zh_HK/zh_TW, en_US, de_DE, fr_FR, ru_RU, ja_JP, ko_KR, es_ES, ar_SA."),
        ],
        "h_use": "설치 및 사용",
        "uses": [
            '저장소 페이지 <a href="{url}">{url}</a> 에서 설치 파일을 다운로드하세요.',
            "Windows 환경에서 실행합니다. (참고: Windows 11 26H2 이전 버전과의 호환성은 아직 검증되지 않았습니다.)",
            "직접 빌드할 경우 저장소의 빌드 가이드를 참고하세요.",
        ],
        "h_feed": "피드백 및 참여",
        "feeds": [
            ("이전 버전", "GitHub Releases 및 커밋 기록에서 확인할 수 있습니다."),
            ("Issue 제보", "버그나 기능 제안은 GitHub Issues로 남겨주세요 (초기 개발 및 테스트 단계)."),
            ("작성자 응원", "도움이 되셨다면 GitHub Star를 눌러 응원해 주시면 감사하겠습니다."),
        ],
        "h_lic": "오픈소스 라이선스",
        "lics": [
            "GNU AGPL-3.0 라이선스(<code>LICENSE</code>)를 따릅니다. 모든 파생 수정본 역시 AGPL-3.0 조항을 준수해야 합니다.",
            "본 프로그램은 독립 파생 배포판이며 Anki 공식 팀 및 AnkiWeb 서비스와 공식적인 관련이 없습니다.",
            "사용자가 가져온 단어장 및 오디오 자료의 저작권은 원권리자에게 있으며 개인 학습 용도로만 사용해야 합니다.",
        ],
    },
    "es_ES": {
        "title": "Antiempty Desk",
        "lead": "Antiempty Desk está basado en el proyecto de código abierto Anki (GNU AGPLv3) y el algoritmo FSRS bajo licencia <b>AGPL-3.0</b>.",
        "p2": "Aplicación de escritorio para Windows (versión <code>v{ver}</code>) diseñada para aprender vocabulario y frases en idiomas extranjeros, con interfaz renovada y programación científica de la memoria.",
        "p3_pre": "Totalmente gratuito y de código abierto en ",
        "p3_post": " para consultar el código, versiones anteriores o enviar incidencias.",
        "h_feat": "Características",
        "feats": [
            ("Interfaz moderna y flujo optimizado", "Diseño depurado con modos de estudio flexibles, navegador mejorado y cuaderno de errores."),
            ("Soporte nativo para 9 idiomas", "Inglés (en), alemán (de), francés (fr), ruso (ru), chino (zh), japonés (ja), coreano (ko), español (es) y árabe (ar)."),
            ("Memoria optimizada", "FSRS combinado con perfil de habilidades 3D (lectura, ortografía y escucha)."),
            ("Edición de escritorio independiente", "Actualizaciones automáticas y sincronización inicial desactivadas por defecto para mayor estabilidad."),
            ("10 idiomas de interfaz", "zh_CN, zh_HK/zh_TW, en_US, de_DE, fr_FR, ru_RU, ja_JP, ko_KR, es_ES, ar_SA."),
        ],
        "h_use": "Obtención y uso",
        "uses": [
            'Descarga el paquete en <a href="{url}">{url}</a>.',
            "Instala o ejecuta en Windows (nota: compatibilidad previa a Windows 11 26H2 aún no probada).",
            "Consulta el repositorio para compilar desde el código fuente.",
        ],
        "h_feed": "Comentarios y colaboración",
        "feeds": [
            ("Versiones anteriores", "Disponibles en GitHub Releases."),
            ("Reportar incidencias", "Abre un Issue en GitHub para bugs o sugerencias (fase inicial de desarrollo)."),
            ("Apoyar el proyecto", "Si te resulta útil, agradeceremos mucho una estrella (Star) en GitHub."),
        ],
        "h_lic": "Licencia de código abierto",
        "lics": [
            "Publicado bajo GNU AGPL-3.0 (archivo <code>LICENSE</code>). Cualquier modificación o derivado debe respetar AGPL-3.0.",
            "Distribución derivada independiente, sin afiliación oficial con el equipo de Anki ni AnkiWeb.",
            "Los derechos de mazos y audios importados pertenecen a sus respectivos autores (solo uso personal).",
        ],
    },
    "ar_SA": {
        "title": "Antiempty Desk",
        "lead": "بُني برنامج Antiempty Desk استنادًا إلى مشروع Anki مفتوح المصدر (GNU AGPLv3) وخوارزمية FSRS وفق رخصة <b>AGPL-3.0</b>.",
        "p2": "تطبيق سطح مكتب لنظام Windows مخصص لتعلّم مفردات اللغات الأجنبية والعبارات (الإصدار الحالي <code>v{ver}</code>)، يعيد تصميم واجهة Anki وتجربة التفاعل مع تحسين جدولة الذاكرة العلمية.",
        "p3_pre": "البرنامج مجاني ومفتوح المصدر بالكامل. تفضل بزيارة ",
        "p3_post": " للاطلاع على الشيفرة البرمجية أو الإصدارات السابقة أو إرسال البلاغات.",
        "h_feat": "مزايا البرنامج",
        "feats": [
            ("واجهة حديثة وتجربة مُحسّنة", "تخطيط منظم مع أوضاع تعلم متعددة ومتصفح بطاقات محسن ودفتر للأخطاء."),
            ("دعم أصلي لـ 9 لغات", "الإنجليزية (en)، الألمانية (de)، الفرنسية (fr)، الروسية (ru)، الصينية (zh)، اليابانية (ja)، الكورية (ko)، الإسبانية (es)، والعربية (ar)."),
            ("تحسين جدولة التذكر", "دمج FSRS مع تقييم المهارات الثلاثي (القراءة، التهجئة، الاستماع)."),
            ("إصدار مكتبي مستقل", "مُعطّل به التحديث والمزامنة التلقائية افتراضيًا لتعزيز الاستقرار، مع إمكانية التفعيل عند الحاجة."),
            ("دعم 10 لغات للواجهة", "zh_CN, zh_HK/zh_TW, en_US, de_DE, fr_FR, ru_RU, ja_JP, ko_KR, es_ES, ar_SA."),
        ],
        "h_use": "التنزيل والاستخدام",
        "uses": [
            'نزّل الحزمة المناسبة من <a href="{url}">{url}</a>.',
            "شغّله على Windows (ملاحظة: لم يتم اختبار التوافق مع الإصدارات السابقة لـ Windows 11 26H2 بعد).",
            "راجع إرشادات البناء في المستودع عند الرغبة في التجميع من المصدر.",
        ],
        "h_feed": "الملاحظات والمساهمة",
        "feeds": [
            ("الإصدارات السابقة", "متاحة عبر GitHub Releases."),
            ("إرسال Issue", "نرحب بتقارير الأخطاء والاقتراحات عبر GitHub Issues (في مرحلة التطوير المبكر)."),
            ("دعم المطور", "يسعدنا وضع نجمة (Star) للمستودع على GitHub إذا أفادك البرنامج."),
        ],
        "h_lic": "ترخيص المصدر المفتوح",
        "lics": [
            "مرخص بموجب GNU AGPL-3.0 (ملف <code>LICENSE</code>)، ويلتزم أي تعديل أو اشتقاق بنفس الشروط.",
            "هذا إصدار مشتق مستقل ولا تربطه أي علاقة رسمية بفريق Anki أو خدمة AnkiWeb.",
            "حقوق المجموعات والملفات الصوتية المستوردة تعود لأصحابها وتُستخدم للتعلم الشخصي فقط.",
        ],
    },
}


def get_app_version() -> str:
    """Read live version string from manifest.json (single source of truth)."""
    m_path = os.path.join(os.path.dirname(__file__), "manifest.json")
    try:
        with open(m_path, "r", encoding="utf-8") as fh:
            ver = str(json.load(fh).get("version") or "").strip()
        if ver:
            return ver
    except Exception:
        pass
    return "1.0.0"


def get_terms_html(lang: str | None = None, night: bool = False) -> str:
    """Return clean Light/Dark theme-aware HTML for the Usage Notice & Guidelines viewer."""
    eff = normalize_lang(lang) if lang is not None else _active_lang
    c = _TERMS_COPY.get(eff) or _TERMS_COPY["zh_CN"]
    url = html.escape(GITHUB_REPO_URL)
    ver = html.escape(get_app_version())
    dir_attr = ' dir="rtl"' if eff == "ar_SA" else ' dir="ltr"'
    fg = "#eceef1" if night else "#0f172a"
    muted = "#b8bcc6" if night else "#334155"
    accent = "#f0a33b" if night else "#2563eb"
    border = "#3a3d44" if night else "#e2e8f0"
    code_bg = "#2e3035" if night else "#eef2f7"

    def _safe_fmt(tpl: str, **kw: str) -> str:
        try:
            return str(tpl).format(**kw)
        except Exception:
            return str(tpl)

    feat_li = "".join(f"<li><b>{html.escape(k)}</b>: {html.escape(v)}</li>" for k, v in c["feats"])
    use_li = "".join(f"<li>{_safe_fmt(u, url=url)}</li>" for u in c["uses"])
    feed_li = "".join(f"<li><b>{html.escape(k)}</b>: {html.escape(v)}</li>" for k, v in c["feeds"])
    lic_li = "".join(f"<li>{item}</li>" for item in c["lics"])
    repo_link = f'<a href="{url}">{url}</a>'
    p2_html = _safe_fmt(c["p2"], ver=ver)

    return (
        f'<html{dir_attr}><head><style>'
        f'body {{ font-family: "Segoe UI Variable", "Segoe UI", "Microsoft YaHei UI", sans-serif; '
        f'color: {fg}; font-size: 13px; line-height: 1.65; margin: 4px 6px 12px 6px; }}'
        f'h2 {{ font-size: 17px; margin: 4px 0 8px 0; color: {fg}; }}'
        f'h3 {{ font-size: 14px; margin: 14px 0 6px 0; color: {fg}; border-bottom: 1px solid {border}; padding-bottom: 4px; }}'
        f'p {{ margin: 6px 0; color: {muted}; }}'
        f'ul, ol {{ margin: 6px 0 8px 0; padding-inline-start: 20px; color: {muted}; }}'
        f'li {{ margin: 4px 0; }}'
        f'a {{ color: {accent}; text-decoration: underline; }}'
        f'code {{ background: {code_bg}; color: {fg}; padding: 1px 5px; border-radius: 4px; font-size: 12px; }}'
        f'hr {{ border: none; border-top: 1px solid {border}; margin: 12px 0; }}'
        f'</style></head><body>'
        f'<h2>{html.escape(c["title"])}</h2>'
        f'<p>{c["lead"]}</p>'
        f'<p>{p2_html}</p>'
        f'<p>{html.escape(c["p3_pre"])}{repo_link}{html.escape(c["p3_post"])}</p>'
        f'<hr/>'
        f'<h3>{html.escape(c["h_feat"])}</h3><ul>{feat_li}</ul>'
        f'<h3>{html.escape(c["h_use"])}</h3><ol>{use_li}</ol>'
        f'<h3>{html.escape(c["h_feed"])}</h3><ul>{feed_li}</ul>'
        f'<h3>{html.escape(c["h_lic"])}</h3><ul>{lic_li}</ul>'
        f'</body></html>'
    )


_INTRO_TEXTS: dict[str, str] = {
    "zh_CN": (
        "【与原版 Anki 的区别与优势】\n"
        "• 开箱即用：原版 Anki 需要手动折腾大量模板与零散插件；本软件将背词、拼写、听读与测试完整整合，解压即可学习。\n"
        "• 现代专注界面：重构极简导航、统一三标签设置与「跟随系统 / 浅色 / 深色」外观切换，去掉低频冗余弹窗。\n"
        "• 补全外语闭环：原生打通“听音—拼写—阅读—错词回炉—阶段自测与正式考试”，避免“只会点简单但写不出、听不懂”。\n"
        "• 本地优先防崩溃：个人数据独立存放，默认关闭官方在线更新避免破坏兼容性，同时保留官方恢复与自建同步/更新接口。\n\n"
        "【核心功能】\n"
        "1. 智能练习与手动模式：音节拼写 / 语境填空 / 纯盲拼 / 看词跟打 / 纯盲听 / 极速听读自由切换，兼顾新词强化与日常速刷。\n"
        "2. 九语种原生支持：自动识别英文、德文、法文、俄文、中文、日文、韩文、西班牙文、阿拉伯文导入词库，提供原生音节切分、特殊字符按键、重音容错、按语言自动排序与双源发音缓存。\n"
        "3. FSRS + 三维能力评估：实时计算阅读、拼写、听说三维熟练度与综合掌握度，智能给出下一步建议，支持自由选组、低权重提前复习、错词本自动沉淀与词条双击详情弹窗。\n"
        "4. 自测与正式考试：支持错词本与已学词抽测、盲听写/盲听选/中译英/英译中（含无匹配陷阱题）、两段式 Enter 快捷键与正式考试回改评分。\n"
        "5. 升级无忧：OTA 或本地更新仅增量替换插件源码，个人词库、错词本与打卡进度全程安全保留。"
    ),
    "zh_TW": (
        "【與原版 Anki 的區別與優勢】\n"
        "• 開箱即用：原版 Anki 需手動折騰大量模板與零散外掛；本軟體將背詞、拼寫、聽讀與測試完整整合，解壓即可學習。\n"
        "• 現代專注介面：重構極簡導覽、統一三標籤設定與「跟隨系統 / 淺色 / 深色」外觀切換。\n"
        "• 補全外語閉環：原生打通「聽音—拼寫—閱讀—錯詞回爐—階段自測與正式考試」。\n"
        "• 本機優先防崩潰：個人資料獨立存放，預設關閉官方線上更新，同時保留自建同步與更新介面。\n\n"
        "【核心功能】\n"
        "1. 智慧練習與手動模式：音節拼寫 / 語境填空 / 純盲拼 / 看詞跟打 / 純盲聽 / 極速聽讀自由切換。\n"
        "2. 九語種原生支援：自動識別英文、德文、法文、俄文、中文、日文、韓文、西班牙文、阿拉伯文詞庫，提供音節切分與雙源發音。\n"
        "3. FSRS + 三維能力評估：即時計算閱讀、拼寫、聽說熟練度並給出學習建議。\n"
        "4. 自測與正式考試：支援抽測、詞彙量篩查與錯詞自動沉澱。\n"
        "5. 升級無憂：更新僅替換外掛程式碼，個人詞庫與進度全程安全保留。"
    ),
    "en_US": (
        "[Differences from Upstream Anki & Core Advantages]\n"
        "• Ready Out of the Box: Integrates memorization, spelling, listening, and testing without complex template/add-on setup.\n"
        "• Cohesive Light/Dark UI: Streamlined top navigation, unified 3-tab settings, and Follow System / Light / Dark themes.\n"
        "• Complete Language Loop: Connects listening, spelling, reading, mistake drilling, and exams.\n"
        "• Local-First Stability: Portable data isolation, upstream auto-updates disabled by default, manual cloud sync & OTA preserved.\n\n"
        "[Core Features]\n"
        "1. Practice modes: Gap fills / Syllable Spelling / Blind Dictation / Visual Copy / Blind Listening / Quick Flash.\n"
        "2. 9 Native Languages: Auto-detects EN, DE, FR, RU, ZH, JA, KO, ES, AR with syllables, special keys & dual TTS cache.\n"
        "3. FSRS + 3D Skill Profile: Tracks Reading, Spelling, Listening and suggests smart next steps.\n"
        "4. Self-Test & Formal Exam: Group drills, weighted early review, mistake book & double-click details.\n"
        "5. Safe Updates: Remote OTA or local .zip updates replace plugin code only — your decks stay safe."
    ),
    "de_DE": (
        "[Unterschiede zu Anki & Vorteile]\n"
        "• Sofort einsatzbereit: Vokabeltraining, Schreiben, Hören & Testen aus einem Guss.\n"
        "• Modernes Hell-/Dunkel-Design mit einheitlicher Navigation und 3-Tab-Einstellungen.\n"
        "• Lokale Stabilität: Eigene Daten getrennt gespeichert, Auto-Updates standardmäßig aus.\n\n"
        "[Kernfunktionen]\n"
        "1. Übungen: Lückentext / Silben / Blind-Diktat / Sicht-Schreiben / Hören / Schnell-Modus.\n"
        "2. 9 Sprachen nativ: EN, DE, FR, RU, ZH, JA, KO, ES, AR mit Silbentrennung & TTS-Cache.\n"
        "3. FSRS + 3D-Profil: Misst Lesen, Schreiben & Hören getrennt.\n"
        "4. Selbsttests & Prüfungen mit Fehlerbuch und 20er-Gruppen.\n"
        "5. Sichere Updates: OTA oder lokales .zip lässt Ihre Stapel unangetastet."
    ),
    "fr_FR": (
        "[Avantages par rapport à Anki standard]\n"
        "• Prêt à l'emploi : mémorisation, orthographe, écoute et tests intégrés.\n"
        "• Interface unifiée Clair/Sombre avec navigation épurée.\n"
        "• Priorité au local : données isolées et mises à jour officielles désactivées par défaut.\n\n"
        "[Fonctionnalités clés]\n"
        "1. Exercices : Texte à trous / Syllabes / Dictée aveugle / Copie / Écoute pure / Lecture rapide.\n"
        "2. 9 langues natives : EN, DE, FR, RU, ZH, JA, KO, ES, AR avec syllabes et audio TTS.\n"
        "3. FSRS + Profil 3D : suit Lecture, Écriture et Écoute en temps réel.\n"
        "4. Tests, examens, groupes de 20 mots et carnet d'erreurs.\n"
        "5. Mises à jour sûres (OTA ou .zip local) sans toucher à vos paquets."
    ),
    "ru_RU": (
        "[Отличия от оригинального Anki]\n"
        "• Готовность к работе: обучение, диктант, аудирование и тесты в едином интерфейсе.\n"
        "• Единая светлая и тёмная тема с удобной навигацией и настройками.\n"
        "• Стабильность: локальное хранение данных и защита от поломок обновлениями.\n\n"
        "[Основные функции]\n"
        "1. Упражнения: Пропуски / Слоги / Слепой диктант / Списывание / Аудирование / Быстрый режим.\n"
        "2. 9 языков из коробки: EN, DE, FR, RU, ZH, JA, KO, ES, AR со слогами и озвучкой.\n"
        "3. FSRS + 3D-профиль навыков (чтение, письмо, аудирование).\n"
        "4. Самотесты, экзамены, группы по 20 слов и книга ошибок.\n"
        "5. Безопасное обновление по OTA или из локального .zip."
    ),
    "ja_JP": (
        "【純正 Anki との違い・特長】\n"
        "• すぐ使える統合環境：暗記・スペル・リスニング・テストを一本化。\n"
        "• 洗練されたライト/ダーク対応 UI と分かりやすい設定画面。\n"
        "• ローカル優先の安定設計：自動更新を既定オフにし、個人データを保護。\n\n"
        "【主な機能】\n"
        "1. 練習モード：穴埋め / 音節スペル / ブラインド / 模写 / 聴解 / 高速復習。\n"
        "2. 9言語ネイティブ対応：英・独・仏・露・中・日・韓・西・阿の音節分割と音声キャッシュ。\n"
        "3. FSRS × 3次元評価：読解・綴り・聴解を可視化し次の一手を提案。\n"
        "4. テスト・試験・20語グループ練習・間違い単語帳を標準搭載。\n"
        "5. 安全な更新：OTA またはローカル .zip 適用時も学習データは完全に保持。"
    ),
    "ko_KR": (
        "【기존 Anki 대비 장점】\n"
        "• 설치 즉시 학습: 암기, 철자, 듣기, 테스트가 하나의 흐름으로 통합되어 있습니다.\n"
        "• 일관된 라이트/다크 테마와 직관적인 3탭 설정.\n"
        "• 로컬 우선 안정성: 공식 자동 업데이트 차단 및 안전한 데이터 분리.\n\n"
        "【핵심 기능】\n"
        "1. 학습 모드: 빈칸 채우기 / 음절 철자 / 블라인드 / 따라치기 / 순수 듣기 / 고속 학습.\n"
        "2. 9개 외국어 기본 지원: 영·독·불·러·중·일·한·서·아 음절 분리 및 발음 지원.\n"
        "3. FSRS + 3차원 숙련도 분석 및 맞춤형 다음 학습 제안.\n"
        "4. 자가 테스트·시험·20단어 그룹 학습 및 오답노트 자동 관리.\n"
        "5. 안전한 업데이트: 온라인 또는 로컬 .zip 업데이트 시 내 덱과 기록 보존."
    ),
    "es_ES": (
        "[Ventajas frente a Anki estándar]\n"
        "• Listo para usar: integra memorización, ortografía, escucha y pruebas sin configuraciones complejas.\n"
        "• Interfaz unificada Claro/Oscuro con navegación limpia y ajustes en 3 pestañas.\n"
        "• Prioridad local: datos aislados y actualizaciones oficiales desactivadas por defecto.\n\n"
        "[Funciones principales]\n"
        "1. Ejercicios: Huecos / Sílabas / Dictado a ciegas / Copia / Escucha pura / Lectura rápida.\n"
        "2. 9 idiomas nativos: EN, DE, FR, RU, ZH, JA, KO, ES, AR con sílabas y caché de audio TTS.\n"
        "3. FSRS + Perfil 3D: evalúa Lectura, Ortografía y Escucha en tiempo real.\n"
        "4. Autotest, exámenes, grupos de 20 palabras y cuaderno de errores.\n"
        "5. Actualizaciones seguras (OTA o .zip local) sin tocar tus mazos ni tu progreso."
    ),
    "ar_SA": (
        "【المزايا مقارنة بـ Anki الأصلي】\n"
        "• جاهز فورًا: يدمج الحفظ والتهجئة والاستماع والاختبارات دون تعقيد.\n"
        "• واجهة حديثة موحدة بالوضع الفاتح والداكن.\n"
        "• أولوية الاستقرار المحلي مع تعطيل التحديثات التلقائية افتراضيًا.\n\n"
        "【الميزات الأساسية】\n"
        "1. تمارين: ملء الفراغ / المقاطع / الإملاء الأعمى / النسخ / الاستماع / القراءة السريعة.\n"
        "2. 9 لغات أصلية: الإنجليزية، الألمانية، الفرنسية، الروسية، الصينية، اليابانية، الكورية، الإسبانية، والعربية.\n"
        "3. FSRS + ملف مهارات ثلاثي الأبعاد للقراءة والكتابة والاستماع.\n"
        "4. اختبارات وامتحانات ومجموعات من 20 كلمة ودفتر أخطاء ذكي.\n"
        "5. تحديث آمن عبر الإنترنت أو من ملف .zip محلي مع حفظ كامل بياناتك."
    ),
}


def get_software_intro_text(lang: str | None = None) -> str:
    """Return localized software summary & advantages text for the Update dialog."""
    eff = normalize_lang(lang) if lang is not None else _active_lang
    return _INTRO_TEXTS.get(eff) or _INTRO_TEXTS["zh_CN"]


CUSTOM_COPY_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "custom_copy.json")

_BUILTIN_TRANSLATIONS: dict[str, dict[str, str]] = {k: dict(v) for k, v in TRANSLATIONS.items()}
_BUILTIN_TERMS_COPY: dict[str, dict[str, Any]] = copy.deepcopy(_TERMS_COPY)
_BUILTIN_INTRO_TEXTS: dict[str, str] = dict(_INTRO_TEXTS)


def get_expected_placeholders(key: str) -> set[str]:
    """Return the set of {var} or {var:spec} format placeholders expected by a built-in translation key."""
    base_entry = _BUILTIN_TRANSLATIONS.get(key) or {}
    base_zh = str(base_entry.get("zh_CN") or "")
    out: set[str] = set()
    try:
        for _lit, fname, fspec, conv in string.Formatter().parse(base_zh):
            if fname is not None and fname != "":
                tok = "{" + fname + (f"!{conv}" if conv else "") + (f":{fspec}" if fspec else "") + "}"
                out.add(tok)
    except Exception:
        out = set(_FMT_PH_RE.findall(base_zh))
    return out


def _extract_placeholder_names(text: str) -> tuple[set[str], str]:
    """Parse format field names via string.Formatter; return (names, error_msg)."""
    names: set[str] = set()
    try:
        for _lit, fname, _fspec, _conv in string.Formatter().parse(text):
            if fname is not None:
                if fname == "":
                    return names, "positional_placeholder"
                base_name = fname.split(".", 1)[0].split("[", 1)[0]
                names.add(base_name)
    except Exception as exc:
        return names, f"format_error:{type(exc).__name__}"
    return names, ""


def validate_translation_value(key: str, lang: str, val: str) -> list[str]:
    """Validate a candidate translation string for safety (non-empty, placeholder parity, format syntax)."""
    errs: list[str] = []
    if key not in _BUILTIN_TRANSLATIONS:
        return [f"unknown_key:{key}"]
    if lang not in ALL_LANG_CODES:
        return [f"unknown_lang:{lang}"]
    text = str(val if val is not None else "")
    if not text.strip():
        errs.append("empty_text")
        return errs
    base_zh = str((_BUILTIN_TRANSLATIONS.get(key) or {}).get("zh_CN") or "")
    exp_names, _ = _extract_placeholder_names(base_zh)
    act_names, parse_err = _extract_placeholder_names(text)
    if parse_err:
        errs.append(parse_err)
        return errs
    missing = sorted(exp_names - act_names)
    extra = sorted(act_names - exp_names)
    if missing:
        errs.append("missing_placeholders:" + ",".join("{" + m + "}" for m in missing))
    if extra:
        errs.append("extra_placeholders:" + ",".join("{" + x + "}" for x in extra))
    if exp_names or "{" in text or "}" in text:
        dummy_kw = {nm: 0 for nm in exp_names}
        try:
            text.format(**dummy_kw)
        except Exception as exc:
            errs.append(f"format_error:{type(exc).__name__}")
    return errs


def load_custom_copy_overrides(path: str | None = None) -> int:
    """Safely overlay declarative copy edits from custom_copy.json without risking syntax/format crashes."""
    # Reset to clean built-in baselines first so reloads are 100% idempotent
    TRANSLATIONS.clear()
    for k, v in _BUILTIN_TRANSLATIONS.items():
        TRANSLATIONS[k] = dict(v)
    _TERMS_COPY.clear()
    _TERMS_COPY.update(copy.deepcopy(_BUILTIN_TERMS_COPY))
    _INTRO_TEXTS.clear()
    _INTRO_TEXTS.update(_BUILTIN_INTRO_TEXTS)

    target_path = path or CUSTOM_COPY_PATH
    if not target_path or not os.path.isfile(target_path):
        return 0
    try:
        with open(target_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception:
        return 0
    if not isinstance(data, dict):
        return 0

    applied = 0
    tr_map = data.get("translations")
    if isinstance(tr_map, dict):
        for key, lang_dict in tr_map.items():
            if key not in _BUILTIN_TRANSLATIONS or not isinstance(lang_dict, dict):
                continue
            for l_code, raw_val in lang_dict.items():
                if l_code not in ALL_LANG_CODES or not isinstance(raw_val, str):
                    continue
                if validate_translation_value(key, l_code, raw_val):
                    continue
                TRANSLATIONS[key][l_code] = raw_val
                applied += 1

    terms_map = data.get("terms_copy")
    if isinstance(terms_map, dict):
        str_fields = ("title", "lead", "p2", "p3_pre", "p3_post", "h_feat", "h_use", "h_feed", "h_lic")
        pair_fields = ("feats", "feeds")
        list_fields = ("uses", "lics")
        for l_code, entry in terms_map.items():
            if l_code not in ALL_LANG_CODES or not isinstance(entry, dict):
                continue
            dst = _TERMS_COPY.setdefault(l_code, copy.deepcopy(_BUILTIN_TERMS_COPY.get(l_code, _BUILTIN_TERMS_COPY["zh_CN"])))
            for f in str_fields:
                v = entry.get(f)
                if isinstance(v, str) and v.strip():
                    if f == "p2":
                        try:
                            v.format(ver="1.0.0")
                        except Exception:
                            continue
                    dst[f] = v
                    applied += 1
            for f in pair_fields:
                v = entry.get(f)
                if isinstance(v, list) and v:
                    clean_pairs: list[tuple[str, str]] = []
                    valid = True
                    for item in v:
                        if isinstance(item, (list, tuple)) and len(item) == 2 and all(isinstance(x, str) for x in item):
                            clean_pairs.append((item[0], item[1]))
                        else:
                            valid = False
                            break
                    if valid and clean_pairs:
                        dst[f] = clean_pairs
                        applied += 1
            for f in list_fields:
                v = entry.get(f)
                if isinstance(v, list) and v and all(isinstance(x, str) for x in v):
                    if f == "uses":
                        try:
                            for u in v:
                                u.format(url="https://example.com")
                        except Exception:
                            continue
                    dst[f] = list(v)
                    applied += 1

    intro_map = data.get("intro_texts")
    if isinstance(intro_map, dict):
        for l_code, val in intro_map.items():
            if l_code in ALL_LANG_CODES and isinstance(val, str) and val.strip():
                _INTRO_TEXTS[l_code] = val
                applied += 1

    return applied


load_custom_copy_overrides()
