@echo off
cd /d "%~dp0"
python "%~dp0roll_loadout.py"
if errorlevel 1 pause
