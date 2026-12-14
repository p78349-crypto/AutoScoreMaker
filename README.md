# AutoScoreMaker v0.2

[한국어 문서 (Korean)](./README.ko.md)

A lightweight Windows Python + Rust + Go AI music transcription, multi-instrument score display, and synchronized ensemble playback studio.

## Features

- **Audio-to-Score Transcription**: Extracts pitch (`F0`), note boundaries, tempo/BPM, and confidence grades using the Rust `asm_engine` + Python refiner.
- **Multi-Instrument Display & Simultaneous Playback**: View all instrument tracks (Vocals, Piano, Guitar, Bass, Drums) stacked in `Ensemble` view with Mute (`M`), Solo (`S`), and synchronized mix playback.
- **Piano Roll, Staff View & Lyrics Alignment**: Edit notes visually, quantize (`1/16`), align Whisper lyrics (`faster-whisper`), and export **MIDI**, **MusicXML**, or datasets.
- **3-Tier Word/Excel UI**: `1024×768` compatible, `F11` full screen, **15 languages**, **5 themes**, **8px rounded buttons**, and windowless `Start_GUI.vbs` launcher.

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
