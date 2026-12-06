@echo off
setlocal
powershell.exe -NoLogo -NoProfile -STA -ExecutionPolicy Bypass -File "%~dp0install-scripts\install-win-longshot.ps1" -OutputFolder "%~dp0.." -OpenOutput
set "setup_result=%ERRORLEVEL%"
echo(
pause
exit /b %setup_result%
