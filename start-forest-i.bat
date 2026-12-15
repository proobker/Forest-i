@echo off
rem Starts forest-i on this laptop: Ollama for the AI, then the server and the dashboard.
rem The Pi relay sends the Uno and webcam data here. Settings are in forest-i.env
cd /d "%~dp0backend"

if not exist "..\.venv\Scripts\python.exe" (
  echo No .venv yet. Run these once in the forest-i folder:
  echo   python -m venv .venv
  echo   .venv\Scripts\pip install -r requirements.txt opencv-python-headless
  pause
  exit /b 1
)

rem start Ollama if it is installed and not running yet (without it the rules decide)
tasklist /fi "imagename eq ollama.exe" | find /i "ollama.exe" >nul
if errorlevel 1 if exist "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" start "" /min "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" serve

echo forest-i is starting: http://localhost:8000
echo Close this window to stop it.
rem open the dashboard once the server had a few seconds to start
start "" /min cmd /c "timeout /t 5 >nul & start http://localhost:8000"
"..\.venv\Scripts\python.exe" -m uvicorn main:app --host 0.0.0.0 --port 8000
pause
