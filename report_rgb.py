"""Raport z jednej serii. Uruchom po analyze_rgb.py --bd."""
import argparse
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.ticker import MaxNLocator
import pandas as pd

INK, BLUE, ORANGE = "#172f46", "#006790", "#c64823"
FORMATS = ["444", "422", "420"]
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


def cf_name(cf):
    return ":".join(cf)


def number(x, places):
    return f"{x:+.{places}f}".replace(".", ",").replace("-", "−")


def page(points, results, ref, test):
    first = points.iloc[0]
    fig, axes = plt.subplots(1, 3, figsize=(12, 7.6))
    fig.subplots_adjust(left=.085, right=.965, top=.75, bottom=.36, wspace=.28)
    fig.text(.055,.923, "PJRD    /    PORÓWNANIE KODERÓW", color=BLUE, weight="bold", fontsize=10)
    fig.text(.055,.85, Path(first.sequence).stem.split("_")[0], fontsize=25, color=INK, weight="bold")
    qs = ", ".join(map(str, sorted(points.quality.unique())))
    fig.text(.055,.798, f"{first.width} × {first.height} px    /    {first.fps:g} kl./s    /    "
             f"klatki {first.start_frame}–{first.start_frame+first.frames-1}    /    Q = {qs}", color=INK)
    for ax, cf in zip(axes, FORMATS):
        for name, color, marker in [(ref, BLUE, "o"), (test, ORANGE, "s")]:
            curve = points[(points.cf == cf) & (points.encoder == name)].sort_values("quality")
            ax.plot(curve.bpp, curve.psnr_RGB_db, color=color, label=name, marker=marker,
                    linewidth=2, markersize=6, markeredgecolor="white", markeredgewidth=.7)
        ax.set_title(cf_name(cf), weight="bold", color=INK, pad=9)
        ax.spines[:].set_visible(False)
        ax.grid(color="#dde6ed", linewidth=.7)
        ax.set_axisbelow(True)
        ax.xaxis.set_major_locator(MaxNLocator(5))
        ax.yaxis.set_major_locator(MaxNLocator(5))
        ax.tick_params(length=0, pad=5, colors=INK)
        ax.set_xlabel("Bity na piksel [bpp]", color=INK, labelpad=6)
    axes[0].set_ylabel("PSNR RGB [dB]", color=INK, labelpad=9)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper right",
               bbox_to_anchor=(.96,.927), frameon=False, ncol=2)
    fig.text(.055,.228, f"{test} względem {ref}", weight="bold", color=INK, fontsize=12)
    table_ax = fig.add_axes([.055,.084,.89,.118])
    table_ax.axis("off")
    cells = []
    for key, title, places in [("bd_rate_RGB_pct","BD-Rate RGB [%]",2),
                               ("bd_psnr_RGB_db","BD-PSNR RGB [dB]",3)]:
        cells.append([title]+[number(results.loc[cf,key],places) for cf in FORMATS])
    table = table_ax.table(cellText=cells, colLabels=["Miara"]+[cf_name(cf) for cf in FORMATS],
                           cellLoc="center", colWidths=[.31,.23,.23,.23], bbox=[0,0,1,1])
    table.auto_set_font_size(False)
    table.set_fontsize(11)
    for (r,c), cell in table.get_celld().items():
        cell.set_facecolor(INK if r==0 else "#edf3f7" if r==1 else "#f7f9fb")
        cell.set_edgecolor("white")
        cell.set_text_props(color="white" if r==0 else INK, weight="bold" if c==0 or r==0 else "normal")
    fig.text(.055,.036, "Linie łączą pomiary. Osie paneli mają różne zakresy.   •   "
             "Korzystny wynik to ujemny BD-Rate i dodatni BD-PSNR.", fontsize=9, color="#475f72")
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    data, bd, ref = load(folder)
    rows = []
    with PdfPages(folder / "report_rgb.pdf") as pdf:
        for test, group in bd.groupby("encoder"):
            for sequence, block in group.groupby("sequence"):
                points = data[data.sequence == sequence]
                results = block.set_index("cf")
                fig = page(points, results, ref, test)
                pdf.savefig(fig)
                fig.savefig(folder / f"{Path(sequence).stem}_{test}_RGB.png", dpi=180)
                plt.close(fig)
                row = dict(sequence=sequence, reference=ref, encoder=test)
                for cf in FORMATS:
                    for key in ("bd_rate_RGB_pct", "bd_psnr_RGB_db"):
                        row[f"{cf}_{key}"] = results.loc[cf,key]
                rows.append(row)
            if group.sequence.nunique() > 1:
                averages = pd.DataFrame([r for r in rows if r["encoder"]==test]).mean(numeric_only=True)
                rows.append(dict(sequence="MEAN",reference=ref,encoder=test,**averages.to_dict()))
    pd.DataFrame(rows).to_csv(folder / "table_rgb.csv", sep=";", encoding="utf-8-sig", index=False)
    print(f"Zapisano report_rgb.pdf, table_rgb.csv i wykresy PNG w {folder}")


if __name__ == "__main__":
    main()
