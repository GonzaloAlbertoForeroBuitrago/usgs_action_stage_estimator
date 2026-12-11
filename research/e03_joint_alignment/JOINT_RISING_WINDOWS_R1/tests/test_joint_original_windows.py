import json
import os
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import e03_joint_original_windows as j


def events(n=3):
    return pd.DataFrame([dict(state='TEST',site_id='00000001',event_id=f'E{i}',
                              water_year=2019+i//2,event_start_ft=0.,event_peak_ft=4.)
                         for i in range(n)])


def windows_three(n=3, rate=None, acceleration=None):
    if rate is None:rate=[2.,8.,8.,3.]
    if acceleration is None:acceleration=[2.,8.,8.,3.]
    rows=[]
    for i in range(n):
        for b in range(4):
            rows.append(dict(state='TEST',site_id='00000001',event_id=f'E{i}',
                 stage_lower_ft=float(b),stage_upper_ft=float(b+1),stage_center_ft=b+.5,
                 mean_first_ft_hr=rate[b],cumulative_positive_second_ft_hr=acceleration[b],
                 start_utc=f'202{i}-01-01T00:00:00+00:00',end_utc=f'202{i}-01-01T03:00:00+00:00'))
    return pd.DataFrame(rows)


def test_full_band_preserves_and_upper_requires_both_edges():
    w=windows_three().merge(events(),on=['state','site_id','event_id'])
    w.loc[w.stage_lower_ft.eq(0),'stage_lower_ft']=.5
    w.loc[w.stage_lower_ft.eq(.5),'stage_center_ft']=1.
    w.loc[w.stage_lower_ft.eq(.5),'stage_upper_ft']=1.5
    # The 0.5-1.5 ft window center is inside upper 25% (>=1.0ft),
    # but its lower bound is not. Must be excluded rather than center-screened.
    upper=j.allowed_by_band(w,.25,1)
    assert not upper.stage_lower_ft.eq(.5).any()
    assert len(upper)==9


def test_independent_event_stage_support_and_fixed_station_threshold():
    w=windows_three()
    e=events()
    f,a,n=j.station_thresholds(j.allowed_by_band(w.merge(e,on=['state','site_id','event_id']),0,1))
    assert f==8 and a==8 and n==3
    p,r,v=j.process_station(w,e,'TEST','00000001')
    assert len(p)==4
    both=p[(p.band=='all_0_100') & (p['mode']=='overlapping_windows')].iloc[0]
    upper=p[(p.band=='upper75_25_100') & (p['mode']=='overlapping_windows')].iloc[0]
    assert both.prediction_status=='supported' and upper.prediction_status=='supported'
    assert both.support_events==3 and upper.support_years==2
    assert both.estimated_stage_ft==upper.estimated_stage_ft
    assert len(v[v.band=='upper75_25_100'])>=3
    assert p.threshold_first_ft_hr.nunique()==1
    assert p.threshold_positive_change_ft_hr.nunique()==1


def test_first_and_acceleration_may_be_in_different_original_windows():
    e=events()
    w=[]
    for i in range(3):
        for low,first,second in [(1.,10.,.1),(1.5,.1,10.)]:
            w.append(dict(state='TEST',site_id='00000001',event_id=f'E{i}',
                stage_lower_ft=low,stage_upper_ft=low+1,stage_center_ft=low+.5,
                mean_first_ft_hr=first,cumulative_positive_second_ft_hr=second))
    w=pd.DataFrame(w)
    p,_,votes=j.process_station(w,e,'TEST','00000001')
    across=p[(p.band=='all_0_100')&(p['mode']=='overlapping_windows')].iloc[0]
    same=p[(p.band=='all_0_100')&(p['mode']=='same_window')].iloc[0]
    assert across.prediction_status=='supported'
    assert across.estimated_stage_ft in (1.5,2.)
    assert same.prediction_status=='insufficient_joint_recurrence'
    assert pd.isna(same.estimated_stage_ft)
    assert len(votes[(votes['mode']=='overlapping_windows')&(votes['band']=='all_0_100')])==3


def test_early_stage_joint_can_disappear_in_upper_band():
    e=events()
    w=windows_three(rate=[12.,3.,2.,2.],acceleration=[12.,1.,1.,1.])
    p,_,_=j.process_station(w,e,'TEST','00000001')
    orig=p[(p.band=='all_0_100')&(p['mode']=='overlapping_windows')].iloc[0]
    upper=p[(p.band=='upper75_25_100')&(p['mode']=='overlapping_windows')].iloc[0]
    assert orig.prediction_status=='supported'
    assert upper.prediction_status=='insufficient_joint_recurrence'
    assert pd.isna(upper.estimated_stage_ft)


def test_strict_qc_crosscheck_and_no_labels_in_predictor():
    e=events();w=windows_three()
    qc=pd.DataFrame([dict(band_id='all_0_100',fully_contained_windows=12,
                          events_with_full_windows=3,water_years_with_full_windows=2),
                     dict(band_id='upper75_25_100',fully_contained_windows=9,
                          events_with_full_windows=3,water_years_with_full_windows=2)])
    j.process_station(w,e,'TEST','00000001',qc)
    qc.loc[0,'fully_contained_windows']=13
    with pytest.raises(ValueError,match='QC full-window mismatch'):
        j.process_station(w,e,'TEST','00000001',qc)
    w['noaa_action_stage_ft']=50
    with pytest.raises(ValueError,match='target-label contamination'):
        j.process_station(w,e,'TEST','00000001')


def test_no_station_data_and_source_width_rejected():
    e=events()
    p,reg,v=j.process_station(pd.DataFrame(),e.iloc[0:0],'TEST','00000001')
    assert len(p)==4 and p.prediction_status.eq('no_selected_events').all()
    w=windows_three();w.loc[0,'stage_upper_ft']=2
    with pytest.raises(ValueError,match='width != 1'):
        j.process_station(w,e,'TEST','00000001')


def test_wilson_and_error_boundary_rules():
    assert j.wilson_lower(4,10)>j.wilson_lower(3,10)
    assert j.error_category(-5)=='preferred_minus5_to_zero'
    assert j.error_category(-5.00001)=='below_minus5'
    assert j.error_category(0)=='exact_zero'
    assert j.error_category(5)=='positive_zero_to_plus5'
    assert j.error_category(5.001)=='above_plus5'
    assert j.error_category(np.nan)=='missing'


def test_window_cache_rejects_mismatched_frozen_event_metadata():
    e=events();w=windows_three()
    w['event_start_ft']=0.
    w['event_peak_ft']=4.
    w['water_year']=[2019]*len(w)
    with pytest.raises(ValueError,match='cache event metadata mismatch for water_year'):
        j.prepare_windows(w,e,'TEST','00000001')


def test_physical_exposure_distinct_from_window_exposure():
    e=events(n=4)
    # The fourth flood reaches the stage physically but has no full windows.
    w=windows_three(n=3)
    w=w[(w.stage_lower_ft>=1)&(w.stage_upper_ft<=3)].copy()
    p,r,_=j.process_station(w,e,'TEST','00000001')
    best=r[(r.band=='all_0_100')&(r['mode']=='overlapping_windows')].iloc[0]
    assert best.support_events==3
    assert best.window_exposed_events==3
    assert best.physically_exposed_events==4


def test_station_thresholds_ignore_duplicate_overlapping_windows():
    w=windows_three()
    f1,a1,n1=j.station_thresholds(w)
    extra=pd.concat([w,w[w.event_id.eq('E0')]]*1,ignore_index=True)
    f2,a2,n2=j.station_thresholds(extra)
    assert (f1,a1,n1)==(f2,a2,n2)


def test_noaa_free_predictions_do_not_have_label_columns():
    w=windows_three();p,regions,v=j.process_station(w,events(),'TEST','00000001')
    for frame in (p,regions,v):
        j.validate_noaa_free(frame,'test-generated-output')
    assert not any('noaa' in c.lower() for c in j.PRED_COLUMNS)
