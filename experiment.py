"""Run the sealed attempt budget and summarize source-bound witness records."""
from collections import Counter,defaultdict
from fractions import Fraction
import datetime
import gzip
import hashlib
import json
from pathlib import Path
import random
import sqlite3
import sys
import time
import witness

ROOT=Path(__file__).resolve().parent
BUDGETS=(1,2,4,8,16)
ARMS=('uniform','scheduled')

def verify_freeze():
    value=json.loads((ROOT/'results/freeze.json').read_text())
    assert value['python_version']==sys.version and value['sqlite_version']==sqlite3.sqlite_version
    for name,digest in value['files'].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:raise ValueError('Frozen input changed: '+name)
    return value


def save(path,value):
    body=json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as stream:stream.write(gzip.compress(body,mtime=0))


def empty_baseline(schema,pair):
    if schema['foreign_key_preflight']['status']!='checked':
        return {'status':'unsupported_schema','discovered':False,'query_calls':0}
    try:connection=witness.create_database(schema,{table['name']:[] for table in schema['tables']})
    except (sqlite3.Error,ValueError) as error:
        return {'status':'invalid_database','message':str(error),'discovered':False,'query_calls':0}
    try:a=witness.query(connection,pair['original']);b=witness.query(connection,pair['corrected'])
    finally:connection.close()
    return {'status':'executed','original':a,'corrected':b,'discovered':witness.differs(a,b),'query_calls':2}


def run_case(pair,schema):
    return {'id':pair['id'],'schema':pair['schema'],'split':pair['split'],'identity':pair['identity'],
            'empty_baseline':empty_baseline(schema,pair),
            'arms':{arm:[[witness.attempt(schema,pair,arm,replicate,index) for index in range(16)]
                         for replicate in range(8)] for arm in ARMS}}


def compact(record):
    def attempt(row):
        result={key:row[key] for key in ('status','attempt','query_calls','discovered','row_count') if key in row}
        for key in ('original','corrected'):
            if key in row:result[key]={'status':row[key]['status']}
        return result
    return {**{key:record[key] for key in ('id','schema','split','identity')},
            'empty_baseline':{key:record['empty_baseline'][key] for key in ('status','discovered')},
            'arms':{arm:[[attempt(row) for row in trial] for trial in record['arms'][arm]] for arm in ARMS}}


def fraction_for(record,arm,budget=16):
    return Fraction(sum(any(row['discovered'] for row in replicate[:budget]) for replicate in record['arms'][arm]),8)


def matched_prefix(record):
    differences=[];budgets=[]
    for uniform,scheduled in zip(record['arms']['uniform'],record['arms']['scheduled']):
        complete=[[row for row in trial if row['status']=='executed' and row['original']['status']=='ok' and row['corrected']['status']=='ok'] for trial in (uniform,scheduled)]
        budget=min(map(len,complete));budgets.append(budget)
        differences.append(int(any(row['discovered'] for row in complete[1][:budget]))-int(any(row['discovered'] for row in complete[0][:budget])))
    return Fraction(sum(differences),8),Fraction(sum(budgets),8)


def interval(schema_effects):
    rng=random.Random(2902);boot=[]
    for _ in range(10000):
        value=0.0
        for benchmark in ('spider','bird'):
            values=[float(effect) for schema,effect in sorted(schema_effects.items()) if schema.startswith(benchmark+'/')]
            assert len(values)==5
            value+=sum(rng.choice(values) for _ in range(5))/10
        boot.append(value*100)
    boot.sort()
    def percentile(p):
        position=(len(boot)-1)*p;low=int(position);high=min(low+1,len(boot)-1)
        return boot[low]+(position-low)*(boot[high]-boot[low])
    return [percentile(.025),percentile(.975)]


def summarize(records,controls):
    groups=defaultdict(list)
    for record in records:groups[record['schema']].append(record)
    schema_rows={};effects={};supported_effects={};matched_effects={};matched_budgets={};totals={arm:Counter() for arm in ARMS};sizes={arm:[] for arm in ARMS}
    for name,cases in sorted(groups.items()):
        row={'pairs':len(cases),'split':cases[0]['split'],'arms':{},'empty_baseline_discovered':sum(case['empty_baseline']['discovered'] for case in cases)}
        for arm in ARMS:
            curves={str(budget):float(sum((fraction_for(case,arm,budget) for case in cases),Fraction())/len(cases)) for budget in BUDGETS}
            row['arms'][arm]={'discovery':curves['16'],'budget_curve':curves}
            for case in cases:
                for replicate in case['arms'][arm]:
                    for attempt in replicate:
                        totals[arm]['attempts']+=1;totals[arm][attempt['status']]+=1
                        totals[arm]['query_calls']+=attempt['query_calls']
                        if attempt['discovered'] and 'row_count' in attempt:sizes[arm].append(attempt['row_count'])
                        if attempt['status']=='executed':
                            totals[arm]['completed_query_pairs']+=int(attempt['original']['status']=='ok' and attempt['corrected']['status']=='ok')
        if row['split']=='test':
            effects[name]=sum((fraction_for(case,'scheduled')-fraction_for(case,'uniform') for case in cases),Fraction())/len(cases)
            if any(case['empty_baseline'].get('status')!='unsupported_schema' for case in cases):supported_effects[name]=effects[name]
            matched_effects[name]=sum((matched_prefix(case)[0] for case in cases),Fraction())/len(cases)
            matched_budgets[name]=sum((matched_prefix(case)[1] for case in cases),Fraction())/len(cases)
        schema_rows[name]=row
    assert len(effects)==10
    point=sum(effects.values(),Fraction())/10
    bounds=interval(effects)
    control_failures=[];evaluated=0;control_attempts=0;evaluated_cases=0
    for case in controls:
        case_evaluated=False
        for arm in ARMS:
            for replicate in case['arms'][arm]:
                for attempt in replicate:
                    control_attempts+=1
                    if attempt['status']=='executed' and attempt['original']['status']=='ok' and attempt['corrected']['status']=='ok':
                        evaluated+=1;case_evaluated=True
                    if attempt['discovered']:control_failures.append({'id':case['id'],'arm':arm,'attempt':attempt['attempt']})
        evaluated_cases+=int(case_evaluated)
    return {'pairs':len(records),'schemas':schema_rows,'attempt_totals':{arm:dict(value) for arm,value in totals.items()},
            'witness_size':{arm:{'witness_attempts':len(values),'minimum_rows':min(values) if values else None,
                                'mean_rows':sum(values)/len(values) if values else None} for arm,values in sizes.items()},
            'controls':{'pairs':len(controls),'attempts':control_attempts,'evaluated_cases':evaluated_cases,'evaluated_attempts':evaluated,'false_witnesses':control_failures},
            'primary':{'effect_pp':float(point*100),'ci95_pp':bounds,'test_schemas':10,
                       'draws':10000,'seed':2902,'registered_improvement_met':bool(point>=Fraction(5,100) and bounds[0]>0 and not control_failures and evaluated_cases>=48),
                       'scope':'Paired schema-macro discovery gain on held-out schemas; unsupported cases retained as zero.'},
            'secondary_supported_schemas':{'test_schemas':len(supported_effects),
                'test_pairs':sum(len(groups[name]) for name in supported_effects),
                'effect_pp':float(sum(supported_effects.values(),Fraction())/len(supported_effects)*100) if supported_effects else None,
                'scope':'Equal weight per supported test schema; source-unsupported schemas excluded only from this secondary analysis.'},
            'secondary_matched_queries':{'effect_pp':float(sum(matched_effects.values(),Fraction())/10*100),
                'mean_completed_pairs_per_arm':float(sum(matched_budgets.values(),Fraction())/10),
                'scope':'Within each replicate compare prefixes of the same number of completed query pairs, capped by the smaller available count within16attempts; zero common pairs contribute zero. Secondary, not the primary budget.'}}


def main():
    verify_freeze();started=time.monotonic()
    cohort=json.loads((ROOT/'data/cohort.json').read_text());controls=json.loads((ROOT/'data/controls.json').read_text())
    schemas=json.loads((ROOT/'data/schemas.json').read_text())
    records=[];control_records=[]
    for category,pairs,destination in [('pairs',cohort,records),('controls',controls,control_records)]:
        for index,pair in enumerate(pairs):
            path=ROOT/'results/attempts'/(pair['id']+'.json.gz')
            if path.exists():
                record=json.loads(gzip.decompress(path.read_bytes()))
                if record['identity']!=pair['identity']:raise ValueError('Existing attempt identity mismatch')
            else:
                record=run_case(pair,schemas[pair['schema']]);save(path,record)
            destination.append(compact(record))
            print(category,index+1,'/',len(pairs),flush=True)
    result=summarize(records,control_records)
    with (ROOT/'results/summary.json').open('x') as stream:json.dump(result,stream,indent=2);stream.write('\n')
    with (ROOT/'results/execution.json').open('x') as stream:
        json.dump({'recorded':datetime.datetime.now(datetime.timezone.utc).isoformat(),'seconds':time.monotonic()-started,'cases':len(cohort)+len(controls)},stream,indent=2);stream.write('\n')


if __name__=='__main__':main()
