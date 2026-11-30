@echo off
rem ===================================================================
rem  Lisan Academy bot - kompyuterda ishga tushirish (Windows)
rem  1) .env fayliga BOT_TOKEN va OWNER_TG_IDS ni yozing
rem  2) Shu faylni ikki marta bosing
rem ===================================================================
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
title Lisan Academy bot

rem ---- Python topish (py launcher yoki python.exe)
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY goto :nopython
%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul || goto :nopython

rem ---- .env yo'q bo'lsa - namunadan yaratib, Notepad'da ochamiz
if not exist ".env" (
  copy /y ".env.example" ".env" >nul
  echo.
  echo  .env fayli yaratildi. Notepad ochiladi. Quyidagilarni yozing:
  echo    BOT_TOKEN=      @BotFather bergan token
  echo    OWNER_TG_IDS=   admin Telegram ID lari ^(bir nechta bo'lsa vergul bilan^)
  echo  Saqlang ^(Ctrl+S^), Notepad'ni yoping va start.bat ni qayta ishga tushiring.
  echo.
  notepad ".env"
  pause
  exit /b
)

rem ---- Virtual muhit (birinchi marta 1-3 daqiqa)
if not exist ".venv\Scripts\python.exe" (
  echo Virtual muhit yaratilmoqda...
  %PY% -m venv .venv || goto :fail
)
set "VPY=.venv\Scripts\python.exe"

rem ---- Kutubxonalar: faqat requirements.txt o'zgarganda o'rnatiladi
fc /b "requirements.txt" ".venv\requirements.installed" >nul 2>nul
if errorlevel 1 (
  echo Kutubxonalar o'rnatilmoqda ^(internet kerak, 1-3 daqiqa^)...
  "%VPY%" -m pip install --disable-pip-version-check -q --upgrade pip
  "%VPY%" -m pip install --disable-pip-version-check -q -r requirements.txt || goto :fail
  copy /y "requirements.txt" ".venv\requirements.installed" >nul
)

rem ---- Ishga tushirish
:run
"%VPY%" -m lisanbot
if errorlevel 1 (
  echo.
  echo Bot xato bilan to'xtadi - yuqoridagi xabarni o'qing.
  pause
  exit /b 1
)
echo Bot to'xtadi. Qayta ishga tushirish uchun istalgan tugmani bosing yoki oynani yoping...
pause >nul
goto :run

:nopython
echo.
echo Python topilmadi yoki versiyasi eski ^(kamida 3.10 kerak^).
echo https://www.python.org/downloads/ dan Python 3.12 ni o'rnating va
echo o'rnatish oynasida "Add python.exe to PATH" belgisini qo'ying. So'ng start.bat ni qayta oching.
pause
exit /b 1

:fail
echo.
echo O'rnatishda xato. Internetni tekshiring va start.bat ni qayta ishga tushiring.
pause
exit /b 1
