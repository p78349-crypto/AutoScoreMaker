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
use std::io::{self, BufRead, Write};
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

fn run_batch(opts: &HashMap<String, String>) -> Result<(), String> {
    let inp = opts.get("in").ok_or("--in 필요")?;
    let pitch = opts.get("pitch").ok_or("--pitch 필요")?;
    let notes = opts.get("notes").ok_or("--notes 필요")?;
    let tempo = opts.get("tempo").unwrap_or(inp);
    let rhythm = opts.get("rhythm").ok_or("--rhythm 필요")?;
    let fmin = get_f32(opts, "fmin", 65.0);
    let fmax = get_f32(opts, "fmax", 1047.0);
    let frame = get_usize(opts, "frame", 1024);
    let hop = get_usize(opts, "hop", 160);
    let min_ms = get_f32(opts, "min-note-ms", 80.0);

    let mut f0_opts = HashMap::new();
    f0_opts.insert("in".to_string(), inp.clone());
    f0_opts.insert("out".to_string(), pitch.clone());
    f0_opts.insert("fmin".to_string(), fmin.to_string());
    f0_opts.insert("fmax".to_string(), fmax.to_string());
    f0_opts.insert("frame".to_string(), frame.to_string());
    f0_opts.insert("hop".to_string(), hop.to_string());
    run_f0(&f0_opts)?;

    let mut boundary_opts = HashMap::new();
    boundary_opts.insert("wav".to_string(), inp.clone());
    boundary_opts.insert("pitch".to_string(), pitch.clone());
    boundary_opts.insert("out".to_string(), notes.clone());
    boundary_opts.insert("min-note-ms".to_string(), min_ms.to_string());
    run_boundary(&boundary_opts)?;

    let mut tempo_opts = HashMap::new();
    tempo_opts.insert("in".to_string(), tempo.clone());
    tempo_opts.insert("out".to_string(), rhythm.clone());
    tempo_opts.insert("hop".to_string(), hop.to_string());
    run_tempo(&tempo_opts)?;
    Ok(())
}

fn run_serve() -> Result<(), String> {
    let stdin = io::stdin();
    let stdout = io::stdout();
    let mut input = stdin.lock();
    let mut output = stdout.lock();
    let mut line = String::new();

    loop {
        line.clear();
        let read = input.read_line(&mut line).map_err(|e| e.to_string())?;
        if read == 0 {
            break;
        }
        let value: serde_json::Value = match serde_json::from_str(line.trim()) {
            Ok(value) => value,
            Err(e) => {
                writeln!(output, "{}", serde_json::json!({"ok": false, "error": e.to_string()}))
                    .map_err(|e| e.to_string())?;
                output.flush().map_err(|e| e.to_string())?;
                continue;
            }
        };
        let cmd = value.get("cmd").and_then(|v| v.as_str()).unwrap_or("");
        let mut opts = HashMap::new();
        if let Some(map) = value.get("opts").and_then(|v| v.as_object()) {
            for (key, val) in map {
                if let Some(text) = val.as_str() {
                    opts.insert(key.clone(), text.to_string());
                } else if let Some(number) = val.as_i64() {
                    opts.insert(key.clone(), number.to_string());
                } else if let Some(number) = val.as_f64() {
                    opts.insert(key.clone(), number.to_string());
                }
            }
        }

        let result = match cmd {
            "f0" => run_f0(&opts),
            "boundary" => run_boundary(&opts),
            "tempo" => run_tempo(&opts),
            "onset" => run_onset(&opts),
            "batch" => run_batch(&opts),
            _ => Err(format!("알 수 없는 데몬 명령: {cmd}")),
        };
        let response = match result {
            Ok(()) => serde_json::json!({"ok": true}),
            Err(error) => serde_json::json!({"ok": false, "error": error}),
        };
        writeln!(output, "{response}").map_err(|e| e.to_string())?;
        output.flush().map_err(|e| e.to_string())?;
    }
    Ok(())
}

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if !args.is_empty() && args[0] == "serve" {
        return match run_serve() {
            Ok(()) => ExitCode::SUCCESS,
            Err(e) => {
                eprintln!("error: {e}");
                ExitCode::FAILURE
            }
        };
    }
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
        "batch" => run_batch(&opts),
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
