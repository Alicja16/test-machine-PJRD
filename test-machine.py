"""
PJRD — plan bez argumentów,
--pilot dla pierwszej pary ustawień,
--run dla serii.
"""
import argparse
import hashlib
import json
import subprocess
import time
from datetime import datetime
from itertools import product
from pathlib import Path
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


def run_job(job: TestJob, digest: str) -> bool:
    job.test_dir.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    with job.log_file.open("wb") as log:
        process = subprocess.run(job.command, stdout=log, stderr=subprocess.STDOUT)
    seconds = time.perf_counter() - start
    size = job.output_file.stat().st_size if job.output_file.is_file() else 0
    # To kontrola procesu i pliku. Liczbę klatek oraz PSNR sprawdzimy w parserze.
    ok = process.returncode == 0 and size > 0
    result = {
        "sequence": job.file_name, "encoder": job.codec_name,
        "reference": cfg.REFERENCE_ENCODER, "sha256": digest,
        "cf": job.chroma_sub, "quality": job.quality,
        "frames_requested": cfg.FILES[job.file_name].number_of_frames,
        "command": job.command, "return_code": process.returncode,
        "elapsed_seconds": seconds, "output_bytes": size, "process_ok": ok,
    }
    (job.test_dir / "job.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"  kod={process.returncode}, bajty={size}, czas={seconds:.2f} s")
    print(f"  Log: {job.log_file}")
    if not ok:
        print(job.log_file.read_text(encoding="utf-8", errors="replace")[-1200:])
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--pilot", action="store_true", help="Pierwszy plik, CF i Q dla każdego EXE")
    mode.add_argument("--run", action="store_true", help="Cała seria z config.py")
    args = parser.parse_args()
    validate_config()
    label = "pilot" if args.pilot else "series"
    root = cfg.RESULTS_DIR / f"{label}_{datetime.now():%Y%m%d_%H%M%S_%f}"
    jobs = build_jobs(root, args.pilot)
    frames = sum(cfg.FILES[j.file_name].number_of_frames or 1 for j in jobs)
    print(f"Zadania: {len(jobs)}, łącznie klatek: {frames}")
    for job in jobs[:len(cfg.ENCODERS)]:
        print(subprocess.list2cmdline(job.command))
    if not (args.pilot or args.run):
        print("Tylko plan. Aby wykonać próbę, dodaj --pilot.")
        return 0

    hashes = {e.name: hashlib.sha256(e.path.read_bytes()).hexdigest() for e in cfg.ENCODERS}
    print(f"Wyniki: {root}")
    failures = 0
    for i, job in enumerate(jobs, 1):
        print(f"[{i}/{len(jobs)}] {job.file_name} | {job.codec_name} | CF{job.chroma_sub} | Q{job.quality}", flush=True)
        if not run_job(job, hashes[job.codec_name]):
            failures += 1
            if not args.pilot:
                break
    return int(failures > 0)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit(f"Błąd: {error}")
