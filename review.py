"""Lossless, source-verified SQL comparisons and local bounded replay."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import experiment
import witness

ROOT=Path(__file__).resolve().parent


def cell(value):
    if value is None:return {'type':'null'}
    if type(value) is int:return {'type':'integer','value':str(value)}
    if type(value) is float:return {'type':'real','value':repr(value)}
    if isinstance(value,str):return {'type':'text','value':value}
    if isinstance(value,dict) and set(value)=={'blob_hex'}:return {'type':'blob','value':value['blob_hex']}
    raise ValueError('Unsupported review cell')


def outcome(value):
    result=dict(value)
    if 'rows' in result:result['rows']=[[cell(value) for value in row] for row in result['rows']]
    return result


def build(pair,schema,record,context,arm,replicate,index):
    if arm not in ('uniform','scheduled') or type(replicate) is not int or not 0<=replicate<8 or type(index) is not int or not 0<=index<16:
        raise ValueError('Outside registered comparison identity')
    if record['id']!=pair['id'] or record['identity']!=pair['identity']:
        raise ValueError('Saved pair identity mismatch')
    selected=record['arms'][arm][replicate][index]
    if selected['status']!='executed':raise ValueError('This attempt has no integrity-valid database to export')
    tables=[{'name':table['name'],'columns':[column[1] for column in table['columns']],
             'rows':[[cell(value) for value in row] for row in selected['rows'][table['name']]]}
            for table in schema['tables']]
    return {'schema':'sql-diff-bench-review-v1','provenance':context,'case_id':pair['id'],
            'source_kind':'equivalent_control' if pair['id'].startswith('control-') else 'author_corrected_pair',
            'schema_key':pair['schema'],'split':pair['split'],'question':pair.get('question'),
            'arm':arm,'replicate':replicate,'attempt':index,'seed':str(selected['seed']),
            'shape':selected['shape'],'schema_sql':schema['schema_sql'],
            'queries':{'original':pair['original'],'corrected':pair['corrected']},
            'tables':tables,'observed':{'original':outcome(selected['original']),'corrected':outcome(selected['corrected'])},
            'discovered':selected['discovered'],
            'scope':'A saved comparison on synthetic tables under declared SQLite constraints. It does not establish the intended natural-language interpretation or universal equivalence.',
            'data_license':'https://creativecommons.org/licenses/by-sa/4.0/'}


def verify(value,pair,schema,record,context):
    if not isinstance(value,dict):raise ValueError('Review must be a JSON object')
    try:expected=build(pair,schema,record,context,value['arm'],value['replicate'],value['attempt'])
    except (KeyError,TypeError,IndexError) as error:raise ValueError('Missing comparison identity') from error
    if value!=expected:raise ValueError('Review differs from the exact saved comparison')
    return expected


def load(case_id):
    pairs=json.loads((ROOT/'data/cohort.json').read_text())+json.loads((ROOT/'data/controls.json').read_text())
    pair=next((row for row in pairs if row['id']==case_id),None)
    if pair is None:raise ValueError('Unknown registered case')
    schema=json.loads((ROOT/'data/schemas.json').read_text())[pair['schema']]
    body=(ROOT/'results/attempts'/(case_id+'.json.gz')).read_bytes()
    record=json.loads(gzip.decompress(body))
    context={'freeze_sha256':hashlib.sha256((ROOT/'results/freeze.json').read_bytes()).hexdigest(),
             'summary_sha256':hashlib.sha256((ROOT/'results/summary.json').read_bytes()).hexdigest(),
             'record_sha256':hashlib.sha256(body).hexdigest()}
    return pair,schema,record,context


def main():
    parser=argparse.ArgumentParser()
    commands=parser.add_subparsers(dest='command',required=True)
    export=commands.add_parser('export');export.add_argument('case_id');export.add_argument('arm',choices=['uniform','scheduled']);export.add_argument('replicate',type=int);export.add_argument('attempt',type=int);export.add_argument('output',type=Path)
    check=commands.add_parser('check');check.add_argument('manifest',type=Path);check.add_argument('--replay',action='store_true')
    args=parser.parse_args()
    if args.command=='export':
        value=build(*load(args.case_id),args.arm,args.replicate,args.attempt)
        with args.output.open('x') as stream:json.dump(value,stream,indent=2,ensure_ascii=False);stream.write('\n')
        print('Exported saved comparison:',args.output);return
    value=json.loads(args.manifest.read_text());pair,schema,record,context=load(value['case_id'])
    verify(value,pair,schema,record,context)
    report={'source_verified':True,'case_id':pair['id'],'saved_discovered':value['discovered'],'model_calls':0}
    if args.replay:
        experiment.verify_freeze()
        selected=record['arms'][value['arm']][value['replicate']][value['attempt']]
        connection=witness.create_database(schema,selected['rows'])
        try:a,b=witness.query(connection,pair['original']),witness.query(connection,pair['corrected'])
        finally:connection.close()
        report['fresh_discovered']=witness.differs(a,b)
        report['fresh_outcomes_equal']=(a==selected['original'] and b==selected['corrected'])
        if not report['fresh_outcomes_equal']:raise RuntimeError('Fresh replay differs; saved evidence remains unchanged')
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
