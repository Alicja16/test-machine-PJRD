"""Plan testów PJRD, pilot, pełna seria i wznowienie od ostatniego poprawnego zadania."""

import argparse
import hashlib
import json
import subprocess
import time
from datetime import datetime
from itertools import product
from pathlib import Path

from tqdm import tqdm
from src.parser import parse_job, rgb_psnr
import config as cfg
from src.models import FILE_PARAMS_MAP, JPEG_PARAMS_MAP, TestJob


def params_to_args(params, mapping: dict[str, str]) -> list[str]:
    """None pomijamy, ale wartości 0 i False przekazujemy do PJRD."""
    args = []
    for flag, attribute in mapping.items():
        value = getattr(params, attribute)
        if value is None:
            continue
        if isinstance(value, bool):
            value = int(value)
        args.extend([flag, str(value)])
    return args


def validate_config() -> None:
    names = [encoder.name for encoder in cfg.ENCODERS]
    if cfg.REFERENCE_ENCODER not in names:
        raise ValueError("Brak kodera referencyjnego na liście ENCODERS.")
    for values in (names, cfg.FILES_TO_TEST, cfg.CHROMA_FORMATS, cfg.QUALITIES):
        if not values or len(set(values)) != len(values):
            raise ValueError(f"Pusta lista lub powtórzone wartości: {values}")
    if not set(cfg.CHROMA_FORMATS) <= {"444", "422", "420"}:
        raise ValueError("Obsługiwane formaty to 444, 422 i 420.")
    if not all(1 <= q <= 100 for q in cfg.QUALITIES):
        raise ValueError("Quality musi należeć do zakresu 1–100.")
    for encoder in cfg.ENCODERS:
        if not encoder.path.is_file():
            raise FileNotFoundError(encoder.path)
    for name in cfg.FILES_TO_TEST:
        data = cfg.FILES[name]
        if not data.input_file.is_file():
            raise FileNotFoundError(data.input_file)
        if data.file_format == "RAW":
            if data.picture_type != "RGB" or data.bit_depth != 8:
                raise ValueError("Kontrola RAW obsługuje obecnie tylko RGB 8-bit.")
            frame_bytes = data.picture_width * data.picture_height * 3
            available, rest = divmod(data.input_file.stat().st_size, frame_bytes)
            start = data.start_frame or 0
            count = data.number_of_frames or 0
            if rest or start < 0 or count < 1 or start + count > available:
                raise ValueError(f"{name}: sprawdź zakres klatek i format. Dostępne: {available}")


def build_jobs(root: Path, pilot: bool) -> list[TestJob]:
    """Jedno zadanie obejmuje wszystkie wybrane klatki jednej sekwencji."""
    files = cfg.FILES_TO_TEST
    formats = cfg.CHROMA_FORMATS
    qualities = cfg.QUALITIES
    if pilot:
        files, formats, qualities = files[:1], formats[:1], qualities[:1]

    jpeg_args = params_to_args(cfg.JPEG_PARAMS, JPEG_PARAMS_MAP)
    # Rozdzielczość podajemy raz przez -ps, więc pomijamy -pw i -ph.
    file_map = {k: v for k, v in FILE_PARAMS_MAP.items() if k not in ("-pw", "-ph")}
    jobs = []
    for name, cf, q, encoder in product(files, formats, qualities, cfg.ENCODERS):
        data = cfg.FILES[name]
        folder = root / Path(name).stem / encoder.name / cf / f"Q{q}"
        output = folder / ("out.mjpeg" if data.file_format == "RAW" else "out.jpeg")
        command = (
            str(encoder.path),
            *params_to_args(data, file_map),
            "-o", str(output), "-cf", cf, "-q", str(q),
            *jpeg_args,
        )
        jobs.append(TestJob(
            file_name=name, codec_name=encoder.name, chroma_sub=cf, quality=q,
            test_dir=folder, output_file=output, log_file=folder / "log.txt",
            command=command,
        ))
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


def manifest(jobs: list[TestJob], pilot: bool) -> dict:
    # Duże pliki RAW identyfikujemy przez ścieżkę, rozmiar i czas modyfikacji.
    inputs = {}
    for name in sorted({job.file_name for job in jobs}):
        path = cfg.FILES[name].input_file
        info = path.stat()
        inputs[name] = [str(path.resolve()), info.st_size, info.st_mtime_ns]
    return {
        "version": 1,
        "pilot": pilot,
        "reference": cfg.REFERENCE_ENCODER,
        "encoders": {e.name: file_hash(e.path) for e in cfg.ENCODERS},
        "inputs": inputs,
        "commands": [list(job.command) for job in jobs],
    }


def completed(job: TestJob, digest: str) -> bool:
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


def run_job(job: TestJob, digest: str, discard: bool = False) -> bool:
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
    data = cfg.FILES[job.file_name]
    result = {
        "sequence": job.file_name, "encoder": job.codec_name,
        "reference": cfg.REFERENCE_ENCODER, "sha256": digest,
        "cf": job.chroma_sub, "quality": job.quality,
        "frames_requested": data.number_of_frames or 1,
        "command": job.command, "return_code": process.returncode,
        "elapsed_seconds": seconds, "output_bytes": size,
        "process_ok": process.returncode == 0 and size > 0,
        "verified": False, "discarded": False,
    }
    path = job.test_dir / "job.json"
    save_json(path, result)
    try:
        row = parse_job(job.test_dir)
        result["psnr_RGB_db"] = rgb_psnr(job.test_dir, row)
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


def execute(root: Path, jobs: list[TestJob], plan: dict, discard: bool) -> int:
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
        if remaining or failed:
            option = " --discard-mjpeg" if discard else ""
            print(f'python -m src.test_machine --resume "{root}"{option}')
    return int(failed > 0)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--plan", action="store_true", help="Pokaż plan bez kodowania (domyślnie)")
    mode.add_argument("--pilot", action="store_true", help="Pierwszy plik, CF i Q dla każdego EXE")
    mode.add_argument("--run", action="store_true", help="Uruchom całą serię")
    mode.add_argument("--resume", type=Path, help="Katalog serii z manifest.json")
    parser.add_argument("--discard-mjpeg", action="store_true",
                        help="Usuń wyłącznie nowo zakodowane MJPEG po weryfikacji logów i rozmiaru")
    args = parser.parse_args()
    validate_config()
    if (cfg.JPEG_PARAMS.verbose_level < 4 or not cfg.JPEG_PARAMS.calc_psnr):
        parser.error("Wymagane verbose_level >= 4 oraz calc_psnr=True.")
    pilot = args.pilot
    if args.resume:
        root = args.resume.resolve()
        saved = read_json(root / "manifest.json")
        pilot = saved["pilot"]
    else:
        label = "pilot" if pilot else "series"
        root = (cfg.RESULTS_DIR / f"{label}_{datetime.now():%Y%m%d_%H%M%S_%f}").resolve()
    jobs = build_jobs(root, pilot)
    folders = [job.test_dir.resolve() for job in jobs]
    if len(set(folders)) != len(jobs) or any(root not in p.parents for p in folders):
        parser.error("Kolizja katalogów lub ścieżka poza katalogiem serii.")
    frames = sum(cfg.FILES[j.file_name].number_of_frames or 1 for j in jobs)
    print(f"Zadania: {len(jobs)}, łącznie klatek: {frames}")
    if not (args.pilot or args.run or args.resume):
        for job in jobs[:len(cfg.ENCODERS)]:
            print(subprocess.list2cmdline(job.command))
        print("Tylko plan. Aby wykonać próbę, dodaj --pilot.")
        return 0
    plan = manifest(jobs, pilot)
    if args.resume:
        if plan != saved:
            parser.error("Zmieniono parametry, kodery lub dane. Przywróć ustawienia albo utwórz nową serię.")
    else:
        root.mkdir(parents=True, exist_ok=False)
        save_json(root / "manifest.json", plan)

    lock = root / ".running"
    try:
        lock.touch(exist_ok=False)
    except FileExistsError:
        parser.error("Seria zajęta. Po awarii usuń .running tylko po sprawdzeniu, że seria nie działa.")
    try:
        return execute(root, jobs, plan, args.discard_mjpeg)
    finally:
        lock.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit(f"Błąd: {error}")
