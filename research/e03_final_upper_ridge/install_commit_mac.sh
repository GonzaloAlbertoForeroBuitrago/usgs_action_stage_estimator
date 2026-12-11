#!/usr/bin/env bash
set -euo pipefail
cd "$HOME/Documents/usgs_mrms_research/usgs_action_stage_estimator"
SOURCE=tmp_work/E03_FINAL_UPPER_RIDGE_R1
DEST=research/e03_final_upper_ridge
python - "$SOURCE" "$DEST" <<'PY'
from pathlib import Path
import sys,hashlib
src,dest=map(Path,sys.argv[1:])
if not src.is_dir():raise SystemExit(f'Missing package directory {src}')
files=[p for p in src.rglob('*') if p.is_file() and not '__pycache__' in p.parts and p.suffix not in ('.pyc',)]
conflicts=[]
for p in files:
    rel=p.relative_to(src); target=dest/rel
    if target.exists() and target.read_bytes()!=p.read_bytes():conflicts.append(str(target))
if conflicts: raise SystemExit('Refusing to overwrite differing files: '+repr(conflicts[:6]))
for p in files:
    target=dest/p.relative_to(src);target.parent.mkdir(parents=True,exist_ok=True)
    if not target.exists():target.write_bytes(p.read_bytes())
print('E03_FINAL_RESEARCH_CHECKPOINT_INSTALLED',len(files),'nonconflicting files')
PY
python -m pytest -q "$DEST/tests/test_final_upper_ridge.py"
echo 'Review, then commit manually (stages ONLY this directory):'
echo '  git add research/e03_final_upper_ridge'
echo '  git diff --cached --stat'
echo '  git commit -m "research(e03): finalize V33 after upper-ridge challenge"'
