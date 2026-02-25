import os
from dotenv import load_dotenv

load_dotenv()

# Konfiguracja API
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
MODEL_NAME = "gpt-5.2-vision"  # Domyślny model - można zmienić w UI
MAX_CONCURRENT_REQUESTS = 30  # Równoległe przetwarzanie
TIMEOUT_SECONDS = 120  # Duży timeout - uwzględnia wolny internet i duże obrazy
MAX_RETRIES = 5  # Maksymalna liczba ponownych prób - wszystkie dokumenty muszą być przetworzone
RETRY_DELAY_BASE = 2  # Bazowe opóźnienie między próbami (sekundy) - exponential backoff

# Dostępne modele
AVAILABLE_MODELS = {
    "gpt-5.2-vision": {
        "name": "GPT-5.2 Vision",
        "provider": "openai",
        "requires_key": "OPENAI_API_KEY"
    },
    "gemini-3.0-pro": {
        "name": "Gemini 3.0 Pro",
        "provider": "gemini",
        "requires_key": "GEMINI_API_KEY"
    }
}

# Schema dla strukturalnego outputu
EXTRACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "numer_wz": {
            "type": "string",
            "description": "Numer dokumentu WZ (np. B/21/1412025/)"
        },
        "data_wystawienia": {
            "type": "string",
            "description": "Data wystawienia w formacie DD.MM.YY"
        },
        "odbiorca": {
            "type": "string",
            "description": "Nazwa odbiorcy"
        },
        "materiały": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "nazwa": {
                        "type": "string",
                        "description": "Nazwa materiału/kruszywa"
                    },
                    "frakcja": {
                        "type": "string",
                        "description": "Frakcja materiału (np. 16-32, 2-8, 8-16, 0-1, 0-2, 2-16)"
                    },
                    "ilość": {
                        "type": "number",
                        "description": "Ilość wydana"
                    },
                    "cena_netto": {
                        "type": "number",
                        "description": "Cena netto za jednostkę"
                    },
                    "wartość_netto": {
                        "type": "number",
                        "description": "Wartość netto (ilość × cena)"
                    },
                    "wartość_brutto": {
                        "type": "number",
                        "description": "Wartość brutto (netto × 1.23)"
                    }
                },
                "required": ["nazwa", "frakcja", "ilość"]
            }
        }
    },
    "required": ["numer_wz", "data_wystawienia", "materiały"]
}
