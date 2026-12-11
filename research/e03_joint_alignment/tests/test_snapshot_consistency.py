from pathlib import Path
import importlib.util

def test_compact_national_evidence_is_consistent_with_documented_counts():
    path=Path(__file__).resolve().parents[1]/'verify_snapshot.py'
    spec=importlib.util.spec_from_file_location('verify_alignment_checkpoint',path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.verify()
