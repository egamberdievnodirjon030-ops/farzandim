@echo off
REM Windows uchun: start.bat faylini ikki marta bosing
cd /d "%~dp0"
if not exist .venv (
  echo Virtual muhit yaratilmoqda...
  python -m venv .venv
)
call .venv\Scripts\activate.bat
pip install -q -r requirements.txt
if not exist .env (
  copy .env.example .env >nul
  echo .env yaratildi - namuna kurslar yoqilgan
)
python -m farzandim %*
pause
