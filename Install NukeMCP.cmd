@echo off
setlocal
cd /d "%~dp0" || exit /b 1
echo Close Nuke and your AI apps before continuing.
echo This installs the plugin and downloads the server dependencies into your user profile.
choice /M "Continue"
if errorlevel 2 exit /b 1
python install_windows.py
if errorlevel 1 (
  echo Setup failed. Check Python 3.11 or newer and your internet connection.
  pause
  exit /b 1
)
pause
