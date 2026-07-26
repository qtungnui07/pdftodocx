@echo off
chcp 65001 >nul
title Chuyen de thi sang Word
cd /d "%~dp0"

echo ============================================
echo   CHUYEN DE THI PDF/ANH SANG WORD
echo ============================================
echo.

REM -- Kiem tra Python
where python >nul 2>nul
if errorlevel 1 (
    echo [LOI] Chua cai Python. Vui long tai tai: https://www.python.org/downloads/
    echo Khi cai nho tick "Add Python to PATH".
    pause
    exit /b 1
)

REM -- Tao moi truong ao + cai thu vien lan dau
if not exist ".venv" (
    echo [1/3] Lan dau chay: dang chuan bi moi truong, vui long doi vai phut...
    python -m venv .venv
    ".venv\Scripts\python" -m pip install --quiet --upgrade pip
    ".venv\Scripts\python" -m pip install --quiet -r requirements.txt
)

REM -- Kiem tra file cau hinh .env
if not exist ".env" (
    copy .env.example .env >nul
    echo.
    echo [CHU Y] Chua co khoa Gemini. File .env vua duoc tao.
    echo Vui long mo file .env, dien GEMINI_API_KEY roi chay lai run.bat
    echo Huong dan lay khoa mien phi: https://aistudio.google.com/apikey
    echo.
    notepad .env
    pause
    exit /b 0
)

echo [2/3] Dang khoi dong may chu...
start "" http://127.0.0.1:8000
echo [3/3] Trinh duyet se tu mo. De dung, dong cua so nay hoac nhan Ctrl+C.
echo.
".venv\Scripts\python" -m uvicorn main:app --port 8000
pause
