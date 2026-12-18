@echo off
chcp 65001 > nul
setlocal

rem === 사용자 설정 ===
set "APP_ROOT=D:\project\AutoScoreMaker"
set "PY=D:\project\video translator.gemma4\runtime\python\python.exe"
set "CUDA_DLL=D:\project\video translator.gemma4\runtime\python\Lib\site-packages\torch\lib"
set "CUDA_DEPS=%APP_ROOT%\.cuda_deps"
set "CUDA_VISIBLE_DEVICES=0,1,2"

if not exist "%PY%" (
    echo [ERROR] CUDA Python not found: %PY%
    pause
    exit /b 1
)
if not exist "%APP_ROOT%\main.py" (
    echo [ERROR] AutoScoreMaker main.py not found: %APP_ROOT%\main.py
    pause
    exit /b 1
)
if not exist "%CUDA_DLL%\cublas64_12.dll" (
    echo [ERROR] CUDA libraries not found: %CUDA_DLL%
    pause
    exit /b 1
)

set "PATH=%CUDA_DLL%;%PATH%"
if exist "%CUDA_DEPS%" (
    set "PYTHONPATH=%CUDA_DEPS%;%APP_ROOT%"
) else (
    set "PYTHONPATH=%APP_ROOT%"
)
set "PYTHONUTF8=1"
set "PYTHONNOUSERSITE=1"

cd /d "%APP_ROOT%"
echo ==================================================
echo AutoScoreMaker CUDA Mode (RTX 5060 Ti x3)
echo Python : %PY%
echo GPUs   : %CUDA_VISIBLE_DEVICES%
echo ==================================================

"%PY%" main.py
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" (
    echo [ERROR] AutoScoreMaker exited with code %RESULT%
    pause
)
exit /b %RESULT%
