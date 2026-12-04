"""Resolve inventory references and inspect version changes without editing sources."""
from collections import Counter
from copy import deepcopy
from io import BytesIO
import difflib
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from lxml import etree as E

from integrity import ROOT, OUT, read, save, sha


def old_report():
    """Reconstruct the recorded v3 edit in memory; require the old delivery hash."""
    src=ROOT/'study/proposal-2026-11-17/杨念-专业学位硕士开题报告.docx'
    assert sha(src)=='837854cbd121c3aa102545be79a088ed22e056a5469d5f690bff2987d31bdc0a'
    ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'};w='{'+ns['w']+'}'
    with ZipFile(src) as z:parts={n:z.read(n) for n in z.namelist()}
    tree=E.fromstring(parts['word/document.xml']);table=tree.findall('w:body/w:tbl',ns)[1]
    text=lambda n:''.join(n.xpath('.//w:t/text()',namespaces=ns))
    rows=table.findall('w:tr',ns);anchor=next(r for r in rows if text(r)=='3.5 研究空缺与拟解决问题')
    for line in (ROOT/'.research/proposal-v3-build/report-addition.md').read_text('utf-8').splitlines():
        if not line.strip():continue
        row=deepcopy(anchor if line.startswith('### ') else rows[rows.index(anchor)-1])
        p=row.find('.//w:p',ns);rpr=deepcopy(p.find('w:r',ns).find('w:rPr',ns))
        for c in list(p):
            if c.tag!=w+'pPr':p.remove(c)
        r=E.SubElement(p,w+'r');r.append(rpr);E.SubElement(r,w+'t').text=line.removeprefix('### ')
        table.insert(table.index(anchor),row)
    parts['word/document.xml']=E.tostring(tree,encoding='UTF-8',xml_declaration=True,standalone=True)
    buffer=BytesIO()
    with ZipFile(src) as zin,ZipFile(buffer,'w') as zout:
        for info in zin.infolist():zout.writestr(info,parts[info.filename])
    digest=hashlib.sha256(buffer.getvalue()).hexdigest()
    assert digest=='0697b3bec6357f96c873648ab3a1543a9ac66888b3cac16e12ba7702dbab3ca0'
    current=ROOT/'study/proposal-2026-11-17/v3/杨念-专业学位硕士开题报告-导师要求修订版-v3.docx'
    with ZipFile(current) as z:
        assert z.testzip() is None and set(z.namelist())==set(parts)
        now={n:z.read(n) for n in z.namelist()}
    body=E.fromstring(now['word/document.xml'])
    paragraphs=lambda root:[text(p) for p in root.findall('.//w:p',ns)]
    old=paragraphs(tree);new=paragraphs(body)
    differences=[dict(operation=tag,old_start=i,new_start=j,old=old[i:ii],current=new[j:jj])
        for tag,i,ii,j,jj in difflib.SequenceMatcher(a=old,b=new,autojunk=False).get_opcodes() if tag!='equal']
    for diff in differences:
        if diff['old']==['待填写'] and len(diff['current'])==1 and diff['current'][0].isdigit():
            diff['current_value_sha256']=hashlib.sha256(diff['current'][0].encode('utf-8')).hexdigest()
            diff['current']=['[已补充联系方式；此审查副本不重复记录号码]']
    part_text={}
    for name in parts:
        if name.startswith('word/') and name.endswith('.xml'):
            a=E.fromstring(parts[name]);b=E.fromstring(now[name])
            part_text[name]=text(a)==text(b)
    result=dict(path=current.relative_to(ROOT).as_posix(),historical_hash=digest,current_hash=sha(current),
        reconstruction='Exact historical ZIP bytes reconstructed in memory from hash-verified v1 and recorded 15-paragraph edit; never written over current file',
        changed_parts=[n for n in parts if parts[n]!=now[n]],old_paragraph_count=len(old),current_paragraph_count=len(new),
        paragraph_text_equal=old==new,paragraph_differences=differences,word_part_text_equal=part_text,
        report_table_including_metadata_equal=paragraphs(tree.findall('w:body/w:tbl',ns)[1])==paragraphs(body.findall('w:body/w:tbl',ns)[1]),
        research_text_from_first_heading_equal=old[old.index('一、课题来源及选题依据'):]==new[new.index('一、课题来源及选题依据'):],
        review_table_text_equal=text(tree.findall('w:body/w:tbl',ns)[2])==text(body.findall('w:body/w:tbl',ns)[2]),
        section_xml_equal=[E.tostring(x) for x in tree.findall('.//w:sectPr',ns)]==[E.tostring(x) for x in body.findall('.//w:sectPr',ns)],
        limitation='Current DOCX is a later version. Historical visual verification certifies historical output only. Current document is preserved.')
    save(OUT/'docx-version-diff.json',result);return result


def main():
    inventory=read(OUT/'integrity.json');pending=inventory['unresolved'];checks=[]
    paths={
        0:'dist/CoDesign-0.1.0.zip',1:'results/host-prefix-v1/2026-11-26/delivery-verification.json',
        2:'.research/verification/2026-11-27-plan-audit.json',
        3:'tools/craft-anything/downloads/craft-anything-0.5.0-windows-x64-portable.zip',
        4:'results/protocol-reuse-v1/2026-11-26/delivery-verification.json',
        5:'study/incremental-review-2026-11-27/sources.json',
        6:'results/component-reuse-v1/2026-11-27/delivery-verification.json',
        11:'results/reuse-workloads-v1/2026-11-25/analysis.json',
        18:'tools/research-ppt-skills/scientific-slides/SKILL.md',
        19:'references/plugins/multi-user/multi_user/wheels/replication-0.10.3-py3-none-any.whl',
        34:'tools/rea/runtime/node_modules/node-win-x64/bin/node.exe',
        35:'tools/rea/runtime/node_modules/rea-agents/scripts/rea.mjs',
    }
    workload=read(ROOT/'results/reuse-workloads-v1/2026-11-25/delivery-verification.json')['postrun_helper_changes']
    for i,entry in enumerate(workload):
        paths[7+i*2]='results/reuse-workloads-v1/2026-11-25/'+entry['run']+'/source-snapshot/'+entry['file']
        paths[8+i*2]=entry['file']
    for i in range(12,18):paths[i]='study/algorithm-research-2026-11-11/'+pending[i]['declared_path']
    for i in range(20,33):paths[i]='references/dependencies/replication-0.10.3/'+pending[i]['declared_path']
    paths[33]=read(ROOT/'study/peer-comparison-2026-11-30/source-manifest.json')['source']
    for i,item in enumerate(pending):
        p=Path(paths[i]);p=p if p.is_absolute() else ROOT/p
        actual=sha(p) if p.is_file() else None
        entry=dict(index=i,source=item['source'],pointer=item['pointer'],path=paths[i],expected=item['expected'],actual=actual,
            status='match' if actual==item['expected'] else 'missing' if actual is None else 'mismatch')
        if i in range(20,33):
            with ZipFile(ROOT/paths[19]) as z:
                entry['wheel_bytes_equal']=z.read(item['declared_path'])==p.read_bytes()
                assert entry['wheel_bytes_equal']
        checks.append(entry)
    peer=ROOT/'study/peer-comparison-2026-11-30/README.md'
    lines=peer.read_bytes().splitlines(keepends=True)
    indices=[i for i,line in enumerate(lines) if line.decode('utf-8').startswith('后续进展：2026-12-01 已补齐')]
    assert len(indices)==1;i=indices[0];assert not lines[i+1].strip()
    previous=b''.join(lines[:i]+lines[i+2:]);previous_hash=hashlib.sha256(previous).hexdigest()
    assert previous_hash=='4778ddf2b0ca1152b5c4013cf19d0ec7c8d69318712c3163e68b5eae16a15412'
    docx=old_report()
    result=dict(status='reconciled_with_version_findings',inventory_sha256=sha(OUT/'integrity.json'),checks=checks,
        totals=dict(references=len(checks),statuses=dict(Counter(x['status'] for x in checks))),
        peer_readme=dict(path=peer.relative_to(ROOT).as_posix(),current_hash=sha(peer),historical_hash=previous_hash,
            change='Exactly one later-progress paragraph plus separator added; removing only these bytes restores original receipt hash'),
        docx_summary={k:v for k,v in docx.items() if k not in ['paragraph_differences','word_part_text_equal']},
        script_sha256=sha(Path(__file__)),sources_preserved=True)
    backups={sha(p):p.relative_to(ROOT).as_posix() for p in (ROOT/'.research/verification').glob('STATE*.md')}
    result['mutable_versions']=[dict(path=c['path'],source=c['source'],expected=c['expected'],
        exact_backup=backups.get(c['expected']),scope='Continuously updated progress file; historical hash does not certify current text')
        for c in inventory['checks'] if c['status']=='mutable_version_difference']
    result['combined_counts']=dict(hash_references=len(inventory['checks'])+len(checks),
        byte_matches=sum(c['status']=='match' for c in inventory['checks']+checks),
        mutable_version_references=len(result['mutable_versions']),content_version_findings=2,
        distinct_paths=len({str((ROOT/c['path']).resolve()) for c in inventory['checks']+checks}))
    result['resolution_notes']=['REA rea_cli_sha256 names the scripts/rea.mjs launcher used by tools/rea/rea.ps1; dist/cli.js was an incorrect initial resolver candidate, not evidence of a changed binary.']
    save(OUT/'integrity-reconciled.json',result)
    print(json.dumps(dict(totals=result['totals'],docx=result['docx_summary']),ensure_ascii=False))
    print(json.dumps([x for x in checks if x['status']!='match'],ensure_ascii=False))


if __name__=='__main__':main()
