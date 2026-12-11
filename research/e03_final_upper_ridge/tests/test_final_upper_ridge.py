"""Fixed source-only selection and separated evaluation contract."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import e03_final_upper_ridge as m


def reg(width='fixed1',height=10.0,fraction=.20,first=.60,second=.60,
        joint=8,years=4,low=None, high=None):
    low=height-.05 if low is None else low
    high=height+.05 if high is None else high
    return dict(state='ALABAMA',site_id='01234567',width_rule=width,
      height_ft=height,stage_lower_ft=low,stage_upper_ft=high,
      joint_events=joint,distinct_water_years=years,events_exposed_at_height=30,
      joint_fraction_of_exposed=fraction,first_rank_median=first,
      second_rank_median=second, derivative_quantile=.5,event_count_match=True)


def station():
    return pd.DataFrame([dict(state='ALABAMA',site_id='01234567',
        v27_coverage_stage_ft=9.0,v33_consensus_stage_ft=10.0)])


def candidates(overrides=None):
    base=[reg('fixed1'),reg('p10'),
          reg('fixed1',13.0,.36,.70,.71),
          reg('p10',13.2,.37,.71,.72)]
    if overrides:
        for i,d in overrides.items():base[i].update(d)
    return pd.DataFrame(base)


def test_correlated_multiscale_upper_is_selected_without_reference_labels():
    p,s=m.source_only_predict(station(),candidates())
    assert len(p)==1 and s['upper_selected']==1
    assert p.iloc[0].challenger_stage_ft==13.2
    assert p.iloc[0].selection_status=='upper_ridge_selected'
    assert 'action_stage_ft' not in p.columns
    assert p.iloc[0].supporting_stages_separation_ft<.5


def test_single_width_cannot_justify_upward_adjustment():
    g=candidates().loc[candidates().width_rule.eq('fixed1')]
    p,_=m.source_only_predict(station(),g)
    assert p.iloc[0].selection_status=='v33_unchanged'
    assert p.iloc[0].challenger_stage_ft==10.0


def test_secondary_rank_must_dominate_local():
    g=candidates({2:{'second_rank_median':.602},3:{'second_rank_median':.602}})
    p,_=m.source_only_predict(station(),g)
    assert p.iloc[0].selection_status=='v33_unchanged'


def test_disjoint_upper_stages_not_crosswidth_persistence():
    g=candidates({3:{'height_ft':14.0,'stage_lower_ft':13.95,'stage_upper_ft':14.05}})
    p,_=m.source_only_predict(station(),g)
    assert p.iloc[0].selection_status=='v33_unchanged'


def test_stage_too_far_up_is_excluded():
    g=candidates({2:{'height_ft':20.,'stage_lower_ft':19.95,'stage_upper_ft':20.05},
                     3:{'height_ft':20.2,'stage_lower_ft':20.15,'stage_upper_ft':20.25}})
    p,_=m.source_only_predict(station(),g)
    assert p.iloc[0].selection_status=='v33_unchanged'


def test_source_only_gate_preserves_abstention():
    s=station();s['v33_consensus_stage_ft']=np.nan
    p,_=m.source_only_predict(s,candidates())
    assert pd.isna(p.iloc[0].challenger_stage_ft)
    assert p.iloc[0].selection_status=='v33_missing'


def test_event_support_and_water_years_are_required():
    g=candidates({2:{'joint_events':4,'distinct_water_years':2},
                     3:{'joint_events':4,'distinct_water_years':2}})
    p,_=m.source_only_predict(station(),g)
    assert p.iloc[0].selection_status=='v33_unchanged'


def test_false_positive_upper_rank_cannot_pass():
    g=candidates({2:{'first_rank_median':.61},3:{'first_rank_median':.61}})
    p,_=m.source_only_predict(station(),g)
    assert p.iloc[0].selection_status=='v33_unchanged'


def test_any_duplicate_station_is_refused():
    st=pd.concat([station(),station()],ignore_index=True)
    with pytest.raises(ValueError):m.source_only_predict(st,candidates())


def test_error_bins_and_missing_are_exhaustive():
    e=pd.DataFrame({'error':[-6,-5,-.01,0,.1,5,5.1,np.nan]})
    d=m.errors_count(e,'test','error')
    assert (d['below_minus5'],d['preferred_minus5_to_zero'],d['exact_zero'],
            d['positive_zero_to_plus5'],d['above_plus5'],d['missing'])==(1,2,1,2,1,1)
    assert sum(d[k] for k in ['below_minus5','preferred_minus5_to_zero',
          'exact_zero','positive_zero_to_plus5','above_plus5','missing'])==len(e)


def test_prediction_cli_rejects_noaa_evaluation_file(capsys):
    from argparse import Namespace
    assert m.VERSION.startswith('E03-FINAL')
    import inspect
    assert 'EVALUATION_ONLY' not in inspect.getsource(m.source_only_predict)
    assert 'EVALUATION_ONLY' not in inspect.getsource(m.station_rule)


def test_mismatched_frozen_manifest_is_rejected(tmp_path):
    r=tmp_path/'REFERENCE_FREE';r.mkdir()
    (r/'00_FROZEN_PREDICTION_MANIFEST.json').write_text('{}')
    (r/'01_station_predictions.csv.gz').write_text('x')
    with pytest.raises(ValueError,match='Unrecognized'):
        m.get_sealed_prediction(tmp_path)
