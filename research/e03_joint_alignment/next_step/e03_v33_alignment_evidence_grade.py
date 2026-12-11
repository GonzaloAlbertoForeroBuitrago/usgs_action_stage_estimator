#!/usr/bin/env python3
"""Source-only audit of whether frozen V33 stages lie near V31/V32 signal-region WINNERS.

Not a predictor, not a confidence calibration, and not an audit of *all*
supported stage intervals. No NOAA reference is opened or accepted.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import zipfile

import numpy as np
import pandas as pd

VERSION = 'E03-V33-ALIGNMENT-SUPPORT-DIAGNOSTIC-R1'
V33_MEMBER = 'REFERENCE_FREE/01_station_candidates.csv.gz'
ALIGN_MEMBER = 'REFERENCE_FREE/01_station_alignment_candidates.csv.gz'
KEYS = ['state', 'site_id']
METHODS = ('first_exact', 'second_exact', 'joint_exact')
BANDS = ('all_0_100', 'upper75_25_100')
DISTANCE_FT = 1.0  # predeclared proximity diagnostic, never fitted to NOAA


def sha256(path: Path) -> str:
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):
            h.update(chunk)
    return h.hexdigest()


def read_csv_zip(path: Path, member: str) -> pd.DataFrame:
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:raise ValueError(f'Corrupt source ZIP: {path}')
        with z.open(member) as f:
            with gzip.GzipFile(fileobj=f) as compressed:
                return pd.read_csv(compressed,dtype={'site_id':str},low_memory=False)


def assert_reference_free(frame: pd.DataFrame) -> None:
    forbidden=('noaa','action_stage','signed_error','error_category','strict_eligibility')
    offending=[c for c in frame.columns if any(v in c.lower() for v in forbidden)]
    if offending:raise ValueError(f'NOAA/reference labels forbidden in this audit: {offending}')


def distance_to_interval(stage, low, high) -> float:
    try:
        s,l,h=(float(x) for x in (stage,low,high))
    except (ValueError, TypeError):return math.nan
    if not (np.isfinite(s) and np.isfinite(l) and np.isfinite(h)) or h<l:
        return math.nan
    return max(l-s, 0., s-h)


def diagnostic_grade(distances, supported, stage) -> str:
    if not np.isfinite(stage):return 'Z_missing_v33_stage'
    nearby={m:(supported.get(m,False) and np.isfinite(distances.get(m,math.nan)) and distances[m]<=DISTANCE_FT)
            for m in METHODS}
    if nearby['joint_exact']:return 'A_near_exact_joint_winner'
    if nearby['first_exact'] and nearby['second_exact']:return 'B_near_both_independent_winners'
    if nearby['first_exact'] or nearby['second_exact']:return 'C_near_one_signal_winner'
    if any(supported.values()):return 'D_supported_winners_elsewhere'
    return 'E_no_supported_signal_winner'


def calculate(v33:pd.DataFrame,align:pd.DataFrame)->pd.DataFrame:
    assert_reference_free(v33);assert_reference_free(align)
    if not {'v33_consensus_stage_ft',*KEYS}<=set(v33.columns):raise ValueError('V33 source schema incomplete')
    needed=set(KEYS+['band','method','prediction_status','estimated_stage_ft','stage_lower_ft','stage_upper_ft','support_events','support_years'])
    if not needed<=set(align.columns):raise ValueError('Alignment source schema incomplete')
    if v33.duplicated(KEYS).any():raise ValueError('Duplicate V33 stations')
    if align.duplicated(KEYS+['band','method']).any():raise ValueError('Duplicate alignment results')
    a=align[align.band.isin(BANDS)&align.method.isin(METHODS)].copy()
    if len(a)!=len(v33)*len(BANDS)*len(METHODS):raise ValueError('Incomplete alignment source inventory')
    if set(map(tuple, v33[KEYS].to_numpy())) != set(map(tuple,a[KEYS].drop_duplicates().to_numpy())):
        raise ValueError('V33 and alignment station sets differ')
    rows=[]
    keyed={(r.state,r.site_id,r.band,r.method):r for r in a.itertuples(index=False)}
    for v in v33.itertuples(index=False):
        site=(v.state,v.site_id)
        stage=float(v.v33_consensus_stage_ft) if pd.notna(v.v33_consensus_stage_ft) else math.nan
        for band in BANDS:
            distances={};supported={};out={'state':site[0],'site_id':site[1],'band':band,'v33_consensus_stage_ft':stage}
            for method in METHODS:
                r=keyed[site+(band,method)]
                n=float(r.support_events) if pd.notna(r.support_events) else math.nan
                yrs=float(r.support_years) if pd.notna(r.support_years) else math.nan
                ok=(str(r.prediction_status)=='supported' and np.isfinite(n) and np.isfinite(yrs) and n>=3 and yrs>=2)
                supported[method]=bool(ok)
                d=distance_to_interval(stage,r.stage_lower_ft,r.stage_upper_ft) if ok else math.nan
                distances[method]=d
                out[f'{method}_winner_supported']=bool(ok)
                out[f'{method}_winner_distance_to_v33_ft']=d
                out[f'{method}_winner_event_support']=int(n) if ok else None
                out[f'{method}_winner_year_support']=int(yrs) if ok else None
            out['diagnostic_grade']=diagnostic_grade(distances,supported,stage)
            out['note']='Grade reflects distance to a selected winning region only; not all supported regions or predictive reliability.'
            rows.append(out)
    return pd.DataFrame(rows)


def run(v33_path,align_path,out):
    v33_path=Path(v33_path);align_path=Path(align_path);out=Path(out)
    v33=read_csv_zip(v33_path,V33_MEMBER)
    align=read_csv_zip(align_path,ALIGN_MEMBER)
    result=calculate(v33,align)
    if len(v33)!=3717 or len(result)!=7434:raise ValueError('Expected complete 3717-station inputs')
    out.mkdir(parents=True,exist_ok=True)
    result.to_csv(out/'01_reference_free_grade_by_station_band.csv.gz',index=False,compression='gzip')
    summary=result.groupby(['band','diagnostic_grade'],dropna=False).size().reset_index(name='stations')
    summary.to_csv(out/'02_reference_free_grade_summary.csv',index=False)
    manifest={'version':VERSION,'v33_zip_sha256':sha256(v33_path),'alignment_zip_sha256':sha256(align_path),
              'result_sha256':sha256(out/'01_reference_free_grade_by_station_band.csv.gz'),
              'stations':len(v33),'rows':len(result),'distance_threshold_ft':DISTANCE_FT,
              'noaa_used':False,'prediction_modified':False,'interprets_only_winning_regions':True}
    (out/'00_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
    print('SOURCE_ONLY_EVIDENCE_GRADE_OK',len(v33),'stations',len(result),'band records')
    print(summary.to_string(index=False))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--v33-zip',type=Path,default=Path('tmp_work/e03_v33_CONSERVATIVE_CONSENSUS_NATIONAL_RESULTS.zip'))
    p.add_argument('--alignment-zip',type=Path,default=Path('tmp_work/e03_JOINT_SIGNAL_ALIGNMENT_AUDIT_R1_NATIONAL_RESULTS.zip'))
    p.add_argument('--output',type=Path,default=Path('tmp_work/e03_v33_ALIGNMENT_EVIDENCE_GRADE_R1'))
    a=p.parse_args();run(a.v33_zip,a.alignment_zip,a.output)

if __name__=='__main__':main()
