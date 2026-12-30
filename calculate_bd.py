"""Porównanie każdego kodera z referencją z summary.csv, oddzielnie dla każdego CF."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from metrics.xBjontegaardMetric import xBjontegaardMetric as BD


def check(condition, message):
    if not condition:
        raise ValueError(message)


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
    check(max(a[0], b[0]) < min(a[-1], b[-1]), "Brak wspólnego zakresu BPP")
    check(max(qa[0], qb[0]) < min(qa[-1], qb[-1]), "Brak wspólnego zakresu PSNR")
    rate = 100 * BD.bjontegaard_drate_new(a, qa, b, qb)
    psnr = BD.bjontegaard_dpsnr_new(a, qa, b, qb)
    check(np.isfinite([rate, psnr]).all(), "Nieprawidłowa delta")
    return rate, psnr


def calculate(data):
    check(not data.empty, "Pusty plik")
    check(data.reference.nunique() == 1, "Wybierz serię z jedną referencją")
    ref = data.reference.iloc[0]
    encoders = list(data.encoder.unique())
    check(ref in encoders and len(encoders) >= 2, "Brak referencji lub kodera badanego")
    for name, group in data.groupby("encoder"):
        check(group.sha256.nunique() == 1, f"Różne kompilacje {name}")
    rows = []
    for (sequence, cf), group in data.groupby(["sequence", "cf"], sort=False):
        label = f"{sequence}, CF{cf}"
        for field in ("width", "height", "fps", "frames", "start_frame"):
            check(group[field].nunique(dropna=False) == 1, f"{label}: różne {field}")
        check(set(group.encoder) == set(encoders), f"{label}: brak kodera")
        curves = {}
        for name, points in group.groupby("encoder"):
            points = points.sort_values("quality")
            check(len(points) == 4 and points.quality.nunique() == 4,
                  f"{label}, {name}: potrzeba dokładnie czterech różnych Q")
            curves[name] = points
        for name, test in curves.items():
            if name == ref:
                continue
            base = curves[ref]
            check(base.quality.tolist() == test.quality.tolist(), f"{label}: różne Q")
            for channel in ("R", "G", "B", "Y"):
                rate, psnr = compare(base, test, f"psnr_{channel}_db")
                rows.append(dict(sequence=sequence, cf=cf, reference=ref, encoder=name,
                                 channel=channel, bd_rate_pct=rate, bd_psnr_db=psnr))
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary", type=Path)
    path = parser.parse_args().summary
    data = pd.read_csv(path, sep=";", encoding="utf-8-sig")
    result = calculate(data)
    target = path.with_name("bd_results.csv")
    result.to_csv(target, sep=";", index=False, encoding="utf-8-sig")
    print(result.round(5).to_string(index=False))
    print("Zapisano", target)


if __name__ == "__main__":
    main()
