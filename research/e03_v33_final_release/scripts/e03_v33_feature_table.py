#!/usr/bin/env python3
"""Feature-level V33 prediction, NOAA-free. Research-only.

Does not produce V27/V20 feature stages from raw USGS hydrographs. Input
features must have been derived by their independently validated pipelines.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import pandas as pd

from e03_v33_conservative_consensus import (
    VERSION, W_V27, W_V20, build_predictions, check_keys, numeric_stage,
    forbid_label_columns, save_csv_gz, save_json, sha256_file,
)

FIELDS = ['state', 'site_id', 'v27_coverage_stage_ft', 'v20_stage_bin_p75_all_stage_ft']
PROVENANCE_FIELDS = ['feature_source_id', 'v27_producer', 'v20_producer',
                     'noaa_used_in_stage_generation', 'same_stage_basis_verified', 'units']


def validate_provenance(info: dict) -> None:
    if not isinstance(info, dict):
        raise ValueError('Provenance must be a JSON object')
    missing = [x for x in PROVENANCE_FIELDS if x not in info]
    if missing:
        raise ValueError(f'Missing upstream provenance fields: {missing}')
    if info['noaa_used_in_stage_generation'] is not False:
        raise ValueError('Upstream features are not certified NOAA-free')
    if info['same_stage_basis_verified'] is not True:
        raise ValueError('V27 and V20 stage datum/basis compatibility not confirmed')
    if info['units'] != 'ft':
        raise ValueError('Only stage height in ft is supported')
    for key in ('feature_source_id','v27_producer','v20_producer'):
        if not isinstance(info[key], str) or not info[key].strip():
            raise ValueError(f'Provenance {key} must be a non-empty string')


def load_features(path: Path) -> pd.DataFrame:
    if not path.is_file():
        raise FileNotFoundError(f'NOAA-free feature table not found: {path}')
    df = pd.read_csv(path, compression='infer', dtype={'site_id': 'string'}, low_memory=False)
    if set(df.columns) != set(FIELDS) or len(df.columns) != len(FIELDS):
        raise ValueError(f'Expected exactly NOAA-free feature columns {FIELDS}; got {list(df.columns)}')
    forbid_label_columns(df, 'feature table')
    check_keys(df, 'feature table')
    for col in FIELDS[2:]:
        df[col] = numeric_stage(df, col, 'feature table')
    return df[FIELDS].sort_values(['state', 'site_id'], kind='stable').reset_index(drop=True)


def run(features: Path, provenance: Path, out: Path) -> dict:
    if not provenance.is_file():
        raise FileNotFoundError(f'Missing provenance JSON: {provenance}')
    info = json.loads(provenance.read_text(encoding='utf-8'))
    validate_provenance(info)
    data = load_features(features)
    predicted = build_predictions(data)
    check_keys(predicted, 'V33 feature-level predictions')
    forbid_label_columns(predicted, 'V33 feature-level predictions')
    prediction_path = out / 'REFERENCE_FREE' / '01_station_predictions.csv.gz'
    save_csv_gz(predicted, prediction_path)
    manifest = {
        'version': VERSION,
        'release_interface': 'V33-FEATURE-TABLE-R1',
        'research_only': True,
        'noaa_used_in_prediction': False,
        'full_usgs_to_v27_v20_pipeline_included': False,
        'upstream_claim_is_supplied_by_user': True,
        'formula': '0.75 * v27_coverage_stage_ft + 0.25 * v20_stage_bin_p75_all_stage_ft',
        'weights': {'v27': W_V27, 'v20': W_V20},
        'fallback': 'missing V20 -> V27; missing V27 -> abstain',
        'stations': int(len(predicted)),
        'status_counts': {str(k): int(v) for k,v in predicted.v33_stage_status.value_counts().items()},
        'feature_input_sha256': sha256_file(features),
        'provenance_input_sha256': sha256_file(provenance),
        'predictions_sha256': sha256_file(prediction_path),
        'upstream_feature_provenance': info,
        'output_path': str(prediction_path),
        'not_operational_or_bankfull_validated': True,
    }
    save_json(manifest, out / 'REFERENCE_FREE' / '00_prediction_manifest.json')
    print('V33_FEATURE_PREDICTION_OK', manifest['stations'], manifest['status_counts'])
    print('V33_FEATURE_RESULT', prediction_path)
    return manifest


def main(argv=None):
    p=argparse.ArgumentParser(description='V33 feature-level NOAA-free predictor (NOT raw P00 processor)')
    p.add_argument('--features', type=Path, required=True)
    p.add_argument('--provenance', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args=p.parse_args(argv)
    run(args.features, args.provenance, args.output)

if __name__=='__main__':
    main()
