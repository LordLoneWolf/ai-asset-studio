bl_info = {
    "name": "AI Asset Studio",
    "author": "AI Asset Studio",
    "version": (0, 4, 0),
    "blender": (4, 3, 0),
    "location": "View3D > Sidebar > AI Studio",
    "description": "Stage-wise local AI asset queue, checkpoints and asset layout",
    "category": "Object",
}

import os
from pathlib import Path

import bpy
from bpy.props import (BoolProperty, CollectionProperty, EnumProperty, FloatProperty,
                       IntProperty, PointerProperty, StringProperty)
from bpy.types import Operator, Panel, PropertyGroup
from .core import Queue, STAGES, LABELS, DEFAULT_ROOT, IMAGE_EXTENSIONS, read_json
from . import controller, blender_assets, connect


class AIAS_Settings(PropertyGroup):
    root: StringProperty(name="Workspace", default=DEFAULT_ROOT, subtype='DIR_PATH')
    ai_root: StringProperty(name="AI installations", default=r"E:\AI" if os.name == "nt" else str(Path.home() / "AI"), subtype='DIR_PATH')
    only_t2: BoolProperty(name="TRELLIS only (textured GLB)",default=True)
    quality: EnumProperty(name="Quality", items=[('fast', 'Fast', ''), ('balanced', 'Balanced', ''), ('high', 'High', '')], default='fast')
    views: IntProperty(name="Texture views", default=4, min=1, max=6, description="One reference image; one internal view is experimental, use 4–6 if necessary")
    mode: EnumProperty(name="Layout", items=[('grid','Grid',''),('x','X axis',''),('y','Y axis',''),('none','No offset','')], default='grid')
    gap: FloatProperty(name="Gap (m)", default=2., min=0., soft_max=50.)
    columns: IntProperty(name="Assets per row", default=5, min=1, max=100)
    preview: BoolProperty(name="Show latest checkpoint", default=True)
    skip_failed: BoolProperty(name="Continue after failed assets", default=True)
    selected: IntProperty(default=0, min=0)
    page: IntProperty(name="Page", default=1, min=1)


def conf(context):
    return context.scene.aias_settings


def queue(context):
    if controller.active():
        return controller.CONTROLLER.queue
    return Queue(bpy.path.abspath(conf(context).root))


def layout_settings(context):
    s = conf(context)
    return {"gap": s.gap, "columns": s.columns, "mode": s.mode}


class AIAS_OT_add_images(Operator):
    bl_idname = "aias.add_images"
    bl_label = "Add Images"
    directory: StringProperty(subtype='DIR_PATH')
    files: CollectionProperty(type=bpy.types.OperatorFileListElement)
    filter_glob: StringProperty(default="*.png;*.jpg;*.jpeg;*.webp;*.bmp;*.tif;*.tiff", options={'HIDDEN'})

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        try:
            if controller.active():
                raise RuntimeError("Stop the queue before adding images.")
            q = queue(context)
            s = conf(context)
            result = q.add([Path(self.directory)/f.name for f in self.files], s.quality, s.views)
            self.report({'INFO'}, result.summary())
            return {'FINISHED'}
        except Exception as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}


class AIAS_OT_add_folder(Operator):
    bl_idname = "aias.add_folder"
    bl_label = "Add Folder"
    directory: StringProperty(subtype='DIR_PATH')
    recursive: BoolProperty(name="Include subfolders", default=False)

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        try:
            if controller.active():
                raise RuntimeError("Stop the queue before adding images.")
            folder = Path(self.directory)
            paths = folder.rglob("*") if self.recursive else folder.iterdir()
            files = sorted(p for p in paths if p.is_file())
            s = conf(context)
            result = queue(context).add(files, s.quality, s.views)
            self.report({'INFO'}, result.summary())
            return {'FINISHED'}
        except Exception as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}


class AIAS_OT_select(Operator):
    bl_idname = "aias.select_job"
    bl_label = "Select Job"
    index: IntProperty()

    def execute(self, context):
        conf(context).selected = self.index
        return {'FINISHED'}


class AIAS_OT_queue_action(Operator):
    bl_idname = "aias.queue_action"
    bl_label = "Queue Action"
    action: EnumProperty(items=[(x,x.replace("_"," ").title(),"") for x in
                               ("up","down","remove","retry","retry_all","settings","rebuild","combined","fbx","open_job","open_log","open_workspace")])

    def execute(self, context):
        try:
            if controller.active():
                raise RuntimeError("Stop the batch before editing the queue.")
            q = queue(context)
            s = conf(context)
            i = min(s.selected, max(0,len(q.jobs)-1))
            job = q.jobs[i] if q.jobs else None
            a = self.action
            if a == "open_workspace":
                bpy.ops.wm.path_open(filepath=str(q.root))
            elif a == "open_job" and job:
                bpy.ops.wm.path_open(filepath=str(q.job_dir(job)))
            elif a == "open_log" and job:
                logs=[job["stages"][stage].get("log") for stage in STAGES if job["stages"][stage].get("log")]
                if not logs:raise ValueError("No log yet for this asset.")
                bpy.ops.wm.path_open(filepath=logs[-1])
            elif a == "up" and i > 0:
                q.jobs[i-1], q.jobs[i] = q.jobs[i], q.jobs[i-1]
                s.selected = i-1
            elif a == "down" and job and i+1 < len(q.jobs):
                q.jobs[i+1], q.jobs[i] = q.jobs[i], q.jobs[i+1]
                s.selected = i+1
            elif a == "remove" and job:
                q.jobs.pop(i)  # Disk checkpoints are not removed.
                s.selected = max(0,i-1)
            elif a == "retry" and job:
                q.retry(job)
            elif a == "retry_all":
                q.retry()
            elif a == "settings" and job:
                if any(r["state"] == "done" for r in job["stages"].values()):
                    raise ValueError("Settings can be changed before the first completed stage.")
                job["options"] = {"quality": s.quality, "texture_views": s.views}
            elif a == "rebuild":
                blender_assets.rebuild(q, **layout_settings(context))
            elif a == "combined":
                if not any(j["stages"]["trellis" if s.only_t2 else "paint"]["state"] == "done" for j in q.jobs):
                    raise ValueError("No completed assets to export.")
                path = blender_assets.export_combined(q, final_stage="trellis" if s.only_t2 else "paint", **layout_settings(context))
                self.report({'INFO'}, f"Saved {path}")
            elif a == "fbx" and job:
                if job["stages"]["trellis" if s.only_t2 else "paint"]["state"] != "done":
                    raise ValueError("Select a completed asset.")
                path = blender_assets.export_fbx(q, job, "trellis" if s.only_t2 else "paint")
                self.report({'INFO'}, f"Saved {path}")
            q.save()
            return {'FINISHED'}
        except Exception as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}


class AIAS_OT_control(Operator):
    bl_idname = "aias.control"
    bl_label = "Batch Control"
    action: EnumProperty(items=[(a,a.title(),"") for a in ("start","pause","resume","stop")])

    def execute(self, context):
        try:
            s = conf(context)
            if self.action == "start":
                if not queue(context).jobs:
                    raise ValueError("Add at least one reference image.")
                if context.mode != 'OBJECT':
                    raise ValueError("Switch to Object Mode.")
                controller.start(bpy.path.abspath(s.root), **layout_settings(context), preview=s.preview,
                                 skip_failed=s.skip_failed, only_t2=s.only_t2)
            elif controller.active():
                getattr(controller.CONTROLLER,self.action)()
            return {'FINISHED'}
        except Exception as e:
            self.report({'ERROR'}, str(e).replace("\n", " | "))
            return {'CANCELLED'}


class AIAS_OT_connect(Operator):
    bl_idname = "aias.connect_backends"
    bl_label = "Connect Installed Backends"
    bl_description = "Use the existing TRELLIS.2-4B, RealScale, UltraShape and Hunyuan Paint installations"

    def execute(self, context):
        if controller.active():
            self.report({'ERROR'}, "Stop the current batch first.")
            return {'CANCELLED'}
        try:
            errors = connect.connect(queue(context), context.scene, bpy.path.abspath(conf(context).ai_root))
            if errors:
                self.report({'WARNING'}, f"{4-len(errors)}/4 connected; see missing backend paths in panel")
            else:
                self.report({'INFO'}, "All 4 backend paths connected. Start a small batch to verify inference.")
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}


def action_button(layout, action, text, icon='NONE'):
    op = layout.operator("aias.queue_action", text=text, icon=icon)
    op.action = action


def control_button(layout, action, text, icon='NONE'):
    op = layout.operator("aias.control", text=text, icon=icon)
    op.action = action


class AIAS_PT_panel(Panel):
    bl_label = "AI Asset Studio"
    bl_idname = "AIAS_PT_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "AI Studio"

    def draw(self, context):
        layout = self.layout
        s = conf(context)
        active = controller.active()
        setup = layout.box()
        setup.enabled = not active
        setup.label(text="Local backend setup", icon='PREFERENCES')
        setup.prop(s,"root")
        setup.prop(s,"ai_root")
        try:
            q = queue(context)
            cfg = read_json(q.config_path)
            configured = 0
            for stage in STAGES:
                c = cfg.get("backends", {}).get(stage, {})
                ready = all(Path(os.path.expandvars(os.path.expanduser(c.get(k,"")))).is_file() for k in ("python","adapter"))
                if stage=="trellis": t2_ready=ready
                configured += int(ready)
                setup.label(text=LABELS[stage] + (" — configured" if ready else " — needs adapter"), icon='CHECKMARK' if ready else 'ERROR')
            setup.operator("aias.connect_backends", icon='LINKED')
            for stage,error in cfg.get("connection_errors",{}).items():
                setup.label(text=f"{LABELS.get(stage,stage)}: {str(error)[:90]}", icon='INFO')
            setup.label(text="Connected paths do not guarantee inference success")
            ab = setup.row(align=True)
            action_button(ab, "open_workspace", "Open Workspace", 'FILE_FOLDER')
        except Exception as e:
            layout.label(text=str(e)[:100], icon='ERROR')
            return
        opts = layout.box()
        opts.enabled = not active
        opts.label(text="New asset settings")
        opts.prop(s,"quality")
        opts.prop(s,"only_t2")
        opts.label(text="Fast 512 / 50k    Balanced 512 / 120k    High 1024 / 300k")
        if not s.only_t2: opts.prop(s,"views")
        row = opts.row(align=True)
        row.operator("aias.add_images", icon='IMAGE_DATA')
        row.operator("aias.add_folder", icon='FILE_FOLDER')
        box = layout.box()
        count = len(q.jobs)
        done, failed = q.job_counts(STAGES[:1] if s.only_t2 else STAGES)
        box.label(text=f"{count} assets   |   {done} done   |   {failed} failed")
        headers = box.row(align=True)
        headers.label(text="Asset")
        for label in ("T2","Scale","Ultra","Paint"):
            headers.label(text=label)
        start = (max(1,min(s.page,max(1,(count+11)//12)))-1)*12
        for i, j in enumerate(q.jobs[start:start+12], start):
            row = box.row(align=True)
            op = row.operator("aias.select_job", text=j["name"][:22], depress=i==s.selected, icon='IMAGE_DATA')
            op.index = i
            for stage in STAGES:
                status = j["stages"][stage]["state"]
                row.label(text="", icon={"pending":"TIME","running":"SORTTIME","done":"CHECKMARK","failed":"ERROR"}[status])
        if count > 12:
            box.prop(s,"page")
        row = box.row(align=True)
        row.enabled = not active
        for a,t,icon in (("up","","TRIA_UP"),("down","","TRIA_DOWN"),("remove","","X"),("retry","Retry",'FILE_REFRESH'),("retry_all","Retry All",'FILE_REFRESH')):
            action_button(row,a,t,icon)
        if count:
            j = q.jobs[min(s.selected,count-1)]
            detail = box.column()
            detail.label(text=j["name"] + " • " + j["options"]["quality"] + f" • {j['options']['texture_views']} view(s)")
            if j["dimensions"]:
                detail.label(text="Size: " + " × ".join(f"{d:.2f}" for d in j["dimensions"])+" m")
            for stage in STAGES:
                if j["stages"][stage]["state"] == "failed":
                    error = j["stages"][stage].get("error","")
                    detail.label(text=f"{LABELS[stage]}: {error.splitlines()[-1][:65] if error else 'Failed'}", icon='ERROR')
            actions = box.row(align=True)
            actions.enabled = not active
            action_button(actions,"settings","Apply Settings")
            action_button(actions,"open_job","Files")
            action_button(actions,"open_log","Log")
        arr = layout.box()
        arr.enabled = not active
        arr.label(text="Asset placement")
        arr.prop(s,"mode")
        arr.prop(s,"gap")
        if s.mode == 'grid':
            arr.prop(s,"columns")
        arr.prop(s,"preview")
        arr.prop(s,"skip_failed")
        action_button(arr,"rebuild","Refresh / Arrange Assets",'OUTLINER_OB_GROUP_INSTANCE')
        controls = layout.box()
        if active:
            current = controller.CONTROLLER
            controls.label(text=current.message[:85])
            row=controls.row(align=True)
            control_button(row,"resume" if current.paused else "pause","Resume" if current.paused else "Pause",'PLAY' if current.paused else 'PAUSE')
            control_button(row,"stop","Stop",'CANCEL')
        else:
            if controller.CONTROLLER:
                controls.label(text=controller.CONTROLLER.message[:85])
            row=controls.row()
            row.enabled = (t2_ready if s.only_t2 else configured == 4) and count > 0
            control_button(row,"start","Start Batch",'PLAY')
        completed_stages = done if s.only_t2 else sum(r["state"] == "done" for j in q.jobs for r in j["stages"].values())
        controls.label(text=f"Overall: {completed_stages}/{count*(1 if s.only_t2 else 4)} stages")
        exports = layout.row(align=True)
        exports.enabled = not active and done > 0
        action_button(exports,"combined","Save Combined Blend",'FILE_BLEND')
        action_button(exports,"fbx","Export FBX",'EXPORT')


CLASSES = (AIAS_Settings, AIAS_OT_add_images, AIAS_OT_add_folder, AIAS_OT_select, AIAS_OT_queue_action,
           AIAS_OT_control, AIAS_OT_connect, AIAS_PT_panel)


from bpy.app.handlers import persistent


@persistent
def on_load_pre(_):
    if controller.active():
        controller.CONTROLLER.stop()
        controller.CONTROLLER.abandon_scene = True


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.aias_settings = PointerProperty(type=AIAS_Settings)
    bpy.app.handlers.load_pre.append(on_load_pre)


def unregister():
    if controller.active():
        controller.CONTROLLER.stop()
        controller.CONTROLLER.abandon_scene = True
        # Leave the worker control flag in place. Do not delete its lock until it exits.
    if on_load_pre in bpy.app.handlers.load_pre:
        bpy.app.handlers.load_pre.remove(on_load_pre)
    del bpy.types.Scene.aias_settings
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
