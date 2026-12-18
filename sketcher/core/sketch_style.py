"""Stile Sketch: schizzo a pennarello a punta grossa.

- Linee: poche, grosse, con spessore variabile (punta piatta), che superano
  gli angoli e vengono ripassate. I dettagli minuti vengono eliminati.
- Ombre: campitura a pennellate larghe di pennarello ad alcol. Ogni
  pennellata supera un po' il bordo dell'ombra, le pennellate non sono
  parallele e solo dove si sovrappongono il grigio e' un po' piu' scuro.
- Carta: bianca, con bordi che sfumano.

Riusa i componenti del Drawing (materiale a strisce, Freestyle, carta).
"""

import math

import bpy

from . import drawing_style as dr
from . import marker, paper

MAT_NAME = "Sketcher_Sketch_Override"
LS_MAIN = "Sketcher_Sketch_Marker"
LS_REPASS = "Sketcher_Sketch_Repass"
LS_OUTLINE = "Sketcher_Sketch_Outline"
OWN_LINESETS = (LS_MAIN, LS_REPASS, LS_OUTLINE)


# ---------------------------------------------------------------------------
# Materiale: bianco piatto (la campitura e' disegnata a parte, a pennellate)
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

    own = OWN_LINESETS + dr.OWN_LINESETS
    own = own + tuple(n + dr.SOFT_SUFFIX for n in own)
    for i in reversed(range(len(fs.linesets))):
        if fs.linesets[i].name in own:
            dr.meshutil.detach_collection(fs.linesets[i])
            fs.linesets.remove(fs.linesets[i])
    dr.prepare_soft(scene, s)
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

    dr.apply_min_length(fs, OWN_LINESETS, s, k)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def update_layers(scene, view_layer, s):
    """Campitura a pennellate e carta: dipendono dall'inquadratura, quindi si
    ricalcolano a ogni fotogramma di un'animazione."""
    r = scene.render
    res_x = max(1, int(r.resolution_x * r.resolution_percentage / 100.0))
    res_y = max(1, int(r.resolution_y * r.resolution_percentage / 100.0))

    # Forma delle ombre (render rapido) -> pennellate -> mappa di copertura.
    mask = marker.render_shadow_mask(scene, view_layer, s.sk_gain, s.sk_fill_threshold)
    fill = marker.make_fill(
        mask, res_x, res_y,
        width_frac=s.sk_marker_width, base_angle=s.sk_marker_angle,
        angle_var_deg=s.sk_marker_angle_var, overspill=s.sk_marker_overspill,
        alpha=s.sk_fill_strength)
    img = paper.make_image(scene, tuple(s.sk_paper_color), s.sk_paper_grain,
                           s.sk_paper_vignette, fill=fill,
                           fill_color=tuple(s.sk_fill_color))
    paper.build_compositor(scene, img)


def apply(scene, view_layer, s):
    dr.ensure_eevee(scene)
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

    scene.world = dr.build_world(s.sk_ambient)
    view_layer.material_override = build_material()
    build_freestyle(scene, view_layer, s)
    update_layers(scene, view_layer, s)
