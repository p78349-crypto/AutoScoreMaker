//! asm_engine: AutoScoreMaker 분석 엔진 CLI.
//!
//! 사용법:
//!   asm_engine f0 --in a.wav --out pitch.json [옵션]
//!   asm_engine boundary --wav a.wav --pitch pitch.json \
//!       --out notes_raw.json [옵션]

mod boundary;
mod f0_yin;
mod features;
mod fft;
mod onset;
mod output;
mod tempo;
mod wav;

use std::collections::HashMap;
use std::process::ExitCode;

fn parse_args(args: &[String]) -> HashMap<String, String> {
    let mut map = HashMap::new();
    let mut i = 0;
    while i + 1 < args.len() {
        if let Some(key) = args[i].strip_prefix("--") {
            map.insert(key.to_string(), args[i + 1].clone());
            i += 2;
        } else {
            i += 1;
        }
    }
    map
}

fn get_f32(m: &HashMap<String, String>, k: &str, d: f32) -> f32 {
    m.get(k).and_then(|v| v.parse().ok()).unwrap_or(d)
}

fn get_usize(m: &HashMap<String, String>, k: &str, d: usize) -> usize {
    m.get(k).and_then(|v| v.parse().ok()).unwrap_or(d)
}

fn run_f0(opts: &HashMap<String, String>) -> Result<(), String> {
    let inp = opts.get("in").ok_or("--in 필요")?;
    let out = opts.get("out").ok_or("--out 필요")?;
    let fmin = get_f32(opts, "fmin", 65.0);
    let fmax = get_f32(opts, "fmax", 1047.0);
    let frame = get_usize(opts, "frame", 1024);
    let hop = get_usize(opts, "hop", 160);

    let (samples, sr) = wav::read_mono(inp)?;
    eprintln!("info: {} samples @ {} Hz", samples.len(), sr);
    let frames = f0_yin::extract(&samples, sr, frame, hop, fmin, fmax);
    eprintln!("info: {} f0 frames", frames.len());
    output::write_pitch(out, sr, hop, &frames)
}

fn run_boundary(opts: &HashMap<String, String>) -> Result<(), String> {
    let wav_path = opts.get("wav").ok_or("--wav 필요")?;
    let pitch_path = opts.get("pitch").ok_or("--pitch 필요")?;
    let out = opts.get("out").ok_or("--out 필요")?;
    let min_ms = get_f32(opts, "min-note-ms", 80.0);

    let (samples, sr) = wav::read_mono(wav_path)?;
    let pitch = output::read_pitch(pitch_path)?;
    let hop = pitch.hop;
    let feats = features::extract(&samples, sr, 1024, hop);
    let notes = boundary::detect(&pitch.frames, &feats, min_ms);
    eprintln!("info: {} notes", notes.len());
    output::write_notes(out, &notes)
}

fn run_tempo(opts: &HashMap<String, String>) -> Result<(), String> {
    let inp = opts.get("in").ok_or("--in 필요")?;
    let out = opts.get("out").ok_or("--out 필요")?;
    let hop = get_usize(opts, "hop", 160);

    let (samples, sr) = wav::read_mono(inp)?;
    let duration = samples.len() as f32 / sr as f32;
    let feats = features::extract(&samples, sr, 1024, hop);
    let hop_dt = hop as f32 / sr as f32;
    let rhythm = tempo::estimate(&feats, hop_dt, duration);
    eprintln!(
        "info: bpm {} offset {} beats {}",
        rhythm.bpm,
        rhythm.offset,
        rhythm.beats.len()
    );
    output::write_rhythm(out, &rhythm)
}

fn run_onset(opts: &HashMap<String, String>) -> Result<(), String> {
    let inp = opts.get("in").ok_or("--in 필요")?;
    let out = opts.get("out").ok_or("--out 필요")?;
    let hop = get_usize(opts, "hop", 160);
    let thr = get_f32(opts, "threshold", 0.18);
    let gap = get_f32(opts, "min-gap", 0.08);

    let (samples, sr) = wav::read_mono(inp)?;
    let feats = features::extract(&samples, sr, 1024, hop);
    let hop_dt = hop as f32 / sr as f32;
    let onsets = onset::detect(&feats.flux, hop_dt, thr, gap);
    eprintln!("info: {} onsets", onsets.len());
    output::write_onsets(out, &onsets)
}

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.is_empty() {
        eprintln!("error: 하위명령 필요 (f0 | boundary)");
        return ExitCode::FAILURE;
    }
    let opts = parse_args(&args[1..]);
    let result = match args[0].as_str() {
        "f0" => run_f0(&opts),
        "boundary" => run_boundary(&opts),
        "tempo" => run_tempo(&opts),
        "onset" => run_onset(&opts),
        cmd => Err(format!("알 수 없는 명령: {}", cmd)),
    };
    match result {
        Ok(()) => ExitCode::SUCCESS,
        Err(e) => {
            eprintln!("error: {}", e);
            ExitCode::FAILURE
        }
    }
}
