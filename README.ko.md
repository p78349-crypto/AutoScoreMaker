# AutoScoreMaker v0.2

Python + Rust + Go 하이브리드 구조의 로컬 AI 음원 채보, **악기별 다중 스코어 표시 및 동시 연주(합주)**, 피아노롤·오선보 편집 및 MIDI/MusicXML 내보내기 스튜디오입니다.

## 주요 기능

- **음원 → 악보 자동 채보**: Rust `asm_engine` 기반 F0 피치·음표 경계·BPM 분석 및 신뢰도 표시.
- **악기별 표시 & 동시 연주(합주)**: 보컬·피아노·기타·베이스·드럼 등 분리된 트랙을 한 화면에 정렬 표시하고 **`[M] 음소거` / `[S] 솔로` / `▶ 동시 연주`**로 합주 검수.
- **피아노롤 · 오선보 · 가사 정렬**: 1/16 양자화, `faster-whisper` 가사 추출·음절 정렬, **MIDI / MusicXML / 데이터셋** 내보내기 지원.
- **워드·엑셀식 3단 UI**: `1024×768` 호환, `F11` 전체 화면, **15개국어**, **5종 테마**, **8px 라운드 버튼**, 무창 실행(`Start_GUI.vbs`) 및 `logs/` 기록.

## 실행 방법

1. Python 패키지 설치:
   ```bash
   pip install -r requirements.txt
   ```
2. Rust 엔진 빌드 (`engine/`에서 `cargo build --release` 후 `bin/asm_engine.exe` 배치)
3. 실행:
   ```bash
   python main.py
   ```
   Windows에서는 `Start_GUI.vbs`로 콘솔 창 없이 실행할 수 있습니다.

### Whisper 가사 기능 (선택)
CTranslate2 형식의 `faster-whisper` 모델을 `models/` 폴더에 두거나 `ASM_WHISPER_MODEL` 환경변수로 경로를 지정하세요.

## 라이선스

CC BY-NC-SA 4.0 라이선스에 따라 배포됩니다. 개인 및 연구용으로는 무료이며, 상업적 활용 및 독점적 재배포는 금지됩니다.
