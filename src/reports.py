"""Raporty z gotowych CSV. Uruchom przez python -m src.reports KATALOG --channels."""
import argparse
import math
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

import pandas as pd
from src.plots import FORMATS, page, plot_channels, summary_page, plt
from matplotlib.backends.backend_pdf import PdfPages

KEYS = ["sequence", "cf", "encoder", "reference"]


def load(folder):
    data, bd = [pd.read_csv(folder / name, sep=";", dtype={"cf": str})
                for name in ("summary_rgb.csv", "bd_rgb.csv")]
    if data.empty or data.reference.nunique() != 1 or bd.empty:
        raise ValueError("Potrzebna jedna seria z jedną referencją i wynikami BD.")
    ref = data.reference.iloc[0]
    encoders = set(data.encoder)
    if ref not in encoders or data.groupby("encoder").sha256.nunique().ne(1).any():
        raise ValueError("Sprawdź referencję i wersje EXE.")
    if data.quality.nunique() != 4 or data.duplicated(KEYS + ["quality"]).any():
        raise ValueError("Potrzebne cztery różne Q dla każdego wariantu.")
    expected = {(seq, cf, enc, ref) for seq in data.sequence.unique()
                for cf in FORMATS for enc in encoders}
    counts = data.groupby(KEYS).size()
    if set(counts.index) != expected or not counts.eq(4).all():
        raise ValueError("Brakuje punktów RD lub formatów chromy.")
    if bd.duplicated(KEYS).any() or set(bd.set_index(KEYS).index) != {k for k in expected if k[2] != ref}:
        raise ValueError("Niezgodne pary koderów w plikach CSV.")
    for field in ("start_frame", "frames", "width", "height", "fps"):
        if not data.groupby("sequence")[field].nunique().eq(1).all():
            raise ValueError(f"Niespójne dane: {field}")
    return data, bd, ref


TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "PJRD_RGB.xlsx"
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
ET.register_namespace("x", NS[1:-1])


def fill_sheet(xml, values):
    """Aktualizujemy tylko komórki danych w arkuszu szablonu."""
    sheet = ET.fromstring(xml)
    cells = {c.get("r"): c for c in sheet.iter(NS + "c")}
    for address, value in values.items():
        cell = cells[address]
        formula = cell.find(NS + "f")
        if formula is not None and address.endswith("17"):
            col = address[0]
            formula.text = f'IF(COUNT({col}9:{col}16)=8,AVERAGE({col}9:{col}16),"N/D")'
        if pd.isna(value):
            value = "N/D"
        if isinstance(value, str):
            cell.set("t", "str")
        else:
            if not math.isfinite(value):
                raise ValueError(f"Brak wartości liczbowej w {address}")
            cell.set("t", "n")
        cell.find(NS + "v").text = str(value)
    return ET.tostring(sheet, encoding="utf-8", xml_declaration=True)


def export_excel(folder, data, bd, ref):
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



def table_rows(group, channel):
    keys = ("bd_rate_RGB_pct","bd_psnr_RGB_db") if channel=="RGB" else ("bd_rate_pct","bd_psnr_db")
    rows = []
    for sequence, block in group.groupby("sequence"):
        values = block.set_index("cf")
        rows.append([sequence] + [values.loc[cf,key] for cf in FORMATS for key in keys])
    if len(rows)>1:
        # Brak choćby jednej delty unieważnia wyłącznie średnią tej kolumny.
        means = pd.DataFrame([row[1:] for row in rows]).mean(skipna=False)
        rows.append(["MEAN", *means])
    return rows


def generate_reports(folder, channels=False, excel=True):
    folder = Path(folder).resolve()
    print(f"Katalog raportów: {folder}")
    data, bd, ref = load(folder)
    if data.frames.nunique()!=1:
        raise ValueError("Różne liczby klatek na punkt")
    frames = data.frames.iloc[0]
    qs = ", ".join(map(str, sorted(data.quality.unique())))
    sets = {"RGB": bd}
    if channels:
        components = pd.read_csv(folder/"bd_results.csv", sep=";", dtype={"cf":str})
        for ch in ("R","G","B","Y"):
            sub = components[components.channel==ch]
            if sub.duplicated(KEYS).any() or set(sub.set_index(KEYS).index)!=set(bd.set_index(KEYS).index):
                raise ValueError(f"Niekompletne wyniki {ch}. Uruchom src.analysis z --channels.")
            sets[ch] = sub
    for channel, values in sets.items():
        labels = ["sequence","reference","encoder"]
        for cf in FORMATS:
            labels.extend([f"{cf}_bd_rate_{channel}_pct", f"{cf}_bd_psnr_{channel}_db"])
        output = []
        filename = "report_rgb.pdf" if channel=="RGB" else f"report_{channel}.pdf"
        with PdfPages(folder/filename) as pdf:
            for test, group in values.groupby("encoder"):
                rows = table_rows(group, channel)
                output.extend([[r[0],ref,test,*r[1:]] for r in rows])
                for i in range(0,len(rows),10):
                    fig = summary_page(rows[i:i+10],ref,test,channel,frames,qs)
                    pdf.savefig(fig)
                    plt.close(fig)
                if channel=="RGB":
                    for sequence, block in group.groupby("sequence"):
                        points = data[data.sequence == sequence]
                        fig = page(points, block.set_index("cf"),ref,test)
                        pdf.savefig(fig)
                        fig.savefig(folder/f"{Path(sequence).stem}_{test}_RGB.png",dpi=160)
                        plt.close(fig)
        suffix = "rgb" if channel=="RGB" else channel
        pd.DataFrame(output,columns=labels).to_csv(folder/f"table_{suffix}.csv",sep=";",index=False,
                                                    encoding="utf-8-sig",na_rep="N/D")
        print(filename)
    if channels:
        for name, points in data.groupby("sequence"):
            plot_channels(name, points, folder)
    if excel:
        if data.sequence.nunique()==8:
            export_excel(folder,data,bd,ref)
        else:
            print("Pominięto Excel. Szablon wymaga 8 sekwencji.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--channels", action="store_true", help="Dodatkowe tabele R, G, B, Y i wykresy R, G, B")
    parser.add_argument("--no-excel", action="store_true", help="Pomiń szablon XLSX")
    args = parser.parse_args()
    generate_reports(args.folder, args.channels, not args.no_excel)


if __name__=="__main__":
    try:
        main()
    except (ValueError, KeyError, OSError) as exc:
        raise SystemExit(f"Błąd: {exc}")
