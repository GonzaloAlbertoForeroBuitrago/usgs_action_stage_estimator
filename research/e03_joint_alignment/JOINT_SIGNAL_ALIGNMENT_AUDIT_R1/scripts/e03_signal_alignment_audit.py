#!/usr/bin/env python3
"""E03 alignment audit: independent first/second signal recurrence from frozen 1-ft windows.

Reference-free commands: predict, aggregate. NOAA labels are read ONLY by evaluate.
Do not mistake same-bin proximity for instantaneous or same-stage cooccurrence.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import gzip
import importlib.util
import io
import json
import math
from pathlib import Path
import sys
import traceback
import zipfile

import numpy as np
import pandas as pd

VERSION='E03-SIGNAL-ALIGNMENT-CONTINUOUS-R1'
BANDS=(('all_0_100',0.0,1.0),('upper75_25_100',.25,1.0))
METHODS=('first_exact','second_exact','joint_exact','joint_bin_1ft','joint_bin_1ft_shift05','joint_same_bin_1ft')
MIN_EVENTS=3
MIN_YEARS=2
MIN_EXACT_WIDTH_FT=0.01
MIN_BIN_INTERSECTION_FT=0.05
R1_PRED='REFERENCE_FREE/01_station_predictions.csv.gz'
CANONICAL='EVALUATION_ONLY/01_station_eligibility_and_errors.csv.gz'
KEYS=['state','site_id']
RESULT_COLS=KEYS+['band','method','prediction_status','estimated_stage_ft','stage_lower_ft','stage_upper_ft',
 'support_events','support_years','physically_exposed_events','recurrence_fraction','component_width_ft',
 'first_supported_anywhere','second_supported_anywhere','joint_supported_anywhere',
 'nearest_supported_first_second_gap_ft','event_count','windows_in_band','threshold_first_ft_hr',
 'threshold_second_positive_ft_hr']


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1048576),b''):h.update(block)
    return h.hexdigest()


def read_zip_csv(path,name):
    with zipfile.ZipFile(path) as z:
        if z.testzip():raise ValueError(f'Corrupt ZIP: {path}')
        with z.open(name) as file:
            if name.endswith('.gz'):
                with gzip.GzipFile(fileobj=file) as f:
                    return pd.read_csv(f,dtype={'site_id':str,'event_id':str},low_memory=False)
            return pd.read_csv(file,dtype={'site_id':str,'event_id':str},low_memory=False)


def csv_write(df,path):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    df.to_csv(path,index=False,compression='gzip' if path.suffix=='.gz' else None)


def json_write(d,path):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(d,indent=2,sort_keys=True,default=str,allow_nan=False)+'\n')


def load_r1(path):
    path=Path(path)
    if not path.is_file():raise FileNotFoundError(f'Original frozen R1 source missing: {path}')
    spec=importlib.util.spec_from_file_location('e03_frozen_joint_r1',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def merge_intervals(intervals,eps=1e-9):
    """Return positive-length sorted union; window endpoints are original stages."""
    arr=sorted((float(a),float(b)) for a,b in intervals if np.isfinite(a) and np.isfinite(b) and b-a>eps)
    merged=[]
    for lo,hi in arr:
        if merged and lo<=merged[-1][1]+eps:
            merged[-1]=(merged[-1][0],max(hi,merged[-1][1]))
        else:merged.append((lo,hi))
    return merged


def intersect_intervals(a,b,min_width=MIN_EXACT_WIDTH_FT):
    """Strict positive-width same-event overlap, never count a point touch."""
    left=merge_intervals(a);right=merge_intervals(b)
    i=j=0;out=[]
    while i<len(left) and j<len(right):
        lo=max(left[i][0],right[j][0]);hi=min(left[i][1],right[j][1])
        if hi-lo+1e-10>=min_width:out.append((lo,hi))
        if left[i][1]<right[j][1]-1e-9:i+=1
        elif right[j][1]<left[i][1]-1e-9:j+=1
        else:i+=1;j+=1
    return merge_intervals(out)


def build_event_signals(w,f_threshold,a_threshold):
    """One event contributes interval unions, not multiple overlapping window votes."""
    by_event={}
    for eid,g in w.groupby('event_id',sort=False):
        f=merge_intervals(g.loc[g.mean_first_ft_hr>=f_threshold,['stage_lower_ft','stage_upper_ft']].to_numpy(float))
        a=merge_intervals(g.loc[g.cumulative_positive_second_ft_hr>=a_threshold,['stage_lower_ft','stage_upper_ft']].to_numpy(float))
        j=intersect_intervals(f,a)
        yr=int(g.water_year.iloc[0]);start=float(g.event_start_ft.iloc[0]);peak=float(g.event_peak_ft.iloc[0])
        by_event[str(eid)]={'year':yr,'start':start,'peak':peak,'first':f,'second':a,'joint':j}
    return by_event


def active_spans(by_event,which):
    """Exact event-balanced stage atoms using all observed interval boundaries.

    Active sets count distinct event IDs; endpoint-only contacts never count.
    """
    start=defaultdict(set);end=defaultdict(set);positions=set()
    for eid,item in by_event.items():
        for lo,hi in item[which]:
            l=round(lo,7);r=round(hi,7)
            if r-l<1e-7:continue
            start[l].add(eid);end[r].add(eid);positions.add(l);positions.add(r)
    xs=sorted(positions);active=set();rows=[]
    for i,x in enumerate(xs[:-1]):
        active.difference_update(end[x]);active.update(start[x])
        right=xs[i+1]
        if right-x<=1e-8 or not active:continue
        k=len(active);years=len({by_event[e]['year'] for e in active})
        rows.append((x,right,k,years))
    return rows


def span_gap(left,right):
    """Nearest distance between independently supported stage intervals (ft)."""
    if not left or not right:return math.nan
    left=merge_intervals(left);right=merge_intervals(right)
    i=j=0;best=math.inf
    while i<len(left) and j<len(right):
        l1,r1=left[i];l2,r2=right[j]
        best=min(best,max(0.0,max(l1,l2)-min(r1,r2)))
        if r1<r2:i+=1
        else:j+=1
    return float(best)


def exposed_count(event_meta,stage):
    return sum(1 for v in event_meta.values() if v['start']<=stage+1e-8 and v['peak']>=stage-1e-8)


def support_for_spans(spans,event_meta):
    out=[]
    for lo,hi,k,yrs in spans:
        if hi-lo<1e-8:continue
        stage=(lo+hi)/2
        exposure=exposed_count(event_meta,stage)
        if k>exposure:raise ValueError('More signal events than physically exposed floods')
        out.append(dict(stage_lower_ft=lo,stage_upper_ft=hi,estimated_stage_ft=stage,
                        support_events=k,support_years=yrs,physically_exposed_events=exposure,
                        recurrence_fraction=k/exposure if exposure else 0.,component_width_ft=hi-lo))
    return out


def interval_bin_occupancy(intervals,width=1.,offset=0.,min_overlap=MIN_BIN_INTERSECTION_FT):
    """Half-open stage bins; require material intersection, not an endpoint touch."""
    values=set()
    for lo,hi in intervals:
        k0=math.floor((lo-offset)/width)
        k1=math.ceil((hi-offset)/width)-1
        if k1-k0>10000:raise ValueError('Implausible stage range')
        for k in range(k0,k1+1):
            bl=offset+k*width;bh=bl+width
            if min(hi,bh)-max(lo,bl)+1e-10>=min_overlap:values.add(k)
    return values


def binned_support(by_event,which,event_meta,offset=0.,width=1.):
    bins=defaultdict(set)
    for eid,item in by_event.items():
        if which=='joint_same_bin':
            f=interval_bin_occupancy(item['first'],width,offset)
            a=interval_bin_occupancy(item['second'],width,offset)
            indices=f&a
        else:indices=interval_bin_occupancy(item[which],width,offset)
        for k in indices:bins[k].add(eid)
    rows=[]
    for k,eids in bins.items():
        lo=offset+k*width;hi=lo+width;h=(lo+hi)/2
        years=len({by_event[e]['year'] for e in eids})
        # If a bin clips the flood at its edge, use peak/start overlap opportunity
        # rather than midpoint exposure; this is conservative about denominator.
        n=sum(1 for v in event_meta.values() if min(v['peak'],hi)-max(v['start'],lo)>0)
        if len(eids)>n:raise ValueError('Binned support > physical opportunity')
        rows.append(dict(stage_lower_ft=lo,stage_upper_ft=hi,estimated_stage_ft=h,
                         support_events=len(eids),support_years=years,physically_exposed_events=n,
                         recurrence_fraction=len(eids)/n if n else 0.,component_width_ft=width))
    return rows


def choose(rows):
    valid=[x for x in rows if x['support_events']>=MIN_EVENTS and x['support_years']>=MIN_YEARS]
    if not valid:return None
    # Fixed NOAA-free order: independent events, exposure adjustment, highest supported stage.
    return sorted(valid,key=lambda d:(d['support_events'],d['recurrence_fraction'],d['estimated_stage_ft']),reverse=True)[0]


def station_calculation(w,events,r1,station,preexisting=None):
    state,site=station
    if events.empty:
        return empty_results(state,site,'no_selected_events',0,0)
    w=r1.prepare_windows(w,events,state,site)
    if w.empty:return empty_results(state,site,'no_original_windows',len(events),0)
    original=r1.allowed_by_band(w,0,1)
    fth,ath,n=r1.station_thresholds(original)
    if preexisting is not None:
        # Check frozen original 0.5-ft national results. No Action Stage is opened.
        obs=preexisting.loc[(preexisting.band=='all_0_100')&(preexisting['mode']=='overlapping_windows')]
        if len(obs)!=1:raise ValueError(f'Missing original R1 row {state}/{site}')
        old=obs.iloc[0]
        if int(old.original_full_windows)!=len(original):raise ValueError('Original-window count regression mismatch')
        for c,v in [('threshold_first_ft_hr',fth),('threshold_positive_change_ft_hr',ath)]:
            previous=float(old[c])
            if not (np.isnan(previous) and np.isnan(v)) and not np.isclose(previous,v,atol=1e-8,rtol=1e-8):
                raise ValueError(f'Signal threshold regression mismatch: {c}')
    result=[]
    for band,lo,hi in BANDS:
        bw=original if band=='all_0_100' else r1.allowed_by_band(w,lo,hi)
        valid=bw.loc[np.isfinite(bw.mean_first_ft_hr)&np.isfinite(bw.cumulative_positive_second_ft_hr)].copy()
        if valid.empty:result.extend(empty_rows(state,site,band,'no_valid_windows_in_band',len(events),len(bw),fth,ath));continue
        if not np.isfinite(fth) or not np.isfinite(ath) or not (fth>0 and ath>0):
            result.extend(empty_rows(state,site,band,'invalid_positive_threshold',len(events),len(bw),fth,ath));continue
        by=build_event_signals(valid,fth,ath)
        event_meta={str(row.event_id):dict(year=int(row.water_year),start=float(row.event_start_ft),peak=float(row.event_peak_ft))
                    for row in events.itertuples(index=False)}
        first=support_for_spans(active_spans(by,'first'),event_meta)
        second=support_for_spans(active_spans(by,'second'),event_meta)
        joint=support_for_spans(active_spans(by,'joint'),event_meta)
        first_any=choose(first) is not None;second_any=choose(second) is not None;joint_any=choose(joint) is not None
        fsp=[(r['stage_lower_ft'],r['stage_upper_ft']) for r in first if r['support_events']>=MIN_EVENTS and r['support_years']>=MIN_YEARS]
        asp=[(r['stage_lower_ft'],r['stage_upper_ft']) for r in second if r['support_events']>=MIN_EVENTS and r['support_years']>=MIN_YEARS]
        separation=span_gap(fsp,asp)
        options={
          'first_exact':first,
          'second_exact':second,
          'joint_exact':joint,
          'joint_bin_1ft':binned_support(by,'joint',event_meta,0,1),
          'joint_bin_1ft_shift05':binned_support(by,'joint',event_meta,.5,1),
          'joint_same_bin_1ft':binned_support(by,'joint_same_bin',event_meta,0,1),
        }
        for method,rows in options.items():
            win=choose(rows)
            row={c:np.nan for c in RESULT_COLS};row.update(state=state,site_id=site,band=band,method=method,
                prediction_status='supported' if win else 'insufficient_recurrence',
                first_supported_anywhere=first_any,second_supported_anywhere=second_any,
                joint_supported_anywhere=joint_any,nearest_supported_first_second_gap_ft=separation,
                event_count=len(events),windows_in_band=len(bw),threshold_first_ft_hr=fth,threshold_second_positive_ft_hr=ath)
            if win:row.update(win)
            result.append(row)
    return pd.DataFrame(result,columns=RESULT_COLS)


def empty_rows(state,site,band,status,event_count,windows_count,fth=np.nan,ath=np.nan):
    rows=[]
    for method in METHODS:
        row={c:np.nan for c in RESULT_COLS}
        row.update(state=state,site_id=site,band=band,method=method,prediction_status=status,
                   first_supported_anywhere=False,second_supported_anywhere=False,joint_supported_anywhere=False,
                   event_count=event_count,windows_in_band=windows_count,
                   threshold_first_ft_hr=fth,threshold_second_positive_ft_hr=ath)
        rows.append(row)
    return rows


def empty_results(state,site,status,n,win):
    return pd.DataFrame(sum((empty_rows(state,site,b,status,n,win) for b,_,_ in BANDS),[]),columns=RESULT_COLS)


def load_refs(v32_zip,r1_zip,r1):
    cand,member,_=r1.source_inputs(Path(v32_zip),None)
    p=read_zip_csv(r1_zip,R1_PRED)
    if p.duplicated(KEYS+['band','mode']).any() or len(p)!=3717*4:
        raise ValueError('Invalid frozen R1 national comparison')
    if set(map(tuple,cand[KEYS].to_numpy()))!=set(map(tuple,p[KEYS].drop_duplicates().to_numpy())):
        raise ValueError('V32 and R1 station inventories differ')
    return cand,member,p


def predict(args):
    r1=load_r1(args.r1_source)
    candidates,membership,p=load_refs(args.v32_zip,args.r1_zip,r1)
    sitekeys=sorted(map(tuple,candidates[KEYS].to_numpy()))
    if args.controls:sitekeys=[tuple(x) for x in r1.CONTROLS]
    elif args.limit:sitekeys=sitekeys[:args.limit]
    m_by={key:g for key,g in membership.groupby(KEYS,sort=False)}
    p_by={key:g for key,g in p.groupby(KEYS,sort=False)}
    out=Path(args.output);script_hash=sha(Path(__file__));v32_hash=sha(args.v32_zip);r1_hash=sha(args.r1_zip)
    failures=0
    for i,(state,site) in enumerate(sitekeys,1):
        d=out/'stations'/state/site;manifest=d/'00_manifest.json';result=d/'01_stage_alignment.csv.gz'
        source_path=Path(args.cache_root)/state/site/'08_original_complete_1ft_windows.csv.gz'
        current_hash=sha(source_path) if source_path.exists() else None
        if args.resume and manifest.exists() and result.exists():
            m=json.loads(manifest.read_text())
            if all(m.get(k)==v for k,v in [('version',VERSION),('script_hash',script_hash),('v32_hash',v32_hash),('r1_hash',r1_hash),('cache_hash',current_hash)]):continue
        events=m_by.get((state,site),pd.DataFrame(columns=r1.EVENT_FIELDS))
        try:
            if events.empty:calc=empty_results(state,site,'no_selected_events',0,0)
            elif current_hash is None:raise FileNotFoundError(source_path)
            else:
                windows=pd.read_csv(source_path,dtype={'site_id':str,'event_id':str},low_memory=False)
                calc=station_calculation(windows,events,r1,(state,site),p_by[(state,site)])
            err=None
        except Exception as e:
            err=f'{type(e).__name__}: {e}'
            failures+=1;calc=empty_results(state,site,'processing_error',len(events),0)
            d.mkdir(parents=True,exist_ok=True)
            (d/'00_error.txt').write_text(traceback.format_exc())
            if args.fail_fast:raise
        if len(calc)!=12 or calc.duplicated(['band','method']).any():raise ValueError('Station output malformed')
        csv_write(calc,result)
        json_write(dict(version=VERSION,script_hash=script_hash,v32_hash=v32_hash,r1_hash=r1_hash,
                        cache_hash=current_hash,state=state,site_id=site,error=err),manifest)
        if i%100==0 or err:print(f'ALIGNMENT {i}/{len(sitekeys)} {state}/{site}'+(' ERROR '+err if err else ''),flush=True)
    print('ALIGNMENT_PREDICT_COMPLETE',len(sitekeys),'sites; new_errors',failures,flush=True)


def aggregate(args):
    r1=load_r1(args.r1_source)
    candidates,_,p=load_refs(args.v32_zip,args.r1_zip,r1)
    sites=sorted(map(tuple,candidates[KEYS].to_numpy()))
    if args.controls:sites=[tuple(x) for x in r1.CONTROLS]
    elif args.limit:sites=sites[:args.limit]
    out=Path(args.output);hashes=dict(version=VERSION,script_hash=sha(Path(__file__)),v32_hash=sha(args.v32_zip),r1_hash=sha(args.r1_zip))
    rows=[];errors=[]
    for state,site in sites:
        d=out/'stations'/state/site
        if not (d/'00_manifest.json').exists():raise FileNotFoundError(f'Missing station manifest {state}/{site}')
        m=json.loads((d/'00_manifest.json').read_text())
        if any(m.get(k)!=v for k,v in hashes.items()):raise ValueError(f'Stale station output: {state}/{site}')
        calc=pd.read_csv(d/'01_stage_alignment.csv.gz',dtype={'site_id':str},low_memory=False)
        if len(calc)!=12 or calc.duplicated(['band','method']).any():raise ValueError(f'Bad station rows {state}/{site}')
        rows.append(calc)
        if m.get('error'):errors.append(dict(state=state,site_id=site,error=m['error']))
    d=pd.concat(rows,ignore_index=True)
    if len(d)!=12*len(sites):raise ValueError('Station result count mismatch')
    if d.duplicated(KEYS+['band','method']).any():raise ValueError('Duplicate station results')
    dest=out/'REFERENCE_FREE'
    csv_write(d,dest/'01_station_alignment_candidates.csv.gz')
    csv_write(pd.DataFrame(errors,columns=KEYS+['error']),dest/'02_errors.csv')
    counts=d.groupby(['band','method','prediction_status'],dropna=False).size().rename('stations').reset_index()
    csv_write(counts,dest/'03_coverage_by_method.csv')
    primary=d[d.method.eq('joint_exact')].copy()
    diagnostic=primary.groupby('band').agg(stations=('site_id','size'),
        first_supported=('first_supported_anywhere','sum'),second_supported=('second_supported_anywhere','sum'),
        joint_exact_supported=('joint_supported_anywhere','sum')).reset_index()
    # Trace the reason for R1 original joint-stage failures, without using NOAA.
    prior=p[p['mode'].eq('overlapping_windows')][KEYS+['band','prediction_status','estimated_stage_ft']].rename(columns={'prediction_status':'prior_status','estimated_stage_ft':'prior_stage_ft'})
    paired=primary.merge(prior,on=KEYS+['band'],how='left',validate='one_to_one')
    csv_write(paired,dest/'04_grid_vs_exact_joint_stationwise.csv.gz')
    csv_write(diagnostic,dest/'05_first_second_joint_independent_support.csv')
    manifest={**hashes,'stations':len(sites),'candidate_rows':len(d),'errors':len(errors),
              'prediction_sha256':sha(dest/'01_station_alignment_candidates.csv.gz'),
              'noaa_free_prediction':True,'min_support_events':MIN_EVENTS,'min_support_years':MIN_YEARS,
              'min_continuous_joint_overlap_ft':MIN_EXACT_WIDTH_FT,
              'minimum_bin_occupancy_ft':MIN_BIN_INTERSECTION_FT,
              'note':'Binned methods are stage-position sensitivity diagnostics; not independently validated predictors.'}
    json_write(manifest,dest/'00_manifest.json')
    print('ALIGNMENT_AGGREGATE_OK stations',len(sites),'errors',len(errors));print(diagnostic.to_string(index=False))
    print('\nCOVERAGE:');print(counts[counts.prediction_status=='supported'].to_string(index=False))
    if errors:raise ValueError(f'Aggregation contains {len(errors)} processing failures; inspect 02_errors.csv')


def error_band(e):
    if pd.isna(e):return 'missing'
    if e < -5:return 'below_minus5'
    if e < 0:return 'preferred_minus5_to_zero'
    if e == 0:return 'exact_zero'
    if e <= 5:return 'positive_zero_to_plus5'
    return 'above_plus5'


def evaluate(args):
    """Retrospective only: open NOAA/eligibility labels after immutable source-only predictions."""
    root=Path(args.output);dest=root/'REFERENCE_FREE';m=json.loads((dest/'00_manifest.json').read_text())
    if m['stations']!=3717 or m['errors']:raise ValueError('Canonical evaluation requires all 3717 sites, zero processing errors')
    if sha(dest/'01_station_alignment_candidates.csv.gz')!=m['prediction_sha256']:
        raise ValueError('Prediction digest mismatch')
    d=pd.read_csv(dest/'01_station_alignment_candidates.csv.gz',dtype={'site_id':str},low_memory=False)
    for col in d.columns:
        if any(s in col.lower() for s in ('noaa','action_stage','signed_error','error_category')):
            raise ValueError('Prediction tables contaminated with reference labels')
    c=read_zip_csv(args.canonical_zip,CANONICAL)
    if c.duplicated(KEYS).any() or len(c)!=3717:raise ValueError('Canonical inventory mismatch')
    strict=c.loc[c.included_reached_strict.eq(True),KEYS+['action_stage_ft','v27_coverage_stage_ft','v33_consensus_stage_ft']].copy()
    if len(strict)!=3163:raise ValueError('Expected canonical strict cohort of 3163')
    refs=strict.melt(id_vars=KEYS+['action_stage_ft'],value_vars=['v27_coverage_stage_ft','v33_consensus_stage_ft'],
      var_name='method',value_name='estimated_stage_ft')
    refs['band']='benchmark'
    frames=[refs]
    for (band,method),sub in d.groupby(['band','method']):
        f=strict[KEYS+['action_stage_ft']].merge(sub[KEYS+['estimated_stage_ft']],on=KEYS,how='left',validate='one_to_one')
        f['band']=band;f['method']=method
        frames.append(f)
    full=pd.concat(frames,ignore_index=True)
    full['signed_error_ft']=pd.to_numeric(full.estimated_stage_ft,errors='coerce')-pd.to_numeric(full.action_stage_ft,errors='coerce')
    full['error_category']=full.signed_error_ft.map(error_band)
    out=root/'EVALUATION_ONLY';csv_write(full,out/'01_station_signed_errors.csv.gz')
    counts=[];hist=[]
    for (band,method),g in full.groupby(['band','method']):
        e=g.signed_error_ft.dropna()
        r=dict(band=band,method=method,scheduled=len(g),valid=len(e),missing=int(g.error_category.eq('missing').sum()),
            below_minus5=int(g.error_category.eq('below_minus5').sum()),preferred_minus5_to_zero=int(g.error_category.eq('preferred_minus5_to_zero').sum()),
            exact_zero=int(g.error_category.eq('exact_zero').sum()),positive_zero_to_plus5=int(g.error_category.eq('positive_zero_to_plus5').sum()),
            above_plus5=int(g.error_category.eq('above_plus5').sum()),within_plusminus5=int(e.abs().le(5).sum()),
            min_error_ft=float(e.min()) if len(e) else np.nan,max_error_ft=float(e.max()) if len(e) else np.nan,
            median_error_ft=float(e.median()) if len(e) else np.nan)
        if sum(r[k] for k in ['below_minus5','preferred_minus5_to_zero','exact_zero','positive_zero_to_plus5','above_plus5'])!=len(e):
            raise ValueError('Error-category sum mismatch')
        counts.append(r)
        if len(e):
            edges=np.arange(math.floor(e.min()),math.ceil(e.max())+2,1.0)
            n,_=np.histogram(e.to_numpy(float),bins=edges)
            hist.extend(dict(band=band,method=method,lower_ft=float(a),upper_ft=float(b),stations=int(v)) for a,b,v in zip(edges[:-1],edges[1:],n))
    csv_write(pd.DataFrame(counts),out/'02_full_error_counts.csv')
    csv_write(pd.DataFrame(hist),out/'03_1ft_signed_error_histograms.csv')
    json_write(dict(archive_sha256=sha(args.canonical_zip),predictions_sha256=m['prediction_sha256'],
                    evaluation_only=True,strict_stations=3163),out/'00_manifest.json')
    print('ALIGNMENT_EVALUATION_OK strict=3163');print(pd.DataFrame(counts).to_string(index=False))


def package(args):
    root=Path(args.output);m=json.loads((root/'REFERENCE_FREE/00_manifest.json').read_text())
    if m['stations']!=3717 or m['errors']:raise ValueError('Full national, zero-error run required')
    if not (root/'EVALUATION_ONLY/00_manifest.json').is_file():raise ValueError('Run separate evaluation first')
    out=Path(args.pack_zip);out.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in ('REFERENCE_FREE','EVALUATION_ONLY'):
            for f in sorted((root/p).rglob('*')):
                if f.is_file():z.write(f,f.relative_to(root).as_posix())
    with zipfile.ZipFile(out) as z:
        if z.testzip():raise ValueError('Archive integrity failed')
    print('ALIGNMENT_NATIONAL_PACKAGE_OK',out)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['predict','aggregate','evaluate','package'])
    parser.add_argument('--v32-zip',type=Path,default=Path('tmp_work/e03_v32_ADAPTIVE_SIGNED_NATIONAL_RESULTS.zip'))
    parser.add_argument('--r1-zip',type=Path,default=Path('tmp_work/e03_JOINT_ORIGINAL_WINDOWS_R1_NATIONAL_RESULTS.zip'))
    parser.add_argument('--r1-source',type=Path,default=Path('tmp_work/JOINT_RISING_WINDOWS_R1/scripts/e03_joint_original_windows.py'))
    parser.add_argument('--canonical-zip',type=Path,default=Path('tmp_work/e03_v33_CANONICAL_REAUDIT_RESULTS.zip'))
    parser.add_argument('--cache-root',type=Path,default=Path.home()/'Documents/usgs_mrms_research/outputs/action_stage_estimator/E03/v32_adaptive_signed_r2_national/stations')
    parser.add_argument('--output',type=Path,default=Path('tmp_work/JOINT_SIGNAL_ALIGNMENT_AUDIT_R1_OUTPUT'))
    parser.add_argument('--pack-zip',type=Path,default=Path('tmp_work/e03_JOINT_SIGNAL_ALIGNMENT_AUDIT_R1_NATIONAL_RESULTS.zip'))
    parser.add_argument('--controls',action='store_true');parser.add_argument('--limit',type=int)
    parser.add_argument('--resume',action='store_true');parser.add_argument('--fail-fast',action='store_true')
    args=parser.parse_args()
    getattr(sys.modules[__name__],args.command)(args)

if __name__=='__main__':main()
