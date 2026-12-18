import bpy


class SKETCHER_PT_main(bpy.types.Panel):
    bl_label = "Sketcher"
    bl_idname = "SKETCHER_PT_main"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Sketcher"

    def draw(self, context):
        settings = context.scene.sketcher
        layout = self.layout
        layout.prop(settings, "style", expand=True)
        layout.label(text="Motore di rendering: in sviluppo", icon="INFO")


def register():
    bpy.utils.register_class(SKETCHER_PT_main)


def unregister():
    bpy.utils.unregister_class(SKETCHER_PT_main)
