# ZESTAWIENIE CEN FRAKCJI I RODZAJÓW TOWARÓW

## Analiza plików Excel

Na podstawie analizy formuł w plikach Excel znaleziono następujące ceny:

---

## 📄 PLIK: Adamietz.xlsx

### Struktura:
- **Kolumna C**: Nasyp
- **Kolumna D**: 0-2
- **Kolumna E**: 2-8
- **Kolumna F**: 8-16
- **Kolumna G**: 2-16

### Ceny NETTO (za jednostkę):
| Frakcja/Rodzaj | Cena Netto (zł) | Formuła |
|----------------|-----------------|---------|
| **Nasyp** | **15.00** | =15*C29 |
| **0-2** | **18.00** | =18*D29 |
| **2-8** | **58.00** | =58*E29 |
| **8-16** | **58.00** | =58*F29 |
| **2-16** | **58.00** | =58*G29 |

### Obliczanie wartości:
- **Wartość Netto** = Ilość × Cena Netto
- **Wartość Brutto** = Wartość Netto × 1.23

---

## 📄 PLIK: MK Rabat..xlsx

### Struktura:
- **Kolumna C**: 0-1
- **Kolumna D**: 0-2
- **Kolumna E**: 2-8
- **Kolumna F**: 8-16
- **Kolumna G**: 2-16

### Ceny NETTO (za jednostkę):
| Frakcja/Rodzaj | Cena Netto (zł) | Formuła |
|----------------|-----------------|---------|
| **0-1** | **8.00** | =8*C29 |
| **0-2** | **18.00** | =18*D29 |
| **2-8** | **58.00** | =58*E29 |
| **8-16** | **58.00** | =58*F29 |
| **2-16** | **58.00** | =58*G29 |

### Obliczanie wartości:
- **Wartość Netto** = Ilość × Cena Netto
- **Wartość Brutto** = Wartość Netto × 1.23

---

## 📄 PLIK: mk.xlsx

### Struktura:
- **Kolumna C**: 0-1
- **Kolumna D**: 0-2
- **Kolumna E**: 2-8
- **Kolumna F**: 8-16
- **Kolumna G**: 2-16

### Ceny NETTO (za jednostkę):
| Frakcja/Rodzaj | Cena Netto (zł) | Formuła |
|----------------|-----------------|---------|
| **0-1** | **11.00** | =11*C23 |
| **0-2** | **18.00** | =18*D23 |
| **2-8** | **58.00** | =58*E23 |
| **8-16** | **58.00** | =58*F23 |
| **2-16** | **58.00** | =58*G23 |

### Obliczanie wartości:
- **Wartość Netto** = Ilość × Cena Netto
- **Wartość Brutto** = Wartość Netto × 1.23

---

## 📊 PODSUMOWANIE WSZYSTKICH CEN

### Zestawienie unikalnych frakcji i ich cen w poszczególnych plikach:

| Frakcja/Rodzaj | Adamietz.xlsx | MK Rabat..xlsx | mk.xlsx |
|----------------|---------------|----------------|---------|
| **0-1** | - | **8.00** | **11.00** |
| **0-2** | - | **18.00** | **18.00** |
| **Nasyp** | **15.00** | - | - |
| **2-8** | **58.00** | **58.00** | **58.00** |
| **8-16** | **58.00** | **58.00** | **58.00** |
| **2-16** | **58.00** | **58.00** | **58.00** |

---

## 🔍 OBSERWACJE:

1. **Wspólne ceny dla wszystkich plików:**
   - 2-8: **58.00 zł** netto
   - 8-16: **58.00 zł** netto
   - 2-16: **58.00 zł** netto
   - 0-2: **18.00 zł** netto (w MK Rabat..xlsx i mk.xlsx)

2. **Różne ceny:**
   - 0-1: **8.00 zł** (MK Rabat..xlsx) vs **11.00 zł** (mk.xlsx)
   - Nasyp: **15.00 zł** (tylko w Adamietz.xlsx)

3. **Wspólna formuła brutto:**
   - Wszystkie pliki używają: **Brutto = Netto × 1.23**

---

## 💡 WNIOSKI DLA IMPLEMENTACJI:

1. **Mapowanie cen powinno być oparte na:**
   - Nazwie pliku (Adamietz, MK Rabat, mk)
   - Frakcji/rodzaju towaru

2. **Struktura danych:**
   ```python
   PRICES = {
       "Adamietz": {
           "Nasyp": 15.00,
           "0-2": 18.00,
           "2-8": 58.00,
           "8-16": 58.00,
           "2-16": 58.00
       },
       "MK Rabat": {
           "0-1": 8.00,
           "0-2": 18.00,
           "2-8": 58.00,
           "8-16": 58.00,
           "2-16": 58.00
       },
       "mk": {
           "0-1": 11.00,
           "0-2": 18.00,
           "2-8": 58.00,
           "8-16": 58.00,
           "2-16": 58.00
       }
   }
   ```

3. **Obliczenia:**
   - Wartość Netto = Ilość × Cena Netto (z mapy)
   - Wartość Brutto = Wartość Netto × 1.23

---

## ❓ PYTANIA DO WERYFIKACJI:

1. Czy ceny są przypisane do **odbiorcy** (na podstawie nazwy pliku)?
2. Czy jeśli frakcja nie jest w mapie, użyć ceny domyślnej?
3. Czy "Nasyp" to osobny rodzaj towaru czy frakcja?
4. Czy wszystkie pliki reprezentują różnych odbiorców, czy różne warunki cenowe?
