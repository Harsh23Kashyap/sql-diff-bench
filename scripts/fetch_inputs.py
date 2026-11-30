"""Download pinned author assets for source-level input verification."""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import urllib.request
ROOT=Path(__file__).resolve().parents[1]
manifest=json.loads((ROOT/'data/input-manifest.json').read_text())
def fetch(row):
    path=ROOT/'sources/SQLDriller'/row['path']
    if path.exists():body=path.read_bytes()
    else:
        with urllib.request.urlopen(row['url'],timeout=60) as response:body=response.read()
    if hashlib.sha256(body).hexdigest()!=row['sha256']:raise ValueError('Input mismatch: '+row['path'])
    if not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as stream:stream.write(body)
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(fetch,manifest['files']))
print('All44pinned source inputs verified; no source drivers executed')
