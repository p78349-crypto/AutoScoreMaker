# AutoScoreMaker v0.2

[한국어 문서 (Korean)](./README.ko.md)

A lightweight Windows Python + Rust + Go AI music transcription, multi-instrument score display, and synchronized ensemble playback studio.

## Features

- **Audio-to-Score Transcription**: Fast Rust `asm_engine` daemon with batch caching for pitch (`F0`), note boundaries, tempo/BPM, and confidence grades.
- **Multi-Instrument Ensemble & Metronome**: Stack Vocals, Piano, Guitar, Bass, and Drums with real-time Mute (`M`), Solo (`S`), custom time signatures (`4/4`, `3/4`, `6/8`, `7/8`, etc.), metronome click, and dedicated shortcuts (`Space`/`F8` in Ensemble, `F4`/`F5` in Piano Roll, `F6`/`F7` in Staff).
- **Composing, Piano Roll & Staff Editing**: Start blank scores (`New Score`), double-click to add notes or edit lyrics, duplicate (`Ctrl+D`), nudge (`Left`/`Right` 1/16 beat, `Up`/`Down` semitone), and sync edits directly back to Ensemble tracks.
- **TAB, Chord Estimation, 15-Language Lyrics & Export**: Guitar (6-string) & Bass (4-string) 2-staff TAB, Chromagram chord estimation (`Am`, `C`, `G`, etc.), 15-language Whisper lyrics alignment with syllable/melisma tags, and **Portrait/Landscape PDF (MusicXML), Offline Web Score (HTML), MIDI, and dataset** export.
- **Three-Panel Layout**: `1024×768` compatible, `F11` full screen, **15 languages**, **5 themes**, **8px rounded buttons**, and windowless `Start_GUI.vbs` launcher.

## Quick Start

1. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Build the Rust engine (`engine/`) and place `asm_engine.exe` in `bin/` (or run `cargo build --release` inside `engine/`):
   ```bash
   cd engine && cargo build --release
   ```
3. Launch the GUI:
   ```bash
   python main.py
   ```
   Or double-click `Start_GUI.vbs` on Windows to launch without a console window.

### Whisper Lyrics Setup (Optional)
Place a CTranslate2 `faster-whisper-large-v3` (or `large-v3-turbo`) model in `models/` or set `ASM_WHISPER_MODEL` to your model folder path.

## License

**Distributed under CC BY-NC-SA 4.0 License. Free for personal/research use. Commercial utilization or proprietary redistribution is strictly prohibited.**
