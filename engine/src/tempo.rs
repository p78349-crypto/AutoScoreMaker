//! BPM/박자 추정: Spectral Flux 자기상관 기반.

use crate::features::Features;

pub struct Rhythm {
    pub bpm: f32,
    pub offset: f32,
    pub beats: Vec<f32>,
}

const BPM_MIN: f32 = 60.0;
const BPM_MAX: f32 = 200.0;

/// flux 자기상관으로 BPM·비트 위상 추정.
pub fn estimate(
    feats: &Features,
    hop_dt: f32,
    duration: f32,
) -> Rhythm {
    let flux = &feats.flux;
    let n = flux.len();
    let min_lag =
        ((60.0 / BPM_MAX / hop_dt).round() as usize).max(1);
    let max_lag = ((60.0 / BPM_MIN / hop_dt).round() as usize)
        .min(n.saturating_sub(1) / 2);
    if max_lag <= min_lag {
        return Rhythm {
            bpm: 120.0,
            offset: 0.0,
            beats: Vec::new(),
        };
    }

    let mut best_lag = min_lag;
    let mut best_score = f32::MIN;
    for lag in min_lag..=max_lag {
        let score = autocorr(flux, lag)
            + 0.5 * autocorr(flux, lag * 2);
        if score > best_score {
            best_score = score;
            best_lag = lag;
        }
    }

    let mut lag = best_lag;
    // 과속 접기: 160 초과 시 절반 템포 지지도 확인
    while 60.0 / (lag as f32 * hop_dt) > 160.0 {
        let dbl = lag * 2;
        if dbl >= n
            || autocorr(flux, dbl) < 0.4 * autocorr(flux, lag)
        {
            break;
        }
        lag = dbl;
    }

    let period = lag as f32 * hop_dt;
    let bpm = 60.0 / period;
    let offset = best_phase(flux, lag) as f32 * hop_dt;

    let mut beats = Vec::new();
    let mut t = offset;
    while t < duration {
        beats.push((t * 1000.0).round() / 1000.0);
        t += period;
    }
    Rhythm {
        bpm: (bpm * 10.0).round() / 10.0,
        offset: (offset * 1000.0).round() / 1000.0,
        beats,
    }
}

/// 평균 정규화 자기상관.
fn autocorr(flux: &[f32], lag: usize) -> f32 {
    let n = flux.len();
    if lag == 0 || lag >= n {
        return 0.0;
    }
    let mut sum = 0.0f32;
    for i in 0..n - lag {
        sum += flux[i] * flux[i + lag];
    }
    sum / (n - lag) as f32
}

/// 비트 그리드 합이 최대가 되는 위상(프레임) 탐색.
fn best_phase(flux: &[f32], lag: usize) -> usize {
    let n = flux.len();
    let mut best = (0usize, f32::MIN);
    for off in 0..lag {
        let mut s = 0.0f32;
        let mut i = off;
        while i < n {
            s += flux[i];
            i += lag;
        }
        if s > best.1 {
            best = (off, s);
        }
    }
    best.0
}
