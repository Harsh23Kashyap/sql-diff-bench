import copy
import unittest
import experiment
import validate_witnesses


def case(name,split):
    def attempts(success):
        return [{'status':'executed','attempt':i,'query_calls':2,'original':{'status':'ok'},
                 'corrected':{'status':'ok'},'discovered':bool(success and i==0)} for i in range(16)]
    return {'id':name,'identity':name,'schema':name,'split':split,'empty_baseline':{'discovered':False,'status':'executed'},
            'arms':{'uniform':[attempts(i<4) for i in range(8)],
                    'scheduled':[attempts(True) for i in range(8)]}}


class IndependentStatistics(unittest.TestCase):
    def setUp(self):
        self.records=[case(benchmark+'/'+split+str(i),split) for benchmark in ('spider','bird')
                      for split in ('development','test') for i in range(5)]

    def test_known_positive_effect_is_reconstructed_independently(self):
        summary=experiment.summarize(self.records,[])
        self.assertEqual(summary['primary']['effect_pp'],50.)
        self.assertEqual(summary['primary']['ci95_pp'],[50.,50.])
        self.assertTrue(validate_witnesses.verify_summary(self.records,[],summary))

    def test_altered_primary_or_budget_denominator_is_rejected(self):
        summary=experiment.summarize(self.records,[])
        for field in ('effect_pp','draws'):
            forged=copy.deepcopy(summary);forged['primary'][field]+=1
            with self.assertRaises(AssertionError):validate_witnesses.verify_summary(self.records,[],forged)
        forged=copy.deepcopy(summary);forged['attempt_totals']['uniform']['attempts']-=1
        with self.assertRaises(AssertionError):validate_witnesses.verify_summary(self.records,[],forged)

    def test_control_failure_overrides_apparently_positive_primary(self):
        controls=[case('spider/control','test')]
        summary=experiment.summarize(self.records,controls)
        self.assertFalse(summary['primary']['registered_improvement_met'])
        self.assertTrue(summary['controls']['false_witnesses'])
        self.assertTrue(validate_witnesses.verify_summary(self.records,controls,summary))

    def test_development_outcomes_cannot_change_primary_effect(self):
        first=experiment.summarize(self.records,[])
        for record in self.records:
            if record['split']=='development':
                for arm in record['arms'].values():
                    for replicate in arm:
                        for attempt in replicate:attempt['discovered']=False
        self.assertEqual(first['primary'],experiment.summarize(self.records,[])['primary'])

    def test_memory_projection_preserves_all_statistics(self):
        summary=experiment.summarize(self.records,[])
        projected=[experiment.compact(record) for record in self.records]
        self.assertEqual(summary,experiment.summarize(projected,[]))
        self.assertTrue(validate_witnesses.verify_summary(projected,[],summary))

    def test_control_coverage_floor_is_not_satisfied_by_one_repeated_case(self):
        controls=[case('control-'+str(i),'test') for i in range(48)]
        for record in controls:
            for arm in record['arms'].values():
                for trial in arm:
                    for attempt in trial:attempt['discovered']=False
        self.assertTrue(experiment.summarize(self.records,controls)['primary']['registered_improvement_met'])
        self.assertFalse(experiment.summarize(self.records,controls[:47])['primary']['registered_improvement_met'])


if __name__=='__main__':unittest.main()
