"""패키징 자가진단: EXE에서 전체 파이프라인 검증.

사용: AutoScoreMaker.exe --selftest
종료코드 0 = 성공. 결과 파일은 %TEMP%\asm_selftest 에 생성.
"""

import sys
import tempfile
from pathlib import Path


def run(full: bool = False) -> int:
    import numpy as np
    import soundfile as sf

    from core import pipeline
    from export.export_midi import export_midi
    from musicxml.builder import export_musicxml

    work = Path(tempfile.gettempdir()) / "asm_selftest"
    work.mkdir(exist_ok=True)
    wav = work / "tone.wav"

    sr = 16000
    parts = []
    for f in (261.63, 329.63, 392.0, 440.0):
        t = np.arange(int(sr * 0.5)) / sr
        env = np.minimum(
            1, np.minimum(t / 0.02, (0.5 - t) / 0.02)
        )
        parts.append(
            0.5 * np.sin(2 * np.pi * f * t) * env
        )
    sf.write(
        str(wav),
        np.concatenate(parts).astype("float32"),
        sr,
    )

    prj = pipeline.analyze(str(wav), str(work / "score"))
    if len(prj.notes) != 4:
        print(f"FAIL: notes {len(prj.notes)} != 4")
        return 1
    midis = [n.midi for n in prj.notes]
    if midis != [60, 64, 67, 69]:
        print(f"FAIL: midis {midis}")
        return 1

    export_midi(prj.notes, prj.midi_path, prj.bpm)
    xml = work / "score" / "song.musicxml"
    export_musicxml(prj.notes, str(xml), prj.bpm)
    if not Path(prj.midi_path).exists() or not xml.exists():
        print("FAIL: 출력 파일 없음")
        return 1
    if full:
        import av
        import tkinter as tk
        from PIL import Image
        from core.audio_loader import _load_via_pyav
        from lyrics.transcriber import transcribe
        from ui.main_window import MainWindow, SETTINGS_FILE

        if not av.library_versions or not Image.core:
            raise RuntimeError("오디오 또는 이미지 라이브러리 초기화 실패")
        mp3 = work / "tone.mp3"
        with av.open(str(mp3), "w") as container:
            stream = container.add_stream("mp3", rate=sr)
            samples = np.zeros((1, sr), dtype="float32")
            frame = av.AudioFrame.from_ndarray(samples, format="fltp", layout="mono")
            frame.sample_rate = sr
            for packet in stream.encode(frame):
                container.mux(packet)
            for packet in stream.encode():
                container.mux(packet)
        audio, rate = _load_via_pyav(mp3)
        if rate != sr or len(audio) == 0:
            raise RuntimeError("MP3 디코딩 실패")
        words = transcribe(str(wav))
        if not isinstance(words, list):
            raise RuntimeError("Whisper 결과 형식 오류")
        root = tk.Tk()
        try:
            root.withdraw()
            window = MainWindow(root)
            window.new_score()
            if window.project is None or Path(window.project.work_dir).parent != SETTINGS_FILE.parent / "projects":
                raise RuntimeError("새 악보 저장 경로 오류")
        finally:
            root.destroy()
    print("SELFTEST OK")
    return 0


if __name__ == "__main__":
    sys.exit(run())
