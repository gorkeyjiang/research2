@echo off
rem One-click launcher for Windows cmd / double-click.
rem Real logic lives in scripts\run.py; run.ps1 only finds Python.
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0run.ps1" %*
endlocal & exit /b %ERRORLEVEL%
