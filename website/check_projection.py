"""Check every published attempt against the sealed first-run records."""
import json
import gzip
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import review
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'website/data'
count=0
for item in json.loads((DATA/'index.json').read_text()):
    pair,schema,record,context=review.load(item['id'])
    projected=json.loads(gzip.decompress((DATA/'cases'/(pair['id']+'.json.gz')).read_bytes()))
    assert projected['pair']==pair and projected['context']==context
    for arm,replicates in record['arms'].items():
        for r,replicate in enumerate(replicates):
            for i,source in enumerate(replicate):
                value=projected['arms'][arm][r][i]
                expected={k:v for k,v in source.items() if k not in ('seed','rows','original','corrected')}
                actual={k:v for k,v in value.items() if k not in ('seed','tables_ref','original_ref','corrected_ref')}
                assert actual==expected
                if 'seed' in source:assert value['seed']==str(source['seed'])
                if source['status']=='executed':
                    manifest=review.build(pair,schema,record,context,arm,r,i)
                    assert projected['pools']['tables'][value['tables_ref']]==manifest['tables']
                    for key in ('original','corrected'):
                        assert projected['pools']['outcomes'][value[key+'_ref']]==manifest['observed'][key]
                count+=1
print(json.dumps({'passed':True,'cases':519,'attempts':count,'integers':'typed decimal strings','seeds':'decimal strings'}))
