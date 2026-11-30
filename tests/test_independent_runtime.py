import copy
import unittest
import validate_witnesses
import witness
from test_witness import schema


class IndependentRuntime(unittest.TestCase):
    def test_saved_witness_is_reexecuted_and_forged_output_rejected(self):
        s=schema('CREATE TABLE t(id INT PRIMARY KEY,v INT);')
        pair={'id':'authored','identity':'authored','original':'SELECT count(*) FROM t','corrected':'SELECT sum(v) FROM t'}
        row=witness.attempt(s,pair,'scheduled',0,0)
        validate_witnesses.verify_attempt(row,pair,s)
        changed=copy.deepcopy(row);changed['corrected']['rows']=[[123]]
        with self.assertRaises(AssertionError):validate_witnesses.verify_attempt(changed,pair,s)

    def test_invalid_constraint_failure_is_distinct_from_query_disagreement(self):
        s=schema('CREATE TABLE t(id INT PRIMARY KEY,v INT NOT NULL);')
        pair={'id':'authored','identity':'authored','original':'SELECT v FROM t','corrected':'SELECT v FROM t'}
        row={'status':'invalid_database','rows':{'t':[[1,None]]},'row_count':1,'query_calls':0,'discovered':False}
        validate_witnesses.verify_attempt(row,pair,s)
        with self.assertRaises(AssertionError):validate_witnesses.verify_attempt({**row,'discovered':True},pair,s)


if __name__=='__main__':unittest.main()
