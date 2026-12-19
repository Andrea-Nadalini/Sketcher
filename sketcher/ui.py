import bpy


def _scene_props(context):
    return context.scene.sketcher


class _Base:
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Sketcher"


class _Sub(_Base):
    """Sezione di un pannello: si apre e si chiude, chiusa di default."""
    bl_options = {"DEFAULT_CLOSED"}
    style = None          # stile per cui la sezione compare (None: tutti)

    @classmethod
    def poll(cls, context):
        return cls.style is None or _scene_props(context).style == cls.style

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        self.draw_body(layout, _scene_props(context))


def _props(layout, s, *names):
    for name in names:
        layout.prop(s, name)


# ---------------------------------------------------------------------------
# Pannello principale
# ---------------------------------------------------------------------------

class SKETCHER_PT_main(_Base, bpy.types.Panel):
    bl_label = "Sketcher"
    bl_idname = "SKETCHER_PT_main"

    def draw(self, context):
        s = _scene_props(context)
        layout = self.layout
        layout.prop(s, "style", expand=True)

        # Stato: dice cosa sta succedendo senza obbligare a indovinarlo.
        if context.scene.camera is None:
            box = layout.box()
            box.alert = True
            box.label(text="Serve una camera di scena", icon="ERROR")
        elif s.preview_active:
            layout.label(text="Stile applicato, anteprima dal vivo", icon="CHECKMARK")
        elif s.is_applied:
            layout.label(text="Stile applicato", icon="CHECKMARK")
        else:
            layout.label(text="Stile non applicato", icon="DOT")

        row = layout.row(align=True)
        row.scale_y = 1.3
        row.operator("sketcher.apply", icon="BRUSH_DATA", text="Applica stile")
        row.operator("sketcher.restore", icon="LOOP_BACK", text="Annulla")

        row = layout.row(align=True)
        row.prop(s, "preset", text="")
        row.operator("sketcher.preset_save", icon="ADD", text="")
        row.operator("sketcher.preset_delete", icon="REMOVE", text="")
        row.operator("sketcher.reset_style", icon="FILE_REFRESH", text="")

        if s.is_applied:
            layout.label(text="Le modifiche si riapplicano da sole", icon="INFO")


# ---------------------------------------------------------------------------
# Render
# ---------------------------------------------------------------------------

class SKETCHER_PT_render(_Base, bpy.types.Panel):
    bl_label = "Stile Render"
    bl_idname = "SKETCHER_PT_render"
    bl_parent_id = "SKETCHER_PT_main"

    @classmethod
    def poll(cls, context):
        return _scene_props(context).style == "RENDER"

    def draw(self, context):
        s = _scene_props(context)
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False

        layout.prop(s, "render_variant")
        if s.render_variant == "CLAY":
            _props(layout, s, "clay_color", "background_color")
        col = layout.column(heading="Linee")
        _props(col, s, "line_thickness", "line_color", "use_material_boundary")


# ---------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------

class SKETCHER_PT_drawing(_Base, bpy.types.Panel):
    bl_label = "Stile Drawing"
    bl_idname = "SKETCHER_PT_drawing"
    bl_parent_id = "SKETCHER_PT_main"

    @classmethod
    def poll(cls, context):
        return _scene_props(context).style == "DRAWING"

    def draw(self, context):
        self.layout.label(text="China, matita e tratteggio per superficie")


class SKETCHER_PT_drawing_lines(_Sub, bpy.types.Panel):
    bl_label = "Linee"
    bl_idname = "SKETCHER_PT_drawing_lines"
    bl_parent_id = "SKETCHER_PT_drawing"
    style = "DRAWING"

    def draw_body(self, layout, s):
        _props(layout, s, "ink_thickness", "ink_color", "pencil_thickness", "pencil_color")
        col = layout.column(heading="Mano libera")
        _props(col, s, "bow", "tremor", "overshoot", "double_near", "double_stroke")


class SKETCHER_PT_drawing_construction(_Sub, bpy.types.Panel):
    bl_label = "Linee di costruzione"
    bl_idname = "SKETCHER_PT_drawing_construction"
    bl_parent_id = "SKETCHER_PT_drawing"
    style = "DRAWING"

    def draw_header(self, context):
        self.layout.prop(_scene_props(context), "use_construction", text="")

    def draw_body(self, layout, s):
        layout.active = s.use_construction
        _props(layout, s, "construction_length", "construction_density",
               "construction_min_length", "construction_collection", "construction_color")


class SKETCHER_PT_drawing_hatch(_Sub, bpy.types.Panel):
    bl_label = "Tratteggio"
    bl_idname = "SKETCHER_PT_drawing_hatch"
    bl_parent_id = "SKETCHER_PT_drawing"
    style = "DRAWING"

    def draw_body(self, layout, s):
        col = layout.column(heading="Quantità")
        _props(col, s, "hatch_coverage", "hatch_density", "hatch_seed")
        col = layout.column(heading="Direzione")
        _props(col, s, "hatch_angle", "hatch_angle_var", "hatch_curve", "hatch_wobble")
        col = layout.column(heading="Ombre")
        _props(col, s, "ambient", "hatch_threshold", "hatch_gain", "hatch_strength", "hatch_cross")


class SKETCHER_PT_drawing_paper(_Sub, bpy.types.Panel):
    bl_label = "Carta"
    bl_idname = "SKETCHER_PT_drawing_paper"
    bl_parent_id = "SKETCHER_PT_drawing"
    style = "DRAWING"

    def draw_body(self, layout, s):
        _props(layout, s, "paper_color", "paper_grain", "paper_vignette")


# ---------------------------------------------------------------------------
# Sketch
# ---------------------------------------------------------------------------

class SKETCHER_PT_sketch(_Base, bpy.types.Panel):
    bl_label = "Stile Sketch"
    bl_idname = "SKETCHER_PT_sketch"
    bl_parent_id = "SKETCHER_PT_main"

    @classmethod
    def poll(cls, context):
        return _scene_props(context).style == "SKETCH"

    def draw(self, context):
        self.layout.label(text="Pennarello e campiture sulle ombre profonde")


class SKETCHER_PT_sketch_marker(_Sub, bpy.types.Panel):
    bl_label = "Pennarello"
    bl_idname = "SKETCHER_PT_sketch_marker"
    bl_parent_id = "SKETCHER_PT_sketch"
    style = "SKETCH"

    def draw_body(self, layout, s):
        _props(layout, s, "sk_thickness", "sk_color", "sk_detail")
        col = layout.column(heading="Mano libera")
        _props(col, s, "sk_bow", "sk_tremor", "sk_overshoot", "sk_repass", "sk_outline")


class SKETCHER_PT_sketch_fill(_Sub, bpy.types.Panel):
    bl_label = "Campitura a pennarello"
    bl_idname = "SKETCHER_PT_sketch_fill"
    bl_parent_id = "SKETCHER_PT_sketch"
    style = "SKETCH"

    def draw_body(self, layout, s):
        _props(layout, s, "sk_fill_color", "sk_fill_strength")
        col = layout.column(heading="Pennellate")
        _props(col, s, "sk_marker_width", "sk_marker_angle", "sk_marker_angle_var",
               "sk_marker_overspill")
        col = layout.column(heading="Ombre")
        _props(col, s, "sk_ambient", "sk_fill_threshold", "sk_gain")


class SKETCHER_PT_sketch_paper(_Sub, bpy.types.Panel):
    bl_label = "Carta"
    bl_idname = "SKETCHER_PT_sketch_paper"
    bl_parent_id = "SKETCHER_PT_sketch"
    style = "SKETCH"

    def draw_body(self, layout, s):
        _props(layout, s, "sk_paper_color", "sk_paper_grain", "sk_paper_vignette")


# ---------------------------------------------------------------------------
# Comuni ai tre stili
# ---------------------------------------------------------------------------

class SKETCHER_PT_common(_Sub, bpy.types.Panel):
    bl_label = "Spigoli e tratti"
    bl_idname = "SKETCHER_PT_common"
    bl_parent_id = "SKETCHER_PT_main"

    def draw_body(self, layout, s):
        _props(layout, s, "crease_angle", "min_stroke_length", "soft_outline_only")


class SKETCHER_PT_distance(_Sub, bpy.types.Panel):
    bl_label = "Spessore con la distanza"
    bl_idname = "SKETCHER_PT_distance"
    bl_parent_id = "SKETCHER_PT_main"

    def draw_header(self, context):
        self.layout.prop(_scene_props(context), "fade_with_distance", text="")

    def draw_body(self, layout, s):
        layout.active = s.fade_with_distance
        _props(layout, s, "fade_near", "fade_far", "fade_min_factor")


# ---------------------------------------------------------------------------
# Render di immagini e animazioni
# ---------------------------------------------------------------------------

class SKETCHER_PT_output(_Base, bpy.types.Panel):
    bl_label = "Render"
    bl_idname = "SKETCHER_PT_output"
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


# L'ordine di registrazione e' l'ordine nel pannello.
classes = (
    SKETCHER_PT_main,
    SKETCHER_PT_render,
    SKETCHER_PT_drawing,
    SKETCHER_PT_drawing_lines,
    SKETCHER_PT_drawing_construction,
    SKETCHER_PT_drawing_hatch,
    SKETCHER_PT_drawing_paper,
    SKETCHER_PT_sketch,
    SKETCHER_PT_sketch_marker,
    SKETCHER_PT_sketch_fill,
    SKETCHER_PT_sketch_paper,
    SKETCHER_PT_common,
    SKETCHER_PT_distance,
    SKETCHER_PT_output,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
