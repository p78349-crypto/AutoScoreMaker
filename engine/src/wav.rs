//! WAV 파일 로드 (모노 f32 변환).

/// WAV를 읽어 모노 f32 샘플과 샘플레이트를 반환.
/// 다채널은 평균으로 모노화. 정수 포맷은 [-1,1]로 정규화.
pub fn read_mono(path: &str) -> Result<(Vec<f32>, u32), String> {
    let reader = hound::WavReader::open(path)
        .map_err(|e| format!("WAV 열기 실패 {}: {}", path, e))?;
    let spec = reader.spec();
    let channels = spec.channels as usize;
    let sr = spec.sample_rate;

    let interleaved: Vec<f32> = match spec.sample_format {
        hound::SampleFormat::Float => reader
            .into_samples::<f32>()
            .filter_map(Result::ok)
            .collect(),
        hound::SampleFormat::Int => {
            let max = (1i64 << (spec.bits_per_sample - 1)) as f32;
            reader
                .into_samples::<i32>()
                .filter_map(Result::ok)
                .map(|s| s as f32 / max)
                .collect()
        }
    };

    if channels <= 1 {
        return Ok((interleaved, sr));
    }
    let mono: Vec<f32> = interleaved
        .chunks_exact(channels)
        .map(|c| c.iter().sum::<f32>() / channels as f32)
        .collect();
    Ok((mono, sr))
}
