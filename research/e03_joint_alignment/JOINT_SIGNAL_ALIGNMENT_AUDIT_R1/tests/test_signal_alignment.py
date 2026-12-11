from pathlib import Path
import sys
import pandas as pd
import numpy as np
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import e03_signal_alignment_audit as m

R1=ROOT.parent/'JOINT_RISING_WINDOWS_R1/scripts/e03_joint_original_windows.py'


def signals_overlap():
    by={}
    for eid,yr in [('e1',2020),('e2',2021),('e3',2021)]:
        by[eid]=dict(year=yr,start=0.,peak=12.,first=[(5.08,6.08)],second=[(6.02,7.02)],joint=[(6.02,6.08)])
    return by


def meta(d):
    return {eid:{k:x[k] for k in ('year','start','peak')} for eid,x in d.items()}


def test_touching_endpoints_not_a_joint_signal():
    assert m.intersect_intervals([(4,5)],[(5,6)])==[]
    assert m.intersect_intervals([(4,5.07)],[(5.05,6)])==[(5.05,5.07)]


def test_original_half_foot_grid_can_miss_a_real_short_overlap():
    by=signals_overlap()
    actual=m.support_for_spans(m.active_spans(by,'joint'),meta(by))
    assert (winner:=m.choose(actual)) is not None
    assert winner['support_events']==3
    assert winner['support_years']==2
    assert 6.02<winner['estimated_stage_ft']<6.08
    # The true overlap does not contain any 0.5-ft grid level.
    assert all(not (6.02<=x<=6.08) for x in np.arange(0,12.5,.5))


def test_year_diversity_is_mandatory():
    by=signals_overlap()
    for e in by.values():e['year']=2021
    assert m.choose(m.support_for_spans(m.active_spans(by,'joint'),meta(by))) is None


def test_binned_same_event_is_not_exact_simultaneous_overlap():
    by={eid:dict(year=year,start=0.,peak=12.,first=[(5.2,6.2)],second=[(6.35,7.35)],joint=[])
        for eid,year in [('a',2020),('b',2021),('c',2022)]}
    assert m.choose(m.binned_support(by,'joint',meta(by),0,1)) is None
    p=m.choose(m.binned_support(by,'joint_same_bin',meta(by),0,1))
    assert p is not None and p['support_events']==3
    assert p['estimated_stage_ft']==6.5


def test_exposure_includes_selected_events_without_valid_signal_windows():
    by=signals_overlap();other=meta(by)
    other['no-window']={'year':2020,'start':0.,'peak':12.}
    stage=m.choose(m.support_for_spans(m.active_spans(by,'joint'),other))
    assert stage['physically_exposed_events']==4
    assert stage['support_events']==3
    assert stage['recurrence_fraction']==.75


def test_window_fragmentation_diagnosed_separately_from_first_second():
    by={'a':dict(year=2020,start=0.,peak=12.,first=[(2,3)],second=[(6,7)],joint=[]),
        'b':dict(year=2021,start=0.,peak=12.,first=[(2,3)],second=[(6,7)],joint=[]),
        'c':dict(year=2022,start=0.,peak=12.,first=[(2,3)],second=[(6,7)],joint=[])}
    fm=m.support_for_spans(m.active_spans(by,'first'),meta(by))
    am=m.support_for_spans(m.active_spans(by,'second'),meta(by))
    assert m.choose(fm) is not None and m.choose(am) is not None
    assert m.choose(m.support_for_spans(m.active_spans(by,'joint'),meta(by))) is None
    assert m.span_gap([(2,3)],[(6,7)])==3.0


def test_station_calculation_reuses_frozen_r1_original_windows():
    r1=m.load_r1(R1)
    e=[];w=[]
    for eid,year in [('a',2020),('b',2021),('c',2022)]:
        e.append(dict(state='TEST',site_id='00000001',event_id=eid,water_year=year,event_start_ft=0.,event_peak_ft=12.))
        for lo,f,a in [(5.08,3.,.1),(6.02,.1,3.)]:
            w.append(dict(state='TEST',site_id='00000001',event_id=eid,water_year=year,
                event_start_ft=0.,event_peak_ft=12.,stage_lower_ft=lo,stage_upper_ft=lo+1,
                stage_center_ft=lo+.5,mean_first_ft_hr=f,cumulative_positive_second_ft_hr=a,
                start_utc='2026-01-01T00:00:00+00:00',end_utc='2026-01-01T01:00:00+00:00'))
    calc=m.station_calculation(pd.DataFrame(w),pd.DataFrame(e),r1,('TEST','00000001'))
    assert len(calc)==12
    full=calc[(calc.band=='all_0_100')&(calc.method=='joint_exact')].iloc[0]
    assert full.prediction_status=='supported'
    assert full.support_events==3
    assert full.estimated_stage_ft==pytest.approx(6.05)


def test_prediction_table_has_no_noaa_columns():
    assert not any('noaa' in k or 'action_stage' in k for k in m.RESULT_COLS)


def test_error_band_boundaries():
    assert m.error_band(-5)=='preferred_minus5_to_zero'
    assert m.error_band(-5.00001)=='below_minus5'
    assert m.error_band(0)=='exact_zero'
    assert m.error_band(5)=='positive_zero_to_plus5'
    assert m.error_band(5.00001)=='above_plus5'


def test_frozen_r1_zip_gzip_reader_preserves_station_ids():
    path=ROOT.parent/'e03_JOINT_ORIGINAL_WINDOWS_R1_NATIONAL_RESULTS.zip'
    if not path.exists():
        pytest.skip('Frozen national source ZIP not present in standalone test context')
    old=m.read_zip_csv(path,m.R1_PRED)
    assert len(old)==3717*4
    assert '02361000' in set(old.site_id)
    assert {'state','site_id','original_full_windows','threshold_first_ft_hr'} <= set(old.columns)
