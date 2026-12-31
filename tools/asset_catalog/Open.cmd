@echo off
pwsh.exe -NoProfile -File "%~dp0Refresh.ps1"
if errorlevel 1 pause
