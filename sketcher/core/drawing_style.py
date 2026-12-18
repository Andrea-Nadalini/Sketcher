"""Stile Drawing: matita e china.

Tre livelli di linea (Freestyle), tratteggio per superficie generato in
Python (solo alcune facce in ombra, ognuna con angolo, densita' e curvatura
proprie) e carta con grana nel compositor.

- China: contorni scuri, continui, con leggero tremolio e overshoot.
- Matita: dettagli sottili e grigi, a tratto doppio.
- Costruzione: spigoli prolungati oltre i vertici, tenui.
"""

import bpy
from mathutils import Vector

from . import construction, hatch, meshutil, paper

MAT_NAME = "Sketcher_Drawing_Override"
WORLD_NAME = "Sketcher_Drawing_World"
LS_INK = "Sketcher_Drawing_Ink"
LS_PENCIL = "Sketcher_Drawing_Pencil"
LS_CONSTR = "Sketcher_Drawing_Construction"
LS_OVER = "Sketcher_Drawing_Overshoot"
LS_DOUBLE = "Sketcher_Drawing_Double"
OWN_LINESETS = (LS_INK, LS_PENCIL, LS_CONSTR, LS_OVER, LS_DOUBLE)


# ---------------------------------------------------------------------------
# Materiale: bianco piatto (il tratteggio e' generato a parte, per superficie)
# ---------------------------------------------------------------------------

def build_material():
    mat = bpy.data.materials.get(MAT_NAME)
    if mat is None:
        mat = bpy.data.materials.new(MAT_NAME)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    emit.inputs["Strength"].default_value = 1.0
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return mat


# ---------------------------------------------------------------------------
# Mondo
# ---------------------------------------------------------------------------

def build_world(ambient):
    world = bpy.data.worlds.get(WORLD_NAME)
    if world is None:
        world = bpy.data.worlds.new(WORLD_NAME)
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    # Fuori campo: bianco. La carta viene moltiplicata dopo, nel compositor.
    # Per l'illuminazione dell'ambiente si usa una luce uniforme.
    bg.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    # Visto dalla camera il mondo e' bianco pieno (altrimenti la carta risulta
    # scura); per le luci e le ombre vale l'intensita' ambiente.
    lp = nt.nodes.new("ShaderNodeLightPath")
    strength = nt.nodes.new("ShaderNodeMix")
    strength.data_type = "FLOAT"
    nt.links.new(lp.outputs["Is Camera Ray"], strength.inputs[0])
    strength.inputs[2].default_value = ambient
    strength.inputs[3].default_value = 1.0
    nt.links.new(strength.outputs[0], bg.inputs["Strength"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    return world


# ---------------------------------------------------------------------------
# Freestyle
# ---------------------------------------------------------------------------

def _linestyle(name):
    ls = bpy.data.linestyles.get(name)
    if ls is None:
        ls = bpy.data.linestyles.new(name)
    for m in list(ls.geometry_modifiers):
        ls.geometry_modifiers.remove(m)
    for m in list(ls.thickness_modifiers):
        ls.thickness_modifiers.remove(m)
    for m in list(ls.alpha_modifiers):
        ls.alpha_modifiers.remove(m)
    ls.caps = "ROUND"
    ls.use_chaining = True
    ls.chaining = "PLAIN"
    ls.use_same_object = True
    ls.thickness_position = "CENTER"
    ls.use_dashed_line = False
    return ls


def _px_scale(scene):
    """Fattore che porta i valori in pixel (riferiti a 1920 px di larghezza)
    alla risoluzione effettiva del render, cosi' l'aspetto non cambia con essa."""
    r = scene.render
    return max(0.05, r.resolution_x * r.resolution_percentage / 100.0 / 1920.0)


def _tip_and_stretch(ls, k, tip, stretch):
    """Taglia le punte (i tratti piu' corti di 2*tip spariscono) e poi prolunga.
    Evita le raggiere che il prolungamento crea sui tratti cortissimi."""
    tr = ls.geometry_modifiers.new(type="TIP_REMOVER", name="Taglia punte")
    tr.tip_length = tip * k
    st = ls.geometry_modifiers.new(type="BACKBONE_STRETCHER", name="Prolunga")
    st.backbone_length = (stretch + tip) * k


def _tremor(ls, amplitude, scale, sampling=8.0):
    """Tremolio della mano. Con ampiezza zero non aggiunge nulla: le linee
    restano esattamente sulla geometria."""
    if amplitude <= 0.0:
        return
    smp = ls.geometry_modifiers.new(type="SAMPLING", name="Campionamento")
    smp.sampling = sampling
    sn = ls.geometry_modifiers.new(type="SPATIAL_NOISE", name="Tremolio")
    sn.amplitude = amplitude
    sn.scale = scale
    sn.octaves = 2
    sn.smooth = True
    sn.use_pure_random = False


def _bow(ls, amplitude, scale, k):
    """Leggera incurvatura delle linee troppo dritte: spostamento laterale a
    bassa frequenza, che varia da una linea all'altra."""
    if amplitude <= 0.0:
        return
    smp = ls.geometry_modifiers.new(type="SAMPLING", name="Campionamento arco")
    smp.sampling = 25.0 * k
    sn = ls.geometry_modifiers.new(type="SPATIAL_NOISE", name="Incurvatura")
    sn.amplitude = amplitude
    sn.scale = scale
    sn.octaves = 1
    sn.smooth = True
    sn.use_pure_random = False


def _camera_distances(scene):
    """Distanze (vicino, lontano) dalla camera degli oggetti della scena, per
    limitare il raddoppio alle linee piu' vicine."""
    cam = scene.camera
    ds = []
    if cam is not None:
        for o in scene.objects:
            if o.type != "MESH" or o.hide_render:
                continue
            ctr = o.matrix_world @ (sum((Vector(c) for c in o.bound_box), Vector()) / 8.0)
            ds.append((ctr - cam.matrix_world.translation).length)
    if not ds:
        return 5.0, 20.0
    ds.sort()
    lo = ds[int(0.15 * (len(ds) - 1))]
    hi = ds[int(0.70 * (len(ds) - 1))]
    if hi - lo < 1e-3:
        lo, hi = lo * 0.8, hi * 1.2 + 0.1
    return lo, hi


def _distance_fade(ls, s):
    if not s.fade_with_distance:
        return
    mod = ls.thickness_modifiers.new(type="DISTANCE_FROM_CAMERA", name="Distanza")
    mod.range_min = s.fade_near
    mod.range_max = s.fade_far
    mod.value_min = 1.0
    mod.value_max = s.fade_min_factor
    # MULTIPLY: il valore e' un fattore sullo spessore base. Con MIX lo
    # spessore veniva sostituito da valori in pixel e gli slider non contavano.
    mod.blend = "MULTIPLY"


SOFT_SUFFIX = "_Soft"
SOFT_LENGTH_FACTOR = 2.0     # sui modelli morbidi la lunghezza minima dei tratti raddoppia
_soft = {"coll": None}


def soft_style(ls):
    """Copia del linestyle per il lineset dei modelli morbidi: ha una propria
    lunghezza minima dei tratti."""
    name = ls.name + SOFT_SUFFIX
    old = bpy.data.linestyles.get(name)
    if old is not None:
        bpy.data.linestyles.remove(old)
    twin = ls.copy()
    twin.name = name
    return twin


def prepare_soft(scene, s):
    """Prepara la collezione dei modelli morbidi (vedi meshutil.is_soft)."""
    _soft["coll"] = meshutil.rebuild_soft_collection(scene, s.soft_outline_only)


def apply_min_length(fs, names, s, k):
    """Scarta i tratti piu' corti della soglia: sono i frammenti che nascono
    dentro le superfici dei modelli molto dettagliati (cuscini, tessuti)."""
    for lineset in fs.linesets:
        soft = lineset.name.endswith(SOFT_SUFFIX)
        base = lineset.name[:-len(SOFT_SUFFIX)] if soft else lineset.name
        if base not in names or lineset.linestyle is None:
            continue
        ls = lineset.linestyle
        ls.use_length_min = s.min_stroke_length > 0.0
        ls.length_min = s.min_stroke_length * k * (SOFT_LENGTH_FACTOR if soft else 1.0)


def _lineset(fs, name, ls, *, crease=True, contour=False, border=True,
             silhouette=True, material_boundary=False):
    """Crea il lineset. Se ci sono modelli morbidi e il lineset disegna gli
    spigoli vivi, quelli sono esclusi da qui e hanno un lineset gemello con
    solo contorni e bordi."""
    coll = _soft["coll"]
    if crease and coll is not None:
        # Sui modelli morbidi niente spigoli nelle pieghe, e i tratti corti dei
        # contorni interni (che spezzano cuscini e superfici) vengono scartati.
        twin = _lineset_raw(fs, name + SOFT_SUFFIX, soft_style(ls), crease=False,
                            contour=contour, border=border, silhouette=silhouette,
                            material_boundary=material_boundary)
        twin.select_by_collection = True
        twin.collection = coll
        twin.collection_negation = "INCLUSIVE"
        lineset = _lineset_raw(fs, name, ls, crease=crease, contour=contour,
                               border=border, silhouette=silhouette,
                               material_boundary=material_boundary)
        lineset.select_by_collection = True
        lineset.collection = coll
        lineset.collection_negation = "EXCLUSIVE"
        return lineset
    return _lineset_raw(fs, name, ls, crease=crease, contour=contour, border=border,
                        silhouette=silhouette, material_boundary=material_boundary)


def _lineset_raw(fs, name, ls, *, crease=True, contour=False, border=True,
                 silhouette=True, material_boundary=False):
    lineset = fs.linesets.new(name)
    lineset.show_render = True
    lineset.select_by_visibility = True
    lineset.select_by_edge_types = True
    lineset.select_by_image_border = False
    lineset.visibility = "VISIBLE"
    lineset.select_silhouette = silhouette
    lineset.select_border = border
    lineset.select_crease = crease
    lineset.select_contour = contour
    lineset.select_material_boundary = material_boundary
    lineset.select_external_contour = False
    lineset.select_edge_mark = False
    lineset.select_suggestive_contour = False
    lineset.select_ridge_valley = False
    lineset.linestyle = ls
    return lineset


def build_freestyle(scene, view_layer, s):
    k = _px_scale(scene)
    scene.render.use_freestyle = True
    scene.render.line_thickness_mode = "ABSOLUTE"
    scene.render.line_thickness = 1.0
    view_layer.use_freestyle = True
    fs = view_layer.freestyle_settings
    fs.mode = "EDITOR"
    fs.use_culling = False
    fs.crease_angle = s.crease_angle

    own = OWN_LINESETS + tuple(n + SOFT_SUFFIX for n in OWN_LINESETS)
    for i in reversed(range(len(fs.linesets))):
        if fs.linesets[i].name in own:
            meshutil.detach_collection(fs.linesets[i])
            fs.linesets.remove(fs.linesets[i])
    prepare_soft(scene, s)
    for other in fs.linesets:
        other.show_render = False

    # Matita: linee sottili e grigie.
    ls = _linestyle(LS_PENCIL + "_Style")
    ls.color = s.pencil_color
    ls.thickness = s.pencil_thickness * k
    ls.alpha = 0.85
    if s.double_stroke:
        # Tratto doppio a mano libera: ripassa gli stessi spigoli della china,
        # leggermente spostato. E' il look "sketch".
        _tremor(ls, amplitude=s.tremor * 1.8 * k, scale=18.0 * k, sampling=8.0 * k)
        n = ls.thickness_modifiers.new(type="NOISE", name="Pressione")
        n.amplitude = s.pencil_thickness * 0.35 * k
        n.period = 14.0 * k
        n.seed = 3
        n.use_asymmetric = False
        _distance_fade(ls, s)
        _lineset(fs, LS_PENCIL, ls, crease=True, contour=True, border=True,
                 silhouette=True, material_boundary=True)
    else:
        # Regolare: la matita disegna solo i dettagli (bordi tra materiali e
        # spigoli marcati), mai le linee gia' tracciate dalla china.
        _bow(ls, s.bow * 0.8 * k, 240.0 * k, k)
        _tremor(ls, amplitude=s.tremor * k, scale=26.0 * k, sampling=8.0 * k)
        _distance_fade(ls, s)
        pl = _lineset(fs, LS_PENCIL, ls, crease=False, border=False,
                      silhouette=False, material_boundary=True)
        pl.select_edge_mark = True

    # China: contorni principali, scuri e continui.
    def ink_style(name):
        ls = _linestyle(name)
        ls.color = s.ink_color
        ls.thickness = s.ink_thickness * k
        ls.alpha = 1.0
        return ls

    def ink_finish(ls, seed, bow_scale, bow_mul=1.0):
        _bow(ls, s.bow * bow_mul * k, bow_scale * k, k)
        _tremor(ls, amplitude=s.tremor * k, scale=26.0 * k, sampling=8.0 * k)
        if s.tremor > 0.0:
            # Pressione variabile solo nel look a mano libera.
            n = ls.thickness_modifiers.new(type="NOISE", name="Pressione")
            n.amplitude = s.ink_thickness * 0.25 * k
            n.period = 22.0 * k
            n.seed = seed
            n.use_asymmetric = False
        _distance_fade(ls, s)

    # Passata base su tutti gli spigoli. Niente prolungamento: sui tratti
    # cortissimi (pomelli, maniglie) genera raggiere.
    ls = ink_style(LS_INK + "_Style")
    ink_finish(ls, 7, bow_scale=300.0)
    _lineset(fs, LS_INK, ls, crease=True, border=True, silhouette=True)

    # Ripasso delle linee vicine alla camera: una seconda passata piu' sottile,
    # spostata e con una curvatura diversa. Sfuma fino a sparire con la distanza.
    if s.double_near:
        d_lo, d_hi = _camera_distances(scene)
        ls = ink_style(LS_DOUBLE + "_Style")
        ls.thickness = s.ink_thickness * 0.65 * k
        ls.alpha = 0.8
        off = ls.geometry_modifiers.new(type="2D_OFFSET", name="Spostamento")
        off.x = 1.6 * k
        off.y = -1.1 * k
        ink_finish(ls, 19, bow_scale=210.0, bow_mul=1.4)
        am = ls.alpha_modifiers.new(type="DISTANCE_FROM_CAMERA", name="Solo vicine")
        am.range_min = d_lo
        am.range_max = d_hi
        am.mapping = "LINEAR"
        am.invert = True          # opaco vicino, trasparente lontano
        _lineset(fs, LS_DOUBLE, ls, crease=True, border=True, silhouette=True)

    # Seconda passata con overshoot, solo sul contorno esterno dei volumi:
    # e' la ripassata che supera gli angoli, tipica del disegno a mano.
    if s.overshoot > 0.0:
        ls = ink_style(LS_OVER + "_Style")
        _tip_and_stretch(ls, k, tip=6.0, stretch=s.overshoot)
        ink_finish(ls, 11, bow_scale=260.0)
        ol = _lineset(fs, LS_OVER, ls, crease=False, border=False, silhouette=False)
        ol.select_external_contour = True

    apply_min_length(fs, OWN_LINESETS, s, k)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def ensure_eevee(scene):
    """Shader to RGB funziona solo in EEVEE. Il backup salva il motore originale."""
    if scene.render.engine.startswith("BLENDER_EEVEE"):
        return
    for name in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            scene.render.engine = name
            return
        except TypeError:
            continue


def update_layers(scene, view_layer, s):
    """Strati che dipendono dall'inquadratura (tratteggio, linee di costruzione,
    carta): da ricalcolare a ogni fotogramma di un'animazione."""
    r = scene.render
    res_x = max(1, int(r.resolution_x * r.resolution_percentage / 100.0))
    res_y = max(1, int(r.resolution_y * r.resolution_percentage / 100.0))

    hatch_map = hatch.make_hatch(scene, view_layer, s, res_x, res_y)

    lines = None
    if s.use_construction:
        k = res_x / 1920.0
        depsgraph = bpy.context.evaluated_depsgraph_get()
        ext = construction.build_extensions(scene, depsgraph, s, res_x, res_y)
        lines = construction.rasterize(ext, res_x, res_y, width=1.5 * k,
                                       alpha_start=0.9, alpha_end=0.15)
    img = paper.make_image(scene, tuple(s.paper_color), s.paper_grain,
                           s.paper_vignette, lines=lines,
                           lines_color=tuple(s.construction_color),
                           hatch=hatch_map, hatch_color=tuple(s.pencil_color))
    paper.build_compositor(scene, img)


def apply(scene, view_layer, s):
    ensure_eevee(scene)
    r = scene.render

    vs = scene.view_settings
    try:
        vs.view_transform = "Standard"
    except TypeError:
        pass
    try:
        vs.look = "None"
    except TypeError:
        pass
    vs.exposure = 0.0
    vs.gamma = 1.0
    r.film_transparent = False

    scene.world = build_world(s.ambient)
    view_layer.material_override = build_material()
    build_freestyle(scene, view_layer, s)
    update_layers(scene, view_layer, s)
