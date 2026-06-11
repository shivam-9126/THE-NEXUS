@echo off
title NEXUS v4.0 — Setup
color 0B
echo.
echo  ==============================================
echo    NEXUS v4.0 — One-Time Setup for Shivam
echo  ==============================================
echo.

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo  [ERROR] Python not found.
    echo.
    echo  Please install Python from https://python.org
    echo  IMPORTANT: Check "Add Python to PATH" during install!
    echo.
    pause & exit /b 1
)
echo  [OK] Python found.

:: Create venv
echo  [1/4] Creating virtual environment...
python -m venv .venv
if errorlevel 1 (
    echo  [ERROR] Failed to create virtual environment.
    pause & exit /b 1
)

:: Activate
call .venv\Scripts\activate

:: Install packages
echo  [2/4] Installing packages (this may take 2-3 minutes)...
pip install pywebview google-generativeai psutil pyperclip send2trash Pillow python-dotenv pystray keyboard pyttsx3 SpeechRecognition --quiet
echo  Installing PyAudio for voice input...
pip install pyaudio --quiet 2>nul
if errorlevel 1 (
    echo  Trying alternative PyAudio install...
    pip install pipwin --quiet 2>nul
    pipwin install pyaudio 2>nul
    if errorlevel 1 (
        echo  [NOTE] PyAudio install failed. Downloading pre-built wheel...
        pip install https://files.pythonhosted.org/packages/b0/6a/bf237af715e6b8b5e3d6ff52b2c9fa2c35c5d2d5c5d3c9de2d5c5d3c9def/PyAudio-0.2.14-cp311-cp311-win_amd64.whl --quiet 2>nul
        pip install pyaudio --pre --quiet 2>nul
    )
)

:: Generate ICO
echo  [3/4] Setting up icon...
python -c "
from PIL import Image
import os
try:
    img = Image.open('nexus_logo.png').convert('RGBA')
    sizes = [(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)]
    icons = [img.resize(s, Image.LANCZOS) for s in sizes]
    icons[0].save('nexus.ico', format='ICO', sizes=sizes, append_images=icons[1:])
    print('  Icon ready.')
except Exception as e:
    print(f'  Icon skipped: {e}')
" 2>nul

:: Edit .env
echo  [4/4] Opening config file...
echo.
echo  =====================================================
echo   Add your Gemini API key (get free key from
echo   https://aistudio.google.com) — or leave blank
echo   to use Ollama offline AI instead.
echo  =====================================================
echo.
timeout /t 2 /nobreak >nul
notepad .env

:: Create desktop shortcut
echo.
echo  Creating desktop shortcut...
python create_shortcut.py >nul 2>&1

echo.
echo  ==============================================
echo    Setup complete! Run NEXUS.bat to launch.
echo  ==============================================
echo.
pause
