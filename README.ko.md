# AutoScoreMaker v0.3

Python + Rust + Go 하이브리드 구조의 로컬 AI 음원 채보, **악기별 다중 스코어 표시 및 동시 연주(합주)**, 피아노롤·오선보 편집 및 MIDI/MusicXML 내보내기 스튜디오입니다.

## 주요 기능

- **음원 → 악보 자동 채보**: Rust `asm_engine` 상주 데몬·배치 캐시 기반 F0 피치·음표 경계·BPM 분석 및 신뢰도 표시.
- **악기별 합주 · 메트로놈 · 단축키**: 보컬·피아노·기타·베이스·드럼 등 다중 트랙을 정렬 표시하고 `[M] 음소거(재생 중 즉시 반영)` / `[S] 솔로` / `박자음(메트로놈)` / 확장·수동 박자표(`4/4`, `3/4`, `6/8`, `7/8` 등) 지원. 합주 `Space`(MIDI)/`F8`(원음), 피아노롤 `F4/F5`, 오선보 `F6/F7` 단축키 지원.
- **백지 작곡 · 피아노롤 · 오선보 편집**: `새 악보` 생성, 빈 곳 더블클릭 음표 추가, `Ctrl+D` 복제, `←→`(1/16 이동)·`↑↓`(반음)·음표 더블클릭 가사 편집 및 합주 트랙 즉시 동기화.
- **TAB · 코드명 · 15개국어 가사 · 악보 출력**: 기타(6선)·베이스(4선) 2단 TAB, Chromagram 기반 마디별 코드명(`Am`, `C`, `G` 등) 추정, 15개 언어 Whisper 가사 추출(영어 음절/멜리스마 정렬), **세로·가로 PDF(MusicXML) / 오프라인 웹 악보(HTML) / MIDI / 데이터셋** 내보내기 지원.
- **3단 패널 구조**: `1024×768` 호환, `F11` 전체 화면, **15개국어**, **5종 테마**, **8px 라운드 버튼**, 무창 실행(`Start_GUI.vbs`) 및 `logs/` 기록.

## Windows 단독 실행

[Releases](https://github.com/p78349-crypto/AutoScoreMaker/releases)에서 Windows 실행 파일이 첨부된 버전을 내려받아 `AutoScoreMaker.exe`를 실행하세요. Python 설치나 Rust 빌드는 필요하지 않습니다.

- Whisper 가사 모델은 포함되지 않으며, 최초 가사 추출 시 기본 `base` 모델 다운로드에 인터넷이 필요합니다. 이후에는 다운로드한 모델을 사용합니다.
- 별도 모델을 사용하려면 실행 파일 옆 `models/faster-whisper-large-v3` 또는 `models/faster-whisper-large-v3-turbo`에 넣거나 `ASM_WHISPER_MODEL` 환경변수를 지정하세요.
- 설정, 로그 및 새 악보는 실행 파일 옆에 저장되므로 쓰기 권한이 있는 폴더에서 실행하세요.

## 소스 코드로 실행

1. Python 패키지 설치:
   ```bash
   pip install -r requirements.txt
   ```
2. Rust 엔진 빌드 (`engine/`에서 `cargo build --release` 후 `engine/target/release/asm_engine.exe`를 `bin/asm_engine.exe`로 복사)
3. 실행:
   ```bash
   python main.py
   ```
   Windows에서는 `Start_GUI.vbs`로 콘솔 창 없이 실행할 수 있습니다.

Windows 실행 파일을 직접 빌드하려면 Python 패키지와 PyInstaller, Rust를 설치한 뒤 `powershell -File packaging_asm\build.ps1`을 실행하세요.

### Whisper 가사 기능 (선택)
- 별도 설정이 없으면 첫 가사 추출 시 기본 `base` 모델이 자동으로 다운로드됩니다.
- 고품질 다국어 인식(`large-v3-turbo` 또는 `large-v3`)을 쓰려면 아래 명령으로 `models/` 폴더에 내려받거나 `ASM_WHISPER_MODEL` 환경변수로 모델 경로를 지정하세요:
  ```bash
  python -m lyrics.download_model
  # 또는 large-v3 모델:
  python -m lyrics.download_model --model large-v3
  ```

## 라이선스

CC BY-NC-SA 4.0 라이선스에 따라 배포됩니다. 개인 및 연구용으로는 무료이며, 상업적 활용 및 독점적 재배포는 금지됩니다.
