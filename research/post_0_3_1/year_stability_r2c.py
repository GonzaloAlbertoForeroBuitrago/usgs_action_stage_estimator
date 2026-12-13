"""R2-C: event-year stability of a stage estimator. Research-only, reference-blind.

This module never reads an Action Stage, earlier winning stage, NOAA source,
station-specific reference, or reference-derived selection. It expects measured
rising-limb event statistics, with one source row per event.

Terminology: stage rate is dh/dt, not physical water velocity. A temporal
stability grade is descriptive; it does not establish measured bankfull or
independent Action Stage prediction accuracy.
"""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
import pandas as pd

@dataclass(frozen=True)
class YearSettings:
    annual_mean_min_years:int=3
    annual_median_min_years:int=5
    grade_a_years:int=4
    grade_a_peak_spread_ft:float=2.0
    grade_a_half_shift_ft:float=1.0
    grade_a_loo_shift_ft:float=1.0
    grade_b_years:int=3
    grade_b_half_shift_ft:float=2.0
    grade_b_loo_shift_ft:float=2.0
    max_shift_from_h0_ft:float=2.0
    shrink_factor:float=0.5
    moment_half_shift_ft:float=1.0

    def __post_init__(self):
        if min(self.annual_mean_min_years, self.annual_median_min_years,self.grade_a_years,self.grade_b_years)<2:
            raise ValueError('Year counts must be >=2')
        if not(0<=self.shrink_factor<=1):raise ValueError('Invalid shrink factor')
        if min(self.grade_a_peak_spread_ft,self.grade_a_half_shift_ft,self.grade_a_loo_shift_ft,self.grade_b_half_shift_ft,self.grade_b_loo_shift_ft,self.max_shift_from_h0_ft,self.moment_half_shift_ft)<0:
            raise ValueError('Negative threshold')

METHODS=(
 'H0_recomputed',
 'R2C_equal_years',
 'R2C_annual_median',
 'R2C_stable_year_shrink',
 'R2C_stable_moment',
 'R2C_grade_only_H0',
)

def _finite(x):return x is not None and np.isfinite(x)

def analyze_years(selected:pd.DataFrame, h0:float|None, h1:float|None,
                  moment_fn, cfg:YearSettings=YearSettings()) -> tuple[dict,dict]:
    """Run predefined alternatives; no station label or prior stage permitted.

    Input is the independently recomputed P80 + cap4 selected event set.
    The early/late partition holds full-period event membership fixed: it is
    a *conditional retrospective stability diagnostic*, not prospective.
    """
    required={'year','event_row','start_ft','peak_ft'}
    if not required.issubset(selected.columns):raise ValueError('Missing measured event fields')
    if selected.event_row.duplicated().any():raise ValueError('Duplicate events')
    if selected.year.isna().any():raise ValueError('Missing event years')
    d=selected.copy()
    if len(d):
        values=d[['start_ft','peak_ft']].to_numpy(float)
        if not np.isfinite(values).all() or np.any(values[:,1]-values[:,0]<=1):
            raise ValueError('Stage endpoint integrity')
        if np.any(np.asarray(d.year) < 1850) or np.any(np.asarray(d.year)>2100):
            raise ValueError('Year integrity')
    h0=float(h0) if _finite(h0) else None
    h1=float(h1) if _finite(h1) else None
    res={name:h0 for name in METHODS}
    diag={'selected_events':len(d),'years':0,'effective_years':0.0,'peak_spread_ft':None,
          'early_years':0,'late_years':0,'early_events':0,'late_events':0,
          'early_h0_ft':None,'late_h0_ft':None,'half_difference_ft':None,
          'early_h1_ft':None,'late_h1_ft':None,'moment_half_difference_ft':None,
          'annual_mad_ft':None,'annual_mean_ft':None,'annual_median_ft':None,
          'loyo_max_shift_ft':None,'loyo_median_shift_ft':None,
          'grade':'D','candidate_move_events':0,'reason':'insufficient events'}
    if len(d)<2:
        return res,diag
    centers=(d.start_ft.to_numpy(float)+d.peak_ft.to_numpy(float))/2
    assert abs(float(centers.mean())-h0)<1e-8, 'H0 must be recomputed from selected event heights'
    years=np.asarray(d.year,dtype=int)
    yrs,n=np.unique(years,return_counts=True)
    nyrs=len(yrs)
    diag['years']=int(nyrs)
    diag['effective_years']=float(n.sum()**2 / (n.astype(float)**2).sum())
    diag['peak_spread_ft']=float(d.peak_ft.max()-d.peak_ft.min())
    annual=np.array([float(centers[years==yr].mean()) for yr in yrs])
    anualmean=float(annual.mean()); anualmedian=float(np.median(annual))
    diag['annual_mean_ft']=anualmean;diag['annual_median_ft']=anualmedian
    diag['annual_mad_ft']=float(np.median(np.abs(annual-anualmedian)))
    if nyrs>=3:
        included_loyo=[]
        for yr in yrs:
            mask=years!=yr
            if int(mask.sum())>=2:
                included_loyo.append(abs(float(centers[mask].mean())-h0))
        diag['loyo_max_shift_ft']=max(included_loyo) if included_loyo else None
        diag['loyo_median_shift_ft']=float(np.median(included_loyo)) if included_loyo else None
    if nyrs>=2:
        split=nyrs//2
        early=d[d.year.isin(yrs[:split])].copy()
        late=d[d.year.isin(yrs[split:])].copy()
        diag['early_years']=int(split);diag['late_years']=int(nyrs-split)
        diag['early_events']=len(early);diag['late_events']=len(late)
        he=float(((early.start_ft+early.peak_ft)/2).mean())
        hl=float(((late.start_ft+late.peak_ft)/2).mean())
        diag['early_h0_ft']=he;diag['late_h0_ft']=hl
        diag['half_difference_ft']=abs(he-hl)
        _,me=moment_fn(early) if len(early)>=2 else (None,None)
        _,ml=moment_fn(late) if len(late)>=2 else (None,None)
        if _finite(me):diag['early_h1_ft']=float(me)
        if _finite(ml):diag['late_h1_ft']=float(ml)
        if _finite(me) and _finite(ml):
            diag['moment_half_difference_ft']=abs(float(me)-float(ml))
    stable_a=(nyrs>=cfg.grade_a_years and diag['peak_spread_ft']>=cfg.grade_a_peak_spread_ft
              and _finite(diag['half_difference_ft']) and diag['half_difference_ft']<=cfg.grade_a_half_shift_ft
              and _finite(diag['loyo_max_shift_ft']) and diag['loyo_max_shift_ft']<=cfg.grade_a_loo_shift_ft)
    stable_b=(nyrs>=cfg.grade_b_years and _finite(diag['half_difference_ft'])
              and diag['half_difference_ft']<=cfg.grade_b_half_shift_ft
              and _finite(diag['loyo_max_shift_ft']) and diag['loyo_max_shift_ft']<=cfg.grade_b_loo_shift_ft)
    diag['grade']='A' if stable_a else 'B' if stable_b else 'C'
    diag['reason']=('stable_annual_and_split' if stable_a else
                    'moderate_temporal_consistency' if stable_b else 'unstable_or_sparse')
    if nyrs>=cfg.annual_mean_min_years:res['R2C_equal_years']=anualmean
    if nyrs>=cfg.annual_median_min_years:res['R2C_annual_median']=anualmedian
    if stable_a and abs(anualmean-h0)<=cfg.max_shift_from_h0_ft:
        res['R2C_stable_year_shrink']=h0+cfg.shrink_factor*(anualmean-h0)
    if (stable_a and h1 is not None and abs(h1-h0)<=cfg.max_shift_from_h0_ft
          and _finite(diag['moment_half_difference_ft'])
          and diag['moment_half_difference_ft']<=cfg.moment_half_shift_ft):
        res['R2C_stable_moment']=h1
    diag['candidate_move_events']=sum(res[m] is not None and abs(res[m]-h0)>1e-10 for m in METHODS if m!='H0_recomputed')
    return res,diag
