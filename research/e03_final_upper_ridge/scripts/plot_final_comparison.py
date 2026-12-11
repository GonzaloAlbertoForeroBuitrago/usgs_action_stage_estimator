#!/usr/bin/env python3
"""Visualize complete 1 ft retrospective signed-error histograms; no model fitting."""
from pathlib import Path
import argparse
import pandas as pd
import matplotlib.pyplot as plt


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    d=args.output/'EVALUATION_ONLY'
    h=pd.read_csv(d/'04_signed_error_histograms_1ft.csv')
    fig,ax=plt.subplots(figsize=(11.2,5.6))
    names=[('V27_Coverage','V27 Coverage'),('V33_Frozen_75_25','V33 frozen (chosen)'),('Upper_Ridge_R1','Upper supported-ridge challenger')]
    for key,label in names:
        t=h[h.method.eq(key)]
        center=(t.bin_lower_ft+t.bin_upper_ft)/2
        ax.step(center,t.stations,where='mid',label=label,linewidth=1.9)
    for edge in (-5,0,5):ax.axvline(edge,linewidth=1,ls='--',alpha=.6)
    ax.set_xlim(-26,15);ax.set_xlabel('Estimated stage − NOAA Action Stage (ft)')
    ax.set_ylabel('Stations per 1 ft bin');ax.set_title('E03 final retrospective national signed-error distribution')
    ax.grid(axis='y',alpha=.2);ax.legend()
    fig.tight_layout()
    fig.savefig(d/'07_final_error_histogram.png',dpi=170)
    plt.close(fig)
    print('HISTOGRAM_SAVED',d/'07_final_error_histogram.png')
if __name__=='__main__':main()
