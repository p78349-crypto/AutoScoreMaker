//! 음표 경계 검출: F0 변화 50% + Spectral Flux 30% + RMS 20%.

use crate::features::Features;
use crate::output::{Note, PitchFrame};

const SCORE_SPLIT: f32 = 0.45;
const SEMI_SPLIT: f32 = 0.6;
const VOICED_CONF: f32 = 0.30;

/// 프레임열에서 음표 목록 검출.
pub fn detect(
    frames: &[PitchFrame],
    feats: &Features,
    min_note_ms: f32,
) -> Vec<Note> {
    let n = frames.len().min(feats.rms.len());
    if n == 0 {
        return Vec::new();
    }
    let midi_f: Vec<f32> =
        frames.iter().map(|f| midi_float(f.f0)).collect();
    let voiced: Vec<bool> = frames
        .iter()
        .map(|f| f.f0 > 0.0 && f.conf >= VOICED_CONF)
        .collect();
    let score = boundary_score(&midi_f, feats, n);

    let mut notes = Vec::new();
    let mut seg: Vec<usize> = Vec::new();
    for i in 0..n {
        if !voiced[i] {
            flush(&mut seg, frames, &midi_f, &mut notes);
            continue;
        }
        let split = !seg.is_empty()
            && (is_peak(&score, i)
                || semi_jump(&seg, &midi_f, i));
        if split {
            flush(&mut seg, frames, &midi_f, &mut notes);
        }
        seg.push(i);
    }
    flush(&mut seg, frames, &midi_f, &mut notes);

    let min_s = min_note_ms / 1000.0;
    notes.retain(|nt| nt.end - nt.start >= min_s);
    notes
}

fn midi_float(f0: f32) -> f32 {
    if f0 <= 0.0 {
        return f32::NAN;
    }
    69.0 + 12.0 * (f0 / 440.0).log2()
}

fn boundary_score(
    midi_f: &[f32],
    feats: &Features,
    n: usize,
) -> Vec<f32> {
    let rms_max = feats.rms[..n]
        .iter()
        .cloned()
        .fold(1e-9f32, f32::max);
    let mut score = vec![0.0f32; n];
    for i in 1..n {
        let dsemi =
            if midi_f[i].is_nan() || midi_f[i - 1].is_nan() {
                0.0
            } else {
                (midi_f[i] - midi_f[i - 1]).abs().min(2.0) / 2.0
            };
        let drms = (feats.rms[i] - feats.rms[i - 1]).abs()
            / rms_max;
        score[i] =
            0.5 * dsemi + 0.3 * feats.flux[i] + 0.2 * drms;
    }
    score
}

fn is_peak(score: &[f32], i: usize) -> bool {
    if i == 0 || i + 1 >= score.len() {
        return false;
    }
    score[i] >= SCORE_SPLIT
        && score[i] >= score[i - 1]
        && score[i] >= score[i + 1]
}

/// 현재 세그먼트 평균 대비 반음 이상 점프 여부.
fn semi_jump(seg: &[usize], midi_f: &[f32], i: usize) -> bool {
    if midi_f[i].is_nan() {
        return false;
    }
    let mean = seg_mean(seg, midi_f);
    (midi_f[i] - mean).abs() > SEMI_SPLIT
}

fn seg_mean(seg: &[usize], midi_f: &[f32]) -> f32 {
    let vals: Vec<f32> = seg
        .iter()
        .map(|&j| midi_f[j])
        .filter(|v| !v.is_nan())
        .collect();
    if vals.is_empty() {
        return f32::NAN;
    }
    vals.iter().sum::<f32>() / vals.len() as f32
}

/// 세그먼트를 Note로 확정하고 비운다.
fn flush(
    seg: &mut Vec<usize>,
    frames: &[PitchFrame],
    midi_f: &[f32],
    notes: &mut Vec<Note>,
) {
    if seg.is_empty() {
        return;
    }
    let mut vals: Vec<f32> = seg
        .iter()
        .map(|&j| midi_f[j])
        .filter(|v| !v.is_nan())
        .collect();
    if vals.is_empty() {
        seg.clear();
        return;
    }
    vals.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let median = vals[vals.len() / 2];
    let midi = median.round().clamp(0.0, 127.0) as u8;

    let conf_mean: f32 = seg
        .iter()
        .map(|&j| frames[j].conf)
        .sum::<f32>()
        / seg.len() as f32;
    let dev: f32 = vals
        .iter()
        .map(|v| (v - median).abs())
        .sum::<f32>()
        / vals.len() as f32;
    // 비브라토 허용: 평균 편차 0.15반음까지 무페널티
    let stability =
        (1.0 - (dev - 0.15).max(0.0)).clamp(0.0, 1.0);
    let confidence = (conf_mean * stability).clamp(0.0, 1.0);

    let start = frames[seg[0]].t;
    let last = seg[seg.len() - 1];
    let hop_dt = if frames.len() > 1 {
        frames[1].t - frames[0].t
    } else {
        0.01
    };
    let end = frames[last].t + hop_dt;

    notes.push(Note {
        start,
        end,
        midi,
        note: note_name(midi),
        confidence,
    });
    seg.clear();
}

/// MIDI 번호 → 음이름 ("A4" 등).
pub fn note_name(midi: u8) -> String {
    const NAMES: [&str; 12] = [
        "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A",
        "A#", "B",
    ];
    let octave = midi as i32 / 12 - 1;
    format!("{}{}", NAMES[midi as usize % 12], octave)
}
