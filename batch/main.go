// asm_batch: 폴더 단위 대량 채보 배치 서버.
//
// 사용:
//   asm_batch -in <음원폴더> [-workers N] [-python python]
//
// 각 음원마다 `python cli.py <파일>` 을 워커 풀로 병렬 실행,
// batch_report.json 요약을 생성한다.
package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"sync"
	"time"
)

// Result 는 음원 1건의 처리 결과.
type Result struct {
	File    string  `json:"file"`
	OK      bool    `json:"ok"`
	Seconds float64 `json:"seconds"`
	Error   string  `json:"error,omitempty"`
}

// Report 는 배치 전체 요약.
type Report struct {
	Total   int      `json:"total"`
	Success int      `json:"success"`
	Failed  int      `json:"failed"`
	Seconds float64  `json:"seconds"`
	Results []Result `json:"results"`
}

var audioExts = map[string]bool{
	".wav": true, ".flac": true, ".mp3": true,
	".ogg": true, ".m4a": true,
}

func findAudio(dir string) ([]string, error) {
	var files []string
	entries, err := os.ReadDir(dir)
	if err != nil {
		return nil, err
	}
	for _, e := range entries {
		if e.IsDir() {
			continue
		}
		ext := strings.ToLower(filepath.Ext(e.Name()))
		if audioExts[ext] {
			files = append(files, filepath.Join(dir, e.Name()))
		}
	}
	return files, nil
}

func worker(
	id int, python, cli string,
	jobs <-chan string, out chan<- Result,
	wg *sync.WaitGroup,
) {
	defer wg.Done()
	for file := range jobs {
		start := time.Now()
		cmd := exec.Command(python, cli, file)
		output, err := cmd.CombinedOutput()
		r := Result{
			File:    filepath.Base(file),
			OK:      err == nil,
			Seconds: time.Since(start).Seconds(),
		}
		if err != nil {
			tail := string(output)
			if len(tail) > 300 {
				tail = tail[len(tail)-300:]
			}
			r.Error = strings.TrimSpace(tail)
		}
		fmt.Printf("[worker%d] %s ok=%v %.1fs\n",
			id, r.File, r.OK, r.Seconds)
		out <- r
	}
}

func main() {
	inDir := flag.String("in", "", "음원 폴더 (필수)")
	workers := flag.Int(
		"workers", max(1, runtime.NumCPU()/2),
		"동시 처리 수 (저사양 기본: 코어/2)")
	python := flag.String("python", "python", "파이썬 경로")
	flag.Parse()

	if *inDir == "" {
		flag.Usage()
		os.Exit(2)
	}
	exe, _ := os.Executable()
	root := filepath.Dir(filepath.Dir(exe))
	cli := filepath.Join(root, "cli.py")
	if _, err := os.Stat(cli); err != nil {
		fmt.Println("error: cli.py 없음:", cli)
		os.Exit(1)
	}

	files, err := findAudio(*inDir)
	if err != nil {
		fmt.Println("error:", err)
		os.Exit(1)
	}
	if len(files) == 0 {
		fmt.Println("음원 파일 없음:", *inDir)
		os.Exit(1)
	}
	fmt.Printf("배치 시작: %d개 파일, 워커 %d\n",
		len(files), *workers)

	start := time.Now()
	jobs := make(chan string, len(files))
	results := make(chan Result, len(files))
	var wg sync.WaitGroup
	for i := 1; i <= *workers; i++ {
		wg.Add(1)
		go worker(i, *python, cli, jobs, results, &wg)
	}
	for _, f := range files {
		jobs <- f
	}
	close(jobs)
	wg.Wait()
	close(results)

	report := Report{Seconds: time.Since(start).Seconds()}
	for r := range results {
		report.Total++
		if r.OK {
			report.Success++
		} else {
			report.Failed++
		}
		report.Results = append(report.Results, r)
	}

	data, _ := json.MarshalIndent(report, "", " ")
	reportPath := filepath.Join(*inDir, "batch_report.json")
	_ = os.WriteFile(reportPath, data, 0o644)
	fmt.Printf("완료: 성공 %d / 실패 %d (%.1fs) → %s\n",
		report.Success, report.Failed,
		report.Seconds, reportPath)
	if report.Failed > 0 {
		os.Exit(1)
	}
}
