@echo off
setlocal
pushd "%~dp0" || exit /b 1
where node.exe >nul 2>&1
if errorlevel 1 (
    echo Install Node.js 22 or newer, then reopen Start-Lunaris.cmd.
    start "" "https://nodejs.org/ja/download"
    pause
    exit /b 1
)
node.exe "%~dp0bridge\portable\run.js"
set "RESULT=%ERRORLEVEL%"
popd
if not "%RESULT%"=="0" pause
exit /b %RESULT%
