"""Anteprima in tempo reale nel viewport.

Versione semplificata del render finale:

- Il viewport passa in modalita' Rendered (EEVEE) con il materiale di override
  dello stile: le tinte e le ombre sono quelle vere della scena.
- Le linee non sono Freestyle (che non lavora dal vivo): gli spigoli vivi, i
  bordi e i contorni si ricavano in Python dalle mesh e si disegnano con un
  draw handler GPU, con test di profondita'.
- Carta, tratteggio, campitura a pennellate e linee di costruzione compaiono
  solo nel render finale.

La scena viene toccata come con "Applica stile" (stesso backup): "Ripristina"
o lo spegnimento dell'anteprima rimettono tutto com'era.
"""

import math

import bpy
import gpu
import numpy as np
from gpu_extras.batch import batch_for_shader

from . import backup, drawing_style, render_style, sketch_style

MAX_EDGES = 2_500_000

_state = {
    "handle": None,        # draw handler
    "areas": {},           # area.as_pointer() -> impostazioni salvate dello spazio
    "signature": None,
    "cache": {},           # (obj, mesh) -> dati degli spigoli
    "dirty": set(),
    "shader": None,
    "depth_shader": None,
    "scene": None,
    "view_layer": None,
}


# ---------------------------------------------------------------------------
# Materiali dell'anteprima
# ---------------------------------------------------------------------------

def _tone_material(name, gain, threshold, shade, lit=(1.0, 1.0, 1.0)):
    """Emissivo: `lit` dove la luce supera la soglia, `shade` altrove."""
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    N, L = nt.nodes, nt.links
    out = N.new("ShaderNodeOutputMaterial")
    emit = N.new("ShaderNodeEmission")
    L.new(emit.outputs["Emission"], out.inputs["Surface"])

    diff = N.new("ShaderNodeBsdfDiffuse")
    diff.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    s2r = N.new("ShaderNodeShaderToRGB")
    L.new(diff.outputs["BSDF"], s2r.inputs["Shader"])
    bw = N.new("ShaderNodeRGBToBW")
    L.new(s2r.outputs["Color"], bw.inputs["Color"])
    g = N.new("ShaderNodeMath")
    g.operation = "MULTIPLY"
    L.new(bw.outputs["Val"], g.inputs[0])
    g.inputs[1].default_value = gain
    is_lit = N.new("ShaderNodeMath")
    is_lit.operation = "GREATER_THAN"
    L.new(g.outputs["Value"], is_lit.inputs[0])
    is_lit.inputs[1].default_value = threshold
    mix = N.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    L.new(is_lit.outputs["Value"], mix.inputs[0])
    mix.inputs[6].default_value = (*shade, 1.0)
    mix.inputs[7].default_value = (*lit, 1.0)
    L.new(mix.outputs[2], emit.inputs["Color"])
    return mat


def _line_params(s):
    """(colore, spessore px a 1920, sporgenza, tremore) dello stile corrente."""
    if s.style == "RENDER":
        return tuple(s.line_color), s.line_thickness * 1.0, 0.0, 0.0
    if s.style == "DRAWING":
        return tuple(s.ink_color), s.ink_thickness * 1.1, 0.025, 0.004
    return tuple(s.sk_color), s.sk_thickness * 1.0, 0.05, 0.018


def _signature(s):
    keys = ["style", "crease_angle", "use_material_boundary", "render_variant",
            "clay_color", "background_color", "line_thickness", "line_color",
            "ink_color", "ink_thickness", "hatch_gain", "hatch_threshold",
            "ambient", "sk_color", "sk_thickness", "sk_gain", "sk_fill_threshold",
            "sk_fill_color", "sk_fill_strength", "sk_ambient"]
    out = []
    for k in keys:
        v = getattr(s, k)
        try:
            v = tuple(v)
        except TypeError:
            pass
        out.append(v)
    return tuple(out)


def _configure(scene, view_layer, s):
    """Materiale di override, mondo e gestione colore dello stile corrente."""
    drawing_style.ensure_eevee(scene)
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
    scene.render.film_transparent = False

    if s.style == "RENDER":
        view_layer.material_override = render_style._build_override_material(
            s.render_variant, tuple(s.clay_color))
        scene.world = render_style._build_world(s.render_variant, tuple(s.background_color))
    elif s.style == "DRAWING":
        view_layer.material_override = _tone_material(
            "Sketcher_Preview_Drawing", s.hatch_gain, s.hatch_threshold, (0.9, 0.9, 0.9))
        scene.world = drawing_style.build_world(s.ambient)
    else:
        c = tuple(s.sk_fill_color)
        a = s.sk_fill_strength
        shade = tuple(1.0 - a * (1.0 - x) for x in c)
        view_layer.material_override = _tone_material(
            "Sketcher_Preview_Sketch", s.sk_gain, s.sk_fill_threshold, shade)
        scene.world = drawing_style.build_world(s.sk_ambient)
    _state["signature"] = _signature(s)


# ---------------------------------------------------------------------------
# Spigoli delle mesh
# ---------------------------------------------------------------------------

def _build_edges(me, crease, material_boundary):
    """Estrae gli spigoli sempre visibili (bordi, vivi) e quelli candidati al
    contorno (due facce, non vivi). Coordinate locali."""
    nv = len(me.vertices)
    ne = len(me.edges)
    npoly = len(me.polygons)
    if nv == 0 or ne == 0:
        return None
    co = np.empty(nv * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(nv, 3)
    ev = np.empty(ne * 2, dtype=np.int32)
    me.edges.foreach_get("vertices", ev)
    ev = ev.reshape(ne, 2)

    always = np.zeros(ne, dtype=bool)
    sil_idx = np.zeros(0, dtype=np.int64)
    n1 = n2 = np.zeros((0, 3), dtype=np.float32)

    if npoly == 0:
        always[:] = True            # solo spigoli: si disegnano tutti
    else:
        nrm = np.empty(npoly * 3, dtype=np.float32)
        me.polygons.foreach_get("normal", nrm)
        nrm = nrm.reshape(npoly, 3)
        lt = np.empty(npoly, dtype=np.int32)
        me.polygons.foreach_get("loop_total", lt)
        nl = len(me.loops)
        le = np.empty(nl, dtype=np.int32)
        me.loops.foreach_get("edge_index", le)
        fol = np.repeat(np.arange(npoly, dtype=np.int64), lt)
        order = np.argsort(le, kind="stable")
        se, sf = le[order], fol[order]
        counts = np.bincount(le, minlength=ne)
        starts = np.concatenate(([0], np.cumsum(counts)[:-1]))

        always |= counts != 2       # bordi e spigoli non manifold
        two = np.nonzero(counts == 2)[0]
        f1 = sf[starts[two]]
        f2 = sf[starts[two] + 1]
        cosang = np.sum(nrm[f1] * nrm[f2], axis=1)
        # Come Freestyle: `crease` e' l'angolo tra le facce (piatto = 180 gradi),
        # quindi lo spigolo e' vivo se la deviazione tra le normali supera pi - crease.
        sharp = cosang < math.cos(math.pi - crease)
        always[two[sharp]] = True
        if material_boundary:
            mi = np.zeros(npoly, dtype=np.int32)
            try:
                me.polygons.foreach_get("material_index", mi)
            except (AttributeError, RuntimeError):
                pass
            always[two[mi[f1] != mi[f2]]] = True
        smooth = two[~sharp]
        keep = ~always[smooth]
        sil_idx = smooth[keep]
        n1 = nrm[f1[~sharp][keep]]
        n2 = nrm[f2[~sharp][keep]]

    me.calc_loop_triangles()
    nt = len(me.loop_triangles)
    tv = np.empty(nt * 3, dtype=np.int32)
    me.loop_triangles.foreach_get("vertices", tv)
    tris = co[tv]                               # (nt * 3, 3)

    rng = np.random.default_rng(5)
    a_idx = np.nonzero(always)[0]
    return {
        "tris": tris, "batch": None,
        "A": co[ev[a_idx]],                      # (na, 2, 3)
        "S": co[ev[sil_idx]],                    # (ns, 2, 3)
        "n1": n1, "n2": n2,
        "rA": rng.random((len(a_idx), 3)).astype(np.float32),
        "rS": rng.random((len(sil_idx), 3)).astype(np.float32),
    }


def _entry(obj, me, s):
    key = (obj.name_full, me.name_full)
    e = _state["cache"].get(key)
    crease = float(s.crease_angle)
    mb = bool(s.use_material_boundary)
    stale = (e is None or e["crease"] != crease or e["mb"] != mb
             or obj.name_full in _state["dirty"] or me.name_full in _state["dirty"]
             or obj.original.name_full in _state["dirty"])
    if stale:
        data = _build_edges(me, crease, mb)
        e = {"data": data, "crease": crease, "mb": mb}
        _state["cache"][key] = e
    return e["data"]


def _collect_lines(depsgraph, s, cam_pos, view_dir, persp):
    """Segmenti mondo (P0, P1, rnd) di tutte le mesh visibili."""
    P0, P1, RR = [], [], []
    draws = []
    total = 0
    for inst in depsgraph.object_instances:
        obj = inst.object
        if obj.type != "MESH":
            continue
        if not inst.show_self:
            continue
        if obj.display_type in {"WIRE", "BOUNDS"}:
            continue
        me = obj.data
        data = _entry(obj, me, s)
        if data is None:
            continue
        draws.append((data, inst.matrix_world.copy()))
        M = np.array(inst.matrix_world, dtype=np.float32)
        R, t = M[:3, :3], M[:3, 3]

        if len(data["A"]):
            w = data["A"].reshape(-1, 3) @ R.T + t
            w = w.reshape(-1, 2, 3)
            P0.append(w[:, 0]); P1.append(w[:, 1]); RR.append(data["rA"])
            total += len(w)
        if len(data["S"]):
            w = data["S"].reshape(-1, 3) @ R.T + t
            w = w.reshape(-1, 2, 3)
            try:
                inv = np.linalg.inv(R)
            except np.linalg.LinAlgError:
                continue
            n1 = data["n1"] @ inv
            n2 = data["n2"] @ inv
            if persp:
                v = cam_pos[None, :] - w.mean(axis=1)
            else:
                v = np.broadcast_to(view_dir[None, :], (len(w), 3))
            sil = (np.sum(n1 * v, axis=1) * np.sum(n2 * v, axis=1)) < 0.0
            if sil.any():
                ws = w[sil]
                P0.append(ws[:, 0]); P1.append(ws[:, 1]); RR.append(data["rS"][sil])
                total += int(sil.sum())
        if total > MAX_EDGES:
            break
    if not P0:
        return None, draws
    return (np.concatenate(P0), np.concatenate(P1), np.concatenate(RR)), draws


def _depth_prepass(draws):
    """Scrive solo la profondita' delle mesh: le linee dietro le facce spariscono,
    qualunque sia il motore e il depth buffer del viewport."""
    if _state["depth_shader"] is None:
        _state["depth_shader"] = gpu.shader.from_builtin("UNIFORM_COLOR")
    sh = _state["depth_shader"]
    fb = gpu.state.active_framebuffer_get()
    fb.clear(depth=1.0)
    gpu.state.depth_test_set("LESS_EQUAL")
    gpu.state.depth_mask_set(True)
    gpu.state.color_mask_set(False, False, False, False)
    sh.bind()
    sh.uniform_float("color", (0.0, 0.0, 0.0, 0.0))
    for data, mw in draws:
        if len(data["tris"]) == 0:
            continue
        if data["batch"] is None:
            data["batch"] = batch_for_shader(sh, "TRIS", {"pos": data["tris"]})
        with gpu.matrix.push_pop():
            gpu.matrix.multiply_matrix(mw)
            data["batch"].draw(sh)
    gpu.state.color_mask_set(True, True, True, True)


def _stylize(P0, P1, rnd, overshoot, tremor, cam_pos, view_dir, persp):
    """Sporgenza agli estremi e un leggero cedimento a meta' tratto."""
    d = P1 - P0
    if overshoot > 0:
        ext = d * (overshoot * rnd[:, 0:1])
        ext0 = d * (overshoot * rnd[:, 1:2])
        P0 = P0 - ext0
        P1 = P1 + ext
        d = P1 - P0
    if tremor <= 0:
        return P0, P1, None, None
    mid = 0.5 * (P0 + P1)
    to = (cam_pos[None, :] - mid) if persp else np.broadcast_to(view_dir[None, :], mid.shape)
    perp = np.cross(d, to)
    ln = np.linalg.norm(perp, axis=1, keepdims=True)
    perp = perp / np.maximum(ln, 1e-9)
    length = np.linalg.norm(d, axis=1, keepdims=True)
    M = mid + perp * (length * tremor * (rnd[:, 2:3] * 2.0 - 1.0))
    return P0, M, M, P1


# ---------------------------------------------------------------------------
# Disegno
# ---------------------------------------------------------------------------

def _draw():
    context = bpy.context
    scene = context.scene
    s = scene.sketcher
    space = context.space_data
    rv3d = context.region_data
    region = context.region
    if space is None or rv3d is None or space.type != "VIEW_3D":
        return
    if space.shading.type != "RENDERED" or not s.preview_active:
        return
    draw_lines(s, context.evaluated_depsgraph_get(), rv3d.view_matrix,
               bool(rv3d.is_perspective), float(rv3d.view_distance),
               region.width, region.height)


def draw_lines(s, depsgraph, view_matrix, persp, view_distance, width, height):
    """Disegna le linee dello stile con la vista data (nel contesto GPU attivo)."""
    inv = np.array(view_matrix.inverted(), dtype=np.float32)
    cam_pos = inv[:3, 3].copy()
    view_dir = inv[:3, 2].copy()            # dal soggetto verso l'osservatore
    view_dir /= max(1e-9, float(np.linalg.norm(view_dir)))

    got, draws = _collect_lines(depsgraph, s, cam_pos, view_dir, persp)
    _state["dirty"].clear()
    if got is None:
        return
    P0, P1, rnd = got

    color, thick, overshoot, tremor = _line_params(s)
    P0, A1, B0, B1 = _stylize(P0, P1, rnd, overshoot, tremor, cam_pos, view_dir, persp)
    if B0 is None:
        a, b = P0, A1
    else:
        a = np.concatenate([P0, B0])
        b = np.concatenate([A1, B1])

    # Leggero avvicinamento all'osservatore: evita lo z-fighting con le facce.
    if persp:
        a = a + (cam_pos[None, :] - a) * 0.0025
        b = b + (cam_pos[None, :] - b) * 0.0025
    else:
        off = view_dir * 0.0025 * max(1.0, view_distance)
        a = a + off
        b = b + off

    coords = np.empty((len(a) * 2, 3), dtype=np.float32)
    coords[0::2] = a
    coords[1::2] = b

    if _state["shader"] is None:
        _state["shader"] = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    shader = _state["shader"]
    batch = batch_for_shader(shader, "LINES", {"pos": coords})

    _depth_prepass(draws)

    scale = min(1.6, max(0.6, width / 1600.0))
    gpu.state.blend_set("ALPHA")
    gpu.state.depth_test_set("LESS_EQUAL")
    gpu.state.depth_mask_set(False)
    shader.bind()
    shader.uniform_float("viewportSize", (width, height))
    shader.uniform_float("lineWidth", max(1.0, thick * scale))
    shader.uniform_float("color", (*color, 1.0))
    batch.draw(shader)
    gpu.state.depth_mask_set(True)
    gpu.state.depth_test_set("NONE")
    gpu.state.blend_set("NONE")


# ---------------------------------------------------------------------------
# Aggiornamento: modifiche alla scena e ai parametri
# ---------------------------------------------------------------------------

def _tag_redraw():
    wm = bpy.context.window_manager
    for win in wm.windows:
        for area in win.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()


def _on_depsgraph(scene, depsgraph):
    if not is_active():
        return
    for u in depsgraph.updates:
        if u.is_updated_geometry:
            _state["dirty"].add(u.id.name_full)
    s = getattr(bpy.context.scene, "sketcher", None)
    if s is not None and s.preview_active and _signature(s) != _state["signature"]:
        _configure(bpy.context.scene, bpy.context.view_layer, s)
    _tag_redraw()


def _poll():
    """Controllo periodico: i parametri che cambiano i materiali non sempre
    generano un aggiornamento della scena."""
    if not is_active():
        return None
    sc = bpy.data.scenes.get(_state["scene"])
    if sc is not None and sc.sketcher.preview_active:
        vl = sc.view_layers.get(_state["view_layer"]) or sc.view_layers[0]
        if _signature(sc.sketcher) != _state["signature"]:
            _configure(sc, vl, sc.sketcher)
            _tag_redraw()
    return 0.3


@bpy.app.handlers.persistent
def _on_load(_dummy):
    """Il draw handler non sopravvive al caricamento di un file."""
    _state["areas"].clear()
    _state["cache"].clear()
    for sc in bpy.data.scenes:
        if hasattr(sc, "sketcher"):
            sc.sketcher.preview_active = False
    _remove_handler()


def _remove_handler():
    if _state["handle"] is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_state["handle"], "WINDOW")
        _state["handle"] = None
    if _on_depsgraph in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_on_depsgraph)
    if bpy.app.timers.is_registered(_poll):
        bpy.app.timers.unregister(_poll)


# ---------------------------------------------------------------------------
# Accensione e spegnimento
# ---------------------------------------------------------------------------

def is_active():
    return _state["handle"] is not None


def start(context):
    scene = context.scene
    view_layer = context.view_layer
    s = scene.sketcher
    stop(context, keep_flag=True)

    backup.restore(scene, view_layer)
    backup.save(scene, view_layer)
    _configure(scene, view_layer, s)

    # Il viewport attivo passa in Rendered, senza overlay.
    areas = [context.area] if context.area and context.area.type == "VIEW_3D" else []
    for area in areas:
        sp = area.spaces.active
        _state["areas"][area.as_pointer()] = {
            "shading": sp.shading.type,
            "overlays": sp.overlay.show_overlays,
        }
        sp.shading.type = "RENDERED"
        sp.overlay.show_overlays = False

    _state["handle"] = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_VIEW")
    if _on_depsgraph not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(_on_depsgraph)
    s.preview_active = True
    _state["scene"] = scene.name
    _state["view_layer"] = view_layer.name
    bpy.app.timers.register(_poll, first_interval=0.3)
    _tag_redraw()


def stop(context, keep_flag=False):
    scene = context.scene
    s = scene.sketcher
    was = is_active()
    _remove_handler()
    for win in context.window_manager.windows:
        for area in win.screen.areas:
            saved = _state["areas"].pop(area.as_pointer(), None)
            if saved and area.type == "VIEW_3D":
                sp = area.spaces.active
                sp.shading.type = saved["shading"]
                sp.overlay.show_overlays = saved["overlays"]
    _state["areas"].clear()
    _state["cache"].clear()
    if was or s.preview_active:
        backup.restore(scene, context.view_layer)
    if not keep_flag:
        s.preview_active = False
        _tag_redraw()
    else:
        s.preview_active = False


def register():
    if _on_load not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_on_load)


def unregister():
    if _on_load in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_load)
    _remove_handler()
