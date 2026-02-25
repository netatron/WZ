# Implementacja Systemu Cen

## ✅ Co zostało zaimplementowane:

### 1. Moduł `price_mapper.py`
- **Mapa cen** dla trzech odbiorców (Adamietz, MK Rabat, mk)
- **Fuzzy matching** dla odbiorców (dopasowuje różne warianty nazw)
- **Fuzzy matching dla "Nasyp"** - rozpoznaje błędne warianty:
  - nasyp, nasup, nadyp, nasyb, nasypa, nasypu
  - Działa również w kontekście: "KRUSZYWO NASYP", "NASYP KRUSZYWO"
- **Normalizacja frakcji** - dopasowuje różne formaty (np. "2-8", "2 - 8", "2–8")
- **Obliczanie wartości** - automatyczne obliczanie netto i brutto (×1.23)

### 2. Zaktualizowany `data_processor.py`
- Używa `price_mapper` do pobierania cen na podstawie:
  - Odbiorcy (z dokumentu)
  - Frakcji (jeśli dostępna)
  - Nazwy towaru (jeśli dostępna)
- **Priorytet obliczeń:**
  1. Cena z mapy cen (price_mapper) - **PRIORYTET**
  2. Wartość z dokumentu (jeśli dostępna)
  3. Obliczenie z ceny z dokumentu (jeśli dostępna)

### 3. Ceny dla poszczególnych odbiorców:

#### Adamietz:
- Nasyp: **15.00 zł** netto
- 0-2: **18.00 zł** netto
- 2-8: **58.00 zł** netto
- 8-16: **58.00 zł** netto
- 2-16: **58.00 zł** netto

#### MK Rabat:
- 0-1: **8.00 zł** netto
- 0-2: **18.00 zł** netto
- 2-8: **58.00 zł** netto
- 8-16: **58.00 zł** netto
- 2-16: **58.00 zł** netto

#### mk:
- 0-1: **11.00 zł** netto
- 0-2: **18.00 zł** netto
- 2-8: **58.00 zł** netto
- 8-16: **58.00 zł** netto
- 2-16: **58.00 zł** netto

### 4. Funkcje fuzzy matching:

#### Dla odbiorców:
- "Adamietz", "ADAMIETZ", "adamietz" → "Adamietz"
- "MK Rabat", "mk rabat", "MK RABAT" → "MK Rabat"
- "mk", "MK", "m.k.", "M.K." → "mk"

#### Dla "Nasyp":
- "nasyp", "nasup", "nadyp", "nasyb" → "Nasyp"
- "KRUSZYWO NASYP", "NASYP KRUSZYWO" → "Nasyp"
- Działa z podobieństwem ≥70%

### 5. Przykład działania:

```python
# Przykład: Odbiorca=Adamietz, Ilość=10, Nazwa=nasup (błędnie rozpoznane)
cena, netto, brutto = get_price_and_calculate(
    odbiorca="Adamietz",
    ilość=10.0,
    frakcja=None,
    nazwa_towaru="nasup"  # Błędnie rozpoznane jako "nasup" zamiast "Nasyp"
)

# Wynik:
# Cena: 15.0 zł (poprawnie dopasowane do "Nasyp")
# Netto: 150.0 zł (10 × 15.0)
# Brutto: 184.5 zł (150.0 × 1.23)
```

## 🔧 Jak to działa:

1. **Ekstrakcja danych** - GPT-5.2 ekstrahuje dane z dokumentu (może błędnie rozpoznać "nasup" zamiast "Nasyp")
2. **Dopasowanie odbiorcy** - System dopasowuje odbiorcę do mapy cen (fuzzy matching)
3. **Dopasowanie towaru/frakcji** - System dopasowuje frakcję lub nazwę towaru (fuzzy matching dla "Nasyp")
4. **Pobranie ceny** - System pobiera cenę z mapy dla danego odbiorcy i towaru
5. **Obliczenie wartości** - System oblicza wartość netto i brutto automatycznie

## 📝 Uwagi:

- Jeśli frakcja/towar nie jest w mapie cen, system próbuje użyć wartości z dokumentu
- Jeśli odbiorca nie jest rozpoznany, system nie może przypisać ceny (używa wartości z dokumentu)
- Wszystkie ceny są w złotych (netto), brutto jest obliczane jako netto × 1.23

## 🚀 Gotowe do użycia!

System jest w pełni zaimplementowany i gotowy do użycia. Wartości netto i brutto będą automatycznie obliczane na podstawie:
- Odbiorcy z dokumentu
- Frakcji/towaru z dokumentu
- Mapy cen z plików Excel
