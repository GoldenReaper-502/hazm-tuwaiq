@echo off
cd /d "%~dp0"
if not exist .venv python -m venv .venv || goto :error
call .venv\Scripts\activate.bat
python -m pip install -q -r requirements-lite.txt || goto :error
python run_local.py
pause
exit /b
:error
echo Setup failed. Install Python 3.11 or 3.12 from python.org and tick "Add to PATH".
pause
