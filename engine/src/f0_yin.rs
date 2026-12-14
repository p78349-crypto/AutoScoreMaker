//! YIN 알고리즘 기반 F0 추출.

/// 프레임별 F0 결과. f0=0.0 은 무성(unvoiced).
#[derive(Clone, Copy)]
pub struct F0Frame {
    pub t: f32,
    pub f0: f32,
    pub conf: f32,
}

const YIN_THRESHOLD: f32 = 0.15;

/// 전체 샘플에서 프레임 단위 F0 추출.
pub fn extract(
    samples: &[f32],
    sr: u32,
    frame_len: usize,
    hop: usize,
    fmin: f32,
    fmax: f32,
) -> Vec<F0Frame> {
    let tau_min = ((sr as f32 / fmax).floor() as usize).max(2);
    let tau_max = ((sr as f32 / fmin).ceil() as usize)
        .min(frame_len / 2);
    let mut out = Vec::new();
    let mut pos = 0usize;
    while pos + frame_len <= samples.len() {
        let frame = &samples[pos..pos + frame_len];
        let t = pos as f32 / sr as f32;
        let (f0, conf) =
            yin_frame(frame, sr, tau_min, tau_max);
        out.push(F0Frame { t, f0, conf });
        pos += hop;
    }
    out
}

/// 단일 프레임 YIN: (f0, confidence) 반환. 무성이면 (0.0, 0.0).
fn yin_frame(
    frame: &[f32],
    sr: u32,
    tau_min: usize,
    tau_max: usize,
) -> (f32, f32) {
    let w = frame.len() / 2;
    if tau_max <= tau_min || w < tau_max {
        return (0.0, 0.0);
    }
    // 차이 함수 d(tau)
    let mut d = vec![0.0f32; tau_max + 1];
    for tau in 1..=tau_max {
        let mut sum = 0.0f32;
        for j in 0..w {
            let diff = frame[j] - frame[j + tau];
            sum += diff * diff;
        }
        d[tau] = sum;
    }
    // 누적 평균 정규화 차이 CMND
    let mut cmnd = vec![1.0f32; tau_max + 1];
    let mut running = 0.0f32;
    for tau in 1..=tau_max {
        running += d[tau];
        if running > 0.0 {
            cmnd[tau] = d[tau] * tau as f32 / running;
        }
    }
    // 임계값 이하 첫 골짜기 탐색
    let mut tau_est = 0usize;
    let mut tau = tau_min;
    while tau <= tau_max {
        if cmnd[tau] < YIN_THRESHOLD {
            while tau + 1 <= tau_max && cmnd[tau + 1] < cmnd[tau]
            {
                tau += 1;
            }
            tau_est = tau;
            break;
        }
        tau += 1;
    }
    if tau_est == 0 {
        // 임계값 미달: 최솟값으로 보되 신뢰도 낮음 처리
        let (mut best, mut best_v) = (tau_min, f32::MAX);
        for t in tau_min..=tau_max {
            if cmnd[t] < best_v {
                best_v = cmnd[t];
                best = t;
            }
        }
        if best_v > 0.5 {
            return (0.0, 0.0);
        }
        tau_est = best;
    }
    let refined = parabolic(&cmnd, tau_est, tau_min, tau_max);
    let f0 = sr as f32 / refined;
    let conf = (1.0 - cmnd[tau_est]).clamp(0.0, 1.0);
    (f0, conf)
}

/// 포물선 보간으로 tau 미세 조정.
fn parabolic(
    cmnd: &[f32],
    tau: usize,
    tau_min: usize,
    tau_max: usize,
) -> f32 {
    if tau <= tau_min || tau >= tau_max {
        return tau as f32;
    }
    let (a, b, c) = (cmnd[tau - 1], cmnd[tau], cmnd[tau + 1]);
    let denom = a - 2.0 * b + c;
    if denom.abs() < 1e-12 {
        return tau as f32;
    }
    tau as f32 + 0.5 * (a - c) / denom
}
