#!/usr/bin/env python3
"""Self-contained checks for committed NATIONAL summary evidence (no private sources needed)."""
from pathlib import Path
import json
import hashlib
import pandas as pd

ROOT=Path(__file__).resolve().parent

def verify():
    coverage=pd.read_csv(ROOT/'evidence/REFERENCE_FREE/01_method_coverage.csv')
    bottleneck=pd.read_csv(ROOT/'evidence/REFERENCE_FREE/02_recurrence_bottleneck.csv')
    error=pd.read_csv(ROOT/'evidence/EVALUATION_ONLY/01_full_signed_error_counts.csv')
    grade=pd.read_csv(ROOT/'evidence/REFERENCE_FREE/04_v33_source_only_winner_proximity_grades.csv')
    if coverage.groupby(['band','method']).stations.sum().ne(3717).any():
        raise AssertionError('Coverage incomplete')
    for band,expected in [('all_0_100',(3190,3089,3044,980,2064)),
                          ('upper75_25_100',(2927,2055,1929,187,1742))]:
        b=bottleneck[bottleneck.band==band].iloc[0]
        values=tuple(int(b[c]) for c in ('first_supported','second_supported','both_independently_supported',
                                       'exact_joint_supported','both_independent_but_no_joint'))
        if values!=expected:raise AssertionError(f'Incorrect recurrence bottleneck: {band} {values}')
        if int(coverage.query('band == @band and method == "joint_exact" and prediction_status == "supported"').stations.iloc[0]) != expected[3]:
            raise AssertionError('Exact joint counts inconsistent')
        if int(grade.query('band == @band').stations.sum())!=3717:
            raise AssertionError('Source-only grade coverage mismatch')
    for band,method,pref,within,missing in [('benchmark','v33_consensus_stage_ft',2105,2583,43),
                                             ('benchmark','v27_coverage_stage_ft',2089,2535,43),
                                             ('all_0_100','joint_exact',496,514,2276),
                                             ('upper75_25_100','joint_exact',126,146,2999)]:
        r=error[(error.band==band)&(error.method==method)]
        if len(r)!=1:raise AssertionError(f'Missing evaluation summary: {band}/{method}')
        r=r.iloc[0]
        if (int(r.preferred_minus5_to_zero),int(r.within_plusminus5),int(r.missing))!=(pref,within,missing):
            raise AssertionError(f'Unexpected evaluation counts: {band}/{method}')
        if int(r.valid)+int(r.missing)!=3163:raise AssertionError('Evaluation population mismatch')
    if coverage.columns.str.contains('noaa|action_stage|signed_error',case=False).any():
        raise AssertionError('Reference leakage in source-only coverage')
    provenance=json.loads((ROOT/'docs/PROVENANCE.json').read_text())
    for rel,expected in provenance['committed_file_sha256'].items():
        current=hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()
        if current!=expected:raise AssertionError(f'Committed source changed unexpectedly: {rel}')
    print('E03_ALIGNMENT_COMMIT_EVIDENCE_VERIFIED 3717 stations 3163 strict cohort; frozen source hashes match')

if __name__=='__main__':verify()
