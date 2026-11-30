"""Fetch only the pinned helper and annotation inputs needed for reproduction."""
import hashlib
import json
from pathlib import Path
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
source=json.loads((ROOT/'data/native-source-manifest.json').read_text())
inputs=json.loads((ROOT/'data/annotation-input-manifest.json').read_text())
needed={'third_party/ce_gen/utils/exec_eval.py','python_scripts/sql_error_rate.py'}
rows=[row for row in source['files'] if row['path'] in needed]
rows.extend(row for row in inputs['files'] if row['path'].endswith('train_sampled_all.json'))
assert len(rows)==4
for row in rows:
    path=ROOT/'sources/SQLDriller'/row['path']
    if path.exists():body=path.read_bytes()
    else:
        with urllib.request.urlopen(row['url'],timeout=60) as response:body=response.read()
    if hashlib.sha256(body).hexdigest()!=row['sha256']:raise ValueError('Source identity mismatch: '+row['path'])
    if not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as stream:stream.write(body)
print('Verified four pinned helper/annotation files; no provider or solver driver executed')
