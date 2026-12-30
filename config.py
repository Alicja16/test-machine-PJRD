"""Wspólne ustawienia eksperymentów PJRD dla sekwencji RAW RGB 8-bit."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data_examples"
RESULTS_DIR = ROOT / "results"
ENCODERS_DIR = ROOT / "encoders"

QUALITIES = [70, 75, 80, 85]
CHROMA_FORMATS = ["444", "422", "420"]
WIDTH, HEIGHT = 1920, 1080
START_FRAME = 0
NUMBER_OF_FRAMES = None

REFERENCE_ENCODER = "BASE"
ENCODERS = {
    "BASE": ENCODERS_DIR / "base" / "PJRD-BASE.exe",
    #"RGB-v1": ENCODERS_DIR / "rgb" / "PJRD-RGB-v1.exe",
    "RGB-4adfc71": ENCODERS_DIR / "rgb" / "PJRD-RGB-4adfc71.exe",
}

# Kolejność flag zachowujemy dla zgodności z zapisanymi seriami.
JPEG_OPTIONS = {
    "-oqc": 1,             # optymalizacja współczynników kwantyzacji
    "-pzc": 1,             # przetwarzanie współczynników zerowych
    "-oet": 1,             # optymalizacja tablic entropijnych
    "-lem": "Exhaustive",  # ustaw None, aby pominąć flagę
    "-cp": 1,              # PSNR
    "-v": 4,               # wyniki każdej klatki
}

# Nazwa sekwencji -> (nazwa pliku, liczba klatek na sekundę).
SEQUENCES = {
    "BirdsInCage": ("BirdsInCage_1920x1080_60_8bit_444.rgb", 60),
    "DucksAndLegs": ("DucksAndLegs_1920x1080_60_8bit_444.rgb", 60),
    "EBULupoCandlelight": ("EBULupoCandlelight_1920x1080_50fps_8bps.rgb", 50),
    "EBURainFruits": ("EBURainFruits_1920x1080_50_8bit_444.rgb", 50),
    "Kimono1": ("Kimono1_1920x1080_24_8bit_444.rgb", 24),
    "OldTownCross": ("OldTownCross_1920x1080_50_8bit_444.rgb", 50),
    "ParkScene": ("ParkScene_1920x1080_24_8bit_444.rgb", 24),
    "VenueVu": ("VenueVu_1920x1080_30_8bit_444.rgb", 30),
}

# Możesz też wybrać podzbiór, np. ["Kimono1", "ParkScene"].
SELECTED_SEQUENCES = list(SEQUENCES)
