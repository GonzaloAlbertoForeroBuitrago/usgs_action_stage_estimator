import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import e03_v33_feature_table as f

GOOD={
    'feature_source_id': 'synthetic-reference-free-test',
    'v27_producer': 'frozen-V27',
    'v20_producer': 'frozen-V20-stage-bin-P75',
    'noaa_used_in_stage_generation': False,
    'same_stage_basis_verified': True,
    'units': 'ft'
}

def data():
    return pd.DataFrame({
        'state': ['IOWA','IOWA','TEXAS'],
        'site_id': ['05476590','05476591','08165500'],
        'v27_coverage_stage_ft': [8,9,float('nan')],
        'v20_stage_bin_p75_all_stage_ft': [12,float('nan'),10],
    })

def test_frozen_feature_rule_and_fallback(tmp_path):
    source=tmp_path/'features.csv'
    d=data(); d.to_csv(source,index=False)
    prov=tmp_path/'source.json';prov.write_text(json.dumps(GOOD))
    result=f.run(source,prov,tmp_path/'out')
    assert result['stations']==3
    out=pd.read_csv(tmp_path/'out/REFERENCE_FREE/01_station_predictions.csv.gz',dtype={'site_id':str})
    assert out.site_id.tolist()==['05476590','05476591','08165500']
    assert np.isclose(out.loc[0,'v33_consensus_stage_ft'],9)
    assert np.isclose(out.loc[1,'v33_consensus_stage_ft'],9)
    assert pd.isna(out.loc[2,'v33_consensus_stage_ft'])
    assert out.v33_stage_status.tolist()==['frozen_75_25_consensus','v27_fallback_missing_v20','abstain_missing_v27']
    assert result['noaa_used_in_prediction'] is False

def test_provenance_rejects_noaa_used():
    bad=dict(GOOD,noaa_used_in_stage_generation=True)
    with pytest.raises(ValueError,match='NOAA-free'):f.validate_provenance(bad)

def test_provenance_rejects_unverified_basis():
    bad=dict(GOOD,same_stage_basis_verified=False)
    with pytest.raises(ValueError,match='datum'):f.validate_provenance(bad)

def test_provenance_rejects_missing_fields():
    with pytest.raises(ValueError,match='Missing'):f.validate_provenance({'units':'ft'})

def test_rejects_leaked_reference_column(tmp_path):
    d=data();d['action_stage_ft']=[10,11,12]
    path=tmp_path/'f.csv';d.to_csv(path,index=False)
    with pytest.raises(ValueError,match='Expected exactly'):f.load_features(path)

def test_rejects_duplicate_site(tmp_path):
    d=pd.concat([data(),data().iloc[:1]],ignore_index=True)
    path=tmp_path/'f.csv';d.to_csv(path,index=False)
    with pytest.raises(ValueError,match='duplicate'):f.load_features(path)

def test_rejects_malformed_stage(tmp_path):
    d=data();d['v27_coverage_stage_ft']=d['v27_coverage_stage_ft'].astype(object);d.loc[0,'v27_coverage_stage_ft']='invalid'
    path=tmp_path/'f.csv';d.to_csv(path,index=False)
    with pytest.raises(ValueError,match='malformed'):f.load_features(path)

def test_rejects_inf(tmp_path):
    d=data();d.loc[0,'v27_coverage_stage_ft']=float('inf')
    path=tmp_path/'f.csv';d.to_csv(path,index=False)
    with pytest.raises(ValueError,match='malformed'):f.load_features(path)

def test_rejects_missing_v27_provenance():
    bad=dict(GOOD);bad.pop('v27_producer')
    with pytest.raises(ValueError,match='v27_producer'):f.validate_provenance(bad)
