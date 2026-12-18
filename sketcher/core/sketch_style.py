"""Stile Sketch: schizzo a pennarello a punta grossa.

- Linee: poche, grosse, con spessore variabile (punta piatta), che superano
  gli angoli e vengono ripassate. I dettagli minuti vengono eliminati.
- Ombre: campitura grigia di pennarello con bordo irregolare e striature,
  piu' un tratteggio diagonale rado e spesso nelle ombre piu' scure.
- Carta: bianca, con bordi che sfumano.

Riusa i componenti del Drawing (materiale a strisce, Freestyle, carta).
"""

import math

import bpy

from . import drawing_style as dr
from . import paper

MAT_NAME = "Sketcher_Sketch_Override"
LS_MAIN = "Sketcher_Sketch_Marker"
LS_REPASS = "Sketcher_Sketch_Repass"
LS_OUTLINE = "Sketcher_Sketch_Outline"
OWN_LINESETS = (LS_MAIN, LS_REPASS, LS_OUTLINE)


# ---------------------------------------------------------------------------
# Materiale: campitura grigia + tratteggio
# ---------------------------------------------------------------------------

def build_material(s, aspect, res_x):
    mat = bpy.data.materials.get(MAT_NAME)
    if mat is None:
        mat = bpy.data.materials.new(MAT_NAME)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    N, L = nt.nodes, nt.links

    out = N.new("ShaderNodeOutputMaterial")
    out.location = (3600, 0)
    emit = N.new("ShaderNodeEmission")
    emit.location = (3400, 0)
    L.new(emit.outputs["Emission"], out.inputs["Surface"])

    # Luminosita' dell'illuminazione (luci + ombre + mondo) su base bianca.
    diff = N.new("ShaderNodeBsdfDiffuse")
    diff.location = (-1600, 400)
    diff.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    s2r = N.new("ShaderNodeShaderToRGB")
    s2r.location = (-1400, 400)
    L.new(diff.outputs["BSDF"], s2r.inputs["Shader"])
    bw = N.new("ShaderNodeRGBToBW")
    bw.location = (-1200, 400)
    L.new(s2r.outputs["Color"], bw.inputs["Color"])
    gain = N.new("ShaderNodeMath")
    gain.operation = "MULTIPLY"
    gain.location = (-1000, 400)
    L.new(bw.outputs["Val"], gain.inputs[0])
    gain.inputs[1].default_value = s.sk_gain

    tc = N.new("ShaderNodeTexCoord")
    tc.location = (-1600, -200)
    win = tc.outputs["Window"]

    # Bordo irregolare: la luminosita' viene disturbata da un rumore, cosi' la
    # soglia della campitura segue una linea storta, non il bordo dell'ombra.
    jn = N.new("ShaderNodeTexNoise")
    jn.location = (-1000, 0)
    jn.inputs["Scale"].default_value = 9.0
    jn.inputs["Detail"].default_value = 2.0
    L.new(win, jn.inputs["Vector"])
    jm = N.new("ShaderNodeMath")
    jm.operation = "MULTIPLY_ADD"        # (fac - 0.5) * jitter
    jm.location = (-800, 0)
    L.new(jn.outputs["Fac"], jm.inputs[0])
    jm.inputs[1].default_value = s.sk_edge_jitter
    jm.inputs[2].default_value = -0.5 * s.sk_edge_jitter
    lum_j = N.new("ShaderNodeMath")
    lum_j.operation = "ADD"
    lum_j.location = (-600, 200)
    L.new(gain.outputs["Value"], lum_j.inputs[0])
    L.new(jm.outputs["Value"], lum_j.inputs[1])
    lum = lum_j.outputs["Value"]

    thr = s.sk_fill_threshold

    # Campitura: 1 dove la luminosita' scende sotto la soglia (bordo morbido).
    fill = N.new("ShaderNodeMapRange")
    fill.location = (-300, 300)
    fill.clamp = True
    L.new(lum, fill.inputs["Value"])
    fill.inputs["From Min"].default_value = thr
    fill.inputs["From Max"].default_value = thr - 0.05
    fill.inputs["To Min"].default_value = 0.0
    fill.inputs["To Max"].default_value = 0.85
    # Seconda mano, piu' scura, nelle ombre profonde.
    deep = N.new("ShaderNodeMapRange")
    deep.location = (-300, 100)
    deep.clamp = True
    L.new(lum, deep.inputs["Value"])
    deep.inputs["From Min"].default_value = thr * 0.5
    deep.inputs["From Max"].default_value = thr * 0.38
    deep.inputs["To Min"].default_value = 0.0
    deep.inputs["To Max"].default_value = 0.5
    fsum = N.new("ShaderNodeMath")
    fsum.operation = "ADD"
    fsum.use_clamp = True
    fsum.location = (0, 200)
    L.new(fill.outputs["Result"], fsum.inputs[0])
    L.new(deep.outputs["Result"], fsum.inputs[1])

    # Striature: il pennarello lascia strisce quasi verticali piu' chiare.
    const = N.new("ShaderNodeValue")
    const.location = (-300, -400)
    const.outputs[0].default_value = 0.0
    eps = min(0.4, 1.5 * 26.0 / max(1, res_x))
    streak = dr._stripe(nt, win, const.outputs[0], angle=math.radians(-7), density=26.0,
                        aspect=aspect, w_from=0.7, w_to=0.25, wobble=0.5,
                        eps=eps, x=-100)
    smod = N.new("ShaderNodeMath")
    smod.operation = "MULTIPLY_ADD"       # 0.74 + 0.26 * striscia
    smod.location = (1700, -500)
    L.new(streak, smod.inputs[0])
    smod.inputs[1].default_value = 0.26
    smod.inputs[2].default_value = 0.74

    f1 = N.new("ShaderNodeMath")
    f1.operation = "MULTIPLY"
    f1.location = (1900, 200)
    L.new(fsum.outputs["Value"], f1.inputs[0])
    L.new(smod.outputs["Value"], f1.inputs[1])
    f2 = N.new("ShaderNodeMath")
    f2.operation = "MULTIPLY"
    f2.location = (2100, 200)
    L.new(f1.outputs["Value"], f2.inputs[0])
    f2.inputs[1].default_value = s.sk_fill_strength

    mix1 = N.new("ShaderNodeMix")
    mix1.data_type = "RGBA"
    mix1.location = (2300, 100)
    L.new(f2.outputs["Value"], mix1.inputs[0])
    mix1.inputs[6].default_value = (1.0, 1.0, 1.0, 1.0)
    mix1.inputs[7].default_value = (*s.sk_fill_color, 1.0)
    last = mix1.outputs[2]

    # Tratteggio rado e spesso solo nelle ombre piu' scure.
    if s.sk_hatch:
        eps_h = min(0.4, 1.5 * s.sk_hatch_density / max(1, res_x))
        hatch = dr._stripe(nt, win, lum, angle=s.sk_hatch_angle,
                           density=s.sk_hatch_density, aspect=aspect,
                           w_from=thr * 0.92, w_to=thr * 0.35, wobble=0.4,
                           eps=eps_h, x=-100 + 0, max_w=0.2)
        hk = N.new("ShaderNodeMath")
        hk.operation = "MULTIPLY"
        hk.location = (2500, -300)
        L.new(hatch, hk.inputs[0])
        hk.inputs[1].default_value = s.sk_hatch_strength
        mix2 = N.new("ShaderNodeMix")
        mix2.data_type = "RGBA"
        mix2.location = (2900, 0)
        L.new(hk.outputs["Value"], mix2.inputs[0])
        L.new(last, mix2.inputs[6])
        mix2.inputs[7].default_value = (*s.sk_color, 1.0)
        last = mix2.outputs[2]

    L.new(last, emit.inputs["Color"])
    return mat


# ---------------------------------------------------------------------------
# Linee a pennarello
# ---------------------------------------------------------------------------

def _marker_style(name, s, k, thickness_mul=1.0, alpha=1.0):
    ls = dr._linestyle(name)
    ls.color = s.sk_color
    ls.thickness = s.sk_thickness * thickness_mul * k
    ls.alpha = alpha
    return ls


def _marker_finish(ls, s, k, seed, bow_scale, bow_mul=1.0, tremor_mul=1.0):
    dr._bow(ls, s.sk_bow * bow_mul * k, bow_scale * k, k)
    dr._tremor(ls, amplitude=s.sk_tremor * tremor_mul * k, scale=24.0 * k, sampling=8.0 * k)
    t = s.sk_thickness * k
    # Punta piatta: piu' spessa o piu' sottile a seconda dell'inclinazione.
    cal = ls.thickness_modifiers.new(type="CALLIGRAPHY", name="Punta piatta")
    cal.orientation = math.radians(35.0)
    cal.thickness_min = 0.6 * t
    cal.thickness_max = 1.3 * t
    # Pressione irregolare lungo il tratto.
    n = ls.thickness_modifiers.new(type="NOISE", name="Pressione")
    n.amplitude = 0.3 * t
    n.period = 38.0 * k
    n.seed = seed
    n.use_asymmetric = False
    dr._distance_fade(ls, s)


def build_freestyle(scene, view_layer, s):
    k = dr._px_scale(scene)
    scene.render.use_freestyle = True
    scene.render.line_thickness_mode = "ABSOLUTE"
    scene.render.line_thickness = 1.0
    view_layer.use_freestyle = True
    fs = view_layer.freestyle_settings
    fs.mode = "EDITOR"
    fs.use_culling = False
    fs.crease_angle = s.crease_angle

    for i in reversed(range(len(fs.linesets))):
        if fs.linesets[i].name in OWN_LINESETS + dr.OWN_LINESETS:
            fs.linesets.remove(fs.linesets[i])
    for other in fs.linesets:
        other.show_render = False

    tip = s.sk_detail

    # Passata principale: tutti gli spigoli, tolti i dettagli minuti. Le linee
    # lunghe superano gli angoli (overshoot).
    ls = _marker_style(LS_MAIN + "_Style", s, k)
    if tip > 0.0:
        dr._tip_and_stretch(ls, k, tip=tip, stretch=s.sk_overshoot)
    _marker_finish(ls, s, k, seed=5, bow_scale=280.0)
    dr._lineset(fs, LS_MAIN, ls, crease=True, border=True, silhouette=True)

    # Ripasso: seconda passata piu' sottile, spostata e con altra curvatura,
    # solo sul contorno esterno dei volumi: a mano si ripassa il profilo, non
    # ogni dettaglio.
    if s.sk_repass:
        ls = _marker_style(LS_REPASS + "_Style", s, k, thickness_mul=0.6, alpha=0.9)
        dr._tip_and_stretch(ls, k, tip=max(tip, 8.0), stretch=s.sk_overshoot * 0.7)
        off = ls.geometry_modifiers.new(type="2D_OFFSET", name="Spostamento")
        off.x = 2.6 * k
        off.y = -2.0 * k
        _marker_finish(ls, s, k, seed=17, bow_scale=190.0, bow_mul=1.5, tremor_mul=1.2)
        rl = dr._lineset(fs, LS_REPASS, ls, crease=False, border=False, silhouette=False)
        rl.select_external_contour = True

    # Contorno marcato: il contorno esterno dei volumi, piu' spesso.
    if s.sk_outline:
        ls = _marker_style(LS_OUTLINE + "_Style", s, k, thickness_mul=1.5)
        if tip > 0.0:
            dr._tip_and_stretch(ls, k, tip=max(tip, 8.0) * 1.5, stretch=s.sk_overshoot * 0.4)
        _marker_finish(ls, s, k, seed=29, bow_scale=330.0, bow_mul=0.8)
        ol = dr._lineset(fs, LS_OUTLINE, ls, crease=False, border=False, silhouette=False)
        ol.select_external_contour = True


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def apply(scene, view_layer, s):
    dr.ensure_eevee(scene)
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
    scene.world = dr.build_world(s.sk_ambient)
    build_freestyle(scene, view_layer, s)

    img = paper.make_image(scene, tuple(s.sk_paper_color), s.sk_paper_grain,
                           s.sk_paper_vignette)
    paper.build_compositor(scene, img)
