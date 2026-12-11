#!/usr/bin/env python3
"""E03: reference-free joint stage-rise-rate and positive-rate-change recurrence.

One-factor experiment: ORIGINAL full 1-ft windows vs original windows fully
contained in 25%-100% of each independent selected rising-limb stage rise.

Original V32/legacy V7 window scores are read unchanged; NOAA is never opened in
'predict' or 'aggregate'. Reference evaluation is a separate command.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import sys
import traceback
import zipfile

import numpy as np
import pandas as pd

VERSION = 'E03-JOINT-ORIGINAL-1FT-BAND-R1-frozen-v32-adaptivep75'
KEYS = ['state', 'site_id']
VARIANT = 'adaptive_p75_floor2'
BANDS = [('all_0_100',0.0,1.0),('upper75_25_100',.25,1.0)]
MODES = ['overlapping_windows','same_window']
GRID_FT = .5
MAX_HEIGHT_GRID = 4000
MIN_JOINT_EVENTS = 3
MIN_JOINT_YEARS = 2
THRESHOLD_QUANTILE = .50
V32_CANDIDATES = 'REFERENCE_FREE/02_station_candidates.csv.gz'
V32_MEMBERSHIP = 'REFERENCE_FREE/03_selected_event_membership.csv.gz'
CANONICAL_MEMBER = 'EVALUATION_ONLY/01_station_eligibility_and_errors.csv.gz'
QC_MEMBER = 'RISING_LIMB_ORIGINAL_WINDOW_NATIONAL_QC/REFERENCE_FREE/20_original_1ft_window_band_QC.csv.gz'
DEFAULT_CACHE = Path.home()/'Documents/usgs_mrms_research/outputs/action_stage_estimator/E03/v32_adaptive_signed_r2_national/stations'
CONTROLS = [('ALABAMA','02361000'),('GEORGIA','02337170'),('SOUTH_CAROLINA','02148000'),('TEXAS','08095200')]
REQUIRED_WINDOWS = set(KEYS+['event_id','stage_lower_ft','stage_upper_ft','stage_center_ft','mean_first_ft_hr','cumulative_positive_second_ft_hr'])
EVENT_FIELDS = KEYS+['event_id','water_year','event_start_ft','event_peak_ft']
PRED_COLUMNS = KEYS+['band','mode','estimated_stage_ft','prediction_status','support_events','support_years',
 'window_exposed_events','physically_exposed_events','wilson_lower95','median_joint_intensity','threshold_first_ft_hr',
 'threshold_positive_change_ft_hr','events_selected_processed','events_with_full_windows','stage_grid_positions',
 'supported_stage_positions','original_full_windows','retained_windows','valid_signal_windows','same_window_joint_events',
 'median_event_relative_position','max_support_single_year_fraction']
REGION_COLUMNS = KEYS+['band','mode','stage_ft','window_exposed_events','physically_exposed_events','support_events',
 'support_years','same_window_joint_events','wilson_lower95','median_joint_intensity','median_event_relative_position',
 'max_support_single_year_fraction','supported_3events_2years','rank']
VOTES_COLUMNS = KEYS+['band','mode','stage_ft','event_id','water_year','event_rise_ft','relative_stage_fraction',
 'max_first_ft_hr','max_positive_change_ft_hr','same_window_joint','first_threshold_ft_hr','second_threshold_ft_hr']


def sha256(path:Path)->str:
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1<<20),b''):
            h.update(chunk)
    return h.hexdigest()


def read_zip_csv(path:Path, member:str)->pd.DataFrame:
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:raise ValueError(f'Bad ZIP member: {path}')
        with z.open(member) as raw:
            if member.endswith('.gz'):
                with gzip.GzipFile(fileobj=raw) as f:
                    return pd.read_csv(f,dtype={'site_id':str,'event_id':str},low_memory=False)
            return pd.read_csv(raw,dtype={'site_id':str,'event_id':str},low_memory=False)


def write_csv(df:pd.DataFrame,path:Path):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name('.'+path.name+'.incomplete')
    try:
        if path.name.endswith('.gz'):
            with tmp.open('wb') as raw:
                with gzip.GzipFile(fileobj=raw,mode='wb',filename='',mtime=0) as gz:
                    with io.TextIOWrapper(gz,encoding='utf8',newline='') as f:
                        df.to_csv(f,index=False)
        else:df.to_csv(tmp,index=False)
        os.replace(tmp,path)
    finally:tmp.unlink(missing_ok=True)


def write_json(value:dict,path:Path):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name('.'+path.name+'.incomplete')
    tmp.write_text(json.dumps(value,indent=2,sort_keys=True,allow_nan=False,default=str)+'\n')
    os.replace(tmp,path)


def validate_noaa_free(df:pd.DataFrame,origin:str):
    flagged=[c for c in df.columns if any(s in c.lower() for s in ('noaa','action_stage','signed_error','reference_ft','error_category'))]
    if flagged:raise ValueError(f'{origin}: target-label contamination: {flagged}')


def source_inputs(v32_zip:Path,qc_zip:Path|None):
    candidates=read_zip_csv(v32_zip,V32_CANDIDATES)
    membership=read_zip_csv(v32_zip,V32_MEMBERSHIP)
    validate_noaa_free(candidates,'V32 candidates')
    validate_noaa_free(membership,'V32 event membership')
    if not set(KEYS+['variant','prediction_status']).issubset(candidates):raise ValueError('V32 candidate schema changed')
    if not set(EVENT_FIELDS+['variant','status']).issubset(membership):raise ValueError('V32 event schema changed')
    candidates=candidates.loc[candidates.variant.eq(VARIANT)].copy()
    if candidates.duplicated(KEYS).any() or candidates[KEYS].isna().any().any():raise ValueError('V32 station keys duplicated/null')
    if len(candidates)!=3717:raise ValueError(f'Expected frozen 3717 V32 stations, found {len(candidates)}')
    membership=membership.loc[membership.variant.eq(VARIANT)&membership.status.eq('processed'),EVENT_FIELDS].copy()
    if membership.duplicated(KEYS+['event_id']).any():raise ValueError('V32 duplicate event IDs')
    qc=None
    if qc_zip:
        qc=read_zip_csv(qc_zip,QC_MEMBER)
        validate_noaa_free(qc,'original window QC')
        req=set(KEYS+['band_id','original_windows','fully_contained_windows','events_with_full_windows','water_years_with_full_windows'])
        if not req.issubset(qc):raise ValueError(f'Window QC missing: {req-set(qc)}')
        qc=qc.loc[qc.band_id.isin([b[0] for b in BANDS])]
        if qc.duplicated(KEYS+['band_id']).any():raise ValueError('Duplicated QC band keys')
    return candidates, membership,qc


def wilson_lower(k:int,n:int,z:float=1.96)->float:
    if n<1 or k<0 or k>n:raise ValueError(f'Invalid Wilson inputs k={k},n={n}')
    p=k/n;den=1+z*z/n
    return float((p+z*z/(2*n)-z*math.sqrt(p*(1-p)/n+z*z/(4*n*n)))/den)


def prepare_windows(windows:pd.DataFrame,events:pd.DataFrame,state:str,site:str):
    if not REQUIRED_WINDOWS.issubset(windows):
        raise ValueError(f'{state}/{site}: missing V32 original 1-ft fields {REQUIRED_WINDOWS-set(windows)}')
    validate_noaa_free(windows,'original window cache')
    if windows[KEYS].isna().any().any() or (~windows.state.eq(state)).any() or (~windows.site_id.eq(site)).any():
        raise ValueError(f'{state}/{site}: original window station identity mismatch')
    if events.duplicated(['event_id']).any():raise ValueError(f'{state}/{site}: duplicate processed event IDs')
    w=windows.merge(events,on=KEYS+['event_id'],how='inner',validate='many_to_one',suffixes=('','_source'))
    # Cached V32 metadata must exactly match the frozen NOAA-free event inventory.
    # Do not let an accidental join or stale profile silently change band geometry.
    for field in ('event_start_ft','event_peak_ft','water_year'):
        source_field=field+'_source'
        if source_field in w:
            a=pd.to_numeric(w[field],errors='coerce')
            b=pd.to_numeric(w[source_field],errors='coerce')
            if not np.isfinite(a).all() or not np.isfinite(b).all() or not np.allclose(a,b,rtol=0,atol=1e-8):
                raise ValueError(f'{state}/{site}: cache event metadata mismatch for {field}')
    # Original cached windows have a full 1 ft stage traversal, but can be from a
    # different event variant; joining to selected P75 membership is mandatory.
    if w.empty:return w
    columns=['stage_lower_ft','stage_upper_ft','stage_center_ft','mean_first_ft_hr',
             'cumulative_positive_second_ft_hr','event_start_ft','event_peak_ft']
    for c in columns:w[c]=pd.to_numeric(w[c],errors='coerce')
    if (~np.isfinite(w[['stage_lower_ft','stage_upper_ft','stage_center_ft','event_start_ft','event_peak_ft']].to_numpy(float))).any():
        raise ValueError(f'{state}/{site}: invalid original window geometry')
    if not np.allclose((w.stage_upper_ft-w.stage_lower_ft).to_numpy(float),1.,rtol=0,atol=1e-7):
        raise ValueError(f'{state}/{site}: original window width != 1 ft')
    if not np.allclose(w.stage_center_ft.to_numpy(float),(w.stage_lower_ft+w.stage_upper_ft).to_numpy(float)/2,atol=1e-7,rtol=0):
        raise ValueError(f'{state}/{site}: original window centers inconsistent')
    if (w.event_peak_ft<=w.event_start_ft).any():raise ValueError(f'{state}/{site}: invalid event rising limb')
    if w.duplicated(['event_id','stage_lower_ft','stage_upper_ft','start_utc','end_utc']).any() if {'start_utc','end_utc'}.issubset(w) else False:
        raise ValueError(f'{state}/{site}: duplicated exact windows')
    return w


def allowed_by_band(w:pd.DataFrame,lo:float,hi:float)->pd.DataFrame:
    if w.empty:return w.copy()
    start=w.event_start_ft.to_numpy(float)
    rise=w.event_peak_ft.to_numpy(float)-start
    low=(w.stage_lower_ft.to_numpy(float)-start)/rise
    high=(w.stage_upper_ft.to_numpy(float)-start)/rise
    allow=(low>=lo-1e-10)&(high<=hi+1e-10)
    return w.loc[allow].copy()


def station_thresholds(baseline:pd.DataFrame):
    """Fixed, event-balanced signal scale from ORIGINAL 0-100% windows.

    Thresholds use Q50 of per-event maxima, NOT pooled overlapping windows.
    Both bands share identical thresholds, so band is the only changed factor.
    """
    if baseline.empty:return math.nan,math.nan,0
    b=baseline.loc[np.isfinite(baseline.mean_first_ft_hr)&np.isfinite(baseline.cumulative_positive_second_ft_hr)].copy()
    if b.empty:return math.nan,math.nan,0
    maxes=b.groupby('event_id',sort=True).agg(f=('mean_first_ft_hr','max'),a=('cumulative_positive_second_ft_hr','max'))
    if maxes.empty:return math.nan,math.nan,0
    f=float(maxes.f.quantile(THRESHOLD_QUANTILE));a=float(maxes.a.quantile(THRESHOLD_QUANTILE))
    if not (f>0 and a>0):return math.nan,math.nan,len(maxes)
    return f,a,len(maxes)


def event_grid_votes(band_w:pd.DataFrame, all_events:pd.DataFrame, f_threshold:float,a_threshold:float):
    """Per-event stage intersection of high first and high second windows.

    Two original windows may be distinct but physically overlap at h. A stricter
    same-window flag is retained separately. Each event contributes at most one
    vote per h for each mode; actual overlap is not double-counted.
    """
    if band_w.empty or not np.isfinite(f_threshold) or not np.isfinite(a_threshold):
        return pd.DataFrame(),np.empty(0),pd.DataFrame()
    lowest=float(band_w.stage_lower_ft.min()); highest=float(band_w.stage_upper_ft.max())
    grid=np.arange(math.ceil((lowest-1e-10)/GRID_FT)*GRID_FT,
                   math.floor((highest+1e-10)/GRID_FT)*GRID_FT+GRID_FT/4,GRID_FT)
    if len(grid)>MAX_HEIGHT_GRID:raise ValueError(f'Implausibly long stage grid {len(grid)}; inspect station datum')
    all_events=all_events.copy()
    eventmeta=all_events.set_index('event_id')
    if not eventmeta.index.is_unique:raise ValueError('Duplicate event identity')
    event_vote=[]; opportunity=[]
    for eid,g in band_w.groupby('event_id',sort=False):
        lows=g.stage_lower_ft.to_numpy(float);highs=g.stage_upper_ft.to_numpy(float)
        scores1=g.mean_first_ft_hr.to_numpy(float);scores2=g.cumulative_positive_second_ft_hr.to_numpy(float)
        m=(lows[:,None]<=grid[None,:]+1e-10)&(highs[:,None]>=grid[None,:]-1e-10)
        eligible=(np.isfinite(scores1)&np.isfinite(scores2))[:,None]
        cover=m&eligible
        f=cover & (scores1[:,None]>=f_threshold-1e-12)
        a=cover & (scores2[:,None]>=a_threshold-1e-12)
        f_any=f.any(axis=0);a_any=a.any(axis=0)
        both=f_any&a_any
        same=(f&a).any(axis=0)
        covered=cover.any(axis=0)
        info=eventmeta.loc[eid]
        yr=int(info.water_year);start=float(info.event_start_ft);peak=float(info.event_peak_ft)
        physic=(grid>=start-1e-10)&(grid<=peak+1e-10)
        for j in np.flatnonzero(covered):
            opportunity.append((j,eid,yr,bool(physic[j])))
        if not both.any():continue
        for j in np.flatnonzero(both):
            match=cover[:,j]
            ff=float(np.max(scores1[match]));aa=float(np.max(scores2[match]))
            # intensity normalized to fixed original event-balanced thresholds
            intensity=float(min(ff/f_threshold,aa/a_threshold))
            event_vote.append((j,eid,yr,bool(same[j]),float(grid[j]),ff,aa,intensity,(float(grid[j])-start)/(peak-start),peak-start))
    cols=['index','event_id','water_year','same_window','stage_ft','max_first_ft_hr','max_positive_change_ft_hr',
          'intensity','relative_position','event_rise_ft']
    return pd.DataFrame(event_vote,columns=cols),grid,pd.DataFrame(opportunity,columns=['index','event_id','water_year','physical'])


def summarize_regions(votes:pd.DataFrame,grid:np.ndarray,opportunity:pd.DataFrame,all_events:pd.DataFrame,state:str,site:str,band:str,mode:str):
    if votes.empty:return pd.DataFrame(columns=REGION_COLUMNS)
    exposure=opportunity.groupby('index').agg(window_exposed_events=('event_id','nunique'))
    # The physical-exposure denominator is ALL selected, processed floods whose
    # start-to-peak stage interval reaches h, including floods with no window
    # covering h. Window opportunity is separately reported as the denominator
    # for Wilson confidence, avoiding impossible comparisons of window evidence.
    eventmeta=all_events[['event_id','event_start_ft','event_peak_ft']].drop_duplicates('event_id')
    start=pd.to_numeric(eventmeta.event_start_ft,errors='raise').to_numpy(float)
    peak=pd.to_numeric(eventmeta.event_peak_ft,errors='raise').to_numpy(float)
    physically_exposed=((start[:,None]<=grid[None,:]+1e-10)&(peak[:,None]>=grid[None,:]-1e-10)).sum(axis=0)
    rows=[]
    s=votes if mode=='overlapping_windows' else votes.loc[votes.same_window]
    for idx,g in s.groupby('index',sort=False):
        n=int(exposure.loc[idx,'window_exposed_events'])
        k=int(g.event_id.nunique()); years=int(g.water_year.nunique())
        if k>n:raise ValueError('Independent support exceeds window exposure')
        rows.append(dict(state=state,site_id=site,band=band,mode=mode,
            stage_ft=float(grid[idx]),window_exposed_events=n,
            physically_exposed_events=int(physically_exposed[idx]),
            support_events=k,support_years=years,
            same_window_joint_events=int(g.same_window.sum()),
            wilson_lower95=wilson_lower(k,n),median_joint_intensity=float(g.intensity.median()),
            median_event_relative_position=float(g.relative_position.median()),
            max_support_single_year_fraction=float(g.water_year.value_counts().max()/k),
            supported_3events_2years=bool(k>=MIN_JOINT_EVENTS and years>=MIN_JOINT_YEARS)))
    r=pd.DataFrame(rows,columns=[x for x in REGION_COLUMNS if x!='rank'])
    r=r.sort_values(['supported_3events_2years','support_events','wilson_lower95','median_joint_intensity','stage_ft'],
                    ascending=[False,False,False,False,False],kind='stable').reset_index(drop=True)
    r['rank']=np.arange(1,len(r)+1)
    return r.reindex(columns=REGION_COLUMNS)


def process_station(windows:pd.DataFrame,events:pd.DataFrame,state:str,site:str,qc_rows:pd.DataFrame|None=None):
    """All input data here must be NOAA-free; error assessment is separate."""
    event_count=len(events)
    if not event_count:
        return empty_station(state,site,'no_selected_events',0),pd.DataFrame(columns=REGION_COLUMNS),pd.DataFrame(columns=VOTES_COLUMNS)
    w=prepare_windows(windows,events,state,site)
    if w.empty:
        return empty_station(state,site,'no_original_windows',event_count),pd.DataFrame(columns=REGION_COLUMNS),pd.DataFrame(columns=VOTES_COLUMNS)
    all_w=allowed_by_band(w,0,1)
    ff,aa,threshold_event_count=station_thresholds(all_w)
    predictions=[];regions=[];votes_all=[]
    for band,lo,hi in BANDS:
        bw=all_w if band=='all_0_100' else allowed_by_band(w,lo,hi)
        if qc_rows is not None:
            match=qc_rows.loc[qc_rows.band_id.eq(band)]
            if len(match)!=1:raise ValueError(f'QC audit missing {state}/{site}/{band}')
            q=match.iloc[0]
            if int(q.fully_contained_windows)!=len(bw):
                raise ValueError(f'QC full-window mismatch {state}/{site}/{band}: {len(bw)} vs {int(q.fully_contained_windows)}')
            if int(q.events_with_full_windows)!=bw.event_id.nunique() or int(q.water_years_with_full_windows)!=bw.water_year.nunique():
                raise ValueError(f'QC independent-event or year mismatch {state}/{site}/{band}')
        valid= bw.loc[np.isfinite(bw.mean_first_ft_hr)&np.isfinite(bw.cumulative_positive_second_ft_hr)]
        if bw.empty:status='no_windows_in_band'
        elif not np.isfinite(ff) or not np.isfinite(aa):status='no_positive_joint_signal_threshold'
        elif len(valid)==0:status='no_finite_signals'
        else:status='insufficient_joint_recurrence'
        v,grid,exposure=event_grid_votes(valid,events,ff,aa)
        for mode in MODES:
            region=summarize_regions(v,grid,exposure,events,state,site,band,mode)
            if not region.empty:regions.append(region)
            supported=region.loc[region.supported_3events_2years] if not region.empty else region
            winner=supported.iloc[0] if not supported.empty else None
            if winner is not None:status_this='supported'
            else:status_this=status
            row={col:np.nan for col in PRED_COLUMNS}
            row.update(state=state,site_id=site,band=band,mode=mode,prediction_status=status_this,
                events_selected_processed=int(event_count),events_with_full_windows=int(bw.event_id.nunique()),
                original_full_windows=int(len(all_w)),retained_windows=int(len(bw)),
                valid_signal_windows=int(len(valid)),stage_grid_positions=int(len(grid)),
                supported_stage_positions=int(len(supported)),
                threshold_first_ft_hr=ff,threshold_positive_change_ft_hr=aa)
            if winner is not None:
                row.update({field:winner[field] for field in [
                    'support_events','support_years','window_exposed_events','physically_exposed_events',
                    'wilson_lower95','median_joint_intensity','median_event_relative_position',
                    'max_support_single_year_fraction']})
                row['estimated_stage_ft']=float(winner.stage_ft)
                row['same_window_joint_events']=int(winner.same_window_joint_events)
                winners=v.loc[np.isclose(v.stage_ft,float(winner.stage_ft))]
                if mode=='same_window':winners=winners.loc[winners.same_window]
                for rr in winners.itertuples(index=False):
                    votes_all.append(dict(state=state,site_id=site,band=band,mode=mode,
                         stage_ft=float(rr.stage_ft),event_id=str(rr.event_id),water_year=int(rr.water_year),
                         event_rise_ft=float(rr.event_rise_ft),relative_stage_fraction=float(rr.relative_position),
                         max_first_ft_hr=float(rr.max_first_ft_hr),max_positive_change_ft_hr=float(rr.max_positive_change_ft_hr),
                         same_window_joint=bool(rr.same_window),first_threshold_ft_hr=ff,second_threshold_ft_hr=aa))
            predictions.append(row)
    return pd.DataFrame(predictions,columns=PRED_COLUMNS),\
           pd.concat(regions,ignore_index=True).reindex(columns=REGION_COLUMNS) if regions else pd.DataFrame(columns=REGION_COLUMNS),\
           pd.DataFrame(votes_all,columns=VOTES_COLUMNS)


def empty_station(state,site,status,event_count):
    rows=[]
    for band,_,_ in BANDS:
        for mode in MODES:
            r={col:np.nan for col in PRED_COLUMNS}
            r.update(state=state,site_id=site,band=band,mode=mode,prediction_status=status,
                     events_selected_processed=event_count,events_with_full_windows=0,
                     original_full_windows=0,retained_windows=0,valid_signal_windows=0,
                     stage_grid_positions=0,supported_stage_positions=0)
            rows.append(r)
    return pd.DataFrame(rows,columns=PRED_COLUMNS)


def run_prediction(args):
    bundle=Path(args.v32_zip);cache=Path(args.cache_root);out=Path(args.output)
    if not bundle.is_file():raise FileNotFoundError(bundle)
    candidates,membership,qc=source_inputs(bundle,Path(args.qc_zip) if args.qc_zip else None)
    frozen_sha=sha256(bundle)
    implementation_sha=sha256(Path(__file__))
    sites=list(candidates[KEYS].itertuples(index=False,name=None))
    sites=sorted((str(s),str(i)) for s,i in sites)
    if args.controls:sites=[(s,i) for s,i in CONTROLS if (s,i) in set(sites)]
    elif args.limit:sites=sites[:args.limit]
    event_by_station={key:g for key,g in membership.groupby(KEYS,sort=False)}
    qc_by_station={key:g for key,g in qc.groupby(KEYS,sort=False)} if qc is not None else {}
    for j,(state,site) in enumerate(sites,1):
        d=out/'stations'/state/site
        mpath=d/'00_station_manifest.json'
        if args.resume and mpath.is_file():
            manifest=json.loads(mpath.read_text())
            if manifest.get('version')==VERSION and manifest.get('v32_sha256')==frozen_sha and manifest.get('source_sha256')==implementation_sha and (d/'01_predictions.csv').is_file():
                continue
        events=event_by_station.get((state,site),pd.DataFrame(columns=EVENT_FIELDS))
        if events.empty:
            p=empty_station(state,site,'no_selected_events',0)
            regs=pd.DataFrame(columns=REGION_COLUMNS);votes=pd.DataFrame(columns=VOTES_COLUMNS)
            error=None
        else:
            path=cache/state/site/'08_original_complete_1ft_windows.csv.gz'
            if not path.is_file():
                p=empty_station(state,site,'original_window_cache_missing',len(events))
                regs=pd.DataFrame(columns=REGION_COLUMNS);votes=pd.DataFrame(columns=VOTES_COLUMNS)
                error='Expected original window cache absent: '+str(path)
            else:
                try:
                    w=pd.read_csv(path,dtype={'site_id':str,'event_id':str},low_memory=False)
                    p,regs,votes=process_station(w,events,state,site,qc_by_station.get((state,site)) if qc is not None else None)
                    error=None
                except Exception as exc:
                    p=empty_station(state,site,'processing_error',len(events))
                    regs=pd.DataFrame(columns=REGION_COLUMNS);votes=pd.DataFrame(columns=VOTES_COLUMNS)
                    error=f'{type(exc).__name__}: {exc}'
                    (d/'00_error_traceback.txt').parent.mkdir(parents=True,exist_ok=True)
                    (d/'00_error_traceback.txt').write_text(traceback.format_exc())
                    if args.fail_fast:raise
        write_csv(p,d/'01_predictions.csv')
        write_csv(regs,d/'02_stage_regions.csv.gz')
        write_csv(votes,d/'03_winning_event_votes.csv.gz')
        write_json(dict(version=VERSION,v32_sha256=frozen_sha,source_sha256=implementation_sha,
                        state=state,site_id=site,events_selected_processed=len(events),error=error,
                        prediction_statuses=p.prediction_status.value_counts(dropna=False).to_dict()),mpath)
        if j%100==0 or error:print(f'JOINT_WINDOW {j}/{len(sites)} {state}/{site} '+('ERROR '+error if error else ''),flush=True)
    print('JOINT_WINDOW_PREDICT_DONE',len(sites),'sites scheduled',flush=True)


def aggregate(args):
    out=Path(args.output);bundle=Path(args.v32_zip)
    candidates,_,_=source_inputs(bundle,None)
    sites=sorted((str(s),str(i)) for s,i in candidates[KEYS].itertuples(index=False,name=None))
    if args.controls:sites=[(s,i) for s,i in CONTROLS if (s,i) in set(sites)]
    elif args.limit:sites=sites[:args.limit]
    v32_sha=sha256(bundle);script_sha=sha256(Path(__file__))
    allp=[];top=[];votes=[];statuses=[];miss=[]
    for state,site in sites:
        d=out/'stations'/state/site
        mpath=d/'00_station_manifest.json'
        if not mpath.is_file():
            miss.append((state,site));continue
        m=json.loads(mpath.read_text())
        if m.get('v32_sha256')!=v32_sha or m.get('source_sha256')!=script_sha or m.get('version')!=VERSION:
            raise ValueError(f'Stale cached station output {state}/{site} (version/source digest differs)')
        p=pd.read_csv(d/'01_predictions.csv',dtype={'site_id':str})
        if len(p)!=4 or p.duplicated(['band','mode']).any():raise ValueError(f'Unexpected station prediction count {state}/{site}')
        allp.append(p)
        region=pd.read_csv(d/'02_stage_regions.csv.gz',dtype={'site_id':str})
        if not region.empty:
            top.append(region.loc[region['rank'].le(20)])
        vote=pd.read_csv(d/'03_winning_event_votes.csv.gz',dtype={'site_id':str,'event_id':str})
        if not vote.empty:votes.append(vote)
        statuses.append(dict(state=state,site_id=site,error=m['error'],processed_events=m['events_selected_processed']))
    if miss:raise ValueError(f'National aggregate BLOCKED: {len(miss)} station manifests missing; first={miss[:4]}')
    p=pd.concat(allp,ignore_index=True).reindex(columns=PRED_COLUMNS)
    if p.duplicated(KEYS+['band','mode']).any():raise ValueError('Duplicate station and prediction combination')
    if len(p)!=4*len(sites):raise ValueError('Aggregate row mismatch')
    outroot=out/'REFERENCE_FREE'
    write_csv(p,outroot/'01_station_predictions.csv.gz')
    write_csv(pd.concat(top,ignore_index=True).reindex(columns=REGION_COLUMNS) if top else pd.DataFrame(columns=REGION_COLUMNS),outroot/'02_stage_regions_top20.csv.gz')
    write_csv(pd.concat(votes,ignore_index=True).reindex(columns=VOTES_COLUMNS) if votes else pd.DataFrame(columns=VOTES_COLUMNS),outroot/'03_winning_event_votes.csv.gz')
    write_csv(pd.DataFrame(statuses),outroot/'04_station_processing_qc.csv.gz')
    counts=p.groupby(['band','mode','prediction_status'],dropna=False).size().rename('stations').reset_index()
    write_csv(counts,outroot/'05_prediction_coverage.csv')
    nerrors=int(pd.DataFrame(statuses).error.notna().sum())
    manifest=dict(version=VERSION,source_v32_zip_sha256=v32_sha,script_sha256=script_sha,
                  frozen_source_variant=VARIANT,station_count=len(sites),prediction_rows=len(p),
                  station_errors=nerrors,source_noaa_free=True,
                  predictions_sha256=sha256(outroot/'01_station_predictions.csv.gz'),
                  bands=BANDS,modes=MODES,grid_ft=GRID_FT,threshold_quantile=THRESHOLD_QUANTILE,
                  minimum_events=MIN_JOINT_EVENTS,minimum_years=MIN_JOINT_YEARS)
    write_json(manifest,outroot/'00_manifest.json')
    print('JOINT_WINDOW_AGGREGATE_OK',len(sites),'stations',len(p),'candidate rows; errors',nerrors,flush=True)
    print(counts.to_string(index=False),flush=True)
    if nerrors:
        print('NOTE: station processing errors remain explicitly counted; check 04_station_processing_qc.csv.gz',flush=True)
        if args.controls:
            raise ValueError('Control-source QC errors: cannot claim the controls passed')


def error_category(e:float|None)->str:
    if e is None or not np.isfinite(e):return 'missing'
    if e < -5:return 'below_minus5'
    if e < 0:return 'preferred_minus5_to_zero'
    if e == 0:return 'exact_zero'
    if e <= 5:return 'positive_zero_to_plus5'
    return 'above_plus5'


def evaluate(args):
    out=Path(args.output)
    ref=Path(args.canonical_zip)
    # Reference and Action Stage are opened ONLY in this subcommand.
    c=read_zip_csv(ref,CANONICAL_MEMBER)
    if c.duplicated(KEYS).any():raise ValueError('Duplicate authoritative station reference IDs')
    if not {'included_reached_strict','action_stage_ft','v27_coverage_stage_ft','v33_consensus_stage_ft'}.issubset(c):
        raise ValueError('Canonical reference schema mismatch')
    root=out/'REFERENCE_FREE'
    manifest=json.loads((root/'00_manifest.json').read_text())
    if manifest['station_count']!=3717 or manifest['prediction_rows']!=4*3717:
        raise ValueError('Expected full frozen 3717-station experiment before evaluating; no partial results')
    if int(manifest.get('station_errors',0)):
        raise ValueError('Canonical evaluation BLOCKED by unexpected station/cache/QC errors; inspect station QC and fix without guessing')
    if sha256(root/'01_station_predictions.csv.gz')!=manifest.get('predictions_sha256'):
        raise ValueError('Frozen prediction file checksum changed since aggregation; cannot evaluate')
    p=pd.read_csv(root/'01_station_predictions.csv.gz',dtype={'site_id':str},low_memory=False)
    if len(p)!=4*3717 or p.duplicated(KEYS+['band','mode']).any():raise ValueError('NOAA-free predictions invalid')
    if not set(p[KEYS].itertuples(index=False,name=None))==set(c[KEYS].itertuples(index=False,name=None)):
        raise ValueError('Cannot match frozen station inventory with canonical eligibility cohort')
    strict=c.loc[c.included_reached_strict.eq(True),KEYS+['action_stage_ft','v27_coverage_stage_ft','v33_consensus_stage_ft']].copy()
    if len(strict)!=3163:
        raise ValueError(f'Canonical strict comparison no longer has expected 3163 sites ({len(strict)}); audit source provenance')
    rows=[]
    for method,col in [('V27_Coverage','v27_coverage_stage_ft'),('V33_75_25','v33_consensus_stage_ft')]:
        tmp=strict[KEYS+['action_stage_ft',col]].rename(columns={col:'estimated_stage_ft'}).copy()
        tmp['method']=method;tmp['status']=np.where(tmp.estimated_stage_ft.notna(),'supported','missing')
        rows.append(tmp)
    for (band,mode),g in p.groupby(['band','mode'],sort=True):
        tmp=strict[KEYS+['action_stage_ft']].merge(g[KEYS+['estimated_stage_ft','prediction_status']],on=KEYS,validate='one_to_one')
        tmp['method']=f'Joint_{mode}_{band}'
        tmp=tmp.rename(columns={'prediction_status':'status'});rows.append(tmp)
    d=pd.concat(rows,ignore_index=True)
    d['signed_error_ft']=pd.to_numeric(d.estimated_stage_ft,errors='coerce')-pd.to_numeric(d.action_stage_ft,errors='coerce')
    d['error_category']=d.signed_error_ft.map(error_category)
    evalroot=out/'EVALUATION_ONLY'
    write_csv(d,evalroot/'01_station_signed_errors.csv.gz')
    group=[]; hist=[]
    for method,g in d.groupby('method',sort=False):
        e=g.signed_error_ft.dropna()
        nums=g.error_category.value_counts()
        group.append(dict(method=method,scheduled=len(g),valid=len(e),missing=int(nums.get('missing',0)),
            below_minus5=int(nums.get('below_minus5',0)),preferred_minus5_to_zero=int(nums.get('preferred_minus5_to_zero',0)),
            exact_zero=int(nums.get('exact_zero',0)),positive_zero_to_plus5=int(nums.get('positive_zero_to_plus5',0)),
            above_plus5=int(nums.get('above_plus5',0)),within_plusminus5=int((e.abs()<=5).sum()),
            minimum_error_ft=float(e.min()) if len(e) else np.nan,
            maximum_error_ft=float(e.max()) if len(e) else np.nan,
            median_error_ft=float(e.median()) if len(e) else np.nan))
        if len(e):
            lo=math.floor(e.min());hi=math.ceil(e.max());edges=np.arange(lo,hi+2,1.0)
            y,_=np.histogram(e.to_numpy(float),bins=edges)
            hist.extend(dict(method=method,bin_lower_ft=float(a),bin_upper_ft=float(b),stations=int(n))
                        for a,b,n in zip(edges[:-1],edges[1:],y))
    s=pd.DataFrame(group)
    write_csv(s,evalroot/'02_signed_error_summary.csv')
    write_csv(pd.DataFrame(hist),evalroot/'03_histogram_1ft.csv')
    print('JOINT_WINDOW_EVALUATION_OK strict_stations=3163',flush=True)
    print(s.to_string(index=False),flush=True)
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        fig,ax=plt.subplots(figsize=(11.5,5.5))
        for name in ['V27_Coverage','V33_75_25','Joint_overlapping_windows_all_0_100','Joint_overlapping_windows_upper75_25_100']:
            h=pd.DataFrame(hist);h=h[h.method.eq(name)]
            ax.step((h.bin_lower_ft+h.bin_upper_ft)/2,h.stations,where='mid',label=name,linewidth=1.6)
        for edge in [-5,0,5]:ax.axvline(edge,linestyle='--',linewidth=0.8)
        ax.set(xlabel='Estimated stage minus NOAA Action Stage (ft)',ylabel='Stations / 1-ft bin',title='Full signed-error distribution · strictly paired eligibility')
        ax.legend(fontsize=8);ax.grid(axis='y',alpha=.2);fig.tight_layout()
        fig.savefig(evalroot/'04_original_window_joint_signed_error_histograms.png',dpi=170)
        plt.close(fig)
    except ImportError:pass
    write_json(dict(version=VERSION,canonical_zip_sha256=sha256(ref),
                    predictions_sha256=manifest['predictions_sha256'],
                    strict_station_count=3163,evaluation_only=True),
               evalroot/'00_evaluation_manifest.json')


def package(args):
    out=Path(args.output); pack=Path(args.pack_zip)
    if not (out/'REFERENCE_FREE/00_manifest.json').is_file():raise ValueError('Run aggregate first')
    manifest=json.loads((out/'REFERENCE_FREE/00_manifest.json').read_text())
    if manifest.get('station_count')!=3717:raise ValueError('Refuse to package incomplete national results')
    pack.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(pack,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for part in ['REFERENCE_FREE','EVALUATION_ONLY']:
            folder=out/part
            if folder.exists():
                for f in sorted(folder.rglob('*')):
                    if f.is_file():z.write(f,f.relative_to(out).as_posix())
    with zipfile.ZipFile(pack) as z:
        err=z.testzip()
        if err:raise ValueError(f'Failed ZIP integrity: {err}')
    print('JOINT_WINDOW_NATIONAL_COMPLETE',str(pack),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['predict','aggregate','evaluate','package'])
    p.add_argument('--v32-zip',type=Path,default=Path('tmp_work/e03_v32_ADAPTIVE_SIGNED_NATIONAL_RESULTS.zip'))
    p.add_argument('--qc-zip',type=Path,default=Path('tmp_work/e03_RISING_LIMB_ORIGINAL_WINDOW_NATIONAL_QC.zip'))
    p.add_argument('--canonical-zip',type=Path,default=Path('tmp_work/e03_v33_CANONICAL_REAUDIT_RESULTS.zip'))
    p.add_argument('--cache-root',type=Path,default=DEFAULT_CACHE)
    p.add_argument('--output',type=Path,default=Path('tmp_work/JOINT_ORIGINAL_WINDOWS_R1_OUTPUT'))
    p.add_argument('--pack-zip',type=Path,default=Path('tmp_work/e03_JOINT_ORIGINAL_WINDOWS_R1_NATIONAL_RESULTS.zip'))
    p.add_argument('--controls',action='store_true')
    p.add_argument('--limit',type=int,default=None)
    p.add_argument('--resume',action='store_true')
    p.add_argument('--fail-fast',action='store_true')
    a=p.parse_args()
    if a.command=='predict':run_prediction(a)
    elif a.command=='aggregate':aggregate(a)
    elif a.command=='evaluate':evaluate(a)
    elif a.command=='package':package(a)

if __name__=='__main__':main()
