"""PJRD — domyślnie wykonuje pełną serię, analizę i raporty. Podgląd: --plan."""
import argparse
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import config as cfg
from src import test_machine as runner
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


def finish(root, args, pilot=False, expected=None):
    """Pracuj zawsze na jawnie wybranej serii, niezależnie od dat pozostałych katalogów."""
    if not args.from_csv:
        print("Analiza logów", flush=True)
        analyze(root, expected=expected, bd=not pilot, channels=not (pilot or args.rgb_only))
    if pilot:
        print("Pilot zakończony. Jeden punkt Q wystarcza do kontroli, ale nie do BD.")
        return
    print("Generowanie raportów", flush=True)
    generate_reports(root, channels=not args.rgb_only, excel=not args.no_excel)
    print(f"Gotowe: {root}", flush=True)


def main():
    args = options()
    if args.report or args.from_csv:
        root = (args.report or args.from_csv).resolve()
        if not root.is_dir():
            raise ValueError(f"Brak katalogu: {root}")
        if (root / ".running").exists():
            raise ValueError("Seria jest zajęta. Zaczekaj na jej zakończenie.")
        manifest = root / "manifest.json"
        pilot = bool(args.report and manifest.is_file() and runner.read_json(manifest)["pilot"])
        finish(root, args, pilot)
        return 0

    runner.validate_config()
    if cfg.JPEG_PARAMS.verbose_level < 4 or not cfg.JPEG_PARAMS.calc_psnr:
        raise ValueError("Ustaw verbose_level=4 oraz calc_psnr=True w config.py.")
    if args.resume:
        root = args.resume.resolve()
        saved = runner.read_json(root / "manifest.json")
        pilot = saved["pilot"]
    else:
        pilot = args.pilot
        label = "pilot" if pilot else "series"
        root = (cfg.RESULTS_DIR / f"{label}_{datetime.now():%Y%m%d_%H%M%S_%f}").resolve()

    jobs = runner.build_jobs(root, pilot)
    folders = {job.test_dir.resolve() for job in jobs}
    if len(folders) != len(jobs) or any(root not in p.parents for p in folders):
        raise ValueError("Kolizja katalogów lub ścieżka poza katalogiem serii.")
    frames = sum(cfg.FILES[j.file_name].number_of_frames or 1 for j in jobs)
    print(f"Zadania: {len(jobs)}, łącznie klatek: {frames}")
    if args.plan:
        for job in jobs[:len(cfg.ENCODERS)]:
            print(subprocess.list2cmdline(job.command))
        print("Tylko plan. Nie uruchomiono kodowania.")
        return 0

    if not pilot and (len(cfg.ENCODERS) < 2 or len(cfg.QUALITIES) != 4
                      or set(cfg.CHROMA_FORMATS) != {"444", "422", "420"}):
        raise ValueError("Pełny raport wymaga minimum 2 koderów, 4 Q oraz CF444, CF422 i CF420.")

    plan = runner.manifest(jobs, pilot)
    if args.resume:
        if plan != saved:
            raise ValueError("Zmieniono parametry, kodery lub dane. Przywróć ustawienia albo utwórz nową serię.")
    else:
        root.mkdir(parents=True, exist_ok=False)
        runner.save_json(root / "manifest.json", plan)

    lock = root / ".running"
    try:
        lock.touch(exist_ok=False)
    except FileExistsError:
        raise ValueError(f"Seria jest zajęta. Sprawdź {lock}") from None
    try:
        status = runner.execute(root, jobs, plan, args.discard_mjpeg)
        if status:
            flags = "".join(f" --{key}" for key, active in [
                ("rgb-only", args.rgb_only), ("no-excel", args.no_excel),
                ("discard-mjpeg", args.discard_mjpeg)] if active)
            print(f'Wznowienie z analizą i raportami: python main.py --resume "{root}"{flags}')
            return status
        finish(root, args, pilot, len(jobs))
        return 0
    finally:
        lock.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130)
    except (OSError, ValueError, KeyError) as error:
        print(f"Błąd: {error}", file=sys.stderr)
        raise SystemExit(1)
