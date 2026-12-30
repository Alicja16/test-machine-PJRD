"""Konfiguracja eksperymentów PJRD."""
from pathlib import Path
from src.models import FileParams, JPEGParams, PJRDEncoder

PROJECT_DIR = Path(__file__).resolve().parent
TO_TEST_DIR = PROJECT_DIR / "data_examples"
ENCODERS_DIR = PROJECT_DIR / "encoders"
RESULTS_DIR = PROJECT_DIR / "results"

QUALITIES = [70, 75, 80, 85]
CHROMA_FORMATS = ["444", "422", "420"]
START_FRAME = 0
NUMBER_OF_FRAMES = 3

ENCODERS = [
    PJRDEncoder(name="BASE", path=ENCODERS_DIR / "base" / "PJRD-BASE.exe"),
    PJRDEncoder(name="RGB-v1", path=ENCODERS_DIR / "rgb" / "PJRD-RGB-v1.exe"),
]
REFERENCE_ENCODER = "BASE"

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

SELECTED_SEQUENCES = list(SEQUENCES)


def make_rgb_params(filename: str, fps: int) -> FileParams:
    """Wspólne parametry wejścia RGB. CHROMA_FORMATS dotyczy kodowania JPEG."""
    return FileParams(
        input_file=TO_TEST_DIR / filename,
        file_format="RAW",
        picture_width=1920,
        picture_height=1080,
        frame_rate=fps,
        picture_type="RGB",
        bit_depth=8,
        chroma_format="444",
        start_frame=START_FRAME,
        number_of_frames=NUMBER_OF_FRAMES,
    )


FILES = {
    filename: make_rgb_params(filename, fps)
    for filename, fps in SEQUENCES.values()
}
FILES["baboon.png"] = FileParams(
    input_file=TO_TEST_DIR / "baboon.png",
    file_format="PNG",
    picture_width=512,
    picture_height=512,
)
FILES_TO_TEST = [SEQUENCES[name][0] for name in SELECTED_SEQUENCES]

# -lem występuje tylko tutaj. Jeśli EXE nie obsługują tej flagi, ustaw None.
JPEG_PARAMS = JPEGParams(
    opt_quant_coeffs=True,
    process_zero_coeffs=True,
    opt_entropy_tables=True,
    verbose_level=4,
    lambda_est_mode="Exhaustive",
    calc_psnr=True,
)


def check_config() -> None:
    """Pokaż plan i dostępność plików bez uruchamiania PJRD."""
    print(f"Katalog danych: {TO_TEST_DIR}")
    print(f"Referencja: {REFERENCE_ENCODER}")
    print(f"Q: {QUALITIES}, CF: {CHROMA_FORMATS}, klatek: {NUMBER_OF_FRAMES}")
    jobs = len(FILES_TO_TEST) * len(ENCODERS) * len(QUALITIES) * len(CHROMA_FORMATS)
    print(f"Plan: {jobs} uruchomień, łącznie klatek do zakodowania: {jobs * NUMBER_OF_FRAMES}")
    paths = [encoder.path for encoder in ENCODERS]
    paths.extend(FILES[name].input_file for name in FILES_TO_TEST)
    for path in paths:
        print("[OK]" if path.is_file() else "[BRAK]", path)


if __name__ == "__main__":
    check_config()
