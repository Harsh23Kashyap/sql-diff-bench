"""Portable byte checks for site assembly; this does not rerun the study."""
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for name in ('freeze','first-output-manifest'):
    manifest=json.loads((ROOT/'results'/(name+'.json')).read_text())
    for path,digest in manifest['files'].items():
        assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest,path
for name in ('validation','reproduction'):
    assert json.loads((ROOT/'results'/(name+'.json')).read_text())['passed']
print('Scientific input and first-output byte seals match; no experiment execution claimed.')
