@echo off
cd /d "%~dp0"
if not exist "%~dp0start.ps1" (
  echo.
  echo AquaSolar cannot start from inside a ZIP file.
  echo Right-click the ZIP file, choose "Extract All", open the extracted
  echo AquaSolar-Agent folder, then double-click "Start Agent.cmd" again.
  echo.
  pause
  exit /b 1
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1"
if errorlevel 1 pause
