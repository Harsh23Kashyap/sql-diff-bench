"""Keep frozen study checks separate from reviewed presentation-source changes."""
from pathlib import Path
import hashlib,json,re,subprocess
ROOT=Path(__file__).resolve().parents[1]
def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT)
def digest(data):return hashlib.sha256(data).hexdigest()
def main():
 record=json.loads((ROOT/'presentation/source-copy-edits.json').read_text());baseline=record['baseline']
 present=subprocess.run(['git','cat-file','-e',baseline+'^{commit}'],cwd=ROOT,capture_output=True)
 if present.returncode:subprocess.run(['git','fetch','--depth=1','origin',baseline],cwd=ROOT,check=True)
 changed=set(git('diff','--name-only',baseline,'HEAD').decode().splitlines())
 allowed=set(record['files'])|{'presentation/copy_edit.py','presentation/check_copy_inputs.py','presentation/source-copy-edits.json',record['workflow'],'website/build.py','website/favicon.svg'}
 assert changed<=allowed, 'Unreviewed changes: '+repr(changed-allowed)
 for name,checks in record['files'].items():
  assert name.endswith(('.md','.html')),name
  before=git('show',baseline+':'+name);after=(ROOT/name).read_bytes()
  assert digest(before)==checks['before'] and digest(after)==checks['after'],name
  content=after
  if 'website_navigation' in checks:
   assert name=='README.md',name
   allowed_link='[Study website](https://harsh23kashyap.github.io/sql-diff-bench/)'
   assert checks['website_navigation']==allowed_link,name
   link=b'\n'+allowed_link.encode()+b'\n'
   title=re.match(rb'^# [^\n]+\n',after)
   assert title and after.count(link)==1 and after[title.end():].startswith(link),name
   content=after[:title.end()]+after[title.end()+len(link):]
   assert digest(content)==checks['before_navigation'],name
  assert re.findall(rb'\d+(?:\.\d+)?',before)==re.findall(rb'\d+(?:\.\d+)?',content),name
 # The existing study validators expect original prose as well as original data.
 # Restore only reviewed presentation inputs in this disposable build checkout.
 for name in record['files']:(ROOT/name).write_bytes(git('show',baseline+':'+name))
 print(json.dumps({'baseline':baseline,'reviewed_copy_sources':len(record['files']),'other_original_files_changed':0,'frozen_checks_use_original_sources':True}))
if __name__=='__main__':main()
