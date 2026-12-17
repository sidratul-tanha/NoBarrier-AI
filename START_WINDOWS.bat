@echo off
chcp 65001 >nul
title NoBarrier-AI
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Creating virtual environment...
  python -m venv .venv || (echo Python 3.10+ is required. & pause & exit /b 1)
)
.venv\Scripts\python.exe -m pip install --disable-pip-version-check -q -r requirements.txt
if not exist .env (
  copy .env.example .env >nul
  echo Created .env - add your GEMINI_API_KEY to it for cloud features.
)
set "OLLAMA_EXE=ollama"
if exist "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" set "OLLAMA_EXE=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
curl -s -m 2 http://127.0.0.1:11434/api/tags >nul 2>nul || (start "" /min "%OLLAMA_EXE%" serve)
echo.
echo  NoBarrier-AI: http://127.0.0.1:5000
echo.
start "" http://127.0.0.1:5000
.venv\Scripts\python.exe app.py
pause
