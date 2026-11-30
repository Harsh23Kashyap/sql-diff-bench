"""Check source identity, cohort derivation and schema declarations without query evaluation."""
import hashlib
import json
from pathlib import Path
import sqlite3

ROOT=Path(__file__).resolve().parents[1]
def sha(body):return hashlib.sha256(body).hexdigest()
manifest=json.loads((ROOT/'data/input-manifest.json').read_text())
for row in manifest['files']:
    assert sha((ROOT/'sources/SQLDriller'/row['path']).read_bytes())==row['sha256'],row['path']
cohort=json.loads((ROOT/'data/cohort.json').read_text());controls=json.loads((ROOT/'data/controls.json').read_text());schemas=json.loads((ROOT/'data/schemas.json').read_text())
assert len(cohort)==455 and len({row['id'] for row in cohort})==455 and len(controls)==64 and len(schemas)==20
expected=[];expected_controls=[]
for benchmark in ('spider','bird'):
    raw=json.loads((ROOT/f'sources/SQLDriller/data/{benchmark}/opt/train_sampled_all.json').read_text())
    names=sorted({row['db_id'] for row in raw},key=lambda name:sha(('sql-diff-bench-v1/'+benchmark+'/'+name).encode()))
    split={name:'development' if i<5 else 'test' for i,name in enumerate(names)}
    for row in raw:
        if row['fixed'] is None:continue
        identity=benchmark+'/'+str(row['id'])+'/'+row['db_id']+'/'+sha(row['original'].encode())+'/'+sha(row['fixed'].encode())
        expected.append({'id':benchmark+'-'+str(row['id']),'identity':identity,'benchmark':benchmark,'publisher_id':row['id'],
                         'schema':benchmark+'/'+row['db_id'],'split':split[row['db_id']],'question':row['question'],
                         'original':row['original'],'corrected':row['fixed'],'source_difficulty':row['difficulty'],'source_note':row['note']})
    picked=sorted(raw,key=lambda row:sha(('sql-diff-bench-v1/control/'+benchmark+'/'+str(row['id'])+'/'+row['original']).encode()))[:32]
    for row in picked:
        original=row['original'].strip().removesuffix(';').strip()
        expected_controls.append({'id':'control-'+benchmark+'-'+str(row['id']),'identity':'control/'+benchmark+'/'+str(row['id']),
            'benchmark':benchmark,'schema':benchmark+'/'+row['db_id'],'split':split[row['db_id']],
            'original':original,'corrected':'SELECT * FROM ('+original+') AS review_control'})
assert cohort==expected and controls==expected_controls
for key,schema in schemas.items():
    source=ROOT/f"sources/SQLDriller/data/{schema['benchmark']}/db/{schema['name']}/{schema['name']}.sqlite"
    assert sha(source.read_bytes())==schema['source_sha256']
    c=sqlite3.connect(source.resolve().as_uri()+'?mode=ro',uri=True)
    statements=[row[0] for row in c.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' ORDER BY CASE type WHEN 'table' THEN 0 WHEN 'index' THEN 1 WHEN 'view' THEN 2 ELSE 3 END,name")]
    assert schema['schema_sql']==';\n'.join(statement.rstrip(';') for statement in statements)+';'
    for table in schema['tables']:
        quoted='"'+table['name'].replace('"','""')+'"'
        assert [list(row) for row in c.execute('PRAGMA table_info('+quoted+')')]==table['columns']
        assert [list(row) for row in c.execute('PRAGMA foreign_key_list('+quoted+')')]==table['foreign_keys']
        assert c.execute('SELECT COUNT(*) FROM '+quoted).fetchone()[0]==0
    c.close()
print('Verified455pairs,64controls,20unchangedsource schemas and44asset hashes; no pair outputs evaluated')
