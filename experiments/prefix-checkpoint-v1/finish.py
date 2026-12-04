"""Generate the IS1 report and advance only the mutable project ledgers."""
import csv
from datetime import datetime, timezone, timedelta
import re
from statistics import median
from common import ROOT, OUT, PRIOR, read, sha
from audit import inspect, MUTABLE, BACKUPS

preserved, verified = inspect()
m = read(OUT / 'measured/summary.json')
memory = read(OUT / 'measured/memory.json')
report = ROOT / 'study/research-progress-2026-12-04-prefix-checkpoint.md'
lines = [
    '# IS1：生成视图前缀检查点与完整成本',
    '',
    '2026-12-04。本轮完成 E1 的隔离实验，契约保持 HC2-M1；未改日常插件、冻结核心或 ZIP。',
    '',
    '## 验证与计数',
    '',
    '- 2112 条继承来源去重为 2106 输入：2103 的非 work 完整输出三模式逐字节一致；3 条 CONFLICT 只有 SMT ideal_mask 不同，全部见证独立重放成立。',
    '- 60 个新增查询（12 条流、四族、k=8/16/32/64/128）全部 SAFE，三模式完整输出及状态一致，并通过独立拓扑全序重放。不是 60 个覆盖所有冲突类型的随机样本。',
    '- 25 项边界检查通过：初态/房间/载荷/上下文/调度变化、错误类型、非法历史、返回状态被调用方修改等。',
    '- 540 次完整计时、360 次准备阶段计时、36 次独立内存流。3 次重复不能作为 3 倍独立样本。',
    '',
    '## 完整成本',
    '',
    f"12 条完整增长流的 growth/baseline 配对比值中位数 {median(r['growth_ratio'] for r in m['flows']):.5f}；范围 "
    f"{min(r['growth_ratio'] for r in m['flows']):.5f}–{max(r['growth_ratio'] for r in m['flows']):.5f}，0/12 更慢。",
    '每项是先按同一流的三次完整执行取中位，再作配对；下表为每族每 k 的九次调用耗时中位数（毫秒）。',
    '',
    '| 任务族 | k | 无检查点 | 冷检查点 | 增长复用 |',
    '|---|---:|---:|---:|---:|',
]
for row in m['per_family_k']:
    t = row['median_ms']
    lines.append(f"| {row['family']} | {row['k']} | {t['baseline']:.3f} | {t['cold']:.3f} | {t['growth']:.3f} |")
lines += ['', '![完整成本曲线](../results/prefix-checkpoint-v1/2026-12-04/paired-cost.png)', '',
          '内存是 tracemalloc 跟踪的 Python 分配峰值，不等于进程 RSS，不覆盖 Z3 原生堆。每族为三条流的中位数，单位 MiB。',
          '', '| 任务族 | 无检查点 | 冷检查点 | 增长复用 |', '|---|---:|---:|---:|']
for family in ['server_prefix', 'stale_parent', 'rebind_freeze', 'local_chain']:
    values = [median(r['peak_bytes'] for r in memory if r['family'] == family and r['mode'] == mode) / 2**20
              for mode in ['baseline', 'cold', 'growth']]
    lines.append(f"| {family} | " + ' | '.join(f'{v:.3f}' for v in values) + ' |')
lines += [
    '', 'k=128 时准备阶段状态求值从 8376–8384 次降至 129 次。增长复用继续省去此前已保存的前缀；'
    '因果替代、上下文构造和前缀查找仍保留非线性工作，不能称整个检测器已线性化。',
    '',
    '## 失败、限制与归属',
    '',
    '首轮 validated 在 SMT 非唯一反例处停止，源码快照与 failure.json 原样保留。原算法额外 8 次重复也产生两种 ideal_mask；'
    '诊断中的 11 个反例均独立成立。最终协议仅对此类继承反例作显式修订，未改变新增集或正式计时。',
    '',
    '检查点键保留 Python 类型、初态、会话和完整事件前缀。只复用成功生成视图；因果替代与判定始终重算。'
    '这是经典状态记忆化的工程实现，不单独主张算法创新。实现限单线程隔离适配，尚无有界淘汰，长会话内存会增长；'
    '当前固定 12 对象、四种合成流的收益不能外推为全部工作负载或真实 UI 延迟。',
    '',
    '原交接“完整输出 100% 字节相等”对非唯一 SMT 见证不成立；本轮明确保留这一未达原措辞的差异。'
    'SAFE 状态及新增 60 查询保持原严格要求。有限回归不替代 ME1 理论与新颖性审查。',
    '',
    '## 复核入口',
    '',
    '- 协议：[PROTOCOL.md](../experiments/prefix-checkpoint-v1/PROTOCOL.md)',
    '- 最终回归：[summary.json](../results/prefix-checkpoint-v1/2026-12-04/validated-final/summary.json)',
    '- 完整计时：[summary.json](../results/prefix-checkpoint-v1/2026-12-04/measured/summary.json)',
    '- 初次差异：[witness-diagnostic.json](../results/prefix-checkpoint-v1/2026-12-04/witness-diagnostic.json)',
    '- 交付复核：python -B -X utf8 experiments/prefix-checkpoint-v1/audit.py',
    '',
    '下一步 E2 原生浮点边界，再 E3 证据总账。P4b–P9 总体保持未勾选。',
]
report.write_text('\n'.join(lines) + '\n', encoding='utf-8')
with (OUT / 'paired-cost.csv').open('w', encoding='utf-8', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(['family', 'k', 'baseline_median_ms', 'cold_median_ms', 'growth_median_ms'])
    for r in m['per_family_k']:
        writer.writerow([r['family'], r['k'], *[r['median_ms'][mode] for mode in ['baseline', 'cold', 'growth']]])
prior = read(PRIOR)
for name, backup in zip(MUTABLE, BACKUPS):
    src, dest = ROOT / name, ROOT / backup
    assert sha(src) == prior['artifacts'][name]
    assert not dest.exists()
    dest.write_bytes(src.read_bytes())
summary = ('IS1完成：2106继承输入语义一致（2103完整非work输出相等，3项非唯一SMT反例独立核验）；'
           '60新查询与独立重放一致、25边界通过。540完整计时、360准备计时、36内存流；'
           f"增长流配对耗时比值中位{median(r['growth_ratio'] for r in m['flows']):.5f}，"
           '内存峰值增加。仅前缀求值次数线性化，不主张全算法线性或缓存创新；未改插件。')
state = ROOT / MUTABLE[0]
text = state.read_text(encoding='utf-8')
assert '- revision：57' in text
branches = [line for line in text.splitlines() if line.startswith(('- 比较支线状态：', '- 本对话的比较学习支线：'))]
now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
text = re.sub(r'^- 更新时间（含时区）：.*$', f'- 更新时间（含时区）：{now}（Asia/Shanghai）', text, flags=re.M)
text = text.replace('- revision：57', '- revision：58', 1)
text = re.sub(r'^- 当前阶段：.*$', '- 当前阶段：IS1 / E1完成；接续E2浮点边界与E3证据总账，P4b–P9总体开放', text, flags=re.M)
text = re.sub(r'^- 当前状态：.*$', '- 当前状态：' + summary + ' 报告study/research-progress-2026-12-04-prefix-checkpoint.md。', text, flags=re.M)
text = text.replace('## 当前进度\n', '## 当前进度\n\n- 2026-12-04（IS1）：' + summary + '\n', 1)
text += '\n## 最近一次交接（2026-12-04 IS1）\n\n' + summary + '\n\n下一步：按已授权交接清单完成E2两版本原生浮点误差/阈值保护带验证，再完成E3只读证据汇总；E4/E5为可选，不自动展开。\n'
assert branches == [line for line in text.splitlines() if line.startswith(('- 比较支线状态：', '- 本对话的比较学习支线：'))]
state.write_text(text, encoding='utf-8')
plan = ROOT / MUTABLE[1]
text = plan.read_text(encoding='utf-8')
text = text.replace('最新进展（2026-12-03 MH1）', '前一阶段（2026-12-03 MH1）', 1)
pos = text.index('前一阶段（2026-12-03 MH1）')
text = text[:pos] + '最新进展（2026-12-04 IS1）：[前缀检查点与完整成本](research-progress-2026-12-04-prefix-checkpoint.md)。' + summary + ' P4b–P9总体继续开放。\n\n' + text[pos:]
plan.write_text(text, encoding='utf-8')
assert '- revision：58' in state.read_text(encoding='utf-8')
print('IS1 report and revision 58 saved')
