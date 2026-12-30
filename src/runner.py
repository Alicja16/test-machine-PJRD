"""Budowanie i wykonywanie zadań PJRD. Uruchamiaj przez main.py."""
from dataclasses import dataclass
import hashlib
import json
import subprocess
import time
from datetime import datetime
from itertools import product
from pathlib import Path

from tqdm import tqdm
from src.parser import parse_job
import config as cfg


@dataclass(frozen=True)
class Job:
    file_name: str
    codec_name: str
    chroma_sub: str
    quality: int
    test_dir: Path
    output_file: Path
    log_file: Path
    command: tuple[str, ...]
    frames: int


def validate_config():
    if cfg.REFERENCE_ENCODER not in cfg.ENCODERS:
        raise ValueError("Brak kodera referencyjnego.")
    for values in (cfg.SELECTED_SEQUENCES, cfg.CHROMA_FORMATS, cfg.QUALITIES):
        if not values or len(set(values)) != len(values):
            raise ValueError(f"Pusta lista lub powtórzone wartości: {values}")
    if not set(cfg.CHROMA_FORMATS) <= {"444", "422", "420"}:
        raise ValueError("Obsługiwane formaty to 444, 422 i 420.")
    if not all(1 <= q <= 100 for q in cfg.QUALITIES):
        raise ValueError("Quality musi należeć do zakresu 1–100.")
    if cfg.JPEG_OPTIONS.get("-cp") != 1 or cfg.JPEG_OPTIONS.get("-v", 0) < 4:
        raise ValueError("Parser wymaga -cp 1 oraz -v co najmniej 4.")
    for path in cfg.ENCODERS.values():
        if not path.is_file():
            raise FileNotFoundError(path)
    count = cfg.NUMBER_OF_FRAMES
    if count is not None and (type(count) is not int or count < 1):
        raise ValueError("NUMBER_OF_FRAMES musi być dodatnią liczbą całkowitą lub None.")
    if min(cfg.WIDTH, cfg.HEIGHT) < 1 or cfg.START_FRAME < 0:
        raise ValueError("Sprawdź wymiary i zakres klatek.")
    counts = {}
    for name in cfg.SELECTED_SEQUENCES:
        filename, fps = cfg.SEQUENCES[name]
        path = cfg.DATA_DIR / filename
        if not path.is_file():
            raise FileNotFoundError(path)
        available, rest = divmod(path.stat().st_size, cfg.WIDTH * cfg.HEIGHT * 3)
        remaining = available - cfg.START_FRAME
        if rest or fps <= 0 or remaining < 1 or (count is not None and count > remaining):
            raise ValueError(f"{name}: sprawdź format, FPS i zakres klatek. Dostępne: {available}")
        counts[name] = remaining if count is None else count
    return counts


def build_jobs(root: Path, pilot: bool) -> list[Job]:
    counts = validate_config()
    names, formats, qualities = cfg.SELECTED_SEQUENCES, cfg.CHROMA_FORMATS, cfg.QUALITIES
    if pilot:
        names, formats, qualities = names[:1], formats[:1], qualities[:1]

    options = []
    for flag, value in cfg.JPEG_OPTIONS.items():
        if value is not None:
            options.extend((flag, str(int(value) if isinstance(value, bool) else value)))

    jobs = []
    for name, cf, q, codec in product(names, formats, qualities, cfg.ENCODERS):
        filename, fps = cfg.SEQUENCES[name]
        count = min(3, counts[name]) if pilot else counts[name]
        # PJRD czyta do końca przy pominięciu -nf. Liczba z rozmiaru RAW służy do kontroli.
        limit = ("-nf", str(count)) if pilot or cfg.NUMBER_OF_FRAMES is not None else ()
        folder = root / Path(filename).stem / codec / cf / f"Q{q}"
        output = folder / "out.mjpeg"
        command = (
            str(cfg.ENCODERS[codec]), "-i", str(cfg.DATA_DIR / filename),
            "-ff", "RAW", "-ps", f"{cfg.WIDTH}x{cfg.HEIGHT}", "-pt", "RGB", "-bd", "8",
            "-sf", str(cfg.START_FRAME), *limit, "-fr", str(fps),
            "-o", str(output), "-cf", cf, "-q", str(q), *options,
        )
        jobs.append(Job(filename, codec, cf, q, folder, output, folder / "log.txt", command, count))
    return jobs


def file_hash(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save_json(path: Path, data: dict) -> None:
    """Przerwany zapis nie może pozostawić połowy pliku JSON."""
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


def read_json(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Niepoprawny format {path}")
    return data


def manifest(jobs: list[Job], pilot: bool) -> dict:
    # Duże pliki RAW identyfikujemy przez ścieżkę, rozmiar i czas modyfikacji.
    inputs = {}
    for name in sorted({job.file_name for job in jobs}):
        path = cfg.DATA_DIR / name
        info = path.stat()
        inputs[name] = [str(path.resolve()), info.st_size, info.st_mtime_ns]
    return {
        "version": 1,
        "pilot": pilot,
        "reference": cfg.REFERENCE_ENCODER,
        "encoders": {name: file_hash(path) for name, path in cfg.ENCODERS.items()},
        "inputs": inputs,
        "commands": [list(job.command) for job in jobs],
    }


def completed(job: Job, digest: str) -> bool:
    """Pomijaj tylko zweryfikowane zadania ze zgodnym logiem i strumieniem."""
    try:
        info = read_json(job.test_dir / "job.json")
        if not info.get("verified") or info["sha256"] != digest:
            return False
        if info["command"] != list(job.command) or info["encoder"] != job.codec_name:
            return False
        if info["sequence"] != job.file_name or info["quality"] != job.quality or info["cf"] != job.chroma_sub:
            return False
        if info["log_sha256"] != file_hash(job.log_file):
            return False
        if job.output_file.exists():
            return file_hash(job.output_file) == info["stream_sha256"]
        return info.get("discarded") is True
    except (OSError, ValueError, KeyError, TypeError):
        return False


def run_job(job: Job, digest: str, discard: bool = False) -> bool:
    """Zachowaj wcześniejszą nieudaną próbę poza katalogiem przeszukiwanym przez parser."""
    if job.test_dir.exists():
        archive = job.test_dir.with_name(job.test_dir.name + "_old_" + datetime.now().strftime("%H%M%S_%f"))
        job.test_dir.rename(archive)
        for name in ("log.txt", "job.json"):
            path = archive / name
            if path.exists():
                path.rename(archive / (name + ".bak"))
    job.test_dir.mkdir(parents=True)
    start = time.perf_counter()
    with job.log_file.open("wb") as log:
        process = subprocess.run(job.command, stdout=log, stderr=subprocess.STDOUT)
    seconds = time.perf_counter() - start
    size = job.output_file.stat().st_size if job.output_file.is_file() else 0
    result = {
        "sequence": job.file_name, "encoder": job.codec_name,
        "reference": cfg.REFERENCE_ENCODER, "sha256": digest,
        "cf": job.chroma_sub, "quality": job.quality,
        "frames_requested": job.frames,
        "command": job.command, "return_code": process.returncode,
        "elapsed_seconds": seconds, "output_bytes": size,
        "process_ok": process.returncode == 0 and size > 0,
        "verified": False, "discarded": False,
    }
    path = job.test_dir / "job.json"
    save_json(path, result)
    try:
        result["psnr_RGB_db"] = parse_job(job.test_dir)["psnr_RGB_db"]
    except (ValueError, KeyError, IndexError, TypeError) as error:
        result["error"] = str(error)
        save_json(path, result)
        tqdm.write(f"Błąd: {error}. Log: {job.log_file}")
        return False

    result.update(verified=True, log_sha256=file_hash(job.log_file),
                  stream_sha256=file_hash(job.output_file))
    result["discarded"] = discard and job.output_file.suffix == ".mjpeg"
    save_json(path, result)
    if result["discarded"]:
        job.output_file.unlink()
    return True


def execute(root: Path, jobs: list[Job], plan: dict, discard: bool) -> int:
    hashes = plan["encoders"]
    pending = [job for job in jobs if not completed(job, hashes[job.codec_name])]
    skipped = len(jobs) - len(pending)
    success = failed = 0
    print(f"Wyniki: {root}", flush=True)
    print(f"Do wykonania: {len(pending)}. Pominięto: {skipped}.", flush=True)
    try:
        with tqdm(pending, desc="PJRD", unit="zad.", dynamic_ncols=True, smoothing=0) as bar:
            for job in bar:
                bar.set_postfix_str(f"{job.file_name.split('_')[0]} {job.codec_name} CF{job.chroma_sub} Q{job.quality}")
                if run_job(job, hashes[job.codec_name], discard):
                    success += 1
                else:
                    failed += 1
                    if not plan["pilot"]:
                        break
    except KeyboardInterrupt:
        print("\nPrzerwano. Bieżące nieukończone zadanie zostanie powtórzone.")
        return 130
    finally:
        remaining = len(pending) - success - failed
        print(f"Wykonano: {success} | Pominięto: {skipped} | Błędy: {failed} | Pozostało: {remaining}")
    return int(failed > 0)
