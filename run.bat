@echo off
chcp 65001 >nul
setlocal

echo ========================================
echo  Pokretanje YTP-PP2 (Windows 11)
echo ========================================

if not exist ".venv\Scripts\python.exe" (
    echo [1/2] Kreiram virtualno okruzenje...
    python -m venv .venv
    if errorlevel 1 (
        echo Greska: Python nije pronaden. Instalirajte Python 3.11+ s python.org.
        pause
        exit /b 1
    )
)

echo [2/2] Provjeravam ovisnosti...
".venv\Scripts\python.exe" -m pip install --upgrade pip -q
".venv\Scripts\python.exe" -m pip install -r requirements.txt -q

start "" ".venv\Scripts\pythonw.exe" main.py
endlocal
