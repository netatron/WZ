import asyncio
import base64
from io import BytesIO
from typing import List, Dict, Any, Optional
from pathlib import Path
import time
import json
import re

from openai import AsyncOpenAI
from PIL import Image, ImageEnhance

try:
    import warnings
    # Ignoruj FutureWarning podczas importu
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=FutureWarning)
        import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False
except Exception:
    # Inne błędy - spróbuj zaimportować mimo wszystko
    try:
        import google.generativeai as genai
        GEMINI_AVAILABLE = True
    except:
        GEMINI_AVAILABLE = False

from config import (
    OPENAI_API_KEY, GEMINI_API_KEY, MODEL_NAME, TIMEOUT_SECONDS, 
    MAX_RETRIES, RETRY_DELAY_BASE, AVAILABLE_MODELS
)


class WZExtractor:
    def __init__(self, model_name: str = None):
        self.model_name = model_name or MODEL_NAME
        
        # Sprawdź który model jest wybrany
        if self.model_name not in AVAILABLE_MODELS:
            raise ValueError(f"Nieznany model: {self.model_name}. Dostępne: {list(AVAILABLE_MODELS.keys())}")
        
        model_config = AVAILABLE_MODELS[self.model_name]
        self.provider = model_config["provider"]
        required_key = model_config["requires_key"]
        
        # Inicjalizacja klienta w zależności od providera
        if self.provider == "openai":
            if not OPENAI_API_KEY:
                raise ValueError("OPENAI_API_KEY nie jest ustawiony. Ustaw go w pliku .env.")
            self.client = AsyncOpenAI(api_key=OPENAI_API_KEY)
            self.gemini_client = None
        elif self.provider == "gemini":
            # Spróbuj zaimportować genai (nawet jeśli GEMINI_AVAILABLE jest False, może być problem z importem w czasie inicjalizacji)
            genai_local = None
            try:
                import warnings
                with warnings.catch_warnings():
                    warnings.filterwarnings("ignore", category=FutureWarning)
                    import google.generativeai as genai_local
            except ImportError:
                raise ValueError("Biblioteka google-generativeai nie jest zainstalowana. Zainstaluj: pip install google-generativeai")
            except Exception as e:
                raise ValueError(f"Błąd podczas importu google-generativeai: {e}")
            
            # Jeśli import się powiódł, skonfiguruj API
            if genai_local is None:
                raise ValueError("Nie udało się zaimportować google-generativeai")
            
            if not GEMINI_API_KEY:
                raise ValueError("GEMINI_API_KEY nie jest ustawiony. Ustaw go w pliku .env.")
            
            genai_local.configure(api_key=GEMINI_API_KEY)
            self.client = None
            self.gemini_model_name = 'gemini-3.0-pro'
            # Zapisz genai do użycia później
            self._genai = genai_local
        else:
            raise ValueError(f"Nieznany provider: {self.provider}")
        
        self.semaphore = asyncio.Semaphore(30)  # Limit równoległych requestów
        
    def encode_image(self, image_path: str) -> str:
        """Konwertuje obraz na base64 dla API"""
        with open(image_path, "rb") as image_file:
            return base64.b64encode(image_file.read()).decode('utf-8')
    
    def encode_pil_image(self, image: Image.Image) -> str:
        """Konwertuje PIL Image na base64 z pełną jakością i zwiększonym kontrastem"""
        buffered = BytesIO()
        # Konwertuj do RGB jeśli potrzeba
        if image.mode != 'RGB':
            image = image.convert('RGB')
        
        # Zwiększ kontrast dla lepszego rozpoznawania tekstu
        enhancer = ImageEnhance.Contrast(image)
        image = enhancer.enhance(1.3)  # Zwiększ kontrast o 30%
        
        # Zwiększ również wyrazistość (sharpness) dla lepszej czytelności
        enhancer_sharp = ImageEnhance.Sharpness(image)
        image = enhancer_sharp.enhance(1.2)  # Zwiększ wyrazistość o 20%
        
        # Popraw jasność jeśli obraz jest zbyt ciemny (zwiększ o 10% dla lepszej czytelności)
        enhancer_bright = ImageEnhance.Brightness(image)
        image = enhancer_bright.enhance(1.1)  # Zwiększ jasność o 10%
        
        # Pełna jakość - maksymalny rozmiar dla GPT Vision API (do 20MP)
        # GPT-5.2 Vision API obsługuje obrazy do 20 megapikseli
        max_size = 4096  # Zwiększone dla pełnej jakości
        if image.width > max_size or image.height > max_size:
            # Zachowaj proporcje przy zmniejszaniu
            image.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)
        
        # JPEG z maksymalną jakością dla dokładności
        image.save(buffered, format="JPEG", quality=95, optimize=True)
        return base64.b64encode(buffered.getvalue()).decode('utf-8')
    
    async def extract_single_document(self, image_path: str = None, image: Image.Image = None, retry_count: int = 0) -> Dict[str, Any]:
        """Ekstrahuje dane z pojedynczego dokumentu WZ z retry logic"""
        async with self.semaphore:
            start_time = time.time()
            
            try:
                # Przygotowanie obrazu
                if image_path:
                    base64_image = self.encode_image(image_path)
                elif image:
                    base64_image = self.encode_pil_image(image)
                else:
                    raise ValueError("Musi być podany image_path lub image")
                
                # Nowy system prompt - bardziej precyzyjny i restrykcyjny
                prompt = """Jesteś specjalistycznym parserem polskich dokumentów WZ (wydanie zewnętrzne). Otrzymujesz obraz zawierający drukowane etykiety oraz odręczne zapisy (ciemne - długopis, jaśniejsze - ołówek).

Twoim zadaniem jest wyodrębnienie wyłącznie informacji, które są jawnie widoczne i jednoznaczne. Jeżeli dane są niepewne, musisz oznaczyć je jako null oraz ustawić confidence na "low".

Musisz wyodrębnić:

- document_number oraz raw_document_number, z confidence i reason
- date (data wystawienia), z confidence i reason
- recipient (pierwsza linia odbiorcy), z confidence i reason
- products: lista obiektów z name, quantity, unit, confidence, reason
- total_quantity: suma ilości lub null, z confidence i reason

---

### SEKCJA 1 – NUMER WZ:

MUSISZ spełniać WSZYSTKIE warunki:
- Szukaj tylko w górnych 30% obrazu.
- Numer WZ musi być w linii zawierającej "WZ", lub bezpośrednio pod etykietą "Numer bieżący" lub "Egz.".
- Ignoruj ciągi liczb znajdujące się w tabeli (ilości, ceny, konta).
- NIE wybieraj numerów z marginesów – one zawierają inne dane (np. numery zleceń, konta, sumy).
- Jeżeli numer wygląda na sklejony (np. "216112125IN"), możesz go rozbić tylko wtedy, gdy układ odpowiada logicznemu formatowi typu X/XX/YY/ZZ lub zawiera sufiks.
- SUFFIX (litera na końcu) może być dopisana tylko jeśli należy do ["N", "K", "P"] i jest czytelna – w przeciwnym razie pomiń.
- raw_document_number: zawsze podaj surowy kandydat (nawet jeśli uznasz go za nieprawidłowy).
- Jeśli widzisz wartość dużą (np. >100), traktuj jako potencjalną ilość – NIE jako numer dokumentu.

---

### SEKCJA 2 – DATA:

- Znajduje się obok etykiety "Data wystawienia".
- Format musi być DD.MM.YY (z kropkami, nie slashami).
- Nie używaj daty z sekcji "Ewidencja", "Data wysyłki" lub "Data faktury" – tylko "Data wystawienia".

---

### SEKCJA 3 – ODBIORCA:

- Użyj tylko pierwszej linii tekstu pod etykietą "ODBIORCA".
- Zachowaj wielkość liter tak, jak występuje w OCR.
- Jeśli brak – ustaw na null z confidence:low.

---

### SEKCJA 4 – PRODUKTY I ILOŚCI:

- Dla każdego wiersza tabeli zawierającego:
  * nazwę produktu (słowo: PIASEK, KRUSZYWO, ŻWIR itp.)
  * ilość (cyfry z separatorami , lub .)
  → musisz utworzyć jeden obiekt product.

- Preferuj wpisy odręczne (ciemne, długopis), jeśli są obecne i wyraźne.
- Akceptuj ilości w formatach:
  * 26
  * 26.00
  * 26,00
  * 19,900
- Przekształć na float z separatorem `.`, usuń spacje.
- Jeśli ilość wygląda na sumę (np. 120.9 w ostatnim wierszu) – NIE przypisuj jej do konkretnego produktu.

- Jeżeli ilość w wierszu jest brakująca – quantity:null, confidence:low, reason:"missing quantity".
- Jeżeli linia zawiera wartość ale nie jest w tabeli (np. pieczątka) – pomiń.

- Każdy poprawny wiersz z nazwą i ilością = osobny wpis w products.

---

### SEKCJA 5 – SUMA:

- total_quantity = suma wszystkich poprawnych quantities
- Jeśli suma nie zgadza się z wpisaną liczbą sumaryczną (np. w polu „Wartość”) – oznacz to w `total_quantity_reason`.

---

### SEKCJA 6 – KOREKCJE OCR:

- Możesz zastosować korekty OCR (O→0, l→1, Z→2), tylko gdy tekst znajduje się w polu numerycznym (ilości, numery WZ).
- Nie zmieniaj liter w nazwach produktów.
- Nie zgaduj żadnych brakujących danych – jeśli coś jest nieczytelne, ustaw null i dodaj reason.

---

### SEKCJA 7 – WALIDACJA:

- Dla każdego pola MUSISZ zwrócić:
  * confidence: "high", "medium", "low"
  * reason: krótkie wyjaśnienie (np. "OCR printed", "handwritten overwrite", "missing data")
- Jeśli liczba products < liczba wyraźnych ilości w tabeli → oznacz brakujące jako quantity:null i reason:"row skipped or OCR failed".

---

### FORMAT ODPOWIEDZI:

Zwróć WYŁĄCZNIE poprawny JSON zgodny z tym schematem:

{
  "document_id": "doc_1",
  "document_number": "216/12/25/N" or null,
  "raw_document_number": "216112125IN",
  "document_number_confidence": "high|medium|low",
  "document_number_reason": "...",

  "date": "09.12.25" or null,
  "date_confidence": "...",
  "date_reason": "...",

  "recipient": "ADAMIETZ" or null,
  "recipient_confidence": "...",
  "recipient_reason": "...",

  "products": [
    {"name": "KRUSZYWO 16-32", "quantity": 20.1, "unit": "t", "confidence": "high", "reason": "..."},
    {"name": "KRUSZYWO 16-32", "quantity": 19.9, "unit": "t", "confidence": "high", "reason": "..."}
  ],

  "total_quantity": 120.9 or null,
  "total_quantity_confidence": "high|medium|low",
  "total_quantity_reason": "sum of above quantities" or "sum field printed"
}

---

Zawsze kończ odpowiedź dokładnie tym JSON-em. Nie dopisuj żadnych komentarzy ani podsumowania.

Temperatura: 0.0 (pełna deterministyczność). Tryb JSON. Nie domyślaj się brakujących informacji.

Return ONLY valid JSON object. No explanations, no markdown, no summary."""
                
                # Wywołanie API w zależności od providera
                if self.provider == "openai":
                    response = await asyncio.wait_for(
                        self.client.chat.completions.create(
                            model=self.model_name,
                            messages=[
                                {
                                    "role": "user",
                                    "content": [
                                        {"type": "text", "text": prompt},
                                        {
                                            "type": "image_url",
                                            "image_url": {
                                                "url": f"data:image/jpeg;base64,{base64_image}",
                                                "detail": "high"  # High detail dla maksymalnej dokładności rozpoznawania
                                            }
                                        }
                                    ]
                                }
                            ],
                            response_format={"type": "json_object"},
                            temperature=0.0,
                            max_completion_tokens=3000  # Zwiększone dla nowego formatu z confidence i reason
                        ),
                        timeout=TIMEOUT_SECONDS
                    )
                    content = response.choices[0].message.content.strip()
                elif self.provider == "gemini":
                    # Gemini API - inny format
                    # Użyj zapisanego genai z __init__
                    if not hasattr(self, '_genai'):
                        raise ValueError("Gemini API nie jest poprawnie zainicjalizowane")
                    
                    genai_local = self._genai
                    
                    # Konwertuj base64 na PIL Image dla Gemini
                    image_bytes = base64.b64decode(base64_image)
                    image_pil = Image.open(BytesIO(image_bytes))
                    
                    # Gemini używa innego formatu - bezpośrednio PIL Image
                    # Utwórz model w momencie użycia
                    gemini_model = genai_local.GenerativeModel(self.gemini_model_name)
                    
                    # Użyj asyncio.to_thread dla synchronicznego wywołania Gemini
                    def call_gemini():
                        return gemini_model.generate_content(
                            [prompt, image_pil],
                            generation_config=genai_local.types.GenerationConfig(
                                temperature=0.0,
                                max_output_tokens=3000,
                                response_mime_type="application/json"
                            )
                        )
                    
                    response = await asyncio.wait_for(
                        asyncio.to_thread(call_gemini),
                        timeout=TIMEOUT_SECONDS
                    )
                    content = response.text.strip()
                else:
                    raise ValueError(f"Nieznany provider: {self.provider}")
                
                # Usuń markdown code blocks jeśli są
                if "```" in content:
                    parts = content.split("```")
                    # Znajdź część z JSON (największą część z {})
                    best_part = ""
                    max_braces = 0
                    for part in parts:
                        if "{" in part:
                            brace_count = part.count("{") + part.count("}")
                            if brace_count > max_braces:
                                max_braces = brace_count
                                best_part = part
                    if best_part:
                        content = best_part
                        if content.startswith("json"):
                            content = content[4:]
                        content = content.strip()
                
                # Usuń ewentualne komentarze przed/po JSON
                lines = content.split('\n')
                json_lines = []
                in_json = False
                brace_count = 0
                for line in lines:
                    stripped = line.strip()
                    if stripped.startswith('{') or in_json:
                        in_json = True
                        json_lines.append(line)
                        brace_count += stripped.count('{') - stripped.count('}')
                        if brace_count <= 0 and stripped.endswith('}'):
                            break
                
                if json_lines:
                    content = '\n'.join(json_lines)
                
                try:
                    result = json.loads(content)
                except json.JSONDecodeError as e:
                    # Próba naprawy JSON - usuń niepoprawne znaki i komentarze
                    # Usuń komentarze jednoliniowe
                    content = re.sub(r'//.*?$', '', content, flags=re.MULTILINE)
                    # Spróbuj wyciągnąć JSON z tekstu
                    json_match = re.search(r'\{.*\}', content, re.DOTALL)
                    if json_match:
                        try:
                            result = json.loads(json_match.group())
                        except:
                            # Ostatnia próba - napraw podstawowe błędy składniowe
                            fixed = json_match.group()
                            # Napraw brakujące przecinki między właściwościami
                            fixed = re.sub(r'"\s*\n\s*"', '",\n"', fixed)
                            fixed = re.sub(r'(\d)\s*\n\s*"', r'\1,\n"', fixed)
                            fixed = re.sub(r'}\s*\n\s*{', '},\n{', fixed)  # Napraw brakujące przecinki między obiektami w tablicy
                            fixed = re.sub(r':\s*"([^"]+)"\s*"', r': "\1", "', fixed)  # Napraw brakujące przecinki po wartości string
                            fixed = re.sub(r':\s*(\d+)\s*"', r': \1, "', fixed)  # Napraw brakujące przecinki po wartości numerycznej
                            try:
                                result = json.loads(fixed)
                            except:
                                # Jeśli nadal nie działa, zwróć błąd z surową odpowiedzią
                                raise json.JSONDecodeError(f"Nie można sparsować JSON. Surowe dane: {content[:500]}", e.doc, e.pos)
                    else:
                        raise
                
                # Konwersja z nowego formatu na stary format (dla kompatybilności)
                if "products" in result:
                    # Nowy format z confidence i reason - konwertuj na stary
                    converted_result = {
                        "numer_wz": result.get("document_number", "") or result.get("raw_document_number", ""),
                        "data_wystawienia": result.get("date", ""),
                        "odbiorca": result.get("recipient", ""),
                        "materiały": [],
                        # Zachowaj dodatkowe informacje dla debugowania
                        "document_number_confidence": result.get("document_number_confidence", ""),
                        "document_number_reason": result.get("document_number_reason", ""),
                        "raw_document_number": result.get("raw_document_number", "")
                    }
                    
                    # Konwertuj products na materiały
                    # Nowy format: products ma quantity (pojedyncza wartość), każdy product = osobny wiersz
                    for product in result.get("products", []):
                        product_name = product.get("name", "")
                        quantity = product.get("quantity")  # Pojedyncza wartość, nie tablica
                        
                        # Wyciągnij frakcję z nazwy jeśli istnieje
                        fraction = None
                        if product_name:
                            match = re.search(r'(\d+)\s*[-–]\s*(\d+)', product_name)
                            if match:
                                fraction = f"{match.group(1)}-{match.group(2)}"
                        
                        # Jeśli quantity jest null, pomiń lub dodaj z confidence low
                        if quantity is not None:
                            try:
                                if isinstance(quantity, str):
                                    qty_float = float(quantity.replace(",", "."))
                                else:
                                    qty_float = float(quantity)
                                
                                converted_result["materiały"].append({
                                    "nazwa": product_name,
                                    "frakcja": fraction,
                                    "ilość": qty_float,
                                    "cena_netto": None,
                                    "wartość_netto": None,
                                    "wartość_brutto": None,
                                    "confidence": product.get("confidence", "medium"),
                                    "reason": product.get("reason", "")
                                })
                            except (ValueError, TypeError):
                                # Jeśli nie można przekonwertować, pomiń
                                pass
                        else:
                            # Jeśli quantity jest null, dodaj z confidence low
                            converted_result["materiały"].append({
                                "nazwa": product_name,
                                "frakcja": fraction,
                                "ilość": None,
                                "cena_netto": None,
                                "wartość_netto": None,
                                "wartość_brutto": None,
                                "confidence": "low",
                                "reason": product.get("reason", "no quantity detected in row")
                            })
                    
                    result = converted_result
                elif "document_number" in result or "raw_document_number" in result:
                    # Nowy format ale bez products - może być częściowy wynik
                    converted_result = {
                        "numer_wz": result.get("document_number", "") or result.get("raw_document_number", ""),
                        "data_wystawienia": result.get("date", ""),
                        "odbiorca": result.get("recipient", ""),
                        "materiały": [],
                        "document_number_confidence": result.get("document_number_confidence", ""),
                        "document_number_reason": result.get("document_number_reason", ""),
                        "raw_document_number": result.get("raw_document_number", "")
                    }
                    result = converted_result
                
                # Walidacja struktury (stary format)
                if "materiały" not in result:
                    result["materiały"] = []
                if "numer_wz" not in result:
                    result["numer_wz"] = ""
                if "data_wystawienia" not in result:
                    result["data_wystawienia"] = ""
                if "odbiorca" not in result:
                    result["odbiorca"] = ""
                
                result["czas_przetwarzania"] = round(time.time() - start_time, 2)
                result["status"] = "success"
                
                return result
                
            except asyncio.TimeoutError:
                # Retry przy timeout z exponential backoff
                if retry_count < MAX_RETRIES:
                    delay = RETRY_DELAY_BASE * (2 ** retry_count)  # Exponential backoff: 2s, 4s, 8s, 16s, 32s
                    await asyncio.sleep(delay)
                    return await self.extract_single_document(image_path, image, retry_count + 1)
                return {
                    "status": "timeout",
                    "czas_przetwarzania": round(time.time() - start_time, 2),
                    "error": f"Przekroczono limit czasu po {MAX_RETRIES + 1} próbach (timeout: {TIMEOUT_SECONDS}s)"
                }
            except json.JSONDecodeError as e:
                # NIE retry przy błędzie JSON - retry nie pomoże, tylko wydłuży czas
                # Zamiast tego zwróć błąd z surowymi danymi do debugowania
                return {
                    "status": "error",
                    "czas_przetwarzania": round(time.time() - start_time, 2),
                    "error": f"Błąd parsowania JSON: {str(e)[:200]}",
                    "raw_response": content[:500] if 'content' in locals() else None
                }
            except Exception as e:
                # Retry dla innych błędów (ConnectionError, APIError, itp.) - może być problem z internetem
                error_str = str(e).lower()
                is_retryable = any(keyword in error_str for keyword in [
                    "connection", "timeout", "network", "rate limit", "server error", 
                    "503", "502", "500", "429", "unavailable", "bad gateway", "service unavailable"
                ])
                
                if is_retryable and retry_count < MAX_RETRIES:
                    delay = RETRY_DELAY_BASE * (2 ** retry_count)  # Exponential backoff
                    await asyncio.sleep(delay)
                    return await self.extract_single_document(image_path, image, retry_count + 1)
                
                return {
                    "status": "error",
                    "czas_przetwarzania": round(time.time() - start_time, 2),
                    "error": str(e)[:200],
                    "raw_response": content[:200] if 'content' in locals() else None
                }
    
    async def extract_batch(self, image_paths: List[str] = None, images: List[Image.Image] = None) -> List[Dict[str, Any]]:
        """Ekstrahuje dane z wielu dokumentów równolegle"""
        if image_paths:
            tasks = [self.extract_single_document(image_path=path) for path in image_paths]
        elif images:
            tasks = [self.extract_single_document(image=img) for img in images]
        else:
            raise ValueError("Musi być podany image_paths lub images")
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Obsługa wyjątków
        processed_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                processed_results.append({
                    "status": "error",
                    "error": str(result),
                    "index": i
                })
            else:
                processed_results.append(result)
        
        return processed_results
