@echo off
chcp 65001 >nul 2>&1
setlocal enabledelayedexpansion

echo ========================================
echo   Sprawdzanie instalacji aplikacji
echo ========================================
echo.

:: Przejdź do katalogu skryptu
cd /d "%~dp0"

set "ERRORS=0"

:: Sprawdź Python
echo [1/4] Sprawdzanie Pythona...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ Python nie jest zainstalowany
    set /a ERRORS+=1
) else (
    python --version
    echo ✓ Python jest zainstalowany
)
echo.

:: Sprawdź venv
echo [2/4] Sprawdzanie środowiska wirtualnego...
if not exist venv (
    echo ❌ Środowisko wirtualne nie istnieje
    set /a ERRORS+=1
) else (
    echo ✓ Środowisko wirtualne istnieje
    if exist venv\Scripts\python.exe (
        echo ✓ Python w venv jest dostępny
    ) else (
        echo ❌ Python w venv nie istnieje
        set /a ERRORS+=1
    )
)
echo.

:: Sprawdź zależności
echo [3/4] Sprawdzanie zależności...
if exist venv\Scripts\python.exe (
    venv\Scripts\python.exe -c "import streamlit; import openai; import pandas; import PIL" >nul 2>&1
    if %errorlevel% neq 0 (
        echo ❌ Niektóre zależności nie są zainstalowane
        set /a ERRORS+=1
    ) else (
        echo ✓ Wszystkie zależności są zainstalowane
    )
) else (
    echo ⚠ Nie można sprawdzić - brak Pythona w venv
)
echo.

:: Sprawdź konfigurację
echo [4/4] Sprawdzanie konfiguracji...
if not exist .env (
    echo ⚠ Plik .env nie istnieje (utworzy się automatycznie)
) else (
    echo ✓ Plik .env istnieje
    findstr /C:"OPENAI_API_KEY" .env >nul 2>&1
    if %errorlevel% equ 0 (
        echo ✓ Klucz API jest skonfigurowany
    ) else (
        echo ⚠ Klucz API może nie być ustawiony
    )
)
echo.

echo ========================================
if %ERRORS% equ 0 (
    echo   ✓ Instalacja jest kompletna i gotowa
    echo ========================================
    echo.
    echo Możesz uruchomić aplikację za pomocą: run.bat
) else (
    echo   ❌ Wykryto %ERRORS% problem(ów)
    echo ========================================
    echo.
    echo Uruchom install.bat aby naprawić problemy.
)
echo.
pause
