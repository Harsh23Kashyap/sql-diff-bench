import copy
import unittest
import review
import witness
from test_witness import schema

class LosslessReview(unittest.TestCase):
    def setUp(self):
        self.schema=schema('CREATE TABLE t(id INTEGER PRIMARY KEY,v TEXT);')
        self.pair={'id':'authored','identity':'authored','schema':'authored/t','split':'test','question':'Authored fixture','original':'SELECT v FROM t','corrected':'SELECT DISTINCT v FROM t'}
        attempt=witness.attempt(self.schema,self.pair,'scheduled',0,9)
        self.record={'id':'authored','identity':'authored','arms':{'scheduled':[[attempt]*16 for _ in range(8)]}}
        self.context={'freeze_sha256':'a'*64,'summary_sha256':'b'*64,'record_sha256':'c'*64}
        self.manifest=review.build(self.pair,self.schema,self.record,self.context,'scheduled',0,9)

    def test_large_integer_and_real_cells_do_not_depend_on_javascript_numbers(self):
        self.assertEqual(review.cell(2**60+1),{'type':'integer','value':'1152921504606846977'})
        self.assertEqual(review.cell(-0.0),{'type':'real','value':'-0.0'})
        self.assertEqual(review.cell(None),{'type':'null'})
        self.assertEqual(review.cell({'blob_hex':'00ff'}),{'type':'blob','value':'00ff'})

    def test_registered_comparison_roundtrip(self):
        self.assertEqual(review.verify(self.manifest,self.pair,self.schema,self.record,self.context),self.manifest)
        self.assertTrue(self.manifest['discovered'])
        self.assertIsInstance(self.manifest['seed'],str)

    def test_changed_rows_queries_results_and_provenance_are_rejected(self):
        for field in ['tables','queries','observed','provenance','schema_sql']:
            forged=copy.deepcopy(self.manifest);forged[field]='changed'
            with self.assertRaises(ValueError):review.verify(forged,self.pair,self.schema,self.record,self.context)
        forged=copy.deepcopy(self.manifest);forged['extra']='unregistered'
        with self.assertRaises(ValueError):review.verify(forged,self.pair,self.schema,self.record,self.context)

    def test_boolean_and_out_of_range_coordinates_are_rejected(self):
        for replicate,index in [(True,9),(0,False),(8,9),(0,16)]:
            with self.assertRaises(ValueError):review.build(self.pair,self.schema,self.record,self.context,'scheduled',replicate,index)

if __name__=='__main__':unittest.main()
