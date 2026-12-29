@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" goto setup
if not exist "stockfish.exe" goto setup
start "" ".venv\Scripts\pythonw.exe" -m boardlog
exit /b 0
:setup
echo Run python scripts\setup.py from the BoardLog folder first.
pause
exit /b 1
