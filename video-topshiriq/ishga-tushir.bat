@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul || (echo Avval Python o'rnating: winget install Python.Python.3.12 & pause & exit /b 1)
where llama-server >nul 2>nul || winget install llama.cpp --accept-source-agreements --accept-package-agreements
where llama-server >nul 2>nul || (echo llama.cpp o'rnatildi. Oynani yopib, bu faylni qayta oching. & pause & exit /b 0)
python -m pip install -q -r requirements.txt || (pause & exit /b 1)
start "" cmd /c "timeout /t 4 >nul & start http://localhost:8080"
python server.py
pause
