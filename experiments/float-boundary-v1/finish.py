"""FP1 scoped report and byte-backed ledger update."""
from datetime import datetime, timezone, timedelta
import re
from run import ROOT, OUT, PRIOR, read, sha
from audit import inspect, MUTABLE, BACKUPS

preserved, verified = inspect()
data = read(OUT / 'summary.json')['results']
lines = [
    '# FP1：Blender 原生浮点、驱动映射与阈值保护带',
    '',
    '2026-12-04。完成 E2 的受控实验。363 个不同场景 × 两版本 × 两种映射模式 = 1452 次最终场景执行；'
    '不是 1452 个独立输入。32 份场景由另 4 个后台进程只读重开；最终共 8 个进程正常退出。',
    '',
    '## 发现与结果',
    '',
    '默认驱动不仅有表达式：4.5.15 附有 GENERATOR，5.2.3 附有两点 BEZIER FCurve。'
    '后者可在表达式转换为 float32 后再产生数值偏差。只有先明确无映射点、无 modifier，原有表达式误差模型才适用。',
    '',
    '| Blender | 模式 | 场景 | 数值放行 | 数值保护带拒收 | 映射域外 | 分支翻转 | 模型界越界 |',
    '|---|---|---:|---:|---:|---:|---:|---:|',
]
for version, variants in data.items():
    for variant, s in variants.items():
        lines.append(f"| {version} | {variant} | {s['cases']} | {s['accepted']} | {s['numeric_guard']} | "
                     f"{s['unsupported_mapping']} | {s['branch_mismatch']} | {s['bounds_failures']} |")
s = data['5.2.3']['identity']
lines += [
    '',
    f"无映射模式每版放行 {s['accepted']}/363，拒收 {s['numeric_guard']}/363；所有放行样本分支一致、"
    '输出误差 ≤ 1e-5。每版观察到的 42 次分支翻转均位于拒收区。两个版本无映射模式的全部对象读数差异场景数：'
    f"{verified['identity_cross_version_differences']}；默认模式差异场景数：{verified['default_cross_version_differences']}。",
    '',
    f"无映射仿射链叶输出的实测最大绝对误差约 {float(s['affine_max_output_error']):.9g}；"
    f"含分支翻转时最大输出误差约 {float(s['max_output_error']):.9g}。这两个数是有限测试集最大值，不能称普遍上界。"
    '大尺度输入也可能超出固定绝对容差，不能仅凭权重小就认为安全。',
    '',
    '## 判据与适用范围',
    '',
    '根误差包含 float64 转换和 float32 写入；仿射节点按输入误差、系数转换、gamma_m 双精度运算界和'
    '末次单精度舍入逐层传播。选择节点仅在 |c-tau| > E_c + |float(tau)-tau| 时放行分支，等值与带内拒收；'
    '叶输出的误差界还须 ≤ 1e-5。无法确定分支时，误差范围包含两支。',
    '',
    '这个推导以有限、无溢出、IEEE 最近舍入、指定简单表达式运算为前提；不是对 Blender 全部求值路径的形式化证明。'
    '全部读数可表示为 binary32、全部驱动 valid/simple，是本轮观察证据，不能从中推断所有内部算术精度。',
    '',
    '保护带仅在本轮隔离模型中验证；未接入网络协议或日常插件。默认映射因未纳入误差模型被整体标为域外，'
    '该拒收不能计成数值判据覆盖收益。将来的接入必须显式验证映射前提或建立映射误差界。',
    '',
    '## 完整保留的两次修订',
    '',
    '首轮 4.5.15 完成 363 场景，5.2.3 在第 22 场景停止：误差 2.2349e-8 超过界 1.4921e-8。'
    '独立诊断把额外偏差定位到 FCurve，而非未经验证地归因于 float32 中间乘加。',
    '',
    '第二轮 verified 的 4.5.15 identity 仍带 GENERATOR，导致 363 项全部域外。其 pass 只表示运行断言通过，'
    '不算双版非空数值验证。最终 verified-final 清空两类映射，新增非空放行断言；全部旧源码、结果和失败保留，'
    '不把重复执行计作新增样本。epsilon、输入与误差公式均未为通过而放宽。',
    '',
    '## 来源与复核',
    '',
    '求值图读取按 [官方 Depsgraph API](https://docs.blender.org/api/4.5/bpy.types.Depsgraph.html)；'
    'simple expression 可使用原生求值器，见 [官方驱动文档](https://docs.blender.org/manual/en/latest/animation/drivers/drivers_panel.html)。'
    '源码层路径参照 [Blender fcurve_driver.cc](https://github.com/blender/blender/blob/main/source/blender/blenkernel/intern/fcurve_driver.cc)，'
    'main 分支仅作路径说明，未用它冒充两个本地二进制的精确源码版本。',
    '',
    '- [实验协议及修订](../experiments/float-boundary-v1/PROTOCOL.md)',
    '- [最终原始结果入口](../results/float-boundary-v1/2026-12-04/verified-final/summary.json)',
    '- [映射诊断](../results/float-boundary-v1/2026-12-04/precision-diagnostic-5.2.3.json)',
    '- 只读复核：python -B -X utf8 experiments/float-boundary-v1/audit.py',
    '',
    'P5/P8 获得数值边界证据，但总体 P4b–P9 不自动勾选。下一步 E3 统计口径与贡献边界总表。',
]
(ROOT / 'study/research-progress-2026-12-04-float-boundary.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
prior = read(PRIOR)
for name, backup in zip(MUTABLE, BACKUPS):
    src, dest = ROOT / name, ROOT / backup
    assert sha(src) == prior['artifacts'][name] and not dest.exists()
    dest.write_bytes(src.read_bytes())
summary = ('FP1完成：363不同场景、双版本×两映射1452最终执行、32只读重开，8进程退出0。'
           '定位5.2.3默认Bézier映射额外误差；无映射模式每版232放行、131数值拒收，'
           '42分支翻转均拒收；默认映射域外分列。两轮修订与初次失败保留，未接入日常插件。')
state = ROOT / MUTABLE[0]
text = state.read_text(encoding='utf-8')
assert '- revision：58' in text
branches = [x for x in text.splitlines() if x.startswith(('- 比较支线状态：', '- 本对话的比较学习支线：'))]
now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
text = re.sub(r'^- 更新时间（含时区）：.*$', f'- 更新时间（含时区）：{now}（Asia/Shanghai）', text, flags=re.M)
text = text.replace('- revision：58', '- revision：59', 1)
text = re.sub(r'^- 当前阶段：.*$', '- 当前阶段：IS1 / E1与FP1 / E2完成；接续E3证据总账，P4b–P9总体开放', text, flags=re.M)
text = re.sub(r'^- 当前状态：.*$', '- 当前状态：' + summary + ' 报告study/research-progress-2026-12-04-float-boundary.md。', text, flags=re.M)
text = text.replace('## 当前进度\n', '## 当前进度\n\n- 2026-12-04（FP1）：' + summary + '\n', 1)
text += '\n## 最近一次交接（2026-12-04 FP1）\n\n' + summary + '\n\n下一步：完成已授权E3全链路封存回执只读核对、独立样本/调用/宿主次数分列、消融反例索引与贡献定界。总体清单保持未勾选。\n'
assert branches == [x for x in text.splitlines() if x.startswith(('- 比较支线状态：', '- 本对话的比较学习支线：'))]
state.write_text(text, encoding='utf-8')
plan = ROOT / MUTABLE[1]
text = plan.read_text(encoding='utf-8').replace('最新进展（2026-12-04 IS1）', '前一阶段（2026-12-04 IS1）', 1)
pos = text.index('前一阶段（2026-12-04 IS1）')
text = text[:pos] + '最新进展（2026-12-04 FP1）：[浮点与映射边界](research-progress-2026-12-04-float-boundary.md)。' + summary + ' P4b–P9总体继续开放。\n\n' + text[pos:]
plan.write_text(text, encoding='utf-8')
assert '- revision：59' in state.read_text(encoding='utf-8')
print('FP1 report and revision 59 saved')
