"""Close TA1 after evidence checks, preserving both revision-60 ledger bytes."""
import re
from common import ROOT, HERE, OUT, PRIOR, MUTABLE, BACKUPS, read, save, sha, now
from audit import audit, REPORT


def main():
    assert not (OUT / 'delivery-verification.json').exists(), 'TA1 already sealed'
    pages = [8, 9, 10, 12, 13, 14, 15]
    source_paths = [OUT / 'karp-1972-reprint.pdf'] + [OUT / f'karp-page-{p}.png' for p in pages]
    save(OUT / 'sources.json', dict(checked_at=now(),
         primary_paper=dict(title='Richard M. Karp, Reducibility Among Combinatorial Problems (1972), 2010 reprint',
                            url='https://www.cs.umd.edu/~gasarch/BLOGPAPERS/Karp.pdf',
                            inspected_pdf_pages_1_based=pages,
                            used_original_pages=[89, 94, 95],
                            scope='binary input encoding, completeness main theorem, 0-1 equation KNAPSACK'),
         official_solver_docs=[
             'https://z3prover.github.io/api/html/group__capi.html',
             'https://microsoft.github.io/z3guide/programming/Parameters/'],
         access_notes=['Web PDF screenshot failed; downloaded reprint with Windows Invoke-WebRequest and rendered locally.',
                       'Python urllib TLS verification failed; verification was not disabled. Windows HTTPS download succeeded.'],
         local_files={p.relative_to(ROOT).as_posix(): sha(p) for p in source_paths}))
    verified = audit(require_receipt=False)
    prior = read(PRIOR)
    for p, b in zip(MUTABLE, BACKUPS):
        assert sha(ROOT / p) == sha(ROOT / b) == prior['artifacts'][p], p

    entry = ('TA1完成ME1三项性质限定细审：2056新检测输入与独立前缀参照一致；'
             '12规划输入穷举49152直接边集、1618执行闭包，最少边数一致；'
             '40归约/600整数子集核对、2求解点与59规划调用位置UNKNOWN注入通过，'
             '90继承规划输入两模式180对正常输出一致。确认旧staged基线会将UNKNOWN误记为无解，'
             '新增隔离预算守卫；补跨偏序成功前缀唯一性论证，收窄相位区间、位复杂度及子句充分性表述。')
    state = ROOT / MUTABLE[0]
    text = state.read_text(encoding='utf-8')
    assert '- revision：60' in text
    prefixes = ('- 比较支线状态：', '- 本对话的比较学习支线：')
    branches = [x for x in text.splitlines() if x.startswith(prefixes)]
    text = re.sub(r'^- 更新时间（含时区）：.*$', f'- 更新时间（含时区）：{now()}（Asia/Shanghai）', text, flags=re.M)
    text = text.replace('- revision：60', '- revision：61', 1)
    text = re.sub(r'^- 当前阶段：.*$', '- 当前阶段：TA1理论细审与预算边界限定交付完成；下一步FP1数值守卫接入隔离宿主协议', text, flags=re.M)
    text = re.sub(r'^- 当前状态：.*$', '- 当前状态：' + entry + ' 报告study/research-progress-2026-12-04-me1-theory-audit.md。', text, flags=re.M)
    text = text.replace('## 当前进度\n', '## 当前进度\n\n- 2026-12-04（TA1）：' + entry + '\n', 1)
    text += '\n## 最近一次交接（2026-12-04 TA1 / revision 61）\n\n' + entry + '\n\n'
    text += ('本轮限定结论：独立有限重放与手写论证支持当前HC2-M1；不是形式化认证或原创性认证。'
             '70子句中43条有SAFE方案作3562对非空检查，27条来自无解输入；'
             '未知注入不代表真实超时发生。原ME1、插件、ZIP及TS1封存文件保持不变，'
             '继承8条历史版本引用缺口继续披露。\n\n'
             '交付入口：study/research-progress-2026-12-04-me1-theory-audit.md；'
             '证明审查：experiments/me1-theory-audit-v1/THEORY_REVIEW.md；'
             '原始结果及回执：results/me1-theory-audit-v1/2026-12-04/。\n\n'
             '下一步：先冻结FP1无映射数值守卫接入隔离宿主协议的输入和验收，'
             '使用TA1保守规划预算边界；验证NUMERIC_GUARD/UNSUPPORTED_FCURVE拒绝、'
             '原操作→重提ID→最终处置日志关联、双版本原生数值与保存重开一致性。'
             '本轮没有启动新宿主/网络实验。P4b全文缺口、总体P5–P9、正式正文同步与最终原创性仍开放；E4/E5未展开。\n')
    assert branches == [x for x in text.splitlines() if x.startswith(prefixes)]
    state.write_text(text, encoding='utf-8')
    plan = ROOT / MUTABLE[1]
    text = plan.read_text(encoding='utf-8')
    assert '最新进展（2026-12-04 TS1）' in text
    text = text.replace('最新进展（2026-12-04 TS1）', '前一阶段（2026-12-04 TS1）', 1)
    pos = text.index('前一阶段（2026-12-04 TS1）')
    text = text[:pos] + ('最新进展（2026-12-04 TA1）：[理论细审与预算边界](research-progress-2026-12-04-me1-theory-audit.md)。'
                         + entry + ' 下一步为FP1数值守卫与拒绝/重提关联的隔离协议实验。\n\n') + text[pos:]
    plan.write_text(text, encoding='utf-8')
    for code in ['P4b', 'P5', 'P6', 'P7', 'P8', 'P9']:
        assert f'- [ ] **{code}：' in plan.read_text(encoding='utf-8')
    assert '- revision：61' in state.read_text(encoding='utf-8')

    artifacts = {p: h for p, h in prior['artifacts'].items() if p not in MUTABLE}
    artifacts[PRIOR.relative_to(ROOT).as_posix()] = sha(PRIOR)
    paths = list(HERE.rglob('*')) + list(OUT.rglob('*')) + [REPORT]
    paths += [ROOT / p for p in MUTABLE + BACKUPS]
    for path in paths:
        if path.is_file() and '__pycache__' not in path.parts:
            artifacts[path.relative_to(ROOT).as_posix()] = sha(path)
    receipt = dict(stage='TA1', created_at=now(), status='checks_pending', revision=61,
                   prior_receipt=PRIOR.relative_to(ROOT).as_posix(),
                   inherited_historical_gap_references=8, checks=verified, artifacts=artifacts)
    save(OUT / 'delivery-verification.json', receipt)
    receipt['checks'] = audit()
    receipt['status'] = 'pass_with_inherited_disclosed_gaps'
    save(OUT / 'delivery-verification.json', receipt)
    print(f"TA1 revision 61 sealed; {len(artifacts)} artifacts; inherited gaps disclosed")


if __name__ == '__main__':
    main()
