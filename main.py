"""PJRD — domyślnie wykonuje pełną serię, analizę i raporty. Podgląd: --plan."""
import argparse
import subprocess
from datetime import datetime
from pathlib import Path

import config as cfg
from src import runner
from src.analysis import analyze
from src.reports import generate_reports


def options():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--plan", action="store_true", help="Tylko sprawdź konfigurację i pokaż plan")
    mode.add_argument("--run", action="store_true", help="Pełna seria (domyślnie)")
    mode.add_argument("--pilot", action="store_true", help="Pierwsza sekwencja, CF i Q dla każdego kodera")
    mode.add_argument("--resume", type=Path, help="Wznów serię lub pilota z manifest.json")
    mode.add_argument("--report", type=Path, help="Ponownie przelicz logi i wygeneruj raporty")
    mode.add_argument("--from-csv", type=Path, help="Generuj raporty wyłącznie z gotowych CSV")
    parser.add_argument("--no-excel", action="store_true", help="Pomiń eksport do Excela")
    parser.add_argument("--rgb-only", action="store_true", help="Pomiń dodatkowe raporty kanałów")
    parser.add_argument("--discard-mjpeg", action="store_true",
                        help="Usuń nowe MJPEG po kontroli logów i rozmiaru")
    args = parser.parse_args()
    if args.discard_mjpeg and (args.plan or args.report or args.from_csv):
        parser.error("--discard-mjpeg dotyczy tylko kodowania.")
    return args


def prepare(root, pilot, preview):
    """Sprawdź dane i zbuduj listę komend bez zapisywania wyników."""
    jobs = runner.build_jobs(root, pilot)
    folders = {job.test_dir.resolve() for job in jobs}
    if len(folders) != len(jobs) or any(root not in p.parents for p in folders):
        raise ValueError("Kolizja katalogów lub ścieżka poza katalogiem serii.")
    print(f"Zadania: {len(jobs)}, łącznie klatek: {sum(job.frames for job in jobs)}")
    if preview:
        for name, count in {job.file_name: job.frames for job in jobs}.items():
            print(f"{name}: {count} klatek")
        for job in jobs[:len(cfg.ENCODERS)]:
            print(subprocess.list2cmdline(job.command))
        print("Tylko plan. Nie uruchomiono kodowania.")
    elif not pilot and (len(cfg.ENCODERS) < 2 or len(cfg.QUALITIES) != 4
                        or set(cfg.CHROMA_FORMATS) != {"444", "422", "420"}):
        raise ValueError("Pełny raport wymaga minimum 2 koderów, 4 Q oraz CF444, CF422 i CF420.")
    return jobs


def main():
    args = options()
    existing = args.resume or args.report or args.from_csv
    label = "pilot" if args.pilot else "series"
    root = existing or cfg.RESULTS_DIR / f"{label}_{datetime.now():%Y%m%d_%H%M%S_%f}"
    root = root.resolve()
    if existing and not root.is_dir():
        raise ValueError(f"Brak katalogu: {root}")

    manifest = root / "manifest.json"
    saved = None
    if args.resume or (args.report and manifest.is_file()):
        saved = runner.read_json(manifest)
    pilot = saved["pilot"] if saved is not None else args.pilot
    jobs = None
    if not (args.report or args.from_csv):
        jobs = prepare(root, pilot, args.plan)
        if args.plan:
            return

    if not existing:
        root.mkdir(parents=True, exist_ok=False)
    lock = root / ".running"
    try:
        lock.touch(exist_ok=False)
    except FileExistsError:
        raise ValueError(f"Seria jest zajęta. Sprawdź {lock}") from None
    try:
        if jobs:
            plan = runner.manifest(jobs, pilot)
            if args.resume and plan != saved:
                raise ValueError("Zmieniono parametry, kodery lub dane. Przywróć ustawienia serii.")
            if not args.resume:
                runner.save_json(manifest, plan)
            status = runner.execute(root, jobs, plan, args.discard_mjpeg)
            if status:
                flags = ["--" + key.replace("_", "-") for key in ("rgb_only", "no_excel", "discard_mjpeg")
                         if getattr(args, key)]
                print(subprocess.list2cmdline(["python", "main.py", "--resume", str(root), *flags]))
                raise SystemExit(status)

        channels = not (pilot or args.rgb_only)
        if not args.from_csv:
            print("Analiza logów", flush=True)
            analyze(root, expected=len(jobs) if jobs else None, bd=not pilot, channels=channels)
        if pilot:
            print("Pilot zakończony. Jeden punkt Q wystarcza do kontroli, ale nie do BD.")
            return
        print("Generowanie raportów", flush=True)
        generate_reports(root, channels=channels, excel=not args.no_excel)
        print(f"Gotowe: {root}")
    finally:
        lock.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        raise SystemExit(130)
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit(f"Błąd: {error}")
