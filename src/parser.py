"""Odczyt logów PJRD oraz obliczanie PSNR RGB z poszczególnych klatek."""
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
    check(PureWindowsPath(settings["InputFile"].strip()).name == job["sequence"],
          "Inny plik wejściowy w logu i w job.json")
    frames = int(metrics["TotalFrames"])
    check(frames > 0 and frames == job["frames_requested"] == int(settings["FramesToProcess"]),
          "Niezgodna liczba klatek")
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
    check(abs(rate / 1024 - float(metrics["Bitrate"].split()[0])) <= 0.001,
          "Bitrate z logu nie zgadza się z liczbą bajtów")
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
    for key in ("OptQuantCoeffs", "ProcessZeroCoeffs", "OptEntropyTables",
                "NumOptPassesBlock", "NumOptPassesPic", "LambdaEstMode", "DistCalkMode"):
        row[key] = settings.get(key, "").strip()
    return row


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
        check(abs(avg - row[f"psnr_{channel}_db"]) < 0.000052,
              f"Sprawdź sposób agregacji PSNR-{channel} w SUMMARY")

    # 10^(-PSNR/10) = MSE / MAX^2. Wspólny MAX skraca się we wzorze.
    errors = [10 ** (-db / 10) for samples in values.values() for db in samples]
    return -10 * math.log10(math.fsum(errors) / (3 * count))


def parse_series(folder: Path, expected: int | None = None) -> list[dict]:
    """Wczytaj jeden katalog serii. Manifest pozwala wykryć brakujące zadania."""
    folder = Path(folder).resolve()
    manifest = folder / "manifest.json"
    commands = None
    if manifest.is_file():
        plan = json.loads(manifest.read_text(encoding="utf-8-sig"))
        commands = {tuple(cmd) for cmd in plan["commands"]}
        check(len(commands) == len(plan["commands"]), "Powtórzona komenda w manifeście")
        if expected is not None:
            check(expected == len(commands), "Liczba zadań w manifeście różni się od --expected")
        expected = len(commands)

    folders = sorted({p.parent for pattern in ("job.json", "log.txt")
                      for p in folder.rglob(pattern)})
    check(bool(folders), f"Brak wyników w {folder}")
    if expected is not None:
        check(len(folders) == expected, f"Znaleziono {len(folders)} zadań, oczekiwano {expected}")

    rows = []
    seen = set()
    for path in folders:
        try:
            if commands is not None:
                job = json.loads((path / "job.json").read_text(encoding="utf-8-sig"))
                command = tuple(job["command"])
                check(command in commands, "Nieznane lub powtórzone zadanie")
                commands.remove(command)
                check(job.get("verified") is True, "Nieukończona weryfikacja. Wznów serię.")
                check(job["sha256"] == plan["encoders"][job["encoder"]], "Niezgodna wersja EXE")
            row = parse_job(path)
            row["psnr_RGB_db"] = rgb_psnr(path, row)
            key = tuple(row[k] for k in ("sequence", "encoder", "cf", "quality"))
            check(key not in seen, f"Powtórzony punkt {key}")
            seen.add(key)
            rows.append(row)
        except (ValueError, KeyError, TypeError, IndexError, OSError) as exc:
            raise ValueError(f"{path}: {exc}") from exc
    return rows
