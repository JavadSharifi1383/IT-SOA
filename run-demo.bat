@echo off
title SOA demo
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist report mkdir report
if not exist .venv\Scripts\python.exe (
  py -3 -m venv .venv || python -m venv .venv
)
echo Installing packages, please wait...
.venv\Scripts\python -m pip install -q --disable-pip-version-check -r requirements.txt > report\pip-output.txt 2>&1
.venv\Scripts\python -m pytest -q > report\test-output.txt 2>&1
.venv\Scripts\python run_demo.py > report\demo-output.txt 2>&1
cls
.venv\Scripts\python --version
type report\test-output.txt
type report\demo-output.txt
pause
