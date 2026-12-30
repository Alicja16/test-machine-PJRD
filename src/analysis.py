"""Analiza jednej serii PJRD. Uruchom z katalogu projektu przez python -m src.analysis."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from src.parser import check, parse_series
from metrics.xBjontegaardMetric import xBjontegaardMetric as BD

def compare(base, test, column):
    # A = referencja, B = badany koder. Metoda promotora oczekuje 4 par.
    a = base["bpp"].to_numpy(float)
    b = test["bpp"].to_numpy(float)
    qa = base[column].to_numpy(float)
    qb = test[column].to_numpy(float)
    for values in (a, b, qa, qb):
        check(np.isfinite(values).all() and (np.diff(values) > 0).all(),
              f"{column}: wartości muszą być skończone i rosnące")
    check(min(a[0], b[0]) > 0, "BPP musi być dodatnie")
    # Każda delta ma własną oś całkowania. Brak przedziału dla jednej
    # z nich nie unieważnia drugiej. Nie ekstrapolujemy krzywych.
    rate = psnr = np.nan
    if max(qa[0], qb[0]) < min(qa[-1], qb[-1]):
        rate = 100 * BD.bjontegaard_drate_new(a, qa, b, qb)
        check(np.isfinite(rate), "Nieprawidłowy BD-Rate")
    if max(a[0], b[0]) < min(a[-1], b[-1]):
        psnr = BD.bjontegaard_dpsnr_new(a, qa, b, qb)
        check(np.isfinite(psnr), "Nieprawidłowy BD-PSNR")
    return rate, psnr


def calculate_bd(data: pd.DataFrame, channels: bool = False):
    """Raz zweryfikuj krzywe i oblicz delty dla wybranych miar jakości."""
    check(not data.empty, "Brak danych")
    check(data.reference.nunique() == 1, "Wymagana jedna referencja")
    ref = data.reference.iloc[0]
    encoders = set(data.encoder)
    check(ref in encoders and len(encoders) >= 2, "Brak pary do porównania")
    check(data.groupby("encoder").sha256.nunique().eq(1).all(), "Różne kompilacje kodera")
    check(data.quality.nunique() == 4, "Metoda promotora wymaga czterech wartości Q")
    rgb_rows, channel_rows = [], []
    for (sequence, cf), group in data.groupby(["sequence", "cf"]):
        label = f"{sequence} CF{cf}"
        check(set(group.encoder) == encoders, f"{label}: brak kodera")
        for field in ("width", "height", "fps", "start_frame", "frames"):
            check(group[field].nunique() == 1, f"{label}: różne {field}")
        curves = {}
        for name, points in group.groupby("encoder"):
            check(len(points) == points.quality.nunique() == 4, f"{label}, {name}: niepełna krzywa")
            curves[name] = points.sort_values("quality")
        for name in sorted(encoders - {ref}):
            keys = dict(sequence=sequence, cf=cf, reference=ref, encoder=name)
            for channel in (("RGB", "R", "G", "B", "Y") if channels else ("RGB",)):
                try:
                    rate, psnr = compare(curves[ref], curves[name], f"psnr_{channel}_db")
                except ValueError as exc:
                    raise ValueError(f"{label}, {name}, {channel}: {exc}") from exc
                warnings = []
                if np.isnan(rate):
                    warnings.append("BD-Rate: brak wspólnego zakresu PSNR")
                if np.isnan(psnr):
                    warnings.append("BD-PSNR: brak wspólnego zakresu BPP")
                status = " | ".join(warnings) or "OK"
                if warnings:
                    print(f"[N/D] {label}, {name}, {channel}: {status}")
                if channel == "RGB":
                    rgb_rows.append(dict(**keys, bd_rate_RGB_pct=rate, bd_psnr_RGB_db=psnr, status=status))
                else:
                    channel_rows.append(dict(**keys, channel=channel, bd_rate_pct=rate, bd_psnr_db=psnr, status=status))
    return pd.DataFrame(rgb_rows), pd.DataFrame(channel_rows)


def analyze(folder: Path, expected=None, bd=False, channels=False):
    """Odczytaj istniejące logi. Nie uruchamia koderów."""
    folder = Path(folder).resolve()
    print(f"Analizowany katalog: {folder}", flush=True)
    data = pd.DataFrame(parse_series(folder, expected))
    outputs = {"summary_rgb.csv": data}
    if bd or channels:
        rgb, components = calculate_bd(data, channels)
        outputs["bd_rgb.csv"] = rgb
        if channels:
            outputs["bd_results.csv"] = components
        grouped = rgb.groupby(["encoder", "cf"])[["bd_rate_RGB_pct", "bd_psnr_RGB_db"]]
        # Nie pokazuj średniej dla miary, której brakuje dla części sekwencji.
        print(grouped.agg(lambda x: x.mean(skipna=False)).round(6))
    for filename, table in outputs.items():
        table.to_csv(folder / filename, na_rep="NA", sep=";", index=False, encoding="utf-8-sig")
        print(f"{filename}: {len(table)} wierszy")
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--expected", type=int, help="Oczekiwana liczba zadań")
    parser.add_argument("--bd", action="store_true", help="Oblicz BD dla PSNR RGB")
    parser.add_argument("--channels", action="store_true", help="Oblicz też BD dla R, G, B i Y")
    args = parser.parse_args()
    analyze(args.folder, args.expected, args.bd, args.channels)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError) as error:
        raise SystemExit(f"Błąd: {error}")
