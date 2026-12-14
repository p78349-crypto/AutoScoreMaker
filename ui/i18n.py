"""15-language i18n dictionary for AutoScoreMaker."""
from __future__ import annotations

SUPPORTED_LANGUAGES: list[tuple[str, str]] = [
    ("ko", "한국어"), ("en", "English"), ("ja", "日本語"),
    ("zh-CN", "简体中文"), ("zh-TW", "繁體中文"), ("es", "Español"),
    ("fr", "Français"), ("de", "Deutsch"), ("ru", "Русский"),
    ("ar", "العربية"), ("hi", "हिन्दी"), ("pt", "Português"),
    ("id", "Bahasa Indonesia"), ("vi", "Tiếng Việt"), ("it", "Italiano"),
]

PACKS: dict[str, dict[str, str]] = {
    "ko": {
        "title": "AutoScoreMaker v0.2 — 악기별 채보 · 동시 연주 스튜디오",
        "nav_dash": "대시보드", "nav_score": "채보 · 편집", "nav_ensemble": "악기별 동시연주", "nav_export": "내보내기 · 가사",
        "theme_btn": "테마", "btn_fs": "전체화면 (F11)",
        "btn_open": "음원 열기", "btn_proj": "프로젝트 열기", "btn_quant": "양자화 1/16",
        "btn_lyrics": "가사 추출", "btn_mix": "멀티트랙", "btn_midi": "MIDI 저장",
        "btn_xml": "MusicXML", "btn_ds": "데이터셋", "btn_view": "악보 보기", "btn_save": "프로젝트 저장",
        "status_init": "음원을 열어주세요 (F11: 전체 화면)",
        "tab_list": "노트 목록", "tab_roll": "피아노롤", "tab_staff": "오선보", "tab_ensemble": "악기별 동시연주",
        "ens_play": "▶ 동시 연주", "ens_stop": "■ 정지", "ens_load": "멀티트랙 폴더 열기", "ens_empty": "음원을 분석하거나 멀티트랙 폴더를 열면 악기별 악보가 표시됩니다.",
    },
    "en": {
        "title": "AutoScoreMaker v0.2 — Multi-Instrument Score & Ensemble Studio",
        "nav_dash": "Dashboard", "nav_score": "Score & Edit", "nav_ensemble": "Ensemble", "nav_export": "Export & Lyrics",
        "theme_btn": "Theme", "btn_fs": "Full Screen (F11)",
        "btn_open": "Open Audio", "btn_proj": "Open Project", "btn_quant": "Quantize 1/16",
        "btn_lyrics": "Lyrics (AI)", "btn_mix": "Multitrack", "btn_midi": "Save MIDI",
        "btn_xml": "MusicXML", "btn_ds": "Dataset", "btn_view": "View Score", "btn_save": "Save Project",
        "status_init": "Open an audio file to begin (F11: Full Screen)",
        "tab_list": "Note List", "tab_roll": "Piano Roll", "tab_staff": "Staff", "tab_ensemble": "Multi-Instrument",
        "ens_play": "▶ Play Mix", "ens_stop": "■ Stop", "ens_load": "Open Multitrack Folder", "ens_empty": "Analyze audio or open a multitrack folder to view instrument tracks.",
    },
    "ja": {"title": "AutoScoreMaker v0.2", "nav_dash": "ダッシュボード", "nav_score": "採譜・編集", "nav_ensemble": "合奏再生", "nav_export": "出力・歌詞", "theme_btn": "テーマ", "btn_open": "音声を開く", "ens_play": "▶ 合奏再生", "ens_stop": "■ 停止"},
    "zh-CN": {"title": "AutoScoreMaker v0.2", "nav_dash": "仪表盘", "nav_score": "扒谱与编辑", "nav_ensemble": "多轨合奏", "nav_export": "导出与歌词", "theme_btn": "主题", "btn_open": "打开音频", "ens_play": "▶ 合奏播放", "ens_stop": "■ 停止"},
    "zh-TW": {"title": "AutoScoreMaker v0.2", "nav_dash": "儀表板", "nav_score": "採譜與編輯", "nav_ensemble": "多軌合奏", "nav_export": "匯出與歌詞", "theme_btn": "主題", "btn_open": "開啟音訊", "ens_play": "▶ 合奏播放", "ens_stop": "■ 停止"},
    "es": {"nav_dash": "Panel", "nav_score": "Partitura", "nav_ensemble": "Ensamble", "nav_export": "Exportar", "theme_btn": "Tema", "btn_open": "Abrir Audio", "ens_play": "▶ Reproducir", "ens_stop": "■ Detener"},
    "fr": {"nav_dash": "Tableau", "nav_score": "Partition", "nav_ensemble": "Ensemble", "nav_export": "Exporter", "theme_btn": "Thème", "btn_open": "Ouvrir Audio", "ens_play": "▶ Lecture Mix", "ens_stop": "■ Arrêter"},
    "de": {"nav_dash": "Übersicht", "nav_score": "Partitur", "nav_ensemble": "Ensemble", "nav_export": "Export", "theme_btn": "Thema", "btn_open": "Audio öffnen", "ens_play": "▶ Mix abspielen", "ens_stop": "■ Stopp"},
    "ru": {"nav_dash": "Обзор", "nav_score": "Ноты", "nav_ensemble": "Ансамбль", "nav_export": "Экспорт", "theme_btn": "Тема", "btn_open": "Открыть аудио", "ens_play": "▶ Играть микс", "ens_stop": "■ Стоп"},
    "ar": {"nav_dash": "لوحة التحكم", "nav_score": "النوتة", "nav_ensemble": "العزف الجماعي", "nav_export": "تصدير", "theme_btn": "المظهر", "btn_open": "فتح صوت", "ens_play": "▶ تشغيل", "ens_stop": "■ إيقاف"},
    "hi": {"nav_dash": "डैशबोर्ड", "nav_score": "स्कोर", "nav_ensemble": "सामूहिक", "nav_export": "निर्यात", "theme_btn": "थीम", "btn_open": "ऑडियो खोलें", "ens_play": "▶ चलाएं", "ens_stop": "■ रोकें"},
    "pt": {"nav_dash": "Painel", "nav_score": "Partitura", "nav_ensemble": "Conjunto", "nav_export": "Exportar", "theme_btn": "Tema", "btn_open": "Abrir Áudio", "ens_play": "▶ Tocar Mix", "ens_stop": "■ Parar"},
    "id": {"nav_dash": "Dasbor", "nav_score": "Partitur", "nav_ensemble": "Ansambel", "nav_export": "Ekspor", "theme_btn": "Tema", "btn_open": "Buka Audio", "ens_play": "▶ Putar Mix", "ens_stop": "■ Berhenti"},
    "vi": {"nav_dash": "Tổng quan", "nav_score": "Bản nhạc", "nav_ensemble": "Hòa tấu", "nav_export": "Xuất", "theme_btn": "Giao diện", "btn_open": "Mở âm thanh", "ens_play": "▶ Phát hòa tấu", "ens_stop": "■ Dừng"},
    "it": {"nav_dash": "Dashboard", "nav_score": "Spartito", "nav_ensemble": "Ensemble", "nav_export": "Esporta", "theme_btn": "Tema", "btn_open": "Apri Audio", "ens_play": "▶ Riproduci", "ens_stop": "■ Ferma"},
}

_lang = "ko"


def set_lang(code: str) -> None:
    global _lang
    _lang = code if any(c == code for c, _ in SUPPORTED_LANGUAGES) else "ko"


def get_lang() -> str:
    return _lang


def t(key: str) -> str:
    return PACKS.get(_lang, {}).get(key) or PACKS["en"].get(key) or PACKS["ko"].get(key) or key
