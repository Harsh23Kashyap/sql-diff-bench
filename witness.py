"""Bounded relational databases and read-only SQLite witness comparisons."""
from collections import Counter, defaultdict
from fractions import Fraction
import hashlib
import math
import random
import re
import sqlite3

SHAPES=('empty','singleton','pair','triple','empty_first_one','empty_first_two',
        'empty_second_one','empty_second_two','nulls','repeat_two','repeat_three',
        'low','high','mixed_a','mixed_b','mixed_c')
FUNCTIONS=set('row_number rank dense_rank percent_rank cume_dist ntile lag lead first_value last_value nth_value abs avg char coalesce concat concat_ws count date datetime format glob group_concat hex if ifnull iif instr julianday length like likelihood likely lower ltrim max min nullif octet_length printf quote replace round rtrim sign strftime string_agg substr substring sum time timediff total trim typeof unicode unixepoch unlikely upper zeroblob'.split())
TOKEN=re.compile(r"'(?:''|[^'])*'|\"(?:\"\"|[^\"])*\"|`(?:``|[^`])*`|\[[^]]*\]|--[^\n]*|/\*[\s\S]*?\*/|(?<![\w.])[-+]?\d+(?:\.\d*)?(?:[eE][-+]?\d+)?(?![\w.])")


def quote(name):return '"'+name.replace('"','""')+'"'


def domains(original,corrected):
    numbers={-1,0,1,2,3};strings={'A','B','C'}
    for match in TOKEN.finditer(original+'\n'+corrected):
        token=match.group()
        if token.startswith("'"):
            value=token[1:-1].replace("''", "'")
            if len(value)<=256:strings.add(value)
        elif re.fullmatch(r'[-+]?\d+(?:\.\d*)?(?:[eE][-+]?\d+)?',token):
            try:
                value=float(token) if any(c in token.lower() for c in '.e') else int(token)
                if math.isfinite(value) and -(2**62)<=value<=2**62:
                    numbers.update(v for v in (value-1,value,value+1) if -(2**63)<v<2**63)
            except (ValueError,OverflowError):pass
    return sorted(numbers)[:32],sorted(strings)[:32]


def numeric(declaration):
    return any(part in declaration.upper() for part in ('INT','REAL','FLOA','DOUB','NUM','DEC','BOOL'))


def seed_for(identity,replicate):
    return int.from_bytes(hashlib.sha256(('sql-diff-bench-v1/'+identity+'/'+str(replicate)).encode()).digest()[:8],'big')


def candidate_rows(schema,pair,arm,replicate,attempt):
    if arm not in ('uniform','scheduled') or not 0<=attempt<16 or not 0<=replicate<8:
        raise ValueError('Outside registered arm/replicate/attempt')
    seed=seed_for(pair['identity'],replicate)
    rng=random.Random(seed ^ (attempt*0x9E3779B97F4A7C15))
    tables=schema['tables'];mode=SHAPES[attempt] if arm=='scheduled' else 'uniform'
    if mode=='empty':counts=[0]*len(tables)
    elif mode=='singleton':counts=[1]*len(tables)
    elif mode in ('triple','repeat_three'):counts=[3]*len(tables)
    elif mode.startswith('empty_'):
        background=1 if mode.endswith('one') else 2
        counts=[background]*len(tables)
        offset=0 if 'first' in mode else 1
        counts[(replicate+offset)%len(tables)]=0
    elif mode in ('pair','nulls','repeat_two','low','high'):counts=[2]*len(tables)
    else:counts=[rng.randrange(4) for table in tables]
    number_domain,text_domain=domains(pair['original'],pair['corrected'])
    by_name={table['name'].casefold():table for table in tables}
    parents={};identity_columns=[]
    def root(node):
        parents.setdefault(node,node)
        if parents[node]!=node:parents[node]=root(parents[node])
        return parents[node]
    for table in tables:
        for column in table['columns']:
            node=(table['name'].casefold(),column[1].casefold());root(node)
            if column[5]:identity_columns.append((table,column))
        for fk in table['foreign_keys']:
            target=by_name[fk[2].casefold()]
            pk=sorted([c for c in target['columns'] if c[5]],key=lambda c:c[5])
            target_name=fk[4] if fk[4] is not None else pk[fk[1]][1]
            child_root=root((table['name'].casefold(),fk[3].casefold()))
            target_root=root((target['name'].casefold(),target_name.casefold()))
            if child_root!=target_root:parents[child_root]=target_root
            identity_columns.extend((target,c) for c in target['columns'] if c[1].casefold()==target_name.casefold())
    components=defaultdict(list)
    for table,column in identity_columns:components[root((table['name'].casefold(),column[1].casefold()))].append((table,column))
    key_pools={}
    for component,members in components.items():
        hard_integer=any(column[2].strip().upper()=='INTEGER' and column[5] and sum(bool(c[5]) for c in table['columns'])==1 for table,column in members)
        if hard_integer:pool=sorted({int(v) for v in number_domain if int(v)==v})
        elif all(numeric(column[2]) for table,column in members):pool=number_domain
        else:pool=text_domain
        size=max((count for table,count in zip(tables,counts) if any(root((table['name'].casefold(),c[1].casefold()))==component for c in table['columns'])),default=0)
        key_pools[component]=rng.sample(pool,size)
    rows={}
    for table,count in zip(tables,counts):
        records=[]
        key_values={}
        for column in table['columns']:
            component=root((table['name'].casefold(),column[1].casefold()))
            if component in key_pools:key_values[column[0]]=key_pools[component]
        for index in range(count):
            record=[]
            for column in table['columns']:
                _,name,declaration,notnull,default,pk=column
                domain=number_domain if numeric(declaration) else text_domain
                if column[0] in key_values:value=key_values[column[0]][index]
                elif mode=='nulls' and not notnull:value=None
                elif mode in ('repeat_two','repeat_three','low'):value=domain[0]
                elif mode=='high':value=domain[-1]
                elif not notnull and rng.randrange(8)==0:value=None
                else:value=rng.choice(domain)
                record.append(value)
            records.append(record)
        rows[table['name']]=records
    assignments=[]
    for table in tables:
        groups=defaultdict(list)
        for fk in table['foreign_keys']:groups[fk[0]].append(fk)
        columns={column[1].casefold():i for i,column in enumerate(table['columns'])}
        for record in rows[table['name']]:
            clusters=[]
            for group_id,group in groups.items():
                names={fk[3].casefold() for fk in group}
                matches=[cluster for cluster in clusters if cluster['columns'] & names]
                merged={'groups':[group_id],'columns':set(names)}
                for cluster in matches:
                    merged['groups'].extend(cluster['groups']);merged['columns'].update(cluster['columns']);clusters.remove(cluster)
                clusters.append(merged)
            chosen={}
            for cluster in clusters:
                available=[rows[by_name[groups[group_id][0][2].casefold()]['name']] for group_id in cluster['groups']]
                slot=rng.randrange(min(map(len,available))) if all(available) else None
                for group_id,records in zip(cluster['groups'],available):chosen[group_id]=records[slot] if slot is not None else None
            for group_id,group in groups.items():
                group=sorted(group,key=lambda fk:fk[1])
                parent=by_name.get(group[0][2].casefold())
                if parent is None:raise ValueError('Missing declared parent table')
                choices=rows[parent['name']]
                parent_columns={column[1].casefold():i for i,column in enumerate(parent['columns'])}
                parent_pk=sorted([column for column in parent['columns'] if column[5]],key=lambda column:column[5])
                parent_record=chosen[group_id]
                links=[]
                for fk in group:
                    child_index=columns[fk[3].casefold()]
                    parent_name=fk[4] if fk[4] is not None else parent_pk[fk[1]][1]
                    links.append((child_index,parent_columns[parent_name.casefold()]))
                assignments.append((record,parent_record,links))
    # Parent keys can themselves reference another table; propagate the fixed links.
    for _ in range(len(tables)+1):
        changed=False
        for record,parent_record,links in assignments:
            values=[None if parent_record is None else parent_record[parent_index] for _,parent_index in links]
            for (child_index,_),value in zip(links,values):
                if record[child_index]!=value:
                    record[child_index]=value;changed=True
        if not changed:break
    return {'seed':seed,'shape':mode,'rows':rows,'row_count':sum(map(len,rows.values()))}


def create_database(schema,rows):
    connection=sqlite3.connect(':memory:')
    try:
        connection.executescript(schema['schema_sql'])
        connection.execute('PRAGMA foreign_keys=ON')
        connection.execute('BEGIN')
        connection.execute('PRAGMA defer_foreign_keys=ON')
        for table in schema['tables']:
            names=[column[1] for column in table['columns']]
            statement='INSERT INTO '+quote(table['name'])+' ('+','.join(map(quote,names))+') VALUES ('+','.join('?' for _ in names)+')'
            connection.executemany(statement,rows[table['name']])
        connection.commit()
        if connection.execute('PRAGMA foreign_key_check').fetchall():raise ValueError('Foreign-key violation')
        if connection.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:raise ValueError('Integrity violation')
        connection.execute('PRAGMA query_only=ON')
        for category,limit in ((sqlite3.SQLITE_LIMIT_LENGTH,262144),(sqlite3.SQLITE_LIMIT_SQL_LENGTH,65536),
                               (sqlite3.SQLITE_LIMIT_COLUMN,128),(sqlite3.SQLITE_LIMIT_COMPOUND_SELECT,64),
                               (sqlite3.SQLITE_LIMIT_EXPR_DEPTH,128),(sqlite3.SQLITE_LIMIT_VDBE_OP,50000)):
            connection.setlimit(category,limit)
        return connection
    except BaseException:
        connection.close()
        raise


def query(connection,sql,instruction_callbacks=5000):
    date_call=re.search(r'\b(?:date|datetime|time|strftime|julianday|unixepoch|timediff)\s*\(',sql,re.I)
    if date_call and (re.search(r"'now'|'localtime'|'utc'",sql,re.I) or re.search(r'\b(?:date|datetime|time|julianday|unixepoch)\s*\(\s*\)',sql,re.I)):
        return {'status':'query_error','error_type':'NondeterministicFunction','message':'Clock-dependent date expressions are outside the registered runtime','vm_callbacks':0}
    calls=0
    def progress():
        nonlocal calls
        calls+=1
        return calls>instruction_callbacks
    def authorize(action,arg1,arg2,database,trigger):
        if action in (sqlite3.SQLITE_SELECT,sqlite3.SQLITE_READ,getattr(sqlite3,'SQLITE_RECURSIVE',33)):
            return sqlite3.SQLITE_OK
        if action==sqlite3.SQLITE_FUNCTION and (arg2 or '').lower() in FUNCTIONS:
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    connection.set_authorizer(authorize);connection.set_progress_handler(progress,100)
    try:
        cursor=connection.execute(sql)
        records=cursor.fetchmany(2049)
        if len(records)>2048:return {'status':'row_limit','vm_callbacks':calls}
        encoded=[]
        for record in records:
            encoded.append([{'blob_hex':value.hex()} if isinstance(value,bytes) else value for value in record])
        for record in encoded:
            for value in record:
                if isinstance(value,float) and not math.isfinite(value):return {'status':'nonfinite_output','vm_callbacks':calls}
        return {'status':'ok','columns':len(cursor.description or []),'rows':encoded,'vm_callbacks':calls}
    except sqlite3.Error as error:
        return {'status':'query_error','error_type':type(error).__name__,'message':str(error),'vm_callbacks':calls}
    finally:
        connection.set_authorizer(None);connection.set_progress_handler(None,0)


def cell(value):
    if value is None:return ('null',)
    if isinstance(value,(int,float)):
        fraction=Fraction(value)
        return ('number',fraction.numerator,fraction.denominator)
    if isinstance(value,str):return ('text',value)
    if isinstance(value,dict) and set(value)=={'blob_hex'}:return ('blob',value['blob_hex'])
    raise ValueError('Unsupported SQLite output cell')


def differs(left,right):
    if left['status']!='ok' or right['status']!='ok':return False
    if left['columns']!=right['columns']:return True
    return Counter(tuple(cell(value) for value in row) for row in left['rows'])!=Counter(tuple(cell(value) for value in row) for row in right['rows'])


def attempt(schema,pair,arm,replicate,index):
    if schema['foreign_key_preflight']['status']!='checked':
        return {'status':'unsupported_schema','attempt':index,'discovered':False,'query_calls':0}
    value=candidate_rows(schema,pair,arm,replicate,index)
    try:connection=create_database(schema,value['rows'])
    except (sqlite3.Error,ValueError,KeyError,IndexError) as error:
        return {**value,'status':'invalid_database','attempt':index,'error_type':type(error).__name__,
                'message':str(error),'discovered':False,'query_calls':0}
    try:
        original=query(connection,pair['original']);corrected=query(connection,pair['corrected'])
    finally:connection.close()
    return {**value,'status':'executed','attempt':index,'original':original,'corrected':corrected,
            'discovered':differs(original,corrected),'query_calls':2}
