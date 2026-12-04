"""Publish TS1 evidence navigation and update the already-backed project ledgers."""
from datetime import datetime, timezone, timedelta
import re
from synthesize import ROOT, OUT, DOC, PRIOR, MUTABLE, BACKUPS, read, sha

summary = read(OUT / 'summary.json')
resolution = read(OUT / 'reconciliation.json')
assert resolution['counts'] == dict(matched_file_or_historical_copy=24, runtime_match=10,
                                    known_helper_version_gap=3, historical_ledger_copy_not_located=5)
old = read(PRIOR)
for p, backup in zip(MUTABLE, BACKUPS):
    assert sha(ROOT / p) == sha(ROOT / backup) == old['artifacts'][p]

ledger = DOC / 'experiment-ledger.md'
text = ledger.read_text(encoding='utf-8')
assert '## 补核后的最终口径' not in text
text = text.replace('## 本轮文件核验', '## 首次文件扫描', 1)
text += '''
## 补核后的最终口径

上述42条初始未定位引用已逐项处理：24条定位到字节一致的文件/历史副本，
10条经现有WSL Ubuntu直接读取运行时文件后匹配；剩余8条不冒充字节通过：

- 5条属于旧版可变总账，未在本轮限定备份路径找到完全一致的历史字节。
- 3条指向同一旧版SV1交付辅助脚本closeout.py；原回执哈希与当前脚本不同，
  该差异在OC1/AE1就已记录。本轮不修改脚本或旧回执，不猜测差异成因。

因此193236条哈希引用中，193228条有匹配的当前文件或留存内容，8条为披露的历史版本缺口；
这不是193236个实验输入。FP1最新链的26424项非可变产物全部匹配。
补核见[reconciliation.json](../../results/thesis-evidence-v1/2026-12-04/reconciliation.json)；
逐项缺口指针也保存在其中。旧总账不是最新研究状态的权威来源。

统计字段约定：unique/input/case须结合该行契约理解；comparison是模式比较，
smt_query/check是求解/检测调用，timed_*是含重复的成本样本，blend/reopened是文件/重开次数，
new与inherited分列。FP1的scene是数值场景，不是一次多用户会话。
'''
ledger.write_text(text, encoding='utf-8')

gaps = [r for r in resolution['checks'] if r['status'] in
        ['known_helper_version_gap', 'historical_ledger_copy_not_located']]
lines = [
    '# TS1：论文证据总账与交接必做项收束',
    '',
    '2026-12-04。交接清单 E1、E2、E3 已完成各自限定交付；总体课题 P4b–P9 与最终原创性仍开放。',
    '没有同步修改正式开题/论文正文，也没有把未验收的总体目标勾选完成。',
    '',
    '## 三张主表',
    '',
    '1. [实验规模、独立参照与统计口径](experiment-ledger.md)',
    '2. [消融、反例与负结果索引](counterexamples.md)',
    '3. [原创候选与既有方法边界、P5–P9验收对照](contribution-boundaries.md)',
    '',
    '## 本轮实际完成',
    '',
    '- IS1：2106继承输入判定一致，60新查询独立重放通过，25边界检查。3个继承SMT反例并非逐字节相同，已独立验证。',
    '  540完整计时中，12条增长流耗时比值中位0.06718；Python分配峰值增加。'
    '  [完整报告与成本曲线](../research-progress-2026-12-04-prefix-checkpoint.md)。',
    '- FP1：363不同数值场景、双版两模式1452最终执行、32只读重开。默认FCurve是额外误差来源；'
    '  无映射模式每版232放行/131数值拒收，放行分支和1e-5容差均满足，42分支翻转均拒收。'
    '  前两轮修订保留，保护带尚未接入网络。[完整报告](../research-progress-2026-12-04-float-boundary.md)。',
    '- TS1：33研究阶段、35回执、193236条哈希引用；最新26424项不可变证据匹配。'
    '  193228条引用定位到匹配内容，8条旧版本引用缺口单列。未重跑历史宿主或作者工具。',
    '',
    '## 两处会影响论文表述的统计修正',
    '',
    'ME1约355倍只对应k=16宽并发组的1个SAFE输入，该组共20输入；全组配对比值中位约0.78175。'
    '1415→178为全部90个规划输入的检测调用总数；其中7个多次检查输入的子集是1332→95。'
    '依据[原始记录重算](../../results/thesis-evidence-v1/2026-12-04/corrections.json)，旧封存报告保持原样，后续正文采用此处明确分母。',
    '',
    '## 明确披露的历史缺口',
    '',
    '| 原回执 | 字段指针 | 分类 |',
    '|---|---|---|',
]
for row in gaps:
    lines.append(f"| [{row['source'].split('/')[1]}](../../{row['source']}) | {row['pointer']} | "
                 + ('旧总账版本未定位' if row['status'] == 'historical_ledger_copy_not_located' else '同一旧辅助脚本版本差异') + ' |')
lines += [
    '',
    '限定路径包括项目 .research/verification、相关实验源码与当轮source-snapshot。'
    '5份旧总账版本和1份旧辅助脚本版本的缺口不应被掩盖，也不能据此推断核心实验结果已损坏。'
    '最新链与本轮源码/原始结果仍逐字节核验。',
    '',
    '## 复核与下一步',
    '',
    '只读复核入口：python -B -X utf8 experiments/thesis-evidence-v1/audit.py；'
    '需当前Windows Python可调用现有WSL Ubuntu读取旧运行时哈希，不启动作者实验。',
    '',
    '建议下一轮先独立细审ME1三项性质的前提和完整证明，再将FP1无映射前提与NUMERIC_GUARD'
    '接入隔离宿主协议、关联拒绝/重提日志。另P12/P18全文缺口继续限制最终查新结论。'
    '这些是后续任务，本轮没有将它们记为完成；E4/E5可选支线未自动展开。',
]
(DOC / 'README.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')

entry = ('TS1完成E3限定收束：33研究阶段、35封存回执、193236哈希引用；193228定位匹配，'
         '8条历史版本引用缺口单列（5旧总账版本、同一旧辅助脚本3处引用），最新26424不可变产物通过。'
         '三张证据表及P5–P9验收对照保存，修正ME1单例355倍与90/7规划分母；'
         'E1/E2已封存，P4b–P9总体及最终原创性仍开放。')
state = ROOT / MUTABLE[0]
text = state.read_text(encoding='utf-8')
assert '- revision：59' in text
branches = [x for x in text.splitlines() if x.startswith(('- 比较支线状态：', '- 本对话的比较学习支线：'))]
now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
text = re.sub(r'^- 更新时间（含时区）：.*$', f'- 更新时间（含时区）：{now}（Asia/Shanghai）', text, flags=re.M)
text = text.replace('- revision：59', '- revision：60', 1)
text = re.sub(r'^- 当前阶段：.*$', '- 当前阶段：交接必做E1–E3限定交付完成；正式论文验收、ME1独立理论细审及数值协议接入待推进', text, flags=re.M)
text = re.sub(r'^- 当前状态：.*$', '- 当前状态：' + entry + ' 入口study/thesis-evidence-2026-12-04/README.md。', text, flags=re.M)
text = text.replace('## 当前进度\n', '## 当前进度\n\n- 2026-12-04（TS1）：' + entry + '\n', 1)
text += '\n## 最近一次交接（2026-12-04 TS1 / revision 60）\n\n' + entry + '\n\n'
text += ('当前结论：IS1仅前缀状态记忆化有条件收益；FP1发现默认FCurve模型缺口，'
         '无映射双版本数值守卫通过但未接入网络；TS1不是理论或原创性认证。\n\n'
         '下一轮建议动作：先冻结ME1三项性质独立细审范围，逐引理核对语义前提/位复杂度/求解预算；'
         '再单独冻结FP1保护带接入隔离宿主协议的实验，保留域外拒绝及重提日志。'
         'P4b全文缺口、总体P5–P9和正式汇报同步继续开放。E4/E5可选支线未执行。\n')
assert branches == [x for x in text.splitlines() if x.startswith(('- 比较支线状态：', '- 本对话的比较学习支线：'))]
state.write_text(text, encoding='utf-8')
plan = ROOT / MUTABLE[1]
text = plan.read_text(encoding='utf-8').replace('最新进展（2026-12-04 FP1）', '前一阶段（2026-12-04 FP1）', 1)
pos = text.index('前一阶段（2026-12-04 FP1）')
text = text[:pos] + '最新进展（2026-12-04 TS1）：[证据总账与贡献定界](thesis-evidence-2026-12-04/README.md)。' + entry + '\n\n' + text[pos:]
plan.write_text(text, encoding='utf-8')
assert '- revision：60' in state.read_text(encoding='utf-8')
for code in ['P4b', 'P5', 'P6', 'P7', 'P8', 'P9']:
    assert f'- [ ] **{code}：' in plan.read_text(encoding='utf-8')
print('TS1 three tables, disclosed historical gaps, and revision 60 saved')
