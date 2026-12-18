import bpy


class SKETCHER_PT_main(bpy.types.Panel):
    bl_label = "Sketcher"
    bl_idname = "SKETCHER_PT_main"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Sketcher"

    def draw(self, context):
        s = context.scene.sketcher
        layout = self.layout
        layout.prop(s, "style", expand=True)

        row = layout.row(align=True)
        row.scale_y = 1.3
        row.operator("sketcher.apply", icon="BRUSH_DATA")
        row.operator("sketcher.restore", icon="LOOP_BACK", text="")

        row = layout.row(align=True)
        row.prop(s, "preset", text="")
        row.operator("sketcher.preset_save", icon="ADD", text="")
        row.operator("sketcher.preset_delete", icon="REMOVE", text="")
        row.operator("sketcher.reset_style", icon="FILE_REFRESH", text="")




class SKETCHER_PT_render(bpy.types.Panel):
    bl_label = "Stile Render"
    bl_idname = "SKETCHER_PT_render"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Sketcher"
    bl_parent_id = "SKETCHER_PT_main"

    @classmethod
    def poll(cls, context):
        return context.scene.sketcher.style == "RENDER"

    def draw(self, context):
        s = context.scene.sketcher
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False

        layout.prop(s, "render_variant")
        if s.render_variant == "CLAY":
            layout.prop(s, "clay_color")
            layout.prop(s, "background_color")

        col = layout.column(heading="Linee")
        col.prop(s, "line_thickness")
        col.prop(s, "line_color")
        col.prop(s, "crease_angle")
        col.prop(s, "min_stroke_length")
        col.prop(s, "soft_outline_only")
        col.prop(s, "use_material_boundary")

        col = layout.column(heading="Profondita'")
        col.prop(s, "fade_with_distance")
        sub = col.column()
        sub.active = s.fade_with_distance
        sub.prop(s, "fade_near")
        sub.prop(s, "fade_far")
        sub.prop(s, "fade_min_factor")

        layout.label(text="Dopo aver cambiato i valori, premi di nuovo Applica", icon="INFO")


class SKETCHER_PT_drawing(bpy.types.Panel):
    bl_label = "Stile Drawing"
    bl_idname = "SKETCHER_PT_drawing"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Sketcher"
    bl_parent_id = "SKETCHER_PT_main"

    @classmethod
    def poll(cls, context):
        return context.scene.sketcher.style == "DRAWING"

    def draw(self, context):
        s = context.scene.sketcher
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False

        box = layout.box()
        box.label(text="Linee")
        box.prop(s, "ink_thickness")
        box.prop(s, "ink_color")
        box.prop(s, "pencil_thickness")
        box.prop(s, "pencil_color")
        box.prop(s, "tremor")
        box.prop(s, "bow")
        box.prop(s, "double_near")
        box.prop(s, "overshoot")
        box.prop(s, "double_stroke")
        box.prop(s, "crease_angle")
        box.prop(s, "min_stroke_length")
        box.prop(s, "soft_outline_only")

        box = layout.box()
        box.prop(s, "use_construction")
        sub = box.column()
        sub.active = s.use_construction
        sub.prop(s, "construction_length")
        sub.prop(s, "construction_density")
        sub.prop(s, "construction_min_length")
        sub.prop(s, "construction_collection")
        sub.prop(s, "construction_color")

        box = layout.box()
        box.label(text="Tratteggio")
        box.prop(s, "hatch_density")
        box.prop(s, "hatch_angle")
        box.prop(s, "hatch_angle_var")
        box.prop(s, "hatch_curve")
        box.prop(s, "hatch_coverage")
        box.prop(s, "hatch_seed")
        box.prop(s, "hatch_cross")
        box.prop(s, "hatch_threshold")
        box.prop(s, "hatch_gain")
        box.prop(s, "hatch_strength")
        box.prop(s, "hatch_wobble")
        box.prop(s, "ambient")

        box = layout.box()
        box.label(text="Carta")
        box.prop(s, "paper_color")
        box.prop(s, "paper_grain")
        box.prop(s, "paper_vignette")

        box = layout.box()
        box.prop(s, "fade_with_distance")
        sub = box.column()
        sub.active = s.fade_with_distance
        sub.prop(s, "fade_near")
        sub.prop(s, "fade_far")
        sub.prop(s, "fade_min_factor")

        layout.label(text="Con lo stile applicato, i valori si riapplicano da soli", icon="INFO")


class SKETCHER_PT_sketch(bpy.types.Panel):
    bl_label = "Stile Sketch"
    bl_idname = "SKETCHER_PT_sketch"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Sketcher"
    bl_parent_id = "SKETCHER_PT_main"

    @classmethod
    def poll(cls, context):
        return context.scene.sketcher.style == "SKETCH"

    def draw(self, context):
        s = context.scene.sketcher
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False

        box = layout.box()
        box.label(text="Pennarello")
        box.prop(s, "sk_thickness")
        box.prop(s, "sk_color")
        box.prop(s, "sk_detail")
        box.prop(s, "sk_tremor")
        box.prop(s, "sk_bow")
        box.prop(s, "sk_overshoot")
        box.prop(s, "sk_repass")
        box.prop(s, "sk_outline")
        box.prop(s, "crease_angle")
        box.prop(s, "min_stroke_length")
        box.prop(s, "soft_outline_only")

        box = layout.box()
        box.label(text="Campitura a pennarello")
        box.prop(s, "sk_fill_color")
        box.prop(s, "sk_fill_strength")
        box.prop(s, "sk_marker_width")
        box.prop(s, "sk_marker_angle")
        box.prop(s, "sk_marker_angle_var")
        box.prop(s, "sk_marker_overspill")
        box.prop(s, "sk_fill_threshold")
        box.prop(s, "sk_gain")
        box.prop(s, "sk_ambient")

        box = layout.box()
        box.label(text="Carta")
        box.prop(s, "sk_paper_color")
        box.prop(s, "sk_paper_grain")
        box.prop(s, "sk_paper_vignette")

        box = layout.box()
        box.prop(s, "fade_with_distance")
        sub = box.column()
        sub.active = s.fade_with_distance
        sub.prop(s, "fade_near")
        sub.prop(s, "fade_far")
        sub.prop(s, "fade_min_factor")

        layout.label(text="Con lo stile applicato, i valori si riapplicano da soli", icon="INFO")


class SKETCHER_PT_output(bpy.types.Panel):
    bl_label = "Render"
    bl_idname = "SKETCHER_PT_output"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Sketcher"
    bl_parent_id = "SKETCHER_PT_main"

    def draw(self, context):
        scene = context.scene
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False

        col = layout.column(align=True)
        col.scale_y = 1.2
        col.operator("sketcher.render_image", icon="RENDER_STILL")
        col.operator("sketcher.render_animation", icon="RENDER_ANIMATION")

        col = layout.column(align=True)
        col.prop(scene, "frame_start")
        col.prop(scene, "frame_end")
        layout.prop(scene.render, "filepath", text="Cartella")
        layout.prop(scene.render.image_settings, "file_format", text="Formato")
        if scene.render.is_movie_format:
            layout.label(text="L'animazione richiede un formato a immagini", icon="ERROR")


classes = (SKETCHER_PT_main, SKETCHER_PT_render, SKETCHER_PT_drawing, SKETCHER_PT_sketch,
           SKETCHER_PT_output)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
