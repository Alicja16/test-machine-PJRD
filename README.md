# PJRD — porównanie koderów JPEG z optymalizacją RD

Program uruchamia kodery PJRD na tych samych klatkach RAW RGB, zbiera pomiary z logów i porównuje każdy wariant z wybranym koderem referencyjnym. Wyniki obejmują krzywe RD, BD-Rate i BD-PSNR dla RGB oraz osobne zestawienia dla R, G, B i Y.

**Szybki start w skonfigurowanym projekcie** — `python main.py --plan` pokazuje zadania. `python main.py` uruchamia całą skonfigurowaną serię i tworzy raporty.

## Instalacja

Konfiguracja kontrolna używa Windows, PowerShella i Pythona 3.13.10. Wymagany jest Git. W katalogu, w którym ma powstać projekt, wykonaj poniższe polecenia.

```powershell
git clone --branch test-machine-refactor https://github.com/Alicja16/test-machine-PJRD.git
Set-Location test-machine-PJRD
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
python -m pytest -q tests
```

Git pobiera dwa pliki EXE, moduł metryk i szablon Excel. Katalog danych utwórz w głównym folderze repozytorium.

```powershell
New-Item -ItemType Directory -Force .\data_examples
```
Możesz również wskazać istniejący katalog przez `DATA_DIR` w `config.py`.

### Sprawdzenie zgodności

Dla konfiguracji kontrolnej plan obejmuje 192 zadania i 576 kodowań klatek. Pilot wykonuje dwa zadania po trzy klatki i zapisuje dwa wiersze w `summary_rgb.csv`. Jeden poziom Q wystarcza do sprawdzenia działania koderów. Obliczenia BD wymagają w tym projekcie czterech punktów.

## Konfiguracja eksperymentu

Ustawienia zmieniaj w `config.py`. Oba kodery dostają wspólne parametry wejścia i kodowania.

| Ustawienie | Wartość kontrolna | Znaczenie |
|---|---|---|
| `REFERENCE_ENCODER` | `"BASE"` | Punkt odniesienia dla wszystkich wariantów |
| `SELECTED_SEQUENCES` | `list(SEQUENCES)` | Wszystkie osiem sekwencji lub np. `["Kimono1", "ParkScene"]` |
| `WIDTH`, `HEIGHT` | 1920, 1080 | Surowe RGB 8-bit, trzy bajty na piksel |
| `START_FRAME`, `NUMBER_OF_FRAMES` | 0, 3 | Pierwsza klatka i liczba klatek na punkt RD |
| `QUALITIES` | 70, 75, 80, 85 | Cztery różne wartości Q |
| `CHROMA_FORMATS` | 444, 422, 420 | Próbkowanie chromy w kodowanym JPEG |
| `JPEG_OPTIONS` | `-cp 1`, `-v 4` | PSNR i logi każdej klatki wymagane przez parser |

Trzy pierwsze klatki to próba techniczna. Dla dłuższego pomiaru dobierz zakres dostępny w każdej wybranej sekwencji. Sprawdź też układ próbek i FPS. Sam rozmiar pliku nie potwierdza kolejności kanałów.

### Dodawanie nowego wariantu kodera

Umieść nowy plik EXE w `encoders/rgb/`. Dodaj do słownika `ENCODERS` osobny wpis, zachowując istniejące warianty.

```python
"RGB-v2": ENCODERS_DIR / "rgb" / "PJRD-RGB-v2.exe",
```
Jeżeli dana kompilacja ignoruje `-lem`, wartość tej flagi nie identyfikuje faktycznie używanego algorytmu. Dla 8 sekwencji, 3 formatów, 4 Q i 3 koderów powstaje 288 zadań. Każdy wariant jest porównywany z BASE.

## Uruchamianie i wznawianie

Polecenia wykonuj w katalogu z `main.py`. Przykładową ścieżkę zastąp katalogiem wskazanym przez program.

```powershell
$series = ".\results\series_20261230_174023_420309"
```

| Polecenie | Działanie |
|---|---|
| `python main.py --help` | Wyświetla wszystkie opcje |
| `python main.py --plan` | Sprawdza konfigurację i pokazuje przykładowe komendy bez kodowania |
| `python main.py --pilot` | Pierwsza sekwencja, pierwszy format i pierwsze Q dla każdego kodera |
| `python main.py` lub `python main.py --run` | Nowa seria, analiza logów i raporty |
| `python main.py --resume $series` | Wznawia zadania z manifestu, sprawdza istniejące wyniki |
| `python main.py --report $series` | Ponownie analizuje logi i odtwarza raporty |
| `python main.py --from-csv $series` | Generuje raporty z gotowych CSV bez uruchamiania koderów |

- `--rgb-only` pomija dodatkowe zestawienia kanałów.
- `--no-excel` pomija eksport skoroszytu. Szablon wymaga dokładnie ośmiu sekwencji z takim samym zakresem klatek.
- `--discard-mjpeg` usuwa nowo utworzone strumienie po weryfikacji. Pomiń tę opcję, jeśli planujesz później dekodować wyniki.

Zamknij otwarte raporty przed regeneracją. Pliki w wybranym katalogu mogą zostać nadpisane. Przy `--from-csv` potrzebne są `summary_rgb.csv` i `bd_rgb.csv`, a dla raportów kanałowych również `bd_results.csv`.

Przy wznawianiu zachowaj ścieżki, kolejność i parametry komend, kompilacje oraz pliki wejściowe. Manifest porównuje ścieżki, rozmiary i czasy modyfikacji danych oraz SHA-256 koderów. Po awarii sprawdź, czy żaden proces nie pracuje na serii, zanim usuniesz pozostawiony plik `.running`.

## Jak odczytać wyniki

Każdy katalog `results/series_*` opisuje jeden eksperyment. Zachowaj jego `manifest.json`, pliki `job.json`, logi i CSV.

| Plik | Zawartość dla dwóch koderów i ośmiu sekwencji |
|---|---|
| `summary_rgb.csv` | 192 punkty pomiarowe, po jednym na zadanie |
| `bd_rgb.csv` | 24 porównania RGB, po jednym na sekwencję i format |
| `bd_results.csv` | 96 porównań dla R, G, B i Y |
| `table_*.csv` | Zestawienia dla sekwencji i średnie |
| `report_rgb.pdf` | Tabela zbiorcza i osiem stron z krzywymi RD |
| `report_R.pdf`, `report_G.pdf`, `report_B.pdf`, `report_Y.pdf` | Tabele poszczególnych kanałów |
| `*_RGB.png`, `*_RD.png` | Wykresy zbiorcze RGB i wykresy składowych |
| `report_rgb_01.xlsx` | Arkusze Wyniki i Pomiary. Kolejne warianty mają osobne skoroszyty |

### Metryki

Dla strumienia o rozmiarze $S$ bajtów, wymiarach $W$ i $H$ oraz $N$ klatkach liczba bitów na piksel wynosi

$$
\mathrm{bpp}=\frac{8S}{WHN}.
$$

Zbiorczy PSNR RGB powstaje z równych wag składowych i klatek tej samej wielkości. Dla wartości $P_{R,i}$, $P_{G,i}$ i $P_{B,i}$ w dB z logu klatki $i$ najpierw obliczamy średni znormalizowany błąd kwadratowy

$$
e=\frac{1}{3N}\sum_{i=1}^{N}\left(10^{-P_{R,i}/10}+10^{-P_{G,i}/10}+10^{-P_{B,i}/10}\right).
$$

Następnie przeliczamy błąd na decybele

$$
\mathrm{PSNR}_{RGB}=-10\log_{10}(e).
$$

Wynik zależy od precyzji wartości wypisanych w logu. PSNR pojedynczych kanałów pochodzi z sekcji `SUMMARY` kodera. Zmiany wag w algorytmie kodowania nie zmieniają definicji metryki porównawczej.

- **BD-Rate [%]** mierzy średnią względną zmianę liczby bitów przy tej samej jakości we wspólnym zakresie PSNR. Wartość ujemna oznacza oszczędność.
- **BD-PSNR [dB]** mierzy średnią różnicę jakości we wspólnym zakresie logarytmu bpp. Wartość dodatnia oznacza poprawę.
- **N/D** oznacza brak wyniku dla danej miary. W tabelach brak jednej wartości powoduje N/D także dla średniej tej kolumny. Szczegóły zawiera kolumna `status` w plikach BD.

## Struktura kodu

| Plik | Odpowiedzialność |
|---|---|
| `main.py` | Wybór trybu i kolejność operacji |
| `config.py` | Dane, kodery i parametry eksperymentu |
| `src/runner.py` | Komendy, wykonanie zadań i wznawianie |
| `src/parser.py` | Kontrola logów, bpp i PSNR RGB |
| `src/analysis.py` | Zestawianie krzywych RD i wywołania funkcji BD |
| `metrics/xBjontegaardMetric.py` | Implementacja metryk Bjøntegaarda |
| `src/plots.py`, `src/reports.py` | Wykresy, zestawienia i eksport raportów |
| `templates/PJRD_RGB.xlsx` | Szablon skoroszytu |
| `tests/test_pipeline.py` | Testy obliczeń, logów i wykrywania zmodyfikowanych wyników |

Testy jednostkowe korzystają z danych syntetycznych. Pilot sprawdza współpracę z rzeczywistymi plikami EXE. Pełna seria kontrolna sprawdza także obliczenia BD i eksport raportów.
