@echo off
chcp 65001 >nul 2>&1
setlocal enabledelayedexpansion

:: Przejdź do katalogu skryptu
cd /d "%~dp0"

:: Ukryj okno (jeśli uruchomione przez VBS)
if not "%1"=="hidden" (
    :: Uruchom siebie w ukrytym trybie przez VBS
    if exist "%~dp0run_hidden.vbs" (
        cscript //nologo "%~dp0run_hidden.vbs"
        exit
    )
    :: Jeśli VBS nie istnieje, użyj PowerShell do ukrycia
    powershell -WindowStyle Hidden -Command "& {cd '%~dp0'; cmd /c run.bat hidden}"
    exit
)

:: Sprawdź czy środowisko wirtualne istnieje
if not exist venv (
    powershell -Command "[System.Windows.Forms.MessageBox]::Show('Środowisko wirtualne nie istnieje!`n`nUruchom najpierw install.bat aby zainstalować aplikację.`n`nInstalacja jest jednorazowa i trwała.', 'Brak instalacji', 'OK', 'Warning')"
    timeout /t 3 >nul
    exit /b 1
)

:: Sprawdź czy Python jest zainstalowany
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo BŁĄD: Python nie jest zainstalowany!
    echo Uruchom najpierw install.bat
    timeout /t 3 >nul
    exit /b 1
)

:: Aktywuj środowisko wirtualne
call venv\Scripts\activate.bat

:: Sprawdź czy port 8501 jest zajęty (Streamlit już działa)
netstat -ano | findstr ":8501" | findstr "LISTENING" >nul 2>&1
if %errorlevel% equ 0 (
    powershell -Command "Start-Process 'http://localhost:8501'"
    exit /b 0
)

:: Uruchom Streamlit w tle (ukryty terminal) - użyj bezpośrednio Pythona z venv
:: Użyj pełnej ścieżki do katalogu
set "APP_DIR=%~dp0"
set "PYTHON_EXE=%APP_DIR%venv\Scripts\python.exe"
set "APP_FILE=%APP_DIR%app.py"

:: Sprawdź czy Python z venv istnieje
if not exist "%PYTHON_EXE%" (
    powershell -Command "[System.Windows.Forms.MessageBox]::Show('Python w venv nie istnieje!`n`nUruchom najpierw install.bat aby zainstalować aplikację.`n`nInstalacja jest jednorazowa i trwała.', 'Brak instalacji', 'OK', 'Warning')"
    timeout /t 3 >nul
    exit /b 1
)

:: Sprawdź czy Streamlit jest zainstalowany w venv
"%PYTHON_EXE%" -c "import streamlit" >nul 2>&1
if %errorlevel% neq 0 (
    powershell -Command "[System.Windows.Forms.MessageBox]::Show('Streamlit nie jest zainstalowany w venv!`n`nUruchom install.bat aby zainstalować zależności.`n`nInstalacja jest jednorazowa i trwała.', 'Brak zależności', 'OK', 'Warning')"
    timeout /t 3 >nul
    exit /b 1
)

:: Uruchom Streamlit w tle - utwórz pomocniczy plik bat
set "LOG_FILE=%APP_DIR%streamlit_output.log"
set "ERR_FILE=%APP_DIR%streamlit_error.log"
set "STREAMLIT_BAT=%APP_DIR%_run_streamlit_temp.bat"

:: Utwórz pomocniczy plik bat do uruchomienia Streamlit (podobnie jak w run_test.bat)
(
    echo @echo off
    echo cd /d "%APP_DIR%"
    echo "%PYTHON_EXE%" -m streamlit run "%APP_FILE%" --server.headless true --server.port 8501 --server.address localhost
) > "%STREAMLIT_BAT%"

:: Uruchom pomocniczy plik w tle (minimalizowane okno)
start /MIN "" cmd /c "%STREAMLIT_BAT% > \"%LOG_FILE%\" 2> \"%ERR_FILE%\""

:: Poczekaj na uruchomienie serwera - zwiększony czas na start
timeout /t 5 >nul

:: Sprawdź czy serwer się uruchomił (maksymalnie 15 sekund)
set /a counter=0
:wait_loop
netstat -ano | findstr ":8501" | findstr "LISTENING" >nul 2>&1
if %errorlevel% equ 0 (
    goto open_browser
)
set /a counter+=1
if %counter% geq 15 (
    :: Jeśli nie uruchomił się po 15 sekundach, pokaż komunikat błędu
    :: Sprawdź logi i pokaż komunikat błędu
    set "LOG_INFO="
    if exist "%LOG_FILE%" set "LOG_INFO=streamlit_output.log"
    if exist "%ERR_FILE%" (
        if defined LOG_INFO (
            set "LOG_INFO=%LOG_INFO% i streamlit_error.log"
        ) else (
            set "LOG_INFO=streamlit_error.log"
        )
    )
    if defined LOG_INFO (
        powershell -Command "[System.Windows.Forms.MessageBox]::Show('Streamlit nie uruchomił się po 15 sekundach.`nSprawdź pliki: %LOG_INFO%`n`nUruchom run_test.bat aby zobaczyć szczegóły błędów.', 'Błąd uruchamiania', 'OK', 'Error')"
    ) else (
        powershell -Command "[System.Windows.Forms.MessageBox]::Show('Streamlit nie uruchomił się.`nUpewnij się, że venv jest poprawnie zainstalowany.`nUruchom najpierw install.bat`n`nUruchom run_test.bat aby zobaczyć szczegóły błędów.', 'Błąd uruchamiania', 'OK', 'Error')"
    )
    goto open_browser
)
timeout /t 1 >nul
goto wait_loop

:open_browser
:: Otwórz przeglądarkę - użyj PowerShell aby działało nawet w ukrytym procesie
powershell -Command "Start-Process 'http://localhost:8501'"

:: Zamknij terminal natychmiast (ukryty proces Streamlit nadal działa w tle)
exit
