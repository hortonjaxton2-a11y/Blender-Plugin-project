"""CoDesign 0.2 Blender Add-on: HC2-M1-FP2 dependency conflict detection, CEGAR batch coordination, and restricted undo."""
bl_info = {
    'name': 'CoDesign 0.2 · 依赖语义协同建模实验室',
    'author': 'Blender Collaboration Research Project',
    'version': (0, 2, 0),
    'blender': (4, 5, 0),
    'location': '3D View > Sidebar > CoDesign 0.2',
    'description': '多输入仿射/Select 原生驱动、双层摘要与偏序协调规划、原生浮点/映射守卫及受限协同撤销',
    'category': '3D View',
}

import atexit
from pathlib import Path
import subprocess
import sys
import time
import uuid

import bpy
from bpy.app.handlers import persistent
from bpy.props import BoolProperty, EnumProperty, IntProperty, PointerProperty, StringProperty

from .session import SESSION, Session, log_directory

runtime = None
host_process = None
host_output = None
notice = ''


def stop_host():
    global host_process, host_output
    if host_process and host_process.poll() is None:
        host_process.terminate()
        try:
            host_process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            host_process.kill()
            host_process.wait(timeout=3)
    host_process = None
    if host_output:
        host_output.close()
        host_output = None


def start_host(host, port, token, policy='hc2_v02', z3_path=''):
    global host_process, host_output
    if host_process and host_process.poll() is None:
        raise ValueError('本窗口已启动服务')
    python = Path(sys.prefix) / ('bin/python.exe' if sys.platform == 'win32' else 'bin/python3')
    if not python.is_file():
        raise ValueError('未找到 Blender 捆绑 Python，可通过外部命令启动 transport.py')
    folder = log_directory()
    host_output = (folder / 'server-console.log').open('a', encoding='utf-8')
    options = {'creationflags': subprocess.CREATE_NO_WINDOW} if sys.platform == 'win32' else {}
    cmd = [
        str(python),
        str(Path(__file__).with_name('transport.py')),
        '--host', host,
        '--port', str(port),
        '--token', token,
        '--policy', policy,
        '--log', str(folder / f'server-{time.time_ns()}.jsonl'),
    ]
    if z3_path.strip():
        cmd += ['--z3-path', z3_path.strip()]
    host_process = subprocess.Popen(cmd, stdout=host_output, stderr=subprocess.STDOUT, **options)


@persistent
def before_load(_):
    global runtime
    if runtime:
        runtime.close()
        runtime = None


def timer():
    global notice
    if runtime and runtime.connected:
        try:
            scn = bpy.context.scene
            if hasattr(scn, 'codesign_v2'):
                runtime.batch_mode = scn.codesign_v2.batch_mode
                runtime.tick(scn.codesign_v2.auto_sync)
        except ValueError as exc:
            runtime.status = str(exc)
        except Exception as exc:
            notice = str(exc)
            runtime.close()
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == 'VIEW_3D':
                area.tag_redraw()
    return 0.1


class CoDesignV2Settings(bpy.types.PropertyGroup):
    host: StringProperty(name='服务端 IP', default='127.0.0.1')
    port: IntProperty(name='端口', default=18766, min=1024, max=65535)
    user: StringProperty(name='用户名', default='Designer')
    token: StringProperty(name='连接口令', default='')
    lan: BoolProperty(name='允许局域网连接', default=False)
    policy: EnumProperty(
        name='并发协调策略',
        items=[
            ('hc2_v02', 'HC2 v0.2 (摘要+CEGAR+数值守卫)', '默认双层摘要判定、最少边偏序协调与原生浮点保护带'),
            ('rw_v01', 'RW v0.1 (历史读写集基线)', '初版字段级读写集合交集基线'),
            ('object_lock', 'Object Lock (对象/分量锁基线)', '粗粒度对象与连通依赖分量互斥基线'),
        ],
        default='hc2_v02',
    )
    z3_path: StringProperty(name='可选 Z3 路径', default='', subtype='DIR_PATH')
    auto_sync: BoolProperty(name='自动提交（停止编辑后）', default=True)
    batch_mode: BoolProperty(name='批次暂存模式（支持 parent 链与多端偏序协调）', default=False)
    driver_kind: EnumProperty(
        name='驱动类型',
        items=[
            ('affine', '仿射驱动 (1-2 源)', 'X = b + w1*S1.x (+ w2*S2.x)'),
            ('select', '条件选择驱动 (Select)', 'X = Low.x if Ctrl.x < tau else High.x'),
        ],
        default='affine',
    )
    source1: PointerProperty(name='源 1 / 控制源', type=bpy.types.Object)
    source2: PointerProperty(name='源 2 (可选)', type=bpy.types.Object)
    low_obj: PointerProperty(name='低分支源 (< tau)', type=bpy.types.Object)
    high_obj: PointerProperty(name='高分支源 (>= tau)', type=bpy.types.Object)
    weight1_q: StringProperty(name='权重 1 (支持分式如 1/3)', default='1')
    weight2_q: StringProperty(name='权重 2 (支持分式如 2/7)', default='0')
    bias_or_tau_q: StringProperty(name='偏移 b / 阈值 tau', default='0')
    undo_revision: IntProperty(name='撤销版本号 (0=最近本人提交)', default=0, min=0, max=999999)
    export_path: StringProperty(name='导出文件', subtype='FILE_PATH')


class CODESIGNV2_OT_action(bpy.types.Operator):
    bl_idname = 'codesign_v2.action'
    bl_label = 'CoDesign 0.2'
    action: StringProperty()

    def execute(self, context):
        global runtime, notice
        s = context.scene.codesign_v2
        try:
            if self.action == 'host':
                if len(s.token) < 8:
                    s.token = uuid.uuid4().hex[:16]
                start_host('0.0.0.0' if s.lan else '127.0.0.1', s.port, s.token, s.policy, s.z3_path)
                notice = f'服务已启动 ({s.policy})；稍后点击连接'
            elif self.action == 'stop_host':
                before_load(None)
                stop_host()
                notice = '本机服务已停止；审计日志保留'
            elif self.action == 'connect':
                if runtime and runtime.connected:
                    raise ValueError('请先断开现有连接')
                if len(s.token) < 8:
                    raise ValueError('请填写至少 8 位连接口令')
                if any(o.get(SESSION) for o in context.scene.objects):
                    bpy.ops.wm.save_as_mainfile(
                        filepath=str(log_directory() / f'before-rejoin-{time.time_ns()}.blend'),
                        copy=True,
                    )
                runtime = Session(s.host, s.port, s.token, s.user)
                runtime.batch_mode = s.batch_mode
                notice = ''
            elif self.action == 'disconnect':
                before_load(None)
                notice = '已断开连接；本地场景与恢复日志保留'
            else:
                if not runtime:
                    raise ValueError('请先连接协同会话')
                runtime.batch_mode = s.batch_mode
                if self.action == 'publish':
                    runtime.publish(list(context.selected_objects))
                elif self.action == 'submit':
                    runtime.tick(auto=True, force=True)
                elif self.action == 'flush_batch':
                    runtime.flush_batch()
                elif self.action == 'bind':
                    if not context.active_object:
                        raise ValueError('请先选择激活目标对象')
                    if s.driver_kind == 'affine':
                        if not s.source1:
                            raise ValueError('请指定源 1')
                        runtime.bind_affine(
                            context.active_object, s.source1, s.weight1_q, s.bias_or_tau_q,
                            source2=s.source2, weight2=s.weight2_q,
                        )
                    else:
                        runtime.bind_select(
                            context.active_object, s.source1, s.bias_or_tau_q, s.low_obj, s.high_obj,
                        )
                elif self.action == 'unbind':
                    if not context.active_object:
                        raise ValueError('请先选择目标对象')
                    runtime.unbind_freeze(context.active_object)
                elif self.action == 'undo':
                    runtime.request_undo(s.undo_revision if s.undo_revision > 0 else None)
                elif self.action == 'remote':
                    runtime.resolve(retry=False)
                elif self.action == 'retry':
                    runtime.resolve(retry=True)
                elif self.action == 'export':
                    path = (
                        bpy.path.abspath(s.export_path)
                        if s.export_path
                        else str(log_directory() / f'export-v2-{time.time_ns()}.json')
                    )
                    runtime.export(path)
                    notice = '已导出：' + path
                elif self.action == 'open_logs':
                    bpy.ops.wm.path_open(filepath=str(log_directory()))
            self.report({'INFO'}, notice or '已执行')
        except Exception as exc:
            notice = str(exc)
            self.report({'ERROR'}, notice)
            return {'CANCELLED'}
        return {'FINISHED'}


def button(layout, label, action, icon='NONE'):
    op = layout.operator('codesign_v2.action', text=label, icon=icon)
    op.action = action


class CODESIGNV2_PT_panel(bpy.types.Panel):
    bl_label = 'CoDesign 0.2 · 依赖语义实验室'
    bl_idname = 'CODESIGNV2_PT_panel'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'CoDesign 0.2'

    def draw(self, context):
        layout = self.layout
        s = context.scene.codesign_v2
        layout.label(text='HC2-M1-FP2 · 原生驱动 / 偏序协调 / 受限撤销', icon='CONSTRAINT')
        if notice:
            for off in range(0, min(len(notice), 150), 30):
                layout.label(text=notice[off:off + 30])
        connected = runtime and runtime.connected
        if not connected:
            for field in ('user', 'host', 'port', 'token', 'policy', 'z3_path', 'lan'):
                layout.prop(s, field)
            row = layout.row(align=True)
            button(row, '启动本机服务', 'host', 'PLAY')
            button(row, '连接', 'connect', 'LINKED')
        else:
            box = layout.box()
            box.label(text=f'版本 r{runtime.revision} · {runtime.policy} ({runtime.solver_backend})', icon='LINKED')
            box.label(text='在线：' + ', '.join(runtime.users))
            if runtime.staged_server_count:
                box.label(text=f'服务端批次待协调提案：{runtime.staged_server_count} 条', icon='SORTTIME')
            for off in range(0, min(len(runtime.status), 150), 30):
                box.label(text=runtime.status[off:off + 30])

            layout.prop(s, 'auto_sync')
            layout.prop(s, 'batch_mode')
            row = layout.row(align=True)
            row.enabled = bool(runtime.cid and not runtime.conflict)
            button(row, '发布所选', 'publish', 'EXPORT')
            button(row, '提交/暂存修改', 'submit', 'FILE_REFRESH')
            if s.batch_mode or runtime.staged_server_count:
                button(layout, '执行批次偏序协调提交', 'flush_batch', 'CHECKMARK')

            if runtime.conflict:
                cbox = layout.box()
                cbox.alert = True
                cbox.label(text=f"拦截类别：{runtime.conflict.get('category')}", icon='ERROR')
                reason = runtime.conflict.get('reason', '')
                for off in range(0, min(len(reason), 150), 28):
                    cbox.label(text=reason[off:off + 28])
                button(cbox, '采用服务端权威状态', 'remote')
                if runtime.conflict.get('operation') is not None:
                    button(cbox, '按新上下文重提（自动关联原ID）', 'retry')

            dbox = layout.box()
            dbox.label(text='原生无映射参数化驱动 (支持精确分式)')
            dbox.prop(s, 'driver_kind')
            dbox.prop(s, 'source1')
            if s.driver_kind == 'affine':
                dbox.prop(s, 'weight1_q')
                dbox.prop(s, 'source2')
                dbox.prop(s, 'weight2_q')
                dbox.prop(s, 'bias_or_tau_q', text='偏移 b')
            else:
                dbox.prop(s, 'bias_or_tau_q', text='阈值 tau')
                dbox.prop(s, 'low_obj')
                dbox.prop(s, 'high_obj')
            row = dbox.row(align=True)
            row.enabled = not runtime.conflict
            button(row, '绑定活动对象', 'bind', 'DRIVER')
            button(row, '显式冻结解绑', 'unbind', 'UNLINKED')

            ubox = layout.box()
            last_my = runtime.my_commits[-1] if runtime.my_commits else 0
            ubox.label(text=f'受限协同撤销（最近本人提交: r{last_my}）')
            ubox.prop(s, 'undo_revision')
            button(ubox, '执行反事实受限协同撤销', 'undo', 'LOOP_BACK')

            layout.prop(s, 'export_path')
            row = layout.row(align=True)
            button(row, '导出状态/关联日志', 'export', 'FILE_TEXT')
            button(row, '日志目录', 'open_logs', 'FILE_FOLDER')
            button(layout, '断开（保留场景）', 'disconnect', 'UNLINKED')

        if host_process and host_process.poll() is None:
            layout.label(text='本机服务运行中 · 口令：' + s.token)
            button(layout, '停止本机服务', 'stop_host', 'PAUSE')


CLASSES = (CoDesignV2Settings, CODESIGNV2_OT_action, CODESIGNV2_PT_panel)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.codesign_v2 = PointerProperty(type=CoDesignV2Settings)
    bpy.app.handlers.load_pre.append(before_load)
    bpy.app.timers.register(timer, persistent=True)
    atexit.register(stop_host)


def unregister():
    before_load(None)
    stop_host()
    atexit.unregister(stop_host)
    if bpy.app.timers.is_registered(timer):
        bpy.app.timers.unregister(timer)
    if before_load in bpy.app.handlers.load_pre:
        bpy.app.handlers.load_pre.remove(before_load)
    del bpy.types.Scene.codesign_v2
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
