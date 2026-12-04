"""TS1 read-only reconstruction. --write creates only new evidence and rev59 backups."""
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'results/thesis-evidence-v1/2026-12-04'
DOC = ROOT / 'study/thesis-evidence-2026-12-04'
PRIOR = ROOT / 'results/float-boundary-v1/2026-12-04/delivery-verification.json'
MUTABLE = ['.research/STATE.md', 'study/research-progress-2026-11-24.md']
BACKUPS = ['.research/verification/STATE-before-2026-12-04-ts1-rev59.md',
           '.research/verification/plan-before-2026-12-04-ts1-rev59.md']
HEX = re.compile(r'[0-9a-f]{64}\Z')
from catalog import STAGES


def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))


def save(p, v):
    Path(p).write_text(json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n', encoding='utf-8')


def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def receipts():
    rows = []
    for name, directory, contract, reference, fields in STAGES:
        base = ROOT / 'results' / directory
        paths = sorted(p for p in base.glob('*/*verification.json') if 'attempt' not in p.parent.name)
        primary = [p for p in paths if p.name == 'delivery-verification.json']
        if not primary:
            primary = [p for p in paths if p.name == 'verification.json']
        assert len(primary) == 1, (name, primary)
        p = primary[0]
        data = read(p)
        metrics = {k: data[k] for k in fields}
        # Preserve declared scalar units/keys; do not invent a global sample denominator.
        if name in ['OS3', 'OS4']:
            assert data['mode_comparisons'] % 4 == 0
            metrics['inputs_from_four_modes'] = data['mode_comparisons'] // 4
        rows.append(dict(stage=name, directory=directory, contract=contract, reference=reference,
                         path=p.relative_to(ROOT).as_posix(), sha256=sha(p), metrics=metrics,
                         supplementary=[x.relative_to(ROOT).as_posix() for x in paths if x != p]))
    return rows


def inventory(catalog):
    prior = read(PRIOR)
    preserved = {p: h for p, h in prior['artifacts'].items() if p not in MUTABLE}
    preserved[PRIOR.relative_to(ROOT).as_posix()] = sha(PRIOR)
    cache = {}
    def current(path):
        path = path.resolve()
        relative = path.relative_to(ROOT).as_posix()
        if relative not in cache:
            target = ROOT / BACKUPS[MUTABLE.index(relative)] if relative in MUTABLE else path
            cache[relative] = sha(target)
        return cache[relative]
    for p, h in preserved.items():
        assert current(ROOT / p) == h, p
    content = defaultdict(list)
    for p, h in cache.items():
        content[h].append(p)
    for p in BACKUPS:
        content[current(ROOT / p)].append(p)
    reconciliation = read(ROOT / 'results/project-audit-v1/2026-12-01/integrity-reconciled.json')
    old_checks = {r['expected']: r for r in reconciliation['checks'] if 'path' in r}
    docs, exceptions = [], []
    sources = sorted({r['path'] for r in catalog} | {p for r in catalog for p in r['supplementary']})
    counters = Counter()
    def check(digest, declared, source, pointer, local):
        counters['references'] += 1
        candidates = []
        if declared:
            p = Path(declared)
            candidates = [p] if p.is_absolute() else [ROOT / p, source.parent / p,
                         ROOT / 'experiments' / source.parent.parent.name / p]
        if not candidates and digest in old_checks:
            candidates = [ROOT / old_checks[digest]['path']]
        for candidate in candidates:
            if candidate.is_file() and ROOT in candidate.resolve().parents:
                actual = current(candidate)
                if actual == digest:
                    counters['current_match'] += 1
                    local['current_match'] += 1
                    return
        if digest in content:
            counters['sealed_content_match'] += 1
            local['sealed_content_match'] += 1
            # This is historical content preservation, not a claim of same-path equality.
            if declared:
                exceptions.append(dict(source=source.relative_to(ROOT).as_posix(), pointer=pointer,
                                       declared=declared, expected=digest, status='sealed_content_match',
                                       copy=content[digest][0]))
            return
        counters['unresolved'] += 1
        local['unresolved'] += 1
        exceptions.append(dict(source=source.relative_to(ROOT).as_posix(), pointer=pointer,
                               declared=declared, expected=digest, status='unresolved'))
    def visit(value, source, pointer, local, hint=None):
        if isinstance(value, dict):
            handled = set()
            if isinstance(value.get('sha256'), str) and HEX.fullmatch(value['sha256']):
                path = next((value[k] for k in ['path', 'file', 'relative_path', 'local_path'] if isinstance(value.get(k), str)), hint)
                check(value['sha256'], path, source, pointer + '/sha256', local)
                handled.add('sha256')
            for k, v in value.items():
                if isinstance(v, str) and HEX.fullmatch(v) and k not in handled:
                    path = value.get(k[:-7]) if k.endswith('_sha256') else None
                    if not isinstance(path, str):
                        path = k if '/' in k or '\\' in k or '.' in k else None
                    check(v, path, source, pointer + '/' + k, local)
                elif k not in handled:
                    visit(v, source, pointer + '/' + k, local, k)
        elif isinstance(value, list):
            for i, v in enumerate(value):
                visit(v, source, pointer + '/' + str(i), local)
    for p in sources:
        local = Counter()
        visit(read(ROOT / p), ROOT / p, '', local)
        docs.append(dict(path=p, sha256=sha(ROOT / p), counts=dict(local)))
    return dict(status='inventory_complete', documents=docs, counts=dict(counters), exceptions=exceptions,
                observed_files=cache, prior_preserved=len(preserved))


def corrections():
    base = ROOT / 'results/multievent-scale-v1/2026-12-03'
    detect = read(base / 'measured/detect_paired.json')
    narrow = [r for r in detect if r['tier_k'] == 16 and r['regime'] == 'R_concurrent' and r['statuses']['exact_summary'] == 'SAFE']
    assert len(narrow) == 1
    plans = read(base / 'validated/planning_records.json')
    hard = [r for r in plans if r['staged_counts']['checks'] > 1]
    assert len(plans) == 90 and len(hard) == 7
    return dict(k16_concurrent_total=20, k16_concurrent_safe=len(narrow),
                narrow_sample=narrow[0], general_group=read(base / 'measured/summary.json')['detect_by_tier_regime']['k16_R_concurrent'],
                all_plans=dict(n=len(plans), staged=sum(r['staged_counts']['checks'] for r in plans),
                               cegar=sum(r['cegar_counts']['checks'] for r in plans)),
                multi_check_plans=dict(n=len(hard), staged=sum(r['staged_counts']['checks'] for r in hard),
                                      cegar=sum(r['cegar_counts']['checks'] for r in hard)))


def table(catalog, inv, corr):
    lines = ['# 实验规模、独立参照与统计口径总表', '',
             '2026-12-04。表内数字来自各阶段封存回执的指定字段；本轮核验字节与引用，'
             '没有重跑所有历史语义实验。字段名是可机器追踪的统计单位，不得跨行直接求和。', '',
             '| 阶段 | 契约族 | 回执字段与计数 | 参照/验证范围 |',
             '|---|---|---|---|']
    for r in catalog:
        metrics = '; '.join(f'{k}={json.dumps(v, ensure_ascii=False, separators=(",", ":"))}' for k, v in r['metrics'].items()) or '诊断与文件核验，不新增主样本'
        lines.append(f"| [{r['stage']}](../../{r['path']}) | {r['contract']} | {metrics} | {r['reference']} |")
    ratio = corr['narrow_sample']['ratios']['exact_vs_bfs']
    lines += ['', '## 必须保留的分母与口径', '',
              '1. SR1/SR2 的快照效果、RR1 的响应式、HC1、HC2-S1、HC2-M1 不属于同一契约；即使载荷相同也不能混为一次验证。',
              '2. 继承、重解释、消融、模式比较、solver调用与计时重复都不是新增独立样本。实验内独立生成输入也不代表统计独立或真实用户代表性。',
              '3. HC2 的9275是比较次数，包含继承和重复；早先A1已核对对应1855条调用、1186个不同输入。不要把9275写成样本量。',
              '4. UNKNOWN、UNKNOWN_GUARD、范围外、预算停止、正常拒绝和运行失败分列。SAFE比例不是成功率，拒绝也不自动是过度协调。',
              '5. 网络消息、去重提案、提交轮、原生求值步骤、保存/重开文件分别计量；重开文件不是新增协同会话。',
              f"6. ME1 的约{1/ratio:.1f}倍对应 k=16 宽并发组仅1个SAFE输入（该组共20输入）；"
              f"全组配对比值中位数为{corr['general_group']['median_ratios']['exact_vs_bfs']:.6f}，不能把单例提升写成全组提升。",
              '7. ME1 的1415→178是全部90规划输入的检测总调用；7个需多次检查的子集为1332→95。'
              '规划调用数、单次耗时与完整搜索时间不能混写。',
              '8. IS1新集60个均SAFE；三次重复只用于配对计时。FP1为363不同场景、1452最终执行，'
              '另有保留的失败/修订轮次，不叠加成独立样本。', '',
              '## 本轮文件核验', '',
              f"扫描{len(inv['documents'])}份研究回执，解析{inv['counts']['references']}条哈希引用；"
              f"最新链的{inv['prior_preserved']}项不可变文件逐字节通过。",
              f"当前路径匹配{inv['counts'].get('current_match',0)}，封存同字节副本匹配"
              f"{inv['counts'].get('sealed_content_match',0)}，未定位{inv['counts'].get('unresolved',0)}。"
              '后两类不能表述为原路径全部一致。细项见 inventory.json；总账按启动时rev59备份核验。',
              '',
              '数据：[catalog.json](../../results/thesis-evidence-v1/2026-12-04/catalog.json)、'
              '[inventory.json](../../results/thesis-evidence-v1/2026-12-04/inventory.json)、'
              '[ME1口径重算](../../results/thesis-evidence-v1/2026-12-04/corrections.json)。']
    return '\n'.join(lines) + '\n'


def main(write=False):
    if write:
        assert not OUT.exists()
        prior = read(PRIOR)
        for p, b in zip(MUTABLE, BACKUPS):
            assert sha(ROOT / p) == prior['artifacts'][p]
            assert not (ROOT / b).exists()
            (ROOT / b).write_bytes((ROOT / p).read_bytes())
        OUT.mkdir(parents=True)
    catalog = receipts()
    inv, corr = inventory(catalog), corrections()
    summary = dict(status='inventory_complete', stages=len(catalog), receipts=len(inv['documents']),
                   counts=inv['counts'], prior_preserved=inv['prior_preserved'], corrections=corr)
    if write:
        for name, value in [('catalog', catalog), ('inventory', inv), ('corrections', corr), ('summary', summary)]:
            save(OUT / f'{name}.json', value)
        (DOC / 'experiment-ledger.md').write_text(table(catalog, inv, corr), encoding='utf-8')
        paths = list(HERE.glob('*.py')) + list(HERE.glob('*.md'))
        hashes = {}
        for p in paths:
            rel = p.relative_to(ROOT)
            dest = OUT / 'snapshot' / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(p.read_bytes())
            hashes[rel.as_posix()] = sha(p)
        save(OUT / 'plan.lock.json', dict(sources=hashes, prior_receipt_sha256=sha(PRIOR),
                                        receipts={r['path']:r['sha256'] for r in inv['documents']}))
    else:
        assert summary == read(OUT / 'summary.json')
        assert catalog == read(OUT / 'catalog.json')
        assert inv == read(OUT / 'inventory.json')
    print(json.dumps({k:v for k,v in summary.items() if k != 'corrections'}, ensure_ascii=False))


if __name__ == '__main__':
    main('--write' in sys.argv)
