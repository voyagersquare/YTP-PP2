@echo off
chcp 65001 >nul
setlocal

echo ==================================================
echo  Izrada Windows 11 instalera (YTP-PP2-Setup.exe)
echo ==================================================

if not exist "dist\YTP-PP2.exe" (
    echo [1/3] Prvo sastavljam YTP-PP2.exe...
    call build_exe.bat
    if errorlevel 1 exit /b 1
) else (
    echo [1/3] Pronaden dist\YTP-PP2.exe
)

echo [2/3] Pripremam paket u release_pkg\...
if exist "release_pkg" rmdir /s /q "release_pkg"
mkdir "release_pkg"
copy /y "dist\YTP-PP2.exe" "release_pkg\" >nul
copy /y "README.md" "release_pkg\" >nul

if exist "ffmpeg.exe" (
    copy /y "ffmpeg.exe" "release_pkg\" >nul
) else if exist "dist\ffmpeg.exe" (
    copy /y "dist\ffmpeg.exe" "release_pkg\" >nul
) else (
    echo UPOZORENJE: ffmpeg.exe nije pronaden. Kopirajte ffmpeg.exe i ffprobe.exe u korijen projekta ili dist\ ako zelite ugradeni FFmpeg.
    pause
    exit /b 1
)

if exist "ffprobe.exe" (
    copy /y "ffprobe.exe" "release_pkg\" >nul
) else if exist "dist\ffprobe.exe" (
    copy /y "dist\ffprobe.exe" "release_pkg\" >nul
) else (
    echo UPOZORENJE: ffprobe.exe nije pronaden. Kopirajte ffprobe.exe u korijen projekta ili dist\.
    pause
    exit /b 1
)

echo [3/3] Pokrecem Inno Setup kompajler...
set "ISCC="
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not defined ISCC (
    for /f "delims=" %%I in ('where ISCC.exe 2^>nul') do set "ISCC=%%I"
)

if not defined ISCC (
    echo Greska: Inno Setup 6 nije pronaden.
    echo Instalirajte ga naredbom: winget install JRSoftware.InnoSetup
    pause
    exit /b 1
)

for /f "delims=" %%V in ('python -c "from src import APP_VERSION; print(APP_VERSION)"') do set "APP_VER=%%V"
if not defined APP_VER set "APP_VER=1.0.0"

"%ISCC%" /DMyAppVersion=%APP_VER% "installer\YTP-PP2.iss"
if errorlevel 1 (
    echo Greska pri izradi instalera.
    pause
    exit /b 1
)

echo.
echo Gotovo! Instaler je spreman u: dist\installer\YTP-PP2-Setup-%APP_VER%.exe
pause
endlocal
