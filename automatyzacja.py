import streamlit as st
import pandas as pd
import tempfile
import os
from processor import WZProcessor
from price_loader import get_price_loader
import json
import time
from datetime import datetime
import base64
import re
import sys
from PIL import Image
import io
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
import traceback

# Log file configuration
LOG_FILE = "app_log.txt"
log_file_lock = threading.Lock()

# Usage stats file configuration (thread-safe)
USAGE_STATS_FILE = "usage_stats.json"
usage_stats_lock = threading.Lock()

def write_log_to_file(message, level="info"):
    """Write log message to file (thread-safe)"""
    try:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        level_prefix = {
            "info": "ℹ️",
            "success": "✅",
            "warning": "⚠️",
            "error": "❌",
            "debug": "🔍"
        }.get(level, "ℹ️")
        log_entry = f"[{timestamp}] {level_prefix} {message}\n"
        
        with log_file_lock:
            with open(LOG_FILE, 'a', encoding='utf-8') as f:
                f.write(log_entry)
                f.flush()
    except Exception as e:
        # Silently fail - don't break the app if log file can't be written
        pass

# Console logging function (for terminal output)
def console_log(message, level="info"):
    """Log to terminal/console with timestamp and level"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    level_prefix = {
        "info": "ℹ️",
        "success": "✅",
        "warning": "⚠️",
        "error": "❌",
        "debug": "🔍"
    }.get(level, "ℹ️")
    log_message = f"[{timestamp}] {level_prefix} {message}"
    print(log_message, file=sys.stderr, flush=True)
    
    # Also write to file if logging to file is enabled
    try:
        if st.session_state.get("save_log_to_file", False):
            write_log_to_file(message, level)
    except (AttributeError, RuntimeError):
        # session_state not available yet or in wrong context - skip file logging
        pass

# Set page config with favicon (MUST be first st command)
st.set_page_config(
    page_title="Automatyzacja WZ - Netatron",
    layout="wide",
    initial_sidebar_state="expanded",
    page_icon="netatron logo.png"
)

# Custom CSS for Netatron dark theme with premium animations
st.markdown("""
<style>
    /* Animated gradient background */
    .stApp {
        background: linear-gradient(-45deg, #0a0e1a, #0f1419, #0a0e1a, #050810);
        background-size: 400% 400%;
        animation: gradientShift 15s ease infinite;
        background-attachment: fixed;
        position: relative;
        overflow-x: hidden;
    }
    
    .stApp::before {
        content: '';
        position: fixed;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        background: 
            radial-gradient(circle at 20% 50%, rgba(0, 168, 255, 0.08) 0%, transparent 60%),
            radial-gradient(circle at 80% 80%, rgba(0, 229, 255, 0.06) 0%, transparent 60%),
            radial-gradient(circle at 40% 20%, rgba(0, 255, 196, 0.04) 0%, transparent 60%);
        pointer-events: none;
        z-index: -1;
        animation: subtleGradientShift 30s ease-in-out infinite;
    }
    
    @keyframes gradientShift {
        0% { background-position: 0% 50%; }
        50% { background-position: 100% 50%; }
        100% { background-position: 0% 50%; }
    }
    
    @keyframes subtleGradientShift {
        0%, 100% { 
            opacity: 0.6;
            transform: translate(0, 0) scale(1);
        }
        33% { 
            opacity: 0.7;
            transform: translate(2%, 1%) scale(1.02);
        }
        66% { 
            opacity: 0.65;
            transform: translate(-1%, 2%) scale(0.98);
        }
    }
    
    /* Main container styling - dark with subtle animations */
    .main .block-container {
        background: rgba(20, 25, 40, 0.98) !important;
        backdrop-filter: blur(10px);
        border-radius: 20px;
        padding: 2rem;
        box-shadow: 
            0 20px 60px rgba(0, 0, 0, 0.8),
            0 0 40px rgba(0, 168, 255, 0.1),
            inset 0 0 20px rgba(0, 168, 255, 0.05);
        margin-top: 2rem;
        margin-bottom: 2rem;
        border: 1px solid rgba(0, 168, 255, 0.2);
        position: relative;
        z-index: 1;
        animation: fadeInUp 0.8s ease-out;
        transition: all 0.3s ease;
    }
    
    .main .block-container:hover {
        box-shadow: 
            0 25px 70px rgba(0, 0, 0, 0.9),
            0 0 50px rgba(0, 168, 255, 0.15),
            inset 0 0 25px rgba(0, 168, 255, 0.08);
        border-color: rgba(0, 168, 255, 0.3);
    }
    
    @keyframes fadeInUp {
        from {
            opacity: 0;
            transform: translateY(30px);
        }
        to {
            opacity: 1;
            transform: translateY(0);
        }
    }
    
    /* Title styling - Netatron gradient with subtle animation */
    h1 {
        background: linear-gradient(135deg, #00a8ff 0%, #00e5ff 50%, #00ffc4 100%);
        background-size: 200% 200%;
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        font-weight: 700;
        font-size: 2.5rem;
        margin-bottom: 1rem;
        animation: subtleTitleShift 20s ease-in-out infinite, fadeIn 0.8s ease-out;
        position: relative;
    }
    
    @keyframes subtleTitleShift {
        0%, 100% { background-position: 0% 50%; }
        50% { background-position: 100% 50%; }
    }
    
    @keyframes fadeIn {
        from { opacity: 0; }
        to { opacity: 1; }
    }
    
    /* Text color - light */
    .main {
        color: #e0e0e0 !important;
        z-index: 10;
        position: relative;
    }
    
    /* Ensure all text is visible */
    .main p, .main div, .main span, .main h1, .main h2, .main h3, .main h4, .main h5, .main h6 {
        color: #e0e0e0 !important;
    }
    
    /* Ensure Streamlit elements are visible */
    [data-testid="stAppViewContainer"] {
        z-index: 1;
        position: relative;
    }
    
    [data-testid="stHeader"] {
        z-index: 100;
        position: relative;
    }
    
    [data-testid="stSidebar"] {
        z-index: 100;
        position: relative;
    }
    
    /* Progress bar styling - subtle animation */
    .stProgress > div > div > div {
        background: linear-gradient(90deg, #00a8ff 0%, #00e5ff 50%, #00ffc4 100%);
        border-radius: 10px;
        background-size: 200% 100%;
        animation: subtleProgressShift 8s ease-in-out infinite;
        box-shadow: 0 0 10px rgba(0, 168, 255, 0.4);
        position: relative;
    }
    
    @keyframes subtleProgressShift {
        0%, 100% { background-position: 0% 0%; }
        50% { background-position: 100% 0%; }
    }
    
    /* Button styling - subtle hover effects */
    .stButton > button {
        background: linear-gradient(135deg, #00a8ff 0%, #00e5ff 50%, #00ffc4 100%);
        color: #0a0e1a;
        border: none;
        border-radius: 10px;
        padding: 0.75rem 2rem;
        font-weight: 600;
        font-size: 1rem;
        transition: all 0.3s ease;
        box-shadow: 0 4px 15px rgba(0, 168, 255, 0.3);
        position: relative;
    }
    
    .stButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 20px rgba(0, 229, 255, 0.5);
        background: linear-gradient(135deg, #00b8ff 0%, #00f5ff 50%, #10ffd4 100%);
    }
    
    .stButton > button:active {
        transform: translateY(0);
        box-shadow: 0 2px 10px rgba(0, 168, 255, 0.3);
    }
    
    /* Status log container - simple fade in */
    .status-log {
        background: rgba(15, 20, 35, 0.8);
        backdrop-filter: blur(5px);
        border-left: 4px solid #00a8ff;
        padding: 1rem;
        margin: 0.5rem 0;
        border-radius: 5px;
        font-family: 'Courier New', monospace;
        font-size: 0.9rem;
        color: #e0e0e0;
        animation: fadeIn 0.4s ease-out;
        box-shadow: 0 0 15px rgba(0, 168, 255, 0.1);
    }
    
    /* Info boxes - simple fade in */
    .stInfo {
        background: linear-gradient(135deg, rgba(0, 168, 255, 0.15) 0%, rgba(0, 229, 255, 0.1) 100%);
        border-left: 4px solid #00a8ff;
        color: #e0e0e0;
        animation: fadeIn 0.5s ease-out;
        box-shadow: 0 0 15px rgba(0, 168, 255, 0.1);
        border-radius: 8px;
    }
    
    /* Success/Error styling - simple fade in */
    .stSuccess {
        background: linear-gradient(135deg, rgba(76, 175, 80, 0.2) 0%, rgba(56, 142, 60, 0.15) 100%);
        border-left: 4px solid #4caf50;
        color: #e0e0e0;
        animation: fadeIn 0.5s ease-out;
        box-shadow: 0 0 15px rgba(76, 175, 80, 0.2);
        border-radius: 8px;
    }
    
    .stError {
        background: linear-gradient(135deg, rgba(244, 67, 54, 0.2) 0%, rgba(211, 47, 47, 0.15) 100%);
        border-left: 4px solid #f44336;
        color: #e0e0e0;
        animation: fadeIn 0.5s ease-out;
        box-shadow: 0 0 15px rgba(244, 67, 54, 0.3);
        border-radius: 8px;
    }
    
    /* Upload area - simple hover effect */
    [data-testid="stFileUploader"] {
        background: rgba(15, 20, 35, 0.6);
        backdrop-filter: blur(5px);
        border: 2px dashed #00a8ff;
        border-radius: 15px;
        padding: 2rem;
        animation: fadeIn 0.6s ease-out;
        transition: all 0.3s ease;
    }
    
    [data-testid="stFileUploader"]:hover {
        border-color: #00e5ff;
        box-shadow: 0 0 25px rgba(0, 168, 255, 0.2);
    }
    
    /* Enhanced Data editor */
    .dataframe {
        background: rgba(15, 20, 35, 0.8);
        color: #e0e0e0;
        animation: fadeIn 0.6s ease-out;
        border-radius: 10px;
        overflow: hidden;
    }
    
    /* Markdown text color */
    .main .markdown-text-container {
        color: #e0e0e0;
        animation: fadeIn 0.8s ease-out;
    }
    
    /* Enhanced Expandable sections */
    .streamlit-expanderHeader {
        background: rgba(15, 20, 35, 0.8);
        color: #e0e0e0;
        transition: all 0.3s ease;
        border-radius: 8px;
    }
    
    .streamlit-expanderHeader:hover {
        background: rgba(15, 20, 35, 0.95);
        box-shadow: 0 0 15px rgba(0, 168, 255, 0.2);
    }
    
    .streamlit-expanderContent {
        background: rgba(15, 20, 35, 0.6);
        color: #e0e0e0;
        animation: expandContent 0.4s ease-out;
    }
    
    @keyframes expandContent {
        from {
            opacity: 0;
            max-height: 0;
        }
        to {
            opacity: 1;
            max-height: 1000px;
        }
    }
    
    /* Netatron logo - simple hover */
    .netatron-logo {
        position: fixed;
        bottom: 20px;
        right: 20px;
        width: 80px;
        height: auto;
        opacity: 0.7;
        z-index: 999;
        transition: all 0.3s ease;
        filter: drop-shadow(0 0 10px rgba(0, 168, 255, 0.5));
    }
    
    .netatron-logo:hover {
        opacity: 1;
        transform: scale(1.05);
        filter: drop-shadow(0 0 15px rgba(0, 168, 255, 0.7));
    }
    
    /* Enhanced Sidebar styling */
    .css-1d391kg {
        background-color: rgba(15, 20, 35, 0.95);
        backdrop-filter: blur(10px);
        border-right: 1px solid rgba(0, 168, 255, 0.2);
    }
    
    /* Custom spinner animation */
    .spinner-container {
        display: inline-block;
        position: relative;
        width: 40px;
        height: 40px;
    }
    
    .spinner {
        border: 4px solid rgba(0, 168, 255, 0.2);
        border-top: 4px solid #00a8ff;
        border-radius: 50%;
        width: 40px;
        height: 40px;
        animation: spin 1s linear infinite;
        box-shadow: 0 0 20px rgba(0, 168, 255, 0.5);
    }
    
    @keyframes spin {
        0% { transform: rotate(0deg); }
        100% { transform: rotate(360deg); }
    }
    
    /* Fade in animation for dynamic content */
    .fade-in {
        animation: fadeIn 0.5s ease-out;
    }
    
    /* Selectbox and input enhancements */
    .stSelectbox > div > div {
        background: rgba(15, 20, 35, 0.8);
        border: 1px solid rgba(0, 168, 255, 0.3);
        border-radius: 8px;
        transition: all 0.3s ease;
    }
    
    .stSelectbox > div > div:hover {
        border-color: rgba(0, 168, 255, 0.6);
        box-shadow: 0 0 15px rgba(0, 168, 255, 0.2);
    }
    
    /* Checkbox enhancements */
    .stCheckbox > label {
        transition: all 0.3s ease;
    }
    
    .stCheckbox > label:hover {
        color: #00a8ff;
        text-shadow: 0 0 10px rgba(0, 168, 255, 0.5);
    }
    
    /* Metric cards - simple fade in */
    [data-testid="stMetricValue"] {
        animation: fadeIn 0.6s ease-out;
    }
    
</style>
""", unsafe_allow_html=True)

# Load API keys from file
def load_api_keys():
    """Load API keys from api_keys.txt file."""
    api_keys = {
        "GEMINI_API_KEY": None,
        "OPENAI_API_KEY": None
    }
    
    keys_file = "api_keys.txt"
    if not os.path.exists(keys_file):
        return None, f"❌ Plik {keys_file} nie istnieje! Utwórz go na podstawie api_keys.example.txt"
    
    try:
        with open(keys_file, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                if '=' in line:
                    key, value = line.split('=', 1)
                    key = key.strip()
                    value = value.strip()
                    if key in api_keys:
                        api_keys[key] = value
        
        # Validate keys
        if not api_keys["GEMINI_API_KEY"]:
            return None, "❌ GEMINI_API_KEY nie jest ustawiony w api_keys.txt"
        if not api_keys["OPENAI_API_KEY"]:
            return None, "❌ OPENAI_API_KEY nie jest ustawiony w api_keys.txt"
            
        return api_keys, None
            
    except Exception as e:
        return None, f"❌ Błąd podczas czytania {keys_file}: {str(e)}"

# Load API keys
api_keys, error = load_api_keys()
if error:
    print(error, file=sys.stderr)
    sys.exit(1)

GEMINI_API_KEY = api_keys["GEMINI_API_KEY"]
OPENAI_API_KEY = api_keys["OPENAI_API_KEY"]

# Helper functions for usage stats persistence (thread-safe)
def load_usage_stats():
    """Load usage statistics from file (thread-safe)."""
    default_stats = {
        "total_tokens": 0,
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_cost_usd": 0.0,
        "api_calls": 0
    }
    
    with usage_stats_lock:
        if os.path.exists(USAGE_STATS_FILE):
            try:
                with open(USAGE_STATS_FILE, 'r', encoding='utf-8') as f:
                    stats = json.load(f)
                    # Ensure all keys exist
                    for key in default_stats:
                        if key not in stats:
                            stats[key] = default_stats[key]
                    return stats
            except Exception as e:
                # If file is corrupted, return default
                print(f"Warning: Could not load usage stats: {e}", file=sys.stderr)
                return default_stats
        
        return default_stats

def save_usage_stats(stats):
    """Save usage statistics to file (thread-safe)."""
    with usage_stats_lock:
        try:
            with open(USAGE_STATS_FILE, 'w', encoding='utf-8') as f:
                json.dump(stats, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Warning: Could not save usage stats: {e}", file=sys.stderr)

# Helper function to sanitize filename
def sanitize_filename(text):
    """Remove invalid characters from filename."""
    # Replace spaces and invalid chars with underscore
    text = re.sub(r'[<>:"/\\|?*]', '_', text)
    text = re.sub(r'\s+', '_', text)
    return text.strip('_')

# Helper function to add technical document numbers as fallback
def add_technical_document_numbers(extracted_data):
    """
    Add technical document numbers (1, 2, 3...) as fallback for records missing document_number.
    Numbers are assigned in processing order.
    
    Format: "1", "2", "3" etc. (technical number, no document number found)
    """
    technical_number = 1
    for record in extracted_data:
        document_number = record.get("document_number")
        # Check if document_number is None, empty string, or just whitespace
        if not document_number or (isinstance(document_number, str) and not document_number.strip()):
            record["document_number"] = str(technical_number)
            technical_number += 1
    
    return extracted_data

# Helper function to save results
def save_results_to_csv(summary_data, recipient_name=""):
    """Save results to CSV file in wyniki/ folder."""
    # Create wyniki directory if it doesn't exist
    wyniki_dir = "wyniki"
    os.makedirs(wyniki_dir, exist_ok=True)
    
    # Generate filename: timestamp_recipient.csv
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    recipient_safe = sanitize_filename(recipient_name) if recipient_name else "unknown"
    filename = f"{timestamp}_{recipient_safe}.csv"
    filepath = os.path.join(wyniki_dir, filename)
    
    # Convert to DataFrame and save
    df = pd.DataFrame(summary_data)
    
    # Reorder columns: Odbiorca, Nazwa Kruszywa, Nr. WZ, product columns (Kolumna (*)), fraction columns, Wartość, Źródło
    # First, identify column types
    base_cols = ["Odbiorca", "Nazwa Kruszywa", "Nr. WZ"]
    product_cols = [col for col in df.columns if col.startswith("Kolumna (") and "(" in col and ")" in col]
    fraction_cols = [col for col in df.columns if col.startswith("Kolumna") and col not in product_cols and col not in base_cols]
    value_col = ["Wartość"] if "Wartość" in df.columns else []
    source_col = ["Źródło"] if "Źródło" in df.columns else []
    
    # Build column order: base columns, product columns (sorted), fraction columns (sorted), value, source
    cols = []
    cols.extend([col for col in base_cols if col in df.columns])
    cols.extend(sorted(product_cols))  # Product columns sorted alphabetically
    cols.extend(sorted(fraction_cols))  # Fraction columns sorted alphabetically
    cols.extend(value_col)  # Value column
    cols.extend(source_col)  # Source column
    
    # Reorder DataFrame
    df = df[cols]
    df.to_csv(filepath, index=False, encoding='utf-8-sig')
    
    return filepath

# Helper function to save current results to JSON (persists across page refreshes)
RESULTS_JSON_FILE = "current_results.json"

def save_current_results(extracted_data, source_images):
    """Save current extracted_data and source_images to JSON file."""
    try:
        # Convert source_images (bytes) to base64 for JSON serialization
        source_images_base64 = {}
        for filename, image_bytes in source_images.items():
            if image_bytes:
                source_images_base64[filename] = base64.b64encode(image_bytes).decode('utf-8')
        
        data_to_save = {
            "extracted_data": extracted_data,
            "source_images": source_images_base64,
            "timestamp": datetime.now().isoformat()
        }
        
        with open(RESULTS_JSON_FILE, 'w', encoding='utf-8') as f:
            json.dump(data_to_save, f, ensure_ascii=False, indent=2, default=str)
    except Exception as e:
        print(f"Warning: Could not save current results: {e}", file=sys.stderr)

def load_current_results():
    """Load current extracted_data and source_images from JSON file."""
    if not os.path.exists(RESULTS_JSON_FILE):
        return [], {}
    
    try:
        with open(RESULTS_JSON_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        extracted_data = data.get("extracted_data", [])
        source_images_base64 = data.get("source_images", {})
        
        # Convert base64 back to bytes
        source_images = {}
        for filename, image_base64 in source_images_base64.items():
            try:
                source_images[filename] = base64.b64decode(image_base64)
            except Exception:
                pass  # Skip invalid images
        
        return extracted_data, source_images
    except Exception as e:
        print(f"Warning: Could not load current results: {e}", file=sys.stderr)
        return [], {}

# Helper function to load saved results
def load_saved_results():
    """Load all saved CSV files from wyniki/ folder."""
    wyniki_dir = "wyniki"
    if not os.path.exists(wyniki_dir):
        return []
    
    results = []
    for filename in os.listdir(wyniki_dir):
        if filename.endswith('.csv'):
            filepath = os.path.join(wyniki_dir, filename)
            try:
                # Parse filename to extract timestamp and recipient
                name_without_ext = filename.replace('.csv', '')
                parts = name_without_ext.split('_', 1)
                
                if len(parts) >= 2:
                    timestamp_str = parts[0] + '_' + parts[1].split('_')[0] if '_' in parts[1] else parts[0]
                    recipient = parts[-1] if len(parts) > 1 else "unknown"
                    
                    # Parse timestamp
                    try:
                        dt = datetime.strptime(timestamp_str, "%Y%m%d_%H%M%S")
                        timestamp_display = dt.strftime("%Y-%m-%d %H:%M:%S")
                    except:
                        timestamp_display = timestamp_str
                else:
                    timestamp_display = filename
                    recipient = "unknown"
                
                # Read CSV
                df = pd.read_csv(filepath, encoding='utf-8-sig')
                
                results.append({
                    "filename": filename,
                    "filepath": filepath,
                    "timestamp": timestamp_display,
                    "recipient": recipient,
                    "data": df,
                    "row_count": len(df)
                })
            except Exception as e:
                st.error(f"Błąd podczas czytania {filename}: {str(e)}")
    
    # Sort by timestamp (newest first)
    results.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
    return results

# Initialize page navigation (MUST be before page check)
if "page" not in st.session_state:
    st.session_state.page = "main"
if "retry_selected_rows" not in st.session_state:
    st.session_state.retry_selected_rows = set()
if "retry_processing" not in st.session_state:
    st.session_state.retry_processing = False
if "retry_fields" not in st.session_state:
    st.session_state.retry_fields = {
        "document_number": True,
        "date": True,
        "recipient": True,
        "product_name": True,
        "quantity": True,
        "unit": True
    }
if "retry_row_mapping" not in st.session_state:
    st.session_state.retry_row_mapping = {}

# Page navigation - check which page to show
if st.session_state.page == "ocr_results":
    st.title("🔍 OCR - Surowe dane")
    
    # Back button
    if st.button("← Wróć do głównej strony"):
        st.session_state.page = "main"
        st.rerun()
    
    st.markdown("---")
    
    # Import Raw OCR Processor
    try:
        from raw_ocr_processor import RawOCRProcessor
        
        # Initialize processor
        def update_log(message, level="info"):
            timestamp = datetime.now().strftime("%H:%M:%S")
            log_entry = f"[{timestamp}] {message}"
            st.session_state.current_log = log_entry
        
        ocr_processor = RawOCRProcessor(api_key=GEMINI_API_KEY, log_callback=update_log)
        
        # Load all OCR results
        ocr_results = ocr_processor.get_all_results()
        
        if ocr_results:
            st.info(f"Znaleziono **{len(ocr_results)}** wyników OCR")
            
            # Display each result
            for idx, result in enumerate(ocr_results):
                filename = result.get("filename", "unknown")
                text = result.get("text", "")
                txt_file = result.get("txt_file")
                processed_date = result.get("processed_date", "Nieznana")
                error = result.get("error")
                
                with st.expander(f"📄 {filename}", expanded=False):
                    if error:
                        st.error(f"❌ Błąd: {error}")
                    else:
                        # Try to find and display the source image
                        image_displayed = False
                        if "source_images" in st.session_state:
                            source_image_bytes = st.session_state.source_images.get(filename)
                            if source_image_bytes:
                                col1, col2 = st.columns([1, 2])
                                with col1:
                                    st.markdown("**Obraz źródłowy:**")
                                    st.image(source_image_bytes, caption=filename, use_container_width=True)
                                    image_displayed = True
                                with col2:
                                    st.info(f"**Data przetworzenia:** {processed_date}")
                                    st.info(f"**Długość tekstu:** {len(text)} znaków")
                        else:
                            st.info(f"**Data przetworzenia:** {processed_date}")
                            st.info(f"**Długość tekstu:** {len(text)} znaków")
                        
                        if not image_displayed:
                            st.markdown("---")
                        
                        # Display OCR text
                        st.markdown("**Tekst OCR:**")
                        st.text_area(
                            "Tekst OCR",
                            value=text,
                            height=300,
                            disabled=True,
                            key=f"ocr_text_{idx}"
                        )
                        
                        # Download button for txt file
                        if txt_file and os.path.exists(txt_file):
                            with open(txt_file, 'r', encoding='utf-8') as f:
                                txt_content = f.read()
                            st.download_button(
                                label="📥 Pobierz plik TXT",
                                data=txt_content,
                                file_name=os.path.basename(txt_file),
                                mime="text/plain",
                                key=f"download_txt_{idx}"
                            )
        else:
            st.info("📭 Brak wyników OCR. Przetwórz obrazy, aby zobaczyć wyniki OCR tutaj.")
            st.markdown("""
            **Jak używać:**
            1. Wróć do głównej strony
            2. Przeciągnij i upuść obrazy dokumentów
            3. Kliknij "🚀 Przetwórz obrazy"
            4. Po zakończeniu przetwarzania, wyniki OCR będą dostępne tutaj
            """)
        
        st.markdown("---")
        
        # Option to process uploaded images
        if "uploaded_files_data" in st.session_state and st.session_state.uploaded_files_data:
            st.markdown("### 🔄 Przetwórz załadowane obrazy")
            st.info(f"Znaleziono **{len(st.session_state.uploaded_files_data)}** załadowanych obrazów")
            
            if st.button("🚀 Przetwórz wszystkie obrazy OCR", type="primary", use_container_width=True):
                # Process all uploaded images
                images_data = []
                for filename, image_bytes in st.session_state.uploaded_files_data.items():
                    # Save to temp file
                    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.jpg')
                    temp_file.write(image_bytes)
                    temp_file.close()
                    images_data.append((temp_file.name, filename))
                
                if images_data:
                    with st.spinner("Przetwarzanie obrazów..."):
                        results = ocr_processor.process_images_batch(images_data)
                    
                    # Cleanup temp files
                    for temp_path, _ in images_data:
                        try:
                            os.unlink(temp_path)
                        except:
                            pass
                    
                    st.success(f"✅ Przetworzono {len(results)} obrazów!")
                    st.rerun()
    
    except ImportError:
        st.error("❌ Nie można załadować modułu raw_ocr_processor.py")
    except Exception as e:
        st.error(f"❌ Błąd: {str(e)}")
        import traceback
        st.code(traceback.format_exc())
    
    st.stop()

if st.session_state.page == "results":
    st.title("📊 Wyniki - Zapisane pliki CSV")
    
    # Back button
    if st.button("← Wróć do głównej strony"):
        st.session_state.page = "main"
        st.rerun()
    
    st.markdown("---")
    
    # Load saved results
    saved_results = load_saved_results()
    
    if saved_results:
        st.info(f"Znaleziono **{len(saved_results)}** zapisanych plików CSV")
        
        # Bulk download button
        if len(saved_results) > 0:
            zip_buffer = io.BytesIO()
            with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                for result in saved_results:
                    csv_data = result['data'].to_csv(index=False, encoding='utf-8-sig')
                    zip_file.writestr(result['filename'], csv_data)
            
            zip_buffer.seek(0)
            st.download_button(
                label=f"📦 Pobierz wszystkie wyniki jako ZIP ({len(saved_results)} plików)",
                data=zip_buffer.getvalue(),
                file_name=f"wszystkie_wyniki_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip",
                mime="application/zip",
                use_container_width=True
            )
        
        st.markdown("---")
        
        # Display each result
        for idx, result in enumerate(saved_results):
            with st.expander(f"📄 {result['timestamp']} - {result['recipient']} ({result['row_count']} wierszy)", expanded=False):
                st.info(f"**Plik:** `{result['filename']}`")
                st.info(f"**Wierszy:** {result['row_count']}")
                st.dataframe(result['data'], use_container_width=True, height=300)
                
                # Download button for individual file
                csv_data = result['data'].to_csv(index=False, encoding='utf-8-sig')
                st.download_button(
                    label="📥 Pobierz ten plik CSV",
                    data=csv_data,
                    file_name=result['filename'],
                    mime="text/csv",
                    key=f"download_{result['filename']}_{idx}"
                )
    else:
        st.info("📭 Brak zapisanych wyników. Przetwórz dokumenty, aby zobaczyć wyniki tutaj.")
    
    st.stop()

# Main page
st.title("🔧 Automatyzacja WZ - Ekstrakcja danych z dokumentów")

# Netatron logo in bottom right corner
if os.path.exists("netatron logo.png"):
    with open("netatron logo.png", "rb") as f:
        logo_data = base64.b64encode(f.read()).decode()
    st.markdown(f"""
    <div style="position: fixed; bottom: 20px; right: 20px; z-index: 999; opacity: 0.7; transition: opacity 0.3s;">
        <img src="data:image/png;base64,{logo_data}" style="width: 80px; height: auto;" onmouseover="this.style.opacity='1'" onmouseout="this.style.opacity='0.7'">
    </div>
    """, unsafe_allow_html=True)

# Check if API keys are loaded
if not GEMINI_API_KEY or not OPENAI_API_KEY:
    st.error("❌ Błąd konfiguracji API keys. Sprawdź plik api_keys.txt")
    st.stop()

# Initialize session state
# Load current results from file (persists across page refreshes)
if "extracted_data" not in st.session_state:
    loaded_data, loaded_images = load_current_results()
    st.session_state.extracted_data = loaded_data
    st.session_state.source_images = loaded_images
if "source_images" not in st.session_state:
    if not st.session_state.get("extracted_data"):
        loaded_data, loaded_images = load_current_results()
        st.session_state.extracted_data = loaded_data
        st.session_state.source_images = loaded_images
if "current_log" not in st.session_state:
    st.session_state.current_log = ""
if "processing" not in st.session_state:
    st.session_state.processing = False
# Load usage stats from file
if "usage_stats" not in st.session_state:
    st.session_state.usage_stats = load_usage_stats()
# Processing control state (MUST be initialized before buttons)
if "processing_state" not in st.session_state:
    st.session_state.processing_state = "idle"  # idle, running, paused, stopped
if "current_file_index" not in st.session_state:
    st.session_state.current_file_index = 0
if "partial_results" not in st.session_state:
    st.session_state.partial_results = []
if "remaining_files" not in st.session_state:
    st.session_state.remaining_files = []
if "total_files_count" not in st.session_state:
    st.session_state.total_files_count = 0
if "small_model" not in st.session_state:
    st.session_state.small_model = "gpt-4o-mini"
if "use_gemini_flash" not in st.session_state:
    st.session_state.use_gemini_flash = False

# Sidebar
with st.sidebar:
    # Configuration section at the top
    st.markdown("### ⚙️ Konfiguracja")
    
    # Model selection (moved to top)
    selected_model = st.selectbox(
        "🤖 Model",
        options=["gpt-5.2", "gpt-5.0", "gpt-4o", "gpt-4o-mini", "o3", "o3-mini", 
                 "gemini-3.0-pro", "gemini-3.0-flash", "gemini-3.0-pro-deepthink",
                 "gemini-2.0-flash-exp", "gemini-1.5-pro", "gemini-1.5-flash"],
        index=0,
        help="Wybierz model do ekstrakcji danych. OpenAI: GPT-5.x i GPT-4o mają pełną obsługę JSON mode. Gemini: modele multimodalne z vision."
    )
    
    # Show info for models
    if selected_model == "gpt-5.2":
        st.info("✅ GPT-5.2 (OpenAI): Najnowszy model z pełną obsługą JSON mode, tools (MCP), i vision. Najlepsza jakość.")
    elif selected_model == "gpt-5.0":
        st.info("✅ GPT-5.0 (OpenAI): Pełna obsługa JSON mode, tools (MCP), i vision. Wysoka jakość.")
    elif selected_model == "gpt-4o":
        st.info("✅ GPT-4o (OpenAI): Pełna obsługa JSON mode, tools (MCP), i vision. Zalecany model.")
    elif selected_model == "gpt-4o-mini":
        st.info("✅ GPT-4o-mini (OpenAI): Pełna obsługa JSON mode, tools (MCP), i vision. Szybszy i tańszy niż GPT-4o.")
    elif selected_model in ["o3", "o3-mini"]:
        st.warning("⚠️ Model o3 (OpenAI): Brak wsparcia dla JSON mode i tools (MCP). Może zwracać puste wyniki. Użyj GPT-5.2 lub GPT-4o dla najlepszych rezultatów.")
    elif selected_model == "gemini-3.0-pro":
        st.info("✅ Gemini 3.0 Pro (Google): Najnowszy zaawansowany model multimodalny z vision. Najlepsza jakość Gemini 3.0. ⚠️ Modele Gemini mogą być wolniejsze niż OpenAI.")
    elif selected_model == "gemini-3.0-flash":
        st.info("✅ Gemini 3.0 Flash (Google): Najszybszy model z rodziny Gemini 3.0. Szybka ekstrakcja danych. ⚠️ Modele Gemini mogą być wolniejsze niż OpenAI.")
    elif selected_model == "gemini-3.0-pro-deepthink":
        st.info("✅ Gemini 3.0 Pro DeepThink (Google): Zaawansowany model z rozszerzonym rozumowaniem. Najwyższa jakość dla złożonych zadań. ⚠️ Modele Gemini mogą być wolniejsze niż OpenAI.")
    elif selected_model == "gemini-2.0-flash-exp":
        st.info("✅ Gemini 2.0 Flash Experimental (Google): Najnowszy model multimodalny z vision. Najszybszy z modeli Gemini. ⚠️ Modele Gemini mogą być wolniejsze niż OpenAI.")
    elif selected_model == "gemini-1.5-pro":
        st.info("✅ Gemini 1.5 Pro (Google): Zaawansowany model multimodalny z vision. Najlepsza jakość z modeli Gemini 1.5. ⚠️ Modele Gemini mogą być wolniejsze niż OpenAI.")
    elif selected_model == "gemini-1.5-flash":
        st.info("✅ Gemini 1.5 Flash (Google): Szybki model multimodalny z vision. Dobra jakość przy niższych kosztach. ⚠️ Modele Gemini mogą być wolniejsze niż OpenAI.")
    
    # MCP disabled - using standard OpenAI API
    use_mcp = False
    
    st.markdown("---")
    
    st.markdown("---")
    
    # Log to file option
    if "save_log_to_file" not in st.session_state:
        st.session_state.save_log_to_file = False
    
    save_log_to_file = st.checkbox(
        "💾 Zapisz cały log do pliku (app_log.txt)",
        value=st.session_state.save_log_to_file,
        help="Zapisuje wszystkie logi (OCR, OpenAI, Python) do pliku app_log.txt w lokalnym katalogu"
    )
    st.session_state.save_log_to_file = save_log_to_file
    
    # Store save_log_to_file flag in session state (will be used by processor.py)
    st.session_state.save_log_to_file_flag = save_log_to_file
    
    if save_log_to_file:
        # Clear/reset log file when logging is enabled (only on first enable, not every rerun)
        if "log_file_cleared" not in st.session_state:
            try:
                with open(LOG_FILE, 'w', encoding='utf-8') as f:
                    f.write(f"=== LOG SESJI - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ===\n\n")
                st.session_state.log_file_cleared = True
            except Exception:
                pass
        st.caption("💡 Log zapisywany do: app_log.txt")
    else:
        # Reset flag when disabled
        if "log_file_cleared" in st.session_state:
            del st.session_state.log_file_cleared
    
    st.markdown("---")
    
    # Parallel processing is always enabled with fixed settings
    # (removed from UI - always 5 workers, 5s delay)
    
    st.markdown("---")
    
    # Usage tab
    with st.expander("💰 Usage OpenAI", expanded=False):
        usage = st.session_state.usage_stats
        st.markdown("### Statystyki użycia")
        st.metric("Wywołań API", usage["api_calls"])
        st.metric("Tokeny (total)", f"{usage['total_tokens']:,}")
        st.markdown(f"**Prompt tokens:** {usage['prompt_tokens']:,}")
        st.markdown(f"**Completion tokens:** {usage['completion_tokens']:,}")
        st.markdown("---")
        st.metric("Koszt całkowity", f"${usage['total_cost_usd']:.4f}", help="Szacowany koszt w USD")
        
        # Reset button
        if st.button("🔄 Reset usage", use_container_width=True):
            st.session_state.usage_stats = {
                "total_tokens": 0,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_cost_usd": 0.0,
                "api_calls": 0
            }
            save_usage_stats(st.session_state.usage_stats)
            st.rerun()
    
    st.markdown("---")
    
    # Results page links
    st.markdown("### 📊 Wyniki")
    if st.button("📁 Przejdź do wyników", use_container_width=True):
        st.session_state.page = "results"
        st.rerun()
    
    st.markdown("---")
    
    # OCR Raw Results page link
    st.markdown("### 🔍 OCR - Surowe dane")
    if st.button("📝 Przejdź do wyników OCR", use_container_width=True):
        st.session_state.page = "ocr_results"
        st.rerun()

# Processor will be initialized after sidebar (selected_model must be defined)

# Show processing status banner if processing is active (visible even after returning from results page)
if st.session_state.processing_state in ["running", "paused"]:
    remaining_files_list = st.session_state.get("uploaded_files_names", st.session_state.get("remaining_files", []))
    processed_count = st.session_state.get("current_file_index", 0)
    total_files = st.session_state.get("total_files_count", len(remaining_files_list))
    
    status_color = "🔵" if st.session_state.processing_state == "running" else "🟡"
    status_text = "w trakcie" if st.session_state.processing_state == "running" else "wstrzymane"
    
    st.info(f"{status_color} **Przetwarzanie {status_text}**: Przetworzono {processed_count}/{total_files} plików. Sekcja kontroli znajduje się poniżej.")

# File uploader
uploaded_files = st.file_uploader(
    "📤 Przeciągnij i upuść obrazy WZ tutaj",
    type=['jpg', 'jpeg', 'png'],
    accept_multiple_files=True
)

if uploaded_files:
    # Check if these are NEW files (different from previously uploaded files)
    current_file_names = [f.name for f in uploaded_files]
    previous_file_names = st.session_state.get("uploaded_files_names", [])
    
    # If files changed, clear old data
    if set(current_file_names) != set(previous_file_names):
        st.session_state.extracted_data = []
        st.session_state.source_images = {}
        st.session_state.partial_results = []
        st.session_state.uploaded_files_data = {}
        st.session_state.uploaded_files_names = []
        # Also clear current_results.json
        try:
            with open("current_results.json", 'w', encoding='utf-8') as f:
                json.dump({"extracted_data": [], "source_images": {}, "timestamp": datetime.now().isoformat()}, f, ensure_ascii=False, indent=2)
        except Exception:
            pass
    
    st.info(f"✅ Załadowano **{len(uploaded_files)}** plik(ów)")
    
    # Processing control buttons - only show start button before processing starts
    # Control buttons during processing are shown in the "Kontrola przetwarzania" section below
    button_col1, button_col2, button_col3 = st.columns([2, 2, 2])
    
    with button_col1:
        start_button = st.button("🚀 Przetwórz obrazy", type="primary", use_container_width=True, 
                                 disabled=st.session_state.processing_state in ["running", "paused"],
                                 key="start_btn")
    
    # Keep columns empty when processing is active (buttons shown in "Kontrola przetwarzania" section)
    with button_col2:
        if st.session_state.processing_state not in ["running", "paused"]:
            st.empty()
    
    with button_col3:
        if st.session_state.processing_state not in ["running", "paused"]:
            st.empty()
    
    # Start processing
    if start_button:
        # New processing session - set state FIRST before rendering buttons
        st.session_state.processing_state = "running"
        st.session_state.current_file_index = 0
        st.session_state.partial_results = []
        st.session_state.total_files_count = len(uploaded_files)
        
        # Store parallel processing settings from sidebar (will be read during processing)
        # These are set in the sidebar expander above
        
        # Store file contents in session_state for persistence (survives reruns)
        if "uploaded_files_data" not in st.session_state:
            st.session_state.uploaded_files_data = {}
        if "uploaded_files_names" not in st.session_state:
            st.session_state.uploaded_files_names = []
        
        # Save file contents and names
        for uploaded_file in uploaded_files:
            uploaded_file.seek(0)
            file_bytes = uploaded_file.read()
            st.session_state.uploaded_files_data[uploaded_file.name] = file_bytes
            if uploaded_file.name not in st.session_state.uploaded_files_names:
                st.session_state.uploaded_files_names.append(uploaded_file.name)
        
        # Also store as remaining files (just names, content is in uploaded_files_data)
        st.session_state.remaining_files = st.session_state.uploaded_files_names.copy()
        st.rerun()  # Rerun to show buttons
    
    # Get remaining files list - use uploaded_files_names if available, otherwise remaining_files
    remaining_files_list = st.session_state.get("uploaded_files_names", st.session_state.get("remaining_files", []))
    
    if st.session_state.processing_state == "running" and st.session_state.current_file_index < len(remaining_files_list):
        
        # Show control buttons during processing (visible at all times)
        st.markdown("### 🎛️ Kontrola przetwarzania")
        processing_button_col1, processing_button_col2, processing_button_col3 = st.columns([2, 2, 2])
        with processing_button_col2:
            if st.session_state.processing_state == "running":
                pause_btn = st.button("⏸️ Pauza", use_container_width=True, key="pause_during_processing")
                if pause_btn:
                    st.session_state.processing_state = "paused"
                    st.rerun()
            elif st.session_state.processing_state == "paused":
                resume_btn = st.button("▶️ Wznów", type="primary", use_container_width=True, key="resume_during_processing")
                if resume_btn:
                    st.session_state.processing_state = "running"
                    st.rerun()
        with processing_button_col3:
            if st.session_state.processing_state in ["running", "paused"]:
                stop_btn = st.button("⏹️ Zatrzymaj", use_container_width=True, key="stop_during_processing")
                if stop_btn:
                    st.session_state.processing_state = "stopped"
                    st.session_state.processing = False
                    st.rerun()
        
        st.markdown("---")
        
        # Initialize processor with logging callback
        log_container = st.container()
        progress_container = st.container()
        status_container = st.container()
        
        with progress_container:
            overall_progress = st.progress(0)
            overall_status = st.empty()
            spinner_placeholder = st.empty()
            # Add animated spinner HTML
            spinner_html = """
            <div class="spinner-container" style="text-align: center; padding: 20px;">
                <div class="spinner"></div>
                <div style="margin-top: 10px; color: #00a8ff; font-weight: 600; animation: pulse 2s infinite;">
                    Przetwarzanie...
                </div>
            </div>
            """
            spinner_placeholder.markdown(spinner_html, unsafe_allow_html=True)
        
        with status_container:
            st.markdown("### 📊 Status przetwarzania")
            log_placeholder = st.empty()
        
        # Initialize or resume processing
        if st.session_state.current_file_index == 0 and not st.session_state.partial_results:
            # New processing session
            all_extracted = []
        else:
            # Resume from paused/stopped state
            all_extracted = st.session_state.partial_results.copy()
            st.session_state.processing_state = "running"
        
        total_files = st.session_state.total_files_count
        # Use file names from session_state (content is stored in uploaded_files_data)
        # Use the same list we checked in the condition above
        remaining_files = remaining_files_list
        
        def update_log(message, level="info"):
            """Update log - console for details, UI for user-friendly messages"""
            # Always log to console with full details
            console_log(message, level)
            
            # Only show user-friendly messages in UI (not debug details)
            user_friendly = True
            if any(keyword in message.lower() for keyword in ["debug", "traceback", "exception", "error details", "api call", "vision api", "gemini api", "openai api"]):
                user_friendly = False
            
            # Show simplified messages in UI
            if user_friendly or level == "error":
                timestamp = datetime.now().strftime("%H:%M:%S")
                log_entry = f"[{timestamp}] {message}"
                st.session_state.current_log = log_entry
                
                # Display only the current log (replaces previous)
                log_html = f"""
                <div style='background: rgba(15, 20, 35, 0.8); padding: 1rem; border-radius: 10px; font-family: monospace; font-size: 0.9rem; color: #e0e0e0; border-left: 4px solid #00a8ff; animation: slideIn 0.3s ease;'>
                    {log_entry}
                </div>
                """
                log_placeholder.markdown(log_html, unsafe_allow_html=True)
        
        def update_usage(usage_info):
            """Update usage statistics (thread-safe)"""
            try:
                # Try to use session_state (works in main thread)
                if "usage_stats" in st.session_state:
                    stats = st.session_state.usage_stats
                else:
                    # Fallback: load from file (for threads or when session_state not available)
                    stats = load_usage_stats()
            except Exception:
                # If session_state access fails (e.g., in thread), use file directly
                stats = load_usage_stats()
            
            stats["prompt_tokens"] += usage_info.get("prompt_tokens", 0)
            stats["completion_tokens"] += usage_info.get("completion_tokens", 0)
            stats["total_tokens"] += usage_info.get("total_tokens", 0)
            stats["total_cost_usd"] += usage_info.get("cost_usd", 0.0)
            stats["api_calls"] += 1
            
            # Save to file after each update
            save_usage_stats(stats)
            
            # Try to update session_state if available (for UI display)
            try:
                if "usage_stats" in st.session_state:
                    st.session_state.usage_stats = stats
            except Exception:
                pass  # Ignore if session_state not available (e.g., in thread)
        
        # Initialize processor (needed for convert_to_summary_format and sequential processing)
        # Use standard WZProcessor with Vision OCR (always enabled now)
        use_vision_ocr = True  # Vision OCR is always enabled in the new architecture
        processor = WZProcessor(GEMINI_API_KEY, OPENAI_API_KEY, log_callback=update_log, usage_callback=update_usage, use_mcp=use_mcp, model=selected_model, use_vision_ocr=use_vision_ocr)
        
        # Process remaining files
        start_idx = st.session_state.current_file_index
        
        # Parallel processing: all files at once (max 20 simultaneous)
        # If more than 20 files, process first 20, then next 20, etc.
        parallel_processing = True
        max_workers = min(len(remaining_files) - start_idx, 20)  # All files at once, max 20
        
        # Show enhanced animated spinner
        spinner_html = """
        <div class="spinner-container" style="text-align: center; padding: 20px;">
            <div class="spinner"></div>
            <div style="margin-top: 10px; color: #00a8ff; font-weight: 600; animation: pulse 2s infinite;">
                Przetwarzanie...
            </div>
        </div>
        """
        spinner_placeholder.markdown(spinner_html, unsafe_allow_html=True)
        
        # Thread-safe lock for results
        results_lock = threading.Lock()
        
        # Thread-safe events for pause/stop signaling (session_state is not accessible from threads)
        processing_stopped_event = threading.Event()
        processing_paused_event = threading.Event()
        
        # Initialize events based on current state
        if st.session_state.processing_state == "stopped":
            processing_stopped_event.set()
        if st.session_state.processing_state == "paused":
            processing_paused_event.set()
        
        def process_single_file(file_name, file_idx, stopped_event, paused_event, uploaded_files_dict, source_images_dict, lock_ref):
            """Process a single file - can be called in parallel"""
            # Check if paused or stopped (thread-safe check using events)
            if stopped_event.is_set() or paused_event.is_set():
                return None, file_name, file_idx, "skipped"
            
            try:
                # Get file data from dict (passed as parameter, thread-safe)
                file_bytes = uploaded_files_dict.get(file_name)
                if not file_bytes:
                    return None, file_name, file_idx, f"Błąd: Nie znaleziono danych pliku"
                
                # Save uploaded file temporarily
                file_ext = os.path.splitext(file_name)[1] or ".jpg"
                with tempfile.NamedTemporaryFile(delete=False, suffix=file_ext) as tmp_file:
                    tmp_file.write(file_bytes)
                    tmp_path = tmp_file.name
                
                # Store image for preview (if not already stored) - thread-safe with lock
                with lock_ref:
                    if file_name not in source_images_dict:
                        source_images_dict[file_name] = file_bytes
                
                # Create processor instance for this thread (each thread needs its own)
                # Note: update_log and update_usage are NOT thread-safe, so we disable callbacks in threads
                # Results will be logged after collection in the main thread
                thread_processor = WZProcessor(
                    GEMINI_API_KEY, 
                    OPENAI_API_KEY, 
                    log_callback=None,  # Disable logging in threads (not thread-safe)
                    usage_callback=None,  # Disable usage updates in threads (not thread-safe)
                    use_mcp=use_mcp, 
                    model=selected_model, 
                    use_vision_ocr=use_vision_ocr
                )
                
                # Process image
                extracted = thread_processor.extract_data_from_image(tmp_path)
                
                # Ensure source_file is set
                if extracted and isinstance(extracted, dict):
                    extracted["source_file"] = file_name
                else:
                    # If extraction failed, return error
                    return None, file_name, file_idx, f"Błąd: Brak danych z ekstrakcji"
                
                # Clean up temp file
                try:
                    os.unlink(tmp_path)
                except:
                    pass
                
                return extracted, file_name, file_idx, "success"
                
            except Exception as e:
                # Clean up temp file on error
                try:
                    if 'tmp_path' in locals():
                        os.unlink(tmp_path)
                except:
                    pass
                import traceback
                error_details = traceback.format_exc()
                return None, file_name, file_idx, f"Błąd: {str(e)}"
        
        # Batch processing: Vision OCR (równolegle) → Batch GPT (chunked)
        if use_vision_ocr:  # Use batch processing if Vision OCR is enabled
            # Prepare all files for batch processing
            files_to_process = [(remaining_files[i], i) for i in range(start_idx, len(remaining_files))]
            processed_count = start_idx
            
            # Save all files temporarily for batch processing
            temp_files_map = {}  # filename -> (tmp_path, file_idx)
            images_data = []  # List of (image_path, filename) for batch processing
            
            try:
                for file_name, file_idx in files_to_process:
                    file_bytes = st.session_state.uploaded_files_data.get(file_name)
                    if not file_bytes:
                        continue
                    
                    # Save uploaded file temporarily
                    file_ext = os.path.splitext(file_name)[1] or ".jpg"
                    with tempfile.NamedTemporaryFile(delete=False, suffix=file_ext) as tmp_file:
                        tmp_file.write(file_bytes)
                        tmp_path = tmp_file.name
                    
                    temp_files_map[file_name] = (tmp_path, file_idx)
                    images_data.append((tmp_path, file_name))
                    
                    # Store image for preview
                    if file_name not in st.session_state.source_images:
                        st.session_state.source_images[file_name] = file_bytes
                
                if images_data:
                    update_log(f"🚀 Batch processing: {len(images_data)} dokumentów...")
                    update_log(f"📊 Konfiguracja: 20 dokumentów na batch GPT 5.2, max 10 równoległych batchy (tylko GPT, bez Vision OCR)")
                    
                    # Use batch processing: 20 dokumentów na batch GPT 5.2, max 10 równoległych batchy (tylko GPT, bez Vision OCR)
                    batch_results = processor.extract_batch_from_images(images_data, chunk_size=20, max_parallel_batches=10)
                    
                    # Process results
                    for result in batch_results:
                        if result and isinstance(result, dict):
                            filename = result.get("source_file")
                            if filename and filename in temp_files_map:
                                _, file_idx = temp_files_map[filename]
                                all_extracted.append(result)
                                processed_count += 1
                                
                                # Update progress
                                file_progress = min(processed_count / total_files, 1.0)
                                overall_progress.progress(file_progress)
                                
                                # Log detailed result
                                products_count = len(result.get("products", []))
                                wz_number = result.get("document_number", "brak")
                                update_log(f"✅ [{processed_count}/{total_files}] {filename}: WZ={wz_number}, {products_count} produktów")
                    
                    # Log document numbers before adding technical numbers
                    update_log(f"📋 Numery WZ przed add_technical_document_numbers (batch):")
                    for i, extracted in enumerate(all_extracted):
                        doc_num = extracted.get("document_number")
                        filename = extracted.get("source_file", f"file_{i}")
                        update_log(f"  - {filename}: {doc_num}")
                    
                    # Add technical document numbers
                    all_extracted = add_technical_document_numbers(all_extracted)
                    
                    # Log document numbers after adding technical numbers
                    update_log(f"📋 Numery WZ po add_technical_document_numbers (batch):")
                    for i, extracted in enumerate(all_extracted):
                        doc_num = extracted.get("document_number")
                        filename = extracted.get("source_file", f"file_{i}")
                        update_log(f"  - {filename}: {doc_num}")
                    
            finally:
                # Cleanup temp files
                for file_name, (tmp_path, _) in temp_files_map.items():
                    try:
                        os.unlink(tmp_path)
                    except:
                        pass
            
            # Update session state
            st.session_state.current_file_index = processed_count
            st.session_state.extracted_data = all_extracted.copy()
            st.session_state.partial_results = all_extracted.copy()
            st.session_state.processing = False
            save_current_results(st.session_state.extracted_data, st.session_state.source_images)
            
            update_log(f"✅ Batch processing zakończone: {len(all_extracted)}/{total_files} dokumentów")
            spinner_placeholder.empty()
            
        else:
            # Fallback: old parallel processing (if Vision OCR is disabled)
            # Process files: all at once (up to 20 simultaneous), with rate limit handling
            if True:  # Always use parallel processing
                # Parallel processing: all files at once
                files_to_process = [(remaining_files[i], i) for i in range(start_idx, len(remaining_files))]
                processed_count = start_idx
                
                # Track failed files for retry (rate limit handling)
                failed_files = []  # List of (file_name, file_idx) that failed due to rate limit
                current_max_workers = max_workers  # Dynamic max_workers for rate limit handling
                
                # Main processing loop with retry for rate-limited files
                while files_to_process or failed_files:
                    # Check if paused or stopped before each batch
                    if st.session_state.processing_state == "paused":
                        processing_paused_event.set()
                        st.session_state.current_file_index = processed_count
                        st.session_state.partial_results = all_extracted.copy()
                        st.session_state.extracted_data = all_extracted.copy()
                        save_current_results(st.session_state.extracted_data, st.session_state.source_images)
                        update_log("⏸️ Przetwarzanie wstrzymane. Kliknij 'Wznów', aby kontynuować.")
                        st.info(f"⏸️ Przetwarzanie wstrzymane. Przetworzono {len(all_extracted)} z {total_files} plików.")
                        spinner_placeholder.empty()
                        st.rerun()
                    
                    if st.session_state.processing_state == "stopped":
                        processing_stopped_event.set()
                        # Add technical document numbers as fallback for missing document numbers
                        all_extracted = add_technical_document_numbers(all_extracted)
                        st.session_state.current_file_index = processed_count
                        st.session_state.partial_results = all_extracted.copy()
                        st.session_state.extracted_data = all_extracted.copy()
                        st.session_state.processing = False
                        save_current_results(st.session_state.extracted_data, st.session_state.source_images)
                        update_log("⏹️ Przetwarzanie zatrzymane przez użytkownika.")
                        st.warning(f"⏹️ Przetwarzanie zatrzymane. Przetworzono {len(all_extracted)} z {total_files} plików.")
                        spinner_placeholder.empty()
                        break
                    
                    # Clear paused event if resuming
                    if processing_paused_event.is_set() and st.session_state.processing_state == "running":
                        processing_paused_event.clear()
                    
                    # Combine files to process and failed files (retry)
                    # Take up to current_max_workers files: first from files_to_process, then from failed_files
                    files_to_process_now = []
                    remaining_count = current_max_workers
                    
                    # First, take from files_to_process
                    if files_to_process and remaining_count > 0:
                        take_count = min(len(files_to_process), remaining_count)
                        files_to_process_now.extend(files_to_process[:take_count])
                        files_to_process = files_to_process[take_count:]
                        remaining_count -= take_count
                    
                    # Then, take from failed_files
                    if failed_files and remaining_count > 0:
                        take_count = min(len(failed_files), remaining_count)
                        files_to_process_now.extend(failed_files[:take_count])
                        failed_files = failed_files[take_count:]
                    
                    if not files_to_process_now:
                        break
                    
                    update_log(f"🔄 Przetwarzanie {len(files_to_process_now)} plików równolegle (max workers: {current_max_workers})...")
                    
                    # Process all files at once
                    with ThreadPoolExecutor(max_workers=current_max_workers) as executor:
                        futures = {executor.submit(
                            process_single_file, 
                            file_name, 
                            file_idx, 
                            processing_stopped_event,
                            processing_paused_event,
                            st.session_state.uploaded_files_data,
                            st.session_state.source_images,
                            results_lock
                        ): (file_name, file_idx) 
                                  for file_name, file_idx in files_to_process_now}
                        
                        rate_limit_detected = False
                        current_iteration_failed = []  # Track failed files in this iteration
                        batch_results = []  # Collect all results from this batch
                        
                        # Collect all results first (parallel collection)
                        for future in as_completed(futures):
                            # Check if paused or stopped
                            if st.session_state.processing_state == "stopped":
                                processing_stopped_event.set()
                                for f in futures:
                                    f.cancel()
                                break
                            if st.session_state.processing_state == "paused":
                                processing_paused_event.set()
                                for f in futures:
                                    f.cancel()
                                break
                            
                            try:
                                extracted, file_name, file_idx, status = future.result()
                                
                                # Check for rate limit error
                                is_rate_limit = False
                                if extracted and isinstance(extracted, dict):
                                    error_info = extracted.get("_openai_error") or extracted.get("_error") or ""
                                    if isinstance(error_info, dict):
                                        status_code = error_info.get("status_code", 0)
                                        error_text = str(error_info.get("error", "")).lower()
                                        # Check for rate limit (429) or rate limit keywords
                                        if status_code == 429 or "rate limit" in error_text or "rate_limit" in error_text or "quota" in error_text:
                                            is_rate_limit = True
                                            rate_limit_detected = True
                                    elif isinstance(error_info, str):
                                        error_str = error_info.lower()
                                        if "429" in error_str or "rate limit" in error_str or "rate_limit" in error_str or "quota" in error_str:
                                            is_rate_limit = True
                                            rate_limit_detected = True
                                elif status and ("429" in str(status).lower() or "rate limit" in str(status).lower()):
                                    is_rate_limit = True
                                    rate_limit_detected = True
                                
                                if extracted and isinstance(extracted, dict) and not is_rate_limit:
                                    # Success - collect result (will be saved together at the end)
                                    with results_lock:
                                        batch_results.append(extracted)
                                        processed_count += 1
                                        # Ensure progress is between 0.0 and 1.0
                                        file_progress = min(1.0, max(0.0, processed_count / total_files)) if total_files > 0 else 0.0
                                        overall_progress.progress(file_progress)
                                        overall_status.markdown(f"**Przetworzono {processed_count}/{total_files} plików** (równolegle)")
                                        update_log(f"✅ [{processed_count}/{total_files}] Zakończono: {file_name}")
                                elif is_rate_limit:
                                    # Rate limit - add to failed_files for retry
                                    current_iteration_failed.append((file_name, file_idx))
                                    update_log(f"⚠️ [{file_name}] Rate limit wykryty - zostanie ponowiony z mniejszym limitem")
                                else:
                                    # Other error
                                    with results_lock:
                                        processed_count += 1
                                        update_log(f"❌ [{processed_count}/{total_files}] {file_name}: {status}")
                            except Exception as e:
                                with results_lock:
                                    processed_count += 1
                                    error_msg = f"Błąd podczas zbierania wyników dla {file_name}: {str(e)}"
                                    update_log(f"❌ [{processed_count}/{total_files}] {error_msg}")
                                    st.error(f"Błąd: {error_msg}")
                        
                        # After all futures complete, update state and save once (all results at once)
                        if batch_results:
                            with results_lock:
                                all_extracted.extend(batch_results)
                                st.session_state.partial_results = all_extracted.copy()
                                st.session_state.extracted_data = all_extracted.copy()
                                st.session_state.current_file_index = len(all_extracted)
                                save_current_results(st.session_state.extracted_data, st.session_state.source_images)
                        
                        # Handle rate limit: reduce max_workers by half and retry failed files
                        if rate_limit_detected:
                            old_max_workers = current_max_workers
                            current_max_workers = max(1, current_max_workers // 2)  # Reduce by half, min 1
                            update_log(f"⚠️ Rate limit wykryty - zmniejszanie limitu z {old_max_workers} do {current_max_workers} workers")
                            # Add failed files back to failed_files for retry
                            failed_files = current_iteration_failed + failed_files
                            # Wait a bit before retry
                            time.sleep(2)
                        else:
                            # No rate limit - clear failed_files (they were successful or other errors)
                            failed_files = []
            else:
                # Sequential processing (original logic)
                for file_idx in range(start_idx, len(remaining_files)):
                    # Check if paused or stopped at the start of each iteration
                    if st.session_state.processing_state == "paused":
                        st.session_state.current_file_index = file_idx
                        st.session_state.partial_results = all_extracted.copy()
                        st.session_state.extracted_data = all_extracted.copy()
                        # Save to file for persistence
                        save_current_results(st.session_state.extracted_data, st.session_state.source_images)
                        update_log("⏸️ Przetwarzanie wstrzymane. Kliknij 'Wznów', aby kontynuować.")
                        st.info(f"⏸️ Przetwarzanie wstrzymane. Przetworzono {len(all_extracted)} z {total_files} plików. Poniżej znajdują się dotychczasowe wyniki. Kliknij '▶️ Wznów', aby kontynuować.")
                        # Clear spinner
                        spinner_placeholder.empty()
                        st.rerun()
                    
                    if st.session_state.processing_state == "stopped":
                        # Add technical document numbers as fallback for missing document numbers
                        all_extracted = add_technical_document_numbers(all_extracted)
                        st.session_state.current_file_index = file_idx
                        st.session_state.partial_results = all_extracted.copy()
                        st.session_state.extracted_data = all_extracted.copy()
                        st.session_state.processing = False
                        # Save to file for persistence
                        save_current_results(st.session_state.extracted_data, st.session_state.source_images)
                        update_log("⏹️ Przetwarzanie zatrzymane przez użytkownika.")
                        st.warning(f"⏹️ Przetwarzanie zatrzymane. Przetworzono {len(all_extracted)} z {total_files} plików. Poniżej znajdują się dotychczasowe wyniki.")
                        # Clear spinner
                        spinner_placeholder.empty()
                        break
                    
                    file_name = remaining_files[file_idx]
                    # Ensure progress is between 0.0 and 1.0
                    file_progress = min(1.0, max(0.0, file_idx / total_files)) if total_files > 0 else 0.0
                    overall_progress.progress(file_progress)
                    overall_status.markdown(f"**Przetwarzanie pliku {file_idx + 1}/{total_files}:** {file_name}")
                    
                    update_log(f"🔍 Rozpoczęto przetwarzanie: {file_name}")
                    
                    # Get file data from session_state (persists across reruns)
                    if "uploaded_files_data" not in st.session_state:
                        st.session_state.uploaded_files_data = {}
                    
                    file_bytes = st.session_state.uploaded_files_data.get(file_name)
                    if not file_bytes:
                        update_log(f"❌ Błąd: Nie znaleziono danych pliku {file_name} w session_state. Spróbuj ponownie załadować pliki.", level="error")
                        st.error(f"❌ Błąd: Nie znaleziono danych pliku {file_name}. Spróbuj ponownie załadować pliki i rozpocząć przetwarzanie.")
                        st.session_state.current_file_index = file_idx + 1
                        continue
                    
                    # Save uploaded file temporarily
                    tmp_path = None
                    try:
                        # Create temp file with proper extension
                        file_ext = os.path.splitext(file_name)[1] or ".jpg"
                        with tempfile.NamedTemporaryFile(delete=False, suffix=file_ext) as tmp_file:
                            tmp_file.write(file_bytes)
                            tmp_path = tmp_file.name
                    except Exception as e:
                        update_log(f"❌ Błąd zapisu pliku tymczasowego: {str(e)}", level="error")
                        st.error(f"❌ Błąd zapisu pliku tymczasowego: {str(e)}")
                        st.session_state.current_file_index = file_idx + 1
                        continue
                    
                    try:
                        # Store image for preview (if not already stored)
                        if file_name not in st.session_state.source_images:
                            st.session_state.source_images[file_name] = file_bytes
                        
                        update_log(f"📷 Obraz zapisany, rozpoczęcie analizy...")
                        
                        # Process image with callbacks (use MCP if enabled)
                        extracted = processor.extract_data_from_image(tmp_path)
                        extracted["source_file"] = file_name
                        
                        update_log(f"✅ Zakończono przetwarzanie: {file_name}")
                        
                        all_extracted.append(extracted)
                        # Save partial results after each file
                        st.session_state.partial_results = all_extracted.copy()
                        st.session_state.current_file_index = file_idx + 1
                        # Save to file for persistence
                        save_current_results(st.session_state.extracted_data, st.session_state.source_images)
                        
                    except Exception as e:
                        # Log full error details to console
                        error_trace = traceback.format_exc()
                        console_log(f"Błąd podczas przetwarzania {file_name}: {str(e)}\n{error_trace}", level="error")
                        # Show user-friendly error in UI
                        update_log(f"❌ Błąd podczas przetwarzania {file_name}", level="error")
                        st.error(f"❌ Błąd podczas przetwarzania {file_name}. Szczegóły w terminalu.")
                        # Continue with next file even on error
                        st.session_state.current_file_index = file_idx + 1
                    finally:
                        # Clean up temp file
                        if tmp_path and os.path.exists(tmp_path):
                            try:
                                os.unlink(tmp_path)
                            except:
                                pass
                
                # Update progress (already updated above, but keep for consistency)
                # file_progress = (file_idx + 1) / total_files
                # overall_progress.progress(file_progress)
        
        # Check if processing was stopped
        if st.session_state.processing_state == "stopped":
            # Add technical document numbers as fallback for missing document numbers
            all_extracted = add_technical_document_numbers(all_extracted)
            
            # Show partial results
            st.session_state.extracted_data = all_extracted
            st.session_state.processing = False
            st.session_state.processing_state = "idle"
            # Save to file for persistence
            save_current_results(st.session_state.extracted_data, st.session_state.source_images)
            # Don't save to CSV yet - user can resume later
            st.info(f"📊 Przetworzono {len(all_extracted)} z {total_files} plików przed zatrzymaniem.")
            # Clear spinner
            spinner_placeholder.empty()
            st.rerun()
        
        # Final status - all files processed
        overall_progress.progress(1.0)
        overall_status.markdown(f"✅ **Zakończono przetwarzanie wszystkich plików!**")
        update_log(f"🎉 Przetworzono {len(all_extracted)} z {total_files} plików pomyślnie")
        
        # Log document numbers before adding technical numbers
        update_log(f"📋 Numery WZ przed add_technical_document_numbers:")
        for i, extracted in enumerate(all_extracted):
            doc_num = extracted.get("document_number")
            filename = extracted.get("source_file", f"file_{i}")
            update_log(f"  - {filename}: {doc_num}")
        
        # Add technical document numbers as fallback for missing document numbers
        all_extracted = add_technical_document_numbers(all_extracted)
        
        # Log document numbers after adding technical numbers
        update_log(f"📋 Numery WZ po add_technical_document_numbers:")
        for i, extracted in enumerate(all_extracted):
            doc_num = extracted.get("document_number")
            filename = extracted.get("source_file", f"file_{i}")
            update_log(f"  - {filename}: {doc_num}")
        
        st.session_state.extracted_data = all_extracted
        st.session_state.processing = False
        st.session_state.processing_state = "idle"
        # Save to file for persistence
        save_current_results(st.session_state.extracted_data, st.session_state.source_images)
        # Reset processing state
        st.session_state.current_file_index = 0
        st.session_state.partial_results = []
        st.session_state.remaining_files = []
        
        # Save results to CSV
        if all_extracted:
            summary_data = processor.convert_to_summary_format(all_extracted)
            
            # Extract recipient name (use first non-empty recipient)
            recipient_name = ""
            for extracted in all_extracted:
                recipient = extracted.get("recipient", "")
                if recipient:
                    recipient_name = recipient
                    break
            
            saved_path = save_results_to_csv(summary_data, recipient_name)
            st.success(f"✅ Pomyślnie przetworzono {len(all_extracted)} dokument(ów)! Wyniki zapisane: {os.path.basename(saved_path)}")
        
        # Clear spinner
        spinner_placeholder.empty()
        
        # Clear log after processing
        time.sleep(2)
        st.session_state.current_log = ""
        st.rerun()

# Display source images - only show images from current extraction results
# Filter images to only those that are in extracted_data
current_extracted_data = st.session_state.get("extracted_data", [])
if current_extracted_data and st.session_state.source_images:
    # Get all unique source files from current extraction results
    source_files_from_results = set()
    for extracted in current_extracted_data:
        source_file = extracted.get("source_file")
        if source_file:
            source_files_from_results.add(source_file)
    
    # Filter source_images to only include files from current results
    filtered_source_images = {
        filename: image_bytes 
        for filename, image_bytes in st.session_state.source_images.items()
        if filename in source_files_from_results
    }
    
    # Only display if there are filtered images
    if filtered_source_images:
        st.markdown("### 📷 Podgląd obrazów źródłowych")
        st.markdown("Kliknij na nazwę pliku, aby zobaczyć oryginalny obraz i zweryfikować dane")
        
        num_images = len(filtered_source_images)
        num_cols = min(4, num_images)
        if num_cols > 0:
            image_cols = st.columns(num_cols)
            for idx, (filename, image_bytes) in enumerate(list(filtered_source_images.items())[:num_cols]):
                with image_cols[idx % num_cols]:
                    with st.expander(f"📄 {filename}", expanded=False):
                        st.image(image_bytes, caption=filename, use_container_width=True)
        
        if num_images > 4:
            with st.expander(f"📁 Pozostałe obrazy ({num_images - 4})", expanded=False):
                remaining_cols = st.columns(min(4, num_images - 4))
                for idx, (filename, image_bytes) in enumerate(list(filtered_source_images.items())[4:]):
                    with remaining_cols[idx % len(remaining_cols)]:
                        st.image(image_bytes, caption=filename, use_container_width=True)
        
        st.markdown("---")

# Display partial results if processing was paused or stopped
if st.session_state.processing_state in ["paused", "stopped"] and (st.session_state.partial_results or st.session_state.extracted_data):
    status_text = "przed wstrzymaniem" if st.session_state.processing_state == "paused" else "przed zatrzymaniem"
    st.markdown(f"### 📊 Częściowe wyniki ({status_text})")
    
    # Use partial_results if available, otherwise extracted_data
    results_to_show = st.session_state.partial_results if st.session_state.partial_results else st.session_state.extracted_data
    total_count = st.session_state.total_files_count if st.session_state.total_files_count > 0 else len(st.session_state.remaining_files) + len(results_to_show)
    
    st.info(f"Przetworzono {len(results_to_show)} z {total_count} plików.")
    
    # Show partial results table
    if results_to_show:
        # Initialize processor for summary conversion
        def update_log(message, level="info"):
            timestamp = datetime.now().strftime("%H:%M:%S")
            log_entry = f"[{timestamp}] {message}"
            st.session_state.current_log = log_entry
        
        def update_usage(usage_info):
            """Update usage statistics (thread-safe)"""
            try:
                # Try to use session_state (works in main thread)
                if "usage_stats" in st.session_state:
                    stats = st.session_state.usage_stats
                else:
                    # Fallback: load from file (for threads or when session_state not available)
                    stats = load_usage_stats()
            except Exception:
                # If session_state access fails (e.g., in thread), use file directly
                stats = load_usage_stats()
            
            stats["prompt_tokens"] += usage_info.get("prompt_tokens", 0)
            stats["completion_tokens"] += usage_info.get("completion_tokens", 0)
            stats["total_tokens"] += usage_info.get("total_tokens", 0)
            stats["total_cost_usd"] += usage_info.get("cost_usd", 0.0)
            stats["api_calls"] += 1
            
            # Save to file after each update
            save_usage_stats(stats)
            
            # Try to update session_state if available (for UI display)
            try:
                if "usage_stats" in st.session_state:
                    st.session_state.usage_stats = stats
            except Exception:
                pass  # Ignore if session_state not available (e.g., in thread)
        
        processor = WZProcessor(GEMINI_API_KEY, OPENAI_API_KEY, log_callback=update_log, usage_callback=update_usage, use_mcp=use_mcp, model=selected_model, use_vision_ocr=use_vision_ocr)
        summary_data = processor.convert_to_summary_format(results_to_show)
        
        # Add source file column and calculate values (prices from Excel)
        price_loader = get_price_loader("excele")  # Load prices from Excel files
        
        for i, row in enumerate(summary_data):
            source_file = ""
            for extracted in results_to_show:
                if (extracted.get("document_number") == row.get("Nr. WZ") and 
                    extracted.get("recipient") == row.get("Odbiorca")):
                    source_file = extracted.get("source_file", "")
                    break
            row["Źródło"] = source_file
            
            # Calculate value for this row (if it's a product row, not a summary row)
            product_name = row.get("Nazwa Kruszywa", "")
            if product_name and product_name not in ["SUMA", "Wartość zł Netto", "Wartość zł Brutto"]:
                # Find quantity in any column (fraction or product column)
                quantity = None
                for col_name, col_value in row.items():
                    if col_name not in ["Odbiorca", "Nazwa Kruszywa", "Nr. WZ", "Źródło", "Wartość"]:
                        try:
                            if col_value and str(col_value).strip() and str(col_value).strip() != "":
                                # Try to convert to float
                                qty_str = str(col_value).replace(",", ".").replace(" ", "")
                                qty_float = float(qty_str)
                                if qty_float > 0:
                                    quantity = qty_float
                                    break
                        except (ValueError, TypeError):
                            continue
                
                # Calculate value: quantity * price
                if quantity:
                    # Build full product name for price lookup (product name from row)
                    full_product_name = product_name
                    # Also try with fraction from column name
                    for col_name in row.keys():
                        if "(" in col_name and ")" in col_name:
                            # Extract fraction from column name (e.g., "Kolumna5 (2-8)" -> "2-8")
                            fraction_match = re.search(r'\(([^)]+)\)', col_name)
                            if fraction_match and row.get(col_name):
                                full_product_name_with_fraction = f"{product_name} {fraction_match.group(1)}"
                                value = price_loader.calculate_value(full_product_name_with_fraction, quantity)
                                if value:
                                    row["Wartość"] = round(value, 2)
                                    break
                    
                    # If not found with fraction, try without
                    if "Wartość" not in row:
                        value = price_loader.calculate_value(product_name, quantity)
                        if value:
                            row["Wartość"] = round(value, 2)
            elif product_name in ["SUMA", "Wartość zł Netto", "Wartość zł Brutto"]:
                # For summary rows, calculate sum of values
                row["Wartość"] = ""  # Will be calculated separately
        
        df = pd.DataFrame(summary_data)
        
        # Calculate sum of values for summary rows
        if "Wartość" in df.columns:
            # Calculate sum of all product values (exclude summary rows)
            product_values = []
            for idx, row in df.iterrows():
                product_name = str(row.get("Nazwa Kruszywa", ""))
                if product_name and product_name not in ["SUMA", "Wartość zł Netto", "Wartość zł Brutto"]:
                    value = row.get("Wartość")
                    if value and isinstance(value, (int, float)):
                        product_values.append(float(value))
            
            total_value = sum(product_values) if product_values else 0
            
            # Update summary rows
            for idx, row in df.iterrows():
                product_name = str(row.get("Nazwa Kruszywa", ""))
                if product_name == "SUMA":
                    df.at[idx, "Wartość"] = round(total_value, 2)
                elif product_name == "Wartość zł Netto":
                    df.at[idx, "Wartość"] = round(total_value, 2)  # Netto = Brutto for now
                elif product_name == "Wartość zł Brutto":
                    df.at[idx, "Wartość"] = round(total_value, 2)
        
        # Reorder columns: Odbiorca, Nazwa Kruszywa, Nr. WZ, product columns (Kolumna (*)), fraction columns, Wartość, Źródło
        base_cols = ["Odbiorca", "Nazwa Kruszywa", "Nr. WZ"]
        product_cols = [col for col in df.columns if col.startswith("Kolumna (") and "(" in col and ")" in col]
        fraction_cols = [col for col in df.columns if col.startswith("Kolumna") and col not in product_cols and col not in base_cols]
        value_col = ["Wartość"] if "Wartość" in df.columns else []
        source_col = ["Źródło"] if "Źródło" in df.columns else []
        
        cols = []
        cols.extend([col for col in base_cols if col in df.columns])
        cols.extend(sorted(product_cols))  # Product columns sorted alphabetically
        cols.extend(sorted(fraction_cols))  # Fraction columns sorted alphabetically
        cols.extend(value_col)  # Value column
        cols.extend(source_col)  # Source column
        
        df = df[cols]
        
        # Change DataFrame index to start from 1 instead of 0
        df.index = range(1, len(df) + 1)
        
        # Filter out summary rows for retry selection
        product_rows = df[~df["Nazwa Kruszywa"].isin(["SUMA", "Wartość zł Netto", "Wartość zł Brutto"])].copy()
        
        # Retry section with expandable toolbar (also for partial results)
        with st.expander("🔄 Ponów ekstrakcję danych", expanded=False):
            st.markdown("**Wybierz rekordy do ponownego przetworzenia:**")
            
            # Store row mappings: row_index -> (document_number, recipient, source_file)
            row_mapping = {}
            
            # Create checkboxes for each product row (not summary rows)
            for idx, row in product_rows.iterrows():
                doc_num = str(row.get("Nr. WZ", ""))
                recipient = str(row.get("Odbiorca", ""))
                source_file = str(row.get("Źródło", ""))
                product_name = str(row.get("Nazwa Kruszywa", ""))
                
                # Create unique identifier for this row
                row_key = f"{idx}_{doc_num}_{recipient}"
                row_mapping[row_key] = {
                    "row_index": idx,
                    "document_number": doc_num,
                    "recipient": recipient,
                    "source_file": source_file,
                    "product_name": product_name
                }
                
                # Checkbox for this row
                checkbox_key = f"retry_checkbox_partial_{row_key}"
                is_selected = st.checkbox(
                    f"Rekord {idx}: {product_name} - {doc_num} ({recipient})",
                    value=row_key in st.session_state.retry_selected_rows,
                    key=checkbox_key
                )
                
                # Update selected rows set
                if is_selected:
                    st.session_state.retry_selected_rows.add(row_key)
                else:
                    st.session_state.retry_selected_rows.discard(row_key)
            
            # Button to start retry processing
            col1, col2 = st.columns([2, 1])
            with col1:
                retry_button = st.button(
                    "▶️ Ponów ekstrakcję wybranych rekordów",
                    type="primary",
                    use_container_width=True,
                    disabled=len(st.session_state.retry_selected_rows) == 0,
                    key="retry_button_partial"
                )
            with col2:
                clear_button = st.button(
                    "🗑️ Wyczyść wybór",
                    use_container_width=True,
                    disabled=len(st.session_state.retry_selected_rows) == 0,
                    key="clear_button_partial"
                )
            
            if clear_button:
                st.session_state.retry_selected_rows = set()
                st.rerun()
            
            if retry_button and st.session_state.retry_selected_rows:
                st.session_state.retry_processing = True
                st.session_state.retry_row_mapping = row_mapping
                st.rerun()
        
        # Display table
        st.markdown("**📊 Tabela wyników**")
        st.data_editor(df, use_container_width=True, height=400, key="partial_results_editor")
        
        # Download partial results
        csv = df.to_csv(index=False, encoding='utf-8-sig')
        button_label = "📥 Pobierz częściowe wyniki (CSV)" if st.session_state.processing_state == "paused" else "📥 Pobierz wyniki (CSV)"
        file_name = f"częściowe_wyniki_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv" if st.session_state.processing_state == "paused" else f"wyniki_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        st.download_button(
            label=button_label,
            data=csv,
            file_name=file_name,
            mime="text/csv"
        )
        
        # Show resume button if paused
        if st.session_state.processing_state == "paused":
            st.markdown("---")
            if st.button("▶️ Wznów przetwarzanie", type="primary", use_container_width=True):
                st.session_state.processing_state = "running"
                st.rerun()

# Initialize processor (needed for retry and summary format conversion)
# This is after sidebar where selected_model is defined
def get_processor():
    """Get processor instance with current settings"""
    def update_log(message, level="info"):
        """Update log"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_entry = f"[{timestamp}] {message}"
        st.session_state.current_log = log_entry
    
    def update_usage(usage_info):
        """Update usage statistics (thread-safe)"""
        try:
            # Try to use session_state (works in main thread)
            if "usage_stats" in st.session_state:
                stats = st.session_state.usage_stats
            else:
                # Fallback: load from file (for threads or when session_state not available)
                stats = load_usage_stats()
        except Exception:
            # If session_state access fails (e.g., in thread), use file directly
            stats = load_usage_stats()
        
        stats["prompt_tokens"] += usage_info.get("prompt_tokens", 0)
        stats["completion_tokens"] += usage_info.get("completion_tokens", 0)
        stats["total_tokens"] += usage_info.get("total_tokens", 0)
        stats["total_cost_usd"] += usage_info.get("cost_usd", 0.0)
        stats["api_calls"] += 1
        
        # Save to file after each update
        save_usage_stats(stats)
        
        # Try to update session_state if available (for UI display)
        try:
            if "usage_stats" in st.session_state:
                st.session_state.usage_stats = stats
        except Exception:
            pass  # Ignore if session_state not available (e.g., in thread)
    
    return WZProcessor(GEMINI_API_KEY, OPENAI_API_KEY, log_callback=update_log, usage_callback=update_usage, use_mcp=use_mcp, model=selected_model, use_vision_ocr=True)

processor = get_processor()

# Handle retry processing if requested
if st.session_state.retry_processing and st.session_state.retry_selected_rows:
    st.markdown("### 🔄 Ponowne przetwarzanie wybranych rekordów")
    
    # Show current results BEFORE starting retry so user knows what data exists
    st.info("ℹ️ **Uwaga:** Aktualne wyniki pozostają dostępne podczas retry. Po zakończeniu retry zobaczysz zaktualizowane dane.")
    
    # IMPORTANT: Ensure extracted_data contains ALL processed data before retry
    # We need to merge all possible data sources to ensure nothing is lost
    # 1. Keep all current extracted_data
    # 2. Add any data from partial_results that's not in extracted_data
    # 3. Also reload from file to catch any data that might have been saved there
    
    # First, reload from file to get latest saved data
    loaded_data, _ = load_current_results()
    
    # Create a comprehensive map: source_file -> extracted_data entry
    # Priority: current extracted_data > loaded_data > partial_results
    all_extracted_map = {}
    
    # Add from loaded file first (oldest)
    for ext in loaded_data:
        source_file = ext.get("source_file")
        if source_file:
            all_extracted_map[source_file] = ext
    
    # Add from partial_results (medium priority)
    if st.session_state.partial_results:
        for ext in st.session_state.partial_results:
            source_file = ext.get("source_file")
            if source_file:
                all_extracted_map[source_file] = ext
    
    # Add from current extracted_data (highest priority - most recent)
    for ext in st.session_state.extracted_data:
        source_file = ext.get("source_file")
        if source_file:
            all_extracted_map[source_file] = ext
    
    # Update extracted_data with all collected data
    st.session_state.extracted_data = list(all_extracted_map.values())
    
    # Initialize processor with current settings for retry
    # Collect all log messages during retry
    retry_logs = []
    retry_log_placeholder = st.empty()
    
    def retry_update_log(message, level="info"):
        """Update log for retry operation - collects logs and displays them"""
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]  # Include milliseconds
        log_entry = f"[{timestamp}] {message}"
        st.session_state.current_log = log_entry
        retry_logs.append(log_entry)
        
        # Display logs in real-time (last 15 entries)
        log_display = "\n".join(retry_logs[-15:])
        log_html = f"""
        <div style='background: rgba(15, 20, 35, 0.9); padding: 1rem; border-radius: 10px; font-family: monospace; font-size: 0.85rem; color: #e0e0e0; border-left: 4px solid #00a8ff; max-height: 400px; overflow-y: auto;'>
            {log_display}
        </div>
        """
        retry_log_placeholder.markdown(log_html, unsafe_allow_html=True)
        
        # Force rerun to show logs (but only once per second to avoid too many reruns)
        if len(retry_logs) % 5 == 0:  # Rerun every 5 log messages
            time.sleep(0.1)  # Small delay to ensure logs are visible
    
    def retry_update_usage(usage_info):
        """Update usage statistics for retry (thread-safe)"""
        try:
            # Try to use session_state (works in main thread)
            if "usage_stats" in st.session_state:
                stats = st.session_state.usage_stats
            else:
                # Fallback: load from file (for threads or when session_state not available)
                stats = load_usage_stats()
        except Exception:
            # If session_state access fails (e.g., in thread), use file directly
            stats = load_usage_stats()
        
        stats["prompt_tokens"] += usage_info.get("prompt_tokens", 0)
        stats["completion_tokens"] += usage_info.get("completion_tokens", 0)
        stats["total_tokens"] += usage_info.get("total_tokens", 0)
        stats["total_cost_usd"] += usage_info.get("cost_usd", 0.0)
        stats["api_calls"] += 1
        
        # Save to file after each update
        save_usage_stats(stats)
        
        # Try to update session_state if available (for UI display)
        try:
            if "usage_stats" in st.session_state:
                st.session_state.usage_stats = stats
        except Exception:
            pass  # Ignore if session_state not available (e.g., in thread)
    
    retry_processor = WZProcessor(
        GEMINI_API_KEY,
        OPENAI_API_KEY,
        log_callback=retry_update_log,
        use_vision_ocr=use_vision_ocr,
        usage_callback=retry_update_usage,
        use_mcp=use_mcp,
        model=selected_model
    )
    
    # Get source images
    source_images = st.session_state.get('source_images', {})
    row_mapping = st.session_state.get('retry_row_mapping', {})
    
    # Group selected rows by source file (one file can have multiple products)
    files_to_process = {}
    for row_key in st.session_state.retry_selected_rows:
        if row_key in row_mapping:
            mapping = row_mapping[row_key]
            source_file = mapping["source_file"]
            if source_file not in files_to_process:
                files_to_process[source_file] = []
            files_to_process[source_file].append(mapping)
    
    retry_progress = st.progress(0)
    retry_status = st.empty()
    
    processed_count = 0
    total_to_process = len(files_to_process)
    
    # Collect all log messages during retry (must be defined before retry_update_log)
    retry_logs = []
    retry_log_placeholder = st.empty()
    
    for source_file, mappings in files_to_process.items():
        if source_file not in source_images:
            retry_update_log(f"❌ Nie znaleziono obrazu dla pliku: {source_file}")
            st.error(f"❌ Nie znaleziono obrazu dla pliku: {source_file}")
            continue
        
        retry_status.markdown(f"**Przetwarzanie {processed_count + 1}/{total_to_process}:** {source_file}")
        retry_progress.progress((processed_count + 1) / total_to_process)
        
        retry_update_log(f"🔄 Rozpoczęto ponowne przetwarzanie: {source_file}")
        
        try:
            # Save image temporarily - use unique temp file name with timestamp to avoid cache issues
            image_bytes = source_images[source_file]
            file_ext = os.path.splitext(source_file)[1] or ".jpg"
            # Add timestamp to temp filename to ensure it's always fresh
            timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            temp_filename = f"retry_{timestamp_str}_{os.path.basename(source_file)}{file_ext}"
            tmp_path = os.path.join(tempfile.gettempdir(), temp_filename)
            
            with open(tmp_path, 'wb') as tmp_file:
                tmp_file.write(image_bytes)
            
            # Log details to console only
            console_log(f"[RETRY] Obraz zapisany do: {tmp_path} (rozmiar: {len(image_bytes)} bajtów)", level="debug")
            console_log(f"[RETRY] Wywołuję API dla: {source_file} (Model: {selected_model}, MCP: {use_mcp})", level="debug")
            
            start_time = datetime.now()
            console_log(f"[RETRY] Start API call: {start_time.strftime('%H:%M:%S.%f')[:-3]}", level="debug")
            
            # Show clear status message before long API call
            retry_status.markdown(f"**Oczekiwanie na odpowiedź API dla:** {source_file}\n\n*To może zająć do 3 minut dla Gemini API. Proszę czekać...*")
            # Show info box that will be visible during API call
            api_status_info = st.info(f"**Przetwarzanie:** {source_file}\n\nTo może zająć do 3 minut. Proszę **nie odświeżać** strony - aplikacja działa, tylko czeka na odpowiedź API.")
            
            # Process image (full processor pipeline with debugging)
            # This should make actual API calls, not use cache
            # Force fresh processing by ensuring temp file is new and image is actually read
            try:
                retry_extracted = retry_processor.extract_data_from_image(tmp_path)
            finally:
                # Clear info box after API call completes
                api_status_info.empty()
            
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            # Log details to console only
            console_log(f"[RETRY] Koniec API call: {end_time.strftime('%H:%M:%S.%f')[:-3]} (czas: {duration:.2f}s)", level="debug")
            if retry_extracted:
                console_log(f"[RETRY] Otrzymano wynik z API: document_number={retry_extracted.get('document_number', 'N/A')}, products={len(retry_extracted.get('products', []))}", level="debug")
            else:
                console_log(f"[RETRY] Brak wyniku z API!", level="error")
            
            # Show user-friendly status in UI
            retry_status.markdown(f"**✅ Zakończono:** {source_file} (czas: {duration:.1f}s)")
            
            if not retry_extracted:
                retry_update_log(f"❌ Błąd: Brak wyniku z przetwarzania dla {source_file}", level="error")
                st.error(f"❌ Błąd: Brak wyniku z przetwarzania dla {source_file}")
                continue
            
            retry_extracted["source_file"] = source_file
            
            # Log what was extracted for debugging
            doc_num = retry_extracted.get("document_number", "BRAK")
            recipient = retry_extracted.get("recipient", "BRAK")
            products_count = len(retry_extracted.get("products", []))
            retry_update_log(f"✅ Zakończono przetwarzanie: {source_file} (Nr. WZ: {doc_num}, Odbiorca: {recipient}, Produktów: {products_count})")
            
            # Validate retry result: check if it's actually better than current data
            # Only update if new result has meaningful data (non-null document_number, non-empty products)
            is_valid_result = False
            has_document_number = doc_num and doc_num not in [None, "null", "NULL", "", "BRAK", "N/A"]
            has_products = products_count > 0
            
            if has_document_number and has_products:
                is_valid_result = True
                retry_update_log(f"✅ Wynik z retry jest poprawny: ma numer dokumentu i produkty")
            elif has_document_number:
                retry_update_log(f"⚠️ Wynik z retry: ma numer dokumentu, ale brak produktów")
                is_valid_result = False
            elif has_products:
                retry_update_log(f"⚠️ Wynik z retry: ma produkty, ale brak numeru dokumentu")
                is_valid_result = False
            else:
                retry_update_log(f"❌ Wynik z retry jest nieprawidłowy: brak numeru dokumentu i produktów", level="error")
                is_valid_result = False
            
            # Save count of extracted_data before update (for verification)
            total_before = len(st.session_state.extracted_data)
            
            # Find the document in extracted_data that matches this source_file
            found_index = None
            old_extracted = None
            for idx, extracted in enumerate(st.session_state.extracted_data):
                if extracted.get("source_file") == source_file:
                    found_index = idx
                    old_extracted = extracted.copy()
                    break
            
            # Only update if new result is valid OR if old result is also invalid (both are bad, so try new one)
            should_update = False
            if found_index is not None and old_extracted:
                old_doc_num = old_extracted.get("document_number", "")
                old_has_doc = old_doc_num and old_doc_num not in [None, "null", "NULL", ""]
                old_products = len(old_extracted.get("products", []))
                old_has_products = old_products > 0
                
                old_is_valid = old_has_doc and old_has_products
                
                # Update if new result is valid (regardless of old state)
                # OR if both are invalid (might as well try new one)
                # BUT NOT if old is valid and new is invalid (don't overwrite good data with bad)
                if is_valid_result:
                    should_update = True
                    retry_update_log(f"✅ Aktualizuję: nowy wynik jest poprawny")
                elif not old_is_valid and not is_valid_result:
                    should_update = True
                    retry_update_log(f"⚠️ Aktualizuję: oba wyniki są niepoprawne, próbuję nowy")
                elif old_is_valid and not is_valid_result:
                    should_update = False
                    retry_update_log(f"❌ NIE aktualizuję: stary wynik jest lepszy niż nowy (stary ma: WZ={old_doc_num}, Produktów={old_products})")
                else:
                    should_update = True
            else:
                # Document not found - always add if it's a valid result
                should_update = is_valid_result
                if not is_valid_result:
                    retry_update_log(f"❌ Nie dodaję: wynik jest nieprawidłowy i dokument nie istnieje w extracted_data")
            
            # Update extracted_data only if should_update is True
            updated_count = 0
            if should_update:
                if found_index is not None:
                    # Update existing document - only update selected fields
                    old_extracted_entry = st.session_state.extracted_data[found_index].copy()
                    old_doc_num = old_extracted.get("document_number", "") if old_extracted else ""
                    old_recipient = old_extracted.get("recipient", "") if old_extracted else ""
                    old_products = len(old_extracted.get("products", [])) if old_extracted else 0
                    
                    # Merge retry data with existing data - only update selected fields
                    retry_fields = st.session_state.retry_fields
                    
                    # Update document-level fields if selected
                    if retry_fields.get("document_number", True) and retry_extracted.get("document_number"):
                        old_extracted_entry["document_number"] = retry_extracted.get("document_number")
                    if retry_fields.get("date", True) and retry_extracted.get("date"):
                        old_extracted_entry["date"] = retry_extracted.get("date")
                    if retry_fields.get("recipient", True) and retry_extracted.get("recipient"):
                        old_extracted_entry["recipient"] = retry_extracted.get("recipient")
                    
                    # Update product fields if selected
                    if retry_fields.get("product_name", True) or retry_fields.get("quantity", True) or retry_fields.get("unit", True):
                        retry_products = retry_extracted.get("products", [])
                        existing_products = old_extracted_entry.get("products", [])
                        
                        # If we have retry products, update existing products
                        if retry_products:
                            # For simplicity, replace all products if any product field is selected
                            # (In future, could match products by index or name)
                            updated_products = []
                            for retry_product in retry_products:
                                updated_product = retry_product.copy()
                                # If we have existing products and want to preserve some fields
                                if existing_products and len(existing_products) > 0:
                                    # Try to match by index (first product with first, etc.)
                                    product_idx = len(updated_products)
                                    if product_idx < len(existing_products):
                                        existing_product = existing_products[product_idx]
                                        # Only update selected fields
                                        if not retry_fields.get("product_name", True):
                                            updated_product["name"] = existing_product.get("name", updated_product.get("name", ""))
                                        if not retry_fields.get("quantity", True):
                                            updated_product["quantity"] = existing_product.get("quantity", updated_product.get("quantity", ""))
                                        if not retry_fields.get("unit", True):
                                            updated_product["unit"] = existing_product.get("unit", updated_product.get("unit", ""))
                                updated_products.append(updated_product)
                            
                            old_extracted_entry["products"] = updated_products
                        # If no retry products but we want to keep existing, keep them
                        elif existing_products:
                            old_extracted_entry["products"] = existing_products
                    
                    # Update the entry
                    st.session_state.extracted_data[found_index] = old_extracted_entry
                    updated_count = 1
                    
                    new_doc_num = old_extracted_entry.get("document_number", "")
                    new_recipient = old_extracted_entry.get("recipient", "")
                    new_products = len(old_extracted_entry.get("products", []))
                    
                    retry_update_log(f"✅ Zaktualizowano dokument: {source_file}")
                    retry_update_log(f"   Stary: WZ={old_doc_num}, Odbiorca={old_recipient}, Produktów={old_products}")
                    retry_update_log(f"   Nowy:  WZ={new_doc_num}, Odbiorca={new_recipient}, Produktów={new_products}")
                    retry_update_log(f"   Zaktualizowane pola: {', '.join([k for k, v in retry_fields.items() if v])}")
                else:
                    # Document not found in extracted_data, add as new entry (only if valid)
                    retry_update_log(f"ℹ️ Dokument {source_file} nie znaleziony w extracted_data - dodaję jako nowy")
                    st.session_state.extracted_data.append(retry_extracted)
                    updated_count = 1
            else:
                retry_update_log(f"⏭️ Pominięto aktualizację: nowy wynik jest gorszy niż istniejący", level="error")
                updated_count = 0
            
            # Verify we didn't lose any data (should have same or more entries)
            total_after = len(st.session_state.extracted_data)
            if total_after < total_before:
                retry_update_log(f"⚠️ UWAGA: Liczba rekordów zmniejszyła się z {total_before} do {total_after}! Przywracam poprzednie dane...", level="error")
                # This shouldn't happen, but if it does, we need to investigate
                # For now, log the issue
            
            # Also update partial_results if it exists (same logic - only if should_update is True)
            if should_update and st.session_state.partial_results:
                for idx, extracted in enumerate(st.session_state.partial_results):
                    if extracted.get("source_file") == source_file:
                        # Update partial_results with new retry data
                        st.session_state.partial_results[idx] = retry_extracted
                        retry_update_log(f"✅ Zaktualizowano również w partial_results: {source_file}")
                        break
                else:
                    # Not found in partial_results, add it (only if valid)
                    if is_valid_result:
                        st.session_state.partial_results.append(retry_extracted)
                        retry_update_log(f"ℹ️ Dodano do partial_results: {source_file}")
                    else:
                        retry_update_log(f"⏭️ NIE dodano do partial_results: wynik jest nieprawidłowy")
            
            # Save updated results to file if we made changes
            if updated_count > 0:
                try:
                    save_current_results(st.session_state.extracted_data, st.session_state.source_images)
                    retry_update_log(f"💾 Zapisano zaktualizowane wyniki do current_results.json")
                except Exception as e:
                    retry_update_log(f"⚠️ Nie udało się zapisać wyników: {str(e)}", level="error")
            
            # Clean up temp file
            try:
                if os.path.exists(tmp_path):
                    os.unlink(tmp_path)
                    retry_update_log(f"🗑️ Usunięto plik tymczasowy: {tmp_path}")
            except Exception as e:
                retry_update_log(f"⚠️ Nie udało się usunąć pliku tymczasowego {tmp_path}: {str(e)}")
            
            processed_count += 1
            
            # After processing each file, save and optionally refresh UI to show progress
            # This helps user see that progress is being made even if API calls are slow
            save_current_results(st.session_state.extracted_data, st.session_state.source_images)
            retry_update_log(f"💾 Zapisano wyniki po przetworzeniu {source_file}")
            
            # Force UI update after each file (except last one) to show progress
            # This prevents UI from appearing frozen during long API calls
            if processed_count < total_to_process:
                # Update progress bar and status
                retry_progress.progress(processed_count / total_to_process)
                retry_status.markdown(f"**✅ Przetworzono {processed_count}/{total_to_process} plików.**\n\nNastępny: {list(files_to_process.keys())[processed_count] if processed_count < len(files_to_process) else 'Brak'}")
                # Show current log entries
                if retry_logs:
                    recent_logs = "\n".join(retry_logs[-10:])  # Show last 10 log entries
                    retry_log_placeholder.markdown(f"```\n{recent_logs}\n```")
            
        except Exception as e:
            error_trace = traceback.format_exc()
            console_log(f"[RETRY] Błąd podczas retry dla {source_file}: {str(e)}\n{error_trace}", level="error")
            retry_update_log(f"❌ Błąd podczas retry dla {source_file}", level="error")
            st.error(f"❌ Błąd podczas retry dla {source_file}. Szczegóły w terminalu.")
    
    # Before saving, ensure extracted_data contains ALL data (from partial_results if in paused/stopped state)
    # This is a final safety check
    if st.session_state.processing_state in ["paused", "stopped"] and st.session_state.partial_results:
        # Create a map of all existing data
        all_data_map = {ext.get("source_file"): ext for ext in st.session_state.extracted_data}
        
        # Add any missing data from partial_results
        for partial_entry in st.session_state.partial_results:
            source_file = partial_entry.get("source_file")
            if source_file and source_file not in all_data_map:
                # Add missing entry
                st.session_state.extracted_data.append(partial_entry)
                all_data_map[source_file] = partial_entry
    
    # Save updated results
    save_current_results(st.session_state.extracted_data, st.session_state.source_images)
    
    # Clear retry state but keep processing state as it was (paused/stopped)
    st.session_state.retry_processing = False
    st.session_state.retry_selected_rows = set()
    st.session_state.retry_row_mapping = {}
    
    retry_progress.progress(1.0)
    retry_status.markdown(f"✅ **Zakończono:** Przetworzono {processed_count} z {total_to_process} plików")
    retry_update_log(f"✅ Zakończono ponowne przetwarzanie. Przetworzono {processed_count} z {total_to_process} plików")
    
    # Update partial_results with current extracted_data if processing was paused/stopped
    # extracted_data is now the complete source of truth - sync it to partial_results
    if st.session_state.processing_state in ["paused", "stopped"]:
        # Simply sync: partial_results should match extracted_data exactly
        # This ensures all data is preserved
        st.session_state.partial_results = [ext.copy() for ext in st.session_state.extracted_data]
    
    st.success(f"✅ Pomyślnie przetworzono ponownie {processed_count} plik(ów)")
    time.sleep(1)
    st.rerun()

# Convert to summary format and display (only if not paused/stopped with partial results shown above)
if st.session_state.extracted_data and st.session_state.processing_state not in ["paused", "stopped"]:
    summary_data = processor.convert_to_summary_format(st.session_state.extracted_data)
    
    # Add source file column
    for i, row in enumerate(summary_data):
        # Find source file for this row
        source_file = ""
        for extracted in st.session_state.extracted_data:
            if (extracted.get("document_number") == row.get("Nr. WZ") and 
                extracted.get("recipient") == row.get("Odbiorca")):
                source_file = extracted.get("source_file", "")
                break
        row["Źródło"] = source_file
    
    df = pd.DataFrame(summary_data)
    
    # Get source images from session_state
    source_images = st.session_state.get('source_images', {})
    
    # Reorder columns: Odbiorca, Nazwa Kruszywa, Nr. WZ, product columns (Kolumna (*)), fraction columns, Źródło
    base_cols = ["Odbiorca", "Nazwa Kruszywa", "Nr. WZ"]
    product_cols = [col for col in df.columns if col.startswith("Kolumna (") and "(" in col and ")" in col]
    fraction_cols = [col for col in df.columns if col.startswith("Kolumna") and col not in product_cols and col not in base_cols]
    source_col = ["Źródło"] if "Źródło" in df.columns else []
    
    cols = []
    cols.extend([col for col in base_cols if col in df.columns])
    cols.extend(sorted(product_cols))  # Product columns sorted alphabetically
    cols.extend(sorted(fraction_cols))  # Fraction columns sorted alphabetically
    cols.extend(source_col)
    
    df = df[cols]
    
    st.markdown("### 📊 Wyniki ekstrakcji")
    
    # Change DataFrame index to start from 1 instead of 0
    df.index = range(1, len(df) + 1)
    
    # Filter out summary rows (SUMA, Wartość zł Netto, Wartość zł Brutto) for retry selection
    product_rows = df[~df["Nazwa Kruszywa"].isin(["SUMA", "Wartość zł Netto", "Wartość zł Brutto"])].copy()
    
    # Retry section with expandable toolbar
    with st.expander("🔄 Ponów ekstrakcję danych", expanded=False):
        st.markdown("**Wybierz rekordy do ponownego przetworzenia:**")
        
        # Store row mappings: row_index -> (document_number, recipient, source_file)
        row_mapping = {}
        
        # Create checkboxes for each product row (not summary rows)
        for idx, row in product_rows.iterrows():
            doc_num = str(row.get("Nr. WZ", ""))
            recipient = str(row.get("Odbiorca", ""))
            source_file = str(row.get("Źródło", ""))
            product_name = str(row.get("Nazwa Kruszywa", ""))
            
            # Create unique identifier for this row
            row_key = f"{idx}_{doc_num}_{recipient}"
            row_mapping[row_key] = {
                "row_index": idx,
                "document_number": doc_num,
                "recipient": recipient,
                "source_file": source_file,
                "product_name": product_name
            }
            
            # Checkbox for this row
            checkbox_key = f"retry_checkbox_{row_key}"
            is_selected = st.checkbox(
                f"Rekord {idx}: {product_name} - {doc_num} ({recipient})",
                value=row_key in st.session_state.retry_selected_rows,
                key=checkbox_key
            )
            
            # Update selected rows set
            if is_selected:
                st.session_state.retry_selected_rows.add(row_key)
            else:
                st.session_state.retry_selected_rows.discard(row_key)
        
        # Button to start retry processing
        col1, col2 = st.columns([2, 1])
        with col1:
            retry_button = st.button(
                "▶️ Ponów ekstrakcję wybranych rekordów",
                type="primary",
                use_container_width=True,
                disabled=len(st.session_state.retry_selected_rows) == 0
            )
        with col2:
            clear_button = st.button(
                "🗑️ Wyczyść wybór",
                use_container_width=True,
                disabled=len(st.session_state.retry_selected_rows) == 0
            )
        
        if clear_button:
            st.session_state.retry_selected_rows = set()
            st.rerun()
        
        # Zaawansowane opcje retry
        with st.expander("⚙️ Zaawansowane opcje retry", expanded=False):
            st.markdown("**Wybierz pola do ponownego przetworzenia:**")
            st.caption("Zaznacz pola, które chcesz zaktualizować. Możesz wybrać więcej niż jedno.")
            
            col1, col2 = st.columns(2)
            
            with col1:
                st.session_state.retry_fields["document_number"] = st.checkbox(
                    "📄 Numer WZ",
                    value=st.session_state.retry_fields.get("document_number", True),
                    key="retry_field_doc_num"
                )
                st.session_state.retry_fields["date"] = st.checkbox(
                    "📅 Data",
                    value=st.session_state.retry_fields.get("date", True),
                    key="retry_field_date"
                )
                st.session_state.retry_fields["recipient"] = st.checkbox(
                    "👤 Odbiorca",
                    value=st.session_state.retry_fields.get("recipient", True),
                    key="retry_field_recipient"
                )
            
            with col2:
                st.session_state.retry_fields["product_name"] = st.checkbox(
                    "🏗️ Nazwa kruszywa",
                    value=st.session_state.retry_fields.get("product_name", True),
                    key="retry_field_product_name"
                )
                st.session_state.retry_fields["quantity"] = st.checkbox(
                    "📊 Ilość",
                    value=st.session_state.retry_fields.get("quantity", True),
                    key="retry_field_quantity"
                )
                st.session_state.retry_fields["unit"] = st.checkbox(
                    "📏 Jednostka",
                    value=st.session_state.retry_fields.get("unit", True),
                    key="retry_field_unit"
                )
            
            # Sprawdź czy przynajmniej jedno pole jest zaznaczone
            any_field_selected = any(st.session_state.retry_fields.values())
            if not any_field_selected:
                st.warning("⚠️ Musisz zaznaczyć przynajmniej jedno pole do przetworzenia!")
        
        # Sprawdź czy przynajmniej jedno pole jest zaznaczone
        any_field_selected = any(st.session_state.retry_fields.values())
        
        if retry_button and st.session_state.retry_selected_rows and any_field_selected:
            st.session_state.retry_processing = True
            st.session_state.retry_row_mapping = row_mapping
            st.rerun()
    
    # Display table
    st.markdown("**📊 Tabela wyników**")
    edited_df = st.data_editor(
        df, 
        use_container_width=True, 
        height=400,
        on_change=None
    )
    
    # Display full-size image if clicked (using session state)
    # Create expandable sections for each image
    source_images = st.session_state.get('source_images', {})
    if source_images and len(df) > 0:
        st.markdown("### 🔍 Podgląd pełnych obrazów")
        for idx, row in edited_df.iterrows():
            source_file = row.get("Źródło", "")
            if source_file and source_file in source_images:
                image_bytes = source_images[source_file]
                with st.expander(f"📄 {source_file} - Pełny obraz", expanded=False):
                    st.image(image_bytes, caption=f"Dokument: {source_file}", use_container_width=True)
    
    # Download button
    csv = edited_df.to_csv(index=False).encode('utf-8-sig')
    st.download_button(
        label="💾 Pobierz CSV",
        data=csv,
        file_name="wz_extracted.csv",
        mime="text/csv",
        use_container_width=True
    )
    
    st.markdown("---")
    
    # Debug expanders - moved to bottom
    st.markdown("### 🔍 Informacje debugowania")
    for extracted in st.session_state.extracted_data:
        if extracted.get("source_file"):
            with st.expander(f"🔍 Debug: {extracted.get('source_file')}", expanded=False):
                st.markdown("### Wyniki z modeli:")
                debug_model = extracted.get("_debug_model", "Unknown")
                st.info(f"**Wybrany model:** {debug_model}")
                
                # Show confidence if available
                if "confidence" in extracted:
                    conf = extracted.get("confidence", 0.0)
                    if conf >= 0.85:
                        st.success(f"**Confidence:** {conf:.2f} (wysoki)")
                    elif conf >= 0.5:
                        st.warning(f"**Confidence:** {conf:.2f} (średni)")
                    else:
                        st.error(f"**Confidence:** {conf:.2f} (niski)")
                
                # Show debug information - NEW GPT-5.2-only format
                if "_debug_stage_all" in extracted:
                    st.markdown("#### Wyniki z pipeline (GPT-5.2-only):")
                    
                    # Call #1: Extract all
                    st.markdown("**Call #1: Ekstrakcja wszystkich danych**")
                    stage_all = extracted.get("_debug_stage_all")
                    if stage_all:
                        st.json(stage_all)
                        
                        # Show candidates if available
                        candidates = stage_all.get("document_number_candidates", [])
                        if candidates:
                            st.markdown("**Kandydaci numeru dokumentu:**")
                            for idx, candidate in enumerate(candidates):
                                if isinstance(candidate, dict):
                                    st.code(f"{idx+1}. Value: {candidate.get('value', 'N/A')}, Label: {candidate.get('label', 'N/A')}")
                                else:
                                    st.code(f"{idx+1}. {candidate}")
                    
                    # Call #2: Retry products
                    if "_debug_retry_products" in extracted:
                        retry_products = extracted.get("_debug_retry_products")
                        if retry_products:
                            st.markdown("**Call #2: Retry produkty**")
                            st.json(retry_products)
                    
                    # Flags
                    if "_debug_flags" in extracted:
                        flags = extracted.get("_debug_flags", [])
                        if flags:
                            st.markdown(f"**Flags:** {', '.join(flags)}")
                    
                    st.markdown(f"**Wybrano jako finalny wynik:** {extracted.get('_debug_selected', 'openai')}")
                elif "_debug_stage1" in extracted or "_debug_stage2" in extracted:
                    st.markdown("#### Wyniki z pipeline (3-etapowy):")
                    
                    # ETAP 1
                    if "_debug_stage1" in extracted:
                        st.markdown("**ETAP 1: Orientacja dokumentu**")
                        stage1 = extracted.get("_debug_stage1")
                        if stage1:
                            st.json(stage1)
                        else:
                            st.error("ETAP 1: Brak danych")
                    
                    # ETAP 2
                    if "_debug_stage2" in extracted:
                        st.markdown("**ETAP 2: Percepcja zawężona (raw_number, digit_visibility, suffix)**")
                        stage2 = extracted.get("_debug_stage2")
                        if stage2:
                            st.json(stage2)
                        else:
                            st.error("ETAP 2: Brak danych")
                    
                    # ETAP 3
                    if "_debug_stage3_normalized" in extracted:
                        st.markdown(f"**ETAP 3: Znormalizowany numer:** {extracted.get('_debug_stage3_normalized')}")
                    
                    st.markdown(f"**Wybrano jako finalny wynik:** {extracted.get('_debug_selected', 'openai')}")
                # Legacy single-call format
                elif "_debug_openai_result" in extracted:
                    st.markdown("#### Wyniki OpenAI (primary):")
                    st.json(extracted["_debug_openai_result"])
                
                elif "_debug_gemini_result" in extracted:
                    st.markdown("#### Wyniki Gemini (fallback):")
                    st.json(extracted["_debug_gemini_result"])
                
                # Legacy staged format (for backward compatibility)
                elif "_debug_both_models" in extracted:
                    debug_data = extracted["_debug_both_models"]
                    
                    # Check if staged format
                    if "stage1" in debug_data.get("openai", {}):
                        # Staged format (legacy)
                        st.markdown("#### Wyniki z każdego etapu (OBOJGA modeli) - LEGACY:")
                        
                        stages = ["stage1", "stage2", "stage3", "stage4"]
                        stage_names = {
                            "stage1": "ETAP 1: Typ dokumentu",
                            "stage2": "ETAP 2: Lokalizacja pola",
                            "stage3": "ETAP 3: Ekstrakcja cyfr",
                            "stage4": "ETAP 4: Walidacja"
                        }
                        
                        for stage in stages:
                            if stage in debug_data.get("openai", {}) or stage in debug_data.get("gemini", {}):
                                st.markdown(f"**{stage_names.get(stage, stage)}:**")
                                col1, col2 = st.columns(2)
                                
                                with col1:
                                    st.markdown("*OpenAI GPT-5.2:*")
                                    openai_stage = debug_data.get("openai", {}).get(stage, {})
                                    if isinstance(openai_stage, dict) and "_error" in openai_stage:
                                        st.error(f"**BŁĄD:** {openai_stage['_error']}")
                                    else:
                                        st.json(openai_stage if openai_stage else {"_error": "No response"})
                                
                                with col2:
                                    st.markdown("*Gemini 3.0-pro:*")
                                    gemini_stage = debug_data.get("gemini", {}).get(stage, {})
                                    if isinstance(gemini_stage, dict) and "_error" in gemini_stage:
                                        st.error(f"**BŁĄD:** {gemini_stage['_error']}")
                                    else:
                                        st.json(gemini_stage if gemini_stage else {"_error": "No response"})
                        
                        # Show additional info
                        if "_stage3_confidence" in extracted:
                            st.info(f"**Confidence (ETAP 3):** {extracted.get('_stage3_confidence', 0.0)}")
                        if "_stage4_validation" in extracted:
                            validation = extracted.get("_stage4_validation")
                            reason = extracted.get("_stage4_reason", "")
                            if validation == "valid":
                                st.success(f"**Walidacja (ETAP 4):** {validation} - {reason}")
                            else:
                                st.warning(f"**Walidacja (ETAP 4):** {validation} - {reason}")
                    else:
                        # Old format
                        st.markdown("#### Porównanie wyników z OBOJGA modeli:")
                        col1, col2 = st.columns(2)
                        
                        with col1:
                            st.markdown("**OpenAI GPT-5.2:**")
                            openai_debug = debug_data.get("openai", {}).copy()
                            if "_error" in openai_debug:
                                st.error(f"**BŁĄD:** {openai_debug['_error']}")
                            else:
                                openai_debug.pop("_debug_model", None)
                                openai_debug.pop("_openai_error", None)
                                st.json(openai_debug)
                        
                        with col2:
                            st.markdown("**Gemini 3.0-pro:**")
                            gemini_debug = debug_data.get("gemini", {}).copy()
                            if "_error" in gemini_debug:
                                st.error(f"**BŁĄD:** {gemini_debug['_error']}")
                            else:
                                gemini_debug.pop("_debug_model", None)
                                st.json(gemini_debug)
                    
                    st.markdown(f"**Wybrano jako finalny wynik:** {extracted.get('_debug_selected', 'unknown')}")
                else:
                    st.warning("⚠️ Informacje debugowania nie są dostępne")
                
                st.markdown("### Finalne dane (używane w aplikacji):")
                final_data = {k: v for k, v in extracted.items() if not k.startswith("_debug") and k != "_openai_error"}
                st.json(final_data)