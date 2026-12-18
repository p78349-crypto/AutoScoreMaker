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
        "title": "AutoScoreMaker v0.3 — 악기별 채보 · 합주 스튜디오",
        "nav_dash": "대시보드", "nav_score": "채보 · 편집", "nav_ensemble": "악기별 합주", "nav_export": "내보내기 · 가사",
        "theme_btn": "테마", "btn_fs": "전체화면 (F11)", "btn_help": "도움말",
        "help_title": "AutoScoreMaker 사용 안내",
        "help_body": (
            "1. 음원 채보 · 작곡 및 편집\n"
            "  - [채보 · 편집 > 음원 열기]로 .wav, .mp3, .flac, .ogg 파일을 불러와 자동 채보합니다.\n"
            "  - [새 악보]로 음원 없이 빈 작곡을 시작하고, 피아노롤/오선보 빈 곳 더블클릭으로 음표를 추가합니다.\n"
            "  - 편집 단축키: ←→(1/16 이동) · ↑↓(반음) · Ctrl+D(복제) · Del(삭제) · Ctrl+Z(취소) · 음표 더블클릭(가사 수정)\n"
            "  - 재생 단축키: 피아노롤 F4(멜로디)/F5(원본), 오선보 F6(멜로디)/F7(원본), Space(선택 음표 원본 듣기)\n\n"
            "2. 악기별 합주\n"
            "  - [+ 악기 추가] 또는 [멀티트랙 폴더 열기]로 악기 트랙을 불러옵니다.\n"
            "  - [M](음소거) / [S](솔로), [박자음](메트로놈), 박자표 수동 입력(예: 7/8) 및 BPM·배속 조절을 지원합니다.\n"
            "  - 악기별 합주 화면에서 Space로 MIDI, F8로 원음 재생·정지를 전환합니다.\n"
            "  - [편집]으로 불러온 트랙을 수정하면 합주 화면에도 즉시 반영됩니다.\n\n"
            "3. 가사 추출 · 악보 보기 및 내보내기\n"
            "  - [가사 추출]에서 15개 언어·자동 감지를 선택해 Whisper 가사와 음절/멜리스마를 정렬합니다.\n"
            "  - [악보 보기]에서 세로 PDF · 가로 PDF(기타/베이스 2단 TAB·코드명 포함) · 웹 악보(HTML)를 선택해 열 수 있습니다.\n"
            "  - [내보내기 · 가사]에서 MIDI, MusicXML, 웹 악보(HTML), 데이터셋, 프로젝트를 저장할 수 있습니다.\n\n"
            "4. 화면·언어·테마\n"
            "  - 우측 상단에서 15개 언어와 5종 테마를 전환할 수 있으며 자동 저장됩니다.\n"
            "  - F11 키로 전체 화면을 전환합니다 (Esc로 복귀)."
        ),
        "btn_open": "음원 열기", "btn_new": "새 악보", "btn_proj": "프로젝트 열기", "btn_quant": "양자화 1/16",
        "btn_lyrics": "가사 추출", "btn_ab_review": "파형 검수", "btn_mix": "멀티트랙", "btn_midi": "MIDI 저장",
        "btn_xml": "MusicXML", "btn_ds": "데이터셋", "btn_view": "악보 보기", "btn_save": "프로젝트 저장",
        "status_init": "음원을 열어주세요 (F11: 전체 화면)",
        "tab_list": "노트 목록", "tab_roll": "피아노롤", "tab_staff": "오선보", "tab_ensemble": "악기별 합주",
        "col_start": "시작(s)", "col_dur": "길이(s)", "col_note": "음", "col_conf": "신뢰도", "col_lyric": "가사",
        "ens_play": "▶ 미디 연주", "ens_audio": "▶ 원음 연주", "ens_stop": "■ 정지",
        "ens_metro": "박자음",
        "playback_error": "재생 오류",
        "audio_file_missing": "원음 파일을 찾을 수 없습니다: {path}",
        "ens_add": "+ 악기 추가", "ens_load": "멀티트랙 폴더 열기", "ens_export": "💾 합주 저장",
        "ens_mode_roll": "피아노롤", "ens_mode_staff": "오선보",
        "analysis_progress": "악기 분석 진행",
        "analysis_waiting": "대기",
        "analysis_running": "분석 중",
        "analysis_done": "완료",
        "analysis_failed": "실패",
        "analysis_summary": "악기 분석 완료: 성공 {success}개, 실패 {failed}개",
        "ens_empty": "음원을 분석하거나 멀티트랙 폴더를 열면 악기별 악보가 표시됩니다.",
    },
    "en": {
        "title": "AutoScoreMaker v0.3 — Multi-Instrument Score & Ensemble Studio",
        "nav_dash": "Dashboard", "nav_score": "Score & Edit", "nav_ensemble": "Ensemble", "nav_export": "Export & Lyrics",
        "theme_btn": "Theme", "btn_fs": "Full Screen (F11)", "btn_help": "Help",
        "help_title": "AutoScoreMaker Guide",
        "help_body": (
            "1. Transcription, Composing & Editing\n"
            "  - Click [Open Audio] to transcribe .wav, .mp3, .flac, or .ogg, or [New Score] to compose from scratch.\n"
            "  - Double-click empty space in Piano Roll or Staff to add notes; double-click a note to edit lyrics.\n"
            "  - Edit shortcuts: Left/Right (1/16 beat), Up/Down (semitone), Ctrl+D (duplicate), Del, Ctrl+Z.\n"
            "  - Playback shortcuts: Piano Roll F4 (Melody)/F5 (Original), Staff F6 (Melody)/F7 (Original), Space (selected audio).\n\n"
            "2. Multi-Instrument Ensemble\n"
            "  - Click [+ Add Track] or [Open Multitrack Folder] to load instrument tracks.\n"
            "  - Use [M] (Mute), [S] (Solo), [Click] (metronome), custom time signatures (e.g. 7/8), BPM, and speed controls.\n"
            "  - Press Space for MIDI and F8 for Audio playback/stop; edits from [Edit] sync back immediately.\n\n"
            "3. Lyrics, Score View & Export\n"
            "  - Click [Lyrics (AI)] to choose from 15 languages or Auto-detect for Whisper lyric alignment.\n"
            "  - [View Score] opens Portrait PDF, Landscape PDF (with Guitar/Bass TAB & chords), or Web Score (HTML).\n"
            "  - Export MIDI, MusicXML, HTML Score, Dataset, or Project from [Export & Lyrics].\n\n"
            "4. Language, Themes & Full Screen\n"
            "  - Switch 15 languages and 5 themes from the top-right menus (auto-saved).\n"
            "  - Press F11 for full screen (Esc to exit)."
        ),
        "btn_open": "Open Audio", "btn_new": "New Score", "btn_proj": "Open Project", "btn_quant": "Quantize 1/16",
        "btn_lyrics": "Lyrics (AI)", "btn_ab_review": "Waveform QA", "btn_mix": "Multitrack", "btn_midi": "Save MIDI",
        "btn_xml": "MusicXML", "btn_ds": "Dataset", "btn_view": "View Score", "btn_save": "Save Project",
        "status_init": "Open an audio file to begin (F11: Full Screen)",
        "tab_list": "Note List", "tab_roll": "Piano Roll", "tab_staff": "Staff", "tab_ensemble": "Multi-Instrument",
        "col_start": "Start(s)", "col_dur": "Dur(s)", "col_note": "Note", "col_conf": "Conf.", "col_lyric": "Lyric",
        "ens_play": "▶ MIDI", "ens_audio": "▶ Audio", "ens_stop": "■ Stop",
        "ens_metro": "Click",
        "playback_error": "Playback error",
        "audio_file_missing": "Original audio file not found: {path}",
        "ens_add": "+ Add Track", "ens_load": "Open Multitrack Folder", "ens_export": "💾 Export Mix",
        "ens_mode_roll": "Piano Roll View", "ens_mode_staff": "Staff Score View",
        "analysis_progress": "Track analysis progress",
        "analysis_waiting": "Waiting",
        "analysis_running": "Analyzing",
        "analysis_done": "Complete",
        "analysis_failed": "Failed",
        "analysis_summary": "Track analysis: {success} completed, {failed} failed",
        "ens_empty": "Analyze audio or open a multitrack folder to view instrument tracks.",
    },
    "ja": {
        "title": "AutoScoreMaker v0.3 — 楽器別採譜・合奏スタジオ",
        "nav_dash": "ダッシュボード", "nav_score": "採譜・編集", "nav_ensemble": "楽器別合奏", "nav_export": "出力・歌詞",
        "theme_btn": "テーマ", "btn_fs": "全画面 (F11)",
        "btn_open": "音声を開く", "btn_proj": "プロジェクト", "btn_quant": "クオンタイズ",
        "btn_lyrics": "歌詞抽出", "btn_mix": "マルチトラック", "btn_midi": "MIDI保存",
        "btn_xml": "MusicXML", "btn_ds": "データセット", "btn_view": "楽譜表示", "btn_save": "保存",
        "status_init": "音声ファイルを開いてください (F11: 全画面)",
        "tab_list": "ノート一覧", "tab_roll": "ピアノロール", "tab_staff": "五線譜", "tab_ensemble": "楽器別合奏",
        "col_start": "開始(s)", "col_dur": "長さ(s)", "col_note": "音名", "col_conf": "信頼度", "col_lyric": "歌詞",
        "ens_play": "▶ 合奏再生", "ens_stop": "■ 停止", "ens_load": "マルチトラックを開く",
        "ens_empty": "音声を解析するかマルチトラックフォルダを開いてください。",
    },
    "zh-CN": {
        "title": "AutoScoreMaker v0.3 — 多乐器扒谱与合奏工作室",
        "nav_dash": "仪表盘", "nav_score": "扒谱与编辑", "nav_ensemble": "多轨合奏", "nav_export": "导出与歌词",
        "theme_btn": "主题", "btn_fs": "全屏 (F11)",
        "btn_open": "打开音频", "btn_proj": "打开项目", "btn_quant": "量化 1/16",
        "btn_lyrics": "提取歌词", "btn_mix": "多轨混音", "btn_midi": "保存 MIDI",
        "btn_xml": "MusicXML", "btn_ds": "数据集", "btn_view": "查看乐谱", "btn_save": "保存项目",
        "status_init": "请打开音频文件开始 (F11: 全屏)",
        "tab_list": "音符列表", "tab_roll": "钢琴卷帘", "tab_staff": "五线谱", "tab_ensemble": "多乐器合奏",
        "col_start": "开始(s)", "col_dur": "时长(s)", "col_note": "音符", "col_conf": "置信度", "col_lyric": "歌词",
        "ens_play": "▶ 合奏播放", "ens_stop": "■ 停止", "ens_load": "打开多轨文件夹",
        "ens_empty": "请先分析音频或打开多轨文件夹以查看各乐器乐谱。",
    },
    "zh-TW": {
        "title": "AutoScoreMaker v0.3 — 多樂器採譜與合奏工作室",
        "nav_dash": "儀表板", "nav_score": "採譜與編輯", "nav_ensemble": "多軌合奏", "nav_export": "匯出與歌詞",
        "theme_btn": "主題", "btn_fs": "全螢幕 (F11)",
        "btn_open": "開啟音訊", "btn_proj": "開啟專案", "btn_quant": "量化 1/16",
        "btn_lyrics": "擷取歌詞", "btn_mix": "多軌混音", "btn_midi": "儲存 MIDI",
        "btn_xml": "MusicXML", "btn_ds": "資料集", "btn_view": "檢視樂譜", "btn_save": "儲存專案",
        "status_init": "請開啟音訊檔案開始 (F11: 全螢幕)",
        "tab_list": "音符清單", "tab_roll": "鋼琴捲簾", "tab_staff": "五線譜", "tab_ensemble": "多樂器合奏",
        "col_start": "開始(s)", "col_dur": "長度(s)", "col_note": "音符", "col_conf": "信心度", "col_lyric": "歌詞",
        "ens_play": "▶ 合奏播放", "ens_stop": "■ 停止", "ens_load": "開啟多軌資料夾",
        "ens_empty": "請先分析音訊或開啟多軌資料夾以檢視各樂器樂譜。",
    },
    "es": {"title": "AutoScoreMaker v0.3", "nav_dash": "Panel", "nav_score": "Partitura", "nav_ensemble": "Ensamble", "nav_export": "Exportar", "theme_btn": "Tema", "btn_fs": "Pantalla (F11)", "btn_open": "Abrir Audio", "btn_proj": "Abrir Proyecto", "btn_quant": "Cuantizar", "btn_lyrics": "Letras", "btn_mix": "Multipista", "btn_midi": "Guardar MIDI", "btn_save": "Guardar", "status_init": "Abra un archivo de audio (F11)", "tab_list": "Notas", "tab_roll": "Piano Roll", "tab_staff": "Pentagrama", "tab_ensemble": "Ensamble", "col_start": "Inicio(s)", "col_dur": "Dur(s)", "col_note": "Nota", "col_conf": "Conf.", "col_lyric": "Letra", "ens_play": "▶ Reproducir", "ens_stop": "■ Detener", "ens_load": "Abrir Carpeta"},
    "fr": {"title": "AutoScoreMaker v0.3", "nav_dash": "Tableau", "nav_score": "Partition", "nav_ensemble": "Ensemble", "nav_export": "Exporter", "theme_btn": "Thème", "btn_fs": "Plein écran (F11)", "btn_open": "Ouvrir Audio", "btn_proj": "Ouvrir Projet", "btn_quant": "Quantifier", "btn_lyrics": "Paroles", "btn_mix": "Multipiste", "btn_midi": "Sauver MIDI", "btn_save": "Enregistrer", "status_init": "Ouvrez un fichier audio (F11)", "tab_list": "Notes", "tab_roll": "Piano Roll", "tab_staff": "Portée", "tab_ensemble": "Ensemble", "col_start": "Début(s)", "col_dur": "Durée(s)", "col_note": "Note", "col_conf": "Conf.", "col_lyric": "Parole", "ens_play": "▶ Lecture Mix", "ens_stop": "■ Arrêter", "ens_load": "Ouvrir Dossier"},
    "de": {"title": "AutoScoreMaker v0.3", "nav_dash": "Übersicht", "nav_score": "Partitur", "nav_ensemble": "Ensemble", "nav_export": "Export", "theme_btn": "Thema", "btn_fs": "Vollbild (F11)", "btn_open": "Audio öffnen", "btn_proj": "Projekt öffnen", "btn_quant": "Quantisieren", "btn_lyrics": "Text", "btn_mix": "Mehrspur", "btn_midi": "MIDI speichern", "btn_save": "Speichern", "status_init": "Audiodatei öffnen (F11)", "tab_list": "Noten", "tab_roll": "Pianorolle", "tab_staff": "Notenblatt", "tab_ensemble": "Ensemble", "col_start": "Start(s)", "col_dur": "Dauer(s)", "col_note": "Note", "col_conf": "Vertr.", "col_lyric": "Text", "ens_play": "▶ Mix abspielen", "ens_stop": "■ Stopp", "ens_load": "Ordner öffnen"},
    "ru": {"title": "AutoScoreMaker v0.3", "nav_dash": "Обзор", "nav_score": "Ноты", "nav_ensemble": "Ансамбль", "nav_export": "Экспорт", "theme_btn": "Тема", "btn_fs": "Экран (F11)", "btn_open": "Открыть аудио", "btn_proj": "Открыть проект", "btn_quant": "Квантование", "btn_lyrics": "Текст", "btn_mix": "Мультитрек", "btn_midi": "Сохр. MIDI", "btn_save": "Сохранить", "status_init": "Откройте аудиофайл (F11)", "tab_list": "Ноты", "tab_roll": "Пиано-ролл", "tab_staff": "Нотный стан", "tab_ensemble": "Ансамбль", "col_start": "Старт(с)", "col_dur": "Длит(с)", "col_note": "Нота", "col_conf": "Точн.", "col_lyric": "Слово", "ens_play": "▶ Играть микс", "ens_stop": "■ Стоп", "ens_load": "Открыть папку"},
    "ar": {"title": "AutoScoreMaker v0.3", "nav_dash": "لوحة التحكم", "nav_score": "النوتة", "nav_ensemble": "العزف الجماعي", "nav_export": "تصدير", "theme_btn": "المظهر", "btn_fs": "ملء الشاشة (F11)", "btn_open": "فتح صوت", "btn_proj": "فتح مشروع", "btn_quant": "ضبط الإيقاع", "btn_lyrics": "كلمات", "btn_mix": "متعدد المسارات", "btn_midi": "حفظ MIDI", "btn_save": "حفظ", "status_init": "افتح ملف صوت للبدء (F11)", "tab_list": "النوتات", "tab_roll": "بيانو رول", "tab_staff": "المدرج", "tab_ensemble": "العزف الجماعي", "col_start": "البداية", "col_dur": "المدة", "col_note": "النغمة", "col_conf": "الثقة", "col_lyric": "الكلمة", "ens_play": "▶ تشغيل", "ens_stop": "■ إيقاف", "ens_load": "فتح مجلد"},
    "hi": {"title": "AutoScoreMaker v0.3", "nav_dash": "डैशबोर्ड", "nav_score": "स्कोर", "nav_ensemble": "सामूहिक", "nav_export": "निर्यात", "theme_btn": "थीम", "btn_fs": "फ़ुल स्क्रीन (F11)", "btn_open": "ऑडियो खोलें", "btn_proj": "प्रोजेक्ट खोलें", "btn_quant": "क्वांटाइज़", "btn_lyrics": "बोल", "btn_mix": "मल्टीट्रैक", "btn_midi": "MIDI सहेजें", "btn_save": "सहेजें", "status_init": "शुरू करने के लिए ऑडियो खोलें (F11)", "tab_list": "नोट सूची", "tab_roll": "पियानो रोल", "tab_staff": "स्टाफ", "tab_ensemble": "सामूहिक", "col_start": "शुरू(s)", "col_dur": "अवधि(s)", "col_note": "नोट", "col_conf": "विश्वास", "col_lyric": "बोल", "ens_play": "▶ चलाएं", "ens_stop": "■ रोकें", "ens_load": "फ़ोल्डर खोलें"},
    "pt": {"title": "AutoScoreMaker v0.3", "nav_dash": "Painel", "nav_score": "Partitura", "nav_ensemble": "Conjunto", "nav_export": "Exportar", "theme_btn": "Tema", "btn_fs": "Tela Cheia (F11)", "btn_open": "Abrir Áudio", "btn_proj": "Abrir Projeto", "btn_quant": "Quantizar", "btn_lyrics": "Letras", "btn_mix": "Multifaixa", "btn_midi": "Salvar MIDI", "btn_save": "Salvar", "status_init": "Abra um arquivo de áudio (F11)", "tab_list": "Notas", "tab_roll": "Piano Roll", "tab_staff": "Pauta", "tab_ensemble": "Conjunto", "col_start": "Início(s)", "col_dur": "Dur(s)", "col_note": "Nota", "col_conf": "Conf.", "col_lyric": "Letra", "ens_play": "▶ Tocar Mix", "ens_stop": "■ Parar", "ens_load": "Abrir Pasta"},
    "id": {"title": "AutoScoreMaker v0.3", "nav_dash": "Dasbor", "nav_score": "Partitur", "nav_ensemble": "Ansambel", "nav_export": "Ekspor", "theme_btn": "Tema", "btn_fs": "Layar Penuh (F11)", "btn_open": "Buka Audio", "btn_proj": "Buka Proyek", "btn_quant": "Kuantisasi", "btn_lyrics": "Lirik", "btn_mix": "Multitrack", "btn_midi": "Simpan MIDI", "btn_save": "Simpan", "status_init": "Buka file audio untuk memulai (F11)", "tab_list": "Daftar Not", "tab_roll": "Piano Roll", "tab_staff": "Staf", "tab_ensemble": "Ansambel", "col_start": "Mulai(s)", "col_dur": "Dur(s)", "col_note": "Not", "col_conf": "Keyak.", "col_lyric": "Lirik", "ens_play": "▶ Putar Mix", "ens_stop": "■ Berhenti", "ens_load": "Buka Folder"},
    "vi": {"title": "AutoScoreMaker v0.3", "nav_dash": "Tổng quan", "nav_score": "Bản nhạc", "nav_ensemble": "Hòa tấu", "nav_export": "Xuất", "theme_btn": "Giao diện", "btn_fs": "Toàn màn hình (F11)", "btn_open": "Mở âm thanh", "btn_proj": "Mở dự án", "btn_quant": "Lượng tử hóa", "btn_lyrics": "Lời bài hát", "btn_mix": "Đa rãnh", "btn_midi": "Lưu MIDI", "btn_save": "Lưu", "status_init": "Mở tệp âm thanh để bắt đầu (F11)", "tab_list": "Danh sách nốt", "tab_roll": "Piano Roll", "tab_staff": "Khuông nhạc", "tab_ensemble": "Hòa tấu", "col_start": "Bắt đầu(s)", "col_dur": "Dài(s)", "col_note": "Nốt", "col_conf": "Độ tin", "col_lyric": "Lời", "ens_play": "▶ Phát hòa tấu", "ens_stop": "■ Dừng", "ens_load": "Mở thư mục"},
    "it": {"title": "AutoScoreMaker v0.3", "nav_dash": "Dashboard", "nav_score": "Spartito", "nav_ensemble": "Ensemble", "nav_export": "Esporta", "theme_btn": "Tema", "btn_fs": "Schermo (F11)", "btn_open": "Apri Audio", "btn_proj": "Apri Progetto", "btn_quant": "Quantizza", "btn_lyrics": "Testo", "btn_mix": "Multitraccia", "btn_midi": "Salva MIDI", "btn_save": "Salva", "status_init": "Apri un file audio per iniziare (F11)", "tab_list": "Note", "tab_roll": "Piano Roll", "tab_staff": "Pentagramma", "tab_ensemble": "Ensemble", "col_start": "Inizio(s)", "col_dur": "Durata(s)", "col_note": "Nota", "col_conf": "Affid.", "col_lyric": "Testo", "ens_play": "▶ Riproduci", "ens_stop": "■ Ferma", "ens_load": "Apri Cartella"},
}

_lang = "ko"


def set_lang(code: str) -> None:
    global _lang
    _lang = code if any(c == code for c, _ in SUPPORTED_LANGUAGES) else "ko"


def get_lang() -> str:
    return _lang


def t(key: str) -> str:
    return PACKS.get(_lang, {}).get(key) or PACKS["en"].get(key) or PACKS["ko"].get(key) or key
