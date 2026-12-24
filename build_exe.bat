@echo off
chcp 65001 >nul
setlocal

echo ========================================
echo  Izrada YTP-PP2.exe za Windows 11
echo ========================================

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Kreiram virtualno okruzenje...
    python -m venv .venv
    if errorlevel 1 (
        echo Greska: Python nije pronaden. Instalirajte Python 3.11+ s python.org.
        pause
        exit /b 1
    )
)

echo [2/3] Instaliram ovisnosti i PyInstaller...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt pyinstaller
if errorlevel 1 (
    echo Greska pri instalaciji ovisnosti.
    pause
    exit /b 1
)

echo [3/3] Sastavljam YTP-PP2.exe...
".venv\Scripts\pyinstaller.exe" ^
    --noconfirm ^
    --clean ^
    --onefile ^
    --noconsole ^
    --name "YTP-PP2" ^
    --icon "assets\icon.ico" ^
    --add-data "assets;assets" ^
    --collect-all customtkinter ^
    main.py

if errorlevel 1 (
    echo Greska pri izradi .exe datoteke.
    pause
    exit /b 1
)

echo.
echo Gotovo! Izvrsna datoteka je u: dist\YTP-PP2.exe
echo Savjet: Ako zelite prijenosnu verziju, kopirajte ffmpeg.exe i ffprobe.exe u mapu dist\.
pause
endlocal
