"""Verify this audit's evidence and preserve the distinction between findings and failures."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
import re
from urllib.parse import unquote

from integrity import ROOT,OUT,read,save,sha


def main():
    inventory=read(OUT/'integrity.json');reconciled=read(OUT/'integrity-reconciled.json')
    accounting=read(OUT/'accounting.json');semantic=read(OUT/'semantic-rerun/summary.json')
    plan=read(OUT/'semantic-rerun/plan.lock.json');docx=read(OUT/'docx-version-diff.json')
    assert inventory['totals']==dict(documents=33,hash_checks=1935,unique_files=1842,statuses=dict(match=1923,mutable_version_difference=10,mismatch=2))
    assert reconciled['totals']==dict(references=36,statuses=dict(match=36))
    assert reconciled['combined_counts']==dict(hash_references=1971,byte_matches=1959,mutable_version_references=10,content_version_findings=2,distinct_paths=1860)
    assert reconciled['inventory_sha256']==sha(OUT/'integrity.json')
    assert docx['research_text_from_first_heading_equal'] and docx['review_table_text_equal'] and docx['section_xml_equal']
    assert len(docx['paragraph_differences'])==3 and docx['current_paragraph_count']==docx['old_paragraph_count']==309
    assert len([r for r in reconciled['mutable_versions'] if r['exact_backup']])==6
    assert accounting['status']==semantic['status']=='pass'
    assert (semantic['source_cases'],semantic['unique'],semantic['detector_comparisons'],semantic['search_comparisons'],semantic['smt_invocations'],semantic['smt_actual'],semantic['guards'])==(74,74,370,296,74,58,16)
    assert [(s['unique'],s['timing_samples']) for s in accounting['order_search']]==[(277,5540),(535,10700),(794,15880),(1057,21140)]
    assert accounting['hc2']['comparisons']==9275 and accounting['hc2']['unique_inputs']==1186
    assert inventory['plugin_core']['tests']==17 and inventory['plugin_core']['exit_code']==0
    assert all(r['matches'] for r in inventory['repositories'])
    cache={}
    def current(path):
        p=Path(path);p=p if p.is_absolute() else ROOT/p;k=str(p.resolve())
        if k not in cache:cache[k]=sha(p)
        return cache[k]
    mutable={'.research/STATE.md','study/research-progress-2026-11-24.md'}
    for row in inventory['documents']:assert current(row['path'])==row['sha256'],row['path']
    for row in inventory['checks']:
        if row['path'] not in mutable:assert current(row['path'])==row['actual'],row['path']
    for row in reconciled['checks']:assert current(row['path'])==row['expected'],row['path']
    for row in reconciled['mutable_versions']:
        if row['exact_backup']:assert current(row['exact_backup'])==row['expected']
    for p,digest in accounting['sources'].items():assert current(p)==digest,p
    for p,digest in plan['source_inputs'].items():assert current(p)==digest,p
    for p,digest in plan['sources'].items():
        assert current(p)==digest,p
        assert current(OUT/'semantic-rerun/source-snapshot'/p)==digest,p
    assert current(OUT/'semantic-rerun/inputs.json')==plan['inputs_sha256']
    assert current(plan['dependency']['path'])==plan['dependency']['sha256']
    assert current(OUT/'plugin-core.log')==inventory['plugin_core']['log_sha256']
    state_backup=ROOT/'.research/verification/STATE-before-2026-12-01-audit-rev43.md'
    progress_backup=ROOT/'.research/verification/progress-before-2026-12-01-audit.md'
    os4=read(ROOT/'results/order-search-v4/2026-12-01/delivery-verification.json')
    assert current(state_backup)==os4['artifacts']['.research/STATE.md']
    assert current(progress_backup)==os4['artifacts']['study/research-progress-2026-11-24.md']
    old=state_backup.read_text('utf-8');state=(ROOT/'.research/STATE.md').read_text('utf-8')
    assert '- revision：44' in state and '整体A1检查已完成' in state and '不是当前下一步' in state
    branch=lambda text:[line for line in text.splitlines() if line.startswith(('- 比较支线状态：','- 本对话的比较学习支线：'))]
    assert branch(old)==branch(state) and len(branch(state))==2
    progress=(ROOT/'study/research-progress-2026-11-24.md').read_text('utf-8')
    for phase in ['P4b','P5','P6','P7','P8','P9']:assert f'- [ ] **{phase}：' in progress
    documents=[ROOT/'study/project-audit-2026-12-01.md',ROOT/'experiments/project-audit-v1/README.md'];links=[]
    receipt=OUT/'delivery-verification.json'
    for p in documents:
        for target in re.findall(r'\[[^\]]*\]\(([^)]+)\)',p.read_text('utf-8')):
            if re.match(r'\w+://',target):continue
            resolved=(p.parent/unquote(target.split('#')[0])).resolve()
            assert resolved.is_file() or resolved==receipt,p.name+':'+target
            links.append(dict(document=p.relative_to(ROOT).as_posix(),target=target))
    artifacts=[p for p in OUT.rglob('*') if p.is_file() and p!=receipt and '__pycache__' not in p.parts]
    artifacts+=list((ROOT/'experiments/project-audit-v1').glob('*.py'))+list((ROOT/'experiments/project-audit-v1').glob('*.md'))
    artifacts+=[documents[0],ROOT/'.research/STATE.md',ROOT/'study/research-progress-2026-11-24.md',state_backup,progress_backup]
    hashes={p.relative_to(ROOT).as_posix():sha(p) for p in sorted(set(artifacts))}
    result=dict(status='completed_with_findings',created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),state_revision=44,
        scope='Scoped integrity, saved-result recomputation and directed rerun; not universal correctness, novelty or current DOCX visual certification',
        combined_inventory=reconciled['combined_counts'],audit_documents=33,source_paths_rechecked=len(cache),
        semantic_rerun=semantic,plugin_tests_rerun=17,prior_host_files_rechecked=216,new_host_runs=0,new_network_runs=0,
        findings=['Later README progress paragraph restores original hash when removed',
            'DOCX three metadata text edits plus package formatting/metadata changes; research text unchanged; current version preserved',
            'Historical state/progress hashes are version-specific; undated obsolete next-step note now marked historical',
            'Inherited inputs and repeated comparisons cannot be accumulated as independent samples'],
        unfinished=['P4b','P5','P6','P7','P8','P9'],novelty_confirmed=False,comparison_branch_preserved=True,
        artifacts=hashes,links=links)
    save(receipt,result);back=read(receipt);assert back==result
    for p,digest in back['artifacts'].items():assert sha(ROOT/p)==digest,p
    print({k:v for k,v in result.items() if k not in ['artifacts','links','findings','semantic_rerun']})
    print('artifacts',len(hashes),'links',len(links),'semantic',semantic['status'])


if __name__=='__main__':main()
