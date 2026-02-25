"""
Moduł mapowania cen dla frakcji i towarów na podstawie odbiorcy.
Obsługuje fuzzy matching dla błędnie rozpoznanych nazw (np. "nasup" -> "Nasyp").
"""
from typing import Optional, Dict, Tuple
from difflib import SequenceMatcher
import re


# Mapa cen dla poszczególnych odbiorców (na podstawie plików Excel)
PRICE_MAP = {
    "Adamietz": {
        "Nasyp": 15.00,
        "0-2": 18.00,
        "2-8": 58.00,
        "8-16": 58.00,
        "2-16": 58.00,
    },
    "MK Rabat": {
        "0-1": 8.00,
        "0-2": 18.00,
        "2-8": 58.00,
        "8-16": 58.00,
        "2-16": 58.00,
    },
    "mk": {
        "0-1": 11.00,
        "0-2": 18.00,
        "2-8": 58.00,
        "8-16": 58.00,
        "2-16": 58.00,
    }
}

# Mapowanie odbiorców do kluczy w PRICE_MAP (fuzzy matching)
ODBIORCA_MAPPING = {
    "adamietz": "Adamietz",
    "mk rabat": "MK Rabat",
    "mk": "mk",
    "m.k.": "mk",
    "m k": "mk",
}

# Wzorce dla fuzzy matching "Nasyp" (błędne rozpoznania)
# Lista typowych błędów OCR/rozpoznawania dla słowa "Nasyp"
NASYP_PATTERNS = [
    "nasyp", "nasup", "nadyp", "nasyb", "nasypa", "nasypu",
    "nasyp", "nasyp", "nasyp", "nasyp", "nasyp",
    "nasyp", "nasyp", "nasyp", "nasyp", "nasyp"
]

# Dodatkowe wzorce dla błędnych rozpoznań (częste błędy OCR)
NASYP_VARIANTS = [
    "nasyp", "nasup", "nadyp", "nasyb", "nasypa", "nasypu",
    "nasyp", "nasyp", "nasyp", "nasyp", "nasyp",
    "nasyp", "nasyp", "nasyp", "nasyp", "nasyp"
]

# Normalizacja nazw frakcji (usuwanie spacji, normalizacja formatu)
FRACTION_NORMALIZATION = {
    "2-8": ["2-8", "2 - 8", "2–8", "2  -  8"],
    "8-16": ["8-16", "8 - 16", "8–16", "8  -  16"],
    "2-16": ["2-16", "2 - 16", "2–16", "2  -  16"],
    "0-1": ["0-1", "0 - 1", "0–1", "0  -  1"],
    "0-2": ["0-2", "0 - 2", "0–2", "0  -  2"],
    "16-32": ["16-32", "16 - 32", "16–32", "16  -  32"],
}


def normalize_text(text: str) -> str:
    """Normalizuje tekst do porównań (małe litery, usunięcie spacji, znaków specjalnych)"""
    if not text:
        return ""
    # Usuń spacje, zamień na małe litery, usuń znaki specjalne
    normalized = re.sub(r'[^\w]', '', text.lower())
    return normalized


def fuzzy_match_product(product_name: str, threshold: float = 0.7) -> Optional[str]:
    """
    Dopasowuje nazwę produktu do znanych wzorców (głównie dla "Nasyp").
    
    Args:
        product_name: Nazwa produktu do dopasowania
        threshold: Próg podobieństwa (0.0-1.0)
    
    Returns:
        Znormalizowana nazwa produktu lub None
    """
    if not product_name:
        return None
    
    normalized_input = normalize_text(product_name)
    
    # Sprawdź czy zawiera wzorce "Nasyp"
    for pattern in NASYP_PATTERNS:
        pattern_norm = normalize_text(pattern)
        similarity = SequenceMatcher(None, normalized_input, pattern_norm).ratio()
        if similarity >= threshold:
            return "Nasyp"
    
    # Sprawdź czy zawiera fragmenty "nasyp" w nazwie (nawet częściowo)
    nasyp_keywords = ["nasyp", "nasup", "nadyp", "nasyb", "nasypa", "nasypu"]
    for keyword in nasyp_keywords:
        if keyword in normalized_input:
            # Jeśli zawiera keyword, prawdopodobnie to "Nasyp"
            # (nawet jeśli jest w większym słowie jak "KRUSZYWO NASYP")
            return "Nasyp"
    
    # Sprawdź podobieństwo do "nasyp" (nawet jeśli nie zawiera dokładnie)
    nasyp_norm = normalize_text("nasyp")
    similarity = SequenceMatcher(None, normalized_input, nasyp_norm).ratio()
    if similarity >= threshold:
        return "Nasyp"
    
    return None


def normalize_fraction(fraction: str) -> Optional[str]:
    """
    Normalizuje nazwę frakcji do standardowego formatu.
    
    Args:
        fraction: Nazwa frakcji (np. "2 - 8", "2-8", "2–8")
    
    Returns:
        Znormalizowana nazwa frakcji lub None
    """
    if not fraction:
        return None
    
    fraction_clean = str(fraction).strip()
    
    # Sprawdź mapowanie normalizacji
    for normalized, variants in FRACTION_NORMALIZATION.items():
        for variant in variants:
            if normalize_text(fraction_clean) == normalize_text(variant):
                return normalized
    
    # Jeśli nie znaleziono w mapowaniu, spróbuj wyciągnąć wzorzec X-Y
    match = re.search(r'(\d+)\s*[-–]\s*(\d+)', fraction_clean)
    if match:
        return f"{match.group(1)}-{match.group(2)}"
    
    return fraction_clean


def match_odbiorca(odbiorca: str) -> Optional[str]:
    """
    Dopasowuje nazwę odbiorcy do klucza w PRICE_MAP.
    
    Args:
        odbiorca: Nazwa odbiorcy z dokumentu
    
    Returns:
        Klucz w PRICE_MAP lub None
    """
    if not odbiorca:
        return None
    
    odbiorca_lower = odbiorca.lower().strip()
    
    # Bezpośrednie dopasowanie
    if odbiorca_lower in ODBIORCA_MAPPING:
        return ODBIORCA_MAPPING[odbiorca_lower]
    
    # Fuzzy matching - sprawdź podobieństwo do znanych odbiorców
    best_match = None
    best_similarity = 0.0
    
    for key, mapped_value in ODBIORCA_MAPPING.items():
        similarity = SequenceMatcher(None, odbiorca_lower, key).ratio()
        if similarity > best_similarity and similarity >= 0.6:
            best_similarity = similarity
            best_match = mapped_value
    
    # Sprawdź też czy nazwa odbiorcy zawiera fragmenty znanych nazw
    for key, mapped_value in ODBIORCA_MAPPING.items():
        if key in odbiorca_lower or odbiorca_lower in key:
            return mapped_value
    
    return best_match


def get_price(odbiorca: str, frakcja: Optional[str] = None, nazwa_towaru: Optional[str] = None) -> Optional[float]:
    """
    Pobiera cenę netto dla danej frakcji/towaru i odbiorcy.
    
    Args:
        odbiorca: Nazwa odbiorcy
        frakcja: Frakcja materiału (np. "2-8", "8-16")
        nazwa_towaru: Nazwa towaru (np. "Nasyp", "KRUSZYWO")
    
    Returns:
        Cena netto za jednostkę lub None jeśli nie znaleziono
    """
    # Dopasuj odbiorcę
    matched_odbiorca = match_odbiorca(odbiorca)
    if not matched_odbiorca:
        return None
    
    # Sprawdź czy odbiorca ma mapę cen
    if matched_odbiorca not in PRICE_MAP:
        return None
    
    price_map = PRICE_MAP[matched_odbiorca]
    
    # Najpierw sprawdź frakcję (jeśli podana)
    if frakcja:
        normalized_fraction = normalize_fraction(frakcja)
        if normalized_fraction and normalized_fraction in price_map:
            return price_map[normalized_fraction]
    
    # Jeśli nie znaleziono po frakcji, sprawdź nazwę towaru
    if nazwa_towaru:
        # Sprawdź fuzzy matching dla "Nasyp"
        matched_product = fuzzy_match_product(nazwa_towaru)
        if matched_product and matched_product in price_map:
            return price_map[matched_product]
        
        # Sprawdź bezpośrednie dopasowanie (case-insensitive)
        nazwa_lower = nazwa_towaru.lower().strip()
        for key in price_map.keys():
            if key.lower() == nazwa_lower:
                return price_map[key]
    
    return None


def calculate_values(ilość: float, cena_netto: Optional[float]) -> Tuple[float, float]:
    """
    Oblicza wartość netto i brutto na podstawie ilości i ceny.
    
    Args:
        ilość: Ilość materiału
        cena_netto: Cena netto za jednostkę (może być None)
    
    Returns:
        Tuple (wartość_netto, wartość_brutto)
    """
    if not cena_netto or cena_netto <= 0:
        return 0.0, 0.0
    
    wartość_netto = ilość * cena_netto
    wartość_brutto = wartość_netto * 1.23
    
    return round(wartość_netto, 2), round(wartość_brutto, 2)


def get_price_and_calculate(odbiorca: str, ilość: float, frakcja: Optional[str] = None, 
                            nazwa_towaru: Optional[str] = None) -> Tuple[Optional[float], float, float]:
    """
    Pobiera cenę i oblicza wartości netto i brutto.
    
    Args:
        odbiorca: Nazwa odbiorcy
        ilość: Ilość materiału
        frakcja: Frakcja materiału
        nazwa_towaru: Nazwa towaru
    
    Returns:
        Tuple (cena_netto, wartość_netto, wartość_brutto)
    """
    cena_netto = get_price(odbiorca, frakcja, nazwa_towaru)
    wartość_netto, wartość_brutto = calculate_values(ilość, cena_netto)
    
    return cena_netto, wartość_netto, wartość_brutto
