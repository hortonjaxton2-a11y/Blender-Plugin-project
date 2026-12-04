"""One-time SV2 report/state handoff; reads finished evidence before any update."""
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'results/servois2-multievent-v1/2026-12-03'


def main():
    summary = json.loads((OUT / 'validated/summary.json').read_text(encoding='utf-8'))
    rows = json.loads((OUT / 'validated/records.json').read_text(encoding='utf-8'))
    assert summary['status'] == 'pass' and len(rows) == 150 and summary['author_calls'] == 1221
    kinds = sum((Counter(row['checks_by_kind']) for row in rows), Counter())
    initial_misses, pair_misses = len(summary['initial_only_false_safe']), len(summary['pair_only_false_safe'])
    report = ROOT / 'study/research-progress-2026-12-03-servois2-multievent.md'
    content = report.read_text(encoding='utf-8')
    assert content.count('<!-- SV2_RESULTS -->') == content.count('<!-- SV2_COSTS -->') == 1
    table = f'''完整主运行退出码为 0，150 个不同输入的外部判定全部与 HC2 子集检测器及独立全排列参照一致。

| 核验项 | 实际结果 |
|---|---|
| 不同输入 | 150，其中新增 64、继承 86 |
| 判定 | SAFE {summary['statuses'].get('SAFE', 0)}，CONFLICT {summary['statuses'].get('CONFLICT', 0)} |
| 作者 verify 调用 | 1,221：合法性 {kinds['legality']}，交换性 {kinds['swap']} |
| 作者转移前提非空检查 | 1,221 次 SAT，未出现空前提接受 |
| 有序前缀状态/合法性对照 | 1,091 个；每个分别做 SAT / 否定目标 UNSAT，合计 2,182 次 SMT check-sat |
| 域外控制 | 12 个，全部明确拒绝 |
| 只检查空前缀的消融 | {initial_misses} 个错误 SAFE |
| 删除 probe、只检查操作对的消融 | {pair_misses} 个错误 SAFE |

两组消融可能重叠，不把它们相加当成不同案例数。具体名称与逐前缀见证保留在原始结果。主运行中没有 solver UNKNOWN、超时或未处理解析失败；这些结论只覆盖固定验证集。'''
    costs = ['| 项目 | 单输入中位数（秒） | 150 输入合计（秒） |', '|---|---:|---:|']
    for key, label in [('encoding_seconds', '编码全部前缀'), ('spec_io_seconds', '规格写入'),
        ('author_seconds', '作者进程启动及验证'), ('author_output_recording_seconds', '作者输出落盘'),
        ('result_processing_seconds', '作者结果解析'), ('complete_query_seconds', '上述判定工作小计'),
        ('offline_reference_seconds', '两套独立模型参照'), ('offline_diagnostic_seconds', '前缀及非空诊断'),
        ('harness_seconds', '其余验证框架开销'), ('query_wall_seconds', '整个输入验证实际墙钟')]:
        value = summary['costs'][key]
        costs.append(f'| {label} | {value["median"]:.6f} | {value["total"]:.3f} |')
    costs.append(f'\n一次性环境/来源核验、模块加载和输入准备另外耗时 {summary["offline_setup_seconds"]:.3f} 秒。各分项中位数不能直接相加；总时间以逐输入墙钟记录为准。')
    content = content.replace('<!-- SV2_RESULTS -->', table).replace('<!-- SV2_COSTS -->', '\n'.join(costs))
    report.write_text(content, encoding='utf-8')

    state_path = ROOT / '.research/STATE.md'
    plan_path = ROOT / 'study/research-progress-2026-11-24.md'
    original = state_path.read_bytes()
    state = original.decode('utf-8').replace('\r\n', '\n')
    assert '- revision：48' in state and len(re.findall(r'^- revision：', state, re.M)) == 1
    backup = ROOT / '.research/verification/STATE-before-2026-12-03-sv2-rev48.md'
    backup_plan = ROOT / '.research/verification/progress-before-2026-12-03-sv2.md'
    assert not backup.exists() and not backup_plan.exists()
    backup.write_bytes(original)
    backup_plan.write_bytes(plan_path.read_bytes())
    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    concise = (f'SV2有限外部多事件对照完成：150不同输入（64新），1221作者调用、1221非空SAT与1091前缀对照一致；'
               f'初态限定消融漏{initial_misses}，仅操作对消融漏{pair_misses}。固定作者186源码和运行时摘要；'
               '保留实数类型首轮失败及42调用试跑。单次诊断成本不作性能排名；无新宿主/规则/插件。'
               '报告study/research-progress-2026-12-03-servois2-multievent.md；下一步代表性三端协议轨迹，P4b–P9及创新仍开放。')
    replacements = {
        '- 更新时间（含时区）：': f'- 更新时间（含时区）：{now}（Asia/Shanghai）',
        '- revision：': '- revision：49',
        '- 当前阶段：': '- 当前阶段：SV2有限外部多事件语义对照完成；下一阶段为三端持续编辑轨迹与实际机会，P4b–P9总体开放',
        '- 当前状态：': '- 当前状态：2026-12-03 ' + concise,
        '- 当前优先动作：': '- 当前优先动作：固定三端连续编辑的受限脚本任务，保留原始生成视图和原协议调用频率；先记录实际检测查询、N2必要顺序/C10入口排除与完整回退，再决定是否接入。定向故障例、脚本任务与真实用户分布分列；不人为制造重复查询。',
        '- 主算法随后：': '- 主算法随后：AE1全语料仍11回退（3来源重定义、8历史交织），旧25剩6、最早旧42剩4；保留完整回退与历史权限，不以清零合成语料为目标。只有轨迹或外部对照证据指出价值才新增规则。',
        '- 下一算法验收：': '- 下一算法验收：新轨迹先固定任务和次数，按HC2原调用捕获完整输入；同输入比较无缓存/精简N2/AE1与独立参照，保持可行性、最少边数和SAFE状态一致。未触发机会也如实报告。五事件外返回UNKNOWN，不通过截历史伪装支持长会话；通过后再开展隔离宿主实验。',
        '- 文献与规模：': '- 文献与规模：SV2已覆盖2–3对象/2–3互未观察事件及附加DAG顺序，150输入含86继承；未覆盖历史替代、初态绑定、控制/多输入/四事件、参数化条件合成或协调边搜索。P12/P18全文、逐规则重叠、五事件外/浮点/创建删除/长会话/广域网络仍待；不得把探针适配或一般交换组合当成已证创新。',
        '- 环境/运行状态：': '- 环境/运行状态：本轮Windows执行器及WSL作者程序已实际运行；受限进程看不到Ubuntu时改由可访问本机WSL的进程执行，未重装或改系统配置。原固定二进制/链接库和186作者文件一致；首轮Real常量类型错误在作者调用前拦住并保留，修正试跑及主实验均退出0。所有实验结束；无新Blender或网络运行。',
    }
    for prefix, value in replacements.items():
        state, count = re.subn('^' + re.escape(prefix) + r'[^\n]*', lambda _: value, state, flags=re.M)
        assert count == 1, (prefix, count)
    state = state.replace('## 当前进度\n', '## 当前进度\n\n- 2026-12-03（SV2）：' + concise + '\n', 1)
    state = state.replace('## 验证与运行中任务\n', '## 验证与运行中任务\n\n- SV2新增入口：experiments/servois2-multievent-v1/README.md、PROTOCOL.md；results/servois2-multievent-v1/2026-12-03/validated/summary.json、delivery-verification.json。主运行150输入，试跑及失败分列；作者SMT/前缀/独立参照均有原始记录。\n', 1)
    state = state.replace('## 最近一次交接\n', '## 最近一次交接\n\n- 本轮完成（revision48→49，SV2）：' + concise + '回执results/servois2-multievent-v1/2026-12-03/delivery-verification.json；备份.research/verification/STATE-before-2026-12-03-sv2-rev48.md。AE1的922产物更新前一致，仅本状态和主清单按本轮授权增补，比较支线逐行保留。\n', 1)
    state_path.write_bytes(state.replace('\n', '\r\n').encode('utf-8') if b'\r\n' in original else state.encode('utf-8'))
    planbytes = plan_path.read_bytes()
    plan = planbytes.decode('utf-8').replace('\r\n', '\n')
    marker = '最新进展（2026-12-03 AE1）：'
    assert plan.count(marker) == 1
    latest = ('最新进展（2026-12-03 SV2）：[外部多事件语义对照](research-progress-2026-12-03-servois2-multievent.md)完成有限交付：'
              f'150不同输入（64新）、1221作者调用/非空SAT、1091前缀状态与合法性对照通过；初态限定消融漏{initial_misses}、仅操作对消融漏{pair_misses}。'
              '范围为2–3对象/事件、无观察历史和单输入仿射；没有参数化条件合成或性能排名。下一步三端持续编辑真实调用记录，不改旧11回退/日常插件；P4b–P9及创新仍开放。\n\n')
    plan = plan.replace(marker, latest + '前一阶段（2026-12-03 AE1）：', 1)
    plan_path.write_bytes(plan.replace('\n', '\r\n').encode('utf-8') if b'\r\n' in planbytes else plan.encode('utf-8'))
    print('SV2_STATE_REVISION_49')


if __name__ == '__main__':
    main()
