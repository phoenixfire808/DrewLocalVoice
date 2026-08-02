@echo off
setlocal
cd /d "C:\Users\Drew\Documents\Jarvis_Context\Projects\DrewLocalVoice"
python local_voice.py
if errorlevel 1 (
  echo.
  echo Drew Local Voice could not start.
  echo Run: python -m pip install -r requirements.txt
  pause
)
