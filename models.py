"""Modele maszyny testowej PJRD. Wymagany Python 3.10 lub nowszy."""
from dataclasses import dataclass, fields
from pathlib import Path

class ShowInfo:
    """Wspólne wyświetlanie pól klas danych."""
    def show_info(self) -> None:
        for field in fields(self):
            print(f"{field.name}: {getattr(self, field.name)}")
        print()


@dataclass(frozen=True)
class FileParams(ShowInfo):
    """Parametry obrazu lub sekwencji wejściowej."""

    input_file: Path
    file_format: str
    picture_width: int
    picture_height: int
    frame_rate: int | None = None
    picture_format: str | None = None
    picture_type: str | None = None
    bit_depth: int | None = None
    chroma_format: str | None = None
    start_frame: int | None = None
    number_of_frames: int | None = None

    @property
    def picture_size(self) -> str:
        return f"{self.picture_width}x{self.picture_height}"


@dataclass(frozen=True)
class JPEGParams(ShowInfo):
    """Wspólne opcje PJRD. Wartość None oznacza pominięcie argumentu."""

    opt_quant_coeffs: bool
    process_zero_coeffs: bool
    opt_entropy_tables: bool
    verbose_level: int
    quant_tab_layout: str | None = None
    restart_interval: int | None = None
    num_opt_passes_block: int | None = None
    num_opt_passes_pic: int | None = None
    lambda_est_mode: str | None = None
    dist_calc_mode: str | None = None
    calc_psnr: bool | None = None


@dataclass(frozen=True)
class PJRDEncoder(ShowInfo):
    """Jedna kompilacja Release. Nazwa identyfikuje wariant w raportach."""
    name: str
    path: Path


@dataclass(frozen=True)
class TestJob(ShowInfo):
    """Jedno wywołanie kodera dla danego pliku, formatu chromy i Q."""
    file_name: str
    codec_name: str
    chroma_sub: str
    quality: int
    test_dir: Path
    output_file: Path
    log_file: Path
    command: tuple[str, ...]
    recon_file: Path | None = None


@dataclass(frozen=True)
class TestResult(ShowInfo):
    """Wynik zadania. Brak pomiaru zapisujemy jako None, również po błędzie."""
    job: TestJob
    return_code: int
    encoder_sha256: str | None = None
    frames_encoded: int | None = None
    total_bits: int | None = None
    psnr_rgb_db: float | None = None
    encoding_time_s: float | None = None
    error: str | None = None


# Mapy używane przez params_to_args(). Zachowujemy dotychczasowe flagi PJRD.
# -cf i -q są dodawane przy budowaniu konkretnego zadania.
FILE_PARAMS_MAP = {
    "-i": "input_file",
    "-ff": "file_format",
    "-ps": "picture_size",
    "-pw": "picture_width",
    "-ph": "picture_height",
    "-pt": "picture_type",
    "-bd": "bit_depth",
    "-sf": "start_frame",
    "-nf": "number_of_frames",
    "-fr": "frame_rate",
}

JPEG_PARAMS_MAP = {
    "-qtl": "quant_tab_layout",
    "-ri": "restart_interval",
    "-oqc": "opt_quant_coeffs",
    "-pzc": "process_zero_coeffs",
    "-oet": "opt_entropy_tables",
    "-npb": "num_opt_passes_block",
    "-npp": "num_opt_passes_pic",
    "-lem": "lambda_est_mode",
    "-dcm": "dist_calc_mode",
    "-cp": "calc_psnr",
    "-v": "verbose_level",
}