//! JSON 입출력 (pitch.json, notes_raw.json).

use serde::{Deserialize, Serialize};
use std::fs;

use crate::f0_yin::F0Frame;

#[derive(Serialize, Deserialize, Clone, Copy)]
pub struct PitchFrame {
    pub t: f32,
    pub f0: f32,
    pub conf: f32,
}

#[derive(Serialize, Deserialize)]
pub struct PitchFile {
    pub sample_rate: u32,
    pub hop: usize,
    pub frames: Vec<PitchFrame>,
}

#[derive(Serialize, Deserialize)]
pub struct Note {
    pub start: f32,
    pub end: f32,
    pub midi: u8,
    pub note: String,
    pub confidence: f32,
}

#[derive(Serialize, Deserialize)]
pub struct NotesFile {
    pub notes: Vec<Note>,
}

#[derive(Serialize)]
pub struct RhythmFile {
    pub bpm: f32,
    pub offset: f32,
    pub beats: Vec<f32>,
}

fn round3(v: f32) -> f32 {
    (v * 1000.0).round() / 1000.0
}

/// pitch.json 저장.
pub fn write_pitch(
    path: &str,
    sample_rate: u32,
    hop: usize,
    frames: &[F0Frame],
) -> Result<(), String> {
    let file = PitchFile {
        sample_rate,
        hop,
        frames: frames
            .iter()
            .map(|f| PitchFrame {
                t: round3(f.t),
                f0: round3(f.f0),
                conf: round3(f.conf),
            })
            .collect(),
    };
    let json = serde_json::to_string(&file)
        .map_err(|e| format!("pitch 직렬화 실패: {}", e))?;
    fs::write(path, json)
        .map_err(|e| format!("pitch 저장 실패 {}: {}", path, e))
}

/// pitch.json 로드.
pub fn read_pitch(path: &str) -> Result<PitchFile, String> {
    let data = fs::read_to_string(path)
        .map_err(|e| format!("pitch 읽기 실패 {}: {}", path, e))?;
    serde_json::from_str(&data)
        .map_err(|e| format!("pitch 파싱 실패: {}", e))
}

/// notes_raw.json 저장.
pub fn write_notes(
    path: &str,
    notes: &[Note],
) -> Result<(), String> {
    let file = NotesFile {
        notes: notes
            .iter()
            .map(|n| Note {
                start: round3(n.start),
                end: round3(n.end),
                midi: n.midi,
                note: n.note.clone(),
                confidence: round3(n.confidence),
            })
            .collect(),
    };
    let json = serde_json::to_string_pretty(&file)
        .map_err(|e| format!("notes 직렬화 실패: {}", e))?;
    fs::write(path, json)
        .map_err(|e| format!("notes 저장 실패 {}: {}", path, e))
}

/// rhythm.json 저장.
pub fn write_rhythm(
    path: &str,
    r: &crate::tempo::Rhythm,
) -> Result<(), String> {
    let file = RhythmFile {
        bpm: r.bpm,
        offset: r.offset,
        beats: r.beats.clone(),
    };
    let json = serde_json::to_string(&file)
        .map_err(|e| format!("rhythm 직렬화 실패: {}", e))?;
    fs::write(path, json).map_err(|e| {
        format!("rhythm 저장 실패 {}: {}", path, e)
    })
}

#[derive(Serialize)]
struct OnsetFile {
    onsets: Vec<f32>,
}

/// onsets.json 저장.
pub fn write_onsets(
    path: &str,
    onsets: &[f32],
) -> Result<(), String> {
    let file = OnsetFile {
        onsets: onsets.to_vec(),
    };
    let json = serde_json::to_string(&file)
        .map_err(|e| format!("onset 직렬화 실패: {}", e))?;
    fs::write(path, json).map_err(|e| {
        format!("onset 저장 실패 {}: {}", path, e)
    })
}
