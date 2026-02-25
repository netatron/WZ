# 📄 Ekstraktor Dokumentów WZ - Netatron

Aplikacja Streamlit do szybkiej ekstrakcji danych z dokumentów WZ (Wydanie Materiałów na Zewnątrz) przy użyciu GPT-5.2 Vision API.

## 🚀 Funkcje

- ⚡ **Szybkie przetwarzanie** - ≤3 sekundy na dokument
- 🔄 **Równoległe przetwarzanie** - do 30 dokumentów jednocześnie
- 🎯 **Wysoka dokładność** - GPT-5.2 Vision z optymalizacją
- 📊 **Eksport do CSV** - Format zgodny z Excel
- 🖼️ **Obsługa obrazów** - PNG, JPG, JPEG
- 🔒 **Instalacja jednorazowa** - Działa po restarcie komputera

## 📋 Wymagania

- Windows 10/11
- **Python 3.9+** (MUSI być zainstalowany PRZED uruchomieniem install.bat)
- Klucz API OpenAI z dostępem do GPT-5.2
- Połączenie z internetem

### ⚠️ Instalacja Pythona (wymagane przed instalacją aplikacji)

**Jeśli Python nie jest zainstalowany:**

1. Pobierz Python 3.9 lub nowszy ze strony: https://www.python.org/downloads/
2. **Podczas instalacji ZAZNACZ opcję:** ☑ "Add Python to PATH" (BARDZO WAŻNE!)
3. Po zainstalowaniu Pythona przejdź do instalacji aplikacji poniżej

## 🔧 Instalacja (dla klienta)

### Instalacja jednorazowa - szybka i trwała

1. **Upewnij się, że Python jest zainstalowany** (patrz wyżej)

2. **Pobierz wszystkie pliki aplikacji** do jednego folderu

3. **Uruchom `install.bat`** (kliknij dwukrotnie)
   - Skrypt automatycznie:
     - Sprawdzi czy Python jest zainstalowany
     - Utworzy środowisko wirtualne (venv)
     - Zainstaluje wszystkie zależności
     - Utworzy plik konfiguracyjny `.env`
   
3. **Skonfiguruj klucz API:**
   - Otwórz plik `.env` w notatniku
   - Wklej swój klucz API OpenAI:
   ```env
   OPENAI_API_KEY=twoj_klucz_api_tutaj
   ```

4. **Gotowe!** Instalacja jest trwała - nie musisz jej powtarzać po restarcie komputera

### Sprawdzanie instalacji

Uruchom `check_installation.bat` aby zweryfikować, czy wszystko jest poprawnie zainstalowane.

## ▶️ Uruchomienie

**Dla użytkownika końcowego:**

1. **Kliknij dwukrotnie `run.bat`**
   - Aplikacja uruchomi się automatycznie w tle
   - Przeglądarka otworzy się automatycznie
   - Terminal zniknie po uruchomieniu

2. **Aplikacja będzie dostępna pod adresem:** `http://localhost:8501`

**Uwaga:** Jeśli aplikacja już działa, `run.bat` po prostu otworzy przeglądarkę z istniejącą sesją.

### Pliki pomocnicze

- **`run.bat`** - Uruchamia aplikację (ukryty terminal, automatyczna przeglądarka)
- **`run_test.bat`** - Uruchamia aplikację w widocznym oknie (do debugowania)
- **`check_installation.bat`** - Sprawdza poprawność instalacji

## 📖 Użycie

1. **Prześlij dokumenty** - Wybierz obrazy dokumentów WZ (do 30 jednocześnie)
2. **Rozpocznij ekstrakcję** - Kliknij przycisk "Rozpocznij ekstrakcję"
3. **Przejrzyj wyniki** - Sprawdź wyekstrahowane dane w tabeli
4. **Pobierz CSV** - Zapisz wyniki do pliku CSV

## 📊 Ekstrahowane dane

- Numer WZ
- Data wystawienia
- Odbiorca
- Materiały z frakcjami (dynamiczne kolumny - tworzone automatycznie)
- Nazwy produktów (dynamiczne kolumny - tworzone automatycznie)
- Ilości i wartości netto/brutto

## 🏗️ Architektura

- `app.py` - Główna aplikacja Streamlit
- `wz_extractor.py` - Moduł ekstrakcji danych z użyciem GPT-5.2 Vision
- `data_processor.py` - Przetwarzanie danych do formatu CSV (dynamiczne kolumny)
- `config.py` - Konfiguracja aplikacji
- `install.bat` - Skrypt instalacyjny (jednorazowy)
- `run.bat` - Skrypt uruchomieniowy (dla użytkownika)
- `run_hidden.vbs` - Pomocniczy skrypt do ukrycia terminala
- `check_installation.bat` - Weryfikacja instalacji

## ⚙️ Optymalizacje wydajności

- Asynchroniczne przetwarzanie z semaforami
- Równoległe wywołania API (do 30 jednocześnie)
- Timeouty i obsługa błędów
- Structured JSON output dla szybkiego parsowania
- Optymalizacja promptów
- Optymalizacja obrazów (resize, kompresja) dla szybkości
- GPT-5.2 z niskim detail dla szybkości

## 🔄 Instalacja trwała

- **Środowisko wirtualne (venv)** jest tworzone lokalnie w folderze aplikacji
- **Nie wymaga ponownej instalacji** po restarcie komputera
- **Wszystkie zależności** są zapisane w venv i działają od razu
- **Plik .env** z kluczem API jest przechowywany lokalnie

## 📝 Licencja

Projekt prywatny - do użytku wewnętrznego.
