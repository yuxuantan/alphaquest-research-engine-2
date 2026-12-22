@echo off
setlocal
cd /d "%~dp0"
if not defined ALPHAQUEST_PORTAL_PYTHON set "ALPHAQUEST_PORTAL_PYTHON=%CD%\.venv\Scripts\python.exe"
if not exist "%ALPHAQUEST_PORTAL_PYTHON%" (
    echo Missing Python environment. See the Windows setup in README.md.
    if "%~1"=="" pause
    exit /b 1
)
"%ALPHAQUEST_PORTAL_PYTHON%" -X utf8 scripts\portal_windows.py %*
if errorlevel 1 (
    if "%~1"=="" pause
    exit /b 1
)
