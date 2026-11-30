"""Recount released author annotations; this does not rejudge natural-language intent."""
import ast
from collections import Counter
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent


def replay():
    source_manifest=json.loads((ROOT/'data/native-source-manifest.json').read_text())
    source_name='python_scripts/sql_error_rate.py'
    source=ROOT/'sources/SQLDriller'/source_name
    expected=next(row['sha256'] for row in source_manifest['files'] if row['path']==source_name)
    assert hashlib.sha256(source.read_bytes()).hexdigest()==expected
    tree=ast.parse(source.read_text())
    function=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='get_error_rates')
    namespace={'json':json}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[function],type_ignores=[])),str(source),'exec'),namespace)
    report={'scope':'Released annotation replay, not fresh SQLDriller inference, independent human adjudication or model retraining.',
            'native_source_sha256':expected,'datasets':{}}
    acquired=json.loads((ROOT/'data/annotation-input-manifest.json').read_text())
    paper={'spider':{'easy':(19,145),'medium':(84,220),'hard':(53,93),'extra':(27,42)},
           'bird':{'easy':(2,3),'medium':(119,298),'hard':(52,83),'extra':(99,116)}}
    for benchmark in ('spider','bird'):
        name=f'data/{benchmark}/opt/train_sampled_all.json'
        path=ROOT/'sources/SQLDriller'/name
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        assert digest==next(row['sha256'] for row in acquired['files'] if row['path']==name)
        rows=json.loads(path.read_text())
        assert len(rows)==500 and len({row['id'] for row in rows})==500
        totals=Counter(row['difficulty'] for row in rows)
        corrections=Counter(row['difficulty'] for row in rows if row['fixed'] is not None)
        schema_totals=Counter(row['db_id'] for row in rows)
        schema_corrections=Counter(row['db_id'] for row in rows if row['fixed'] is not None)
        native=namespace['get_error_rates'](str(path))
        assert native[0]==500 and native[1]==sum(corrections.values())
        assert native[2]==dict(schema_totals) and native[3]==dict(schema_corrections)
        assert native[5]==dict(totals) and native[6]==dict(corrections)
        matches={key:(corrections[key],totals[key])==counts for key,counts in paper[benchmark].items()}
        report['datasets'][benchmark]={'input_sha256':digest,'rows':500,'annotated_corrections':sum(corrections.values()),
            'correction_rate':sum(corrections.values())/500,'difficulty':{key:{'corrected':corrections[key],'total':totals[key]} for key in sorted(totals)},
            'schemas':{key:{'corrected':schema_corrections[key],'total':schema_totals[key]} for key in sorted(schema_totals)},
            'native_helper_matches':True,'paper_table1_counts_match':matches}
    report['passed']=all(all(row['paper_table1_counts_match'].values()) for row in report['datasets'].values())
    return report


if __name__=='__main__':
    value=replay()
    directory=ROOT/'results';directory.mkdir(exist_ok=True)
    with (directory/'annotation-replay.json').open('x') as stream:json.dump(value,stream,indent=2);stream.write('\n')
    print(json.dumps({'passed':value['passed'],'rows':1000,'scope':value['scope'],
                      'corrections':{key:row['annotated_corrections'] for key,row in value['datasets'].items()}},indent=2))
