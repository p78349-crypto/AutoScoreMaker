//! 드럼 온셋(타격 시점) 검출: Spectral Flux 피크 피킹.

/// flux에서 온셋 시각 목록 추출.
/// 조건: ±3프레임 국소 최대 + 임계값 + 최소 간격.
pub fn detect(
    flux: &[f32],
    hop_dt: f32,
    threshold: f32,
    min_gap: f32,
) -> Vec<f32> {
    let n = flux.len();
    let w = 3usize;
    let mut onsets = Vec::new();
    let mut last = -1.0f32;
    for i in w..n.saturating_sub(w) {
        let v = flux[i];
        if v < threshold {
            continue;
        }
        let is_peak = (i - w..=i + w)
            .all(|j| flux[j] <= v || j == i);
        if !is_peak {
            continue;
        }
        let t = i as f32 * hop_dt;
        if last >= 0.0 && t - last < min_gap {
            continue;
        }
        onsets.push((t * 1000.0).round() / 1000.0);
        last = t;
    }
    onsets
}
