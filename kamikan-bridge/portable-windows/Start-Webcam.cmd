@echo off
powershell.exe -NoLogo -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0Serve-Webcam.ps1"
if errorlevel 1 pause
