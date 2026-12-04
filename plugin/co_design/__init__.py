"""CoDesign 0.1: small-scene collaboration with explainable conflict handling."""
bl_info = {
    'name': 'CoDesign · 协同建模实验室',
    'author': 'Blender Collaboration Research Project',
    'version': (0, 1, 0), 'blender': (4, 5, 0),
    'location': '3D View > Sidebar > CoDesign',
    'description': '双端协同、历史上下文冲突检测与 X 仿射依赖实验',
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
from bpy.props import BoolProperty, FloatProperty, IntProperty, PointerProperty, StringProperty

from .session import Session, log_directory, SESSION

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


def start_host(host, port, token):
    global host_process, host_output
    if host_process and host_process.poll() is None:
        raise ValueError('本窗口已启动服务')
    python = Path(sys.prefix) / ('bin/python.exe' if sys.platform == 'win32' else 'bin/python3')
    if not python.is_file():
        raise ValueError('未找到 Blender 捆绑 Python，可通过独立命令启动服务')
    folder = log_directory()
    host_output = (folder / 'server-console.log').open('a', encoding='utf8')
    options = {'creationflags': subprocess.CREATE_NO_WINDOW} if sys.platform == 'win32' else {}
    host_process = subprocess.Popen([str(python), str(Path(__file__).with_name('transport.py')),
                                     '--host', host, '--port', str(port), '--token', token,
                                     '--log', str(folder / f'server-{time.time_ns()}.jsonl')],
                                    stdout=host_output, stderr=subprocess.STDOUT, **options)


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
            runtime.tick(bpy.context.scene.codesign.auto_sync)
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


class CoDesignSettings(bpy.types.PropertyGroup):
    host: StringProperty(name='服务端 IP', default='127.0.0.1')
    port: IntProperty(name='端口', default=18765, min=1024, max=65535)
    user: StringProperty(name='用户名', default='Designer')
    token: StringProperty(name='连接口令', default='')
    lan: BoolProperty(name='允许局域网连接', default=False)
    auto_sync: BoolProperty(name='自动提交（停止编辑后）', default=True)
    source: PointerProperty(name='依赖源', type=bpy.types.Object)
    weight: FloatProperty(name='权重', default=1.0, min=-1000, max=1000)
    bias: FloatProperty(name='偏移', default=0.0, min=-10000, max=10000)
    export_path: StringProperty(name='导出文件', subtype='FILE_PATH')


class CODESIGN_OT_action(bpy.types.Operator):
    bl_idname = 'codesign.action'
    bl_label = 'CoDesign'
    action: StringProperty()

    def execute(self, context):
        global runtime, notice
        settings = context.scene.codesign
        try:
            if self.action == 'host':
                if len(settings.token) < 8:
                    settings.token = uuid.uuid4().hex[:16]
                start_host('0.0.0.0' if settings.lan else '127.0.0.1', settings.port, settings.token)
                notice = '服务启动中；稍后点击连接。口令供另一客户端填写'
            elif self.action == 'stop_host':
                before_load(None)
                stop_host()
                notice = '服务已停止；JSONL 日志保留'
            elif self.action == 'connect':
                if runtime and runtime.connected:
                    raise ValueError('请先断开现有连接')
                if len(settings.token) < 8:
                    raise ValueError('请填写服务端提供的至少 8 位口令')
                # Protect offline edits before a rejoin adopts server state.
                if any(o.get(SESSION) for o in context.scene.objects):
                    bpy.ops.wm.save_as_mainfile(filepath=str(log_directory() / f'before-rejoin-{time.time_ns()}.blend'), copy=True)
                runtime = Session(settings.host, settings.port, settings.token, settings.user)
                notice = ''
            elif self.action == 'disconnect':
                before_load(None)
                notice = '已断开；本地对象和恢复记录保留'
            else:
                if not runtime:
                    raise ValueError('请先连接')
                if self.action == 'publish':
                    runtime.publish(list(context.selected_objects))
                elif self.action == 'submit':
                    runtime.tick(auto=True, force=True)
                elif self.action == 'bind':
                    if not context.active_object or not settings.source:
                        raise ValueError('选择目标并指定依赖源')
                    runtime.set_binding(context.active_object, settings.source, settings.weight, settings.bias)
                elif self.action == 'unbind':
                    if not context.active_object:
                        raise ValueError('请选择目标对象')
                    runtime.set_binding(context.active_object)
                elif self.action == 'remote':
                    runtime.resolve(False)
                elif self.action == 'retry':
                    runtime.resolve(True)
                elif self.action == 'export':
                    path = bpy.path.abspath(settings.export_path) if settings.export_path else str(log_directory() / f'export-{time.time_ns()}.json')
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
    op = layout.operator('codesign.action', text=label, icon=icon)
    op.action = action


class CODESIGN_PT_panel(bpy.types.Panel):
    bl_label = 'CoDesign 0.1 · 协同实验室'
    bl_idname = 'CODESIGN_PT_panel'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'CoDesign'

    def draw(self, context):
        layout = self.layout
        settings = context.scene.codesign
        layout.label(text='小场景 · 对象变换 / 网格 / 依赖', icon='EXPERIMENTAL')
        if notice:
            for offset in range(0, min(len(notice), 140), 28):
                layout.label(text=notice[offset:offset+28])
        connected = runtime and runtime.connected
        if not connected:
            for field in ('user', 'host', 'port', 'token', 'lan'):
                layout.prop(settings, field)
            row = layout.row(align=True)
            button(row, '启动本机服务', 'host', 'PLAY')
            button(row, '连接', 'connect', 'LINKED')
        else:
            box = layout.box()
            box.label(text=f'已连接 · 版本 {runtime.revision}', icon='LINKED')
            box.label(text='在线：' + ', '.join(runtime.users))
            for offset in range(0, min(len(runtime.status), 140), 28):
                box.label(text=runtime.status[offset:offset+28])
            layout.prop(settings, 'auto_sync')
            row = layout.row(align=True)
            row.enabled = bool(runtime.cid and not runtime.pending and not runtime.conflict)
            button(row, '发布所选', 'publish', 'EXPORT')
            button(row, '提交修改', 'submit', 'FILE_REFRESH')
            if runtime.conflict:
                box = layout.box()
                box.alert = True
                box.label(text='检测到冲突，本地提案已保存', icon='ERROR')
                text = runtime.conflict['reason']
                for offset in range(0, min(len(text), 140), 25):
                    box.label(text=text[offset:offset+25])
                for witness in runtime.conflict.get('witnesses', [])[:2]:
                    box.label(text=f"r{witness['revision']} · {witness['kind']}")
                button(box, '采用服务端状态', 'remote')
                button(box, '按当前上下文重提被拒绝操作', 'retry')
            box = layout.box()
            box.label(text='实验依赖：目标 X = w × 源 X + b')
            box.prop(settings, 'source')
            row = box.row(align=True)
            row.prop(settings, 'weight')
            row.prop(settings, 'bias')
            row = box.row(align=True)
            row.enabled = not runtime.pending and not runtime.conflict
            button(row, '绑定活动对象', 'bind', 'CONSTRAINT')
            button(row, '解除', 'unbind', 'UNLINKED')
            layout.prop(settings, 'export_path')
            row = layout.row(align=True)
            button(row, '导出状态 / 冲突', 'export', 'FILE_TEXT')
            button(row, '日志目录', 'open_logs', 'FILE_FOLDER')
            button(layout, '断开（保留对象）', 'disconnect', 'UNLINKED')
        if host_process and host_process.poll() is None:
            layout.label(text='本机服务运行中 · 口令：' + settings.token)
            button(layout, '停止本机服务', 'stop_host', 'PAUSE')
        layout.separator()
        layout.label(text='网格修改在退出编辑模式后整块提交')
        layout.label(text='材质、UV、动画、父级暂不共享')


CLASSES = (CoDesignSettings, CODESIGN_OT_action, CODESIGN_PT_panel)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.codesign = PointerProperty(type=CoDesignSettings)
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
    del bpy.types.Scene.codesign
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
