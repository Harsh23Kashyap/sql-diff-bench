import unittest
import native_adapter
import witness


class NativeSubset(unittest.TestCase):
    def test_compatible_authored_bags_match_native_helper(self):
        native=native_adapter.load()
        pairs=[([],[]),([(1,)],[(1.0,)]),([(1,),(1,)],[(1,)]),
               ([(None,)],[(None,)]),([('A',),('B',)],[('B',),('A',)]),
               ([(1,'A'),(2,'B')],[(2,'B'),(1,'A')])]
        for left,right in pairs:
            ours=witness.differs({'status':'ok','columns':len(left[0]) if left else 1,'rows':left},
                                 {'status':'ok','columns':len(right[0]) if right else 1,'rows':right})
            self.assertEqual(not ours,native(left,right,order_matters=False))

    def test_column_permutation_is_an_explicit_adaptation(self):
        native=native_adapter.load()
        self.assertTrue(native([(1,2)],[(2,1)],order_matters=False))
        self.assertTrue(witness.differs({'status':'ok','columns':2,'rows':[[1,2]]},
                                       {'status':'ok','columns':2,'rows':[[2,1]]}))


if __name__=='__main__':unittest.main()
