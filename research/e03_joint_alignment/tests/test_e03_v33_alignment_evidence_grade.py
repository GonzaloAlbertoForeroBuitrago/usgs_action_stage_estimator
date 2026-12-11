"""Reference-free stage-winner proximity checks for V33. No NOAA used."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'next_step'))
import e03_v33_alignment_evidence_grade as grade


def fixtures():
    v=pd.DataFrame([{'state':'T','site_id':'00123456','v33_consensus_stage_ft':8.5}])
    rows=[]
    for band in grade.BANDS:
        for name,(lo,hi) in {'first_exact':(8.,8.7),'second_exact':(8.1,8.8),'joint_exact':(8.2,8.6)}.items():
            rows.append({'state':'T','site_id':'00123456','band':band,'method':name,
             'prediction_status':'supported','estimated_stage_ft':(lo+hi)/2,
             'stage_lower_ft':lo,'stage_upper_ft':hi,'support_events':3,'support_years':2})
    return v,pd.DataFrame(rows)


def test_grade_has_no_noaa_inputs_and_keeps_zero_prefixed_site_id():
    v,a=fixtures();r=grade.calculate(v,a)
    assert len(r)==2
    assert r.site_id.eq('00123456').all()
    assert r.diagnostic_grade.eq('A_near_exact_joint_winner').all()
    assert not any('noaa' in k.lower() for k in r.columns)


def test_proximity_does_not_claim_joint_when_only_first_and_second_are_near():
    v,a=fixtures();a.loc[a.method=='joint_exact','prediction_status']='insufficient_recurrence'
    r=grade.calculate(v,a)
    assert r.diagnostic_grade.eq('B_near_both_independent_winners').all()


def test_unavailable_v33_stage_is_not_graded_as_supported():
    v,a=fixtures();v['v33_consensus_stage_ft']=np.nan
    r=grade.calculate(v,a)
    assert r.diagnostic_grade.eq('Z_missing_v33_stage').all()


def test_reference_leakage_and_missing_stations_rejected():
    v,a=fixtures();v['action_stage_ft']=11.
    with pytest.raises(ValueError,match='labels forbidden'):
        grade.calculate(v,a)
    v=v.drop(columns='action_stage_ft')
    with pytest.raises(ValueError,match='Incomplete alignment'):
        grade.calculate(v,a.iloc[:-1])


def test_stage_interval_distance_and_minimum_two_year_requirement():
    assert grade.distance_to_interval(8.5,7.0,8.0)==0.5
    assert grade.distance_to_interval(8.5,8.0,9.0)==0.
    v,a=fixtures();a.loc[a.method=='joint_exact','support_years']=1
    r=grade.calculate(v,a)
    assert r.diagnostic_grade.eq('B_near_both_independent_winners').all()
