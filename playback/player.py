"""음표/원본 구간 재생 (winsound — 외부 의존성 없음).

winsound 제약:
- SND_MEMORY+SND_ASYNC 금지
- 메모리 동기 재생을 다른 스레드에서 돌리면
  PURGE가 재생 종료까지 블로킹됨 (긴 곡에서 행)
→ 임시 WAV 파일 + SND_FILENAME|SND_ASYNC 사용.
  파일은 2개를 번갈아 써서 잠금 충돌 회피.
"""

import logging
import errno
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

log = logging.getLogger(__name__)

_tmp_idx = 0

SUPPORTED_METER_DENOMS = (1, 2, 4, 8, 16)


def parse_meter(meter: str) -> tuple[int, int]:
    """박자표 문자열('4/4', '6/8', '7/8' 등)을 (분자, 분모)로 파싱."""
    parts = str(meter).strip().split("/")
    if len(parts) != 2:
        raise ValueError("박자표는 '4/4', '6/8', '7/8' 같은 분수 형식이어야 합니다.")
    try:
        num = int(parts[0].strip())
        denom = int(parts[1].strip())
    except ValueError as exc:
        raise ValueError("박자표 숫자가 올바르지 않습니다.") from exc
    if not (1 <= num <= 32) or denom not in SUPPORTED_METER_DENOMS:
        raise ValueError("분자는 1~32, 분모는 1·2·4·8·16만 지원합니다.")
    return num, denom


def render_metronome(
    buf: np.ndarray,
    sr: int,
    t0: float,
    speed: float,
    bpm: float,
    meter: str,
    gain: float = 0.45,
    offset: float = 0.0,
) -> None:
    """재생 버퍼에 박자표 강약을 반영한 메트로놈 클릭음을 합성."""
    if len(buf) == 0:
        return
    num, denom = parse_meter(meter)
    beat_orig = (60.0 / max(40.0, float(bpm))) * (4.0 / denom)
    sp = max(0.25, min(4.0, float(speed)))
    dur_play = len(buf) / float(sr)
    click_len = int(sr * 0.035)
    t_c = np.arange(click_len) / sr
    env = np.exp(-t_c * 140.0)
    k = max(0, int(np.floor((t0 - offset) / beat_orig)))
    if offset + k * beat_orig < t0 - 1e-6:
        k += 1
    while True:
        s = (offset + k * beat_orig - t0) / sp
        if s >= dur_play:
            break
        if s >= -1e-6:
            i0 = max(0, int(round(s * sr)))
            pos = k % num
            if pos == 0:
                freq, amp = 1200.0, gain
            elif (num >= 4 and num % 2 == 0 and pos == num // 2) or (
                num >= 6 and num % 3 == 0 and pos % 3 == 0
            ):
                freq, amp = 960.0, gain * 0.72
            else:
                freq, amp = 780.0, gain * 0.52
            sig = amp * np.sin(2 * np.pi * freq * t_c) * env
            end_i = min(len(buf), i0 + len(sig))
            if end_i > i0:
                buf[i0:end_i] += sig[: end_i - i0]
        k += 1


def play_tone(midi: int, dur: float = 0.6) -> None:
    """검출 음표의 사인톤 재생 (피치 확인용)."""
    sr = 22050
    freq = 440.0 * 2 ** ((midi - 69) / 12)
    t = np.arange(int(sr * dur)) / sr
    env = np.minimum(
        1.0, np.minimum(t / 0.01, (dur - t) / 0.12)
    )
    sig = 0.4 * np.sin(2 * np.pi * freq * t) * env
    # 배음 약간 추가 (순음보다 듣기 쉬움)
    sig += 0.1 * np.sin(2 * np.pi * freq * 2 * t) * env
    _play_array(sig.astype("float32"), sr)


def play_segment(
    wav_path: str,
    start: float,
    end: float,
    pad: float = 0.05,
    metronome: tuple[float, str, float] | tuple[float, str] | None = None,
) -> None:
    """원본 오디오의 해당 구간 재생 (실제 가창 확인용)."""
    data, sr = sf.read(wav_path, dtype="float32")
    if data.ndim > 1:
        data = data.mean(axis=1)
    s = max(0, int((start - pad) * sr))
    e = min(len(data), int((end + pad) * sr))
    if e - s < int(0.2 * sr):          # 최소 0.2초
        e = min(len(data), s + int(0.2 * sr))
    seg = data[s:e].copy()
    if metronome is not None:
        offset = metronome[2] if len(metronome) > 2 else 0.0
        render_metronome(seg, sr, max(0.0, start - pad), 1.0, metronome[0], metronome[1], offset=offset)
        np.clip(seg, -1.0, 1.0, out=seg)
    _play_array(seg, sr)


def play_melody(
    notes,
    t0: float = 0.0,
    metronome: tuple[float, str, float] | tuple[float, str] | None = None,
) -> float:
    """음표열 전체를 합성 멜로디로 재생. 길이(초) 반환."""
    return play_mix([("melodic", notes)], t0, metronome=metronome)


def play_mix(
    tracks: list[tuple],
    t0: float = 0.0,
    speed: float = 1.0,
    metronome: tuple[float, str, float] | tuple[float, str] | None = None,
) -> float:
    """여러 트랙 합주 재생. tracks=[(kind, notes)] 또는 [(kind, notes, volume)]."""
    sr = 22050
    sp = max(0.25, min(4.0, float(speed)))
    scaled = []
    for item in tracks:
        k, ns = item[0], item[1]
        vol = float(item[2]) if len(item) > 2 else 1.0
        adj = []
        for n in ns:
            if n.end > t0:
                adj.append(type(n)(
                    start=n.start / sp, end=n.end / sp,
                    midi=n.midi, name=n.name,
                    confidence=n.confidence, lyric=getattr(n, "lyric", ""),
                ))
        if adj and vol > 0:
            scaled.append((k, adj, vol))
    if not scaled:
        return 0.0
    t0_s = t0 / sp
    t_end = max(n.end for _, ns, _ in scaled for n in ns)
    buf = np.zeros(int(sr * (t_end - t0_s)) + sr // 10)
    gain = 1.0 / max(1, len(scaled)) ** 0.5
    for kind, ns, vol in scaled:
        _render_into(buf, ns, t0_s, sr, kind, gain * vol)
    if metronome is not None:
        offset = metronome[2] if len(metronome) > 2 else 0.0
        render_metronome(buf, sr, t0, sp, metronome[0], metronome[1], offset=offset)
    np.clip(buf, -1.0, 1.0, out=buf)
    _play_array(buf.astype("float32"), sr)
    return t_end - t0_s


def mix_audio_files(
    wav_paths: list[str],
    t0: float = 0.0,
    speed: float = 1.0,
    volumes: list[float] | None = None,
) -> tuple[np.ndarray, int]:
    """여러 WAV 파일을 읽어 배속·볼륨 적용 후 믹싱한 (배열, sr) 반환."""
    from scipy.signal import resample_poly

    target_sr = 22050
    sp = max(0.25, min(4.0, float(speed)))
    arrays = []
    for idx, p in enumerate(wav_paths):
        if not p or not Path(p).is_file():
            raise FileNotFoundError(errno.ENOENT, "Audio file not found", p or "(empty path)")
        vol = float(volumes[idx]) if (volumes and idx < len(volumes)) else 1.0
        if vol <= 0:
            continue
        data, sr = sf.read(p, dtype="float32")
        if data.ndim > 1:
            data = data.mean(axis=1)
        start_idx = max(0, int(t0 * sr))
        data = data[start_idx:]
        if len(data) == 0:
            continue
        eff_sr = int(sr * sp)
        if eff_sr != target_sr and eff_sr > 0:
            g = np.gcd(eff_sr, target_sr)
            data = resample_poly(data, target_sr // g, eff_sr // g).astype("float32")
        arrays.append(data * vol)
    if not arrays:
        return np.zeros(0, dtype="float32"), target_sr
    max_len = max(len(a) for a in arrays)
    buf = np.zeros(max_len, dtype="float32")
    gain = 1.0 / max(1, len(arrays)) ** 0.5
    for a in arrays:
        buf[: len(a)] += a * gain
    np.clip(buf, -1.0, 1.0, out=buf)
    return buf, target_sr


def play_audio_mix(
    wav_paths: list[str],
    t0: float = 0.0,
    speed: float = 1.0,
    volumes: list[float] | None = None,
    metronome: tuple[float, str] | None = None,
) -> float:
    """여러 WAV 파일의 원음을 배속·볼륨 적용해 동시 재생. 길이(초) 반환."""
    buf, sr = mix_audio_files(wav_paths, t0=t0, speed=speed, volumes=volumes)
    if len(buf) == 0:
        return 0.0
    if metronome is not None:
        offset = metronome[2] if len(metronome) > 2 else 0.0
        render_metronome(buf, sr, t0, speed, metronome[0], metronome[1], offset=offset)
        np.clip(buf, -1.0, 1.0, out=buf)
    _play_array(buf, sr)
    return len(buf) / float(sr)


def _render_into(
    buf, notes, t0, sr, kind: str | bool, gain: float
) -> None:
    rng = np.random.default_rng(0)
    timbre = "drum" if kind is True else ("melodic" if kind is False else str(kind).lower())
    for n in notes:
        s = max(0.0, n.start - t0)
        i0 = int(s * sr)
        if timbre == "drum":
            d = 0.06
            t = np.arange(int(sr * d)) / sr
            if n.midi <= 40:
                sig = 0.65 * gain * np.sin(2 * np.pi * (95.0 * np.exp(-t * 25.0)) * t) * np.exp(-t * 28.0)
            else:
                sig = 0.45 * gain * rng.standard_normal(len(t)) * np.exp(-t * 80.0)
        else:
            d = max(0.06, n.end - max(n.start, t0))
            t = np.arange(int(sr * d)) / sr
            f = 440.0 * 2 ** ((n.midi - 69) / 12)
            if timbre == "piano":
                env = np.minimum(1.0, t / 0.005) * np.exp(-t * 3.5) * np.minimum(1.0, (d - t) / 0.04).clip(0)
                wave = 0.55 * np.sin(2 * np.pi * f * t) + 0.22 * np.sin(2 * np.pi * 2 * f * t) + 0.08 * np.sin(2 * np.pi * 3 * f * t)
            elif timbre == "guitar":
                env = np.minimum(1.0, t / 0.004) * np.exp(-t * 4.5) * np.minimum(1.0, (d - t) / 0.04).clip(0)
                wave = 0.45 * np.sin(2 * np.pi * f * t) + 0.28 * np.sin(2 * np.pi * 2 * f * t) + 0.14 * np.sin(2 * np.pi * 3 * f * t)
            elif timbre == "bass":
                env = np.minimum(1.0, t / 0.01) * np.minimum(1.0, (d - t) / 0.06).clip(0)
                wave = 0.70 * np.sin(2 * np.pi * f * t) + 0.18 * np.sin(2 * np.pi * 2 * f * t)
            elif timbre == "synth":
                env = np.minimum(1.0, t / 0.015) * np.minimum(1.0, (d - t) / 0.05).clip(0)
                wave = 0.45 * np.sin(2 * np.pi * f * t) + 0.20 * np.sin(2 * np.pi * 3 * f * t) + 0.12 * np.sin(2 * np.pi * 5 * f * t)
            else:
                env = np.minimum(1.0, np.minimum(t / 0.015, (d - t) / 0.08)).clip(0)
                wave = 0.52 * np.sin(2 * np.pi * f * t) + 0.15 * np.sin(2 * np.pi * 2 * f * t)
            sig = gain * wave * env
        end_i = min(len(buf), i0 + len(sig))
        if end_i > i0:
            buf[i0:end_i] += sig[: end_i - i0]


def stop() -> None:
    try:
        import winsound
    except ImportError as exc:
        log.error("winsound is unavailable; audio cannot be stopped")
        raise RuntimeError("winsound is unavailable") from exc
    try:
        winsound.PlaySound(None, 0)
    except RuntimeError:
        log.exception("Failed to stop audio playback")
        raise


def _play_array(data: np.ndarray, sr: int) -> None:
    global _tmp_idx
    try:
        import winsound
    except ImportError as exc:
        log.error("winsound is unavailable; audio cannot be played")
        raise RuntimeError("winsound is unavailable") from exc
    stop()
    path = (
        Path(tempfile.gettempdir())
        / f"asm_play{_tmp_idx}.wav"
    )
    _tmp_idx ^= 1
    sf.write(str(path), data, sr, subtype="PCM_16")
    winsound.PlaySound(
        str(path),
        winsound.SND_FILENAME | winsound.SND_ASYNC,
    )
