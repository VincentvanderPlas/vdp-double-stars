@echo off
rem Run the whole search for one or more sky regions. Example: run.cmd 0010 0011 0012 0013
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  python -m venv .venv
  .venv\Scripts\python -m pip install -q -r requirements.txt
)
.venv\Scripts\python find_pairs.py all --regions %*
pause
