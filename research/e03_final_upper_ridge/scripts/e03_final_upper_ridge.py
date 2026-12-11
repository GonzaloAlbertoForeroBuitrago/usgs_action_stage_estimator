#!/usr/bin/env python3
"""Frozen E03 upper supported-ridge challenger.

PREDICT opens only reference-free V31/V33 inputs; no NOAA labels can enter.
EVALUATE opens the sealed, frozen predictor file and the canonical V33 audit.
The source-only selection rule is globally fixed and is NOT fitted on NOAA.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import math
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

KEYS = ['state', 'site_id']
V20_SOURCE = 'REFERENCE_FREE/INPUTS/V27_FULL_SPECTRUM_NOAA_FREE.zip'
V20_MEMBER = '03_reference_free_v20_concentrations.csv.gz'
V33_MEMBER = 'REFERENCE_FREE/01_station_candidates.csv.gz'
EVALUATION_MEMBER = 'EVALUATION_ONLY/01_station_eligibility_and_errors.csv.gz'
VERSION = 'E03-FINAL-UPPER-RIDGE-R1-FROZEN-2026-12-11'
# These are GLOBAL predeclared thresholds, selected from source-only support logic,
# not tuned to known NOAA errors at individual stations.
MIN_JOINT_EVENTS = 5
MIN_WATER_YEARS = 3
LOCAL_RADIUS_FT = 1.0
UPPER_MIN_FT = 1.0
UPPER_MAX_FT = 8.0
PAIR_CENTER_TOL_FT = 0.5
MIN_RECURRENCE_GAIN = 0.05
MIN_FIRST_RANK_GAIN = 0.025
MIN_SECOND_RANK_GAIN = 0.025
RANK_TOL = 1e-10

PREDICT_FIELDS = KEYS + [
    'v27_coverage_stage_ft', 'v33_consensus_stage_ft', 'challenger_stage_ft',
    'selection_status', 'decision_reason', 'upper_ridge_stage_ft',
    'ridge_width_rule', 'corroborating_width_rule', 'ridge_joint_events',
    'ridge_water_years', 'ridge_exposed_events', 'ridge_joint_fraction',
    'ridge_first_rank', 'ridge_second_rank', 'supporting_stages_separation_ft',
    'uplift_ft', 'locally_supported_width_rules', 'eligible_upper_regions',
    'dominant_upper_regions', 'corroborated_ridge_pairs'
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for piece in iter(lambda: f.read(1024 * 1024), b''):
            h.update(piece)
    return h.hexdigest()


def check_unique(df: pd.DataFrame, label: str) -> None:
    if not set(KEYS).issubset(df):
        raise ValueError(f'{label}: missing site identifiers')
    if df[KEYS].isna().any().any() or df.duplicated(KEYS).any():
        raise ValueError(f'{label}: null or duplicate sites')
    if df.site_id.astype(str).str.startswith('0').sum() == 0 and len(df) > 10:
        raise ValueError(f'{label}: possible lost leading zeros')


def read_archive_csv(z: zipfile.ZipFile, member: str) -> pd.DataFrame:
    return pd.read_csv(io.BytesIO(z.read(member)), compression='gzip',
                       dtype={'site_id': str}, low_memory=False)


def load_reference_free(v31: Path, v33: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    with zipfile.ZipFile(v33) as z:
        if z.testzip() is not None:
            raise ValueError('V33 source ZIP corrupted')
        st = read_archive_csv(z, V33_MEMBER)
    check_unique(st, 'V33 source')
    for field in ('v33_consensus_stage_ft', 'v27_coverage_stage_ft'):
        if field not in st:
            raise ValueError(f'Missing V33 field {field}')
    with zipfile.ZipFile(v31) as z:
        if z.testzip() is not None:
            raise ValueError('V31 source ZIP corrupted')
        sub = z.read(V20_SOURCE)
    with zipfile.ZipFile(io.BytesIO(sub)) as z:
        v20 = read_archive_csv(z, V20_MEMBER)
    required = KEYS + ['height_ft','stage_lower_ft','stage_upper_ft','width_rule',
        'derivative_quantile','joint_events','distinct_water_years',
        'events_exposed_at_height','joint_fraction_of_exposed',
        'first_rank_median','second_rank_median','event_count_match']
    missing = sorted(set(required)-set(v20.columns))
    if missing:
        raise ValueError(f'V20 schema missing {missing}')
    q = pd.to_numeric(v20.derivative_quantile, errors='coerce')
    if not q.notna().all() or not np.isclose(q, 0.5).all():
        raise ValueError('Unexpected V20 derivative quantile; stage-bin P75 is NOT derivative P75')
    if not v20.event_count_match.eq(True).all():
        raise ValueError('V20 independent-event count mismatch')
    if (v20.stage_lower_ft > v20.stage_upper_ft).any():
        raise ValueError('Malformed V20 stage interval')
    if v20.site_id.isna().any() or v20.state.isna().any():
        raise ValueError('V20 missing station keys')
    if st['v33_consensus_stage_ft'].notna().sum() != 3620 and len(st) == 3717:
        raise ValueError('Frozen V33 population changed unexpectedly')
    # Read no EVALUATION_ONLY paths and accept no external labels in predict().
    return st, v20


def qualified_profile(v20: pd.DataFrame) -> pd.DataFrame:
    needed = ['height_ft','stage_lower_ft','stage_upper_ft','joint_fraction_of_exposed',
        'first_rank_median','second_rank_median']
    valid = v20[needed].notna().all(axis=1)
    valid &= v20.joint_events.ge(MIN_JOINT_EVENTS)
    valid &= v20.distinct_water_years.ge(MIN_WATER_YEARS)
    valid &= v20.events_exposed_at_height.ge(MIN_JOINT_EVENTS)
    valid &= v20.joint_fraction_of_exposed.between(0, 1)
    valid &= v20.first_rank_median.between(0, 1) & v20.second_rank_median.between(0, 1)
    return v20.loc[valid].copy()


def _baseline_index(g: pd.DataFrame, stage: float) -> dict[str, pd.Series]:
    d = np.maximum(np.maximum(g.stage_lower_ft-stage, stage-g.stage_upper_ft), 0.0)
    local = g.loc[d.le(LOCAL_RADIUS_FT)].copy()
    if local.empty:
        return {}
    # A conservative local comparator within each width rule: strongest exposure
    # recurrence around V33, then most events/years, then dual-rank strength.
    local['combined_rank'] = local.first_rank_median + local.second_rank_median
    local = local.sort_values(
        ['joint_fraction_of_exposed','joint_events','distinct_water_years',
         'combined_rank','height_ft'], ascending=[False,False,False,False,False],
         kind='mergesort')
    return {str(w): grp.iloc[0] for w, grp in local.groupby('width_rule', sort=False)}


def station_rule(g: pd.DataFrame, stage: float) -> dict:
    """Pure, deterministic source-only upper-ridge proposal for ONE station."""
    result = {
        'decision_reason':'no_qualified_local_comparator',
        'upper_ridge_stage_ft': math.nan,'ridge_width_rule':'',
        'corroborating_width_rule':'','ridge_joint_events':math.nan,
        'ridge_water_years':math.nan,'ridge_exposed_events':math.nan,
        'ridge_joint_fraction':math.nan,'ridge_first_rank':math.nan,
        'ridge_second_rank':math.nan,'supporting_stages_separation_ft':math.nan,
        'uplift_ft':0.0,'locally_supported_width_rules':0,
        'eligible_upper_regions':0,'dominant_upper_regions':0,
        'corroborated_ridge_pairs':0,
    }
    if not math.isfinite(stage):
        result['decision_reason']='v33_abstained'
        return result
    if g.empty:
        result['decision_reason']='no_qualified_v20_regions'
        return result
    local = _baseline_index(g, stage)
    result['locally_supported_width_rules']=len(local)
    if len(local)<2:
        return result
    upper = g.loc[(g.stage_lower_ft-stage).ge(UPPER_MIN_FT) &
                  (g.stage_lower_ft-stage).le(UPPER_MAX_FT)].copy()
    result['eligible_upper_regions']=len(upper)
    if upper.empty:
        result['decision_reason']='no_bounded_upper_region'
        return result
    good=[]
    for row in upper.itertuples(index=False):
        width=str(row.width_rule)
        if width not in local:
            continue
        anchor=local[width]
        if (row.joint_fraction_of_exposed >= anchor.joint_fraction_of_exposed + MIN_RECURRENCE_GAIN - RANK_TOL and
            row.first_rank_median >= anchor.first_rank_median + MIN_FIRST_RANK_GAIN - RANK_TOL and
            row.second_rank_median >= anchor.second_rank_median + MIN_SECOND_RANK_GAIN - RANK_TOL):
            good.append(row)
    result['dominant_upper_regions']=len(good)
    if not good:
        result['decision_reason']='no_joint_dominance_over_local_regions'
        return result
    # One upper ridge must be corroborated at nearly the same stage by a
    # different window width. This is cross-scale persistence, NOT an
    # independent-event replication claim.
    pairs=[]
    for i, a in enumerate(good):
        for b in good[i+1:]:
            if a.width_rule == b.width_rule or abs(a.height_ft-b.height_ft)>PAIR_CENTER_TOL_FT:
                continue
            primary,other=sorted([a,b], key=lambda x: (
                -x.joint_fraction_of_exposed,-min(x.first_rank_median,x.second_rank_median),
                -x.joint_events,-x.distinct_water_years,-x.height_ft, str(x.width_rule)))
            pairs.append((primary,other))
    result['corroborated_ridge_pairs']=len(pairs)
    if not pairs:
        result['decision_reason']='upper_signals_not_persistent_across_widths'
        return result
    def score(pair):
        a,b=pair
        return (
            -min(a.joint_fraction_of_exposed,b.joint_fraction_of_exposed),
            -min(a.first_rank_median,b.first_rank_median),
            -min(a.second_rank_median,b.second_rank_median),
            -min(a.joint_events,b.joint_events),
            -min(a.distinct_water_years,b.distinct_water_years),
            -a.height_ft,
            a.width_rule,b.width_rule
        )
    a,b=min(pairs,key=score)
    result.update({
        'decision_reason':'upper_ridge_joint_dominant_crosswidth',
        'upper_ridge_stage_ft':float(a.height_ft),
        'ridge_width_rule':str(a.width_rule),
        'corroborating_width_rule':str(b.width_rule),
        'ridge_joint_events':int(a.joint_events),
        'ridge_water_years':int(a.distinct_water_years),
        'ridge_exposed_events':int(a.events_exposed_at_height),
        'ridge_joint_fraction':float(a.joint_fraction_of_exposed),
        'ridge_first_rank':float(a.first_rank_median),
        'ridge_second_rank':float(a.second_rank_median),
        'supporting_stages_separation_ft':abs(float(a.height_ft)-float(b.height_ft)),
        'uplift_ft':float(a.height_ft-stage),
    })
    return result


def source_only_predict(st: pd.DataFrame,v20: pd.DataFrame) -> tuple[pd.DataFrame,dict]:
    check_unique(st,'prediction input')
    q=qualified_profile(v20)
    gdict={key: frame for key,frame in q.groupby(KEYS,sort=False)}
    rows=[]
    for row in st.itertuples(index=False):
        key=(row.state,row.site_id)
        stage = float(row.v33_consensus_stage_ft) if pd.notna(row.v33_consensus_stage_ft) else math.nan
        result=station_rule(gdict.get(key,q.iloc[:0]),stage)
        uplift=result['decision_reason']=='upper_ridge_joint_dominant_crosswidth'
        result.update({
            'state':row.state,'site_id':row.site_id,
            'v27_coverage_stage_ft':row.v27_coverage_stage_ft,
            'v33_consensus_stage_ft':row.v33_consensus_stage_ft,
            'challenger_stage_ft':result['upper_ridge_stage_ft'] if uplift else row.v33_consensus_stage_ft,
            'selection_status':'upper_ridge_selected' if uplift else ('v33_missing' if not math.isfinite(stage) else 'v33_unchanged'),
        })
        rows.append(result)
    out=pd.DataFrame(rows)[PREDICT_FIELDS].sort_values(KEYS).reset_index(drop=True)
    check_unique(out,'predictions')
    valid=out.v33_consensus_stage_ft.notna()
    if not np.array_equal(valid.to_numpy(),out.challenger_stage_ft.notna().to_numpy()):
        raise ValueError('Challenger coverage differs from frozen V33')
    selected=out.selection_status.eq('upper_ridge_selected')
    if selected.any() and not (out.loc[selected,'challenger_stage_ft'] > out.loc[selected,'v33_consensus_stage_ft']).all():
        raise ValueError('Non-upper ridge selected')
    summary={
        'scheduled':len(out),'valid_v33':int(valid.sum()),'valid_challenger':int(out.challenger_stage_ft.notna().sum()),
        'upper_selected':int(selected.sum()),'v33_retained':int((~selected & valid).sum()),
        'abstain':int((~valid).sum()),'eligible_v20_regions':int(len(q)),
        'decisions':out.decision_reason.value_counts().to_dict(),
        'selection_used_noaa':False,'v33_weights_unchanged':True,
    }
    return out,summary


def _constants() -> dict:
    return dict(MIN_JOINT_EVENTS=MIN_JOINT_EVENTS,MIN_WATER_YEARS=MIN_WATER_YEARS,
      LOCAL_RADIUS_FT=LOCAL_RADIUS_FT,UPPER_MIN_FT=UPPER_MIN_FT,
      UPPER_MAX_FT=UPPER_MAX_FT,PAIR_CENTER_TOL_FT=PAIR_CENTER_TOL_FT,
      MIN_RECURRENCE_GAIN=MIN_RECURRENCE_GAIN,MIN_FIRST_RANK_GAIN=MIN_FIRST_RANK_GAIN,
      MIN_SECOND_RANK_GAIN=MIN_SECOND_RANK_GAIN)


def predict(args) -> None:
    out=Path(args.output); src=out/'REFERENCE_FREE';src.mkdir(parents=True,exist_ok=True)
    st,v20=load_reference_free(args.v31,args.v33)
    data,summary=source_only_predict(st,v20)
    pred=src/'01_station_predictions.csv.gz'
    # Consistent gzip CSV columns and row ordering for predictable verification.
    with gzip.GzipFile(filename=str(pred),mode='wb',mtime=0) as g:
        g.write(data.to_csv(index=False,float_format='%.12g').encode('utf-8'))
    (src/'02_source_only_summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
    manifest={
        'version':VERSION,'frozen_rule':_constants(),
        'v31_source_sha256':sha256_file(args.v31),
        'v33_source_sha256':sha256_file(args.v33),
        'prediction_csv_sha256':sha256_file(pred),
        'noaa_input_used':False,
        'physical_caveat':'V20 cross-width concentrations may involve overlapping floods; multiple widths are not independent event replication.',
        'selection_codes_are_not_calibrated_to_NOAA':True,
    }
    (src/'00_FROZEN_PREDICTION_MANIFEST.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
    print('UPPER_RIDGE_SOURCE_ONLY_OK',json.dumps(summary,sort_keys=True),flush=True)
    print('FROZEN',pred,'sha256',manifest['prediction_csv_sha256'],flush=True)


def get_sealed_prediction(output: Path) -> pd.DataFrame:
    src=output/'REFERENCE_FREE'
    pred_path=src/'01_station_predictions.csv.gz'
    manifest=json.loads((src/'00_FROZEN_PREDICTION_MANIFEST.json').read_text())
    if manifest.get('version')!=VERSION or manifest.get('frozen_rule')!=_constants():
        raise ValueError('Unrecognized or modified frozen algorithm')
    if sha256_file(pred_path)!=manifest.get('prediction_csv_sha256'):
        raise ValueError('Frozen source-only predictions changed; refusing evaluation')
    d=pd.read_csv(pred_path,dtype={'site_id':str},low_memory=False)
    check_unique(d,'sealed source-only predictions')
    if not set(PREDICT_FIELDS).issubset(d):
        raise ValueError('Missing sealed prediction fields')
    if len(d)!=3717:
        raise ValueError('Expected full 3717-station prediction inventory')
    return d


def errors_count(df:pd.DataFrame,method:str, error_col:str) -> dict:
    x=pd.to_numeric(df[error_col],errors='coerce')
    valid=x.dropna()
    return {
        'method':method,'scheduled':len(df),'valid':len(valid),'missing':int(x.isna().sum()),
        'below_minus5':int((valid<-5).sum()),
        'preferred_minus5_to_zero':int(((valid>=-5)&(valid<0)).sum()),
        'exact_zero':int((valid==0).sum()),
        'positive_zero_to_plus5':int(((valid>0)&(valid<=5)).sum()),
        'above_plus5':int((valid>5).sum()),
        'within_plusminus5':int((valid.abs()<=5).sum()),
        'minimum_error_ft':float(valid.min()) if len(valid) else None,
        'maximum_error_ft':float(valid.max()) if len(valid) else None,
        'median_error_ft':float(valid.median()) if len(valid) else None,
    }


def evaluate(args) -> None:
    out=Path(args.output)
    d=get_sealed_prediction(out)
    with zipfile.ZipFile(args.canonical) as z:
        if z.testzip() is not None:
            raise ValueError('Canonical audit ZIP corrupted')
        e=read_archive_csv(z,EVALUATION_MEMBER)
    check_unique(e,'canonical eligibility')
    for c in ['included_reached_strict','action_stage_ft','signed_error_v27_ft','signed_error_v33_ft']:
        if c not in e:
            raise ValueError(f'Missing canonical reference field {c}')
    # Keep reference eligibility/labels separate from the frozen source-only
    # predictions; do not create _x/_y stage columns on this join.
    reference_fields = KEYS + ['included_reached_strict','action_stage_ft',
        'signed_error_v27_ft','signed_error_v33_ft','primary_reason',
        'datum_normalization_category','coverage_status']
    reference_fields=[f for f in reference_fields if f in e.columns]
    full=e[reference_fields].merge(d,on=KEYS,how='left',validate='one_to_one',indicator=True)
    if len(full)!=3717 or not full._merge.eq('both').all():
        raise ValueError('Canonical/prediction inventory mismatch')
    strict=full.loc[full.included_reached_strict.eq(True)].copy()
    if len(strict)!=3163:
        raise ValueError(f'Unexpected strict eligible cohort {len(strict)}')
    strict['challenger_signed_error_ft']=strict.challenger_stage_ft-strict.action_stage_ft
    strict['v33_signed_error_ft']=strict.v33_consensus_stage_ft-strict.action_stage_ft
    strict['v27_signed_error_ft']=strict.v27_coverage_stage_ft-strict.action_stage_ft
    # Check frozen V27/V33 against authoritative stored signed errors.
    for prefix,ref in [('v27', 'signed_error_v27_ft'),('v33','signed_error_v33_ft')]:
        a=strict[f'{prefix}_signed_error_ft'].to_numpy(float)
        b=pd.to_numeric(strict[ref],errors='coerce').to_numpy(float)
        if not np.allclose(a,b,atol=1e-7,rtol=0,equal_nan=True):
            raise ValueError(f'Frozen {prefix} baseline mismatch')
    def cls(values):
        v=pd.to_numeric(values,errors='coerce')
        return np.select([v.lt(-5),v.ge(-5)&v.lt(0),v.eq(0),v.gt(0)&v.le(5),v.gt(5)],
                        ['below_minus5','preferred_minus5_to_zero','exact_zero','positive_zero_to_plus5','above_plus5'],default='missing')
    strict['v33_category']=cls(strict.v33_signed_error_ft)
    strict['challenger_category']=cls(strict.challenger_signed_error_ft)
    stats=pd.DataFrame([errors_count(strict,name,field) for name,field in [
        ('V27_Coverage','v27_signed_error_ft'),('V33_Frozen_75_25','v33_signed_error_ft'),
        ('Upper_Ridge_R1','challenger_signed_error_ft')]])
    check=stats.set_index('method')
    if not (int(check.loc['V27_Coverage','preferred_minus5_to_zero'])==2089 and
        int(check.loc['V33_Frozen_75_25','preferred_minus5_to_zero'])==2105 and
        int(check.loc['V33_Frozen_75_25','within_plusminus5'])==2583):
        raise ValueError('Baseline strict cohort expected summary changed')
    eval_dir=out/'EVALUATION_ONLY';eval_dir.mkdir(parents=True,exist_ok=True)
    stats.to_csv(eval_dir/'01_canonical_summary.csv',index=False)
    strict.sort_values(KEYS).to_csv(eval_dir/'02_strict_station_errors.csv.gz',compression='gzip',index=False)
    comparisons=(strict.groupby(['selection_status','v33_category','challenger_category'],dropna=False)
      .size().rename('stations').reset_index())
    comparisons.to_csv(eval_dir/'03_transitions.csv',index=False)
    grid=np.arange(-50,51,1)
    h=[]
    for name,col in [('V27_Coverage','v27_signed_error_ft'),('V33_Frozen_75_25','v33_signed_error_ft'),('Upper_Ridge_R1','challenger_signed_error_ft')]:
        vals=pd.to_numeric(strict[col],errors='coerce').dropna().to_numpy(float)
        ct,_=np.histogram(vals,grid)
        h.extend(dict(method=name,bin_lower_ft=float(lo),bin_upper_ft=float(hi),stations=int(n))
          for lo,hi,n in zip(grid[:-1],grid[1:],ct))
        if len(vals)!=int(ct.sum()):
            raise ValueError(f'Histogram excluded error outside [-50,50] for {name}')
    pd.DataFrame(h).to_csv(eval_dir/'04_signed_error_histograms_1ft.csv',index=False)
    state=(strict.groupby('state').agg(stations=('site_id','size'),v33_preferred=('v33_category',lambda s:int((s=='preferred_minus5_to_zero').sum())),
            challenger_preferred=('challenger_category',lambda s:int((s=='preferred_minus5_to_zero').sum())),
            v33_within5=('v33_signed_error_ft',lambda s:int((s.abs()<=5).sum())),
            challenger_within5=('challenger_signed_error_ft',lambda s:int((s.abs()<=5).sum())))
            .reset_index())
    state.to_csv(eval_dir/'05_by_state.csv',index=False)
    decision={
       'retrospective_dominance':bool(
         check.loc['Upper_Ridge_R1','preferred_minus5_to_zero']>=2105 and
         check.loc['Upper_Ridge_R1','within_plusminus5']>=2583 and
         check.loc['Upper_Ridge_R1','below_minus5']<=496 and
         check.loc['Upper_Ridge_R1','above_plus5']<=41 and
         check.loc['Upper_Ridge_R1','missing']<=43),
       'independent_validation_completed':False,
       'experiment_status':'RETROSPECTIVE_EVALUATION_ONLY',
       'if_failed':'Retain V33 as final research-stage estimator; do not retune this challenger',
       'rule_sha256':sha256_file(out/'REFERENCE_FREE/00_FROZEN_PREDICTION_MANIFEST.json'),
    }
    (eval_dir/'06_decision_gate.json').write_text(json.dumps(decision,indent=2,sort_keys=True)+'\n')
    print('FINAL_UPPER_RIDGE_EVALUATION_ONLY',flush=True)
    print(stats.to_string(index=False),flush=True)
    print('RETROSPECTIVE_DOMINANCE',decision['retrospective_dominance'],flush=True)
    print('OUTPUT',out,flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase',choices=['predict','evaluate'])
    p.add_argument('--v31',type=Path)
    p.add_argument('--v33',type=Path)
    p.add_argument('--canonical',type=Path)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if a.phase=='predict':
        if a.canonical is not None:
            p.error('NOAA-containing canonical audit cannot be supplied to predict()')
        if a.v31 is None or a.v33 is None:
            p.error('--v31 and --v33 are required for predict')
        predict(a)
    else:
        if a.canonical is None:
            p.error('--canonical is required for evaluate')
        evaluate(a)

if __name__=='__main__':main()
