from __future__ import annotations

import gzip
import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import e03_v33_conservative_consensus as m


def df(stages0=(4.0, 8.0, np.nan), stages1=(8.0, np.nan, 9.0)):
    return pd.DataFrame({
        "state": ["ALABAMA"] * 3,
        "site_id": ["02361000", "02361500", "02362000"],
        "v27_coverage_stage_ft": stages0,
        "v20_stage_bin_p75_all_stage_ft": stages1,
        "v31_upper_stage_ft": [4.,8.,np.nan],
        "data_status": ["completed"]*3,
    })


def gz(data: pd.DataFrame) -> bytes:
    return gzip.compress(data.to_csv(index=False).encode(),mtime=0)


def nested_zip(items: dict[str, bytes]) -> bytes:
    b=io.BytesIO()
    with zipfile.ZipFile(b,mode="w",compression=zipfile.ZIP_DEFLATED) as z:
        for k,v in items.items():z.writestr(k,v)
    return b.getvalue()


def small_fixture(tmp_path: Path) -> Path:
    basic=df(stages0=(4., 8., np.nan), stages1=(8.,np.nan,np.nan))
    original=basic[m.KEYS+["v27_coverage_stage_ft"]].copy()
    original["v27_coverage_status"]=["completed","completed","missing"]
    candidate=pd.DataFrame({
        "state":["ALABAMA"],"site_id":["02361000"],
        "candidate_type":[m.V20_TYPE], "stage_ft":[8.],
        "basis":["reference_free_V20_discrete_stage_bin"],
        "support_note":["4 unique supported stage bins"],
        "reference_free":[True]
    })
    ref=pd.DataFrame({
        "state":["ALABAMA"]*3,
        "site_id":["02361000","02361500","02362000"],
        "method":["v27_coverage_stage_ft"]*3,
        "stage_ft":[4.,8.,np.nan],
        "reference_ft":[6.,10.,12.],
        "signed_error_ft":[-2.,-2.,np.nan]
    })
    z27=nested_zip({m.FROZEN_V27_MEMBER:gz(original)})
    atlas=nested_zip({m.CANDIDATE_MEMBER:gz(candidate)})
    path=tmp_path/"small_fixture.zip"
    with zipfile.ZipFile(path,"w",compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr(m.BASE_MEMBER,gz(basic[m.KEYS+["v27_coverage_stage_ft","v31_upper_stage_ft","data_status"]]))
        z.writestr(m.NESTED_ATLAS_MEMBER,atlas)
        z.writestr(m.NESTED_V27_MEMBER,z27)
        z.writestr(m.EVAL_MEMBER,gz(ref))
    return path


def test_weighted_fusion_and_abstention():
    d=m.build_predictions(df())
    assert d.v33_consensus_stage_ft.iloc[0]==5.0
    assert d.v33_consensus_stage_ft.iloc[1]==8.0
    assert np.isnan(d.v33_consensus_stage_ft.iloc[2])
    assert d.v33_stage_status.tolist()==[
        "frozen_75_25_consensus", "v27_fallback_missing_v20", "abstain_missing_v27"]


def test_no_noaa_dependency_in_prediction():
    d=df()
    d["noaa_action_stage_ft"]=123.0
    with pytest.raises(ValueError,match="leakage"):
        m.forbid_label_columns(d,"test")
    assert "reference_ft" not in m.build_predictions(df()).columns


def test_station_id_leading_zeros_are_preserved():
    d=df()
    m.check_keys(d,"fixture")
    assert d.site_id.iloc[0]=="02361000"
    d.loc[1,"site_id"]="2361500"
    m.check_keys(d,"fixture")
    d.loc[2,"site_id"]=d.loc[1,"site_id"]
    with pytest.raises(ValueError,match="duplicate"):
        m.check_keys(d,"fixture")


def test_numeric_stage_rejects_corrupt_nonfinite():
    d=df()
    d["v27_coverage_stage_ft"] = d["v27_coverage_stage_ft"].astype(object)
    d.loc[0,"v27_coverage_stage_ft"]="abc"
    with pytest.raises(ValueError,match="malformed"):
        m.numeric_stage(d,"v27_coverage_stage_ft","fixture")
    d.loc[0,"v27_coverage_stage_ft"]="inf"
    with pytest.raises(ValueError,match="malformed"):
        m.numeric_stage(d,"v27_coverage_stage_ft","fixture")


def test_error_bins_boundaries_and_missing():
    vals=[-5.01,-5.0,-4.99,-0.01,0,0.01,5,5.01,np.nan]
    expected=["below_minus5","preferred_minus5_to_zero","preferred_minus5_to_zero",
              "preferred_minus5_to_zero","exact_zero","positive_zero_to_plus5",
              "positive_zero_to_plus5","above_plus5","missing"]
    assert list(map(m.classify_error,vals))==expected


def test_predict_does_not_load_references(tmp_path,monkeypatch):
    source=small_fixture(tmp_path)
    def exploding_reference(*args,**kwargs):
        raise AssertionError("NOAA references must never be read by prediction")
    monkeypatch.setattr(m,"get_reference",exploding_reference)
    out=tmp_path/"out"
    p=m.predict(source,out,"compatible")
    assert p["noaa_used"] is False
    saved=m.load_saved_csv_gz(out/"REFERENCE_FREE"/"01_station_candidates.csv.gz")
    assert len(saved)==3
    assert saved.v33_consensus_stage_ft.iloc[0]==5.0


def test_full_synthetic_pipeline_and_pack(tmp_path):
    source=small_fixture(tmp_path)
    out=tmp_path/"result"
    m.predict(source,out,"compatible")
    e=m.evaluate(source,out,"compatible",reps=100)
    m.verify(source,out,"compatible")
    assert e["strict_cohort_stations"]==3
    summ=pd.read_csv(out/"EVALUATION_ONLY"/"03_signed_error_summary.csv")
    fused=summ.set_index("method").loc["v33_consensus_stage_ft"]
    assert int(fused.valid)==2
    assert int(fused.missing)==1
    assert int(fused.preferred_minus5_to_zero)==2
    target=tmp_path/"results.zip"
    m.package(source,out,target,"compatible")
    with zipfile.ZipFile(target) as z:
        assert z.testzip() is None
        names=z.namelist()
        assert "REFERENCE_FREE/01_station_candidates.csv.gz" in names
        assert "EVALUATION_ONLY/03_signed_error_summary.csv" in names
        assert "FIGURES/01_full_signed_error_histograms.png" in names
    assert target.stat().st_size>1000


def test_mismatched_prediction_signature_stops_evaluation(tmp_path):
    source=small_fixture(tmp_path)
    out=tmp_path/"result"
    m.predict(source,out,"compatible")
    pred=out/"REFERENCE_FREE"/"01_station_candidates.csv.gz"
    p=m.load_saved_csv_gz(pred)
    p.loc[0,"v33_consensus_stage_ft"]=10.0
    m.save_csv_gz(p,pred)
    with pytest.raises(ValueError,match="changed after NOAA-free"):
        m.evaluate(source,out,"compatible",reps=100)


def test_missing_or_changed_source_rejected(tmp_path):
    fixture=small_fixture(tmp_path)
    with pytest.raises(ValueError,match="Frozen source SHA256 mismatch"):
        m.ensure_source(fixture,"frozen")
    assert len(m.ensure_source(fixture,"compatible"))==64


def test_synthetic_histogram_counts_complete():
    d=pd.DataFrame({"method":["v27_coverage_stage_ft"]*5,
                    "signed_error_ft":[-5.,-1.2,0.,5.,np.nan]})
    h=m.histogram_1ft(d)
    assert int(h.station_count.sum())==4


def test_change_type_and_noaa_free_source_provenance(tmp_path):
    source=small_fixture(tmp_path)
    d,meta=m.load_noaa_free_sources(source,"compatible")
    assert "EVALUATION_ONLY" not in " ".join(meta["source_reference_free_members"])
    assert d.v20_source_basis.iloc[0]=="reference_free_V20_discrete_stage_bin"


@pytest.mark.skipif(not Path("tmp_work/e03_v31_NATIONAL_REUSABLE_RESULTS_WITH_SIGNED.zip").exists(),
                    reason="full archival input ZIP not installed in tmp_work")
def test_actual_archive_na_free_metadata():
    source=Path("tmp_work/e03_v31_NATIONAL_REUSABLE_RESULTS_WITH_SIGNED.zip")
    d,meta=m.load_noaa_free_sources(source,"frozen")
    assert len(d)==3717
    assert meta["v20_p75_candidate_stations"]==3523
    assert int(m.build_predictions(d).v33_consensus_stage_ft.notna().sum())==3620
