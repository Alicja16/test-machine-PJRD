"""Rysowanie krzywych RD oraz stron zestawień PJRD."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
import pandas as pd

INK, BLUE, ORANGE = "#172f46", "#006790", "#c64823"
FORMATS = ["444", "422", "420"]
def cf_name(cf):
    return ":".join(cf)


def number(x, places):
    if pd.isna(x):
        return "N/D"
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


def plot_channels(sequence, data, folder):
    fig, axes = plt.subplots(3, 3, figsize=(12, 8.6), sharex=True, sharey="row")
    fig.subplots_adjust(left=.095, right=.97, top=.84, bottom=.105, hspace=.20, wspace=.10)
    fig.text(.06,.935,Path(sequence).stem.split('_')[0] + "   /   Krzywe RD",size=20, weight="bold",color="#132f46")
    fig.text(.06,.895,f"Klatki na punkt: {data.frames.iloc[0]}     •     Q: " +
             ", ".join(map(str,sorted(data.quality.unique()))) + "     •     Linie łączą zmierzone punkty",color="#485f71")
    for col, cf in enumerate(FORMATS):
        points=data[data.cf==cf]
        if points.empty:
            raise ValueError(f"Brak CF{cf}")
        for row,channel in enumerate("RGB"):
            ax=axes[row,col]
            for i,(name,curve) in enumerate(points.groupby("encoder")):
                curve=curve.sort_values("quality")
                ax.plot(curve.bpp, curve[f"psnr_{channel}_db"],label=name,
                        marker=["o","s","^","D"][i%4], lw=2,ms=5,
                        color=["#12618f","#de592c","#008671","#7743a4"][i%4])
            ax.spines[:].set_visible(False)
            ax.grid(color="#e0e9ef")
            ax.yaxis.set_major_locator(MaxNLocator(5))
            ax.tick_params(length=0,pad=5,colors="#42566a")
            if col==0:
                ax.set_ylabel(f"PSNR {channel} [dB]",weight="bold",labelpad=10)
            if row==0:
                ax.set_title("4:"+str(cf)[1]+":"+str(cf)[2],weight="bold",fontsize=13)
    fig.legend(*axes[0,0].get_legend_handles_labels(),loc="upper right",bbox_to_anchor=(.97,.965),ncol=2,frameon=False)
    fig.supxlabel("Liczba bitów na piksel [bpp]",y=.035)
    target=folder / (Path(sequence).stem+"_RD.png")
    fig.savefig(target,dpi=160)
    plt.close(fig)
    print(target)


def summary_page(table, ref, test, channel, frames, qualities):
    """Jedna strona tabeli dla pary koderów i wybranej miary PSNR."""
    fig = plt.figure(figsize=(12, 7.6))
    label = "RGB" if channel == "RGB" else f"kanał {channel}"
    fig.text(.055,.91, f"{test} względem {ref}", fontsize=21, weight="bold", color=INK)
    fig.text(.055,.852, f"PSNR {label}    /    Klatki na punkt: {frames}    /    Q = {qualities}", color=BLUE, fontsize=12)
    columns = ["Sekwencja"]
    for cf in FORMATS:
        columns += [f"{cf_name(cf)}\nBD-Rate [%]", f"{cf_name(cf)}\nBD-PSNR [dB]"]
    cells = []
    for row in table:
        name = "Średnia" if row[0] == "MEAN" else row[0].split("_")[0]
        cells.append([name] + [number(x, 2 if i%2==0 else 3) for i,x in enumerate(row[1:])])
    height = min(.64, .066 * (len(cells)+1))
    ax = fig.add_axes([.055,.79-height,.89,height])
    ax.axis("off")
    grid = ax.table(cellText=cells, colLabels=columns, colWidths=[.235]+[.1275]*6,
                    cellLoc="center", bbox=[0,0,1,1])
    grid.auto_set_font_size(False)
    grid.set_fontsize(10)
    for (i,j), cell in grid.get_celld().items():
        avg = i > 0 and table[i-1][0] == "MEAN"
        bg = "#eef4f7" if i%2 else "#f8fafc"
        cell.set_facecolor(INK if i==0 else "#cde5ef" if avg else bg)
        cell.set_edgecolor("white")
        cell.set_text_props(color="white" if i==0 else INK, weight="bold" if avg or not i else "normal")
        if j==0:
            cell.get_text().set_ha("left")
        if i and cells[i-1][j]=="N/D":
            cell.set_facecolor("#ffe3c5")
    fig.text(.055,.083,"Korzystny wynik to ujemny BD-Rate i dodatni BD-PSNR. Każda sekwencja ma tę samą wagę.",color=INK)
    fig.text(.055,.045,"N/D oznacza brak wspólnego zakresu lub niepełną średnią. Przyczyny dla konkretnych par podaje kolumna status w CSV.",fontsize=9,color=INK)
    return fig
