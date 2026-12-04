"""Advance project state after the completed PO1 experiment, preserving old bytes."""
from datetime import datetime, timezone, timedelta
import re

from po_common import ROOT, OUT, read, sha


def main():
    observed = read(OUT/'observed/summary.json')
    checked = read(OUT/'validated-final/summary.json')
    measured = read(OUT/'measured/summary.json')
    assert observed['status'] == checked['status'] == measured['status'] == 'pass'
    assert observed['plans'] == 120 and observed['classifier_calls'] == 831
    assert checked['groups']['scripted_workflow']['call_flags'] == dict(multiple_assignment_shape=12, n2_used=6)
    assert measured['trace_executions'] == 720
    prior = read(ROOT/'results/servois2-multievent-v1/2026-12-03/delivery-verification.json')
    state_path = ROOT/'.research/STATE.md'
    plan_path = ROOT/'study/research-progress-2026-11-24.md'
    assert sha(state_path) == prior['artifacts']['.research/STATE.md']
    assert sha(plan_path) == prior['artifacts']['study/research-progress-2026-11-24.md']
    original, plan_original = state_path.read_bytes(), plan_path.read_bytes()
    state, plan = original.decode('utf-8'), plan_original.decode('utf-8')
    assert re.search(r'^- revision：49\s*$', state, re.M)
    backup = ROOT/'.research/verification/STATE-before-2026-12-03-po1-rev49.md'
    oldplan = ROOT/'.research/verification/progress-before-2026-12-03-po1.md'
    assert not backup.exists() and not oldplan.exists()
    backup.write_bytes(original)
    oldplan.write_bytes(plan_original)
    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    concise = ('PO1脚本化三端持续编辑完成：48主轨迹+4控制，120真实规划入口/831实际检测调用，去重36/374；'
        '108三模式比较、359独立边集尝试及699逻辑端步骤/360轮末核对通过。主集114规划仅6次N2使用（同一任务家族），'
        'C10排除0，强基线检测126→120；控制1次C10。720离线轨迹/1710规划计时active/精简N2约1.00329，27/48更慢。'
        '保留C9被误归因C10的初次断言失败，任务与算法未改。无新宿主/TCP，报告study/research-progress-2026-12-03-protocol-opportunities.md。')
    replacements = {
        '- 更新时间（含时区）：': f'- 更新时间（含时区）：{now}（Asia/Shanghai）',
        '- revision：': '- revision：50',
        '- 当前阶段：': '- 当前阶段：PO1协议实际机会与成本完成；下一阶段为精简N2的零引导历史双轮宿主验证，P4b–P9总体开放',
        '- 当前状态：': '- 当前状态：2026-12-03 ' + concise + '不默认接入全部规则，创新未确认。',
        '- 当前优先动作：': '- 当前优先动作：在隔离宿主适配中参数化引导历史长度，复用PO1的零历史、首轮3操作/次轮2操作任务；旧host-prefix-v1硬编码2条引导历史，不能直接补成7事件或截断历史。先验证精简N2实际触发任务，并保留独立修改/正常联动控制。',
        '- 主算法随后：': '- 主算法随后：PO1主集只有本地连续修改与他人绑定合并任务使用N2；6次调用对应同一任务家族的2规模×3调度，不能推成真实用户分布。C10主集0排除、仅定向控制命中，继续保持离线候选；保留原11回退，不为清零合成例追加规则。',
        '- 下一算法验收：': '- 下一算法验收：宿主前先用原生成base/parent和独立参照冻结双轮输入及OC1/精简N2结果；相同输入核对可行性、最少边和SAFE状态。通过后用三个独立后台Blender进程记录真实消息、原生driver逐步结果、重复/乱序/重连与拒绝留存；保存场景并只读重开。范围超过5事件必须UNKNOWN，不改原日常插件。',
        '- 文献与规模：': '- 文献与规模：SV2有限2–3事件外部映射和PO1脚本化协议机会均已交付；非完整条件合成、真实用户研究或新创新证明。N2局部节省源于已验证必要顺序，AE1整体未优于精简N2。P12/P18全文、逐规则重叠、五事件外/浮点/创建删除/长会话/广域网络、P4b–P9正式收尾仍待。',
        '- 环境/运行状态：': '- 环境/运行状态：本轮捆绑Python及固定HC2/AE1依赖实际执行，观察/最终验证/计时进程均退出0；无运行中实验、无新Blender或网络进程。归因首轮断言失败保留在validated，正确核验在validated-final。SV2的14825非可变交付文件核验一致；STATE和主清单按授权增补并备份，比较支线保留。',
    }
    for prefix, value in replacements.items():
        state, count = re.subn('^' + re.escape(prefix) + r'[^\r\n]*', lambda _: value, state, flags=re.M)
        assert count == 1, (prefix, count)
    def insert_heading(text, heading, content):
        pattern = re.escape(heading) + r'(\r*\n)'
        text, count = re.subn(pattern, lambda m: heading + m[1] + m[1] + content + m[1], text, count=1)
        assert count == 1, heading
        return text
    state = insert_heading(state, '## 当前进度', '- 2026-12-03（PO1）：' + concise + 'P4b–P9与新颖性继续开放。')
    state = insert_heading(state, '## 验证与运行中任务', '- PO1新增入口：experiments/protocol-opportunities-v1/README.md、PROTOCOL.md；results/protocol-opportunities-v1/2026-12-03/observed、validated（失败留存）、validated-final、measured及delivery-verification.json。120源码路径/480阶段快照；主集与定向控制、内部检测与整批规划分列。')
    state = insert_heading(state, '## 最近一次交接', '- 本轮完成（revision49→50，PO1）：' + concise + '回执results/protocol-opportunities-v1/2026-12-03/delivery-verification.json；备份.research/verification/STATE-before-2026-12-03-po1-rev49.md。下一步精简N2零引导历史的隔离宿主验证，整体清单与创新未完成。')
    state_path.write_bytes(state.encode('utf-8'))
    marker = '最新进展（2026-12-03 SV2）：'
    assert plan.count(marker) == 1
    newline = '\r\n' if '\r\n' in plan else '\n'
    latest = ('最新进展（2026-12-03 PO1）：[协议实际规划机会](research-progress-2026-12-03-protocol-opportunities.md)完成：'
        '52脚本轨迹、120规划/831检测，去重36/374；108比较与699逻辑端步骤通过。主集114规划只有6次N2使用，C10排除0，'
        '检测126→120。720离线轨迹/1710规划计时AE1/精简N2约1.00329、27/48更慢；保留误归因C10的断言失败。'
        '下一步精简N2零引导历史双轮宿主验证；本轮无新宿主/TCP，不默认接入，P4b–P9与创新开放。')
    plan = plan.replace(marker, latest + newline + newline + '前一阶段（2026-12-03 SV2）：', 1)
    plan_path.write_bytes(plan.encode('utf-8'))
    print('PO1_STATE_REVISION_50')


if __name__ == '__main__': main()
