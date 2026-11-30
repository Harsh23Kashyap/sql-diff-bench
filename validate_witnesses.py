"""Re-execute saved databases and reconstruct statistics without the producer modules."""
from collections import Counter,defaultdict
from fractions import Fraction
import gzip
import hashlib
import json
import math
from pathlib import Path
import random
import sqlite3
import sys

ROOT=Path(__file__).resolve().parent
ALLOWED=set('row_number rank dense_rank percent_rank cume_dist ntile lag lead first_value last_value nth_value abs avg char coalesce concat concat_ws count date datetime format glob group_concat hex if ifnull iif instr julianday length like likelihood likely lower ltrim max min nullif octet_length printf quote replace round rtrim sign strftime string_agg substr substring sum time timediff total trim typeof unicode unixepoch unlikely upper zeroblob'.split())


def build(schema,rows):
    assert set(rows)=={table['name'] for table in schema['tables']}
    c=sqlite3.connect(':memory:')
    try:
        c.executescript(schema['schema_sql']);c.execute('PRAGMA foreign_keys=ON');c.execute('BEGIN');c.execute('PRAGMA defer_foreign_keys=ON')
        for table in schema['tables']:
            name='"'+table['name'].replace('"','""')+'"'
            for row in rows[table['name']]:
                assert len(row)==len(table['columns']) and len(rows[table['name']])<=3
                c.execute('INSERT INTO '+name+' VALUES ('+','.join('?' for _ in row)+')',row)
        c.commit()
        assert c.execute('PRAGMA foreign_key_check').fetchall()==[]
        assert c.execute('PRAGMA integrity_check').fetchall()==[('ok',)]
        c.execute('PRAGMA query_only=ON')
        for kind,limit in [(sqlite3.SQLITE_LIMIT_LENGTH,262144),(sqlite3.SQLITE_LIMIT_SQL_LENGTH,65536),(sqlite3.SQLITE_LIMIT_COLUMN,128),(sqlite3.SQLITE_LIMIT_COMPOUND_SELECT,64),(sqlite3.SQLITE_LIMIT_EXPR_DEPTH,128),(sqlite3.SQLITE_LIMIT_VDBE_OP,50000)]:c.setlimit(kind,limit)
        return c
    except BaseException:c.close();raise


def run(c,sql):
    import re
    time_function=re.search(r'\b(date|datetime|time|strftime|julianday|unixepoch|timediff)\s*\(',sql,re.I)
    if time_function and (re.search(r"'now'|'localtime'|'utc'",sql,re.I) or re.search(r'\b(date|datetime|time|julianday|unixepoch)\s*\(\s*\)',sql,re.I)):
        return {'status':'query_error','error_type':'NondeterministicFunction'}
    steps=0
    def progress():
        nonlocal steps
        steps+=1
        return steps>5000
    def authorizer(action,a,b,database,trigger):
        if action in (sqlite3.SQLITE_SELECT,sqlite3.SQLITE_READ,getattr(sqlite3,'SQLITE_RECURSIVE',33)):return sqlite3.SQLITE_OK
        if action==sqlite3.SQLITE_FUNCTION and (b or '').lower() in ALLOWED:return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    c.set_authorizer(authorizer);c.set_progress_handler(progress,100)
    try:
        cursor=c.execute(sql);rows=cursor.fetchmany(2049)
        if len(rows)>2048:return {'status':'row_limit'}
        if any(isinstance(v,float) and not math.isfinite(v) for row in rows for v in row):return {'status':'nonfinite_output'}
        return {'status':'ok','columns':len(cursor.description or []),'rows':[[{'blob_hex':v.hex()} if isinstance(v,bytes) else v for v in row] for row in rows]}
    except sqlite3.Error as error:return {'status':'query_error','error_type':type(error).__name__}
    finally:c.set_authorizer(None);c.set_progress_handler(None,0)


def normalize(value):
    if value is None:return ('null',)
    if isinstance(value,str):return ('str',value)
    if isinstance(value,(int,float)):return ('numeric',Fraction(value))
    assert isinstance(value,dict) and set(value)=={'blob_hex'}
    return ('bytes',bytes.fromhex(value['blob_hex']))


def difference(a,b):
    if a['status']!='ok' or b['status']!='ok':return False
    return a['columns']!=b['columns'] or Counter(tuple(normalize(v) for v in row) for row in a['rows'])!=Counter(tuple(normalize(v) for v in row) for row in b['rows'])


def verify_attempt(attempt,pair,schema):
    if schema['foreign_key_preflight']['status']!='checked':
        assert attempt['status']=='unsupported_schema' and not attempt['discovered'] and attempt['query_calls']==0
        return
    assert attempt['row_count']==sum(len(rows) for rows in attempt['rows'].values())
    try:c=build(schema,attempt['rows'])
    except (sqlite3.Error,ValueError,AssertionError) as error:
        assert attempt['status']=='invalid_database' and attempt['query_calls']==0 and not attempt['discovered']
        return
    try:
        assert attempt['status']=='executed' and attempt['query_calls']==2
        a,b=run(c,pair['original']),run(c,pair['corrected'])
        for actual,saved in [(a,attempt['original']),(b,attempt['corrected'])]:
            for key,value in actual.items():assert saved[key]==value,(pair['id'],key)
        assert attempt['discovered']==difference(a,b)
    finally:c.close()


def fraction(record,arm,budget):
    return Fraction(sum(any(a['discovered'] for a in trial[:budget]) for trial in record['arms'][arm]),8)


def verify_summary(records,controls,saved):
    grouped=defaultdict(list)
    for record in records:grouped[record['schema']].append(record)
    effects={};supported={};matched_effects={};matched_budgets={};totals={arm:Counter() for arm in ('uniform','scheduled')};sizes={arm:[] for arm in ('uniform','scheduled')}
    assert saved['pairs']==len(records) and set(saved['schemas'])==set(grouped)
    for name,cases in grouped.items():
        row=saved['schemas'][name]
        assert row['pairs']==len(cases) and row['split']==cases[0]['split']
        assert row['empty_baseline_discovered']==sum(case['empty_baseline']['discovered'] for case in cases)
        for arm in ('uniform','scheduled'):
            curves={str(k):float(sum((fraction(case,arm,k) for case in cases),Fraction())/len(cases)) for k in (1,2,4,8,16)}
            assert row['arms'][arm]['budget_curve']==curves and row['arms'][arm]['discovery']==curves['16']
            for case in cases:
                for trial in case['arms'][arm]:
                    for attempt in trial:
                        totals[arm]['attempts']+=1;totals[arm][attempt['status']]+=1;totals[arm]['query_calls']+=attempt['query_calls']
                        if attempt['discovered'] and 'row_count' in attempt:sizes[arm].append(attempt['row_count'])
                        if attempt['status']=='executed':totals[arm]['completed_query_pairs']+=int(attempt['original']['status']=='ok' and attempt['corrected']['status']=='ok')
        if row['split']=='test':
            effects[name]=sum((fraction(case,'scheduled',16)-fraction(case,'uniform',16) for case in cases),Fraction())/len(cases)
            if any(case['empty_baseline'].get('status')!='unsupported_schema' for case in cases):supported[name]=effects[name]
            per_case=[];case_budgets=[]
            for case in cases:
                successes=0;number=0
                for i in range(8):
                    left=[a for a in case['arms']['uniform'][i] if a['status']=='executed' and a['original']['status']=='ok' and a['corrected']['status']=='ok']
                    right=[a for a in case['arms']['scheduled'][i] if a['status']=='executed' and a['original']['status']=='ok' and a['corrected']['status']=='ok']
                    n=min(len(left),len(right));number+=n
                    successes+=int(any(a['discovered'] for a in right[:n]))-int(any(a['discovered'] for a in left[:n]))
                per_case.append(Fraction(successes,8));case_budgets.append(Fraction(number,8))
            matched_effects[name]=sum(per_case,Fraction())/len(cases)
            matched_budgets[name]=sum(case_budgets,Fraction())/len(cases)
    assert saved['attempt_totals']=={arm:dict(counts) for arm,counts in totals.items()}
    assert saved['witness_size']=={arm:{'witness_attempts':len(values),'minimum_rows':min(values) if values else None,'mean_rows':sum(values)/len(values) if values else None} for arm,values in sizes.items()}
    observed_controls=[];evaluated=0;attempts=0;evaluated_cases=0
    for record in controls:
        case_evaluated=False
        for arm in ('uniform','scheduled'):
            for trial in record['arms'][arm]:
                for attempt in trial:
                    attempts+=1
                    if attempt['status']=='executed' and attempt['original']['status']=='ok' and attempt['corrected']['status']=='ok':
                        evaluated+=1;case_evaluated=True
                    if attempt['discovered']:observed_controls.append({'id':record['id'],'arm':arm,'attempt':attempt['attempt']})
        evaluated_cases+=int(case_evaluated)
    assert saved['controls']=={'pairs':len(controls),'attempts':attempts,'evaluated_cases':evaluated_cases,'evaluated_attempts':evaluated,'false_witnesses':observed_controls}
    assert len(effects)==10
    point=sum(effects.values(),Fraction())/10
    rng=random.Random(2902);draws=[]
    for _ in range(10000):
        total=0.0
        for benchmark in ('spider','bird'):
            values=[float(effect) for schema,effect in sorted(effects.items()) if schema.startswith(benchmark+'/')]
            assert len(values)==5
            total+=sum(values[rng.randrange(5)] for _ in range(5))/10
        draws.append(total*100)
    draws.sort();bounds=[]
    for quantile in (.025,.975):
        p=9999*quantile;i=int(p);bounds.append(draws[i]+(p-i)*(draws[min(i+1,9999)]-draws[i]))
    primary=saved['primary']
    assert primary['effect_pp']==float(point*100) and primary['ci95_pp']==bounds
    assert primary['registered_improvement_met']==bool(point>=Fraction(5,100) and bounds[0]>0 and not observed_controls and evaluated_cases>=48)
    assert primary['test_schemas']==10 and primary['draws']==10000 and primary['seed']==2902
    assert saved['secondary_matched_queries']['effect_pp']==float(sum(matched_effects.values(),Fraction())/10*100)
    assert saved['secondary_matched_queries']['mean_completed_pairs_per_arm']==float(sum(matched_budgets.values(),Fraction())/10)
    assert saved['secondary_supported_schemas']['test_schemas']==len(supported)
    assert saved['secondary_supported_schemas']['test_pairs']==sum(len(grouped[name]) for name in supported)
    assert saved['secondary_supported_schemas']['effect_pp']==(float(sum(supported.values(),Fraction())/len(supported)*100) if supported else None)
    return True


def main():
    frozen=json.loads((ROOT/'results/freeze.json').read_text())
    assert frozen['python_version']==sys.version and frozen['sqlite_version']==sqlite3.sqlite_version
    for name,digest in frozen['files'].items():assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name
    schemas=json.loads((ROOT/'data/schemas.json').read_text())
    cohort=json.loads((ROOT/'data/cohort.json').read_text());controls=json.loads((ROOT/'data/controls.json').read_text())
    records=[];control_records=[];count=0
    for pairs,destination in [(cohort,records),(controls,control_records)]:
        for pair in pairs:
            record=json.loads(gzip.decompress((ROOT/'results/attempts'/(pair['id']+'.json.gz')).read_bytes()))
            assert record['id']==pair['id'] and record['identity']==pair['identity'] and record['schema']==pair['schema'] and record['split']==pair['split']
            schema=schemas[pair['schema']]
            baseline=record['empty_baseline']
            verify_attempt({**baseline,'row_count':0,'rows':{table['name']:[] for table in schema['tables']}},pair,schema)
            for arm in ('uniform','scheduled'):
                assert len(record['arms'][arm])==8
                for trial in record['arms'][arm]:
                    assert len(trial)==16
                    for index,attempt in enumerate(trial):
                        assert attempt['attempt']==index
                        verify_attempt(attempt,pair,schema)
            projected={key:record[key] for key in ('id','schema','split','identity')}
            projected['empty_baseline']={key:record['empty_baseline'][key] for key in ('status','discovered')}
            projected['arms']={}
            for arm in ('uniform','scheduled'):
                projected['arms'][arm]=[]
                for trial in record['arms'][arm]:
                    small=[]
                    for item in trial:
                        value={key:item[key] for key in ('status','attempt','query_calls','discovered','row_count') if key in item}
                        for key in ('original','corrected'):
                            if key in item:value[key]={'status':item[key]['status']}
                        small.append(value)
                    projected['arms'][arm].append(small)
            destination.append(projected);count+=1
            print('validated',count,'/',len(cohort)+len(controls),flush=True)
    summary=json.loads((ROOT/'results/summary.json').read_text())
    verify_summary(records,control_records,summary)
    with (ROOT/'results/validation.json').open('x') as stream:
        json.dump({'passed':True,'query_pairs':len(cohort),'controls':len(controls),'case_records':count,
                   'all_candidate_databases_reconstructed':True,'query_outcomes_reexecuted':True,
                   'all_discoveries_and_metrics_reconstructed':True,'scope':'Independent runtime/constraint/result/statistics reconstruction; deterministic generator replay is separate.'},stream,indent=2);stream.write('\n')


if __name__=='__main__':main()
