@echo off
rem Sozlamalarni tekshirish: token, admin ID, baza, Telegram ulanishi
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist ".venv\Scripts\python.exe" (
  echo Avval start.bat ni bir marta ishga tushiring.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m lisanbot.doctor
pause
