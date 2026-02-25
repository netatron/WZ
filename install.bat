@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

:: Przejdź do katalogu skryptu (ważne dla przenośności)
cd /d "%~dp0"

echo ========================================
echo   Instalator Ekstraktora WZ - Netatron
echo ========================================
echo.

:: Sprawdź czy Python jest zainstalowany
echo [1/5] Sprawdzanie instalacji Pythona...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo.
    echo ═══════════════════════════════════════════════════════════
    echo   ❌ Python nie jest zainstalowany!
    echo ═══════════════════════════════════════════════════════════
    echo.
    echo PRZED instalacją aplikacji musisz zainstalować Python.
    echo.
    echo KROK 1: Pobierz Python 3.9 lub nowszy ze strony:
    echo         https://www.python.org/downloads/
    echo.
    echo KROK 2: Podczas instalacji ZAZNACZ opcję:
    echo         ☑ "Add Python to PATH"
    echo         (To jest BARDZO WAŻNE!)
    echo.
    echo KROK 3: Po zainstalowaniu Pythona uruchom ponownie:
    echo         install.bat
    echo.
    echo ═══════════════════════════════════════════════════════════
    echo.
    echo Otwieranie strony pobierania Pythona...
    timeout /t 2 >nul
    start https://www.python.org/downloads/
    echo.
    pause
    exit /b 1
)

python --version
echo ✓ Python jest zainstalowany
echo.

:: Sprawdź czy pip jest dostępny
echo [2/5] Sprawdzanie pip...
python -m pip --version >nul 2>&1
if %errorlevel% neq 0 (
    echo BŁĄD: pip nie jest dostępny!
    pause
    exit /b 1
)
echo ✓ pip jest dostępny
echo.

:: Aktualizuj pip
echo [3/5] Aktualizowanie pip...
python -m pip install --upgrade pip --quiet
echo ✓ pip zaktualizowany
echo.

:: Tworzenie środowiska wirtualnego
echo [4/5] Tworzenie środowiska wirtualnego...
if exist venv (
    echo Środowisko wirtualne już istnieje - pomijanie...
    if exist venv\Scripts\python.exe (
        echo ✓ Środowisko wirtualne jest gotowe
    ) else (
        echo ⚠ Środowisko wirtualne jest uszkodzone - odtwarzanie...
        rmdir /s /q venv 2>nul
        python -m venv venv
        echo ✓ Środowisko wirtualne odtworzone
    )
) else (
    python -m venv venv
    if %errorlevel% neq 0 (
        echo BŁĄD: Nie można utworzyć środowiska wirtualnego!
        pause
        exit /b 1
    )
    echo ✓ Środowisko wirtualne utworzone
)
echo.

:: Aktywacja środowiska i instalacja zależności
echo [5/5] Instalowanie zależności...
call venv\Scripts\activate.bat
if %errorlevel% neq 0 (
    echo BŁĄD: Nie można aktywować środowiska wirtualnego!
    pause
    exit /b 1
)

:: Aktualizuj pip w venv
venv\Scripts\python.exe -m pip install --upgrade pip --quiet
if %errorlevel% neq 0 (
    echo BŁĄD: Nie można zaktualizować pip!
    pause
    exit /b 1
)

:: Instalacja zależności
echo Instalowanie pakietów (może to chwilę potrwać)...
echo To może zająć kilka minut przy pierwszej instalacji...
venv\Scripts\python.exe -m pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo BŁĄD: Nie można zainstalować zależności!
    echo Spróbuj uruchomić instalację ponownie.
    pause
    exit /b 1
)
echo ✓ Zależności zainstalowane
echo.

:: Weryfikacja instalacji
echo Weryfikowanie instalacji...
venv\Scripts\python.exe -c "import streamlit; import openai; import pandas; import PIL; print('OK')" >nul 2>&1
if %errorlevel% equ 0 (
    echo ✓ Wszystkie moduły są dostępne
) else (
    echo ⚠ Ostrzeżenie: Niektóre moduły mogą nie być dostępne
)
echo.

:: Sprawdź czy plik .env istnieje
if not exist .env (
    echo.
    echo ========================================
    echo   Konfiguracja API Key
    echo ========================================
    echo.
    echo Plik .env nie istnieje. Utworzę szablon.
    (
        echo OPENAI_API_KEY=twoj_klucz_api_tutaj
    ) > .env
    echo ✓ Utworzono plik .env
    echo.
    echo WAŻNE: Otwórz plik .env i dodaj swój klucz API OpenAI!
    echo.
) else (
    echo ✓ Plik .env już istnieje
    echo.
)

echo ========================================
echo   Instalacja zakończona pomyślnie!
echo ========================================
echo.
echo ✓ Środowisko wirtualne: venv\
echo ✓ Zależności: zainstalowane
echo ✓ Konfiguracja: .env
echo.
echo WAŻNE:
echo - Instalacja jest jednorazowa - nie musisz jej powtarzać
echo - Aplikacja będzie działać po restarcie komputera
echo - Upewnij się, że plik .env zawiera poprawny klucz API OpenAI
echo.
echo Aby uruchomić aplikację, użyj pliku: run.bat
echo.
pause
