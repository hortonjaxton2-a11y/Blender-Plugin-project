"""Read-only artifact integrity inventory; writes only this audit's evidence."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'results/project-audit-v1/2026-12-01'
MUTABLE={'.research/STATE.md','study/research-progress-2026-11-24.md'}
HEX=re.compile(r'[0-9a-f]{64}\Z')


def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
    return h.hexdigest()


def main():
    OUT.mkdir(parents=True,exist_ok=True);assert not (OUT/'integrity.json').exists()
    receipts=sorted(p for base in ['results','study'] for p in (ROOT/base).rglob('delivery-verification.json') if 'source-snapshot' not in p.parts and 'project-audit-v1' not in p.parts)
    extras=['study/meeting-2026-11-13/verification.json','study/literature-review-2026-11-24/audit.json',
        'study/literature-review-2026-11-24/sources.json','study/peer-comparison-2026-11-30/source-manifest.json',
        'results/peer-compare-v1/2026-11-30/delivery-output-manifest.json','results/peer-compare-v1/2026-11-30/delivery-source-manifest.json',
        'results/rea/2026-11-09/rea-manifest.json']
    sources=receipts+[ROOT/p for p in extras];checks=[];unresolved=[];cache={};documents=[]
    literature={s['id']:s['path'] for s in read(ROOT/'study/literature-review-2026-11-24/sources.json')['sources'] if 'path' in s}
    def resolve(text,source):
        p=Path(text);candidates=[p] if p.is_absolute() else [ROOT/p,source.parent/p]
        if source.parts[-4]=='results' and source.parent.parent.name=='codesign-v0.1':candidates.append(ROOT/'plugin/co_design'/p)
        if source.parent.name=='codesign-v0.1':candidates.append(ROOT/'plugin/co_design'/p)
        if source.parent.parent.parent.name=='results':candidates.append(ROOT/'experiments'/source.parent.parent.name/p)
        for c in candidates:
            if c.is_file():return c.resolve()
        return None
    def check(path_text,digest,source,pointer):
        path=resolve(path_text,source);base=dict(source=source.relative_to(ROOT).as_posix(),pointer=pointer,declared_path=path_text,expected=digest)
        if path is None:unresolved.append(dict(**base,status='unresolved_path'));return
        try:rel=path.relative_to(ROOT).as_posix()
        except ValueError:unresolved.append(dict(**base,status='external_not_checked',path=str(path)));return
        if rel not in cache:cache[rel]=sha(path)
        actual=cache[rel];status='match' if actual==digest else 'mutable_version_difference' if rel in MUTABLE else 'mismatch'
        checks.append(dict(**base,path=rel,actual=actual,status=status))
    def visit(value,source,pointer='',hint=None):
        if isinstance(value,dict):
            handled=set()
            if isinstance(value.get('sha256'),str) and HEX.fullmatch(value['sha256']):
                path=next((value[k] for k in ['path','file','relative_path','local_path'] if isinstance(value.get(k),str)),hint)
                if path:check(path,value['sha256'],source,pointer+'/sha256');handled.add('sha256')
            for k,v in value.items():
                if isinstance(v,str) and HEX.fullmatch(v):
                    if k in handled:continue
                    if k.endswith('_sha256') and isinstance(value.get(k[:-7]),str):check(value[k[:-7]],v,source,pointer+'/'+k)
                    elif source.name=='audit.json' and pointer=='/source_hashes' and k in literature:check(literature[k],v,source,pointer+'/'+k)
                    elif ('/' in k or '\\' in k or '.' in k):check(k,v,source,pointer+'/'+k)
                    else:unresolved.append(dict(source=source.relative_to(ROOT).as_posix(),pointer=pointer+'/'+k,status='hash_without_path',expected=v))
                else:visit(v,source,pointer+'/'+k,hint=k)
        elif isinstance(value,list):
            for i,v in enumerate(value):visit(v,source,pointer+'/'+str(i))
    for source in sources:
        d=read(source);start=len(checks);un=len(unresolved);visit(d,source)
        documents.append(dict(path=source.relative_to(ROOT).as_posix(),sha256=sha(source),declared_status=d.get('status','not_declared'),checks=len(checks)-start,unresolved=len(unresolved)-un))
    manifest=read(ROOT/'dist/CoDesign-0.1.0.manifest.json');archive=ROOT/'dist'/manifest['archive'];package=[]
    assert sha(archive)==manifest['sha256']
    with zipfile.ZipFile(archive) as z:
        for name,digest in manifest['files'].items():
            path=ROOT/'plugin/co_design'/name;matches=[n for n in z.namelist() if n.endswith('/'+name)];assert len(matches)==1
            b=z.read(matches[0]);assert b==path.read_bytes() and hashlib.sha256(b).hexdigest()==digest
            package.append(dict(file=name,sha256=digest,zip_member=matches[0]))
    cmd=[sys.executable,'-X','utf8',str(ROOT/'plugin/tests/test_core.py')]
    test=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,encoding='utf-8',timeout=120,creationflags=subprocess.CREATE_NO_WINDOW)
    (OUT/'plugin-core.log').write_text(test.stdout+test.stderr,encoding='utf-8')
    test_count=re.search(r'Ran (\d+) tests?',test.stderr);assert test.returncode==0 and test_count and int(test_count[1])==17
    git=Path('C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87.0_x64__3k8sg7r9htsxt/dependencies/native/git/cmd/git.exe')
    repos=[]
    for repo in read(ROOT/'references/sources.lock.json')['repositories']:
        path=ROOT/repo['relative_path']
        def run(*args):
            r=subprocess.run([str(git),'-C',str(path),*args],capture_output=True,text=True,encoding='utf-8',timeout=40,creationflags=subprocess.CREATE_NO_WINDOW)
            assert r.returncode==0,r.stderr;return r.stdout.strip()
        head=run('rev-parse','HEAD');tree=run('rev-parse','HEAD^{tree}');dirty=run('status','--porcelain','--untracked-files=normal')
        repos.append(dict(name=repo['name'],path=repo['relative_path'],head=head,tree=tree,status=dirty,matches=head==repo['head'] and tree==repo['tree'] and not dirty))
    result=dict(status='inventory_complete',scope='Hash integrity plus plugin core rerun and pinned repositories; not full scientific certification',
        documents=documents,checks=checks,unresolved=unresolved,totals=dict(documents=len(documents),hash_checks=len(checks),unique_files=len(cache),statuses=dict(Counter(c['status'] for c in checks))),
        package=dict(sha256=sha(archive),files=package),plugin_core=dict(command=cmd,exit_code=test.returncode,tests=17,log_sha256=sha(OUT/'plugin-core.log')),repositories=repos,
        script_sha256=sha(Path(__file__)),python_executable=sys.executable)
    save(OUT/'integrity.json',result);print(json.dumps(dict(totals=result['totals'],unresolved=len(unresolved),repos=repos,plugin_tests=17),ensure_ascii=False))
    print('mismatches',json.dumps([c for c in checks if c['status']=='mismatch'],ensure_ascii=False))
    print('unresolved',json.dumps(unresolved,ensure_ascii=False))


if __name__=='__main__':main()
