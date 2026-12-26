@echo off
rem Starts APEX AI for this PC and for paired devices in the home network.
setlocal
cd /d "%~dp0"
title APEX AI
if not exist "backend\.venv\Scripts\python.exe" call setup.bat quiet
if not exist "backend\.venv\Scripts\python.exe" exit /b 1
echo If Windows Firewall asks: allow access for private networks only.
cd backend
".venv\Scripts\python.exe" -m apex --lan --open %*
if not "%errorlevel%"=="0" pause
