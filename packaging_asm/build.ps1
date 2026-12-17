$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)

cargo build --manifest-path engine\Cargo.toml --release --locked
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

python -m PyInstaller --noconfirm --onefile --windowed `
    --name AutoScoreMaker `
    --add-binary "engine\target\release\asm_engine.exe;bin" `
    --collect-all faster_whisper `
    --collect-all ctranslate2 `
    --copy-metadata faster-whisper `
    --exclude-module torch `
    --exclude-module torchaudio `
    --exclude-module torchvision `
    --exclude-module matplotlib `
    --exclude-module pandas `
    --exclude-module IPython `
    --exclude-module pytest `
    --exclude-module music21 `
    main.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Output "Built: $(Join-Path (Get-Location) 'dist\AutoScoreMaker.exe')"
