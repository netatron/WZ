@echo off
chcp 65001 >nul 2>&1
setlocal enabledelayedexpansion

:: Przejdź do katalogu skryptu
cd /d "%~dp0"

:: Sprawdź czy środowisko wirtualne istnieje
if not exist venv (
    echo BŁĄD: Środowisko wirtualne nie istnieje!
    echo Uruchom najpierw install.bat
    pause
    exit /b 1
)

:: Sprawdź czy Python jest zainstalowany
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo BŁĄD: Python nie jest zainstalowany!
    echo Uruchom najpierw install.bat
    pause
    exit /b 1
)

:: Użyj pełnej ścieżki do katalogu
set "APP_DIR=%~dp0"
set "PYTHON_EXE=%APP_DIR%venv\Scripts\python.exe"
set "APP_FILE=%APP_DIR%app.py"

:: Sprawdź czy Python z venv istnieje
if not exist "%PYTHON_EXE%" (
    echo BŁĄD: Python w venv nie istnieje!
    echo Uruchom najpierw install.bat
    pause
    exit /b 1
)

:: Sprawdź czy port 8501 jest zajęty (Streamlit już działa)
netstat -ano | findstr ":8501" | findstr "LISTENING" >nul 2>&1
if %errorlevel% equ 0 (
    echo Streamlit już działa na porcie 8501
    start "" "http://localhost:8501"
    pause
    exit /b 0
)

:: Uruchom Streamlit (widoczne okno dla testów)
echo Uruchamianie Streamlit...
echo Python: "%PYTHON_EXE%"
echo App: "%APP_FILE%"
echo.
"%PYTHON_EXE%" -m streamlit run "%APP_FILE%" --server.port 8501

pause
