import pandas as pd
import re
from typing import List, Dict, Any, Set
from price_mapper import get_price_and_calculate, get_price, normalize_fraction


class DataProcessor:
    """Przetwarza wyekstrahowane dane do formatu zgodnego z Excel - dynamicznie tworzy kolumny frakcji"""
    
    @staticmethod
    def collect_all_fractions(results: List[Dict[str, Any]]) -> Set[str]:
        """Zbiera wszystkie unikalne frakcje z wyników"""
        fractions = set()
        
        for result in results:
            if result.get("status") != "success":
                continue
            
            materiały = result.get("materiały", [])
            for material in materiały:
                frakcja = material.get("frakcja", "")
                if frakcja:
                    fractions.add(str(frakcja).strip())
        
        return fractions
    
    @staticmethod
    def collect_all_product_names(results: List[Dict[str, Any]]) -> Set[str]:
        """Zbiera wszystkie unikalne nazwy produktów z wyników"""
        product_names = set()
        
        for result in results:
            if result.get("status") != "success":
                continue
            
            materiały = result.get("materiały", [])
            for material in materiały:
                nazwa = material.get("nazwa", "")
                if nazwa:
                    product_names.add(str(nazwa).strip())
        
        return product_names
    
    @staticmethod
    def process_extracted_data(results: List[Dict[str, Any]]) -> pd.DataFrame:
        """Konwertuje wyekstrahowane dane do DataFrame z dynamicznymi kolumnami frakcji i nazw produktów"""
        rows = []
        
        # Najpierw zbierz wszystkie unikalne frakcje i nazwy produktów z WSZYSTKICH wyników
        all_fractions = DataProcessor.collect_all_fractions(results)
        all_product_names = DataProcessor.collect_all_product_names(results)
        
        # Dodatkowo przejdź przez wszystkie materiały jeszcze raz, aby upewnić się, że mamy wszystko
        for result in results:
            if result.get("status") != "success":
                continue
            materiały = result.get("materiały", [])
            for material in materiały:
                frakcja = material.get("frakcja", "")
                nazwa = material.get("nazwa", "")
                if frakcja:
                    all_fractions.add(str(frakcja).strip())
                if nazwa:
                    all_product_names.add(str(nazwa).strip())
        
        # Sortuj dla spójności
        sorted_fractions = sorted(all_fractions) if all_fractions else []
        sorted_product_names = sorted(all_product_names) if all_product_names else []
        
        for result in results:
            # Obsługa błędów - pomiń jeśli nie ma danych
            if result.get("status") != "success":
                # Jeśli są częściowe dane, spróbuj je przetworzyć
                if "materiały" in result and result.get("materiały"):
                    # Mamy materiały mimo błędu - przetwórz je
                    pass
                else:
                    continue
            
            numer_wz = result.get("numer_wz", "") or f"BŁĄD_{result.get('index', '?')}"
            data_wystawienia = result.get("data_wystawienia", "")
            odbiorca = result.get("odbiorca", "") or ""
            materiały = result.get("materiały", [])
            
            if not materiały:
                continue
            
            # SCALANIE MATERIAŁÓW - TYLKO RZECZYWISTE DUPLIKATY (ta sama frakcja + bardzo podobna nazwa + ta sama ilość)
            # NIE sumuj różnych pozycji - każda pozycja z własną ilością = osobny wiersz
            # Scalaj TYLKO gdy są rzeczywiście duplikaty (np. "KRUSZYWO 16-32" i "16-32" jako osobne wpisy z TĄ SAMĄ ilością)
            processed_materials = []
            
            for material in materiały:
                frakcja_raw = material.get("frakcja", "") or ""
                nazwa = material.get("nazwa", "") or ""
                ilość_raw = material.get("ilość", 0)
                
                # Normalizuj frakcję
                frakcja_normalized = normalize_fraction(frakcja_raw) if frakcja_raw else None
                
                # Jeśli nie ma frakcji, spróbuj wyciągnąć z nazwy
                if not frakcja_normalized and nazwa:
                    match = re.search(r'(\d+)\s*[-–]\s*(\d+)', nazwa)
                    if match:
                        frakcja_normalized = f"{match.group(1)}-{match.group(2)}"
                
                # Normalizuj nazwę dla porównania (bez spacji, wielkie litery)
                nazwa_normalized = re.sub(r'\s+', '', nazwa.upper()) if nazwa else ""
                
                # Konwertuj ilość dla porównania
                try:
                    if isinstance(ilość_raw, str):
                        ilość_for_compare = float(ilość_raw.replace(",", "."))
                    else:
                        ilość_for_compare = float(ilość_raw) if ilość_raw else 0
                except (ValueError, TypeError):
                    ilość_for_compare = 0
                
                # Sprawdź czy to duplikat (ta sama frakcja + bardzo podobna nazwa + ta sama ilość)
                # TYLKO wtedy scalaj - różne ilości = różne pozycje!
                is_duplicate = False
                if frakcja_normalized:
                    for existing in processed_materials:
                        existing_frakcja = normalize_fraction(existing.get("frakcja", "") or "")
                        existing_nazwa = existing.get("nazwa", "") or ""
                        existing_nazwa_norm = re.sub(r'\s+', '', existing_nazwa.upper())
                        
                        # Konwertuj istniejącą ilość
                        existing_ilość_raw = existing.get("ilość", 0)
                        try:
                            if isinstance(existing_ilość_raw, str):
                                existing_ilość_for_compare = float(existing_ilość_raw.replace(",", "."))
                            else:
                                existing_ilość_for_compare = float(existing_ilość_raw) if existing_ilość_raw else 0
                        except (ValueError, TypeError):
                            existing_ilość_for_compare = 0
                        
                        # TYLKO jeśli frakcja jest taka sama I nazwy są bardzo podobne I ilości są takie same
                        if existing_frakcja == frakcja_normalized:
                            # Sprawdź czy nazwy są bardzo podobne (jedna zawiera drugą lub obie zawierają frakcję)
                            frakcja_in_nazwa = frakcja_normalized.replace("-", "") in nazwa_normalized
                            frakcja_in_existing = frakcja_normalized.replace("-", "") in existing_nazwa_norm
                            
                            # Jeśli obie nazwy zawierają frakcję lub jedna zawiera drugą
                            if (frakcja_in_nazwa and frakcja_in_existing) or \
                               (nazwa_normalized in existing_nazwa_norm or existing_nazwa_norm in nazwa_normalized):
                                # TYLKO jeśli ilości są takie same (lub bardzo podobne - różnica < 0.01)
                                if abs(ilość_for_compare - existing_ilość_for_compare) < 0.01:
                                    is_duplicate = True
                                    # Zsumuj ilości (choć powinny być takie same)
                                    try:
                                        existing["ilość"] = existing_ilość_for_compare + ilość_for_compare
                                        
                                        # Użyj lepszej nazwy (preferuj pełną, np. "KRUSZYWO 16-32")
                                        if "KRUSZYWO" in nazwa.upper() and "KRUSZYWO" not in existing_nazwa.upper():
                                            existing["nazwa"] = nazwa
                                        elif len(nazwa) > len(existing_nazwa):
                                            existing["nazwa"] = nazwa
                                    except (ValueError, TypeError):
                                        pass
                                    break
                
                if not is_duplicate:
                    # To nowa pozycja - dodaj jako osobny wpis (nawet jeśli ma tę samą frakcję i nazwę, ale inną ilość)
                    processed_materials.append(material.copy())
            
            # Teraz przetwórz wszystkie materiały (każdy osobno - nie sumujemy różnych pozycji)
            for material in processed_materials:
                nazwa = material.get("nazwa", "") or ""
                frakcja_raw = material.get("frakcja", "") or ""
                
                # Konwersja ilości - obsługa różnych formatów
                ilość_raw = material.get("ilość", 0)
                if ilość_raw is None:
                    ilość = 0
                else:
                    try:
                        # Obsługa stringów z przecinkami (polski format)
                        if isinstance(ilość_raw, str):
                            ilość = float(ilość_raw.replace(",", "."))
                        else:
                            ilość = float(ilość_raw)
                    except (ValueError, TypeError):
                        ilość = 0
                
                # Oblicz wartości na podstawie ceny z mapy cen (priorytet)
                # Użyj price_mapper aby pobrać cenę na podstawie odbiorcy, frakcji i nazwy towaru
                cena_netto, wartość_netto, wartość_brutto = get_price_and_calculate(
                    odbiorca=odbiorca,
                    ilość=ilość,
                    frakcja=frakcja_raw if frakcja_raw else None,
                    nazwa_towaru=nazwa if nazwa else None
                )
                
                # Jeśli nie znaleziono ceny w mapie, spróbuj użyć wartości z dokumentu
                if wartość_netto == 0:
                    wartość_netto_raw = material.get("wartość_netto", 0) or 0
                    wartość_brutto_raw = material.get("wartość_brutto", 0) or 0
                    
                    try:
                        if isinstance(wartość_netto_raw, str):
                            wartość_netto = float(wartość_netto_raw.replace(",", "."))
                        else:
                            wartość_netto = float(wartość_netto_raw) if wartość_netto_raw else 0
                    except (ValueError, TypeError):
                        wartość_netto = 0
                    
                    try:
                        if isinstance(wartość_brutto_raw, str):
                            wartość_brutto = float(wartość_brutto_raw.replace(",", "."))
                        else:
                            wartość_brutto = float(wartość_brutto_raw) if wartość_brutto_raw else 0
                    except (ValueError, TypeError):
                        wartość_brutto = 0
                    
                    # Jeśli brak wartości brutto, oblicz z netto
                    if wartość_brutto == 0 and wartość_netto > 0:
                        wartość_brutto = wartość_netto * 1.23
                    
                    # Jeśli nadal brak wartości netto, spróbuj obliczyć z ceny z dokumentu
                    if wartość_netto == 0:
                        cena_netto_doc = material.get("cena_netto", 0) or 0
                        try:
                            if isinstance(cena_netto_doc, str):
                                cena_netto_doc = float(cena_netto_doc.replace(",", "."))
                            else:
                                cena_netto_doc = float(cena_netto_doc) if cena_netto_doc else 0
                        except (ValueError, TypeError):
                            cena_netto_doc = 0
                        
                        if cena_netto_doc > 0 and ilość > 0:
                            wartość_netto = cena_netto_doc * ilość
                            wartość_brutto = wartość_netto * 1.23
                            cena_netto = cena_netto_doc
                
                # Utwórz wiersz z dynamicznymi kolumnami dla frakcji i nazw produktów
                row = {
                    "Odbiorca": odbiorca,
                    "Nr. WZ": numer_wz,
                    "Wartość zł Netto": wartość_netto,
                    "Wartość zł Brutto": wartość_brutto
                }
                
                # Dodaj kolumny dla wszystkich frakcji (początkowo 0)
                for frac in sorted_fractions:
                    row[frac] = 0.0
                
                # Dodaj kolumny dla wszystkich nazw produktów (początkowo 0)
                for prod_name in sorted_product_names:
                    row[prod_name] = 0.0
                
                # Przypisz ilość do odpowiedniej kolumny frakcji (jeśli istnieje)
                if frakcja_raw:
                    frakcja_clean = str(frakcja_raw).strip()
                    if frakcja_clean not in row:
                        row[frakcja_clean] = 0.0
                        if frakcja_clean not in sorted_fractions:
                            sorted_fractions.append(frakcja_clean)
                    row[frakcja_clean] = float(ilość)
                
                # Przypisz ilość do odpowiedniej kolumny nazwy produktu (zawsze)
                if nazwa:
                    nazwa_clean = str(nazwa).strip()
                    if nazwa_clean not in row:
                        row[nazwa_clean] = 0.0
                        if nazwa_clean not in sorted_product_names:
                            sorted_product_names.append(nazwa_clean)
                    row[nazwa_clean] = float(ilość)
                
                rows.append(row)
        
        if not rows:
            # Zwróć pusty DataFrame z podstawowymi kolumnami
            return pd.DataFrame(columns=[
                "Odbiorca", "Nr. WZ", "Wartość zł Netto", "Wartość zł Brutto"
            ])
        
        # Utwórz DataFrame - upewnij się, że wszystkie kolumny frakcji są obecne
        df = pd.DataFrame(rows)
        
        # Upewnij się, że wszystkie kolumny frakcji i nazw produktów są w DataFrame
        for frac in sorted_fractions:
            if frac not in df.columns:
                df[frac] = 0.0
        
        for prod_name in sorted_product_names:
            if prod_name not in df.columns:
                df[prod_name] = 0.0
        
        # Posortuj kolumny: Odbiorca, Nr. WZ, frakcje (posortowane), nazwy produktów (posortowane), wartości finansowe
        base_columns = ["Odbiorca", "Nr. WZ"]
        fraction_columns = sorted([col for col in sorted_fractions if col in df.columns])
        product_columns = sorted([col for col in sorted_product_names if col in df.columns])
        value_columns = ["Wartość zł Netto", "Wartość zł Brutto"]
        column_order = base_columns + fraction_columns + product_columns + value_columns
        
        # Upewnij się, że wszystkie kolumny istnieją
        column_order = [col for col in column_order if col in df.columns]
        df = df[column_order]
        
        # Dodaj wiersze sumujące
        suma_row = {"Odbiorca": "", "Nr. WZ": "SUMA"}
        for col in df.columns:
            if col not in ["Odbiorca", "Nr. WZ"]:
                if col in ["Wartość zł Netto", "Wartość zł Brutto"]:
                    suma_row[col] = df[col].sum()
                else:
                    suma_row[col] = df[col].sum()
        
        # Wartości netto dla poszczególnych kolumn
        netto_row = {"Odbiorca": "", "Nr. WZ": "Wartość zł Netto"}
        for col in df.columns:
            if col not in ["Odbiorca", "Nr. WZ"]:
                if col in ["Wartość zł Netto", "Wartość zł Brutto"]:
                    netto_row[col] = df[col].sum()
                else:
                    # Suma wartości netto dla wierszy z wartością > 0 w tej kolumnie
                    netto_row[col] = df[df[col] > 0]["Wartość zł Netto"].sum() if len(df[df[col] > 0]) > 0 else 0.0
        
        # Wartości brutto dla poszczególnych kolumn
        brutto_row = {"Odbiorca": "", "Nr. WZ": "Wartość zł Brutto"}
        for col in df.columns:
            if col not in ["Odbiorca", "Nr. WZ"]:
                if col in ["Wartość zł Netto", "Wartość zł Brutto"]:
                    brutto_row[col] = df[col].sum()
                else:
                    # Suma wartości brutto dla wierszy z wartością > 0 w tej kolumnie
                    brutto_row[col] = df[df[col] > 0]["Wartość zł Brutto"].sum() if len(df[df[col] > 0]) > 0 else 0.0
        
        # Dodaj wiersze sumujące do DataFrame
        df = pd.concat([df, pd.DataFrame([suma_row, netto_row, brutto_row])], ignore_index=True)
        
        return df
