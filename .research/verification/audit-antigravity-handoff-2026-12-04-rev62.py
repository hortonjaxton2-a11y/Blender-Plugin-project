"""Read-only revision-62 handoff audit; --seal registers this one handoff once."""
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
DOC = ROOT / 'study/antigravity-handoff-2026-12-04-rev62.md'
OLD_DOC = ROOT / 'study/codex-handoff-2026-12-03-rev57.md'
PRIOR = ROOT / 'results/me1-theory-audit-v1/2026-12-04/delivery-verification.json'
PACKAGE_BASELINE = HERE / '2026-11-24-preparation-audit.json'
RECEIPT = HERE / '2026-12-04-antigravity-handoff-rev62.json'
MUTABLE = ['.research/STATE.md', 'study/research-progress-2026-11-24.md']
BACKUPS = ['.research/verification/STATE-before-2026-12-04-antigravity-handoff-rev61.md',
           '.research/verification/plan-before-2026-12-04-antigravity-handoff-rev61.md']
BRANCHES = ('- 比较支线状态：', '- 本对话的比较学习支线：')


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def save(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + '\n', encoding='utf-8')


def check():
    r, prior = read(RECEIPT), read(PRIOR)
    assert r['revision'] == 62 and r['latest_experiment_revision'] == prior['revision'] == 61
    assert len(prior['artifacts']) == 26522 and r['inherited_historical_gap_references'] == 8
    for p, expected in r['artifacts'].items():
        assert sha(ROOT / p) == expected, p
    for p, expected in prior['artifacts'].items():
        if p in MUTABLE:
            assert sha(ROOT / BACKUPS[MUTABLE.index(p)]) == expected, p
        else:
            assert r['artifacts'][p] == expected, p
    assert r['artifacts'][PRIOR.relative_to(ROOT).as_posix()] == sha(PRIOR)
    package = read(PACKAGE_BASELINE)['package']
    assert sha(ROOT / 'dist/CoDesign-0.1.0.zip') == package['archive_sha256']
    for name, item in package['files'].items():
        assert sha(ROOT / 'plugin/co_design' / name) == item['sha256'], name
    before = (ROOT / BACKUPS[0]).read_text(encoding='utf-8')
    state = (ROOT / MUTABLE[0]).read_text(encoding='utf-8')
    plan = (ROOT / MUTABLE[1]).read_text(encoding='utf-8')
    assert '- revision：61' in before and '- revision：62' in state
    assert [x for x in before.splitlines() if x.startswith(BRANCHES)] == [x for x in state.splitlines() if x.startswith(BRANCHES)]
    for code in ['P4b', 'P5', 'P6', 'P7', 'P8', 'P9']:
        assert f'- [ ] **{code}：' in plan
    links = []
    for target in re.findall(r'\]\(([^)]+)\)', DOC.read_text(encoding='utf-8')):
        if target.startswith(('http:', 'https:', '#')):
            continue
        path = (DOC.parent / target.split('#')[0]).resolve()
        assert path.is_file(), target
        relative = path.relative_to(ROOT).as_posix()
        assert relative in r['artifacts'] or path == RECEIPT, relative
        links.append(relative)
    assert '实验成果截止 revision 61' in DOC.read_text(encoding='utf-8')
    return dict(status='pass_with_inherited_disclosed_gaps', revision=62,
                latest_experiment_revision=61, artifacts=len(r['artifacts']),
                inherited_immutable_artifacts=len(prior['artifacts']) - len(MUTABLE) + 1,
                local_links_checked=len(links), unique_link_targets=len(set(links)),
                revision_61_backups_match=True, preserved_comparison_branches=True,
                inherited_historical_gap_references=8, package_matches_20261124=True,
                plugin_source_files_match_20261124=len(package['files']), new_experiments=0)


def seal():
    assert not RECEIPT.exists(), 'handoff already sealed'
    prior = read(PRIOR)
    assert prior['status'] == 'pass_with_inherited_disclosed_gaps'
    assert '- revision：61' in (ROOT / MUTABLE[0]).read_text(encoding='utf-8')
    for p, expected in prior['artifacts'].items():
        assert sha(ROOT / p) == expected, p
    for p, b in zip(MUTABLE, BACKUPS):
        dest = ROOT / b
        if not dest.exists():
            dest.write_bytes((ROOT / p).read_bytes())
        assert sha(dest) == prior['artifacts'][p]
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    entry = ('按用户要求交接回Antigravity，新增study/antigravity-handoff-2026-12-04-rev62.md，'
             '汇总rev57→61的IS1/FP1/TS1/TA1及原交接修正、复核入口和下一步隔离数值协议清单。'
             '本次仅交接登记，无新实验，研究成果仍截止rev61。')
    state_path = ROOT / MUTABLE[0]
    text = state_path.read_text(encoding='utf-8')
    branches = [x for x in text.splitlines() if x.startswith(BRANCHES)]
    text = re.sub(r'^- 更新时间（含时区）：.*$', f'- 更新时间（含时区）：{stamp}（Asia/Shanghai）', text, flags=re.M)
    text = text.replace('- revision：61', '- revision：62', 1)
    text = re.sub(r'^- 当前阶段：.*$', '- 当前阶段：TA1限定交付完成并交接Antigravity；下一实验为FP1守卫接入隔离宿主协议', text, flags=re.M)
    text = re.sub(r'^(- 当前状态：.*)$', lambda m: m.group(1) + ' 交接入口study/antigravity-handoff-2026-12-04-rev62.md。', text, flags=re.M)
    text = text.replace('## 当前进度\n', '## 当前进度\n\n- 2026-12-04（交接登记）：' + entry + '\n', 1)
    text += '\n## 最近一次交接（2026-12-04 Antigravity / revision 62）\n\n' + entry + '\n\n'
    text += ('交接前在新进程运行TA1只读审计通过；随后两份rev61总账保存原字节备份，'
             '本交接另有.research/verification/2026-12-04-antigravity-handoff-rev62.json及配套只读核验。'
             '旧实验和回执保持原字节，历史8条版本引用缺口继续披露。\n\n'
             '下一步仍是先冻结新隔离协议，再验证非整数数值守卫、映射域外拒绝、预算未知、'
             '原ID→重提ID→最终处置及双版保存重开。已核对的集成障碍：旧peer整数捕获、'
             '旧inspect精确数值比较、TA1 UNKNOWN返回字段不兼容MH1直接读取counts/base_label。'
             '不要只换函数名后宣称接入完成，不改原封存文件。P4b/P5–P9保持开放；没有新宿主或网络作业待接管。\n')
    assert branches == [x for x in text.splitlines() if x.startswith(BRANCHES)]
    state_path.write_text(text, encoding='utf-8')
    plan_path = ROOT / MUTABLE[1]
    text = plan_path.read_text(encoding='utf-8')
    assert '最新进展（2026-12-04 TA1）' in text
    text = text.replace('最新进展（2026-12-04 TA1）', '前一阶段（2026-12-04 TA1）', 1)
    pos = text.index('前一阶段（2026-12-04 TA1）')
    text = text[:pos] + ('最新进展（2026-12-04交接登记）：[交接回Antigravity](antigravity-handoff-2026-12-04-rev62.md)。'
                         + entry + '\n\n') + text[pos:]
    plan_path.write_text(text, encoding='utf-8')
    artifacts = {p: h for p, h in prior['artifacts'].items() if p not in MUTABLE}
    artifacts[PRIOR.relative_to(ROOT).as_posix()] = sha(PRIOR)
    package_paths = [PACKAGE_BASELINE, ROOT / 'dist/CoDesign-0.1.0.zip']
    package_paths += [ROOT / 'plugin/co_design' / name for name in read(PACKAGE_BASELINE)['package']['files']]
    for path in [DOC, OLD_DOC, Path(__file__), *package_paths, *[ROOT / p for p in MUTABLE + BACKUPS]]:
        artifacts[path.relative_to(ROOT).as_posix()] = sha(path)
    result = dict(kind='research_handoff_only', created_at=stamp, revision=62,
                  latest_experiment_revision=61, status='checks_pending', new_experiments=0,
                  prior_receipt=PRIOR.relative_to(ROOT).as_posix(), inherited_historical_gap_references=8,
                  mutable_backup_map=dict(zip(MUTABLE, BACKUPS)), artifacts=artifacts)
    save(RECEIPT, result)
    result['checks'] = check()
    result['status'] = result['checks']['status']
    save(RECEIPT, result)
    return result['checks']


if __name__ == '__main__':
    assert sys.argv[1:] in [[], ['--seal']], 'usage: audit-antigravity-handoff-2026-12-04-rev62.py [--seal]'
    print(json.dumps(seal() if '--seal' in sys.argv else check(), ensure_ascii=False))
