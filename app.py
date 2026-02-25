import streamlit as st
import asyncio
import pandas as pd
from PIL import Image
from io import BytesIO
import time
from pathlib import Path
import base64
import os
from datetime import datetime

from wz_extractor import WZExtractor
from data_processor import DataProcessor
from config import AVAILABLE_MODELS, OPENAI_API_KEY, GEMINI_API_KEY

# Set page config with favicon (MUST be first st command)
st.set_page_config(
    page_title="Ekstraktor WZ - Netatron",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for Netatron dark theme with premium animations
st.markdown("""
<style>
    /* Animated gradient background */
    .stApp {
        background: linear-gradient(-45deg, #0a0e1a, #0f1419, #0a0e1a, #050810);
        background-size: 400% 400%;
        animation: gradientShift 15s ease infinite;
    }
    
    @keyframes gradientShift {
        0% { background-position: 0% 50%; }
        50% { background-position: 100% 50%; }
        100% { background-position: 0% 50%; }
    }
    
    /* Main container styling */
    .main .block-container {
        background: rgba(20, 25, 40, 0.95);
        backdrop-filter: blur(10px);
        border-radius: 20px;
        padding: 2rem;
        box-shadow: 0 20px 60px rgba(0, 0, 0, 0.8), 0 0 40px rgba(0, 168, 255, 0.1);
        margin-top: 2rem;
        margin-bottom: 2rem;
        border: 1px solid rgba(0, 168, 255, 0.2);
    }
    
    /* Title styling */
    h1 {
        background: linear-gradient(135deg, #00a8ff 0%, #00e5ff 50%, #00ffc4 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        font-weight: 700;
        font-size: 2.5rem;
    }
    
    /* Text color */
    .main {
        color: #e0e0e0;
    }
    
    .main p, .main div, .main span, .main h1, .main h2, .main h3 {
        color: #e0e0e0;
    }
    
    /* Button styling */
    .stButton > button {
        background: linear-gradient(135deg, #00a8ff 0%, #00e5ff 50%, #00ffc4 100%);
        color: #0a0e1a;
        border: none;
        border-radius: 10px;
        font-weight: 600;
        transition: all 0.3s ease;
    }
    
    .stButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 20px rgba(0, 229, 255, 0.5);
    }
    
    /* Info boxes */
    .stInfo {
        background: rgba(0, 168, 255, 0.1);
        border-left: 4px solid #00a8ff;
        color: #e0e0e0;
    }
    
    .stSuccess {
        background: rgba(76, 175, 80, 0.15);
        border-left: 4px solid #4caf50;
        color: #e0e0e0;
    }
    
    .stError {
        background: rgba(244, 67, 54, 0.15);
        border-left: 4px solid #f44336;
        color: #e0e0e0;
    }
    
    /* Enhanced File Uploader - Drag & Drop */
    [data-testid="stFileUploader"] {
        background: rgba(15, 20, 35, 0.6);
        backdrop-filter: blur(5px);
        border: 3px dashed #00a8ff;
        border-radius: 15px;
        padding: 2rem;
        transition: all 0.3s ease;
        position: relative;
    }
    
    [data-testid="stFileUploader"]:hover {
        border-color: #00e5ff;
        background: rgba(15, 20, 35, 0.8);
        box-shadow: 0 0 30px rgba(0, 168, 255, 0.3);
    }
    
    /* Drag over state */
    .drag-over {
        border-color: #00ffc4 !important;
        background: rgba(0, 255, 196, 0.1) !important;
        box-shadow: 0 0 40px rgba(0, 255, 196, 0.5) !important;
    }
    
    /* File uploader text styling */
    [data-testid="stFileUploader"] > div > div > div {
        color: #e0e0e0 !important;
    }
    
    /* Make upload area more visible */
    [data-testid="stFileUploader"] > div {
        min-height: 150px;
        display: flex;
        align-items: center;
        justify-content: center;
    }
</style>

<script>
(function() {
    // Wait for DOM to be ready
    function initDragDrop() {
        const fileUploader = document.querySelector('[data-testid="stFileUploader"]');
        if (!fileUploader) {
            setTimeout(initDragDrop, 100);
            return;
        }
        
        // Prevent default drag behaviors
        ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
            fileUploader.addEventListener(eventName, preventDefaults, false);
            document.body.addEventListener(eventName, preventDefaults, false);
        });
        
        function preventDefaults(e) {
            e.preventDefault();
            e.stopPropagation();
        }
        
        // Highlight drop area when item is dragged over it
        ['dragenter', 'dragover'].forEach(eventName => {
            fileUploader.addEventListener(eventName, highlight, false);
        });
        
        ['dragleave', 'drop'].forEach(eventName => {
            fileUploader.addEventListener(eventName, unhighlight, false);
        });
        
        function highlight(e) {
            fileUploader.classList.add('drag-over');
        }
        
        function unhighlight(e) {
            fileUploader.classList.remove('drag-over');
        }
    }
    
    // Initialize when page loads
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initDragDrop);
    } else {
        initDragDrop();
    }
})();
</script>
""", unsafe_allow_html=True)

# Netatron logo in bottom right corner (if exists)
if os.path.exists("netatron logo.png"):
    with open("netatron logo.png", "rb") as f:
        logo_data = base64.b64encode(f.read()).decode()
    st.markdown(f"""
    <div style="position: fixed; bottom: 20px; right: 20px; z-index: 999; opacity: 0.7; transition: opacity 0.3s;">
        <img src="data:image/png;base64,{logo_data}" style="width: 80px; height: auto;" onmouseover="this.style.opacity='1'" onmouseout="this.style.opacity='0.7'">
    </div>
    """, unsafe_allow_html=True)

st.title("🔧 Ekstraktor Dokumentów WZ")
st.markdown("**Szybka ekstrakcja danych z dokumentów WZ przy użyciu AI Vision**")

# Sidebar z konfiguracją
with st.sidebar:
    st.markdown("### ⚙️ Konfiguracja")
    
    # Wybór modelu
    available_model_keys = []
    model_display_names = []
    
    for key, config in AVAILABLE_MODELS.items():
        required_key = config["requires_key"]
        # Sprawdź czy klucz API jest dostępny
        if required_key == "OPENAI_API_KEY" and OPENAI_API_KEY:
            available_model_keys.append(key)
            model_display_names.append(f"{config['name']} (OpenAI)")
        elif required_key == "GEMINI_API_KEY" and GEMINI_API_KEY:
            available_model_keys.append(key)
            model_display_names.append(f"{config['name']} (Google)")
    
    if not available_model_keys:
        st.error("❌ Brak dostępnych modeli. Skonfiguruj klucze API w pliku .env")
        st.info("💡 Wymagane klucze:\n- OPENAI_API_KEY (dla GPT-5.2 Vision)\n- GEMINI_API_KEY (dla Gemini 3.0 Pro)")
        st.stop()
    
    # Wybór modelu
    if "selected_model" not in st.session_state:
        st.session_state.selected_model = available_model_keys[0]
    
    selected_index = available_model_keys.index(st.session_state.selected_model) if st.session_state.selected_model in available_model_keys else 0
    
    selected_model = st.selectbox(
        "🤖 Wybierz model AI:",
        options=available_model_keys,
        index=selected_index,
        format_func=lambda x: AVAILABLE_MODELS[x]["name"],
        help="Wybierz model AI do ekstrakcji danych z dokumentów"
    )
    
    # Jeśli model się zmienił, zresetuj extractor
    if st.session_state.selected_model != selected_model:
        st.session_state.selected_model = selected_model
        if "extractor" in st.session_state:
            del st.session_state.extractor
    
    st.info("**Limit:** ≤3s na dokument\n**Pojemność:** do 30 dokumentów jednocześnie")

# Zakładki aplikacji
tab1, tab2 = st.tabs(["📄 Ekstrakcja", "📊 Wyniki"])

# Inicjalizacja sesji
if "extractor" not in st.session_state:
    try:
        st.session_state.extractor = WZExtractor(model_name=st.session_state.selected_model)
    except ValueError as e:
        st.error(f"❌ Błąd konfiguracji: {e}")
        required_key = AVAILABLE_MODELS[st.session_state.selected_model]["requires_key"]
        if required_key == "OPENAI_API_KEY":
            st.info("💡 Utwórz plik `.env` w katalogu głównym i dodaj: `OPENAI_API_KEY=twoj_klucz_api`")
        elif required_key == "GEMINI_API_KEY":
            st.info("💡 Utwórz plik `.env` w katalogu głównym i dodaj: `GEMINI_API_KEY=twoj_klucz_api`")
        st.stop()

if "results" not in st.session_state:
    st.session_state.results = []
if "df" not in st.session_state:
    st.session_state.df = None
if "uploaded_files_key" not in st.session_state:
    st.session_state.uploaded_files_key = 0

# Funkcja do zapisywania wyników do CSV
def save_results_to_csv(df: pd.DataFrame, results_dir: str = "wyniki") -> str:
    """Zapisuje DataFrame do CSV w katalogu wyniki z timestampem"""
    # Utwórz katalog jeśli nie istnieje
    Path(results_dir).mkdir(exist_ok=True)
    
    # Generuj nazwę pliku z timestampem
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"wz_export_{timestamp}.csv"
    filepath = Path(results_dir) / filename
    
    # Zapisz do CSV
    df.to_csv(filepath, index=False, sep=";", decimal=",", encoding="utf-8-sig")
    
    return str(filepath)

# Funkcja do wczytywania wyników z CSV
def load_results_from_csv(filepath: str) -> pd.DataFrame:
    """Wczytuje DataFrame z pliku CSV"""
    try:
        df = pd.read_csv(filepath, sep=";", decimal=",", encoding="utf-8-sig")
        return df
    except Exception as e:
        st.error(f"Błąd przy wczytywaniu pliku: {e}")
        return pd.DataFrame()

# Funkcja do listowania dostępnych plików wyników
def list_result_files(results_dir: str = "wyniki") -> list:
    """Zwraca listę dostępnych plików CSV w katalogu wyniki"""
    results_path = Path(results_dir)
    if not results_path.exists():
        return []
    
    csv_files = sorted(results_path.glob("wz_export_*.csv"), reverse=True)
    return [str(f) for f in csv_files]


# ZAKŁADKA 1: EKSTRAKCJA
with tab1:
    # Przycisk "Nowa ekstrakcja" - wyczyść wyniki i zdjęcia
    if st.session_state.results or st.session_state.df is not None:
        col1, col2 = st.columns([1, 4])
        with col1:
            if st.button("🔄 Nowa ekstrakcja", type="secondary", use_container_width=True, key="new_extraction_btn"):
                # Wyczyść wszystkie dane
                st.session_state.results = []
                st.session_state.df = None
                st.session_state.uploaded_files_key += 1  # Zwiększ klucz, aby zresetować file_uploader
                st.rerun()
    
    # Upload plików na głównej stronie
    st.markdown("---")
    st.markdown("### 📤 Upload dokumentów")
    st.markdown("**Przeciągnij i upuść pliki tutaj lub kliknij, aby wybrać**")
    uploaded_files = st.file_uploader(
        "Wybierz obrazy dokumentów WZ",
        type=["png", "jpg", "jpeg"],
        accept_multiple_files=True,
        key=f"file_uploader_{st.session_state.uploaded_files_key}",
        help="Możesz przesłać do 30 dokumentów jednocześnie. Przeciągnij pliki bezpośrednio do tego obszaru."
    )
    
    if uploaded_files and len(uploaded_files) > 30:
        st.warning(f"⚠️ Przesłano {len(uploaded_files)} dokumentów. Zalecane maksimum to 30.")
    
    # Główny obszar
    if uploaded_files:
        st.subheader(f"📋 Przesłano {len(uploaded_files)} dokument(ów)")
        
        # Podgląd przesłanych obrazów
        if len(uploaded_files) <= 10:
            cols = st.columns(min(len(uploaded_files), 5))
            for idx, file in enumerate(uploaded_files[:10]):
                with cols[idx % 5]:
                    st.image(file, use_container_width=True)
                    st.caption(f"Doc {idx+1}")
        else:
            st.info(f"📸 Wyświetlanie pierwszych 10 z {len(uploaded_files)} dokumentów")
            cols = st.columns(5)
            for idx, file in enumerate(uploaded_files[:10]):
                with cols[idx % 5]:
                    st.image(file, use_container_width=True)
                    st.caption(f"Doc {idx+1}")
        
        # Przycisk przetwarzania
        if st.button("🚀 Rozpocznij ekstrakcję", type="primary", use_container_width=True):
            with st.spinner("Przetwarzanie dokumentów..."):
                start_time = time.time()
                
                # Konwersja do PIL Images
                images = []
                for file in uploaded_files:
                    try:
                        image = Image.open(BytesIO(file.read()))
                        images.append(image)
                    except Exception as e:
                        st.warning(f"Błąd przy otwieraniu pliku {file.name}: {e}")
                
                if not images:
                    st.error("Nie udało się załadować żadnych obrazów.")
                    st.stop()
                
                # Asynchroniczne przetwarzanie
                try:
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
                    results = loop.run_until_complete(
                        st.session_state.extractor.extract_batch(images=images)
                    )
                    loop.close()
                except Exception as e:
                    st.error(f"Błąd podczas przetwarzania: {e}")
                    st.stop()
                
                processing_time = time.time() - start_time
                
                # Przetwarzanie wyników
                processor = DataProcessor()
                df = processor.process_extracted_data(results)
                
                st.session_state.results = results
                st.session_state.df = df
                
                # Automatyczne zapisywanie wyników do CSV
                if not df.empty:
                    try:
                        saved_path = save_results_to_csv(df)
                        st.session_state.last_saved_file = saved_path
                        st.success(f"💾 Wyniki zapisane: {Path(saved_path).name}")
                    except Exception as e:
                        st.warning(f"⚠️ Nie udało się zapisać wyników: {e}")
                
                # Statystyki
                success_count = sum(1 for r in results if r.get("status") == "success")
                error_count = len(results) - success_count
                avg_time = processing_time / len(images) if images else 0
                
                if success_count > 0:
                    st.success(f"✅ Przetworzono {success_count}/{len(images)} dokumentów pomyślnie")
                if error_count > 0:
                    st.warning(f"⚠️ {error_count} dokumentów zakończyło się błędem")
                
                st.info(f"⏱️ Czas całkowity: {processing_time:.2f}s | Średnio: {avg_time:.2f}s/dokument")
                
                # Sprawdź czy średni czas jest poniżej 3 sekund
                if avg_time <= 3.0:
                    st.success(f"🎯 Cel wydajności osiągnięty! ({avg_time:.2f}s ≤ 3s)")
                else:
                    st.warning(f"⚠️ Średni czas przetwarzania przekracza cel ({avg_time:.2f}s > 3s)")

    # Wyświetlanie wyników
    if st.session_state.df is not None and not st.session_state.df.empty:
        st.subheader("📊 Wyniki ekstrakcji")
        
        # Tabela danych
        st.dataframe(
            st.session_state.df,
            use_container_width=True,
            hide_index=True
        )
        
        # Statystyki szczegółowe
        with st.expander("📈 Szczegóły przetwarzania"):
            stats_data = []
            for i, r in enumerate(st.session_state.results):
                status = r.get("status", "unknown")
                error_msg = r.get("error", "")
                
                stats_data.append({
                    "Dokument": f"Doc {i+1}",
                    "Status": "✅ Sukces" if status == "success" else f"❌ {status.upper()}",
                    "Czas (s)": f"{r.get('czas_przetwarzania', 0):.2f}",
                    "Numer WZ": r.get("numer_wz", "N/A"),
                    "Data": r.get("data_wystawienia", "N/A"),
                    "Materiały": len(r.get("materiały", [])),
                    "Błąd": error_msg[:50] + "..." if len(error_msg) > 50 else error_msg if error_msg else "-"
                })
            
            stats_df = pd.DataFrame(stats_data)
            st.dataframe(stats_df, use_container_width=True)
            
            # Wyświetl surowe dane dla debugowania
            with st.expander("🔍 Debug - Surowe dane z API"):
                for i, r in enumerate(st.session_state.results):
                    st.subheader(f"Dokument {i+1}")
                    st.json(r)
            
            # Wyświetl szczegóły błędów jeśli są
            errors = [(i, r) for i, r in enumerate(st.session_state.results) if r.get("status") != "success"]
            if errors:
                st.error("🔍 Szczegóły błędów:")
                for doc_idx, err in errors:
                    with st.expander(f"Błąd w dokumencie {doc_idx + 1}"):
                        st.code(f"Status: {err.get('status', 'unknown')}\nBłąd: {err.get('error', 'Nieznany błąd')}\nCzas: {err.get('czas_przetwarzania', 0):.2f}s")
                        if "raw_response" in err:
                            st.text("Raw response:")
                            st.code(err["raw_response"])
        
        # Eksport do CSV
        csv = st.session_state.df.to_csv(index=False, sep=";", decimal=",")
        st.download_button(
            label="💾 Pobierz CSV",
            data=csv,
            file_name=f"wz_export_{time.strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv",
            use_container_width=True
        )
    elif st.session_state.df is not None and st.session_state.df.empty:
        st.warning("⚠️ Brak danych do wyświetlenia. Sprawdź szczegóły przetwarzania poniżej.")
        
        # Wyświetl szczegóły przetwarzania nawet gdy brak danych
        if st.session_state.results:
            with st.expander("📈 Szczegóły przetwarzania"):
                stats_data = []
                for i, r in enumerate(st.session_state.results):
                    status = r.get("status", "unknown")
                    error_msg = r.get("error", "")
                    
                    stats_data.append({
                        "Dokument": f"Doc {i+1}",
                        "Status": "✅ Sukces" if status == "success" else f"❌ {status.upper()}",
                        "Czas (s)": f"{r.get('czas_przetwarzania', 0):.2f}",
                        "Numer WZ": r.get("numer_wz", "N/A"),
                        "Data": r.get("data_wystawienia", "N/A"),
                        "Materiały": len(r.get("materiały", [])),
                        "Błąd": error_msg[:50] + "..." if len(error_msg) > 50 else error_msg if error_msg else "-"
                    })
                
                stats_df = pd.DataFrame(stats_data)
                st.dataframe(stats_df, use_container_width=True)
                
                # Wyświetl surowe dane dla debugowania
                with st.expander("🔍 Debug - Surowe dane z API"):
                    for i, r in enumerate(st.session_state.results):
                        st.subheader(f"Dokument {i+1}")
                        st.json(r)
                
                # Wyświetl szczegóły błędów jeśli są
                errors = [(i, r) for i, r in enumerate(st.session_state.results) if r.get("status") != "success"]
                if errors:
                    st.error("🔍 Szczegóły błędów:")
                    for doc_idx, err in errors:
                        with st.expander(f"Błąd w dokumencie {doc_idx + 1}"):
                            st.code(f"Status: {err.get('status', 'unknown')}\nBłąd: {err.get('error', 'Nieznany błąd')}\nCzas: {err.get('czas_przetwarzania', 0):.2f}s")
                            if "raw_response" in err:
                                st.text("Raw response:")
                                st.code(err["raw_response"])
                            # Wyświetl pełne dane błędów
                            st.text("Pełne dane błędu:")
                            st.json(err)

    # Instrukcje
    with st.expander("ℹ️ Instrukcje"):
        st.markdown("""
    ### Jak używać:
    1. **Skonfiguruj API Key** - Utwórz plik `.env` w katalogu głównym i dodaj: `OPENAI_API_KEY=twoj_klucz`
    2. **Prześlij dokumenty** - Wybierz obrazy dokumentów WZ (PNG/JPG)
    3. **Rozpocznij ekstrakcję** - Kliknij przycisk "Rozpocznij ekstrakcję"
    4. **Przejrzyj wyniki** - Sprawdź wyekstrahowane dane w tabeli
    5. **Pobierz CSV** - Zapisz wyniki do pliku CSV
    
    ### Ekstrahowane dane:
    - Numer WZ
    - Data wystawienia
    - Odbiorca
    - Materiały z frakcjami (dynamiczne kolumny)
    - Ilości i wartości netto/brutto
    
    ### Wydajność:
    - ⚡ ≤3 sekundy na dokument
    - 🔄 Do 30 dokumentów równolegle
    - 🎯 Wysoka dokładność dzięki GPT-5.2 Vision
    
    ### Wymagania:
    - Klucz API OpenAI z dostępem do GPT-5.2
    - Połączenie z internetem
    """)

# ZAKŁADKA 2: WYNIKI
with tab2:
    st.markdown("### 📊 Przeglądanie i edycja wyników")
    st.markdown("Wybierz plik z wynikami do przeglądania i edycji")
    
    # Lista dostępnych plików
    result_files = list_result_files()
    
    if not result_files:
        st.info("📁 Brak zapisanych wyników. Wykonaj ekstrakcję w zakładce 'Ekstrakcja', aby utworzyć pliki wyników.")
    else:
        # Wybór pliku
        file_options = {Path(f).name: f for f in result_files}
        selected_file_name = st.selectbox(
            "Wybierz plik wyników:",
            options=list(file_options.keys()),
            index=0,
            help="Wybierz plik CSV z wynikami do przeglądania i edycji"
        )
        
        if selected_file_name:
            selected_file_path = file_options[selected_file_name]
            
            # Wczytaj dane
            df_loaded = load_results_from_csv(selected_file_path)
            
            if not df_loaded.empty:
                st.success(f"✅ Wczytano {len(df_loaded)} wierszy z pliku: {selected_file_name}")
                
                # Wyświetl informacje o pliku
                file_stat = Path(selected_file_path).stat()
                file_date = datetime.fromtimestamp(file_stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
                st.caption(f"📅 Data utworzenia: {file_date} | Rozmiar: {file_stat.st_size} bajtów")
                
                # Edytowalna tabela danych
                st.markdown("---")
                st.markdown("### ✏️ Edycja danych")
                st.info("💡 Możesz edytować wartości bezpośrednio w tabeli. Po wprowadzeniu zmian kliknij 'Zapisz zmiany' aby nadpisać plik.")
                
                # Użyj st.data_editor dla edycji
                edited_df = st.data_editor(
                    df_loaded,
                    use_container_width=True,
                    hide_index=True,
                    num_rows="dynamic",
                    key=f"editor_{selected_file_name}"
                )
                
                # Przyciski akcji
                col1, col2, col3 = st.columns([1, 1, 2])
                
                with col1:
                    if st.button("💾 Zapisz zmiany", type="primary", use_container_width=True, key=f"save_{selected_file_name}"):
                        try:
                            # Nadpisz plik
                            edited_df.to_csv(selected_file_path, index=False, sep=";", decimal=",", encoding="utf-8-sig")
                            st.success(f"✅ Zmiany zapisane w pliku: {selected_file_name}")
                            st.rerun()
                        except Exception as e:
                            st.error(f"❌ Błąd przy zapisywaniu: {e}")
                
                with col2:
                    # Pobierz edytowany plik
                    csv_edited = edited_df.to_csv(index=False, sep=";", decimal=",")
                    st.download_button(
                        label="📥 Pobierz edytowany CSV",
                        data=csv_edited,
                        file_name=selected_file_name,
                        mime="text/csv",
                        use_container_width=True,
                        key=f"download_{selected_file_name}"
                    )
                
                with col3:
                    if st.button("🗑️ Usuń plik", type="secondary", use_container_width=True, key=f"delete_{selected_file_name}"):
                        try:
                            os.remove(selected_file_path)
                            st.success(f"✅ Plik {selected_file_name} został usunięty")
                            st.rerun()
                        except Exception as e:
                            st.error(f"❌ Błąd przy usuwaniu: {e}")
                
                # Statystyki pliku
                with st.expander("📈 Statystyki pliku"):
                    st.write(f"**Liczba wierszy:** {len(edited_df)}")
                    st.write(f"**Liczba kolumn:** {len(edited_df.columns)}")
                    st.write(f"**Kolumny:** {', '.join(edited_df.columns.tolist()[:10])}{'...' if len(edited_df.columns) > 10 else ''}")
                    
                    # Sprawdź czy są wiersze sumujące
                    suma_rows = edited_df[edited_df.iloc[:, 1].astype(str).str.contains("SUMA|Wartość", case=False, na=False)]
                    if not suma_rows.empty:
                        st.write(f"**Wiersze sumujące:** {len(suma_rows)}")
            else:
                st.warning(f"⚠️ Nie udało się wczytać danych z pliku: {selected_file_name}")
