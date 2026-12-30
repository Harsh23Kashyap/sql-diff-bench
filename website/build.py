"""Publish lossless typed projections without changing registered study files."""
import gzip
import hashlib
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import review

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'website/data'

def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,separators=(',',':'))+'\n')

def project(pair,schemas):
    pair,schema,record,context=review.load(pair['id'])
    pools={'tables':[],'outcomes':[]}
    indices={key:{} for key in pools}
    def intern(key,value):
        encoded=json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'))
        if encoded not in indices[key]:
            indices[key][encoded]=len(pools[key]);pools[key].append(value)
        return indices[key][encoded]
    arms={}
    for arm,replicates in record['arms'].items():
        arms[arm]=[]
        for replicate in replicates:
            attempts=[]
            for source in replicate:
                attempt={key:value for key,value in source.items() if key not in ('rows','original','corrected','seed')}
                if 'seed' in source:attempt['seed']=str(source['seed'])
                if 'rows' in source:
                    tables=[{'name':table['name'],'columns':[column[1] for column in table['columns']],
                             'rows':[[review.cell(value) for value in row] for row in source['rows'][table['name']]]}
                            for table in schema['tables']]
                    attempt['tables_ref']=intern('tables',tables)
                for key in ('original','corrected'):
                    if key in source:attempt[key+'_ref']=intern('outcomes',review.outcome(source[key]))
                attempts.append(attempt)
            arms[arm].append(attempts)
    return {'pair':pair,'context':context,'pools':pools,'arms':arms}

def main():
    review.experiment.verify_freeze()
    for name in ('validation','reproduction'):
        assert json.loads((ROOT/'results'/(name+'.json')).read_text())['passed']
    sealed=json.loads((ROOT/'results/first-output-manifest.json').read_text())
    for name,digest in sealed['files'].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest, name
    schemas=json.loads((ROOT/'data/schemas.json').read_text())
    pairs=json.loads((ROOT/'data/cohort.json').read_text())+json.loads((ROOT/'data/controls.json').read_text())
    for key,schema in schemas.items():write(OUT/'schemas'/(key.replace('/','--')+'.json'),schema)
    index=[]
    for pair in pairs:
        value=project(pair,schemas)
        body=(json.dumps(value,ensure_ascii=False,separators=(',',':'))+'\n').encode()
        target=OUT/'cases'/(pair['id']+'.json.gz')
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(gzip.compress(body,mtime=0))
        (OUT/'cases'/(pair['id']+'.json')).unlink(missing_ok=True)
        index.append({key:pair.get(key) for key in ('id','schema','split','question')})
    write(OUT/'index.json',index)
    summary=json.loads((ROOT/'results/summary.json').read_text())
    write(OUT/'summary.json',summary)
    
    write(OUT/'opening.json',review.build(*review.load('bird-8796'),'scheduled',0,12))
    print(json.dumps({'cases':len(index),'files':sum(p.is_file() for p in OUT.rglob('*')),'bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}))

def release():
    import shutil
    target=ROOT/'dist'
    if target.exists():shutil.rmtree(target)
    target.mkdir()
    for name in ('index.html','app.js','style.css','scratch-worker.js','BROWSER_NOTICES.md','favicon.svg'):
        shutil.copy2(ROOT/'website'/name,target/name)
    for name in ('data','fonts','vendor'):shutil.copytree(ROOT/'website'/name,target/name)
    page=(target/'index.html').read_text().replace('<!--EDITOR-->',(ROOT/'website/editor.html').read_text())
    page=page.replace('<link rel=\"stylesheet\" href=\"style.css\" />','<link rel=\"icon\" type=\"image/svg+xml\" href=\"favicon.svg\" />\n    <link rel=\"stylesheet\" href=\"style.css\" />')
    (target/'index.html').write_text(page)
    (target/'.nojekyll').touch()
    (target/'404.html').write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Page not found — SQL Diff Bench</title><h1>That page is not here.</h1><p><a href="./">Return to SQL Diff Bench</a></p></html>')

if __name__=='__main__':
    main()
    release()
