//! 프레임 특징: RMS 에너지, Spectral Flux.

use crate::fft;

/// 프레임별 특징 묶음.
pub struct Features {
    pub rms: Vec<f32>,
    pub flux: Vec<f32>,
}

/// 전체 샘플에서 hop 간격으로 RMS/Flux 추출.
/// F0 프레임과 같은 hop을 쓰면 인덱스가 1:1 대응된다.
pub fn extract(
    samples: &[f32],
    _sr: u32,
    frame_len: usize,
    hop: usize,
) -> Features {
    let mut rms = Vec::new();
    let mut flux = Vec::new();
    let mut prev_mag: Option<Vec<f32>> = None;
    let window = hann(frame_len);

    let mut pos = 0usize;
    while pos + frame_len <= samples.len() {
        let frame = &samples[pos..pos + frame_len];
        rms.push(frame_rms(frame));

        let windowed: Vec<f32> = frame
            .iter()
            .zip(window.iter())
            .map(|(s, w)| s * w)
            .collect();
        let mag = fft::magnitude(&windowed);
        let f = match &prev_mag {
            Some(prev) => half_wave_flux(prev, &mag),
            None => 0.0,
        };
        flux.push(f);
        prev_mag = Some(mag);
        pos += hop;
    }
    normalize(&mut flux);
    Features { rms, flux }
}

fn frame_rms(frame: &[f32]) -> f32 {
    let sum: f32 = frame.iter().map(|s| s * s).sum();
    (sum / frame.len() as f32).sqrt()
}

fn hann(n: usize) -> Vec<f32> {
    (0..n)
        .map(|i| {
            let x = std::f32::consts::PI * 2.0 * i as f32
                / (n - 1) as f32;
            0.5 * (1.0 - x.cos())
        })
        .collect()
}

/// 증가분만 합산하는 half-wave rectified flux.
fn half_wave_flux(prev: &[f32], cur: &[f32]) -> f32 {
    prev.iter()
        .zip(cur.iter())
        .map(|(p, c)| (c - p).max(0.0))
        .sum()
}

/// 0~1 범위 정규화 (최댓값 기준).
fn normalize(v: &mut [f32]) {
    let max = v.iter().cloned().fold(0.0f32, f32::max);
    if max > 0.0 {
        for x in v.iter_mut() {
            *x /= max;
        }
    }
}
