@echo off
cd /d "%~dp0"
python atlas.py
if errorlevel 1 (
  echo Atlas failed. Check Python, NumPy, Pillow and port 8765.
  pause
)
