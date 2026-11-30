"""Selected comparator functions with literal-only parsing for authored fixtures."""
import ast
from collections import defaultdict
import hashlib
from itertools import product
import json
from pathlib import Path
import random
from typing import Tuple, List, Set

ROOT=Path(__file__).resolve().parent
NAMES={'eval_element','similar_eq','is_hashable','remove_unhashable_elements','CustomTuple',
       'permute_tuple','quick_rej','multiset_eq','get_constraint_permutation','result_eq'}


def load():
    manifest=json.loads((ROOT/'data/native-source-manifest.json').read_text())
    relative='third_party/ce_gen/utils/exec_eval.py'
    expected=next(row['sha256'] for row in manifest['files'] if row['path']==relative)
    path=ROOT/'sources/SQLDriller'/relative
    body=path.read_bytes()
    if hashlib.sha256(body).hexdigest()!=expected:raise ValueError('Native comparator source mismatch')
    tree=ast.parse(body)
    nodes=[node for node in tree.body if isinstance(node,(ast.ClassDef,ast.FunctionDef)) and node.name in NAMES]
    assert {node.name for node in nodes}==NAMES
    namespace={'Tuple':Tuple,'List':List,'Set':Set,'defaultdict':defaultdict,
               'product':product,'random':random.Random(2901),'eval':ast.literal_eval}
    exec(compile(ast.fix_missing_locations(ast.Module(body=nodes,type_ignores=[])),str(path),'exec'),namespace)
    return namespace['result_eq']
