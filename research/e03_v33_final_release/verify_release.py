#!/usr/bin/env python3
"""Verify frozen V33 archive and final source/decision; research-only."""
from __future__ import annotations
import argparse, gzip, hashlib, io, json, sys, zipfile
from pathlib import Path
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'scripts'))
from e03_v33_conservative_consensus import (build_predictions,check_keys,stage_equal)
SOURCE=HERE/'scripts/e03_v33_conservative_consensus.py'
META=HERE/'docs/FROZEN_PROVENANCE.json'

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for x in iter(lambda:f.read(1024*1024),b''):h.update(x)
    return h.hexdigest()

def verify_source():
    info=json.loads(META.read_text())
    assert sha(SOURCE)==info['source_file_sha256'], 'Original V33 source changed'
    print('V33_RELEASE_SOURCE_SHA_OK',sha(SOURCE))

def verify_national_archive(path:Path):
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:raise ValueError('National ZIP corruption')
        with gzip.GzipFile(fileobj=io.BytesIO(z.read('REFERENCE_FREE/01_station_candidates.csv.gz'))) as f:
            rows=pd.read_csv(f,dtype={'site_id':'string'},low_memory=False)
        check_keys(rows,'national V33 predictions')
        if len(rows)!=3717:raise ValueError(f'Unexpected national count: {len(rows)}')
        expected=build_predictions(rows).v33_consensus_stage_ft
        if not stage_equal(expected,rows.v33_consensus_stage_ft).all():
            raise ValueError('Archived V33 stage differs from frozen formula')
        statuses=rows.v33_stage_status.value_counts()
        if statuses.get('abstain_missing_v27',0)!=97:raise ValueError('Incorrect original abstention count')
        print('V33_RELEASE_ARCHIVE_REGRESSION_OK',len(rows),'predictions',int(rows.v33_consensus_stage_ft.notna().sum()),'valid')

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--national-results-zip',type=Path)
    a=p.parse_args()
    verify_source()
    if a.national_results_zip:
        verify_national_archive(a.national_results_zip)
    print('V33_FINAL_RELEASE_VERIFIED')
if __name__=='__main__':main()
