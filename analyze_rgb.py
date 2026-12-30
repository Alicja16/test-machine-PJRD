"""Analiza jednej serii PJRD (-v 4). Wymaga parse_results.py, a dla BD także calculate_bd.py."""
import argparse
import math
import re
from pathlib import Path

import pandas as pd
from parse_results import parse_job, check


def rgb_psnr(folder: Path, row: dict) -> float:
    """Łączny PSNR dla równych wag R,G,B i klatek tej samej wielkości."""
    text = (folder / "log.txt").read_text(encoding="utf-8", errors="replace")
    frames = re.findall(r"(?m)^\s*Frame\s+(\d+)\s+PSNR\[dB\]:([^\n]+)", text)
    count = row["frames"]
    check(len(frames) == count, "Potrzebne wyniki każdej klatki. Ustaw verbose_level=4.")
    numbers = [int(number) for number, _ in frames]
    check(numbers == list(range(numbers[0], numbers[0] + count)), "Luka lub duplikat klatki")

    values = {channel: [] for channel in "RGB"}
    sizes = 0
    for number, line in frames:
        size = re.search(r"Size\[B\]\s*=\s*(\d+)", line)
        check(size is not None, f"Brak rozmiaru klatki {number}")
        sizes += int(size.group(1))
        for channel in values:
            match = re.search(rf"\b{channel}\s*=\s*(\S+)", line)
            check(match is not None, f"Brak {channel} w klatce {number}")
            value = float(match.group(1))
            check(math.isfinite(value), f"Sprawdź PSNR {channel} w klatce {number}")
            values[channel].append(value)
    check(sizes == row["output_bytes"], "Suma rozmiarów klatek różni się od wielkości MJPEG")

    # W tym wariancie PJRD wartości w SUMMARY są średnimi w dB.
    # Dopuszczamy błąd zaokrąglenia w logu (4 miejsca po przecinku).
    for channel, samples in values.items():
        avg = math.fsum(samples) / count
        check(abs(avg - row[f"psnr_{channel}_db"]) < 0.000052, f"Sprawdź sposób agregacji PSNR-{channel} w SUMMARY")

    # 10^(-PSNR/10) = MSE / MAX^2. Wspólny MAX skraca się we wzorze.
    errors = [10 ** (-db / 10) for samples in values.values() for db in samples]
    return -10 * math.log10(math.fsum(errors) / (3 * count))


def calculate_rgb_bd(data):
    # compare wywołuje oryginalne funkcje xBjontegaardMetric od promotora.
    from calculate_bd import compare

    check(data.reference.nunique() == 1, "Niejednoznaczna referencja")
    reference = data.reference.iloc[0]
    names = set(data.encoder)
    check(reference in names and len(names) >= 2, "Brak pary do porównania")
    check(data.groupby("encoder").sha256.nunique().eq(1).all(), "Różne kompilacje kodera")
    results = []
    for (sequence, cf), group in data.groupby(["sequence", "cf"]):
        check(set(group.encoder) == names, f"{sequence} CF{cf}: brak kodera")
        for field in ("width", "height", "fps", "start_frame", "frames"):
            check(group[field].nunique() == 1, f"Niezgodne pole {field}")
        base = group[group.encoder == reference].sort_values("quality")
        check(len(base) == base.quality.nunique() == 4, "Wymagane 4 różne Q")
        for name in sorted(names - {reference}):
            test = group[group.encoder == name].sort_values("quality")
            check(base.quality.tolist() == test.quality.tolist(), "Niezgodne Q")
            rate, psnr = compare(base, test, "psnr_RGB_db")
            results.append(dict(sequence=sequence, cf=cf, reference=reference,
                                encoder=name, bd_rate_RGB_pct=rate, bd_psnr_RGB_db=psnr))
    return pd.DataFrame(results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--expected", type=int, help="Oczekiwana liczba zadań")
    parser.add_argument("--bd", action="store_true", help="Policz BD dla czterech Q")
    args = parser.parse_args()
    root = args.folder
    folders = sorted({p.parent for pattern in ("job.json", "log.txt") for p in root.rglob(pattern)})
    check(bool(folders), "Nie znaleziono wyników")
    if args.expected is not None:
        check(len(folders) == args.expected, f"Liczba zadań: {len(folders)} zamiast {args.expected}")
    rows = []
    for folder in folders:
        try:
            row = parse_job(folder)
            row["psnr_RGB_db"] = rgb_psnr(folder, row)
            rows.append(row)
        except (ValueError, KeyError, OSError) as exc:
            raise SystemExit(f"{folder}: {exc}") from exc
    data = pd.DataFrame(rows)
    keys = ["sequence", "cf", "encoder", "quality"]
    check(not data.duplicated(keys).any(), "Powtórzony punkt. Wskaż tylko jedną serię.")
    data.to_csv(root / "summary_rgb.csv", sep=";", index=False, encoding="utf-8-sig")
    print(data[keys + ["bpp", "psnr_RGB_db"]].round(6).to_string(index=False))
    if args.bd:
        bd = calculate_rgb_bd(data)
        bd.to_csv(root / "bd_rgb.csv", sep=";", index=False, encoding="utf-8-sig")
        print(bd.round(6).to_string(index=False))


if __name__ == "__main__":
    try:
        main()
    except ValueError as exc:
        raise SystemExit(str(exc))
