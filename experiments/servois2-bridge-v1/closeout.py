"""One-time revision-45 to revision-46 handoff; preserve unrelated branch lines."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
state_path = ROOT / '.research/STATE.md'
raw = state_path.read_bytes()
text = raw.decode('utf-8')
assert '- revision：45' in text and '- revision：46' not in text
backup = ROOT / '.research/verification/STATE-before-2026-12-02-sv1-rev45.md'
assert not backup.exists()
backup.write_bytes(raw)
kept = [line for line in text.splitlines() if line.startswith(('- 比较支线状态：', '- 本对话的比较学习支线：'))]
assert len(kept) == 2
now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')


def replace_line(prefix, new):
    global text
    text, count = re.subn(r'(?m)^' + re.escape(prefix) + r'[^\r\n]*', lambda _: new, text)
    assert count == 1, (prefix, count)


replace_line('- 更新时间（含时区）：', f'- 更新时间（含时区）：{now}（Asia/Shanghai）')
replace_line('- revision：', '- revision：46')
replace_line('- 当前阶段：', '- 当前阶段：SV1作者程序构建与受限HC2两操作桥接完成；主线继续剩余规则和强基线扩展，P4b–P9总体开放')
replace_line('- 当前状态：', '- 当前状态：2026-12-02 SV1：Servois2 ATVA2023 v1在工作区隔离构建并实际运行，原186源码不变，仅构建副本改1处Z3路径。作者4项自检通过；86不同两操作输入的主桥接与HC2及独立重放一致（19 SAFE、67 CONFLICT），三模式合计258调用，相等错误消融漏15例；7域外拒绝、86转移前提SAT。精确有理数词法失败和修订记录保留。未做多事件适配/HC2谓词合成/正式性能排名；旧23回退不变。报告study/research-progress-2026-12-02-servois2.md，回执results/servois2-bridge-v1/2026-12-02/delivery-verification.json；创新未确认。')
entry = '- 2026-12-02（SV1）：完成作者原归档实际构建、72个Ubuntu包与YAML固定、4项作者自检、86输入三模式258调用和86前提非空检查。主桥接通过有效性返回值保留普通状态等价，19 SAFE/67 CONFLICT；忽略有效性消融漏15例，7域外拒绝。完整逐查询成本分项记录，固定顺序单次运行不作性能排名；作者HC2域仅verify，未完成谓词合成和多事件。旧23回退、插件和比较支线保持。\n\n'
text = text.replace('## 当前进度', '## 当前进度\n\n' + entry, 1)
replace_line('- 当前优先动作：', '- 当前优先动作：SV1已完成作者程序构建与无历史两操作HC2桥接。下一轮先分析旧余2个必要顺序矛盾、17个同目标多写的便宜充分条件，固定新保留集并独立验证；外部基线随后扩展到可达上下文/多事件，不能以初态两两交换代替整体检查。P12/P18全文和逐规则重叠排查仍开放。')
replace_line('- 文献与规模：', '- 文献与规模：BM1冻结作者归档，SV1实际执行作者verify并用同域86输入核对。返回值插桩/辅助状态/SMT均属已有方法，本轮是基线和映射补强，不称创新。Servois2完整条件合成、准备成本摊销、五事件外/浮点/创建删除/长会话和正式广域网络仍待。')
replace_line('- 环境/运行状态：', '- 环境/运行状态：SV1编译、作者自检、映射和前提检查均已结束；本轮无新Blender运行。工具权限审查下原.venv Python3.11.9及WSL可用；WSL本地工具链位于tools/servois2-runtime-v1，未使用sudo或安装系统包。旧算法、CoDesign0.1及PCOMP保留；交付复核后无持续实验进程。')
handoff = '- 本轮完成（revision45→46，SV1）：作者程序运行和受限桥接完成，报告study/research-progress-2026-12-02-servois2.md；86输入非新增258样本，历史失败尝试保留。回执results/servois2-bridge-v1/2026-12-02/delivery-verification.json；备份.research/verification/STATE-before-2026-12-02-sv1-rev45.md。总体P4b–P9及创新开放；下一步便宜顺序矛盾/同目标多写条件与多事件外部语义对照。\n\n'
text = text.replace('## 最近一次交接', '## 最近一次交接\n\n' + handoff, 1)
assert all(line in text.splitlines() for line in kept)
state_path.write_bytes(text.encode('utf-8'))
assert state_path.read_bytes().decode('utf-8') == text

plan = ROOT / 'study/research-progress-2026-11-24.md'
raw_plan = plan.read_bytes()
plan_backup = ROOT / '.research/verification/progress-before-2026-12-02-sv1.md'
assert not plan_backup.exists(); plan_backup.write_bytes(raw_plan)
content = raw_plan.decode('utf-8')
old_label = '最新进展（2026-12-02收尾）：'
assert old_label in content
current = '最新进展（2026-12-02 SV1）：[Servois2实际运行与受限HC2桥接](research-progress-2026-12-02-servois2.md)完成：作者程序构建及4项自检、86不同输入三模式258调用、7域外拒绝、86前提SAT。主桥接19 SAFE/67 CONFLICT，相等错误消融漏15例；不是完整多事件适配或新颖性确认。旧23回退仍待，总体P4b–P9保持开放。\n\n'
content = content.replace(old_label, current + '前一阶段（2026-12-02 JE1收尾）：', 1)
content = content.replace('Servois2作者程序尚未执行，最终新颖性未确认', '截至该阶段Servois2作者程序尚未执行，最终新颖性未确认', 1)
plan.write_bytes(content.encode('utf-8'))
print('STATE revision 46 saved; two comparison branch lines preserved')
