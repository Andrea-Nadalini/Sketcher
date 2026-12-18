import bpy

from .core import backup, preview, styles


class SKETCHER_OT_apply(bpy.types.Operator):
    bl_idname = "sketcher.apply"
    bl_label = "Applica stile"
    bl_description = ("Applica lo stile scelto alla scena e lo mostra nel viewport "
                      "(si puo' annullare con Ripristina)")
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        scene = context.scene
        if scene.camera is None:
            self.report({"ERROR"}, "Serve una camera di scena: tratteggio e linee di "
                                   "costruzione si calcolano per la sua inquadratura")
            return {"CANCELLED"}
        if context.area and context.area.type == "VIEW_3D":
            preview.start(context)
        else:
            styles.apply_style(scene, context.view_layer, scene.sketcher)
        self.report({"INFO"}, f"Stile {scene.sketcher.style.title()} applicato")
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
        if preview.is_active():
            preview.stop(context)
        backup.restore(context.scene, context.view_layer)
        context.scene.sketcher.is_applied = False
        self.report({"INFO"}, "Scena ripristinata")
        return {"FINISHED"}


class SKETCHER_OT_preview(bpy.types.Operator):
    bl_idname = "sketcher.preview"
    bl_label = "Anteprima viewport"
    bl_description = ("Mostra nel viewport lo stile completo: tinte, ombre, carta, "
                      "tratteggio e linee. Le linee seguono la vista in tempo reale; "
                      "carta e tratteggio sono calcolati per la camera di scena e si "
                      "riapplicano da soli dopo ogni modifica")
    bl_options = {"REGISTER"}

    @classmethod
    def poll(cls, context):
        return context.area is not None and context.area.type == "VIEW_3D"

    def execute(self, context):
        if preview.is_active():
            preview.stop(context)
            self.report({"INFO"}, "Anteprima spenta (lo stile resta applicato)")
            return {"FINISHED"}
        if context.scene.camera is None:
            self.report({"ERROR"}, "Serve una camera di scena")
            return {"CANCELLED"}
        preview.start(context)
        self.report({"INFO"}, "Anteprima accesa")
        return {"FINISHED"}


classes = (SKETCHER_OT_apply, SKETCHER_OT_restore, SKETCHER_OT_preview)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
