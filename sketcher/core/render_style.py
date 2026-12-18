"""Stile Render: tinte piatte clay e linee sottili e nette.

Due varianti:
- LINES: solo contorni neri su bianco puro (superfici emissive bianche).
- CLAY: superfici grigio chiaro in tinta unita con ombre morbide.
"""

import bpy

MAT_NAME = "Sketcher_Render_Override"
WORLD_NAME = "Sketcher_Render_World"
LINESET_NAME = "Sketcher_Render"
LINESTYLE_NAME = "Sketcher_Render_Style"


# ---------------------------------------------------------------------------
# Materiale di override
# ---------------------------------------------------------------------------

def _build_override_material(variant, clay_color):
    mat = bpy.data.materials.get(MAT_NAME)
    if mat is None:
        mat = bpy.data.materials.new(MAT_NAME)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (300, 0)

    if variant == "LINES":
        # Bianco puro, indipendente dalla luce.
        emit = nt.nodes.new("ShaderNodeEmission")
        emit.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        emit.inputs["Strength"].default_value = 1.0
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    else:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = (*clay_color, 1.0)
        bsdf.inputs["Roughness"].default_value = 1.0
        # Il nome dell'input speculare cambia tra le versioni di Blender.
        for name in ("Specular IOR Level", "Specular"):
            if name in bsdf.inputs:
                bsdf.inputs[name].default_value = 0.0
                break
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


# ---------------------------------------------------------------------------
# Mondo (sfondo piatto)
# ---------------------------------------------------------------------------

def _build_world(variant, bg_color):
    world = bpy.data.worlds.get(WORLD_NAME)
    if world is None:
        world = bpy.data.worlds.new(WORLD_NAME)
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    color = (1.0, 1.0, 1.0) if variant == "LINES" else bg_color
    bg.inputs["Color"].default_value = (*color, 1.0)
    # Nella variante clay il mondo illumina in modo morbido e uniforme.
    bg.inputs["Strength"].default_value = 1.0 if variant == "LINES" else 0.8
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    return world


# ---------------------------------------------------------------------------
# Freestyle
# ---------------------------------------------------------------------------

def _build_freestyle(scene, view_layer, s):
    scene.render.use_freestyle = True
    scene.render.line_thickness_mode = "ABSOLUTE"
    scene.render.line_thickness = s.line_thickness

    view_layer.use_freestyle = True
    fs = view_layer.freestyle_settings
    fs.mode = "EDITOR"
    fs.use_culling = False
    fs.crease_angle = s.crease_angle

    # Un solo lineset gestito da Sketcher: si ricrea ad ogni applicazione.
    # Gli altri vengono spenti per non sommare linee (il backup li riattiva).
    for i in reversed(range(len(fs.linesets))):
        if fs.linesets[i].name == LINESET_NAME:
            fs.linesets.remove(fs.linesets[i])
    for other in fs.linesets:
        other.show_render = False
    lineset = fs.linesets.new(LINESET_NAME)

    lineset.select_by_visibility = True
    lineset.select_by_edge_types = True
    lineset.select_by_image_border = False
    lineset.visibility = "VISIBLE"

    lineset.select_silhouette = True
    lineset.select_border = True
    lineset.select_crease = True
    lineset.select_material_boundary = s.use_material_boundary
    lineset.select_external_contour = False
    lineset.select_contour = False
    lineset.select_edge_mark = False
    lineset.select_suggestive_contour = False
    lineset.select_ridge_valley = False

    ls = bpy.data.linestyles.get(LINESTYLE_NAME)
    if ls is None:
        ls = bpy.data.linestyles.new(LINESTYLE_NAME)
    ls.color = s.line_color
    ls.alpha = 1.0
    ls.thickness = 1.0
    ls.thickness_position = "CENTER"
    ls.caps = "ROUND"
    ls.use_chaining = True
    ls.chaining = "PLAIN"
    ls.use_same_object = True
    # Nessun tremolio: linea netta e continua.
    ls.use_dashed_line = False

    # Modificatori di spessore: azzerati e rifatti.
    for m in list(ls.thickness_modifiers):
        ls.thickness_modifiers.remove(m)
    if s.fade_with_distance:
        mod = ls.thickness_modifiers.new(type="DISTANCE_FROM_CAMERA", name="Distanza")
        mod.range_min = s.fade_near
        mod.range_max = s.fade_far
        mod.value_min = 1.0
        mod.value_max = s.fade_min_factor
        mod.blend = "MULTIPLY"   # fattore sullo spessore base (con MIX lo sostituiva)

    lineset.linestyle = ls
    return lineset


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def apply(scene, view_layer, s):
    """Applica lo stile Render alla scena. `s` e' scene.sketcher."""
    variant = s.render_variant

    # Gestione colore: niente look cinematografici, valori fedeli.
    vs = scene.view_settings
    for transform in ("Standard",):
        try:
            vs.view_transform = transform
        except TypeError:
            pass
    try:
        vs.look = "None"
    except TypeError:
        pass
    vs.exposure = 0.0
    vs.gamma = 1.0

    scene.render.film_transparent = False

    view_layer.material_override = _build_override_material(variant, tuple(s.clay_color))
    scene.world = _build_world(variant, tuple(s.background_color))

    _build_freestyle(scene, view_layer, s)
