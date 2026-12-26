@echo off
rem Starts APEX AI for this PC only and opens it in the browser.
setlocal
cd /d "%~dp0"
title APEX AI
if not exist "backend\.venv\Scripts\python.exe" call setup.bat quiet
if not exist "backend\.venv\Scripts\python.exe" exit /b 1
cd backend
".venv\Scripts\python.exe" -m apex --open %*
if not "%errorlevel%"=="0" pause
