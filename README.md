# AutoScoreMaker v0.3

[한국어 문서 (Korean)](./README.ko.md)

A lightweight Windows Python + Rust + Go AI music transcription, multi-instrument score display, and synchronized ensemble playback studio.

## Features

- **Audio-to-Score Transcription**: Fast Rust `asm_engine` daemon with batch caching for pitch (`F0`), note boundaries, tempo/BPM, and confidence grades.
- **Waveform Sync A/B Review (`[Waveform QA]`)**: Side-by-side/overlay original vs. synthesized MIDI waveforms (`F2` Original / `F3` MIDI / `R` A/B Loop with resume-from-stop and centered playhead), keyboard nudging (`Left/Right` ±20ms, `Up/Down` semitone), double-click add / `Del` remove, and direct `원음→MIDI` segment/full re-transcription.
- **Lite / Precision AI Hybrid (`[☑ 정밀 AI]`)**: Runs fast on low-spec CPUs with the Rust engine by default; when optional AI models and GPUs are available, routes Piano/Guitar/Vocal/Bass stems to dedicated models with multi-GPU (`cuda:0..N`) distribution and safe Rust fallback.
- **Multi-Instrument Ensemble & Metronome**: Stack Vocals, Piano, Guitar, Bass, and Drums with real-time Mute (`M`), Solo (`S`), custom time signatures (`4/4`, `3/4`, `6/8`, `7/8`, etc.), metronome click, and dedicated shortcuts (`Space`/`F8` in Ensemble, `F4`/`F5` in Piano Roll, `F6`/`F7` in Staff).
- **Composing, Piano Roll & Staff Editing**: Start blank scores (`New Score`), double-click to add notes or edit lyrics, duplicate (`Ctrl+D`), nudge (`Left`/`Right` 1/16 beat, `Up`/`Down` semitone), and sync edits directly back to Ensemble tracks.
- **TAB, Chord Estimation, 15-Language Lyrics & Export**: Guitar (6-string) & Bass (4-string) 2-staff TAB, Chromagram chord estimation (`Am`, `C`, `G`, etc.), 15-language Whisper lyrics alignment with syllable/melisma tags, and **Portrait/Landscape PDF (MusicXML), Offline Web Score (HTML), MIDI, and dataset** export.
- **Three-Panel Layout**: `1024×768` compatible, `F11` full screen, **15 languages**, **5 themes**, **8px rounded buttons**, and windowless `Start_GUI.vbs` launcher.

## Standalone Windows application

Download a release with a Windows executable from [Releases](https://github.com/p78349-crypto/AutoScoreMaker/releases) and run `AutoScoreMaker.exe`. No Python installation or Rust build is required.

- The Whisper model is not bundled. The first lyrics extraction downloads the `base` model and requires internet access; later uses can use the downloaded model.
- To use an existing model, place it in `models/faster-whisper-large-v3` or `models/faster-whisper-large-v3-turbo` next to the executable, or set `ASM_WHISPER_MODEL`.
- Settings, logs and new scores are stored next to the executable, so use a writable directory.

## Run from source

1. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Build the Rust engine and copy `engine/target/release/asm_engine.exe` to `bin/asm_engine.exe`:
   ```bash
   cd engine && cargo build --release
   ```
3. Launch the GUI:
   ```bash
   python main.py
   ```
   Or double-click `Start_GUI.vbs` on Windows to launch without a console window.

To build the Windows executable, install the Python packages, PyInstaller and Rust, then run `powershell -File packaging_asm\build.ps1`.

### Whisper Lyrics Setup (Optional)
- Without extra setup, the lightweight `base` model is downloaded automatically on first lyrics extraction.
- For higher accuracy (`large-v3-turbo` or `large-v3`), download a local CTranslate2 model into `models/` using:
  ```bash
  python -m lyrics.download_model
  # or for large-v3:
  python -m lyrics.download_model --model large-v3
  ```
  Alternatively, set `ASM_WHISPER_MODEL` to your existing model directory path.

### Precision AI Transcription Models (Optional)
By default, AutoScoreMaker runs completely offline on any CPU using the lightweight Rust engine (`asm_engine.exe`).
To enable instrument-specific AI models (`☑ 정밀 AI`), place the optional models under `models/` (or `D:\AIModel\`):

| Instrument | Model | Path (`models/` or `D:\AIModel\`) |
| :--- | :--- | :--- |
| **Piano** | ByteDance Piano Transcription (`CRNN_note_F1=0.9677_pedal_F1=0.9186.pth`) | `models/piano_trans/CRNN_note_F1%3D0.9677_pedal_F1%3D0.9186.pth` + `models/piano_transcription_inference-master/` |
| **Guitar / General** | Spotify Basic Pitch (`nmp.onnx`) | `models/basic-pitch-main/basic_pitch/saved_models/icassp_2022/nmp.onnx` + `models/basic-pitch-main/` |
| **Vocal / Bass** | FCPE / RMVPE (optional, falls back to Basic Pitch) | `models/fcpe/fcpe.onnx` or `models/rmvpe/rmvpe.onnx` |

- **Optional Python packages**: `pip install librosa torchlibrosa pretty_midi resampy mir_eval audioread`
- **Multi-GPU**: When CUDA PyTorch is available, `core/ai_transcriber.py` automatically detects all GPUs (`cuda:0..N`) and distributes multitrack transcription across them.

## License

**Distributed under CC BY-NC-SA 4.0 License. Free for personal/research use. Commercial utilization or proprietary redistribution is strictly prohibited.**
