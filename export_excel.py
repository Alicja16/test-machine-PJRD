"""Eksport dla 8 sekwencji, 3 formatów i 4 Q. Obok skryptu umieść PJRD_RGB.xlsx."""
import argparse
import math
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

from report_rgb import load, FORMATS

TEMPLATE = Path(__file__).resolve().parent / "templates" / "PJRD_RGB.xlsx"
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
ET.register_namespace("x", NS[1:-1])


def fill_sheet(xml, values):
    """Aktualizujemy tylko komórki danych w arkuszu szablonu."""
    sheet = ET.fromstring(xml)
    cells = {c.get("r"): c for c in sheet.iter(NS + "c")}
    for address, value in values.items():
        cell = cells[address]
        if isinstance(value, str):
            cell.set("t", "str")
        else:
            if not math.isfinite(value):
                raise ValueError(f"Brak wartości liczbowej w {address}")
            cell.set("t", "n")
        cell.find(NS + "v").text = str(value)
    return ET.tostring(sheet, encoding="utf-8", xml_declaration=True)


def export(folder):
    data, bd, ref = load(folder)
    names = sorted(data.sequence.unique())
    if len(names) != 8:
        raise ValueError("Szablon wymaga ośmiu sekwencji.")
    if data.frames.nunique() != 1 or data.start_frame.nunique() != 1:
        raise ValueError("Sekwencje mają różne zakresy klatek.")
    start = int(data.start_frame.iloc[0])
    stop = start + int(data.frames.iloc[0]) - 1
    qs = ", ".join(map(str, sorted(data.quality.unique())))
    for index, (encoder, group) in enumerate(bd.groupby("encoder"), 1):
        summary = {
            "B2": f"PJRD    {encoder} względem {ref}",
            "B5": f"Klatki {start}–{stop} każdej sekwencji. Q = {qs}. Każda sekwencja ma tę samą wagę.",
        }
        lookup = group.set_index(["sequence", "cf"])
        for i, name in enumerate(names, 9):
            summary[f"B{i}"] = name.split("_")[0]
            for cf, rate, psnr in zip(FORMATS, "CEG", "DFH"):
                row = lookup.loc[(name, cf)]
                summary[f"{rate}{i}"] = row.bd_rate_RGB_pct / 100
                summary[f"{psnr}{i}"] = row.bd_psnr_RGB_db
        # Formuły AVERAGE pozostają w pliku. Odświeżamy też podgląd średnich.
        for col in "CDEFGH":
            summary[f"{col}17"] = math.fsum(summary[f"{col}{i}"] for i in range(9, 17)) / 8

        points = data[data.encoder.isin([ref, encoder])]
        if len(points) != 192:
            raise ValueError("Niepełna seria dla tej pary koderów.")
        measurements = {}
        for i, r in enumerate(points.itertuples(), 6):
            values = [r.sequence.split("_")[0], str(r.encoder), ":".join(str(r.cf)),
                      r.quality, r.frames, r.bpp, r.psnr_RGB_db, r.psnr_R_db,
                      r.psnr_G_db, r.psnr_B_db, r.bitrate_Mbit_s, r.encode_ms_per_frame]
            for col, value in zip("BCDEFGHIJKLM", values):
                measurements[f"{col}{i}"] = value

        changes = {"xl/worksheets/sheet1.xml": summary, "xl/worksheets/sheet2.xml": measurements}
        path = folder / f"report_rgb_{index:02}.xlsx"
        with ZipFile(TEMPLATE) as source, ZipFile(path, "w", ZIP_DEFLATED) as target:
            for part in source.namelist():
                content = source.read(part)
                if part in changes:
                    content = fill_sheet(content, changes[part])
                target.writestr(part, content)
        print(f"{encoder} względem {ref} -> {path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    export(parser.parse_args().folder)
