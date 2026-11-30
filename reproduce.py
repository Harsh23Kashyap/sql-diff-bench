"""Fresh deterministic witness generation and SQLite execution; preserve first records."""
import gzip
import hashlib
import json
from pathlib import Path
import experiment

ROOT=Path(__file__).resolve().parent

if __name__=='__main__':
    experiment.verify_freeze()
    cohort=json.loads((ROOT/'data/cohort.json').read_text());controls=json.loads((ROOT/'data/controls.json').read_text())
    schemas=json.loads((ROOT/'data/schemas.json').read_text())
    fresh_directory=ROOT/'results/fresh-attempts';fresh_directory.mkdir(exist_ok=False)
    comparisons=[];records=[];control_records=[]
    for pairs,destination in [(cohort,records),(controls,control_records)]:
        for pair in pairs:
            first_path=ROOT/'results/attempts'/(pair['id']+'.json.gz')
            first_bytes=first_path.read_bytes();first=json.loads(gzip.decompress(first_bytes))
            fresh=experiment.run_case(pair,schemas[pair['schema']])
            experiment.save(fresh_directory/(pair['id']+'.json.gz'),fresh)
            comparisons.append({'id':pair['id'],'equal':fresh==first,'first_sha256':hashlib.sha256(first_bytes).hexdigest(),
                                'first_preserved':hashlib.sha256(first_path.read_bytes()).hexdigest()==hashlib.sha256(first_bytes).hexdigest()})
            destination.append(experiment.compact(fresh))
            print('fresh',len(comparisons),'/',len(cohort)+len(controls),flush=True)
    summary=experiment.summarize(records,control_records)
    original_summary=json.loads((ROOT/'results/summary.json').read_text())
    report={'passed':all(row['equal'] and row['first_preserved'] for row in comparisons) and summary==original_summary,
            'case_records':len(comparisons),'summary_equal':summary==original_summary,'comparisons':comparisons,
            'scope':'Fresh database generation and SQLite queries for every registered attempt, not SQLDriller model inference or retraining.'}
    with (ROOT/'results/reproduction.json').open('x') as stream:json.dump(report,stream,indent=2);stream.write('\n')
    if not report['passed']:raise RuntimeError('Fresh reproduction differs; records retained without tuning or rerun')
