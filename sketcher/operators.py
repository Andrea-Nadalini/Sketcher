import bpy

from .core import backup, drawing_style, render_style


class SKETCHER_OT_apply(bpy.types.Operator):
    bl_idname = "sketcher.apply"
    bl_label = "Applica stile"
    bl_description = "Applica lo stile scelto alla scena (si puo' annullare con Ripristina)"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        scene = context.scene
        s = scene.sketcher

        if s.style not in ("RENDER", "DRAWING"):
            self.report({"WARNING"}, f"Lo stile {s.style.title()} non e' ancora implementato")
            return {"CANCELLED"}

        view_layer = context.view_layer
        # Si riparte sempre dalla scena originale, cosi' gli stili si
        # alternano senza lasciare residui (carta, lineset, override).
        backup.restore(scene, view_layer)
        backup.save(scene, view_layer)
        if s.style == "RENDER":
            render_style.apply(scene, view_layer, s)
        else:
            drawing_style.apply(scene, view_layer, s)
        s.is_applied = True
        self.report({"INFO"}, f"Stile {s.style.title()} applicato")
        return {"FINISHED"}


class SKETCHER_OT_restore(bpy.types.Operator):
    bl_idname = "sketcher.restore"
    bl_label = "Ripristina scena"
    bl_description = "Rimette le impostazioni di render com'erano prima di Sketcher"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return backup.has_backup(context.scene)

    def execute(self, context):
        backup.restore(context.scene, context.view_layer)
        context.scene.sketcher.is_applied = False
        self.report({"INFO"}, "Scena ripristinata")
        return {"FINISHED"}


classes = (SKETCHER_OT_apply, SKETCHER_OT_restore)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
