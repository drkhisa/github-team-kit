@echo off
setlocal
set "PYTHONUTF8=1"
python "%~dp0watch.py"
if errorlevel 1 pause
