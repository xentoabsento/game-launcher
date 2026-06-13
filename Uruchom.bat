@echo off
chcp 65001 >nul
title Nebula Launcher
cd /d "%~dp0"

REM Probuje uruchomic za pomoca dostepnego Pythona
where py >nul 2>nul
if %errorlevel%==0 (
    py launcher.py
    goto :eof
)
where python >nul 2>nul
if %errorlevel%==0 (
    python launcher.py
    goto :eof
)

echo.
echo  Nie znaleziono Pythona. Zainstaluj Python 3 ze strony:
echo    https://www.python.org/downloads/
echo  (zaznacz opcje "Add python.exe to PATH" podczas instalacji)
echo.
pause
