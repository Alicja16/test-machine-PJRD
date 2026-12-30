"""Krzywe RD dla trzech kanałów RGB i trzech formatów JPEG."""
import sys
from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import MaxNLocator

def plot(sequence, data, folder):
    fig, axes = plt.subplots(3, 3, figsize=(12, 8.6), sharex=True, sharey="row")
    fig.subplots_adjust(left=.095, right=.97, top=.84, bottom=.105, hspace=.20, wspace=.10)
    fig.text(.06,.935,Path(sequence).stem.split('_')[0] + "   /   Krzywe RD",size=20, weight="bold",color="#132f46")
    fig.text(.06,.895,f"Klatki na punkt: {data.frames.iloc[0]}     •     Q: " +
             ", ".join(map(str,sorted(data.quality.unique()))) + "     •     Linie łączą zmierzone punkty",color="#485f71")
    for col, cf in enumerate([444,422,420]):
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

if __name__=="__main__":
    path=Path(sys.argv[1])
    for name,group in pd.read_csv(path,sep=";").groupby("sequence"):
        plot(name,group,path.parent)
