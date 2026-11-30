import sqlite3
import unittest
import witness


def schema(sql):
    connection=sqlite3.connect(':memory:');connection.executescript(sql)
    tables=[]
    for (name,) in connection.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"):
        tables.append({'name':name,'columns':connection.execute('PRAGMA table_info('+witness.quote(name)+')').fetchall(),
                       'foreign_keys':connection.execute('PRAGMA foreign_key_list('+witness.quote(name)+')').fetchall()})
    connection.close()
    return {'schema_sql':sql,'tables':tables,'foreign_key_preflight':{'status':'checked'}}


class WitnessContracts(unittest.TestCase):
    def test_bag_semantics_keep_null_duplicates_columns_and_numeric_values(self):
        def result(rows,columns=1):return {'status':'ok','rows':rows,'columns':columns}
        self.assertTrue(witness.differs(result([[1],[1]]),result([[1]])))
        self.assertTrue(witness.differs(result([[None]]),result([['None']])))
        self.assertTrue(witness.differs(result([[1,2]],2),result([[2,1]],2)))
        self.assertTrue(witness.differs(result([],1),result([],2)))
        self.assertFalse(witness.differs(result([[1],[2]]),result([[2.0],[1.0]])))
        self.assertFalse(witness.differs(result([[1]]),{'status':'query_error'}))

    def test_literals_do_not_treat_quoted_identifiers_as_values(self):
        numbers,strings=witness.domains('SELECT "year2020", `42`, [7] FROM t WHERE x=12 AND y=\'O\'\'Brien\'','SELECT a FROM t -- 999')
        self.assertIn(11,numbers);self.assertIn(12,numbers);self.assertIn(13,numbers)
        self.assertNotIn(999,numbers);self.assertNotIn(42,numbers);self.assertNotIn('year2020',strings)
        self.assertIn("O'Brien",strings)

    def test_scheduled_empty_database_distinguishes_empty_aggregations(self):
        s=schema('CREATE TABLE t(id INTEGER PRIMARY KEY,v INTEGER);')
        pair={'identity':'authored-aggregation','original':'SELECT COUNT(v) FROM t','corrected':'SELECT SUM(v) FROM t'}
        row=witness.attempt(s,pair,'scheduled',0,0)
        self.assertTrue(row['discovered']);self.assertEqual(row['original']['rows'],[[0]])
        self.assertEqual(row['corrected']['rows'],[[None]])

    def test_primary_and_composite_foreign_keys_are_generated_jointly(self):
        s=schema('CREATE TABLE parent(a INT,b INT,PRIMARY KEY(a,b)); CREATE TABLE child(id INT PRIMARY KEY,a INT NOT NULL,b INT NOT NULL,FOREIGN KEY(a,b) REFERENCES parent(a,b));')
        pair={'identity':'authored-composite','original':'SELECT a FROM parent','corrected':'SELECT a FROM parent'}
        value=witness.candidate_rows(s,pair,'scheduled',1,2)
        c=witness.create_database(s,value['rows'])
        self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[]);c.close()
        self.assertEqual(value,witness.candidate_rows(s,pair,'scheduled',1,2))

    def test_nullable_cells_and_repeated_values_preserve_identity(self):
        s=schema('CREATE TABLE t(id INT PRIMARY KEY,v TEXT);')
        pair={'identity':'authored-repeat','original':'SELECT v FROM t','corrected':'SELECT DISTINCT v FROM t'}
        row=witness.attempt(s,pair,'scheduled',0,9)
        self.assertTrue(row['discovered'])
        self.assertEqual(len(row['rows']['t']),2)
        self.assertNotEqual(row['rows']['t'][0][0],row['rows']['t'][1][0])
        nullable=witness.attempt(s,pair,'scheduled',0,8)
        self.assertTrue(all(record[1] is None for record in nullable['rows']['t']))

    def test_read_only_extension_clock_and_vm_limits(self):
        s=schema('CREATE TABLE t(id INT PRIMARY KEY);')
        c=witness.create_database(s,{'t':[[1]]})
        for sql in ['DELETE FROM t','ATTACH DATABASE ":memory:" AS extra','SELECT load_extension("x")','SELECT random()','SELECT date(\'now\')']:
            self.assertEqual(witness.query(c,sql)['status'],'query_error')
        result=witness.query(c,'WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM n) SELECT SUM(x) FROM n',instruction_callbacks=5)
        self.assertEqual(result['status'],'query_error')
        self.assertEqual(witness.query(c,'SELECT COUNT(*) FROM t')['rows'],[[1]])
        c.close()

    def test_unsupported_schema_is_retained_without_calls(self):
        value=witness.attempt({'foreign_key_preflight':{'status':'unsupported_declared_constraint'}},{},'uniform',0,0)
        self.assertFalse(value['discovered']);self.assertEqual(value['query_calls'],0)

    def test_cycles_and_nonnull_foreign_keys_require_valid_complete_database(self):
        s=schema('CREATE TABLE a(id INT PRIMARY KEY,bid INT NOT NULL REFERENCES b(id)); CREATE TABLE b(id INT PRIMARY KEY,aid INT NOT NULL REFERENCES a(id));')
        pair={'identity':'authored-cycle','original':'SELECT id FROM a','corrected':'SELECT id FROM a'}
        value=witness.candidate_rows(s,pair,'scheduled',0,1)
        c=witness.create_database(s,value['rows']);c.close()
        with self.assertRaises(sqlite3.IntegrityError):witness.create_database(s,{'a':[[1,None]],'b':[]})

    def test_large_values_and_result_counts_are_bounded(self):
        s=schema('CREATE TABLE t(id INT PRIMARY KEY);')
        c=witness.create_database(s,{'t':[]})
        self.assertEqual(witness.query(c,'SELECT zeroblob(1000000)')['status'],'query_error')
        sql='WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM n WHERE x<2050) SELECT x FROM n'
        self.assertEqual(witness.query(c,sql)['status'],'row_limit');c.close()

    def test_transitive_foreign_key_updates_reach_earlier_children(self):
        s=schema('CREATE TABLE z_parent(id TEXT PRIMARY KEY); CREATE TABLE m_middle(id INT PRIMARY KEY REFERENCES z_parent(id)); CREATE TABLE a_child(id INT PRIMARY KEY REFERENCES m_middle(id));')
        pair={'identity':'authored-transitive','original':'SELECT id FROM a_child','corrected':'SELECT id FROM a_child'}
        value=witness.candidate_rows(s,pair,'scheduled',0,1)
        self.assertEqual(value['rows']['a_child'][0][0],value['rows']['z_parent'][0][0])
        c=witness.create_database(s,value['rows']);c.close()

    def test_key_domains_can_reach_predicate_literals_outside_row_indices(self):
        s=schema('CREATE TABLE t(id INT PRIMARY KEY);')
        pair={'identity':'authored-key-domain','original':'SELECT id FROM t WHERE id=100','corrected':'SELECT id FROM t WHERE id=99'}
        keys={row[0] for rep in range(8) for index in range(16)
              for row in witness.candidate_rows(s,pair,'scheduled',rep,index)['rows']['t']}
        self.assertIn(100,keys)

    def test_window_rank_preserves_ties_as_distinct_rows(self):
        s=schema('CREATE TABLE t(id INT PRIMARY KEY,v INT);')
        c=witness.create_database(s,{'t':[[1,9],[2,9],[3,1]]})
        ranked=witness.query(c,'SELECT id FROM (SELECT id,RANK() OVER(ORDER BY v DESC) AS rk FROM t) WHERE rk=1')
        limited=witness.query(c,'SELECT id FROM t ORDER BY v DESC LIMIT 1')
        self.assertEqual(ranked['rows'],[[1],[2]])
        self.assertTrue(witness.differs(ranked,limited));c.close()

    def test_overlapping_composite_foreign_keys_share_the_join_attribute(self):
        s=schema('CREATE TABLE people(id TEXT,region TEXT,PRIMARY KEY(id,region)); CREATE TABLE product(id TEXT,region TEXT,PRIMARY KEY(id,region)); CREATE TABLE sale(id INT PRIMARY KEY,person TEXT,product TEXT,region TEXT,FOREIGN KEY(person,region) REFERENCES people(id,region),FOREIGN KEY(product,region) REFERENCES product(id,region));')
        pair={'identity':'authored-overlap','original':'SELECT id FROM sale','corrected':'SELECT id FROM sale'}
        for index in (1,2):
            value=witness.candidate_rows(s,pair,'scheduled',0,index)
            c=witness.create_database(s,value['rows'])
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[]);c.close()


if __name__=='__main__':unittest.main()
