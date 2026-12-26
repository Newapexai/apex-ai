@echo off
rem Prepares APEX AI on this PC. No administrator rights needed. Safe to run again, for example after an update.
setlocal
cd /d "%~dp0"
title APEX AI setup
if not exist "backend\requirements.txt" goto notextracted

set "VENV=backend\.venv\Scripts\python.exe"
if not exist "%VENV%" goto findpython
"%VENV%" -c "import sys" >nul 2>nul
if "%errorlevel%"=="0" goto install
echo The Python that APEX AI used is gone. Setting it up again.
rmdir /s /q "backend\.venv"

:findpython
set "PY="
for %%V in (3.14 3.13 3.12) do if not defined PY call :try py -%%V
if not defined PY call :try python
if not defined PY goto nopython
echo Creating the Python environment...
%PY% -m venv "backend\.venv"
if not "%errorlevel%"=="0" goto failed

:install
echo Installing the free Python packages. The first time takes a few minutes...
"%VENV%" -m pip install --disable-pip-version-check --quiet --only-binary :all: -r "backend\requirements.txt"
if not "%errorlevel%"=="0" goto failed

if exist "frontend\dist\index.html" goto done
echo Building the interface...
where npm >nul 2>nul
if not "%errorlevel%"=="0" goto nonode
pushd frontend
call npm ci --no-audit --no-fund
if not "%errorlevel%"=="0" goto failed
call npm run build
if not "%errorlevel%"=="0" goto failed
popd

:done
if not exist ".env" copy ".env.example" ".env" >nul
echo.
echo APEX AI is ready. Double-click start.bat to open it.
if /i not "%~1"=="quiet" pause
exit /b 0

:try
%* -c "import sys; sys.exit(not (3, 12) <= sys.version_info[:2] <= (3, 14))" >nul 2>nul
if "%errorlevel%"=="0" set "PY=%*"
exit /b 0

:notextracted
echo Please extract the whole zip file first, then run setup.bat from the extracted folder.
goto stop

:nopython
echo APEX AI needs Python 3.12, 3.13 or 3.14 (64-bit). It is free:
echo   1. Open https://www.python.org/downloads/ and install Python 3.14.
echo   2. In the installer, tick "Add python.exe to PATH".
echo   3. Run setup.bat again.
goto stop

:nonode
echo The interface is not built yet, and that needs Node.js 22 or newer. It is free: https://nodejs.org/
echo Install it and run setup.bat again.
goto stop

:failed
echo.
echo Setup did not finish. The lines above say why. Check the internet connection and run setup.bat again.

:stop
echo.
pause
exit /b 1
