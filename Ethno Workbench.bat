@echo off
cd /d "%~dp0"
python tools\ethno_workbench.py
if errorlevel 1 pause
