"""Complete 10-language localization engine and localized Terms/Intro HTML for Antiempty Desk."""

from __future__ import annotations

import html
import re
from typing import Any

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

_active_lang: str = "zh_CN"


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
    _add(T, "bottom_manage_decks", "牌组管理", "牌組管理", "Decks", "Stapel", "Paquets", "Колоды", "デッキ", "덱 관리", 'Mazos', "المجموعات")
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
    _add(T, "mode_syllable_opt", "音节拼写（推荐）", "音節拼寫（推薦）", "Syllable Spelling (Rec.)", "Silbenschreibweise (Empf.)", "Par syllabes (Rec.)", "По слогам (рек.)", "音節スペル（推奨）", "음절 철자 (추천)", 'Por sílabas (Rec.)', "تهجئة بالمقاطع (موصى به)")
    _add(T, "mode_syllable_desc", "主力背词 / 新词首选 · 听音按音节拼写记词形", "主力背詞 / 新詞首選 · 聽音按音節拼寫記詞形", "Main study · Listen & spell by syllable", "Hauptmodus · Nach Silben buchstabieren", "Mode principal · Épeler par syllabe", "Основной · ввод по слогам", "基本モード · 音節ごとの綴り練習", "기본 학습 · 음절별 철자 입력", 'Estudio principal · Escucha y deletrea por sílabas', "الوضع الرئيسي · التهجئة حسب المقاطع")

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
    _add(T, "onb_p0_sub", "请选择界面语言（实时切换整套界面）", "請選擇介面語言（即時切換整套介面）", "Select your interface language (updates UI live)", "Bitte wählen Sie die Oberflächensprache", "Choisissez la langue de l'interface", "Выберите язык интерфейса", "表示言語を選択してください", "인터페이스 언어를 선택하세요", 'Selecciona el idioma de la interfaz (se aplica al instante)', "اختر لغة الواجهة")

    _add(T, "onb_p1_title", "使用须知与守则", "使用須知與守則", "Usage Notice & Guidelines", "Nutzungshinweise & Regeln", "Notice d'utilisation et règles", "Условия использования и правила", "ご利用にあたっての注意事項", "이용 안내 및 수칙", 'Aviso de uso y normas', "إشعار الاستخدام والإرشادات")
    _add(T, "onb_p1_sub", "请完整阅读下方使用须知（必须滑动到底部后才可点击同意并继续）", "請完整閱讀下方使用須知（必須滑動到底部後才可點擊同意並繼續）", "Please read the notice below and scroll to the bottom to continue.", "Bitte lesen Sie die Hinweise vollständig bis zum Ende.", "Veuillez lire la notice jusqu'en bas pour continuer.", "Прокрутите и прочитайте уведомление до конца для продолжения.", "下へスクロールして最後までお読みください。", "아래 안내를 끝까지 스크롤하여 읽어주세요.", 'Lee el aviso completo y desplázate hasta el final para continuar.', "يرجى التمرير للأسفل لقراءة الإشعار بالكامل للمتابعة.")
    _add(T, "onb_scroll_pending", "↓ 请先向下滚动完整阅读至底部后方可同意", "↓ 請先向下捲動完整閱讀至底部後方可同意", "↓ Scroll to the very bottom to unlock Agree & Continue", "↓ Bitte bis ganz nach unten scrollen", "↓ Faites défiler jusqu'en bas pour accepter", "↓ Прокрутите до конца, чтобы активировать кнопку", "↓ 一番下までスクロールすると同意ボタンが有効になります", "↓ 맨 아래까지 스크롤해야 동의할 수 있습니다", '↓ Desplázate hasta el final para habilitar Aceptar y continuar', "↓ قم بالتمرير إلى الأسفل لتفعيل زر الموافقة")
    _add(T, "onb_scroll_ready", "✓ 已完整阅读，可点击「同意并继续」", "✓ 已完整閱讀，可點擊「同意並繼續」", "✓ Reading complete — you may now Agree & Continue", "✓ Vollständig gelesen – Sie können fortfahren", "✓ Lecture terminée — vous pouvez continuer", "✓ Прочитано — можно нажать «Принять и продолжить»", "✓ 最後までお読みいただきました。次に進めます。", "✓ 모두 읽었습니다. 이제 계속할 수 있습니다.", '✓ Lectura completa — ya puedes pulsar «Aceptar y continuar»', "✓ تمت القراءة بالكامل — يمكنك الموافقة والمتابعة")
    _add(T, "onb_disagree_quit", "不同意并退出", "不同意並退出", "Disagree & Exit", "Ablehnen & Beenden", "Refuser et quitter", "Не согласен и выйти", "同意せず終了", "동의 안 함 (종료)", 'Rechazar y salir', "عدم الموافقة والخروج")
    _add(T, "onb_agree_continue", "同意并继续", "同意並繼續", "Agree & Continue", "Zustimmen & Weiter", "Accepter et continuer", "Принять и продолжить", "同意して次へ", "동의 및 계속", 'Aceptar y continuar', "موافقة ومتابعة")
    _add(T, "onb_close_warn", "请先完整阅读使用须知并点击同意；再次点击可暂时关闭（下次启动仍会提示）", "請先完整閱讀使用須知並點擊同意；再次點擊可暫時關閉（下次啟動仍會提示）", "Please read and accept the usage notice first; click close again to dismiss for now (will show again next launch).", "Bitte lesen und akzeptieren Sie zuerst die Hinweise; erneutes Klicken schließt vorübergehend.", "Veuillez d'abord lire et accepter la notice ; cliquez encore pour fermer temporairement.", "Сначала прочтите и примите правила; нажмите ещё раз, чтобы закрыть временно.", "先に規約をお読みください。もう一度押すと一時的に閉じます（次回も表示されます）。", "먼저 이용 안내를 읽고 동의해 주세요. 한 번 더 누르면 임시로 닫힙니다.", 'Lee y acepta primero el aviso; pulsa cerrar de nuevo para omitir por ahora (volverá a mostrarse al iniciar).', "يرجى قراءة الإشعار والموافقة أولاً؛ انقر مرة أخرى للإغلاق مؤقتًا.")

    _add(T, "onb_p2_title", "个性化初始配置", "個人化初始設定", "Personalize Your Setup", "Individuelle Einrichtung", "Configuration personnalisée", "Персональная настройка", "初期設定のカスタマイズ", "맞춤형 초기 설정", 'Configuración inicial', "تخصيص الإعداد الأولي")
    _add(T, "onb_p2_sub", "按你的习惯微调外观、学习目标与同步方式（全部可跳过，随时可在「设置」修改）", "按你的習慣微調外觀、學習目標與同步方式（全部可跳過，隨時可在「設定」修改）", "Customize appearance, optional goal, and sync (skippable anytime).", "Design, Lernziel & Sync anpassen (optional).", "Personnalisez l'apparence, l'objectif et la synchro (facultatif).", "Настройте тему, цель и синхронизацию (можно пропустить).", "外観・目標・同期を設定（すべてスキップ可能です）。", "테마, 목표 및 동기화를 설정하세요 (건너뛰기 가능).", 'Personaliza apariencia, objetivo opcional y sincronización (puedes omitirlo).', "خصص المظهر والهدف والمزامنة (يمكن تخطيها).")
    _add(T, "onb_skip_cfg", "跳过此步", "跳過此步", "Skip Setup", "Überspringen", "Passer", "Пропустить", "スキップ", "건너뛰기", 'Omitir paso', "تخطي الإعداد")
    _add(T, "onb_cloud_note", "默认纯本地离线使用并关闭启动自动同步；顶部栏已显示「同步」，需要时可随时登录。", "預設純本機離線使用並關閉啟動自動同步；頂部列已顯示「同步」，需要時可隨時登入。", "Local-first by default with auto-sync disabled; use Sync on the top bar anytime.", "Standardmäßig lokal ohne Auto-Sync; oben steht jederzeit Sync bereit.", "Local par défaut sans synchro auto ; utilisez Synchro en haut quand vous voulez.", "По умолчанию локальный режим; кнопка «Синхр.» всегда доступна сверху.", "既定ではローカル保存・自動同期オフです。必要時に上部の同期ボタンから利用できます。", "기본은 로컬 오프라인 모드이며, 상단 동기화 버튼으로 언제든 연결할 수 있습니다.", 'Local por defecto sin sincronización automática; usa «Sincronizar» arriba cuando quieras.', "محلي افتراضيًا؛ يمكنك استخدام المزامنة في الشريط العلوي عند الحاجة.")
    _add(T, "onb_sync_btn", "登录 / 注册 Anki 同步账号", "登入 / 註冊 Anki 同步帳號", "Sign In / Register Anki Account", "Anki-Konto anmelden / registrieren", "Connexion / Inscription Anki", "Войти / Регистрация Anki", "Anki アカウント登録・ログイン", "Anki 계정 로그인 / 가입", 'Iniciar sesión / Registrar cuenta Anki', "تسجيل الدخول / حساب Anki")

    _add(T, "onb_p3_title", "核心功能与快速开始", "核心功能與快速開始", "Core Features & Quick Start", "Kernfunktionen & Schnellstart", "Fonctionnalités clés & Démarrage", "Основные функции и быстрый старт", "主な機能とクイックスタート", "핵심 기능 및 빠른 시작", 'Funciones clave e inicio rápido', "الميزات الأساسية والبدء السريع")
    _add(T, "onb_p3_sub", "Antiempty Desk 为外语词汇与短语深度学习重构了交互闭环，选一种方式立即出发：", "Antiempty Desk 為外語詞彙與短語深度學習重構了互動閉環，選一種方式立即出發：", "Built around an integrated listening, spelling, reading & testing loop:", "Optimiert für Hörverstehen, Rechtschreibung, Lesen & Prüfung:", "Conçu pour un cycle complet d'écoute, orthographe, lecture et test :", "Полный цикл запоминания: слух, орфография, чтение и проверка:", "聴く・綴る・読む・テストの一体型学習ループ：", "듣기·철자·읽기·테스트가 결합된 학습 루프:", 'Diseñado para un ciclo completo de escucha, ortografía, lectura y pruebas:', "مصمم لدورة متكاملة من الاستماع والتهجئة والقراءة والاختبار:")
    _add(T, "onb_feat1_t", "五种学习模式自由切换", "五種學習模式自由切換", "5 Integrated Study Modes", "5 Lernmodi nahtlos wechseln", "5 modes d'étude intégrés", "5 режимов обучения", "5つの学習モード", "5가지 학습 모드 전환", '5 modos de estudio integrados', "5 أوضاع دراسة مدمجة")
    _add(T, "onb_feat1_d", "音节拼写、纯盲拼、看词跟打、纯盲听与极速听读，按掌握度随时切换。", "音節拼寫、純盲拼、看詞跟打、純盲聽與極速聽讀，按掌握度隨時切換。", "Syllable spelling, blind dictation, copy, blind listening & flash reading.", "Silben, Diktat, Nachschreiben, reines Hören & Schnelllesen.", "Syllabes, dictée aveugle, copie, écoute pure et lecture rapide.", "Слоги, слепой диктант, списывание, аудирование и быстрое чтение.", "音節スペル・ディクテーション・模写・聴解・速読を自由に切替。", "음절 철자, 받아쓰기, 따라치기, 순수 듣기, 고속 학습 지원.", 'Sílabas, dictado a ciegas, copia guiada, escucha pura y lectura rápida.', "التهجئة بالمقاطع، الإملاء، النسخ، الاستماع الصافي والقراءة السريعة.")
    _add(T, "onb_feat2_t", "原生支持五大主流外语", "原生支援五大主流外語", "5 Native Languages", "5 Sprachen nativ unterstützt", "5 langues prises en charge", "5 языков из коробки", "5言語ネイティブ対応", "5개 외국어 기본 지원", '5 idiomas nativos', "دعم أصلي لـ 5 لغات")
    _add(T, "onb_feat2_d", "英语、德语、法语、俄语、西班牙语自动识别音节、特殊字符按键与双源发音。", "英語、德語、法語、俄語、西班牙語自動識別音節、特殊字元按鍵與雙源發音。", "English, German, French, Russian & Spanish with syllables, special keys & TTS.", "Englisch, Deutsch, Französisch, Russisch & Spanisch inkl. TTS.", "Anglais, allemand, français, russe et espagnol avec syllabes & audio.", "Английский, немецкий, французский, русский и испанский.", "英語・ドイツ語・フランス語・ロシア語・スペイン語を自動判定。", "영어·독일어·프랑스어·러시아어·스페인어 자동 인식 및 발음.", 'Inglés, alemán, francés, ruso y español con sílabas, teclas especiales y audio.', "الإنجليزية والألمانية والفرنسية والروسية والإسبانية مع النطق التلقائي.")
    _add(T, "onb_feat3_t", "FSRS 与三维能力实时画像", "FSRS 與三維能力即時畫像", "FSRS + 3D Skill Profile", "FSRS + 3D-Kompetenzprofil", "FSRS + Profil 3D", "FSRS + 3D профиль навыков", "FSRS × 3次元習熟度", "FSRS + 3차원 숙련도 분석", 'FSRS + Perfil 3D de dominio', "FSRS + ملف مهارات ثلاثي الأبعاد")
    _add(T, "onb_feat3_d", "独立追踪阅读、拼写、听说三维熟练度与综合掌握度，智能推荐下一步行动。", "獨立追蹤閱讀、拼寫、聽說三維熟練度與綜合掌握度，智慧推薦下一步行動。", "Tracks Reading, Spelling & Listening independently and recommends next steps.", "Misst Lesen, Schreiben & Hören getrennt mit smarten Tipps.", "Suit lecture, écriture et écoute séparément avec conseils adaptés.", "Отслеживает чтение, письмо и аудирование с умными советами.", "読解・綴り・聴解を個別評価し最適な次の一手を提案。", "읽기·철자·듣기 능력을 추적하고 다음 학습을 추천합니다.", 'Mide Lectura, Ortografía y Escucha por separado y sugiere el siguiente paso.', "يتتبع القراءة والكتابة والاستماع ويقترح الخطوة التالية.")
    _add(T, "onb_feat4_t", "自测、正式考试与错词闭环", "自測、正式考試與錯詞閉環", "Self-Test, Exam & Mistakes", "Selbsttest, Prüfung & Fehler", "Tests, examens et erreurs", "Самопроверка и экзамены", "テスト・試験・弱点復習", "자가 테스트·시험·오답노트", 'Autotest, exámenes y errores', "الاختبار الذاتي والامتحان والأخطاء")
    _add(T, "onb_feat4_d", "支持 20 词分组、低权重提前复习、错词自动回炉与浏览弹窗详查。", "支援 20 詞分組、低權重提前複習、錯詞自動回爐與瀏覽彈窗詳查。", "20-word groups, weighted early review, mistake book & double-click detail.", "20er-Gruppen, vorgezogene Wiederholung & Fehlerbuch.", "Groupes de 20 mots, révision anticipée et carnet d'erreurs.", "Группы по 20 слов, раннее повторение и работа над ошибками.", "20語グループ練習・前倒し復習・間違い単語の自動補強。", "20단어 그룹 학습, 가중치 선행 복습, 오답 자동 관리.", 'Grupos de 20 palabras, repaso anticipado, cuaderno de errores y detalle al doble clic.', "مجموعات من 20 كلمة، مراجعة مبكرة، ودفتر الأخطاء.")
    _add(T, "onb_import_cta", "立即导入词库 (.apkg)", "立即匯入詞庫 (.apkg)", "Import Deck (.apkg)", "Stapel importieren (.apkg)", "Importer un paquet (.apkg)", "Импортировать колоду (.apkg)", "単語帳をインポート (.apkg)", "단어장 가져오기 (.apkg)", 'Importar mazo (.apkg)', "استيراد حزمة (.apkg)")
    _add(T, "onb_finish_cta", "进入主界面", "進入主介面", "Enter Antiempty Desk", "Hauptfenster öffnen", "Accéder à l'accueil", "Перейти к обучению", "メイン画面へ進む", "메인 화면으로", 'Entrar a Antiempty Desk', "الدخول إلى البرنامج")

    # ---- Home Hero / Empty / Deck Enhancements / Overview / Finished ----
    _add(T, "hero_welcome_title", "欢迎使用 Antiempty Desk", "歡迎使用 Antiempty Desk", "Welcome to Antiempty Desk", "Willkommen bei Antiempty Desk", "Bienvenue dans Antiempty Desk", "Добро пожаловать в Antiempty Desk", "Antiempty Desk へようこそ", "Antiempty Desk에 오신 것을 환영합니다", 'Bienvenido a Antiempty Desk', "مرحبًا بك في Antiempty Desk")
    _add(T, "hero_welcome_sub", "多语种智能记忆桌面端 · 原生支持英 / 西 / 法 / 德 / 俄五语，导入任意词库即自动激活", "多語種智慧記憶桌面端 · 原生支援英 / 西 / 法 / 德 / 俄五語，匯入任意詞庫即自動啟用", "Multi-language FSRS desk · Native EN / ES / FR / DE / RU — import any deck to start", "Mehrsprachige Desktop-App · EN / ES / FR / DE / RU nativ unterstützt", "App multilingue · EN / ES / FR / DE / RU nativement pris en charge", "Умное изучение языков · EN / ES / FR / DE / RU из коробки", "5言語対応スマート単語学習 · 任意の単語帳を取り込むだけで開始", "다국어 스마트 암기 · 영/스/프/독/러 지원, 덱 가져오기만 하면 시작", 'App multilingüe con FSRS · EN / ES / FR / DE / RU nativos — importa un mazo para empezar', "تطبيق تعلم لغات ذكي · دعم أصلي لـ 5 لغات")
    _add(T, "btn_import_apkg", "导入词库 (.apkg)", "匯入詞庫 (.apkg)", "Import Deck (.apkg)", "Stapel importieren (.apkg)", "Importer (.apkg)", "Импорт (.apkg)", "単語帳取込 (.apkg)", "단어장 가져오기 (.apkg)", 'Importar mazo (.apkg)', "استيراد (.apkg)")
    _add(T, "btn_manual_quick_add", "手动记生词", "手動記生詞", "Quick Add Word", "Wort hinzufügen", "Ajouter un mot", "Добавить слово", "単語を手動追加", "단어 직접 추가", 'Añadir palabra', "إضافة كلمة يدويًا")
    _add(T, "welcome_s1_t", "导入词库", "匯入詞庫", "Import Decks", "Stapel importieren", "Importer des paquets", "Импорт колод", "単語帳の取込", "단어장 가져오기", 'Importar mazos', "استيراد المجموعات")
    _add(T, "welcome_s1_d", "导入 .apkg 词包或点上方快速录入生词", "匯入 .apkg 詞包或點上方快速錄入生詞", "Import .apkg decks or add new words above", ".apkg-Dateien importieren oder oben Wörter anlegen", "Importez des .apkg ou ajoutez vos mots ci-dessus", "Импортируйте .apkg или добавьте слова сверху", ".apkg を取り込むか上のボタンから追加", ".apkg 파일을 가져오거나 위에서 직접 추가", 'Importa paquetes .apkg o añade palabras arriba', "استورد حزم .apkg أو أضف كلمات")
    _add(T, "welcome_s2_t", "五种模式", "五種模式", "5 Study Modes", "5 Lernmodi", "5 modes d'étude", "5 режимов", "5つのモード", "5가지 학습 모드", '5 modos', "5 أوضاع دراسة")
    _add(T, "welcome_s2_d", "音节拼写、盲拼、跟打、盲听与极速听读", "音節拼寫、盲拼、跟打、盲聽與極速聽讀", "Syllables, Dictation, Copy, Listen & Flash", "Silben, Diktat, Nachschreiben, Hören & Schnell", "Syllabes, dictée, copie, écoute & rapide", "Слоги, диктант, списывание, аудио и быстрый", "音節綴り・盲書き・模写・聴解・速読", "음절 철자, 받아쓰기, 따라치기, 듣기, 속독", 'Sílabas, dictado, copia, escucha y lectura rápida', "مقاطع، إملاء، نسخ، استماع وقراءة سريعة")
    _add(T, "welcome_s3_t", "FSRS 联动", "FSRS 聯動", "FSRS Powered", "FSRS-Steuerung", "Moteur FSRS", "На базе FSRS", "FSRS 連動", "FSRS 연동", 'Motor FSRS', "مدعوم بـ FSRS")
    _add(T, "welcome_s3_d", "三维掌握度实时追踪，错词自测自动补强", "三維掌握度即時追蹤，錯詞自測自動補強", "3D skill tracking & adaptive mistake checkups", "3D-Profil & automatische Fehlerverstärkung", "Suivi 3D des compétences et révision des erreurs", "3D-профиль навыков и тесты по ошибкам", "3次元習熟度と弱点の自動補強テスト", "3차원 숙련도 추적 및 오답 테스트 보강", 'Seguimiento 3D y refuerzo automático de errores', "تتبع ثلاثي الأبعاد للمهارات واختبارات")

    _add(T, "hero_today_study", "今日学习", "今日學習", "Today's Study", "Heutiges Lernen", "Étude du jour", "Обучение сегодня", "今日の学習", "오늘의 학습", 'Estudio de hoy', "دراسة اليوم")
    _add(T, "hero_today_sub_due", "{sub_part}还剩 {due} 词 · 建议先用「音节」清核心词，口语用「极速」", "{sub_part}還剩 {due} 詞 · 建議先用「音節」清核心詞，口語用「極速」", "{sub_part}{due} due · Use Syllable for new words, Flash for phrases", "{sub_part}noch {due} offen · Silben für Wörter, Schnell für Phrasen", "{sub_part}{due} à faire · Syllabes pour mots, Rapide pour phrases", "{sub_part}осталось {due} · слоги для слов, быстрый для фраз", "{sub_part}残り {due} 語 · 単語は「音節」、フレーズは「速読」がおすすめ", "{sub_part}{due}단어 남음 · 단어는 음절, 회화는 속독 추천", '{sub_part}{due} pendientes · Usa Sílabas para palabras y Rápido para frases', "{sub_part}متبقي {due} · المقاطع للكلمات والقراءة السريعة للعبارات")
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
    _add(T, "hero_resume_rem", "上次练习还剩 {rem} 词未完成", "上次練習還剩 {rem} 詞未完成", "{rem} cards left from last session", "Noch {rem} Karten aus letzter Übung übrig", "{rem} cartes restantes de la dernière session", "Осталось {rem} слов с прошлой сессии", "前回の臨時練習が残り {rem} 語あります", "이전 임시 학습이 {rem}단어 남았습니다", 'Quedan {rem} tarjetas de la última práctica', "تبقى {rem} بطاقات من الجلسة السابقة")
    _add(T, "hero_resume_btn", "继续", "繼續", "Resume", "Fortsetzen", "Reprendre", "Продолжить", "再開", "이어하기", 'Continuar', "استئناف")
    _add(T, "hero_new_ver", "⬆ 新版本 v{ver}", "⬆ 新版本 v{ver}", "⬆ Update v{ver}", "⬆ Update v{ver}", "⬆ Version v{ver}", "⬆ Версия v{ver}", "⬆ 新版 v{ver}", "⬆ 새 버전 v{ver}", '⬆ Nueva v{ver}', "⬆ تحديث v{ver}")
    _add(T, "deck_paused", "暂不推新词", "暫不推新詞", "New paused", "Neu pausiert", "Nouveaux en pause", "Новые на паузе", "新規一時停止", "새 카드 일시정지", 'Nuevas en pausa', "إيقاف الجديد")
    _add(T, "deck_ops_tip", "词库操作", "詞庫操作", "Deck options", "Stapeloptionen", "Options du paquet", "Действия с колодой", "デッキ操作", "덱 옵션", 'Opciones del mazo', "خيارات المجموعة")
    _add(T, "deck_import_tip", "快捷导入词库 (.apkg)", "快捷匯入詞庫 (.apkg)", "Quick import (.apkg)", "Schnellimport (.apkg)", "Import rapide (.apkg)", "Быстрый импорт (.apkg)", "単語帳をすぐインポート (.apkg)", "빠른 가져오기 (.apkg)", 'Importar mazo (.apkg)', "استيراد سريع (.apkg)")

    # ---- Heatmap / Proficiency Compass ----
    _add(T, "prof_comp", "综合掌握", "綜合掌握", "Overall", "Gesamt", "Global", "Общий", "総合習熟", "종합 숙련", 'Global', "الإتقان العام")
    _add(T, "prof_read", "阅读能力", "閱讀能力", "Reading", "Lesen", "Lecture", "Чтение", "読解力", "읽기", 'Lectura', "القراءة")
    _add(T, "prof_spell", "拼写能力", "拼寫能力", "Spelling", "Schreiben", "Orthographe", "Письмо", "綴り力", "철자", 'Ortografía', "التهجئة")
    _add(T, "prof_listen", "听说能力", "聽說能力", "Listening", "Hören", "Écoute", "Аудирование", "聴解力", "듣기", 'Escucha', "الاستماع")
    _add(T, "prof_read_s", "阅读", "閱讀", "Reading", "Lesen", "Lecture", "Чтение", "読解", "읽기", 'Lectura', "القراءة")
    _add(T, "prof_spell_s", "拼写", "拼寫", "Spelling", "Schreiben", "Orthographe", "Письмо", "綴り", "철자", 'Ortografía', "التهجئة")
    _add(T, "prof_listen_s", "听说", "聽說", "Listening", "Hören", "Écoute", "Аудирование", "聴解", "듣기", 'Escucha', "الاستماع")
    _add(T, "prof_sum_gap", "已掌握 {n} 词（综合 {comp}%）：{strong}较扎实（{sv}%），{weak}相对偏弱（{wv}%），建议优先按下方推荐步骤针对性补强。", "已掌握 {n} 詞（綜合 {comp}%）：{strong}較扎實（{sv}%），{weak}相對偏弱（{wv}%），建議優先依下方推薦步驟針對性補強。", "{n} words studied ({comp}% overall): {strong} is strongest ({sv}%), while {weak} trails ({wv}%). Focus on the tailored steps below.", "{n} Wörter gelernt ({comp}% gesamt): {strong} ist am stärksten ({sv}%), {weak} liegt zurück ({wv}%). Nutze die gezielten Schritte unten.", "{n} mots étudiés ({comp}% global) : {strong} est votre point fort ({sv}%), tandis que {weak} reste en retrait ({wv}%). Suivez les conseils ci-dessous.", "Изучено {n} слов ({comp}% общий): {strong} сильнее ({sv}%), а {weak} отстаёт ({wv}%). Сфокусируйтесь на рекомендациях ниже.", "{n} 語を学習済み（総合 {comp}%）：{strong}は安定（{sv}%）、{weak}がやや弱め（{wv}%）です。下のおすすめ手順で補強しましょう。", "{n}단어 학습 (종합 {comp}%): {strong} 영역이 탄탄하고({sv}%), {weak} 영역이 다소 약합니다({wv}%). 아래 추천 단계로 집중 보완해 보세요.", "{n} palabras estudiadas ({comp}% global): {strong} destaca ({sv}%), mientras que {weak} va rezagada ({wv}%). Prioriza los pasos sugeridos abajo.", "تمت دراسة {n} كلمة (الإجمالي {comp}%): مهارة {strong} هي الأقوى ({sv}%) بينما تتراجع {weak} ({wv}%). ركّز على الخطوات المقترحة أدناه.")
    _add(T, "prof_sum_mild", "已累计学习 {n} 词（综合 {comp}%）：{strong}表现领先（{sv}%），{weak}略有提升空间（{wv}%），保持每日节奏并适度多练薄弱项即可。", "已累計學習 {n} 詞（綜合 {comp}%）：{strong}表現領先（{sv}%），{weak}略有提升空間（{wv}%），保持每日節奏並適度多練薄弱項即可。", "{n} words studied ({comp}% overall): {strong} leads ({sv}%) with slight room to grow in {weak} ({wv}%). Keep your daily pace and mix in extra practice.", "{n} Wörter gelernt ({comp}% gesamt): {strong} führt ({sv}%), bei {weak} ({wv}%) ist noch etwas Luft nach oben. Halte dein Tempo und übe gezielt nach.", "{n} mots étudiés ({comp}% global) : {strong} progresse bien ({sv}%) avec une légère marge en {weak} ({wv}%). Gardez ce rythme régulier.", "Изучено {n} слов ({comp}% общий): {strong} лидирует ({sv}%), в {weak} ({wv}%) есть небольшой запас роста. Сохраняйте темп и добавляйте практику.", "{n} 語を学習済み（総合 {comp}%）：{strong}がリード（{sv}%）、{weak}（{wv}%）に伸びしろがあります。日々のペースを保ちつつ少しずつ補いましょう。", "{n}단어 학습 (종합 {comp}%): {strong}({sv}%)가 앞서고 {weak}({wv}%)는 조금 더 끌어올릴 여지가 있습니다. 현재 페이스를 유지하며 가볍게 보완하세요.", "{n} palabras estudiadas ({comp}% global): {strong} va por delante ({sv}%) y {weak} ({wv}%) tiene margen de mejora. Mantén el ritmo diario y refuérzala poco a poco.", "تمت دراسة {n} كلمة (الإجمالي {comp}%): تتقدم {strong} ({sv}%) مع مجال بسيط لتحسين {weak} ({wv}%). حافظ على وتيرتك اليومية.")
    _add(T, "prof_sum_solid", "已掌握 {n} 词（综合 {comp}%）：读、拼、听三维发展均衡且基础扎实，可逐步向高阶词库或正式验收迈进。", "已掌握 {n} 詞（綜合 {comp}%）：讀、拼、聽三維發展均衡且基礎扎實，可逐步向高階詞庫或正式驗收邁進。", "{n} words studied ({comp}% overall): reading, spelling, and listening are well-balanced and solid—ready for advanced decks or a formal exam.", "{n} Wörter gelernt ({comp}% gesamt): Lesen, Schreiben und Hören sind stark und ausgewogen – bereit für Aufbaustapel oder eine Prüfung.", "{n} mots étudiés ({comp}% global) : lecture, orthographe et écoute sont solides et équilibrées. Prêt pour un niveau supérieur ou un examen.", "Изучено {n} слов ({comp}% общий): чтение, письмо и аудирование развиты ровно и уверенно — можно переходить к продвинутым колодам или экзамену.", "{n} 語を学習済み（総合 {comp}%）：読解・綴り・聴解がバランス良く定着しています。上級単語帳や本番テストに挑戦できます。", "{n}단어 학습 (종합 {comp}%): 읽기·철자·듣기가 균형 잡히고 탄탄합니다. 심화 단어장이나 정식 시험에 도전해 보세요.", "{n} palabras estudiadas ({comp}% global): lectura, ortografía y escucha están sólidas y equilibradas; ya puedes avanzar a mazos superiores o examen.", "تمت دراسة {n} كلمة (الإجمالي {comp}%): القراءة والتهجئة والاستماع متوازنة وقوية، وأنت جاهز للمستوى المتقدم أو الاختبار الرسمي.")
    _add(T, "prof_sum_steady", "已累计学习 {n} 词（综合 {comp}%）：读、拼、听三维同步稳步上升，继续保持当前每日学习节奏即可。", "已累計學習 {n} 詞（綜合 {comp}%）：讀、拼、聽三維同步穩步上升，繼續保持目前每日學習節奏即可。", "{n} words studied ({comp}% overall): reading, spelling, and listening are progressing evenly together. Keep up your current daily routine.", "{n} Wörter gelernt ({comp}% gesamt): Lesen, Schreiben und Hören wachsen gleichmäßig mit. Behalte deinen täglichen Lernrhythmus einfach bei.", "{n} mots étudiés ({comp}% global) : lecture, orthographe et écoute progressent harmonieusement. Continuez votre rythme quotidien.", "Изучено {n} слов ({comp}% общий): чтение, письмо и аудирование растут равномерно. Продолжайте заниматься в текущем ритме.", "{n} 語を学習済み（総合 {comp}%）：読解・綴り・聴解がバランス良く着実に伸びています。今の毎日のペースを続けましょう。", "{n}단어 학습 (종합 {comp}%): 읽기·철자·듣기가 고르게 성장하고 있습니다. 지금의 매일 학습 리듬을 꾸준히 이어가세요.", "{n} palabras estudiadas ({comp}% global): lectura, ortografía y escucha avanzan de forma equilibrada. Mantén tu rutina diaria actual.", "تمت دراسة {n} كلمة (الإجمالي {comp}%): تتطور القراءة والتهجئة والاستماع بتوازن وثبات. واصل روتينك اليومي الحالي.")
    _add(T, "prof_sum_start", "已起步学习 {n} 词（综合 {comp}%）：系统正在熟悉你的记忆节奏，坚持每日复盘后，推荐步骤会越来越贴合你的状态。", "已起步學習 {n} 詞（綜合 {comp}%）：系統正在熟悉你的記憶節奏，堅持每日複盤後，推薦步驟會越來越貼合你的狀態。", "{n} words studied ({comp}% overall): the system is learning your retention pattern—keep reviewing daily for increasingly tailored guidance.", "{n} Wörter gelernt ({comp}% gesamt): Das System lernt deinen Erinnerungsrhythmus kennen – tägliche Wiederholungen machen die Tipps noch treffender.", "{n} mots étudiés ({comp}% global) : le système apprend votre courbe de mémoire. Des révisions régulières affineront encore les recommandations.", "Изучено {n} слов ({comp}% общий): система изучает вашу кривую памяти — ежедневные повторения сделают рекомендации ещё точнее.", "{n} 語からスタート（総合 {comp}%）：システムが記憶ペースを学習中です。毎日の復習を重ねるほど提案があなたに最適化されます。", "{n}단어로 시작했습니다 (종합 {comp}%): 시스템이 학습 패턴을 파악 중입니다. 매일 복습을 이어갈수록 추천이 더 정교해집니다.", "{n} palabras iniciadas ({comp}% global): el sistema está aprendiendo tu ritmo de memoria; repasar a diario hará las sugerencias cada vez más precisas.", "بدأت بدراسة {n} كلمة (الإجمالي {comp}%): يتعرّف النظام على وتيرة تذكّرك، ومع المراجعة اليومية ستصبح التوصيات أكثر دقة لك.")
    _add(T, "heat_goal_progress", "目标与进度", "目標與進度", "Goals & Progress", "Ziele & Fortschritt", "Objectifs & Progrès", "Цели и прогресс", "目標と進捗", "목표 및 진행도", 'Metas y progreso', "الأهداف والتقدم")
    _add(T, "heat_tab_near", "近期行动", "近期行動", "This Week", "Diese Woche", "Cette semaine", "Неделя", "今週の予定", "이번 주", 'Esta semana', "هذا الأسبوع")
    _add(T, "heat_tab_guide", "推荐步骤", "推薦步驟", "Next Steps", "Empfehlungen", "Conseils", "Рекомендации", "おすすめ手順", "추천 단계", 'Pasos sugeridos', "الخطوات المقترحة")
    _add(T, "heat_tab_recent", "最近学过", "最近學過", "History", "Verlauf", "Historique", "История", "学習履歴", "최근 학습", "Historial", "السجل")
    _add(T, "heat_tab_month", "月度记录", "月度記錄", "Monthly", "Monatlich", "Mensuel", "По месяцам", "月別記録", "월별 기록", 'Mensual', "السجل الشهري")
    _add(T, "hist_tab_title", "学习历史", "學習歷史", "History", "Verlauf", "Historique", "История", "学習履歴", "학습 기록", "Historial", "سجل التعلم")
    _add(T, "hist_search_ph", "搜索刚刚学过的单词、释义或牌组…", "搜尋剛剛學過的單詞、釋義或牌組…", "Search recent words, meanings, or decks…", "Zuletzt gelernte Wörter suchen…", "Rechercher dans l'historique récent…", "Поиск по недавно изученным словам…", "最近学習した単語・意味・デッキを検索…", "최근 학습한 단어·뜻·덱 검색…", "Buscar palabras, significados o mazos recientes…", "ابحث في الكلمات أو المعاني الأخيرة…")
    _add(T, "hist_empty", "暂无学习记录，背完或刷过单词后会实时记录在这里。", "暫無學習記錄，背完或刷過單詞後會即時記錄在這裡。", "No recent study logs yet. Words you study or review will appear here in real time.", "Noch kein Verlauf. Gelernte Wörter erscheinen hier in Echtzeit.", "Aucun historique récent. Les mots étudiés apparaîtront ici en temps réel.", "История пока пуста. Изученные слова будут появляться здесь в реальном времени.", "まだ学習履歴がありません。学習・復習した単語がリアルタイムで記録されます。", "아직 학습 기록이 없습니다. 학습한 단어가 실시간으로 여기에 표시됩니다.", "Sin historial todavía. Las palabras que estudies aparecerán aquí en tiempo real.", "لا يوجد سجل بعد. ستظهر الكلمات التي تدرسها هنا فورًا.")
    _add(T, "hist_view_all", "查看完整历史", "檢視完整歷史", "View Full History", "Gesamten Verlauf", "Tout l'historique", "Вся история", "全履歴を見る", "전체 기록 보기", "Ver historial completo", "عرض السجل الكامل")
    _add(T, "hist_count_sub", "实时本地保存 · 共 {n} 条记录（展示最近 {shown} 条）", "即時本機儲存 · 共 {n} 筆記錄（顯示最近 {shown} 筆）", "Saved locally in real time · {n} records (showing latest {shown})", "Lokal in Echtzeit gespeichert · {n} Einträge (neueste {shown})", "Enregistré localement en temps réel · {n} entrées ({shown} récentes)", "Сохранено локально · всего {n} записей (показаны {shown})", "ローカルにリアルタイム保存 · 計 {n} 件（最新 {shown} 件表示）", "로컬 실시간 저장 · 총 {n}건 (최근 {shown}건 표시)", "Guardado local en tiempo real · {n} registros (últimos {shown})", "محفوظ محليًا لحظيًا · {n} سجل (عرض أحدث {shown})")
    _add(T, "hist_clear_btn", "清空历史", "清空歷史", "Clear History", "Verlauf leeren", "Vider l'historique", "Очистить", "履歴をクリア", "기록 지우기", "Borrar historial", "مسح السجل")
    _add(T, "hist_cleared_toast", "已清空本地学习历史", "已清空本機學習歷史", "Local study history cleared", "Lernverlauf geleert", "Historique d'étude effacé", "История обучения очищена", "学習履歴をクリアしました", "학습 기록을 비웠습니다", "Historial de estudio borrado", "تم مسح سجل التعلم")
    _add(T, "hist_out_pass", "一次过", "一次過", "1st Try", "1. Versuch", "1er essai", "С 1-го раза", "一発正解", "1차 통과", "A la 1.ª", "من أول مرة")
    _add(T, "hist_out_corr", "重拼过", "重拼過", "Corrected", "Korrigiert", "Corrigé", "Исправлено", "再入力正解", "교정 완료", "Corregido", "تم التصحيح")
    _add(T, "hist_out_again", "重来", "重來", "Again", "Nochmal", "À revoir", "Снова", "もう一度", "다시", "Otra vez", "مجددًا")
    _add(T, "hist_out_hard", "困难", "困難", "Hard", "Schwer", "Difficile", "Трудно", "難しい", "어려움", "Difícil", "صعب")
    _add(T, "hist_out_good", "良好", "良好", "Good", "Gut", "Bien", "Хорошо", "普通", "좋음", "Bien", "جيد")
    _add(T, "hist_out_easy", "简单", "簡單", "Easy", "Einfach", "Facile", "Легко", "簡単", "쉬움", "Fácil", "سهل")
    _add(T, "hist_out_quiz_ok", "自测对", "自測對", "Quiz ✓", "Test ✓", "Test ✓", "Тест ✓", "テスト✓", "테스트✓", "Test ✓", "اختبار ✓")
    _add(T, "hist_out_quiz_err", "自测错", "自測錯", "Quiz ✗", "Test ✗", "Test ✗", "Тест ✗", "テスト✗", "테스트✗", "Test ✗", "اختبار ✗")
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
    _add(T, "set_win_title", "Antiempty Desk · 设置", "Antiempty Desk · 設定", "Antiempty Desk · Settings", "Antiempty Desk · Einstellungen", "Antiempty Desk · Paramètres", "Antiempty Desk · Настройки", "Antiempty Desk · 設定", "Antiempty Desk · 설정", 'Antiempty Desk · Ajustes', "Antiempty Desk · الإعدادات")
    _add(T, "set_title", "系统与学习设置", "系統與學習設定", "System & Learning Settings", "System- & Lerneinstellungen", "Paramètres système et d'étude", "Настройки системы и обучения", "システム・学習設定", "시스템 및 학습 설정", 'Ajustes del sistema y estudio', "إعدادات النظام والتعلم")
    _add(T, "set_tab_train", "训练设置", "訓練設定", "Training", "Training", "Entraînement", "Тренировка", "トレーニング", "학습 설정", 'Entrenamiento', "التدريب")
    _add(T, "set_tab_goal", "目标与词库", "目標與詞庫", "Goals & Decks", "Ziele & Stapel", "Objectifs & Paquets", "Цели и колоды", "目標とデッキ", "목표 및 덱", 'Metas y mazos', "الأهداف والمجموعات")
    _add(T, "set_tab_sys", "系统与维护", "系統與維護", "System & Data", "System & Wartung", "Système & Données", "Система и данные", "システムと保守", "시스템 및 유지관리", 'Sistema y datos', "النظام والصيانة")
    _add(T, "set_mode_sec", "默认拼写模式", "預設拼寫模式", "Default Training Mode", "Standard-Lernmodus", "Mode par défaut", "Режим по умолчанию", "既定の学習モード", "기본 학습 모드", 'Modo de entrenamiento predeterminado', "وضع التدريب الافتراضي")
    _add(T, "set_pref_sec", "训练偏好", "訓練偏好", "Study Preferences", "Lernoptionen", "Préférences d'étude", "Параметры тренировки", "学習オプション", "학습 세부 옵션", 'Preferencias de estudio', "تفضيلات الدراسة")
    _add(T, "set_weight_sec", "提前复习权重（计入 FSRS 进度时的折算比例）", "提前複習權重（計入 FSRS 進度時的折算比例）", "Review-Ahead FSRS Weight", "FSRS-Gewichtung für vorgezogene Wiederholung", "Poids FSRS pour révision anticipée", "Вес FSRS при раннем повторении", "前倒し復習の FSRS 重み係数", "선행 복습 FSRS 반영 가중치", 'Peso FSRS en repaso anticipado', "وزن FSRS للمراجعة المبكرة")
    _add(T, "set_weight_lbl", "调度权重：", "調度權重：", "Scheduling Weight:", "Gewichtung:", "Pondération :", "Весовой коэф.:", "スケジュール重み：", "스케줄 가중치:", 'Ponderación:', "وزن الجدولة:")
    _add(T, "set_opt_meaning", "正面显示中文释义", "正面顯示中文釋義", "Show meaning hint on front", "Bedeutungshinweis vorn zeigen", "Afficher le sens au recto", "Показывать перевод спереди", "表面に意味ヒントを表示", "앞면에 뜻 힌트 표시", 'Mostrar significado en el anverso', "إظهار المعنى في الأمام")
    _add(T, "set_opt_correct", "拼错后强制重拼巩固", "拼錯後強制重拼鞏固", "Require correction on typo", "Nach Fehler neu tippen", "Forcer la correction", "Повторный ввод при ошибке", "ミス時に正しい綴りを再入力", "오타 시 재입력 교정", 'Exigir corrección tras error', "إعادة الكتابة عند الخطأ")
    _add(T, "set_opt_flip", "拼写全对后自动翻面", "拼寫全對後自動翻面", "Auto-flip when correct", "Bei Richtigkeit automatisch wenden", "Retourner auto si correct", "Автопереворот при успехе", "正解後に自動で裏返す", "정답 시 자동 뒤집기", 'Voltear automáticamente al acertar', "قلب تلقائي عند الإجابة الصحيحة")
    _add(T, "set_opt_sound", "键盘对错提示音", "鍵盤對錯提示音", "Typing sound feedback", "Tastatur-Feedback-Töne", "Sons de saisie", "Звуковой отклик ввода", "入力時の効果音", "타이핑 효과음", 'Sonidos de teclado', "أصوات تنبيه الكتابة")
    _add(T, "set_opt_tag_err", "拼错自动打「拼写易错」", "拼錯自動打「拼寫易錯」", "Auto-tag mistakes", "Fehler automatisch markieren", "Étiqueter auto les erreurs", "Автометка при ошибке", "誤答に自動で苦手タグ付与", "오답 시 자동 오답 태그 추가", 'Etiquetar errores automáticamente', "وسم الأخطاء تلقائيًا")
    _add(T, "set_opt_clear_err", "一次拼对移出「拼写易错」", "一次拼對移出「拼寫易錯」", "Auto-clear mistake tag on 1st try", "Fehlermarkierung bei erstem Erfolg entfernen", "Retirer le tag dès réussite", "Снимать метку при 1-й удаче", "一発正解で苦手タグを解除", "첫 시도 정답 시 오답 태그 해제", 'Quitar etiqueta de error al 1.er intento', "إزالة الوسم عند النجاح من أول مرة")
    _add(T, "set_opt_syl_back", "背面显示彩色音节", "背面顯示彩色音節", "Show colored syllables on back", "Farbige Silben hinten zeigen", "Syllabes colorées au verso", "Цветные слоги на обороте", "裏面にカラー音節を表示", "뒷면에 색상 음절 표시", 'Mostrar sílabas en color en el reverso', "إظهار المقاطع الملونة في الخلف")
    _add(T, "set_opt_fold_back", "背面默认折叠拓展内容（防滚屏）", "背面預設折疊拓展內容（防捲動）", "Fold extra sections on back", "Zusatzinfos hinten einklappen", "Replier les détails au verso", "Сворачивать доп. блоки", "裏面の詳細情報を折りたたむ", "뒷면 부가 정보 접기", 'Plegar detalles adicionales en el reverso', "طي التفاصيل الإضافية في الخلف")
    _add(T, "set_opt_accents", "宽容重音输入（匹配外文输入法）", "寬容重音輸入（匹配外文輸入法）", "Lenient accent matching", "Tolerante Akzentprüfung", "Tolérance des accents", "Терпимость к диакритике", "アクセント記号の入力を寛容判定", "악센트 기호 관대하게 판정", 'Tolerancia de acentos al escribir', "تسامح في علامات التشكيل")
    _add(T, "set_opt_heatmap", "首页显示打卡记录与倒计时", "首頁顯示打卡記錄與倒數計時", "Show check-in compass on Home", "Lernkompass auf Startseite zeigen", "Afficher le tableau de bord", "Показывать панель прогресса", "ホームに目標・進捗パネル表示", "홈에 출석 및 목표 패널 표시", 'Mostrar panel de progreso en Inicio', "إظهار لوحة التقدم في الرئيسية")
    _add(T, "set_auto_enrich", "导入词库或手动加词时，后台自动补全缺失释义、例句与真人发音", "匯入詞庫或手動加詞時，背景自動補全缺失釋義、例句與真人發音", "Auto-fill missing meanings, examples & native audio in background on import/add", "Fehlende Bedeutungen, Beispiele & Audio beim Import/Hinzufügen automatisch ergänzen", "Compléter auto sens, exemples et audio natif en arrière-plan à l'import/ajout", "Автодополнение переводов, примеров и озвучки в фоне при импорте и добавлении", "取込・単語追加時に不足する訳・例文・ネイティブ音声をバックグラウンド補完", "가져오기/단어 추가 시 누락된 뜻·예문·원어민 발음을 백그라운드 자동 보완", "Completar auto significados, ejemplos y audio nativo en segundo plano al importar/añadir", "إكمال المعاني والأمثلة والنطق الأصلي تلقائيًا في الخلفية عند الاستيراد أو الإضافة")
    _add(T, "enr_start_batch", "检测到 {n} 张新卡片缺少释义/音标/例句或发音，正在后台自动补全…", "偵測到 {n} 張新卡片缺少釋義/音標/例句或發音，正在背景自動補全…", "Found {n} imported cards missing translation/example/audio — filling in background…", "{n} importierte Karten ohne Übersetzung/Beispiel/Audio – werden im Hintergrund ergänzt…", "{n} cartes importées incomplètes — enrichissement en arrière-plan…", "Найдено {n} неполных карточек — автодополнение в фоновом режиме…", "{n} 枚の取込カードに不足情報を検出 — バックグラウンドで自動補完中…", "가져온 카드 {n}장의 누락 항목 감지 — 백그라운드에서 자동 보완 중…", "Se detectaron {n} tarjetas incompletas — completando en segundo plano…", "تم اكتشاف {n} بطاقة ناقصة — جارٍ الإكمال التلقائي في الخلفية…")
    _add(T, "enr_done_batch", "后台自动补全完成：已补充 {n} 张卡片（含 {h} 条真人发音）", "背景自動補全完成：已補充 {n} 張卡片（含 {h} 條真人發音）", "Background fill complete: enriched {n} cards ({h} native human recordings)", "Hintergrund-Ergänzung fertig: {n} Karten ergänzt ({h} Original-Aufnahmen)", "Enrichissement terminé : {n} cartes complétées ({h} voix natives)", "Фоновое дополнение завершено: {n} карт ({h} живых озвучек)", "バックグラウンド補完完了：{n} 枚を補充（ネイティブ真人音声 {h} 件）", "백그라운드 보완 완료: {n}장 보완 (원어민 육성 {h}건 포함)", "Completado en segundo plano: {n} tarjetas ({h} grabaciones nativas)", "اكتمل الإكمال التلقائي: تم إثراء {n} بطاقة ({h} تسجيل بشري أصلي)")
    _add(T, "enr_done_one", "已后台自动补全「{w}」的缺失词条与发音", "已背景自動補全「{w}」的缺失詞條與發音", 'Auto-filled missing details & audio for "{w}"', 'Fehlende Infos & Audio für „{w}“ ergänzt', 'Détails et audio complétés pour « {w} »', 'Данные и озвучка для «{w}» дополнены', "「{w}」の不足項目と音声を自動補完しました", "'{w}'의 누락 항목과 발음을 자동 보완했습니다", 'Se completaron los datos y el audio de «{w}»', 'تم إكمال البيانات والنطق تلقائيًا لـ «{w}»')
    _add(T, "set_manual_enrich_btn", "手动补全词库音频与释义…", "手動補全詞庫音訊與釋義…", "Manually Enrich Decks…", "Stapel manuell ergänzen…", "Enrichir les paquets manuellement…", "Дополнить колоды вручную…", "デッキを手動補完…", "덱 수동 보완…", "Completar mazos manualmente…", "إثراء المجموعات يدويًا…")
    _add(T, "dmenu_enrich", "✨ 补全缺失音频与释义…", "✨ 補全缺失音訊與釋義…", "✨ Enrich Missing Audio & Info…", "✨ Fehlende Audio & Infos ergänzen…", "✨ Compléter audio et infos…", "✨ Дополнить аудио и переводы…", "✨ 不足音声・訳を補完…", "✨ 누락 발음·뜻 보완…", "✨ Completar audio y datos…", "✨ إكمال النطق والبيانات…")
    _add(T, "enr_dlg_title", "手动补全词库音频与词条", "手動補全詞庫音訊與詞條", "Enrich Deck Audio & Entries", "Stapel-Audio & Einträge ergänzen", "Enrichir l'audio et les fiches", "Ручное дополнение аудио и карточек", "デッキ音声・項目の手動補完", "덱 발음 및 항목 수동 보완", "Completar audio y fichas de mazos", "إثراء نطق وبيانات المجموعات")
    _add(T, "enr_dlg_sub", "扫描所选牌组中缺少发音、释义、音标或例句的词卡，联网补齐且绝不覆盖已有内容。", "掃描所選牌組中缺少發音、釋義、音標或例句的詞卡，連網補齊且絕不覆蓋已有內容。", "Scan selected deck(s) for missing audio, meanings, phonetics, or examples and backfill online without overwriting existing fields.", "Scannt ausgewählte Stapel nach fehlendem Audio, Bedeutungen oder Beispielen und ergänzt sie ohne vorhandene Inhalte zu überschreiben.", "Analyse les paquets sélectionnés et complète en ligne l'audio, les sens et les exemples manquants sans écraser vos données.", "Сканирует выбранные колоды и дополняет отсутствующее аудио, переводы и примеры без перезаписи ваших данных.", "選択デッキの不足音声・訳・発音記号・例文をスキャンし、既存内容を上書きせずオンライン補完します。", "선택한 덱에서 누락된 발음·뜻·발음기호·예문을 스캔해 기존 내용을 덮어쓰지 않고 온라인으로 보완합니다.", "Escanea los mazos seleccionados y completa online audio, significados y ejemplos faltantes sin sobrescribir tus datos.", "يفحص المجموعات المحددة ويكمل النطق والمعاني والأمثلة المفقودة عبر الإنترنت دون استبدال البيانات الموجودة.")
    _add(T, "enr_dlg_scope", "选择范围：", "選擇範圍：", "Target Scope:", "Zielbereich:", "Cible :", "Область:", "対象範囲：", "대상 범위:", "Alcance:", "النطاق:")
    _add(T, "enr_dlg_all_decks", "全部词库（所有外语牌组）", "全部詞庫（所有外語牌組）", "All Decks (all supported language decks)", "Alle Stapel (alle unterstützten Sprachstapel)", "Tous les paquets (langues prises en charge)", "Все колоды (все поддерживаемые языки)", "すべてのデッキ（対応言語すべて）", "모든 덱 (지원 언어 전체)", "Todos los mazos (idiomas compatibles)", "جميع المجموعات (جميع اللغات المدعومة)")
    _add(T, "enr_opt_audio", "补全缺失或损坏的发音（真人母语发音优先，自动回退自然 TTS）", "補全缺失或損壞的發音（真人母語發音優先，自動回退自然 TTS）", "Backfill missing/broken audio (native human recordings first, natural TTS fallback)", "Fehlendes/defektes Audio ergänzen (Muttersprachler zuerst, sonst TTS)", "Compléter l'audio manquant/corrompu (voix natives d'abord, puis TTS)", "Дополнить отсутствующее/битое аудио (носители сначала, затем TTS)", "不足・破損音声を補完（ネイティブ真人優先・自然TTS自動フォールバック）", "누락/손상 발음 보완 (원어민 육성 우선, 자연 TTS 자동 대체)", "Completar audio faltante/dañado (voces nativas primero, TTS de respaldo)", "إكمال النطق المفقود أو التالف (أصوات أصلية أولًا ثم TTS)")
    _add(T, "enr_opt_text", "补全缺失的释义、音标与双语例句（保留已有内容）", "補全缺失的釋義、音標與雙語例句（保留已有內容）", "Backfill missing translation, phonetics & bilingual examples (keep existing)", "Fehlende Übersetzung, Lautschrift & Beispiele ergänzen (Vorhandenes behalten)", "Compléter sens, phonétique et exemples bilingues manquants (conserver l'existant)", "Дополнить переводы, транскрипцию и примеры (сохраняя текущие)", "不足する訳・発音記号・対訳例文を補完（既存内容は保持）", "누락된 뜻·발음기호·예문 보완 (기존 내용 유지)", "Completar traducciones, fonética y ejemplos faltantes (conservando lo existente)", "إكمال الترجمة والرموز الصوتية والأمثلة المفقودة (مع حفظ الموجود)")
    _add(T, "enr_scan_summary", "已扫描 {total} 张词卡：发现 {need} 张待补全（缺音频 {aud}、缺释义 {mean}、缺例句 {ex}）", "已掃描 {total} 張詞卡：發現 {need} 張待補全（缺音訊 {aud}、缺釋義 {mean}、缺例句 {ex}）", "Scanned {total} cards: {need} need enrichment ({aud} audio, {mean} meaning, {ex} example)", "{total} Karten gescannt: {need} zu ergänzen ({aud} Audio, {mean} Bedeutung, {ex} Beispiel)", "{total} cartes analysées : {need} à enrichir ({aud} audio, {mean} sens, {ex} exemple)", "Проверено {total} карт: к дополнению {need} (аудио: {aud}, перевод: {mean}, примеры: {ex})", "{total} 枚をスキャン：補完対象 {need} 枚（音声 {aud}・訳 {mean}・例文 {ex}）", "{total}장 스캔 완료: 보완 필요 {need}장 (발음 {aud}, 뜻 {mean}, 예문 {ex})", "Escaneadas {total} tarjetas: {need} por completar ({aud} audio, {mean} significado, {ex} ejemplo)", "تم فحص {total} بطاقة: {need} تحتاج إكمال ({aud} نطق، {mean} معنى، {ex} مثال)")
    _add(T, "enr_scan_clean", "已扫描 {total} 张词卡：全部内容与发音均已完整，无需补全。", "已掃描 {total} 張詞卡：全部內容與發音均已完整，無需補全。", "Scanned {total} cards: all entries and audio are already complete!", "{total} Karten gescannt: Alle Einträge und Audiodateien sind vollständig!", "{total} cartes analysées : toutes les fiches et l'audio sont déjà complets !", "Проверено {total} карт: все карточки и озвучка уже заполнены!", "{total} 枚をスキャン：すべての項目と音声が揃っています。", "{total}장 스캔 완료: 모든 항목과 발음이 이미 완비되어 있습니다.", "Escaneadas {total} tarjetas: todas las fichas y audios ya están completos.", "تم فحص {total} بطاقة: جميع البطاقات والصوتيات مكتملة بالفعل.")
    _add(T, "enr_btn_start", "开始补全", "開始補全", "Start Enrichment", "Ergänzung starten", "Lancer l'enrichissement", "Начать дополнение", "補完を開始", "보완 시작", "Iniciar completado", "بدء الإكمال")
    _add(T, "enr_btn_stop", "停止", "停止", "Stop", "Stoppen", "Arrêter", "Остановить", "停止", "중지", "Detener", "إيقاف")
    _add(T, "enr_btn_rescan", "重新扫描", "重新掃描", "Rescan", "Neu scannen", "Réanalyser", "Пересканировать", "再スキャン", "다시 스캔", "Reescanear", "إعادة الفحص")
    _add(T, "enr_prog_working", "正在补全 ({cur}/{tot})：{w} · {lang}", "正在補全 ({cur}/{tot})：{w} · {lang}", "Enriching ({cur}/{tot}): {w} · {lang}", "Ergänze ({cur}/{tot}): {w} · {lang}", "Enrichissement ({cur}/{tot}) : {w} · {lang}", "Дополнение ({cur}/{tot}): {w} · {lang}", "補完中 ({cur}/{tot})：{w} · {lang}", "보완 중 ({cur}/{tot}): {w} · {lang}", "Completando ({cur}/{tot}): {w} · {lang}", "جارٍ الإكمال ({cur}/{tot}): {w} · {lang}")
    _add(T, "enr_prog_done", "补全完成：已更新 {upd}/{tot} 张卡片（真人发音 {h} 条，自然 TTS {t} 条）", "補全完成：已更新 {upd}/{tot} 張卡片（真人發音 {h} 條，自然 TTS {t} 條）", "Finished: updated {upd}/{tot} cards ({h} native human audio, {t} natural TTS)", "Fertig: {upd}/{tot} Karten aktualisiert ({h} Original-Audio, {t} TTS)", "Terminé : {upd}/{tot} cartes mises à jour ({h} voix natives, {t} TTS)", "Готово: обновлено {upd}/{tot} карт (живых озвучек: {h}, TTS: {t})", "補完完了：{upd}/{tot} 枚を更新（ネイティブ真人 {h} 件・自然TTS {t} 件）", "보완 완료: {upd}/{tot}장 업데이트 (원어민 육성 {h}건, 자연 TTS {t}건)", "Finalizado: {upd}/{tot} tarjetas actualizadas ({h} audio nativo, {t} TTS)", "اكتمل: تم تحديث {upd}/{tot} بطاقة ({h} نطق أصلي، {t} TTS)")
    _add(T, "enr_prog_stopped", "已停止（已保存前 {upd} 张卡片的补全结果）", "已停止（已保存前 {upd} 張卡片的補全結果）", "Stopped (saved {upd} enriched cards so far)", "Gestoppt ({upd} ergänzte Karten wurden gespeichert)", "Arrêté ({upd} cartes enrichies enregistrées)", "Остановлено (сохранено {upd} дополненных карт)", "停止しました（{upd} 枚の補完結果を保存済み）", "중지됨 ({upd}장 보완 결과 저장 완료)", "Detenido ({upd} tarjetas completadas guardadas)", "تم الإيقاف (تم حفظ {upd} بطاقة مكتملة)")

    _add(T, "set_goal_sec", "长期目标与考试倒计时", "長期目標與考試倒數計時", "Long-Term Goal & Exam Countdown", "Lernziel & Prüfungs-Countdown", "Objectif & Compte à rebours", "Цель и отсчёт до экзамена", "長期目標と試験カウントダウン", "장기 목표 및 시험 디데이", 'Objetivo a largo plazo y cuenta atrás', "الهدف طويل المدى والعد التنازلي")
    _add(T, "set_goal_name", "学习目标：", "學習目標：", "Goal Name:", "Lernziel:", "Objectif :", "Цель:", "学習目標：", "학습 목표:", 'Objetivo:', "اسم الهدف:")
    _add(T, "set_goal_date", "考试日期：", "考試日期：", "Target Date:", "Prüfungsdatum:", "Date cible :", "Дата экзамена:", "目標日：", "목표 날짜:", 'Fecha objetivo:', "تاريخ الهدف:")
    _add(T, "set_goal_ph", "例如：四级 / 雅思 / 德语 B1 / 西语 DELE / 日常词汇", "例如：四級 / 雅思 / 德語 B1 / 西語 DELE / 日常詞彙", "e.g., IELTS / DELE B2 / Daily Vocabulary", "z. B. Goethe B2 / TOEFL / Alltagswortschatz", "ex. : DELF B2 / TOEIC / Vocabulaire", "напр.: IELTS / DELE / Повседневная лексика", "例：TOEIC / 英語検定 / ドイツ語B1", "예: 토익 / 텝스 / 스페인어 DELE", 'ej.: DELE B2 / IELTS / Vocabulario diario', "مثال: آيلتس / مفردات يومية")
    _add(T, "set_date_ph", "YYYY-MM-DD（留空则仅显示目标名，不显示倒计时）", "YYYY-MM-DD（留空則僅顯示目標名，不顯示倒數）", "YYYY-MM-DD (leave blank for no countdown)", "YYYY-MM-DD (leer lassen ohne Countdown)", "AAAA-MM-JJ (laisser vide sans décompte)", "ГГГГ-ММ-ДД (пусто — без отсчёта)", "YYYY-MM-DD（空欄ならカウントダウン非表示）", "YYYY-MM-DD (비워두면 디데이 미표시)", 'AAAA-MM-DD (vacío para ocultar cuenta atrás)', "YYYY-MM-DD (اتركه فارغًا بدون عد تنازلي)")
    _add(T, "set_bind_sec", "词库角色绑定（按内部 ID 追踪，重命名牌组不丢失）", "詞庫角色綁定（按內部 ID 追蹤，重新命名不遺失）", "Deck Role Bindings (ID-tracked, rename-safe)", "Stapelzuordnung (ID-basiert, umbenennungssicher)", "Rôles des paquets (suivi par ID)", "Привязка колод (безопасно при переименовании)", "デッキ役割の紐付け（ID追跡・名前変更に強い）", "덱 역할 연결 (ID 추적으로 이름 변경 안전)", 'Asignación de mazos (seguimiento por ID)', "ربط أدوار المجموعات (آمن عند إعادة التسمية)")
    _add(T, "set_role_core", "主攻核心词库：", "主攻核心詞庫：", "Core Deck:", "Hauptstapel:", "Paquet principal :", "Основная колода:", "メイン単語帳：", "핵심 단어장:", 'Mazo principal:', "المجموعة الرئيسية:")
    _add(T, "set_role_vocab", "我的生词本：", "我的生詞本：", "Vocab Notebook:", "Vokabelheft:", "Carnet de mots :", "Словарь новых слов:", "マイ単語帳：", "내 단어장:", 'Cuaderno de vocabulario:', "دفتر الكلمات:")
    _add(T, "set_role_phrase", "口语短语库：", "口語短語庫：", "Phrases Deck:", "Phrasen-Stapel:", "Paquet d'expressions :", "Разговорные фразы:", "フレーズ集：", "회화 표현집:", 'Mazo de frases:', "مجموعة العبارات:")
    _add(T, "set_role_adv", "进阶拓展词库：", "進階拓展詞庫：", "Advanced Deck:", "Aufbaustapel:", "Paquet avancé :", "Продвинутая колода:", "上級単語帳：", "심화 단어장:", 'Mazo avanzado:', "المجموعة المتقدمة:")

    _add(T, "set_ota_sec", "外观主题与版本更新", "外觀主題與版本更新", "Appearance, Language & Updates", "Erscheinungsbild, Sprache & Updates", "Apparence, langue et mises à jour", "Тема, язык и обновления", "外観・言語とアップデート", "테마·언어 및 업데이트", 'Apariencia, idioma y actualizaciones', "المظهر واللغة والتحديثات")
    _add(T, "set_theme_lbl", "界面外观：", "介面外觀：", "Appearance:", "Erscheinungsbild:", "Apparence :", "Тема оформления:", "外観テーマ：", "화면 테마:", 'Apariencia:', "المظهر:")
    _add(T, "set_theme_follow", "跟随系统", "跟隨系統", "Follow System", "Systemstandard", "Suivre le système", "Как в системе", "システムに従う", "시스템 설정 따름", 'Seguir al sistema', "اتباع النظام")
    _add(T, "set_theme_light", "浅色模式", "淺色模式", "Light", "Hell", "Clair", "Светлая", "ライト", "라이트 모드", 'Claro', "فاتح")
    _add(T, "set_theme_dark", "深色模式", "深色模式", "Dark", "Dunkel", "Sombre", "Тёмная", "ダーク", "다크 모드", 'Oscuro', "داكن")
    _add(T, "set_lang_lbl", "界面语言：", "介面語言：", "Language:", "Sprache:", "Langue :", "Язык интерфейса:", "表示言語：", "인터페이스 언어:", 'Idioma:', "لغة الواجهة:")
    _add(T, "set_cur_ver", "当前版本：v{v}", "目前版本：v{v}", "Current Version: v{v}", "Aktuelle Version: v{v}", "Version actuelle : v{v}", "Текущая версия: v{v}", "現在のバージョン：v{v}", "현재 버전: v{v}", 'Versión actual: v{v}', "الإصدار الحالي: v{v}")
    _add(T, "set_btn_upd", "检查 / 安装更新…", "檢查 / 安裝更新…", "Check / Install Updates…", "Nach Updates suchen…", "Vérifier les mises à jour…", "Проверить обновления…", "更新を確認 / 適用…", "업데이트 확인 / 설치…", 'Buscar / instalar actualizaciones…', "التحقق من التحديثات…")
    _add(T, "set_auto_chk_upd", "启动时自动检查新版本通知", "啟動時自動檢查新版本通知", "Auto-check for updates on launch", "Beim Start automatisch auf Updates prüfen", "Vérifier les mises à jour au lancement", "Проверять обновления при запуске", "起動時に新しい更新を自動確認", "시작 시 새 버전 자동 확인", 'Buscar actualizaciones al iniciar', "التحقق التلقائي من التحديثات عند البدء")
    _add(T, "set_upd_url_lbl", "更新源：", "更新來源：", "Update URL:", "Update-URL:", "URL de mise à jour :", "Источник обновлений:", "更新元 URL：", "업데이트 URL:", 'Fuente:', "رابط التحديث:")
    _add(T, "set_upd_url_ph", "可选：填写 version.json 地址（如 Gitee / OSS / GitHub）", "可選：填寫 version.json 位址（如 Gitee / OSS）", "Optional: version.json manifest URL", "Optional: URL zu version.json", "Optionnel : URL vers version.json", "Необязательно: URL файла version.json", "任意：version.json の URL", "선택: version.json 주소", 'Opcional: URL del manifiesto version.json', "اختياري: رابط version.json")

    _add(T, "set_pol_sec", "本地优先与云同步接口", "本機優先與雲同步介面", "Local-First Policy & Cloud Sync", "Lokale Daten & Cloud-Sync", "Politique locale et Synchro Cloud", "Локальный приоритет и облако", "ローカル優先とクラウド同期", "로컬 우선 정책 및 클라우드 동기화", 'Política local y sincronización en la nube', "السياسة المحلية والمزامنة السحابية")
    _add(T, "set_block_off", "默认关闭官方软件及内置插件自动更新（推荐）", "預設關閉官方軟體及內建外掛自動更新（推薦）", "Disable upstream Anki & bundled add-on auto-updates (Rec.)", "Offizielle Anki- & Add-on-Auto-Updates deaktivieren (Empf.)", "Désactiver les mises à jour auto officielles Anki (Rec.)", "Отключить автообновления Anki и плагинов (Рек.)", "公式 Anki と内蔵アドオンの自動更新を無効化（推奨）", "공식 Anki 및 내장 애드온 자동 업데이트 차단 (추천)", 'Desactivar actualizaciones automáticas oficiales de Anki (Rec.)', "تعطيل تحديثات Anki الرسمية التلقائية (موصى به)")
    _add(T, "set_show_sync", "在顶部栏显示云同步（AnkiWeb / 自建同步服务器）", "在頂部列顯示雲同步（AnkiWeb / 自建同步伺服器）", "Show Sync button in top toolbar", "Sync-Button in der oberen Leiste anzeigen", "Afficher Synchro dans la barre supérieure", "Показывать «Синхр.» на верхней панели", "上部バーに「同期」ボタンを表示", "상단 바에 클라우드 동기화 버튼 표시", 'Mostrar botón Sincronizar en la barra superior', "إظهار زر المزامنة في الشريط العلوي")
    _add(T, "set_auto_sync", "启动与退出时自动同步（关闭可秒开秒关，建议仅手动同步）", "啟動與退出時自動同步（關閉可秒開秒關，建議僅手動同步）", "Auto-sync on startup/exit (keep off for instant launch)", "Beim Start/Beenden automatisch synchronisieren", "Synchro auto au démarrage/fermeture", "Автосинхронизация при запуске/выходе", "起動・終了時に自動同期（オフで高速起動）", "시작 및 종료 시 자동 동기화 (해제 시 빠른 실행)", 'Sincronizar al abrir/cerrar (desactívalo para inicio instantáneo)', "المزامنة التلقائية عند التشغيل/الإغلاق")
    _add(T, "set_sync_url_lbl", "自建同步：", "自建同步：", "Custom Server:", "Eigener Server:", "Serveur perso :", "Свой сервер:", "独自サーバー：", "자체 서버:", 'Servidor propio:', "خادم مخصص:")
    _add(T, "set_sync_url_ph", "可选：自建同步服务器地址，留空则仅使用 AnkiWeb/本地", "可選：自建同步伺服器位址，留空則僅使用 AnkiWeb/本機", "Optional: custom sync server URL", "Optional: eigene Sync-Server-URL", "Optionnel : URL de serveur de synchro", "Необязательно: URL своего сервера", "任意：セルフホスト同期サーバー URL", "선택: 자체 동기화 서버 주소", 'Opcional: URL de servidor de sincronización propio', "اختياري: رابط خادم المزامنة المخصص")
    _add(T, "set_sync_logged_in", "已登录同步账号：{uname}", "已登入同步帳號：{uname}", "Signed in: {uname}", "Angemeldet: {uname}", "Connecté : {uname}", "Вход выполнен: {uname}", "ログイン中：{uname}", "로그인됨: {uname}", 'Conectado: {uname}', "مسجل الدخول: {uname}")
    _add(T, "set_sync_logged_in_noname", "已登录同步账号", "已登入同步帳號", "Signed in to Sync", "Angemeldet", "Connecté", "Вход выполнен", "同期アカウント接続済み", "동기화 계정 연결됨", 'Sesión de sincronización activa', "تم تسجيل الدخول للمزامنة")
    _add(T, "set_sync_logged_out", "当前未登录 Anki 账号（纯本地离线）", "目前未登入 Anki 帳號（純本機離線）", "Not signed in (local offline mode)", "Nicht angemeldet (lokal offline)", "Non connecté (mode hors ligne local)", "Вход не выполнен (локальный режим)", "未ログイン（ローカルオフライン）", "로그인 안 됨 (로컬 오프라인 모드)", 'Sin iniciar sesión (modo local sin conexión)', "غير مسجل الدخول (وضع محلي)")
    _add(T, "set_sync_do_sync", "同步数据", "同步資料", "Sync Now", "Jetzt synchronisieren", "Synchroniser", "Синхронизировать", "今すぐ同期", "데이터 동기화", 'Sincronizar ahora', "مزامنة الآن")
    _add(T, "set_sync_do_login", "登录账号", "登入帳號", "Sign In", "Anmelden", "Se connecter", "Войти", "ログイン", "로그인", 'Iniciar sesión', "تسجيل الدخول")
    _add(T, "set_sync_do_reg", "注册账号", "註冊帳號", "Register", "Registrieren", "Créer un compte", "Регистрация", "新規登録", "계정 만들기", 'Registrarse', "إنشاء حساب")
    _add(T, "set_sync_do_logout", "退出登录", "登出", "Sign Out", "Abmelden", "Déconnexion", "Выйти", "ログアウト", "로그아웃", 'Cerrar sesión', "تسجيل الخروج")

    _add(T, "set_tools_sec", "导入备份与维护工具", "匯入備份與維護工具", "Import, Backup & Maintenance Tools", "Import, Sicherung & Wartung", "Import, sauvegarde et outils", "Импорт, бэкап и обслуживание", "インポート・バックアップ・保守ツール", "가져오기·백업 및 유지관리 도구", 'Importación, copias y mantenimiento', "أدوات الاستيراد والنسخ الاحتياطي والصيانة")
    _add(T, "tool_import", "导入词库", "匯入詞庫", "Import Deck", "Stapel importieren", "Importer", "Импорт колоды", "単語帳取込", "가져오기", 'Importar mazo', "استيراد")
    _add(T, "tool_export", "导出/备份", "匯出/備份", "Export/Backup", "Export/Sicherung", "Exporter", "Экспорт/Бэкап", "書出/バックアップ", "내보내기/백업", 'Exportar/Copia', "تصدير/نسخ")
    _add(T, "tool_backup_now", "立即本地备份", "立即本機備份", "Backup Now", "Jetzt sichern", "Sauvegarder", "Создать бэкап", "今すぐバックアップ", "즉시 로컬 백업", 'Copia local ahora', "نسخ احتياطي الآن")
    _add(T, "tool_open_data", "打开数据目录", "開啟資料目錄", "Open Data Folder", "Datenordner öffnen", "Ouvrir dossier", "Папка данных", "データフォルダ", "데이터 폴더 열기", 'Carpeta de datos', "فتح مجلد البيانات")
    _add(T, "tool_fsrs", "FSRS 助手", "FSRS 助手", "FSRS Helper", "FSRS-Helfer", "Assistant FSRS", "Помощник FSRS", "FSRS ヘルパー", "FSRS 도우미", 'Asistente FSRS', "مساعد FSRS")
    _add(T, "tool_check_db", "检查数据库", "檢查資料庫", "Check DB", "Datenbank prüfen", "Vérifier BD", "Проверить БД", "DB をチェック", "DB 검사", 'Comprobar BD', "فحص القاعدة")
    _add(T, "tool_check_media", "清理媒体", "清理媒體", "Check Media", "Medien prüfen", "Vérifier médias", "Очистка медиа", "メディア整理", "미디어 정리", 'Comprobar medios', "فحص الوسائط")
    _add(T, "tool_note_types", "笔记模板", "筆記模板", "Note Types", "Notiztypen", "Types de notes", "Типы записей", "ノートタイプ", "노트 유형", 'Tipos de nota', "أنواع الملاحظات")
    _add(T, "tool_switch_profile", "切换用户档", "切換使用者設定檔", "Switch Profile", "Profil wechseln", "Changer profil", "Сменить профиль", "プロファイル切替", "프로필 전환", 'Cambiar perfil', "تبديل الملف")
    _add(T, "tool_engine_prefs", "底层引擎设置", "底層引擎設定", "Engine Prefs", "Basis-Einstellungen", "Préférences moteur", "Настройки движка", "エンジン設定", "엔진 기본 설정", 'Ajustes del motor', "إعدادات المحرك")
    _add(T, "tool_onboarding", "使用须知与新手引导", "使用須知與新手引導", "Notice & Onboarding", "Hinweise & Guide", "Notice & Guide", "Правила и гид", "利用規約とガイド", "이용안내 및 가이드", 'Aviso y guía inicial', "الإرشادات والدليل")
    _add(T, "set_show_menubar", "临时显示传统顶部菜单栏（Ctrl+Shift+M）", "臨時顯示傳統頂部選單列（Ctrl+Shift+M）", "Show classic menu bar (Ctrl+Shift+M)", "Klassische Menüleiste anzeigen (Strg+Umschalt+M)", "Afficher barre de menus classique (Ctrl+Maj+M)", "Показать классическое меню (Ctrl+Shift+M)", "従来のメニューバーを表示 (Ctrl+Shift+M)", "기존 상단 메뉴바 표시 (Ctrl+Shift+M)", 'Mostrar barra de menú clásica (Ctrl+Shift+M)', "إظهار شريط القوائم التقليدي (Ctrl+Shift+M)")
    _add(T, "set_data_dir_lbl", "独立学习数据目录：{path}", "獨立學習資料目錄：{path}", "Portable Data Folder: {path}", "Lern-Datenordner: {path}", "Dossier de données : {path}", "Папка данных: {path}", "学習データフォルダ：{path}", "학습 데이터 폴더: {path}", 'Carpeta de datos local: {path}', "مجلد البيانات: {path}")
    _add(T, "set_agpl_lbl", "Antiempty Desk基于开源项目Anki（GNU AGPLv3）与FSRS算法构建，遵循AGPL-3.0协议。", "Antiempty Desk 基於開源專案 Anki（GNU AGPLv3）與 FSRS 演算法建構，遵循 AGPL-3.0 協議。", "Built on open-source Anki (GNU AGPLv3) & FSRS algorithm, licensed under AGPL-3.0.", "Basiert auf Open-Source Anki (GNU AGPLv3) & FSRS, lizenziert unter AGPL-3.0.", "Basé sur Anki (GNU AGPLv3) et l'algorithme FSRS, sous licence AGPL-3.0.", "Основано на Anki (GNU AGPLv3) и алгоритме FSRS под лицензией AGPL-3.0.", "オープンソース Anki (GNU AGPLv3) と FSRS に基づき構築（AGPL-3.0）。", "오픈소스 Anki (GNU AGPLv3)와 FSRS 알고리즘 기반으로 구축 (AGPL-3.0).", 'Basado en Anki (GNU AGPLv3) y FSRS, licenciado bajo AGPL-3.0.', "مبني على مشروع Anki مفتوح المصدر (GNU AGPLv3) وخوارزمية FSRS.")
    _add(T, "set_mistake_book", "错词本", "錯詞本", "Mistakes", "Fehlerbuch", "Erreurs", "Ошибки", "苦手語リスト", "오답노트", 'Errores', "دفتر الأخطاء")
    _add(T, "set_mistake_book_n", "错词本 ({n})", "錯詞本 ({n})", "Mistakes ({n})", "Fehlerbuch ({n})", "Erreurs ({n})", "Ошибки ({n})", "苦手語 ({n})", "오답노트 ({n})", 'Errores ({n})', "الأخطاء ({n})")

    # ---- Software Update Dialog ----
    _add(T, "upd_win_title", "检查与推送更新", "檢查與推播更新", "Software Updates", "Software-Updates", "Mises à jour", "Обновления программы", "ソフトウェア更新", "소프트웨어 업데이트", 'Actualizaciones de software', "تحديثات البرنامج")
    _add(T, "upd_title", "Antiempty Desk 软件更新", "Antiempty Desk 軟體更新", "Antiempty Desk Updates", "Antiempty Desk Updates", "Mises à jour Antiempty Desk", "Обновления Antiempty Desk", "Antiempty Desk アップデート", "Antiempty Desk 소프트웨어 업데이트", 'Actualizaciones de Antiempty Desk', "تحديثات Antiempty Desk")
    _add(T, "upd_local_ver", "当前本地版本：v{v}", "目前本機版本：v{v}", "Installed Version: v{v}", "Installierte Version: v{v}", "Version installée : v{v}", "Текущая версия: v{v}", "現在のローカルバージョン：v{v}", "현재 설치 버전: v{v}", 'Versión instalada: v{v}', "الإصدار المثبت: v{v}")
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
    _add(T, "card_btn_skip", "⏭ 跳过翻面 (Space)", "⏭ 跳過翻面 (Space)", "⏭ Flip Card (Space)", "⏭ Umdrehen (Space)", "⏭ Retourner (Space)", "⏭ Ответ (Space)", "⏭ めくる (Space)", "⏭ 넘기기 (Space)", '⏭ Voltear (Space)', "⏭ تخطي للوجه الخلفي (Space)")
    _add(T, "card_listen_title", "纯盲听训练 · 听音反应词义", "純盲聽訓練 · 聽音反應詞義", "Blind Listening · Recall meaning from audio", "Hörtraining · Bedeutung nur per Audio abrufen", "Écoute pure · Retrouvez le sens à l'oral", "Аудирование · Вспомните значение на слух", "リスニング練習 · 音だけで意味を想起", "순수 듣기 · 소리만으로 뜻 떠올리기", 'Escucha pura · Recuerda el significado', "استماع صافي · تذكّر المعنى من الصوت")
    _add(T, "card_listen_sub", "不看拼写和中文，直接听声音想出意思", "不看拼寫和中文，直接聽聲音想出意思", "Recall the meaning straight from sound alone", "Ohne Text direkt aus dem Klang erschließen", "Devinez le sens sans texte affiché", "Вспомните перевод без текста и подсказок", "文字を見ずに音だけで意味を思い出しましょう", "철자와 뜻 없이 소리만 듣고 떠올려 보세요", 'Recuerda el significado solo a partir del audio', "تذكر المعنى مباشرة من الصوت دون نص")
    _add(T, "card_listen_replay", "🔊 重播 (R)", "🔊 重播 (R)", "🔊 Replay (R)", "🔊 Wiederholen (R)", "🔊 Réécouter (R)", "🔊 Повтор (R)", "🔊 再再生 (R)", "🔊 다시 듣기 (R)", '🔊 Repetir (R)', "🔊 إعادة (R)")
    _add(T, "card_listen_flip", "👁 翻面验证 (Space)", "👁 翻面驗證 (Space)", "👁 Check Answer (Space)", "👁 Antwort zeigen (Space)", "👁 Vérifier (Space)", "👁 Проверить (Space)", "👁 答えを見る (Space)", "👁 정답 확인 (Space)", '👁 Ver respuesta (Space)', "👁 عرض الإجابة (Space)")
    _add(T, "card_kbd_lbl", "⌨ 快捷键 ▾", "⌨ 快捷鍵 ▾", "⌨ Shortcuts ▾", "⌨ Kürzel ▾", "⌨ Raccourcis ▾", "⌨ Клавиши ▾", "⌨ ショートカット ▾", "⌨ 단축키 ▾", '⌨ Atajos ▾', "⌨ الاختصارات ▾")
    _add(T, "card_back_syl", "音节", "音節", "Syllables", "Silben", "Syllabes", "Слоги", "音節", "음절", 'Sílabas', "المقاطع")
    _add(T, "card_res_mastered", "🎉 已攻克 · 移出错词本", "🎉 已攻克 · 移出錯詞本", "🎉 Mastered · Cleared from Mistakes", "🎉 Gemeistert · Aus Fehlerbuch entfernt", "🎉 Maîtrisé · Retiré des erreurs", "🎉 Освоено · Убрано из ошибок", "🎉 習得 · 苦手リスト解除", "🎉 정복 완료 · 오답노트 해제", '🎉 Dominada · Quitada de Errores', "🎉 تم الإتقان · أزيل من الأخطاء")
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
    _add(T, "dmenu_delete", "删除牌组", "刪除牌組", "Delete Deck", "Löschen", "Supprimer", "Удалить", "削除", "삭제", 'Eliminar mazo', "حذف")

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

    _add(T, "bottom_deck_options", "牌组选项", "牌組選項", "Deck Options", "Stapeloptionen", "Options du paquet", "Опции колоды", "デッキ設定", "덱 옵션", "Opciones", "خيارات المجموعة")
    _add(T, "br_sidebar_filter", "侧边栏筛选条件", "側邊欄篩選條件", "Sidebar filter", "Seitenleistenfilter", "Filtre de la barre latérale", "Фильтр боковой панели", "サイドバーフィルタ", "사이드바 필터", "Filtro de barra lateral", "تصفية الشريط الجانبي")
    _add(T, "br_col_sort_field", "排序字段", "排序欄位", "Sort Field", "Sortierfeld", "Champ de tri", "Поле сортировки", "ソートフィールド", "정렬 필드", "Campo de orden", "حقل الفرز")
    _add(T, "br_col_card_template", "卡片模板", "卡片範本", "Card", "Karte", "Carte", "Карточка", "カード", "카드", "Tarjeta", "البطاقة")
    _add(T, "br_col_due", "到期", "到期", "Due", "Fällig", "Échéance", "Срок", "期日", "예정", "Vencimiento", "الاستحقاق")
    _add(T, "br_col_deck", "牌组", "牌組", "Deck", "Stapel", "Paquet", "Колода", "デッキ", "덱", "Mazo", "المجموعة")
    _add(T, "br_col_tags", "标签", "標籤", "Tags", "Schlagwörter", "Étiquettes", "Метки", "タグ", "태그", "Etiquetas", "الوسوم")
    _add(T, "br_col_notetype", "笔记模板", "筆記範本", "Note Type", "Notiztyp", "Type de note", "Тип записи", "ノートタイプ", "노트 유형", "Tipo de nota", "نوع الملاحظة")
    _add(T, "br_col_ivl", "间隔", "間隔", "Interval", "Intervall", "Intervalle", "Интервал", "間隔", "간격", "Intervalo", "الفاصل")
    _add(T, "br_col_ease", "简易度", "簡易度", "Ease", "Leichtigkeit", "Facilité", "Лёгкость", "易しさ", "난이도", "Facilidad", "السهولة")
    _add(T, "br_col_lapses", "遗忘", "遺忘", "Lapses", "Fehlschläge", "Oublis", "Провалы", "忘却", "오답", "Fallos", "الأخطاء")
    _add(T, "br_col_reps", "复习", "複習", "Reviews", "Wiederholungen", "Révisions", "Повторы", "復習回数", "복습", "Repasos", "المراجعات")
    _add(T, "br_due_new_fmt", "新卡片 #{n}", "新卡片 #{n}", "New #{n}", "Neu #{n}", "Nouvelle #{n}", "Новая #{n}", "新規 #{n}", "새 카드 #{n}", "Nueva #{n}", "جديدة #{n}")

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
    _add(T, "step1_due_d", "先点上方蓝色按钮，用「音节」模式刷完主线待学词库（生疏长词切「跟打」最顺手）。", "先點上方藍色按鈕，用「音節」模式刷完主線待學詞庫（生疏長詞切「跟打」最順手）。", "Click the blue Start button above in Syllable mode to finish today's queue (use Copy for long words).", "Klicken Sie oben auf Start im Silben-Modus (bei langen Wörtern hilft Nachschreiben).", "Lancez la file du jour en mode Syllabes (utilisez Copie pour les mots longs).", "Начните с кнопки сверху в режиме «Слоги» (для длинных слов удобен «Набор»).", "上の青いボタンから「音節」モードで今日の予定を完了しましょう（長単語は「模写」が快適）。", "위 파란 버튼으로 음절 모드 학습을 먼저 마치세요 (긴 단어는 따라치기 추천).", "Pulsa el botón azul en modo Sílabas para completar hoy (usa Copia para palabras largas).", "اضغط الزر الأزرق أعلاه بوضع المقاطع لإكمال قائمة اليوم.")
    _add(T, "step1_due_btn", "音节开始", "音節開始", "Start Syllables", "Mit Silben starten", "Mode Syllabes", "Начать (Слоги)", "音節で開始", "음절 학습 시작", "Iniciar Sílabas", "ابدأ بالمقاطع")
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
    _add(T, "step4_exam_btn", "去做考试", "去做考試", "Take Exam", "Zur Prüfung", "Passer l'examen", "Пройти экзамен", "試験へ進む", "시험 보기", "Hacer examen", "بدء الامتحان")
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
    _add(T, "ov_mode_title", "各训练模式独立进度（永久累计）", "各訓練模式獨立進度（永久累計）", "Progress by Study Mode (All-Time)", "Fortschritt je Lernmodus (Gesamt)", "Progression par mode (Cumulée)", "Прогресс по режимам (Всего)", "モード別累計進捗", "학습 모드별 누적 진행도", "Progreso por modo (Acumulado)", "التقدم حسب الوضع (تراكمي)")
    _add(T, "ov_mode_fam", "熟悉度", "熟悉度", "Familiar", "Vertraut", "Familier", "Знакомо", "定着度", "친숙도", "Familiar", "مألوف")
    _add(T, "ov_mode_first", "首拼", "首拼", "1st-Try", "1. Vers.", "1er coup", "С 1-й", "一発", "첫시도", "1.º", "الأولى")
    _add(T, "ov_mode_row", "{u} 词（今日 {t}）", "{u} 詞（今日 {t}）", "{u} ({t} today)", "{u} ({t} heute)", "{u} ({t} auj.)", "{u} (сег. {t})", "{u} 語（今日 {t}）", "{u}단어 (오늘 {t})", "{u} ({t} hoy)", "{u} ({t} اليوم)")
    _add(T, "ov_mode_row_acc", "{u} 词（今日 {t} · {lbl} {acc}%）", "{u} 詞（今日 {t} · {lbl} {acc}%）", "{u} ({t} today · {lbl} {acc}%)", "{u} ({t} heute · {lbl} {acc}%)", "{u} ({t} auj. · {lbl} {acc}%)", "{u} (сег. {t} · {lbl} {acc}%)", "{u} 語（今日 {t} · {lbl} {acc}%）", "{u}단어 (오늘 {t} · {lbl} {acc}%)", "{u} ({t} hoy · {lbl} {acc}%)", "{u} ({t} اليوم · {lbl} {acc}%)")
    _add(T, "ov_decks_title", "各词库掌握进度", "各詞庫掌握進度", "Deck Progress", "Stapel-Fortschritt", "Progression par paquet", "Прогресс по колодам", "デッキ別進捗", "단어장별 진행도", "Progreso por mazo", "تقدم المجموعات")
    _add(T, "ov_decks_empty", "暂无词库数据", "暫無詞庫資料", "No deck data yet", "Noch keine Stapeldaten", "Aucune donnée de paquet", "Нет данных по колодам", "デッキデータがありません", "단어장 데이터가 없습니다", "Sin datos de mazos", "لا توجد بيانات مجموعات")
    _add(T, "ov_deck_stat", "{s} / {t} 词 ({p}%)", "{s} / {t} 詞 ({p}%)", "{s} / {t} ({p}%)", "{s} / {t} ({p}%)", "{s} / {t} ({p}%)", "{s} / {t} ({p}%)", "{s} / {t} 語 ({p}%)", "{s} / {t} ({p}%)", "{s} / {t} ({p}%)", "{s} / {t} ({p}%)")
    _add(T, "ov_fc14_title", "未来 14 天复习预测", "未來 14 天複習預測", "14-Day Review Forecast", "14-Tage-Prognose", "Prévisions sur 14 jours", "Прогноз на 14 дней", "今後14日間の復習予測", "향후 14일 복습 예측", "Previsión de 14 días", "توقعات المراجعة لـ 14 يومًا")
    _add(T, "ov_fc14_sub", "共 {tot} 词 · 日均 {avg} 词", "共 {tot} 詞 · 日均 {avg} 詞", "Total {tot} · Avg {avg}/day", "Gesamt {tot} · Ø {avg}/Tag", "Total {tot} · Moy. {avg}/j", "Всего {tot} · Ср. {avg}/д", "計 {tot} 語 · 日平均 {avg} 語", "총 {tot} · 일평균 {avg}", "Total {tot} · Prom. {avg}/d", "الإجمالي {tot} · المعدل {avg}/يوم")
    _add(T, "ov_tr14_title", "近 14 天学习趋势", "近 14 天學習趨勢", "Last 14 Days Activity", "Aktivität der letzten 14 Tage", "Tendance des 14 derniers jours", "Активность за 14 дней", "直近14日間の学習推移", "최근 14일 학습 추이", "Actividad de últimos 14 días", "نشاط آخر 14 يومًا")
    _add(T, "ov_tr14_sub", "活跃 {act}/14 天 · 累计 {tot} 词次", "活躍 {act}/14 天 · 累計 {tot} 詞次", "Active {act}/14d · {tot} reviews", "Aktiv {act}/14T · {tot} Wdh.", "Actif {act}/14j · {tot} rép.", "Активно {act}/14 дн. · {tot} отв.", "学習 {act}/14 日 · 計 {tot} 回", "활동 {act}/14일 · 총 {tot}회", "Activo {act}/14 d. · {tot} rep.", "نشط {act}/14ي · {tot} مراجعة")
    _add(T, "ov_stage_title", "词库记忆阶段分布", "詞庫記憶階段分佈", "Card Maturity Breakdown", "Karten-Reifegrade", "Répartition des stades de mémoire", "Распределение карточек по этапам", "記憶ステージ分布", "기억 단계별 분포", "Distribución de madurez", "توزيع مراحل الذاكرة")
    _add(T, "ov_stage_sub", "总计 {tot} 张卡片", "總計 {tot} 張卡片", "{tot} cards total", "Gesamt {tot} Karten", "{tot} cartes au total", "Всего {tot} карточек", "計 {tot} 枚", "총 {tot}장", "{tot} tarjetas en total", "إجمالي {tot} بطاقة")
    _add(T, "ov_stage_new", "未学习", "未學習", "Unseen", "Neu", "Nouvelles", "Новые", "未学習", "미학습", "Nuevas", "جديدة")
    _add(T, "ov_stage_learn", "学习中", "學習中", "Learning", "Lernen", "En cours", "Изучаются", "学習中", "학습 중", "Aprendiendo", "قيد التعلم")
    _add(T, "ov_stage_young", "巩固中 (<21天)", "鞏固中 (<21天)", "Young (<21d)", "Jung (<21T)", "Jeunes (<21j)", "Молодые (<21д)", "定着中 (<21日)", "정착 중 (<21일)", "Jóvenes (<21d)", "قيد التثبيت (<21ي)")
    _add(T, "ov_stage_mature", "已稳固 (≥21天)", "已穩固 (≥21天)", "Mature (≥21d)", "Reif (≥21T)", "Mûres (≥21j)", "Зрелые (≥21д)", "定着済 (≥21日)", "완전 정착 (≥21일)", "Maduras (≥21d)", "راسخة (≥21ي)")
    _add(T, "ov_hist_title", "近期自测与考试档案", "近期自測與考試檔案", "Recent Quizzes & Exams", "Letzte Tests & Prüfungen", "Historique des tests et examens", "История тестов и экзаменов", "最近のテスト・試験履歴", "최근 테스트 및 시험 기록", "Historial de tests y exámenes", "سجل الاختبارات والامتحانات")
    _add(T, "home_exam", "正式考试", "正式考試", "Formal Exam", "Prüfung", "Examen", "Экзамен", "本試験", "모의고사", "Examen formal", "امتحان رسمي")
    _add(T, "ov_hist_empty", "尚未产生入档自测或考试记录，可随时在首页点击「自测 / 考试」检验掌握度。", "尚未產生入檔自測或考試記錄，可隨時在首頁點擊「自測 / 考試」檢驗掌握度。", "No recorded quizzes or exams yet. Click Quiz or Exam on Home anytime.", "Noch keine Einträge. Starten Sie jederzeit einen Test oder eine Prüfung.", "Aucun test ou examen enregistré. Lancez-en un depuis l'accueil.", "Записей пока нет. Запустите тест или экзамен на главной странице.", "まだ記録がありません。ホームの「テスト / 試験」からいつでも受験できます。", "기록이 없습니다. 홈에서 테스트 또는 시험을 시작해 보세요.", "Aún no hay registros. Inicia un Autotest o Examen desde Inicio.", "لا توجد سجلات بعد. ابدأ اختبارًا أو امتحانًا من الرئيسية.")
    _add(T, "ov_hist_row_vocab", "≈ {v} 词（{c}/{t} 题）", "≈ {v} 詞（{c}/{t} 題）", "≈ {v} words ({c}/{t})", "≈ {v} Wörter ({c}/{t})", "≈ {v} mots ({c}/{t})", "≈ {v} слов ({c}/{t})", "≈ {v} 語（{c}/{t} 問）", "≈ {v}어 ({c}/{t})", "≈ {v} pal. ({c}/{t})", "≈ {v} كلمة ({c}/{t})")
    _add(T, "ov_hist_row_score", "{s} 分 · {g}（{c}/{t} 题）", "{s} 分 · {g}（{c}/{t} 題）", "{s} pts · {g} ({c}/{t})", "{s} Pkt · {g} ({c}/{t})", "{s} pts · {g} ({c}/{t})", "{s} б. · {g} ({c}/{t})", "{s} 点 · {g}（{c}/{t} 問）", "{s}점 · {g} ({c}/{t})", "{s} pts · {g} ({c}/{t})", "{s} نقطة · {g} ({c}/{t})")
    _add(T, "ov_native_tip", "打开 Anki 原生高级统计报表（热力图、记忆曲线与未来负荷）", "開啟 Anki 原生進階統計報表（熱力圖、記憶曲線與未來負荷）", "Open native Anki advanced stats (retention, curves, future due)", "Native Anki-Detailstatistiken öffnen", "Ouvrir les statistiques avancées natives d'Anki", "Открыть расширенную статистику Anki", "Anki 標準の詳細統計レポートを開く", "Anki 기본 고급 통계 리포트 열기", "Abrir estadísticas nativas avanzadas de Anki", "فتح إحصائيات Anki المتقدمة")

    # ---- FSRS Helper Dialog ----
    _add(T, "fsrs_sub", "全局调度微调、异常修复与常用自动选项（FSRS 助手功能已整合至此）", "全域排程微調、異常修復與常用自動選項（FSRS 助手功能已整合至此）", "Global FSRS rescheduling, maintenance fixes, and automation options", "FSRS-Neuplanung, Wartung und Automatik-Optionen", "Replanification FSRS, maintenance et options automatiques", "Перепланирование FSRS, исправление и автоматизация", "FSRS 一括再スケジュール・修復・自動設定", "FSRS 일괄 재조정, 오류 복구 및 자동 옵션", "Reprogramación global FSRS, mantenimiento y automatización", "أدوات جدولة FSRS والصيانة والخيارات التلقائية")
    _add(T, "fsrs_sec_batch", "批量调度工具", "批次排程工具", "Batch Scheduling Tools", "Stapel-Planungstools", "Outils de planification par lot", "Пакетное планирование", "一括スケジュールツール", "일괄 스케줄링 도구", "Herramientas por lotes", "أدوات الجدولة الجماعية")
    _add(T, "fsrs_sec_fix", "异常修复与维护", "異常修復與維護", "Fixes & Maintenance", "Korrekturen & Wartung", "Corrections et maintenance", "Исправления и уход", "修復とメンテナンス", "오류 복구 및 유지관리", "Reparación y mantenimiento", "الإصلاح والصيانة")
    _add(T, "fsrs_sec_auto", "常用自动选项", "常用自動選項", "Automation Options", "Automatik-Optionen", "Options automatiques", "Автоматические опции", "自動オプション", "자동화 옵션", "Opciones automáticas", "خيارات تلقائية")
    _add(T, "fsrs_btn_resched_all", "重排全部卡片", "重排全部卡片", "Reschedule All Cards", "Alle Karten neu planen", "Replanifier tout", "Перепланировать всё", "全カードを再スケジュール", "전체 카드 재조정", "Reprogramar todas", "إعادة جدولة الكل")
    _add(T, "fsrs_btn_resched_rec", "重排近 {d} 天卡片", "重排近 {d} 天卡片", "Reschedule Last {d}d", "Letzte {d}T neu planen", "Replanifier ({d}j)", "Перепланировать ({d} д.)", "直近 {d} 日分を再調整", "최근 {d}일 카드 재조정", "Reprogramar ({d} d.)", "إعادة جدولة آخر {d}ي")
    _add(T, "fsrs_btn_free_days", "安排休息日", "安排休息日", "Set Free Days", "Freie Tage festlegen", "Jours de repos", "Дни отдыха", "休養日を設定", "휴식일 설정", "Días libres", "تحديد أيام الراحة")
    _add(T, "fsrs_btn_postpone", "推迟复习", "延後複習", "Postpone Reviews", "Verschieben", "Reporter", "Отложить", "復習を延期", "복습 미루기", "Posponer repasos", "تأجيل المراجعات")
    _add(T, "fsrs_btn_advance", "提前复习", "提前複習", "Advance Reviews", "Vorziehen", "Avancer", "Приблизить", "復習を前倒し", "복습 앞당기기", "Adelantar repasos", "تقديم المراجعات")
    _add(T, "fsrs_btn_flatten", "展平未来负载", "展平未來負載", "Flatten Future Load", "Last glätten", "Lisser la charge", "Выровнять нагрузку", "今後の負荷を平滑化", "향후 복습량 평탄화", "Suavizar carga futura", "توزيع الحمل المستقبلي")
    _add(T, "fsrs_btn_disperse", "分散关联卡片", "分散關聯卡片", "Disperse Siblings", "Geschwister verteilen", "Disperser les cartes liées", "Разнести связанные", "関連カードを分散", "연관 카드 분산", "Dispersar tarjetas hermanas", "تفريق البطاقات المرتبطة")
    _add(T, "fsrs_btn_easy_days", "应用轻松日", "套用輕鬆日", "Apply Easy Days", "Leichte Tage anwenden", "Appliquer jours légers", "Применить лёгкие дни", "ゆとり日を適用", "여유일 적용", "Aplicar días ligeros", "تطبيق الأيام الخفيفة")
    _add(T, "fsrs_btn_fix_hard", "修复「困难」误用记录", "修復「困難」誤用記錄", 'Remedy "Hard" Misuse', '„Schwer“-Fehlnutzung beheben', 'Corriger abus de « Difficile »', 'Исправить «Трудно»', "「難しい」誤用を修復", "'어려움' 오용 기록 복구", 'Corregir abuso de «Difícil»', 'إصلاح إساءة «صعب»')
    _add(T, "fsrs_btn_undo_hard", "撤销「困难」误用修复", "撤銷「困難」誤用修復", 'Undo "Hard" Remedy', '„Schwer“-Korrektur rückgängig', 'Annuler correction « Difficile »', 'Отменить испр. «Трудно»', "「難しい」修復を取消", "'어려움' 복구 취소", 'Deshacer corr. «Difícil»', 'التراجع عن إصلاح «صعب»')
    _add(T, "fsrs_btn_del_red", "删除冗余重排记录", "刪除冗餘重排記錄", "Remove Redundant Reschedules", "Redundante Einträge löschen", "Supprimer entrées redondantes", "Удалить лишние записи", "重複スケジュール履歴を削除", "중복 재조정 기록 삭제", "Eliminar registros redundantes", "حذف سجلات الجدولة المكررة")
    _add(T, "fsrs_btn_clear_custom", "清除自定义调度数据", "清除自訂排程資料", "Clear Custom Data", "Benutzerdaten löschen", "Effacer données perso", "Очистить custom-данные", "カスタムデータを消去", "사용자 지정 데이터 삭제", "Borrar datos personalizados", "مسح البيانات المخصصة")
    _add(T, "fsrs_chk_sync", "同步后自动重排卡片", "同步後自動重排卡片", "Auto-reschedule cards reviewed on other devices after sync", "Nach Sync automatisch neu planen", "Replanifier auto après synchro", "Автоперепланирование после синхр.", "同期後に他端末の復習分を自動再調整", "동기화 후 카드 자동 재조정", "Reprogramar auto tras sincronizar", "إعادة جدولة تلقائية بعد المزامنة")
    _add(T, "fsrs_chk_disperse", "复习时自动分散关联卡片", "複習時自動分散關聯卡片", "Auto-disperse siblings when reviewed", "Geschwister beim Lernen automatisch verteilen", "Disperser auto les cartes liées", "Авторазнос связанных карточек", "復習時に関連カードを自動分散", "복습 시 연관 카드 자동 분산", "Dispersar tarjetas hermanas auto", "تفريق تلقائي عند المراجعة")
    _add(T, "fsrs_chk_true_ret", "统计中显示真实保留率", "統計中顯示真實保留率", "Show True Retention in Stats", "Echte Behaltensquote in Statistik zeigen", "Afficher la rétention réelle", "Показывать реальное удержание", "統計に真の定着率を表示", "통계에 실제 기억 유지율 표시", "Mostrar retención real en estadísticas", "إظهار الاحتفاظ الحقيقي في الإحصائيات")
    _add(T, "fsrs_chk_dsr", "复习时显示记忆状态 (DSR)", "複習時顯示記憶狀態 (DSR)", "Display Memory State (DSR) during review", "Speicherzustand (DSR) beim Lernen zeigen", "Afficher l'état mémoire (DSR)", "Показывать состояние памяти (DSR)", "復習時に記憶状態 (DSR) を表示", "복습 시 기억 상태(DSR) 표시", "Mostrar estado de memoria (DSR)", "إظهار حالة الذاكرة (DSR)")
    _add(T, "fsrs_missing", "未检测到 FSRS 功能：{name}", "未偵測到 FSRS 功能：{name}", "FSRS action not found: {name}", "FSRS-Funktion fehlt: {name}", "Fonction FSRS introuvable : {name}", "Функция FSRS не найдена: {name}", "FSRS 機能が見つかりません：{name}", "FSRS 기능을 찾을 수 없음: {name}", "Función FSRS no encontrada: {name}", "وظيفة FSRS غير متوفرة: {name}")
    _add(T, "fsrs_op_fail", "操作失败：{err}", "操作失敗：{err}", "Action failed: {err}", "Aktion fehlgeschlagen: {err}", "Échec de l'opération : {err}", "Ошибка операции: {err}", "操作に失敗しました：{err}", "작업 실패: {err}", "Error en la operación: {err}", "فشلت العملية: {err}")
    _add(T, "fsrs_addon_missing", "未检测到 FSRS 助手插件", "未偵測到 FSRS 助手外掛", "FSRS Helper add-on not detected", "FSRS-Helfer nicht gefunden", "Module FSRS Helper introuvable", "Модуль FSRS Helper не найден", "FSRS Helper アドオンが見つかりません", "FSRS 도우미 애드온을 찾을 수 없습니다", "Complemento FSRS Helper no detectado", "لم يتم العثور على إضافة FSRS Helper")

    # ---- Deck Study Plan Dialog ----
    _add(T, "plan_cur_deck", "当前词库", "目前詞庫", "Current Deck", "Aktueller Stapel", "Paquet actuel", "Текущая колода", "現在のデッキ", "현재 단어장", "Mazo actual", "المجموعة الحالية")
    _add(T, "plan_title", "学习计划 · {name}", "學習計畫 · {name}", "Study Plan · {name}", "Lernplan · {name}", "Plan d'étude · {name}", "План обучения · {name}", "学習プラン · {name}", "학습 계획 · {name}", "Plan de estudio · {name}", "خطة الدراسة · {name}")
    _add(T, "plan_preset_sec", "学习方案（预设）", "學習方案（預設）", "Preset", "Vorlage (Preset)", "Préréglage", "Пресет настроек", "学習プリセット", "학습 프리셋", "Preajuste", "الإعداد المسبق")
    _add(T, "plan_preset_fmt", "方案 {id}", "方案 {id}", "Preset {id}", "Vorlage {id}", "Préréglage {id}", "Пресет {id}", "プリセット {id}", "프리셋 {id}", "Preajuste {id}", "قالب {id}")
    _add(T, "plan_preset_default", "系统默认", "系統預設", "Default", "Standard", "Par défaut", "По умолчанию", "デフォルト", "기본값", "Predeterminado", "افتراضي")
    _add(T, "plan_pace_sec", "每日节奏", "每日節奏", "Daily Pace", "Tagesrhythmus", "Rythme quotidien", "Ежедневный темп", "1日のペース", "일일 학습 리듬", "Ritmo diario", "الوتيرة اليومية")
    _add(T, "plan_new_limit", "每日新词上限", "每日新詞上限", "New cards / day", "Neue / Tag", "Nouvelles / jour", "Новых / день", "1日の新規上限", "일일 새 단어", "Nuevas / día", "الجديدة / يوم")
    _add(T, "plan_rev_limit", "每日复习上限", "每日複習上限", "Max reviews / day", "Max. Wdh. / Tag", "Max révisions / jour", "Макс. повторов / день", "1日の復習上限", "일일 복습 한도", "Máx. repasos / día", "أقصى مراجعات / يوم")
    _add(T, "plan_new_sfx", " 词/天", " 詞/天", " /day", " /Tag", " /jour", " /день", " 語/日", " 개/일", " /día", " /يوم")
    _add(T, "plan_rev_sfx", " 次/天", " 次/天", " /day", " /Tag", " /jour", " /день", " 回/日", " 회/일", " /día", " /يوم")
    _add(T, "plan_rev_hint", "建议 100~200，保证待复习不堆积", "建議 100~200，確保待複習不堆積", "Recommended 100–200 to prevent review backlog", "Empfohlen 100–200, damit kein Rückstau entsteht", "Recommandé : 100–200 pour éviter l'accumulation", "Рекомендуется 100–200, чтобы не копить долги", "100〜200 推奨（復習の溜まり込みを防止）", "복습이 밀리지 않도록 100~200 권장", "Recomendado 100–200 para evitar retrasos", "يوصى بـ 100–200 لمنع تراكم المراجعات")
    _add(T, "plan_ret_lbl", "记忆保留率", "記憶保留率", "Desired Retention", "Ziel-Behaltensquote", "Rétention visée", "Целевое удержание", "目標定着率", "목표 기억 유지율", "Retención deseada", "معدل الاحتفاظ المطلوب")
    _add(T, "plan_lang_lbl", "词库语种", "詞庫語種", "Deck Language", "Stapelsprache", "Langue du paquet", "Язык колоды", "デッキ言語", "덱 언어", "Idioma del mazo", "لغة المجموعة")
    _add(T, "plan_lang_auto", "自动识别（当前：{name}）", "自動識別（目前：{name}）", "Auto-detect ({name})", "Automatisch ({name})", "Auto ({name})", "Авто ({name})", "自動判別（現在：{name}）", "자동 감지 (현재: {name})", "Automático ({name})", "تلقائي ({name})")
    _add(T, "plan_ret_85", "85% · 轻松省力（复习量少）", "85% · 輕鬆省力（複習量少）", "85% · Light (fewer reviews)", "85% · Leicht (weniger Wdh.)", "85 % · Léger (moins de rép.)", "85% · Лёгкий (меньше повторов)", "85% · 軽め（復習少なめ）", "85% · 가볍게 (복습량 적음)", "85% · Ligero (menos repasos)", "85% · خفيف (مراجعات أقل)")
    _add(T, "plan_ret_90", "90% · 平衡推荐（记忆与负担最佳）", "90% · 平衡推薦（記憶與負擔最佳）", "90% · Balanced (Recommended)", "90% · Ausgewogen (Empfohlen)", "90 % · Équilibré (Recommandé)", "90% · Баланс (Рекомендуется)", "90% · バランス推奨（最適）", "90% · 균형 추천 (최적)", "90% · Equilibrado (Rec.)", "90% · متوازن (موصى به)")
    _add(T, "plan_ret_93", "93% · 考前冲刺（更扎实，复习略多）", "93% · 考前衝刺（更紮實，複習略多）", "93% · Exam Sprint (higher workload)", "93% · Prüfungs-Sprint (intensiver)", "93 % · Sprint examen (plus soutenu)", "93% · Интенсив (чаще повторы)", "93% · 試験直前（定着重視）", "93% · 시험 대비 (복습량 증가)", "93% · Sprint examen (más intenso)", "93% · مكثف للامتحان")
    _add(T, "plan_ret_custom", "{p}% · 当前方案自定义", "{p}% · 目前方案自訂", "{p}% · Custom preset value", "{p}% · Benutzerdefiniert", "{p} % · Personnalisé", "{p}% · Своё значение", "{p}% · カスタム設定", "{p}% · 사용자 지정", "{p}% · Personalizado", "{p}% · قيمة مخصصة")
    _add(T, "plan_easy_sec", "每周轻松日（勾选后当天复习量自动减半，不堆债）", "每週輕鬆日（勾選後當天複習量自動減半，不堆債）", "Weekly Easy Days (halves review load on checked days)", "Leichte Wochentage (halbiert Wiederholungen)", "Jours légers (réduit de moitié les révisions)", "Лёгкие дни недели (вдвое меньше повторов)", "ゆとり日（選択した曜日の復習量を半減）", "주간 여유일 (선택한 요일 복습량 절반 감소)", "Días ligeros (reduce repasos a la mitad)", "أيام خفيفة أسبوعيًا (تخفض المراجعات للنصف)")
    _add(T, "plan_share_only", "当前仅本词库使用此学习方案", "目前僅本詞庫使用此學習方案", "Only this deck uses this preset", "Nur dieser Stapel nutzt diese Vorlage", "Utilisé uniquement par ce paquet", "Пресет используется только этой колодой", "このプリセットはこのデッキ専用です", "이 단어장만 이 프리셋을 사용 중입니다", "Solo este mazo usa este preajuste", "هذه المجموعة فقط تستخدم هذا القالب")
    _add(T, "plan_share_multi", "此方案当前被 {n} 个词库共用（{names}），修改会同步生效", "此方案目前被 {n} 個詞庫共用（{names}），修改會同步生效", "Shared by {n} decks ({names}); changes apply to all", "Geteilt von {n} Stapeln ({names}); gilt für alle", "Partagé par {n} paquets ({names}) ; s'applique à tous", "Общий для {n} колод ({names}); применится ко всем", "{n} デッキで共有中（{names}）。変更は一括反映されます", "{n}개 단어장 공유 중 ({names}) — 변경 시 일괄 적용", "Compartido por {n} mazos ({names}); se aplica a todos", "مشترك بين {n} مجموعات ({names})؛ التغيير يطبق على الجميع")
    _add(T, "plan_share_default", "修改将同步更新此方案下的每日配额", "修改將同步更新此方案下的每日配額", "Saving updates daily quotas for this preset", "Speichern aktualisiert diese Vorlage", "Enregistrer met à jour ce préréglage", "Сохранение обновит этот пресет", "保存するとこのプリセットの設定が更新されます", "저장 시 이 프리셋의 일일 한도가 업데이트됩니다", "Al guardar se actualizará este preajuste", "الحفظ يحدّث الحصص اليومية لهذا القالب")
    _add(T, "plan_native_btn", "原生完整设置", "原生完整設定", "Native Deck Options", "Native Stapeloptionen", "Options natives", "Нативные опции", "詳細設定 (Anki)", "기본 전체 옵션", "Opciones nativas", "خيارات Anki الكاملة")
    _add(T, "plan_saved_toast", "已保存学习计划（每日 {n} 新词 · 复习上限 {r}）", "已儲存學習計畫（每日 {n} 新詞 · 複習上限 {r}）", "Study plan saved ({n} new/day · {r} max reviews)", "Lernplan gespeichert ({n} neu/Tag · {r} max. Wdh.)", "Plan enregistré ({n} nouv./j · {r} max rép.)", "План сохранён ({n} новых/д · макс. {r})", "学習プランを保存（新規 {n} / 復習上限 {r}）", "학습 계획 저장됨 (새 단어 {n} · 복습 한도 {r})", "Plan guardado ({n} nuevas/d · máx. {r})", "تم حفظ الخطة ({n} جديدة · أقصى مراجعة {r})")

    # ---- Mistake Book / Today Stats / Sync / Backup / Menus / Toasts ----
    _add(T, "err_title", "拼写错词本", "拼寫錯詞本", "Mistake Book", "Fehlerbuch", "Carnet d'erreurs", "Книга ошибок", "苦手単語帳", "오답노트", "Cuaderno de errores", "دفتر الأخطاء")
    _add(T, "err_cnt_badge", "{n} 张卡片", "{n} 張卡片", "{n} cards", "{n} Karten", "{n} cartes", "{n} карт.", "{n} 枚", "{n}장", "{n} tarjetas", "{n} بطاقة")
    _add(T, "err_desc", "当前共有 {n} 张拼写易错卡片（标签：{tag}）。\n建议点击「立即回炉特训」，在自由练习中一次拼对后将自动移出错词本。", "目前共有 {n} 張拼寫易錯卡片（標籤：{tag}）。\n建議點擊「立即回炉特訓」，在自由練習中一次拼對後將自動移出錯詞本。", "{n} cards in your Mistake Book (tag: {tag}).\nStart a drill below — nailing a word on the 1st try removes it automatically.", "{n} Karten im Fehlerbuch (Tag: {tag}).\nÜben Sie jetzt – beim ersten Treffer wird ein Wort automatisch entfernt.", "{n} cartes dans votre carnet d'erreurs (tag : {tag}).\nLancez la session — une réussite du 1er coup les retire automatiquement.", "{n} карточек в книге ошибок (метка: {tag}).\nЗапустите тренировку — ввод с 1-й попытки автоматически снимет метку.", "苦手単語が {n} 枚あります（タグ：{tag}）。\n下のボタンで特訓開始。一発正解すると自動で解除されます。", "오답노트에 {n}장의 카드가 있습니다 (태그: {tag}).\n특훈을 시작해 첫 시도에 맞추면 자동으로 목록에서 제거됩니다.", "Tienes {n} tarjetas en Errores (etiqueta: {tag}).\nInicia la práctica — acertar al 1.er intento las elimina automáticamente.", "لديك {n} بطاقة في دفتر الأخطاء (الوسم: {tag}).\nابدأ التدريب — الإجابة من أول محاولة تزيلها تلقائيًا.")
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
    _add(T, "sync_ok_toast", "已登录同步账号：{u}，需要时点击「同步数据」即可", "已登入同步帳號：{u}，需要時點擊「同步資料」即可", "Signed in as {u}. Click Sync anytime.", "Angemeldet als {u}. Synchronisieren Sie bei Bedarf.", "Connecté en tant que {u}. Cliquez sur Synchro au besoin.", "Вход выполнен: {u}. Нажмите «Синхр.» при необходимости.", "{u} でログインしました。必要時に「同期」を押してください。", "{u} 계정으로 로그인됨. 필요 시 동기화를 누르세요.", "Sesión iniciada como {u}. Pulsa Sincronizar cuando quieras.", "تم الدخول باسم {u}. اضغط مزامنة عند الحاجة.")
    _add(T, "sync_fail_cred", "账号或密码错误，或网络无法连接 AnkiWeb", "帳號或密碼錯誤，或網路無法連線 AnkiWeb", "Invalid credentials or unable to reach AnkiWeb", "Ungültige Daten oder keine Verbindung zu AnkiWeb", "Identifiants invalides ou AnkiWeb inaccessible", "Неверный логин/пароль или нет связи с AnkiWeb", "認証エラー、または AnkiWeb に接続できません", "계정/비밀번호 오류 또는 AnkiWeb 연결 불가", "Credenciales incorrectas o sin conexión a AnkiWeb", "بيانات غير صحيحة أو تعذر الاتصال بـ AnkiWeb")
    _add(T, "sync_fail_prefix", "登录失败：{msg}", "登入失敗：{msg}", "Sign-in failed: {msg}", "Anmeldung fehlgeschlagen: {msg}", "Échec de connexion : {msg}", "Ошибка входа: {msg}", "ログイン失敗：{msg}", "로그인 실패: {msg}", "Error al iniciar sesión: {msg}", "فشل تسجيل الدخول: {msg}")
    _add(T, "sync_logout_toast", "已退出 Anki 同步账号（本地词库与进度完好保留）", "已登出 Anki 同步帳號（本機詞庫與進度完好保留）", "Signed out (local decks & progress remain intact)", "Abgemeldet (lokale Daten bleiben erhalten)", "Déconnecté (vos données locales restent intactes)", "Выход выполнен (локальные данные сохранены)", "ログアウトしました（ローカルデータは安全に保持）", "로그아웃됨 (로컬 데이터는 안전하게 유지됩니다)", "Sesión cerrada (tus datos locales permanecen intactos)", "تم تسجيل الخروج (بياناتك المحلية محفوظة)")

    _add(T, "set_auto_detect", "自动识别（{name}）", "自動識別（{name}）", "Auto-detect ({name})", "Automatisch ({name})", "Auto ({name})", "Авто ({name})", "自動検出（{name}）", "자동 인식 ({name})", "Automático ({name})", "تلقائي ({name})")
    _add(T, "set_auto_detect_none", "自动识别（未检测到）", "自動識別（未偵測到）", "Auto-detect (None)", "Automatisch (Keine)", "Auto (Aucun)", "Авто (Не найдено)", "自動検出（なし）", "자동 인식 (없음)", "Automático (Ninguno)", "تلقائي (لا يوجد)")
    _add(T, "set_date_err", "考试日期格式应为 YYYY-MM-DD，例如 2027-06-12（也可留空）", "考試日期格式應為 YYYY-MM-DD，例如 2027-06-12（也可留空）", "Target date must be YYYY-MM-DD (e.g., 2027-06-12) or empty", "Datum muss JJJJ-MM-TT sein (z. B. 2027-06-12) oder leer", "Format attendu : AAAA-MM-JJ (ex. 2027-06-12) ou vide", "Формат даты: ГГГГ-ММ-ДД (напр. 2027-06-12) или пусто", "日付形式は YYYY-MM-DD（例：2027-06-12）または空欄", "날짜 형식은 YYYY-MM-DD (예: 2027-06-12) 또는 공란이어야 합니다", "La fecha debe ser AAAA-MM-DD (ej. 2027-06-12) o vacía", "يجب أن يكون التاريخ بصيغة YYYY-MM-DD أو فارغًا")
    _add(T, "bak_done_toast", "已完成一次本地集合备份", "已完成一次本機集合備份", "Local collection backup created", "Lokale Sicherung erstellt", "Sauvegarde locale créée", "Локальная резервная копия создана", "ローカルバックアップを作成しました", "로컬 컬렉션 백업이 완료되었습니다", "Copia de seguridad local creada", "تم إنشاء نسخة احتياطية محلية")
    _add(T, "bak_import", "导入词库 (.apkg)", "匯入詞庫 (.apkg)", "Import Deck (.apkg)", "Stapel importieren (.apkg)", "Importer (.apkg)", "Импорт (.apkg)", "単語帳インポート (.apkg)", "단어장 가져오기 (.apkg)", "Importar mazo (.apkg)", "استيراد (.apkg)")
    _add(T, "bak_export", "导出词库 / 备份 (.apkg / .colpkg)", "匯出詞庫 / 備份 (.apkg / .colpkg)", "Export Deck / Backup (.apkg / .colpkg)", "Export / Sicherung (.apkg / .colpkg)", "Exporter / Sauvegarder (.apkg / .colpkg)", "Экспорт / Бэкап (.apkg / .colpkg)", "エクスポート / バックアップ", "내보내기 / 백업 (.apkg / .colpkg)", "Exportar / Copia (.apkg / .colpkg)", "تصدير / نسخ احتياطي")
    _add(T, "bak_now", "立即创建本地备份", "立即建立本機備份", "Create Local Backup Now", "Lokale Sicherung jetzt erstellen", "Créer une sauvegarde locale", "Создать локальный бэкап", "今すぐローカルバックアップ", "지금 로컬 백업 생성", "Crear copia local ahora", "إنشاء نسخة محلية الآن")
    _add(T, "bak_open_dir", "打开学习数据目录", "開啟學習資料目錄", "Open Data Folder", "Datenordner öffnen", "Ouvrir le dossier de données", "Открыть папку данных", "データフォルダを開く", "학습 데이터 폴더 열기", "Abrir carpeta de datos", "فتح مجلد البيانات")

    _add(T, "ahead_badge_fmt", "⏩ 提前复习 · {w}%低权重", "⏩ 提前複習 · {w}%低權重", "⏩ Ahead · {w}% weight", "⏩ Vorgezogen · {w}% Gew.", "⏩ Anticipée · poids {w} %", "⏩ Заранее · вес {w}%", "⏩ 前倒し · 重み {w}%", "⏩ 선행 복습 · 가중치 {w}%", "⏩ Anticipado · peso {w}%", "⏩ مراجعة مبكرة · وزن {w}%")
    _add(T, "toast_mode_switched", "已切换为「{name}」", "已切換為「{name}」", "Switched to {name}", "Gewechselt zu {name}", "Mode : {name}", "Режим: {name}", "「{name}」に切替ました", "'{name}' 모드로 전환됨", "Modo cambiado a {name}", "تم التبديل إلى {name}")
    _add(T, "toast_temp_cleared", "已将卡片安全归还并收起临时练习", "已將卡片安全歸還並收合臨時練習", "Temporary practice closed & cards returned safely", "Temporäre Übung beendet & Karten zurückgelegt", "Session temporaire fermée et cartes remises", "Временная практика закрыта, карточки возвращены", "臨時練習を終了しカードを元に戻しました", "임시 연습을 종료하고 카드를 안전하게 복귀했습니다", "Práctica temporal cerrada; tarjetas devueltas", "تم إغلاق التدريب المؤقت وإرجاع البطاقات")
    _add(T, "toast_no_temp", "当前没有需要收起的临时练习", "目前沒有需要收合的臨時練習", "No active temporary practice to close", "Keine aktive temporäre Übung vorhanden", "Aucune session temporaire active", "Нет активной временной практики", "終了する臨時練習はありません", "정리할 임시 연습이 없습니다", "No hay ninguna práctica temporal activa", "لا يوجد تدريب مؤقت نشط")
    _add(T, "toast_ahead_saved", "提前复习已计入进度（{w}%权重 · 下次间隔 {ivl} 天）", "提前複習已計入進度（{w}%權重 · 下次間隔 {ivl} 天）", "Ahead review saved ({w}% weight · next in {ivl}d)", "Vorgezogen gespeichert ({w}% Gew. · nächstes in {ivl}T)", "Révision anticipée enregistrée ({w} % · +{ivl}j)", "Сохранено ({w}% вес · след. через {ivl} дн.)", "前倒し復習を記録（重み {w}% · 次回 {ivl} 日後）", "선행 복습 반영됨 ({w}% 가중치 · 다음 {ivl}일 후)", "Repaso anticipado guardado ({w}% · +{ivl} d.)", "حُفظت المراجعة المبكرة (وزن {w}% · التالي بعد {ivl}ي)")
    _add(T, "toast_main_done", "今日主线已完成，可选组自由加练", "今日主線已完成，可選組自由加練", "Today's main queue is done — try Groups for extra practice", "Heutiges Pensum erledigt – nutze Gruppen zum Weiterüben", "File principale terminée — essayez les Groupes", "Основной план выполнен — можно практиковаться по группам", "今日のメインは完了です。グループ練習もどうぞ", "오늘 핵심 학습 완료! 그룹 학습을 이용해 보세요", "Cola principal lista — practica por Grupos", "انتهت قائمة اليوم — جرّب المجموعات")
    _add(T, "toast_no_phrase", "未找到口语短语词库，可在设置→目标与词库指定", "未找到口語短語詞庫，可在設定→目標與詞庫指定", "No phrases deck found — bind one in Settings → Goals & Decks", "Kein Phrasen-Stapel gefunden – in Einstellungen zuordnen", "Aucun paquet d'expressions — définissez-le dans Paramètres", "Колода фраз не найдена — укажите её в настройках", "フレーズ集が見つかりません（設定→目標とデッキで指定）", "회화 단어장이 없습니다 (설정→목표 및 덱에서 지정)", "No se halló mazo de frases — asígnalo en Ajustes", "لا توجد مجموعة عبارات — عيّنها في الإعدادات")
    _add(T, "toast_no_ahead_30", "未来 30 天暂无已学到期卡片", "未來 30 天暫無已學到期卡片", "No studied cards due within the next 30 days", "Keine gelernten Karten in den nächsten 30 Tagen fällig", "Aucune carte étudiée prévue sous 30 jours", "Нет изученных карточек со сроком в ближайшие 30 дней", "今後30日間に予定された復習カードはありません", "향후 30일 내 복습 예정 카드가 없습니다", "No hay tarjetas previstas en los próximos 30 días", "لا توجد بطاقات مستحقة خلال 30 يومًا")
    _add(T, "toast_no_today_words", "今天还没有学过的词，先学几个再来盲听检验", "今天還沒有學過的詞，先學幾個再來盲聽檢驗", "No words studied today yet — study a few first", "Heute noch keine Wörter gelernt – erst einige lernen", "Aucun mot étudié aujourd'hui pour le moment", "Сегодня ещё нет изученных слов", "今日学んだ単語がまだありません", "오늘 학습한 단어가 아직 없습니다", "Aún no has estudiado palabras hoy", "لم تدرس كلمات اليوم بعد")
    _add(T, "toast_all_done", "今日学习任务已全部完成", "今日學習任務已全部完成", "All study tasks for today are complete!", "Alle Aufgaben für heute erledigt!", "Toutes les tâches du jour sont terminées !", "Все задачи на сегодня выполнены!", "今日の学習タスクは全て完了しました", "오늘의 모든 학습이 완료되었습니다", "¡Todas las tareas de hoy están completas!", "اكتملت جميع مهام اليوم!")
    _add(T, "toast_no_unfinished", "暂无未完成的练习", "暫無未完成的練習", "No unfinished session to resume", "Keine offene Übung vorhanden", "Aucune session en cours", "Нет незавершённой практики", "未完了の練習はありません", "미완료된 연습이 없습니다", "No hay sesiones pendientes", "لا توجد جلسة غير مكتملة")
    _add(T, "toast_group_empty", "该组暂无可练习卡片", "該組暫無可練習卡片", "No cards available in this group", "Keine Karten in dieser Gruppe", "Aucune carte dans ce groupe", "В этой группе нет карточек", "このグループに練習可能なカードがありません", "이 그룹에 연습할 카드가 없습니다", "No hay tarjetas en este grupo", "لا توجد بطاقات في هذه المجموعة")
    _add(T, "toast_no_ahead_hint", "未来 30 天暂无已学到期卡片，可点「选组」自由练", "未來 30 天暫無已學到期卡片，可點「選組」自由練", "No cards due in 30 days — use Groups to practice freely", "Keine Karten in 30 Tagen fällig – nutze Gruppen", "Aucune carte sous 30 jours — essayez les Groupes", "Нет карточек на 30 дней — попробуйте «Группы»", "30日以内に復習予定なし。「グループ」から練習できます", "30일 내 복습 카드 없음 — 그룹 학습을 이용해 보세요", "Sin repasos en 30 días — prueba Grupos", "لا بطاقات خلال 30 يومًا — استخدم المجموعات")
    _add(T, "toast_no_today_hint", "今天还没有学过的词，先点「随机20词」或「选组」吧", "今天還沒有學過的詞，先點「隨機20詞」或「選組」吧", "No words studied today — try Random 20 or Groups", "Heute noch nichts gelernt – probiere Zufällige 20 oder Gruppen", "Aucun mot étudié aujourd'hui — essayez 20 aléatoires ou Groupes", "Сегодня нет изученных слов — выберите «Случайные 20» или «Группы»", "今日学んだ単語がありません。「ランダム20語」や「グループ」をどうぞ", "오늘 학습 기록 없음 — 무작위 20단어나 그룹을 선택해 보세요", "Sin palabras hoy — prueba 20 al azar o Grupos", "لم تدرس اليوم بعد — جرّب 20 عشوائية أو المجموعات")
    _add(T, "toast_no_cards", "暂无可用卡片", "暫無可用卡片", "No cards available", "Keine Karten verfügbar", "Aucune carte disponible", "Нет доступных карточек", "利用可能なカードがありません", "사용 가능한 카드가 없습니다", "No hay tarjetas disponibles", "لا توجد بطاقات متاحة")
    _add(T, "toast_deck_no_cards", "当前牌组暂无可用卡片", "目前牌組暫無可用卡片", "No cards available in this deck", "Keine Karten in diesem Stapel", "Aucune carte dans ce paquet", "В этой колоде нет карточек", "このデッキにカードがありません", "현재 단어장에 카드가 없습니다", "No hay tarjetas en este mazo", "لا توجد بطاقات في هذه المجموعة")
    _add(T, "toast_session_saved", "本轮练习已保存，已回到首页", "本輪練習已儲存，已回到首頁", "Session saved — back to Home", "Sitzung gespeichert – zurück zur Startseite", "Session enregistrée — retour à l'accueil", "Сессия сохранена — возврат на главную", "練習を保存しホームへ戻りました", "연습이 저장되어 홈으로 돌아왔습니다", "Sesión guardada — vuelta al inicio", "تم حفظ الجلسة والعودة للرئيسية")
    _add(T, "toast_no_core", "未找到主攻核心词库，可在设置→目标与词库指定", "未找到主攻核心詞庫，可在設定→目標與詞庫指定", "No core deck found — bind one in Settings → Goals & Decks", "Kein Hauptstapel gefunden – in Einstellungen zuordnen", "Aucun paquet principal — définissez-le dans Paramètres", "Основная колода не найдена — укажите в настройках", "メイン単語帳が見つかりません（設定→目標とデッキで指定）", "핵심 단어장이 없습니다 (설정→목표 및 덱에서 지정)", "No se halló mazo principal — asígnalo en Ajustes", "لا توجد مجموعة رئيسية — عيّنها في الإعدادات")
    _add(T, "toast_no_due_days", "未来 {d} 天暂无待复习卡片，试试点「选组」自由练", "未來 {d} 天暫無待複習卡片，試試點「選組」自由練", "No reviews due in {d} days — try Groups", "Keine Karten in {d} Tagen fällig – nutze Gruppen", "Aucune révision sous {d} jours — essayez les Groupes", "Нет повторов на {d} дн. — попробуйте «Группы»", "今後 {d} 日間に復習予定なし。「グループ」をお試しください", "향후 {d}일간 복습 카드 없음 — 그룹 학습을 이용해 보세요", "Sin repasos en {d} días — prueba Grupos", "لا مراجعات خلال {d} يومًا — جرّب المجموعات")
    _add(T, "toast_deck_no_ahead", "该牌组未来 {d} 天暂无已学到期卡片", "該牌組未來 {d} 天暫無已學到期卡片", "No cards due in this deck for the next {d} days", "In diesem Stapel sind {d} Tage keine Karten fällig", "Aucune carte prévue dans ce paquet sous {d} jours", "В этой колоде нет сроков на ближайшие {d} дн.", "このデッキの今後 {d} 日間に復習予定はありません", "이 덱의 향후 {d}일간 복습 예정 카드가 없습니다", "Sin tarjetas previstas en este mazo en {d} días", "لا بطاقات مستحقة بهذه المجموعة خلال {d} يومًا")
    _add(T, "toast_deck_new_done", "该牌组的新词已全部学完，可点击「选组」或「提前复习」巩固", "該牌組的新詞已全部學完，可點擊「選組」或「提前複習」鞏固", "All new words in this deck are done — try Groups or Review Ahead", "Alle neuen Wörter gelernt – nutze Gruppen oder Vorziehen", "Tous les nouveaux mots sont vus — essayez Groupes ou Anticipée", "Все новые слова изучены — используйте «Группы» или «Заранее»", "このデッキの新規単語は全て完了。グループ練習や前倒し復習へどうぞ", "이 덱의 새 단어를 모두 학습했습니다 — 그룹이나 선행 복습을 이용하세요", "Todas las nuevas completadas — usa Grupos o Repaso anticipado", "اكتملت كل الكلمات الجديدة — جرّب المجموعات أو المراجعة المبكرة")

    # ---- Tools Submenu Labels ----
    _add(T, "menu_root", "拼写训练", "拼寫訓練", "Spelling & Desk", "Schreibtraining", "Orthographe & Desk", "Тренажёр", "スペル学習", "철자 학습", "Ortografía y Desk", "تدريب التهجئة")
    _add(T, "menu_toggle_spell", "快速开关拼写训练", "快速開關拼寫訓練", "Toggle Spelling Training", "Schreibtraining umschalten", "Activer/désactiver la saisie", "Вкл/выкл диктант", "スペル入力のオン/オフ", "철자 입력 켜기/끄기", "Activar/desactivar escritura", "تبديل تدريب التهجئة")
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
    _add(T, "onb_import_banner_t", "已有 .apkg 词库？一键导入立即开背", "已有 .apkg 詞庫？一鍵匯入立即開背", "Have an .apkg deck? Import now to start right away", "Schon einen .apkg-Stapel? Direkt importieren & starten", "Vous avez un paquet .apkg ? Importez-le pour démarrer", "Есть колода .apkg? Импортируйте и начните сразу", ".apkg 単語帳をお持ちですか？今すぐ取り込んで学習開始", ".apkg 단어장이 있나요? 바로 가져와서 학습 시작", "¿Tienes un mazo .apkg? Impórtalo y empieza ahora", "هل لديك حزمة .apkg؟ استوردها وابدأ فورًا")
    _add(T, "onb_import_banner_d", "自动识别英 / 德 / 法 / 俄 / 西语种，并激活音节切分与双源发音；也可稍后在首页导入", "自動識別英 / 德 / 法 / 俄 / 西語種，並啟用音節切分與雙源發音；也可稍後在首頁匯入", "Auto-detects EN / DE / FR / RU / ES with syllables & audio — or import later from Home", "Erkennt EN / DE / FR / RU / ES automatisch inkl. Audio – oder später auf der Startseite", "Détecte EN / DE / FR / RU / ES avec syllabes et audio — ou importez plus tard depuis l'accueil", "Автоопределение EN / DE / FR / RU / ES со слогами и озвучкой — или импортируйте позже", "英・独・仏・露・西を自動判定して音節・音声を有効化（後からホームでも取込可能）", "영/독/프/러/스 자동 인식 및 음절·발음 활성화 (나중에 홈에서도 가능)", "Detecta EN / DE / FR / RU / ES con sílabas y audio — o impórtalo luego desde Inicio", "يتعرف تلقائيًا على اللغات الخمس مع المقاطع والنطق — أو استورد لاحقًا من الرئيسية")

    # ---- App Theme: Overview Actions & Finished Overview ----
    _add(T, "ov_act_finish", "完成并返回首页", "完成並返回首頁", "Finish & Return Home", "Beenden & Startseite", "Terminer et accueil", "Завершить на главную", "終了してホームへ", "완료 및 홈으로", "Finalizar e ir al inicio", "إنهاء والعودة للرئيسية")
    _add(T, "ov_act_next_grp", "换一组继续练", "換一組繼續練", "Try Another Group", "Andere Gruppe wählen", "Autre groupe", "Другая группа", "別のグループへ", "다른 그룹 학습", "Probar otro grupo", "مجموعة أخرى")
    _add(T, "ov_act_more", "更多练习方式（按组选词 · 提前复习 · 加学新词）", "更多練習方式（按組選詞 · 提前複習 · 加學新詞）", "More Practice Options (Groups · Ahead · +New)", "Weitere Übungsmodi (Gruppen · Vorziehen · +Neu)", "Plus d'options (Groupes · Anticipée · +Nouveaux)", "Ещё варианты (Группы · Заранее · +Новые)", "その他の練習（グループ・前倒し・新規追加）", "더 많은 학습 (그룹 · 선행 복습 · 새 단어 추가)", "Más opciones (Grupos · Anticipado · +Nuevas)", "خيارات أكثر (مجموعات · مبكر · +جديدة)")
    _add(T, "ov_act_groups", "按组选词", "按組選詞", "Pick Group", "Gruppe wählen", "Choisir groupe", "Выбрать группу", "グループ選択", "그룹 선택", "Elegir grupo", "اختيار مجموعة")
    _add(T, "ov_act_ahead", "提前复习本牌组", "提前複習本牌組", "Review Deck Ahead", "Stapel vorziehen", "Réviser ce paquet", "Повторить заранее", "このデッキを前倒し", "이 덱 선행 복습", "Repasar mazo antes", "مراجعة مبكرة")
    _add(T, "ov_act_plus10", "本牌组 +10 新词", "本牌組 +10 新詞", "+10 New in Deck", "+10 Neu im Stapel", "+10 Nouveaux ici", "+10 Новых здесь", "このデッキ +10 語", "이 덱 +10 새 단어", "+10 nuevas aquí", "+10 جديدة هنا")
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
    _add(T, "fin_rand20_deck", "随机自由练本牌组 20 词", "隨機自由練本牌組 20 詞", "Random 20 from This Deck", "20 Zufällige aus diesem Stapel", "20 aléatoires de ce paquet", "20 случайных из этой колоды", "このデッキからランダム20語", "이 덱에서 무작위 20단어", "20 al azar de este mazo", "20 عشوائية من هذه المجموعة")
    _add(T, "fin_plan", "学习计划", "學習計畫", "Study Plan", "Lernplan", "Plan d'étude", "План обучения", "学習プラン", "학습 계획", "Plan de estudio", "خطة الدراسة")
    _add(T, "fin_custom", "原生自定义学习", "原生自訂學習", "Custom Study", "Benutzerdef. Lernen", "Étude personnalisée", "Своё обучение", "カスタム学習", "사용자 지정 학습", "Estudio personalizado", "دراسة مخصصة")
    _add(T, "home_bar_title", "训练", "訓練", "Mode", "Modus", "Mode", "Режим", "モード", "모드", "Modo", "الوضع")
    _add(T, "home_bar_err_tip", "当前有 {n} 个拼写易错词，点击回炉特训", "目前有 {n} 個拼寫易錯詞，點擊回爐特訓", "{n} words in Mistake Book — click to drill", "{n} Fehler im Fehlerbuch – zum Üben klicken", "{n} erreurs — cliquez pour réviser", "{n} ошибок — нажмите для тренировки", "苦手単語 {n} 語（クリックで特訓）", "오답 {n}단어 — 클릭하여 특훈", "{n} errores — clic para repasar", "{n} أخطاء — انقر للتدريب")
    _add(T, "home_bar_err_idle_tip", "错词回炉特训 / 查看错词本", "錯詞回爐特訓 / 檢視錯詞本", "Mistake drill / Open Mistake Book", "Fehler-Drill / Fehlerbuch", "Réviser / Ouvrir carnet d'erreurs", "Разбор ошибок / Книга ошибок", "苦手単語特訓 / リストを開く", "오답 특훈 / 오답노트 보기", "Repasar / abrir cuaderno de errores", "تدريب / فتح دفتر الأخطاء")
    _add(T, "home_ahead_tip", "提前复习未来 {d} 天内到期卡片（计入正式进度，按 {w}% 低权重折算）", "提前複習未來 {d} 天內到期卡片（計入正式進度，按 {w}% 低權重折算）", "Review cards due in {d} days (counts toward FSRS at {w}% weight)", "Karten der nächsten {d} Tage vorziehen ({w}% FSRS-Gewicht)", "Réviser les cartes sous {d}j (poids FSRS {w} %)", "Повторить карточки на {d} дн. вперёд (вес FSRS {w}%)", "今後 {d} 日以内のカードを前倒し（FSRS 重み {w}%）", "향후 {d}일 내 카드 선행 복습 (FSRS 가중치 {w}%)", "Adelantar tarjetas de {d} días (peso FSRS {w}%)", "مراجعة بطاقات {d} أيام قادمة (وزن {w}%)")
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
    _add(T, "fp_w30", "30%（极温和 · 几乎不拉长间隔）", "30%（極溫和 · 幾乎不拉長間隔）", "30% (Very gentle · Minimal interval boost)", "30% (Sehr sanft · Kaum Intervallzuwachs)", "30 % (Très doux · Hausse minimale)", "30% (Очень мягко · Мин. рост интервала)", "30%（極めて穏やか・間隔ほぼ据置）", "30% (매우 완만 · 간격 변화 최소)", "30% (Muy suave · Aumento mínimo)", "30% (لطيف جدًا · زيادة طفيفة)")
    _add(T, "fp_w50", "50%（推荐 · 稳步巩固不透支）", "50%（推薦 · 穩步鞏固不透支）", "50% (Recommended · Balanced consolidation)", "50% (Empfohlen · Ausgewogene Festigung)", "50 % (Recommandé · Consolidation équilibrée)", "50% (Рекомендуется · Баланс)", "50%（推奨・バランスよく定着）", "50% (추천 · 안정적인 복습 반영)", "50% (Recomendado · Consolidación equilibrada)", "50% (موصى به · ترسيخ متوازن)")
    _add(T, "fp_w70", "70%（偏正常 · 略低于常规权重）", "70%（偏正常 · 略低於常規權重）", "70% (Near normal · Slightly reduced)", "70% (Fast normal · Leicht reduziert)", "70 % (Presque normal · Légèrement réduit)", "70% (Близко к обычному)", "70%（ほぼ通常・やや控えめ）", "70% (보통에 가까움 · 약간 낮음)", "70% (Casi normal · Ligeramente menor)", "70% (شبه عادي · مخفض قليلاً)")
    _add(T, "fp_w100", "100%（原生 FSRS · 正常全权重）", "100%（原生 FSRS · 正常全權重）", "100% (Native FSRS · Full weight)", "100% (Natives FSRS · Volles Gewicht)", "100 % (FSRS natif · Poids complet)", "100% (Полный вес FSRS)", "100%（標準 FSRS・通常重み）", "100% (기본 FSRS · 전체 가중치)", "100% (FSRS nativo · Peso completo)", "100% (FSRS الأصلي · وزن كامل)")
    _add(T, "fp_deck_lbl", "选择词库：", "選擇詞庫：", "Deck:", "Stapel:", "Paquet :", "Колода:", "デッキ：", "단어장:", "Mazo:", "المجموعة:")
    _add(T, "fp_deck_cnt", "{name} ({n}张)", "{name} ({n}張)", "{name} ({n})", "{name} ({n})", "{name} ({n})", "{name} ({n})", "{name} ({n}枚)", "{name} ({n}장)", "{name} ({n})", "{name} ({n})")
    _add(T, "fp_mode_lbl", "练习模式：", "練習模式：", "Mode:", "Modus:", "Mode :", "Режим:", "モード：", "학습 모드:", "Modo:", "الوضع:")
    _add(T, "fp_tab_groups", "📚 按组自选（20词/组）", "📚 按組自選（20詞/組）", "📚 20-Word Groups", "📚 20er-Gruppen", "📚 Groupes (20 mots)", "📚 Группы (по 20)", "📚 グループ選択 (20語)", "📚 그룹별 선택 (20단어)", "📚 Grupos (20 pal.)", "📚 مجموعات (20 كلمة)")
    _add(T, "fp_tab_random", "🎲 随机自由练", "🎲 隨機自由練", "🎲 Random Practice", "🎲 Zufälliges Üben", "🎲 Pratique aléatoire", "🎲 Случайная практика", "🎲 ランダム練習", "🎲 무작위 자유 학습", "🎲 Práctica al azar", "🎲 تدريب عشوائي")
    _add(T, "fp_tab_ahead", "⏩ 提前复习（低权重）", "⏩ 提前複習（低權重）", "⏩ Review Ahead", "⏩ Vorgezogen üben", "⏩ Révision anticipée", "⏩ Повтор заранее", "⏩ 前倒し復習", "⏩ 선행 복습 (가중치)", "⏩ Repaso anticipado", "⏩ مراجعة مبكرة")
    _add(T, "fp_grp_hint", "双击任意一组，或选中后点击下方按钮开始练习（每组 20 词，默认不改 FSRS 排期）：", "雙擊任意一組，或選中後點擊下方按鈕開始練習（每組 20 詞，預設不改 FSRS 排期）：", "Double-click any group or select and press Start (20 words/group; FSRS unchanged by default):", "Gruppe doppelklicken oder auswählen und starten (20 Wörter, FSRS standardmäßig unverändert):", "Double-cliquez sur un groupe ou cliquez sur Démarrer (20 mots, FSRS inchangé par défaut) :", "Дважды кликните группу или нажмите кнопку ниже (по 20 слов, без изменения FSRS):", "グループをダブルクリックまたは選択して開始（各20語・既定では FSRS 排期不変）：", "그룹을 더블 클릭하거나 선택 후 시작하세요 (20단어/그룹, 기본 FSRS 미변경):", "Haz doble clic en un grupo o pulsa Iniciar (20 palabras; FSRS sin cambios por defecto):", "انقر مرتين على مجموعة أو اختر واضغط بدء (20 كلمة، لا يغيّر FSRS افتراضيًا):")
    _add(T, "fp_chk_resched_grp", "计入正式 FSRS 排期（不勾选 = 纯自由练习/测试，不影响原有复习计划）", "計入正式 FSRS 排期（不勾選 = 純自由練習/測試，不影響原有複習計畫）", "Update FSRS schedule (unchecked = pure practice without affecting schedule)", "FSRS-Plan aktualisieren (ohne Haken = reines Üben)", "Mettre à jour FSRS (décoché = pratique libre sans impact)", "Обновлять расписание FSRS (без галочки — чистая практика)", "FSRS スケジュールに反映する（オフ = 予定に影響しない自由練習）", "정식 FSRS 일정에 반영 (해제 시 기존 일정에 영향 없음)", "Actualizar calendario FSRS (sin marcar = práctica libre)", "تحديث جدول FSRS (دون تحديد = تدريب حر فقط)")
    _add(T, "fp_btn_start_grp", "▶ 开始练选中这一组", "▶ 開始練選中這一組", "▶ Start Selected Group", "▶ Gewählte Gruppe starten", "▶ Lancer ce groupe", "▶ Начать группу", "▶ 選択グループを開始", "▶ 선택한 그룹 시작", "▶ Iniciar grupo", "▶ بدء المجموعة المحددة")
    _add(T, "fp_sc_all", "该词库全部单词", "該詞庫全部單詞", "All words in deck", "Alle Wörter im Stapel", "Tous les mots du paquet", "Все слова колоды", "このデッキの全単語", "해당 단어장 전체", "Todas las palabras", "كل كلمات المجموعة")
    _add(T, "fp_sc_today", "今天刚学过的词 (rated:1)", "今天剛學過的詞 (rated:1)", "Studied today (rated:1)", "Heute gelernt (rated:1)", "Étudiés aujourd'hui (rated:1)", "Изученные сегодня (rated:1)", "今日学んだ単語 (rated:1)", "오늘 학습한 단어 (rated:1)", "Estudiadas hoy (rated:1)", "مدروسة اليوم (rated:1)")
    _add(T, "fp_sc_studied", "所有已学过的词 (-is:new)", "所有已學過的詞 (-is:new)", "All studied words (-is:new)", "Alle gelernten Wörter (-is:new)", "Tous les mots étudiés (-is:new)", "Все изученные (-is:new)", "学習済み全て (-is:new)", "학습 완료 전체 (-is:new)", "Todas las estudiadas (-is:new)", "كل المدروسة (-is:new)")
    _add(T, "fp_sc_new", "还没学过的新词 (is:new)", "還沒學過的新詞 (is:new)", "Unseen new words (is:new)", "Ungelernte neue Wörter (is:new)", "Nouveaux mots (is:new)", "Новые слова (is:new)", "未学習の新規単語 (is:new)", "미학습 새 단어 (is:new)", "Palabras nuevas (is:new)", "كلمات جديدة (is:new)")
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
    _add(T, "fp_btn_cleanup", "🧹 收起临时练习牌组", "🧹 收合臨時練習牌組", "🧹 Close Temporary Practice", "🧹 Temporäre Übung schließen", "🧹 Fermer session temporaire", "🧹 Закрыть временную практику", "🧹 臨時練習を閉じる", "🧹 임시 연습 덱 정리", "🧹 Cerrar práctica temporal", "🧹 إغلاق التدريب المؤقت")
    _add(T, "fp_grp_item", "第 {idx:02d} 组 ({s}~{e})   [已学 {st}/{tot}]   {prev}", "第 {idx:02d} 組 ({s}~{e})   [已學 {st}/{tot}]   {prev}", "Group {idx:02d} ({s}–{e})   [{st}/{tot} studied]   {prev}", "Gruppe {idx:02d} ({s}–{e})   [{st}/{tot} gelernt]   {prev}", "Groupe {idx:02d} ({s}–{e})   [{st}/{tot} étudiés]   {prev}", "Группа {idx:02d} ({s}–{e})   [{st}/{tot} изуч.]   {prev}", "第 {idx:02d} 群 ({s}〜{e})   [学習済 {st}/{tot}]   {prev}", "{idx:02d}그룹 ({s}~{e})   [학습 {st}/{tot}]   {prev}", "Grupo {idx:02d} ({s}–{e})   [{st}/{tot} est.]   {prev}", "مجموعة {idx:02d} ({s}–{e})   [{st}/{tot}]   {prev}")
    _add(T, "fp_err_pick_grp", "请先选择一组单词", "請先選擇一組單詞", "Please select a group first", "Bitte zuerst eine Gruppe wählen", "Veuillez choisir un groupe", "Сначала выберите группу", "先にグループを選択してください", "먼저 그룹을 선택하세요", "Selecciona un grupo primero", "يرجى اختيار مجموعة أولاً")
    _add(T, "fp_err_empty_filter", "当前筛选条件下没有符合的卡片，换个范围试试", "目前篩選條件下沒有符合的卡片，換個範圍試試", "No cards match this filter — try a different scope", "Keine passenden Karten – anderen Bereich wählen", "Aucune carte pour ce filtre — essayez une autre portée", "Нет подходящих карточек — смените диапазон", "条件に合うカードがありません。範囲を変更してください", "조건에 맞는 카드가 없습니다. 다른 범위를 시도해 보세요", "Ninguna tarjeta coincide — prueba otro alcance", "لا توجد بطاقات مطابقة — جرّب نطاقًا آخر")
    _add(T, "fp_err_no_ahead", "未来 {d} 天暂无已学到期卡片，试试扩大天数或按组选练", "未來 {d} 天暫無已學到期卡片，試試擴大天數或按組選練", "No studied cards due in {d} days — try a wider window or Groups", "Keine Karten in {d} Tagen fällig – Zeitraum erweitern", "Aucune carte sous {d} jours — élargissez la période", "Нет карточек на {d} дн. — увеличьте период", "今後 {d} 日間に予定カードなし。日数を広げてください", "향후 {d}일간 복습 카드 없음 — 기간을 늘려보세요", "Sin tarjetas en {d} días — amplía el rango o usa Grupos", "لا بطاقات خلال {d} يومًا — وسّع النطاق أو اختر مجموعة")

    # ---- Quick Add Dialog ----
    _add(T, "qa_intro", "选择语种并输入单词后点「🔍 自动查词」，自动补全释义与原声发音（支持英/西/法/德/俄）：", "選擇語種並輸入單詞後點「🔍 自動查詞」，自動補全釋義與原聲發音（支援英/西/法/德/俄）：", "Pick a language, type a word, and click Auto Lookup to fetch definitions & audio (EN/ES/FR/DE/RU):", "Sprache wählen, Wort eingeben & Nachschlagen für Definition und Audio (EN/ES/FR/DE/RU):", "Choisissez la langue, saisissez un mot puis cliquez sur Rechercher (EN/ES/FR/DE/RU) :", "Выберите язык, введите слово и нажмите «Автопоиск» для значения и озвучки:", "言語を選び単語を入力後「🔍 自動検索」で意味と音声を自動補完（英/西/仏/独/露対応）：", "언어를 선택하고 단어를 입력한 뒤 '자동 검색'을 누르면 뜻과 발음을 채워줍니다:", "Elige idioma, escribe la palabra y pulsa Buscar para completar significado y audio:", "اختر اللغة واكتب الكلمة ثم اضغط بحث تلقائي لجلب المعنى والنطق:")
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
    _add(T, "qa_err_no_col", "当前未打开牌组集合。", "目前未開啟牌組集合。", "No collection is currently open.", "Keine Sammlung geöffnet.", "Aucune collection ouverte.", "Коллекция не открыта.", "コレクションが開かれていません。", "열린 컬렉션이 없습니다.", "No hay colección abierta.", "لا توجد مجموعة مفتوحة.")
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
    _add(T, "st_grade_s", "稳固掌握", "穩固掌握", "Mastered", "Gemeistert", "Maîtrisé", "Отлично", "完全定着", "완벽 숙달", "Dominado", "متقن تمامًا")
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
    _add(T, "st_empty_entry_kind", "当前范围内没有符合所选类型（单词/词组/短句）的卡片", "目前範圍內沒有符合所選類型（單詞/片語/短句）的卡片", "No cards match the selected content type in this scope", "Keine Karten für den gewählten Inhaltstyp gefunden", "Aucune carte ne correspond au type sélectionné", "Нет карточек выбранного типа в этом диапазоне", "選択した種類（単語/熟語/短文）に該当するカードがありません", "선택한 유형(단어/숙어/문장)에 해당하는 카드가 없습니다", "No hay tarjetas del tipo seleccionado en este rango", "لا توجد بطاقات تطابق النوع المحدد في هذا النطاق")
    _add(T, "st_lbl_style", "题型", "題型", "Format", "Format", "Format", "Формат", "出題形式", "유형", "Formato", "النوع")
    _add(T, "st_lbl_deck", "词库", "詞庫", "Deck", "Stapel", "Paquet", "Колода", "デッキ", "단어장", "Mazo", "المجموعة")
    _add(T, "st_opt_studied", "已学词抽测（当前 {n} 词）", "已學詞抽測（目前 {n} 詞）", "Studied Words ({n} available)", "Gelernte Wörter ({n} verfügbar)", "Mots étudiés ({n} dispo)", "Изученные слова ({n} шт.)", "学習済みテスト（現在 {n} 語）", "학습 단어 추출 (현재 {n}어)", "Palabras estudiadas ({n} disp.)", "الكلمات المدروسة ({n})")
    _add(T, "st_opt_mistakes", "错词本验收（当前 {n} 词）", "錯詞本驗收（目前 {n} 詞）", "Mistake Checkup ({n} available)", "Fehlerbuch ({n} verfügbar)", "Erreurs ({n} dispo)", "Книга ошибок ({n} шт.)", "苦手単語テスト（現在 {n} 語）", "오답노트 검증 (현재 {n}어)", "Control de errores ({n} disp.)", "دفتر الأخطاء ({n})")
    _add(T, "st_opt_overall", "词库整体抽测（随机摸底）", "詞庫整體抽測（隨機摸底）", "Full Deck Spot-Check (Random)", "Gesamter Stapel (Zufällig)", "Tout le paquet (Aléatoire)", "Вся колода (Случайно)", "デッキ全体テスト（ランダム）", "단어장 전체 (무작위)", "Mazo completo (Al azar)", "المجموعة كاملة (عشوائي)")
    _add(T, "st_opt_vocab", "词汇量筛查（0~9000 分层估测）", "詞彙量篩查（0~9000 分層估測）", "Vocab Size Check (0–9,000 tiered)", "Wortschatz-Test (0–9000 Stufen)", "Test vocabulaire (0–9000 niveaux)", "Оценка словаря (0–9000)", "語彙数診断（0〜9000 階層推定）", "어휘량 진단 (0~9000 계층 추정)", "Nivel de vocabulario (0–9000)", "قياس المفردات (0–9000)")
    _add(T, "st_all_decks_sum", "全部词库汇总", "全部詞庫彙總", "All Decks Combined", "Alle Stapel gesamt", "Tous les paquets", "Все колоды вместе", "全デッキ合算", "전체 단어장 통합", "Todos los mazos", "كل المجموعات معًا")
    _add(T, "st_all_lang_sum", "{goal}词库汇总", "{goal}詞庫彙總", "All {goal} Decks", "Alle {goal}-Stapel", "Tous paquets ({goal})", "Все колоды ({goal})", "{goal}デッキ合算", "{goal} 단어장 통합", "Todos los mazos ({goal})", "كل مجموعات {goal}")
    _add(T, "st_hist_title", "历史自测成绩档案", "歷史自測成績檔案", "Past Quiz & Exam History", "Bisherige Ergebnisse", "Historique des tests", "История тестов", "テスト履歴アーカイブ", "지난 테스트 성적 기록", "Historial de resultados", "سجل النتائج السابقة")
    _add(T, "st_btn_later", "暂不测试", "暫不測試", "Not Now", "Später", "Plus tard", "Позже", "あとで", "나중에", "Ahora no", "ليس الآن")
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
    _add(T, "st_rep_perfect_d", "本次抽取的词汇全部掌握到位，没有需要补强的词。", "本次抽取的詞彙全部掌握到位，沒有需要補強的詞。", "Every single tested word was answered accurately!", "Alle geprüften Wörter wurden sicher beherrscht.", "Tous les mots testés ont été parfaitement maîtrisés.", "Все проверенные слова освоены без единой ошибки.", "出題された全単語を完璧に習得できています。", "출제된 모든 단어를 완벽하게 맞혔습니다.", "Dominaste todas las palabras evaluadas sin errores.", "أتقنت جميع الكلمات المختبرة دون أي خطأ.")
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
    _add(T, "st_chk_grad", "移出已掌握词 ({n})", "移出已掌握詞 ({n})", "Remove mastered from Mistakes ({n})", "Gemeisterte entfernen ({n})", "Retirer les acquis ({n})", "Убрать освоенные ({n})", "習得済みを解除 ({n})", "마스터 단어 해제 ({n})", "Quitar dominadas ({n})", "إزالة المتقنة ({n})")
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
    _add(T, "st_toast_grad", "已从错词本移出 {n} 个已掌握词", "已從錯詞本移出 {n} 個已掌握詞", "Removed {n} mastered words from Mistakes", "{n} gemeisterte Wörter entfernt", "{n} mots acquis retirés des erreurs", "Убрано из ошибок: {n}", "習得済みの {n} 語を苦手リストから解除しました", "마스터한 {n}단어를 오답노트에서 제거했습니다", "{n} palabras dominadas quitadas de errores", "أُزيلت {n} كلمات متقنة من الأخطاء")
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
    _add(T, "wa_js_typo", "🔁 拼写有误，请对照正确词形重拼一次", "🔁 拼寫有誤，請對照正確詞形重拼一次", "🔁 Typo — retype once to lock it in", "🔁 Tippfehler – einmal richtig nachschreiben", "🔁 Erreur — retapez une fois pour mémoriser", "🔁 Ошибка — введите слово ещё раз правильно", "🔁 ミスあり・正しい綴りをもう一度入力", "🔁 오타 — 올바른 철자를 한 번 더 입력하세요", "🔁 Error — vuelve a escribirla para fijarla", "🔁 خطأ إملائي — أعد الكتابة للتثبيت")
    _add(T, "wa_js_syl", "音节：", "音節：", "Syllables: ", "Silben: ", "Syllabes : ", "Слоги: ", "音節：", "음절: ", "Sílabas: ", "المقاطع: ")
    _add(T, "wa_js_ime_warn", "⌨️ 检测到中文输入法，按 Shift 切回英文拼写更流畅", "⌨️ 偵測到中文輸入法，按 Shift 切回英文拼寫更流暢", "⌨️ IME composition active — press Shift to switch to direct typing", "⌨️ IME aktiv – Shift drücken für direkte Eingabe", "⌨️ Saisie IME active — appuyez sur Maj pour taper directement", "⌨️ Активен ввод IME — переключите раскладку для набора", "⌨️ IME入力が有効です。半角英数に切り替えると入力しやすくなります", "⌨️ IME 조합 입력 중 — 영문 입력으로 전환하세요", "⌨️ IME activo — cambia a entrada directa para escribir mejor", "⌨️ محرر IME نشط — بدّل إلى لوحة المفاتيح المباشرة")
    _add(T, "wa_js_corr_retry", "🔁 纠错巩固：刚才有拼错或提示，趁热完整重拼一遍！（空框按 Enter 可直接翻面）", "🔁 糾錯鞏固：剛才有拼錯或提示，趁熱完整重拼一遍！（空框按 Enter 可直接翻面）", "🔁 Retype once cleanly to lock it in! (Press Enter on empty input to flip)", "🔁 Einmal sauber wiederholen zum Festigen! (Leeres Feld + Enter zeigt Antwort)", "🔁 Retapez le mot sans erreur pour le mémoriser ! (Entrée à vide pour retourner)", "🔁 Введите слово ещё раз без ошибок для закрепления! (Enter на пустом — ответ)", "🔁 復習のためもう一度ミスなしで入力しましょう（空欄 Enter で裏面へ）", "🔁 기억 정착을 위해 한 번 더 정확히 입력하세요! (빈칸 Enter로 뒤집기)", "🔁 ¡Escríbela otra vez sin fallos para fijarla! (Enter vacío para voltear)", "🔁 أعد كتابة الكلمة كاملة دون أخطاء للتثبيت! (اضغط Enter فارغًا للقلب)")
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
    _add(T, "tts_offline_msg", "当前离线，请点击旁边的系统离线朗读按钮播放", "目前離線，請點擊旁邊的系統離線朗讀按鈕播放", "Currently offline — use the local pronunciation button instead", "Derzeit offline – bitte lokale Aussprache verwenden", "Hors ligne — utilisez la prononciation locale", "Нет сети — используйте локальную озвучку", "オフラインのためローカル発音をご利用ください", "오프라인 상태입니다. 로컬 발음 버튼을 이용해 주세요", "Sin conexión — usa la pronunciación local", "غير متصل — استخدم النطق المحلي")


TRANSLATIONS: dict[str, dict[str, str]] = _build_translations()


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
            "本软件是一款面向 Windows 桌面端的外语单词与短语学习软件（当前版本 <code>v1.0.0</code>），重构了 Anki 原版交互逻辑与界面设计，"
            "并在优化全局算法的同时增加了一些新的功能，以实现更精准的科学记忆调度和更现代化的使用体验。"
        ),
        "p3_pre": "本软件完全开源免费，如有学习需求可前往：",
        "p3_post": "，以便调用代码、查看往期版本，或者提交 Issue。",
        "h_feat": "产品特性",
        "feats": [
            ("现代化界面与交互重构", "优化了 Anki 官方版本界面布局与操作逻辑，提供多种学习模式、浏览界面与错题本等实用功能，以提升学习体验。"),
            ("原生支持五种语言学习", "目前本软件原生支持英语（en）、德语（de）、法语（fr）、俄语（ru）与西班牙语（es）的学习与导入。"),
            ("记忆调度优化", "结合 FSRS 算法与全局增强三维算法调优，提升画像分析精准度，以提供更好的学习效果。"),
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
        "p2": "本軟體是一款面向 Windows 桌面端的外語單詞與短語學習軟體（目前版本 <code>v1.0.0</code>），重構了 Anki 原版互動邏輯與介面設計，並在最佳化全域演算法的同時增加了一些新功能，以實現更精準的科學記憶排程與更現代化的使用體驗。",
        "p3_pre": "本軟體完全開源免費，如有學習與開發需求可前往：",
        "p3_post": "，以便調用程式碼、查看往期版本或提交 Issue。",
        "h_feat": "產品特性",
        "feats": [
            ("現代化介面與互動重構", "最佳化了 Anki 官方版本介面佈局與操作邏輯，提供多種學習模式、瀏覽介面與錯題本等實用功能，以提升學習體驗。"),
            ("原生支援五種語言學習", "目前本軟體原生支援英語（en）、德語（de）、法語（fr）、俄語（ru）與西班牙語（es）的學習與匯入。"),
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
        "p2": "Designed as a modern Windows desktop application for foreign-language vocabulary and phrase mastery (current version <code>v1.0.0</code>), it reimagines Anki's interaction flow and visual design while enhancing global scheduling and multi-dimensional proficiency tracking.",
        "p3_pre": "This software is completely free and open source. Visit ",
        "p3_post": " to browse source code, check releases, or submit Issues.",
        "h_feat": "Key Features",
        "feats": [
            ("Modern Interface & Interaction Overhaul", "Streamlined layouts and workflow with multiple study modes, enhanced card browser, and mistake-book consolidation."),
            ("5 Native Study Languages", "Out-of-the-box support for English (en), German (de), French (fr), Russian (ru), and Spanish (es) decks and pronunciation."),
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
        "p2": "Diese Windows-Desktop-App zum Erlernen fremdsprachiger Vokabeln und Redewendungen (Version <code>v1.0.0</code>) überarbeitet die Benutzeroberfläche sowie Interaktionslogik von Anki und ergänzt wissenschaftliche Lernsteuerung.",
        "p3_pre": "Vollständig kostenlos und Open Source unter ",
        "p3_post": " für Quellcode, frühere Versionen und Issue-Meldungen.",
        "h_feat": "Produktmerkmale",
        "feats": [
            ("Modernisiertes UI & Interaktion", "Optimiertes Layout mit fünf Lernmodi, erweitertem Kartenbrowser und Fehlerbuch."),
            ("Native Unterstützung für 5 Lernsprachen", "Englisch (en), Deutsch (de), Französisch (fr), Russisch (ru) und Spanisch (es)."),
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
        "p2": "Conçu pour Windows (version <code>v1.0.0</code>), ce logiciel repense l'ergonomie d'Anki pour l'apprentissage des langues étrangères avec une planification mémorielle affinée.",
        "p3_pre": "Entièrement gratuit et open source sur ",
        "p3_post": " pour le code, les versions et les signalements.",
        "h_feat": "Fonctionnalités",
        "feats": [
            ("Interface modernisée", "Nouvelle ergonomie avec cinq modes d'étude, navigateur enrichi et carnet d'erreurs."),
            ("5 langues natives", "Anglais (en), allemand (de), français (fr), russe (ru) et espagnol (es)."),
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
        "p2": "Настольное приложение для Windows (версия <code>v1.0.0</code>) для глубокого изучения иностранной лексики и фраз с обновлённым интерфейсом и улучшенными алгоритмами планирования.",
        "p3_pre": "Полностью бесплатно и с открытым исходным кодом: ",
        "p3_post": " — код, прошлые релизы и отправка Issue.",
        "h_feat": "Особенности продукта",
        "feats": [
            ("Современный интерфейс и логика", "Улучшенная компоновка, 5 режимов обучения, обновлённый браузер слов и книга ошибок."),
            ("Нативная поддержка 5 языков", "Английский (en), немецкий (de), французский (fr), русский (ru) и испанский (es)."),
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
        "p2": "Windows デスクトップ向けの外国語単語・フレーズ学習ソフト（現在 <code>v1.0.0</code>）として、UI と操作導線を刷新し、精密な忘却曲線スケジューリングと学習体験を提供します。",
        "p3_pre": "完全無料・オープンソースで公開中です：",
        "p3_post": "（ソースコード参照・旧版確認・Issue 投稿）。",
        "h_feat": "主な特長",
        "feats": [
            ("モダンな UI と操作性", "複数の学習モード、単語ブラウザ、苦手単語帳などを統合し学習効率を向上。"),
            ("5言語ネイティブ学習対応", "英語（en）・ドイツ語（de）・フランス語（fr）・ロシア語（ru）・スペイン語（es）を標準サポート。"),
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
        "p2": "Windows 데스크톱용 외국어 단어 및 문장 학습 프로그램(현재 <code>v1.0.0</code>)으로, 기존 Anki의 인터페이스와 학습 흐름을 재설계하여 정밀한 기억 스케줄링과 쾌적한 학습 환경을 제공합니다.",
        "p3_pre": "완전 무료 오픈소스입니다. 저장소 주소: ",
        "p3_post": " 에서 소스 코드, 이전 버전, Issue 등록을 이용할 수 있습니다.",
        "h_feat": "제품 특징",
        "feats": [
            ("현대적 UI/UX 재구성", "다양한 학습 모드, 단어 브라우저, 오답노트 등 실용적인 학습 동선을 제공합니다."),
            ("5개 국어 네이티브 지원", "영어(en), 독일어(de), 프랑스어(fr), 러시아어(ru), 스페인어(es) 학습 및 가져오기 지원."),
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
        "p2": "Aplicación de escritorio para Windows (versión <code>v1.0.0</code>) diseñada para aprender vocabulario y frases en idiomas extranjeros, con interfaz renovada y programación científica de la memoria.",
        "p3_pre": "Totalmente gratuito y de código abierto en ",
        "p3_post": " para consultar el código, versiones anteriores o enviar incidencias.",
        "h_feat": "Características",
        "feats": [
            ("Interfaz moderna y flujo optimizado", "Diseño depurado con cinco modos de estudio, navegador mejorado y cuaderno de errores."),
            ("Soporte nativo para 5 idiomas", "Inglés (en), alemán (de), francés (fr), ruso (ru) y español (es)."),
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
        "p2": "تطبيق سطح مكتب لنظام Windows مخصص لتعلّم مفردات اللغات الأجنبية والعبارات (الإصدار الحالي <code>v1.0.0</code>)، يعيد تصميم واجهة Anki وتجربة التفاعل مع تحسين جدولة الذاكرة العلمية.",
        "p3_pre": "البرنامج مجاني ومفتوح المصدر بالكامل. تفضل بزيارة ",
        "p3_post": " للاطلاع على الشيفرة البرمجية أو الإصدارات السابقة أو إرسال البلاغات.",
        "h_feat": "مزايا البرنامج",
        "feats": [
            ("واجهة حديثة وتجربة مُحسّنة", "تخطيط منظم مع أوضاع تعلم متعددة ومتصفح بطاقات محسن ودفتر للأخطاء."),
            ("دعم أصلي لـ 5 لغات", "الإنجليزية (en)، الألمانية (de)، الفرنسية (fr)، الروسية (ru)، والإسبانية (es)."),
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


def get_terms_html(lang: str | None = None, night: bool = False) -> str:
    """Return clean Light/Dark theme-aware HTML for the Usage Notice & Guidelines viewer."""
    eff = normalize_lang(lang) if lang is not None else _active_lang
    c = _TERMS_COPY.get(eff) or _TERMS_COPY["zh_CN"]
    url = html.escape(GITHUB_REPO_URL)
    dir_attr = ' dir="rtl"' if eff == "ar_SA" else ' dir="ltr"'
    fg = "#eceef1" if night else "#0f172a"
    muted = "#b8bcc6" if night else "#334155"
    accent = "#f0a33b" if night else "#2563eb"
    border = "#3a3d44" if night else "#e2e8f0"
    code_bg = "#2e3035" if night else "#eef2f7"

    feat_li = "".join(f"<li><b>{html.escape(k)}</b>: {html.escape(v)}</li>" for k, v in c["feats"])
    use_li = "".join(f"<li>{u.format(url=url)}</li>" for u in c["uses"])
    feed_li = "".join(f"<li><b>{html.escape(k)}</b>: {html.escape(v)}</li>" for k, v in c["feeds"])
    lic_li = "".join(f"<li>{item}</li>" for item in c["lics"])
    repo_link = f'<a href="{url}">{url}</a>'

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
        f'<p>{c["p2"]}</p>'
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
        "1. 五种学习模式：音节拼写 / 纯盲拼 / 看词跟打 / 纯盲听 / 极速听读自由切换，兼顾新词强化与日常速刷。\n"
        "2. 五语种原生支持：自动识别英语、西班牙语、法语、德语、俄语导入牌组，提供原生音节切分、特殊字符按键、重音容错与国内直连有道/Google 双源发音缓存。\n"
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
        "1. 五種學習模式：音節拼寫 / 純盲拼 / 看詞跟打 / 純盲聽 / 極速聽讀自由切換。\n"
        "2. 五語種原生支援：自動識別英語、西語、法語、德語、俄語詞庫，提供音節切分與雙源發音。\n"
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
        "1. 5 Modes: Syllable Spelling / Blind Dictation / Visual Copy / Blind Listening / Quick Flash.\n"
        "2. 5 Native Languages: Auto-detects EN, ES, FR, DE, RU with syllables, special keys & dual TTS cache.\n"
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
        "1. 5 Lernmodi: Silben / Blind-Diktat / Sicht-Schreiben / Hören / Schnell-Modus.\n"
        "2. 5 Sprachen nativ: EN, ES, FR, DE, RU mit Silbentrennung & TTS-Cache.\n"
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
        "1. 5 modes : Syllabes / Dictée aveugle / Copie / Écoute pure / Lecture rapide.\n"
        "2. 5 langues natives : EN, ES, FR, DE, RU avec syllabes et audio TTS.\n"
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
        "1. 5 режимов: Слоги / Слепой диктант / Списывание / Аудирование / Быстрый режим.\n"
        "2. 5 языков из коробки: EN, ES, FR, DE, RU со слогами и озвучкой.\n"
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
        "1. 5つの学習モード：音節スペル / ブラインド / 模写 / 聴解 / 高速復習。\n"
        "2. 5言語ネイティブ対応：英・西・仏・独・露の音節分割と音声キャッシュ。\n"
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
        "1. 5가지 학습 모드: 음절 철자 / 블라인드 / 따라치기 / 순수 듣기 / 고속 학습.\n"
        "2. 5개 외국어 기본 지원: 영·스·프·독·러 음절 분리 및 발음 지원.\n"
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
        "1. 5 modos: Sílabas / Dictado a ciegas / Copia / Escucha pura / Lectura rápida.\n"
        "2. 5 idiomas nativos: EN, ES, FR, DE, RU con sílabas y caché de audio TTS.\n"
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
        "1. 5 أوضاع دراسة: المقاطع / الإملاء الأعمى / النسخ / الاستماع / القراءة السريعة.\n"
        "2. 5 لغات أصلية: الإنجليزية، الإسبانية، الفرنسية، الألمانية، والروسية.\n"
        "3. FSRS + ملف مهارات ثلاثي الأبعاد للقراءة والكتابة والاستماع.\n"
        "4. اختبارات وامتحانات ومجموعات من 20 كلمة ودفتر أخطاء ذكي.\n"
        "5. تحديث آمن عبر الإنترنت أو من ملف .zip محلي مع حفظ كامل بياناتك."
    ),
}


def get_software_intro_text(lang: str | None = None) -> str:
    """Return localized software summary & advantages text for the Update dialog."""
    eff = normalize_lang(lang) if lang is not None else _active_lang
    return _INTRO_TEXTS.get(eff) or _INTRO_TEXTS["zh_CN"]
