"""Stile Drawing: matita e china.

Tre livelli di linea (Freestyle), tratteggio procedurale nel materiale di
override (segue luci e ombre) e carta con grana nel compositor.

- China: contorni scuri, continui, con leggero tremolio e overshoot.
- Matita: dettagli sottili e grigi, a tratto doppio.
- Costruzione: spigoli prolungati oltre i vertici, tenui.
"""

import math

import bpy
from mathutils import Vector

from . import construction, paper

MAT_NAME = "Sketcher_Drawing_Override"
WORLD_NAME = "Sketcher_Drawing_World"
LS_INK = "Sketcher_Drawing_Ink"
LS_PENCIL = "Sketcher_Drawing_Pencil"
LS_CONSTR = "Sketcher_Drawing_Construction"
LS_OVER = "Sketcher_Drawing_Overshoot"
LS_DOUBLE = "Sketcher_Drawing_Double"
OWN_LINESETS = (LS_INK, LS_PENCIL, LS_CONSTR, LS_OVER, LS_DOUBLE)


# ---------------------------------------------------------------------------
# Materiale con tratteggio
# ---------------------------------------------------------------------------

def _stripe(nt, win, lum, *, angle, density, aspect, w_from, w_to, wobble, eps, x,
            max_w=0.55):
    """Costruisce un set di strisce parallele. Ritorna il socket 0..1.

    win: socket delle coordinate Window; lum: socket della luminosita'.
    w_from/w_to: luminosita' a cui le linee compaiono / raggiungono la
    larghezza massima. Piu' scuro = linea piu' larga.
    """
    N = nt.nodes
    L = nt.links
    x0, y0 = x, 0

    mapping = N.new("ShaderNodeMapping")
    mapping.location = (x0, y0)
    mapping.inputs["Scale"].default_value = (1.0, aspect, 1.0)
    mapping.inputs["Rotation"].default_value = (0.0, 0.0, angle)
    L.new(win, mapping.inputs["Vector"])

    sep = N.new("ShaderNodeSeparateXYZ")
    sep.location = (x0 + 200, y0)
    L.new(mapping.outputs["Vector"], sep.inputs["Vector"])

    # Irregolarita': la coordinata del tratteggio viene deformata da due
    # rumori, uno lento (spaziatura e direzione cambiano a larga scala, i tratti
    # non sono tutti paralleli) e uno medio (variazioni locali). La deformazione
    # e' proporzionale alla densita' perche' il rumore agisce sulla pendenza.
    def noise_term(scale, amp, ny):
        nz = N.new("ShaderNodeTexNoise")
        nz.location = (x0, ny)
        nz.inputs["Scale"].default_value = scale
        nz.inputs["Detail"].default_value = 1.0
        L.new(win, nz.inputs["Vector"])
        m = N.new("ShaderNodeMath")
        m.operation = "MULTIPLY_ADD"          # (fac - 0.5) * amp
        m.location = (x0 + 200, ny)
        L.new(nz.outputs["Fac"], m.inputs[0])
        m.inputs[1].default_value = amp
        m.inputs[2].default_value = -0.5 * amp
        return m.outputs["Value"]

    low = noise_term(3.0, 0.25 * density * wobble / 3.0, y0 - 220)
    mid = noise_term(13.0, 0.07 * density * wobble / 13.0, y0 - 420)
    wob = N.new("ShaderNodeMath")
    wob.operation = "ADD"
    wob.location = (x0 + 400, y0 - 320)
    L.new(low, wob.inputs[0])
    L.new(mid, wob.inputs[1])

    mul = N.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.location = (x0 + 400, y0)
    L.new(sep.outputs["X"], mul.inputs[0])
    mul.inputs[1].default_value = density

    add = N.new("ShaderNodeMath")
    add.operation = "ADD"
    add.location = (x0 + 600, y0)
    L.new(mul.outputs["Value"], add.inputs[0])
    L.new(wob.outputs["Value"], add.inputs[1])

    fract = N.new("ShaderNodeMath")
    fract.operation = "FRACT"
    fract.location = (x0 + 800, y0)
    L.new(add.outputs["Value"], fract.inputs[0])

    # Ogni tratto ha il suo spessore: numero casuale per indice di tratto.
    idx = N.new("ShaderNodeMath")
    idx.operation = "FLOOR"
    idx.location = (x0 + 800, y0 - 450)
    L.new(add.outputs["Value"], idx.inputs[0])
    rnd = N.new("ShaderNodeTexWhiteNoise")
    rnd.noise_dimensions = "1D"
    rnd.location = (x0 + 1000, y0 - 450)
    L.new(idx.outputs["Value"], rnd.inputs["W"])
    var = min(1.0, wobble) * 0.35
    wfac = N.new("ShaderNodeMapRange")
    wfac.location = (x0 + 1200, y0 - 450)
    L.new(rnd.outputs["Value"], wfac.inputs["Value"])
    wfac.inputs["To Min"].default_value = 1.0 - var
    wfac.inputs["To Max"].default_value = 1.0 + var

    # Larghezza della linea in funzione della luminosita'.
    width0 = N.new("ShaderNodeMapRange")
    width0.location = (x0 + 400, y0 - 300)
    width0.clamp = True
    L.new(lum, width0.inputs["Value"])
    width0.inputs["From Min"].default_value = w_from
    width0.inputs["From Max"].default_value = w_to
    width0.inputs["To Min"].default_value = 0.0
    width0.inputs["To Max"].default_value = max_w
    width = N.new("ShaderNodeMath")
    width.operation = "MULTIPLY"
    width.location = (x0 + 1400, y0 - 300)
    L.new(width0.outputs["Result"], width.inputs[0])
    L.new(wfac.outputs["Result"], width.inputs[1])

    wmin = N.new("ShaderNodeMath")
    wmin.operation = "SUBTRACT"
    wmin.location = (x0 + 1600, y0 - 300)
    L.new(width.outputs["Value"], wmin.inputs[0])
    wmin.inputs[1].default_value = eps

    # fract < larghezza -> 1, con bordo morbido di ampiezza eps (antialias).
    edge = N.new("ShaderNodeMapRange")
    edge.location = (x0 + 1000, y0)
    edge.clamp = True
    L.new(fract.outputs["Value"], edge.inputs["Value"])
    L.new(wmin.outputs["Value"], edge.inputs["From Min"])
    edge.inputs["From Max"].default_value = 0.0  # sostituito sotto
    add2 = N.new("ShaderNodeMath")
    add2.operation = "ADD"
    add2.location = (x0 + 800, y0 - 300)
    L.new(wmin.outputs["Value"], add2.inputs[0])
    add2.inputs[1].default_value = eps
    L.new(add2.outputs["Value"], edge.inputs["From Max"])
    edge.inputs["To Min"].default_value = 1.0
    edge.inputs["To Max"].default_value = 0.0
    return edge.outputs["Result"]


def build_material(s, aspect, res_x):
    mat = bpy.data.materials.get(MAT_NAME)
    if mat is None:
        mat = bpy.data.materials.new(MAT_NAME)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    N, L = nt.nodes, nt.links

    out = N.new("ShaderNodeOutputMaterial")
    out.location = (3000, 0)
    emit = N.new("ShaderNodeEmission")
    emit.location = (2800, 0)
    L.new(emit.outputs["Emission"], out.inputs["Surface"])

    # Luminosita' dell'illuminazione (luci + ombre + mondo) su base bianca.
    diff = N.new("ShaderNodeBsdfDiffuse")
    diff.location = (-1400, 400)
    diff.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    s2r = N.new("ShaderNodeShaderToRGB")
    s2r.location = (-1200, 400)
    L.new(diff.outputs["BSDF"], s2r.inputs["Shader"])
    bw = N.new("ShaderNodeRGBToBW")
    bw.location = (-1000, 400)
    L.new(s2r.outputs["Color"], bw.inputs["Color"])
    gain = N.new("ShaderNodeMath")
    gain.operation = "MULTIPLY"
    gain.location = (-800, 400)
    L.new(bw.outputs["Val"], gain.inputs[0])
    gain.inputs[1].default_value = s.hatch_gain
    lum = gain.outputs["Value"]

    tc = N.new("ShaderNodeTexCoord")
    tc.location = (-1400, -200)
    win = tc.outputs["Window"]

    # Pixel in unita' di "fract": bordo morbido ~1.5 px.
    eps = min(0.4, 1.5 * s.hatch_density / max(1, res_x))

    # Livello A: diagonale, compare nelle ombre medie.
    a = _stripe(nt, win, lum, angle=s.hatch_angle, density=s.hatch_density,
                aspect=aspect, w_from=s.hatch_threshold, w_to=s.hatch_threshold * 0.35,
                wobble=s.hatch_wobble, eps=eps, x=-500)
    result = a

    # Livello B: incrociato, solo nelle ombre piu' scure.
    if s.hatch_cross:
        b = _stripe(nt, win, lum, angle=s.hatch_angle + math.radians(90.0),
                    density=s.hatch_density, aspect=aspect,
                    w_from=s.hatch_threshold * 0.5, w_to=s.hatch_threshold * 0.12,
                    wobble=s.hatch_wobble, eps=eps, x=-500 + 0)
        # sposta i nodi del livello B in basso per leggibilita'
        mx = N.new("ShaderNodeMath")
        mx.operation = "MAXIMUM"
        mx.location = (700, 0)
        L.new(a, mx.inputs[0])
        L.new(b, mx.inputs[1])
        result = mx.outputs["Value"]

    # Grana della grafite: spezza il tratto in punti.
    grain = N.new("ShaderNodeTexNoise")
    grain.location = (200, -600)
    grain.inputs["Scale"].default_value = 260.0
    grain.inputs["Detail"].default_value = 2.0
    L.new(win, grain.inputs["Vector"])
    gmap = N.new("ShaderNodeMapRange")
    gmap.location = (400, -600)
    gmap.clamp = True
    L.new(grain.outputs["Fac"], gmap.inputs["Value"])
    gmap.inputs["From Min"].default_value = 0.35
    gmap.inputs["From Max"].default_value = 0.65
    gmap.inputs["To Min"].default_value = 0.55
    gmap.inputs["To Max"].default_value = 1.0

    gm = N.new("ShaderNodeMath")
    gm.operation = "MULTIPLY"
    gm.location = (1000, 0)
    L.new(result, gm.inputs[0])
    L.new(gmap.outputs["Result"], gm.inputs[1])

    k = N.new("ShaderNodeMath")
    k.operation = "MULTIPLY"
    k.location = (1200, 0)
    L.new(gm.outputs["Value"], k.inputs[0])
    k.inputs[1].default_value = s.hatch_strength

    mix = N.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.location = (1500, 0)
    L.new(k.outputs["Value"], mix.inputs[0])
    mix.inputs[6].default_value = (1.0, 1.0, 1.0, 1.0)
    mix.inputs[7].default_value = (*s.pencil_color, 1.0)
    L.new(mix.outputs[2], emit.inputs["Color"])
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


def _lineset(fs, name, ls, *, crease=True, contour=False, border=True,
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

    for i in reversed(range(len(fs.linesets))):
        if fs.linesets[i].name in OWN_LINESETS:
            fs.linesets.remove(fs.linesets[i])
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


def apply(scene, view_layer, s):
    ensure_eevee(scene)
    r = scene.render
    res_x = max(1, int(r.resolution_x * r.resolution_percentage / 100.0))
    res_y = max(1, int(r.resolution_y * r.resolution_percentage / 100.0))
    aspect = res_y / res_x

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

    view_layer.material_override = build_material(s, aspect, res_x)
    scene.world = build_world(s.ambient)
    build_freestyle(scene, view_layer, s)

    lines = None
    if s.use_construction:
        k = res_x / 1920.0
        depsgraph = bpy.context.evaluated_depsgraph_get()
        ext = construction.build_extensions(scene, depsgraph, s, res_x, res_y)
        lines = construction.rasterize(ext, res_x, res_y, width=1.5 * k,
                                       alpha_start=0.9, alpha_end=0.15)
    img = paper.make_image(scene, tuple(s.paper_color), s.paper_grain,
                           s.paper_vignette, lines=lines,
                           lines_color=tuple(s.construction_color))
    paper.build_compositor(scene, img)
