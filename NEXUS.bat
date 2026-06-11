@echo off
:: NEXUS v4.0 Launcher

:: Check venv
if not exist ".venv\Scripts\pythonw.exe" (
    echo Setting up NEXUS for first time...
    call SETUP.bat
)

:: Launch silently (no console window)
start "" /b .venv\Scripts\pythonw.exe nexus.py

:: If pythonw not found, fallback to python
if errorlevel 1 (
    .venv\Scripts\python.exe nexus.py
)
