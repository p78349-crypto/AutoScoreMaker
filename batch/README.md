# batch/ — Go 배치 서버

`asm_batch.exe`: 폴더 단위 대량 채보 (goroutine 워커 풀).

## 사용

```
bin\asm_batch.exe -in <음원폴더> [-workers N] [-python 경로]
```

- 폴더의 wav/flac/mp3/ogg/m4a 전체를 병렬 채보
- 각 곡마다 `<곡명>_score\` 폴더에
  song.mid / song.musicxml / project.json 생성
- `batch_report.json` 요약 (성공/실패/소요시간)
- 기본 워커 = CPU 코어/2 (저사양 보호)

## 빌드

```
cd batch
go build -ldflags "-s -w" -o ..\bin\asm_batch.exe .
```

## 구조

- Go: 파일 스캔 + 워커 풀 + 리포트
- 실제 채보는 `python cli.py <파일>` 호출
  (Python 파이프라인 재사용 → 로직 중복 없음)
