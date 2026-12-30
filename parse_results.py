"""Odczyt logów PJRD v2.0 (-v 3, -cp 1) dla jednej serii RGB."""
import argparse
import csv
import json
import math
import re
from pathlib import Path, PureWindowsPath


def check(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def parse_job(folder: Path) -> dict:
    job = json.loads((folder / "job.json").read_text(encoding="utf-8-sig"))
    check(job["process_ok"] and job["return_code"] == 0, "Błąd procesu PJRD")

    text = (folder / "log.txt").read_text(encoding="utf-8", errors="replace")
    check(text.rstrip().endswith("END-OF-LOG"), "Niepełny log")

    config, sep, summary = text.partition("SUMMARY:")
    check(bool(sep), "Brak SUMMARY")

    config = config.split("Run-time configuration:")[-1]

    # Log ma wiersze postaci 'nazwa = wartość jednostka'.
    def fields(section):
        return dict(re.findall(r"(?m)^[ \t]*([\w-]+)[ \t]*=[ \t]*(.+)$", section))

    settings = fields(config)
    metrics = fields(summary)

    for key, expected in {
        "Quality": job["quality"], "ChromaFormat": "CF" + str(job["cf"]),
        "PictureType": "RGB", "CalkPSNR": 1,
    }.items():
        check(settings[key].strip() == str(expected), f"Niezgodne pole {key}")
    check(PureWindowsPath(settings["InputFile"].strip()).name == job["sequence"], "Inny plik wejściowy w logu i w job.json")
    frames = int(metrics["TotalFrames"])
    check(frames > 0 and frames == job["frames_requested"] == int(settings["FramesToProcess"]), "Niezgodna liczba klatek")
    width, height = map(int, settings["PictureSize"].lower().split("x"))
    fps = float(settings["FrameRate"])
    check(min(width, height) > 0 and math.isfinite(fps) and fps > 0, "Błędny rozmiar lub FPS")

    # R liczymy z całego strumienia, aby uniknąć zaokrąglenia BPP w logu.
    size = int(job["output_bytes"])
    check(size > 0, "Pusty wynik")
    stream = folder / PureWindowsPath(settings["OutputFile"].strip()).name
    if stream.exists():
        check(stream.stat().st_size == size, "Rozmiar strumienia różni się od job.json")
    bits = size * 8
    rate = bits * fps / frames
    check(abs(rate / 1024 - float(metrics["Bitrate"].split()[0])) <= 0.001, "Bitrate z logu nie zgadza się z liczbą bajtów")
    row = dict(sequence=job["sequence"], encoder=job["encoder"], reference=job["reference"],
               cf=job["cf"], quality=job["quality"], frames=frames,
               start_frame=int(settings["StartFrame"]), fps=fps, width=width, height=height,
               output_bytes=size, bits=bits, bpp=bits/(frames*width*height),
               bitrate_kib_s=rate/1024, bitrate_Mbit_s=rate/1_000_000)

    # Zachowujemy osobno podsumowania kanałów. Nie zakładamy sposobu
    # uśredniania PSNR po klatkach przez PJRD.
    for channel in ("Y", "Cb", "Cr", "R", "G", "B"):
        value = float(metrics["PSNR-" + channel].split()[0])
        check(math.isfinite(value), f"Niepoprawny PSNR-{channel}")
        row[f"psnr_{channel}_db"] = value

    timing = re.search(r"AvgTime\s+Encode\s+([\d.]+)\s+us", summary)
    check(timing is not None, "Brak czasu Encode, sprawdź -v 3")
    row["encode_ms_per_frame"] = float(timing.group(1)) / 1000
    row["process_seconds"] = job["elapsed_seconds"]
    row["sha256"] = job["sha256"]
    for key in ("OptQuantCoeffs", "ProcessZeroCoeffs", "OptEntropyTables", "NumOptPassesBlock", "NumOptPassesPic", "LambdaEstMode", "DistCalkMode"):
        row[key] = settings.get(key, "").strip()
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Jeden katalog pilot_... lub series_...")
    parser.add_argument("--expected", type=int, help="Oczekiwana liczba zadań")
    args = parser.parse_args()
    root = args.folder
    folders = sorted({p.parent for pattern in ("job.json", "log.txt")
                      for p in root.rglob(pattern)})
    if not folders:
        parser.error("Nie znaleziono wyników w podanym folderze")
    if args.expected is not None and len(folders) != args.expected:
        parser.error(f"Znaleziono {len(folders)} zadań, oczekiwano {args.expected}")
    rows = []
    seen = set()
    for folder in folders:
        try:
            row = parse_job(folder)
        except (OSError, KeyError, ValueError, TypeError, IndexError) as error:
            parser.error(f"{folder}: {error}")
        key = tuple(row[k] for k in ("sequence", "encoder", "cf", "quality"))
        if key in seen:
            parser.error(f"Powtórzony punkt {key}. Wskaż jedną serię.")
        seen.add(key)
        rows.append(row)
        print(f"[OK] {key} | {row['frames']} kl. | {row['bpp']:.6f} bpp")
    target = root / "summary.csv"
    with target.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), delimiter=";")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Zapisano {len(rows)} wyników w {target}")


if __name__ == "__main__":
    main()
