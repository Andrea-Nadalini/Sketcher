"""Campitura a pennarello ad alcol.

Le ombre vengono riempite con pennellate larghe e piatte:

- ogni pennellata continua un po' oltre il bordo dell'ombra (non e' ritagliata
  sulla maschera);
- le pennellate non sono parallele: ogni area ha una direzione di base, e ogni
  pennellata se ne discosta di qualche grado;
- hanno tutte lo stesso tono; solo dove due si sovrappongono il grigio
  diventa un po' piu' scuro (l'opacita' si somma come l'inchiostro).

La forma delle ombre si ricava da un render rapido a bassa risoluzione con un
materiale che vale 0 in ombra e 1 in luce.
"""

import math
import os
import tempfile

import bpy
import numpy as np

MASK_MAT = "Sketcher_Sketch_Mask"

# Cache dei render a bassa risoluzione. E' attiva solo quando chi chiama (la
# riapplicazione automatica dell'anteprima) fornisce una chiave che descrive la
# scena: camera, risoluzione, geometria, luci. Cambiare solo un parametro del
# tratteggio o della carta non rifa' i render. Senza chiave non si memorizza nulla.
_cache = {"key": None, "on": False, "data": {}}


def set_cache_key(key):
    """Abilita la cache per la chiave data; con None la sospende ma conserva i
    render, che tornano validi se la prossima chiave e' uguale. Se la chiave
    cambia, i render memorizzati non valgono piu'."""
    if key is None:
        _cache["on"] = False
        return
    if key != _cache["key"]:
        _cache["data"].clear()
    _cache["key"] = key
    _cache["on"] = True


def clear_cache():
    _cache["key"] = None
    _cache["on"] = False
    _cache["data"].clear()


# ---------------------------------------------------------------------------
# Maschera delle ombre
# ---------------------------------------------------------------------------

def _mask_material(gain, threshold):
    mat = bpy.data.materials.get(MASK_MAT)
    if mat is None:
        mat = bpy.data.materials.new(MASK_MAT)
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
    lit = N.new("ShaderNodeMath")
    lit.operation = "GREATER_THAN"
    L.new(g.outputs["Value"], lit.inputs[0])
    lit.inputs[1].default_value = threshold
    L.new(lit.outputs["Value"], emit.inputs["Color"])
    return mat


def render_lowres(scene, view_layer, material, width=640):
    """Render rapido a bassa risoluzione con un materiale di override.
    Ritorna un array float (h, w, 4), riga 0 in alto. Sfondo trasparente, nessun
    filtro sui bordi, niente Freestyle/compositor. Le impostazioni toccate
    vengono ripristinate. L'array e' di sola lettura per chi lo riceve."""
    r = scene.render
    saved = {
        "override": view_layer.material_override,
        "freestyle": r.use_freestyle,
        "vl_freestyle": view_layer.use_freestyle,
        "compositing": r.use_compositing,
        "percentage": r.resolution_percentage,
        "filepath": r.filepath,
        "format": r.image_settings.file_format,
        "color_mode": r.image_settings.color_mode,
        "depth": r.image_settings.color_depth,
        "transparent": r.film_transparent,
        "filter": r.filter_size,
    }
    try:
        saved["samples"] = scene.eevee.taa_render_samples
    except AttributeError:
        saved["samples"] = None

    tmp = os.path.join(tempfile.gettempdir(), "sketcher_lowres.png")
    try:
        view_layer.material_override = material
        r.use_freestyle = False
        view_layer.use_freestyle = False
        r.use_compositing = False
        r.film_transparent = True
        r.filter_size = 0.0
        r.resolution_percentage = int(min(100, max(5, round(width * 100.0 / max(1, r.resolution_x)))))
        if saved["samples"] is not None:
            scene.eevee.taa_render_samples = 1
        r.filepath = tmp
        r.image_settings.file_format = "PNG"
        r.image_settings.color_mode = "RGBA"
        r.image_settings.color_depth = "8"
        bpy.ops.render.render(write_still=True)
    finally:
        view_layer.material_override = saved["override"]
        r.use_freestyle = saved["freestyle"]
        view_layer.use_freestyle = saved["vl_freestyle"]
        r.use_compositing = saved["compositing"]
        r.film_transparent = saved["transparent"]
        r.filter_size = saved["filter"]
        r.resolution_percentage = saved["percentage"]
        r.filepath = saved["filepath"]
        r.image_settings.file_format = saved["format"]
        try:
            r.image_settings.color_mode = saved["color_mode"]
            r.image_settings.color_depth = saved["depth"]
        except TypeError:
            pass
        if saved["samples"] is not None:
            scene.eevee.taa_render_samples = saved["samples"]

    img = bpy.data.images.load(tmp)
    try:
        w, h = img.size
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
    finally:
        bpy.data.images.remove(img)
        try:
            os.remove(tmp)
        except OSError:
            pass
    return px.reshape(h, w, 4)[::-1]


def cached(name, make):
    """Ritorna make() memorizzandolo sotto `name` se la cache e' attiva."""
    if not _cache["on"]:
        return make()
    data = _cache["data"]
    if name not in data:
        data[name] = make()
    return data[name]


def render_shadow_mask(scene, view_layer, gain, threshold, width=640):
    """Array bool (h, w): True dove la superficie e' in ombra."""
    def make():
        px = render_lowres(scene, view_layer, _mask_material(gain, threshold), width)
        return (px[:, :, 0] < 0.5) & (px[:, :, 3] > 0.5)
    return cached(("ombra", round(float(gain), 4), round(float(threshold), 4), width), make)


# ---------------------------------------------------------------------------
# Componenti connesse (area d'ombra separate)
# ---------------------------------------------------------------------------

def _label(coarse):
    """Etichetta le componenti connesse (4-connessione) di un array bool."""
    h, w = coarse.shape
    labels = np.zeros((h, w), dtype=np.int32)
    n = 0
    for y in range(h):
        for x in range(w):
            if coarse[y, x] and labels[y, x] == 0:
                n += 1
                stack = [(y, x)]
                labels[y, x] = n
                while stack:
                    cy, cx = stack.pop()
                    for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                        if 0 <= ny < h and 0 <= nx < w and coarse[ny, nx] and labels[ny, nx] == 0:
                            labels[ny, nx] = n
                            stack.append((ny, nx))
    return labels, n


# ---------------------------------------------------------------------------
# Pennellate
# ---------------------------------------------------------------------------

def _shift_reduce(m, k, fn):
    out = m.copy()
    for dy in range(-k, k + 1):
        for dx in range(-k, k + 1):
            out = fn(out, np.roll(np.roll(m, dy, axis=0), dx, axis=1))
    return out


def close_mask(mask, k):
    """Chiusura morfologica: tappa i buchi piu' piccoli di ~2k pixel."""
    if k <= 0:
        return mask
    dil = _shift_reduce(mask, k, np.logical_or)
    return _shift_reduce(dil, k, np.logical_and)


def build_strokes(mask, res_x, res_y, width_frac, base_angle, angle_var_deg,
                  overspill, alpha, seed=23, pitch=0.85, min_len_frac=1.2,
                  min_area_frac=0.0012):
    """Lista di pennellate (x0, y0, x1, y1, larghezza, alpha) in pixel finali."""
    rng = np.random.default_rng(seed)
    mask = close_mask(mask, 4)
    hm, wm = mask.shape
    scale = res_x / float(wm)          # pixel finali per pixel di maschera
    base_w = width_frac * res_x
    var = math.radians(angle_var_deg)

    cs = 4
    ch, cw = hm // cs, wm // cs
    if ch == 0 or cw == 0:
        return []
    coarse = mask[: ch * cs, : cw * cs].reshape(ch, cs, cw, cs).mean(axis=(1, 3)) > 0.35
    labels, n = _label(coarse)
    if n == 0:
        return []
    labels_up = np.repeat(np.repeat(labels, cs, axis=0), cs, axis=1)
    full_labels = np.zeros((hm, wm), dtype=np.int32)
    full_labels[: labels_up.shape[0], : labels_up.shape[1]] = labels_up
    full_labels[~mask] = 0

    min_area = min_area_frac * res_x * res_y
    strokes = []
    # Offset di direzione per componente: aree diverse, direzioni diverse.
    offsets = [0.0, 0.14, -0.14, 0.07, -0.07]

    for i in range(1, n + 1):
        comp = full_labels == i
        cells = int(comp.sum())
        area_px = cells * scale * scale
        if area_px < min_area:
            continue
        ys, xs = np.nonzero(comp)
        w = float(np.clip(0.25 * math.sqrt(area_px), 0.5 * base_w, base_w))
        th0 = base_angle + offsets[(i - 1) % len(offsets)] + rng.normal(0, 0.06)
        ux, uy = math.cos(th0), math.sin(th0)
        vx, vy = -uy, ux

        # estensione della componente nelle coordinate (u, v) in pixel finali
        px_ = xs * scale
        py_ = ys * scale
        us = px_ * ux + py_ * uy
        vs = px_ * vx + py_ * vy
        umin, umax = float(us.min()) - 1, float(us.max()) + 1
        vmin, vmax = float(vs.min()), float(vs.max())

        step = max(2.0, w * 0.08)
        n_u = int((umax - umin) / step) + 1
        u_samples = umin + step * np.arange(n_u)
        gap_tol = int(1.1 * w / step)
        min_len = min_len_frac * w

        v = vmin + 0.2 * w
        while v <= vmax + 0.1 * w:
            x = u_samples * ux + v * vx
            y = u_samples * uy + v * vy
            ix = np.clip((x / scale).astype(int), 0, wm - 1)
            iy = np.clip((y / scale).astype(int), 0, hm - 1)
            inside = (x >= 0) & (x < res_x) & (y >= 0) & (y < res_y) & comp[iy, ix]

            # Tratti continui (con tolleranza sui piccoli buchi)
            runs = []
            k = 0
            while k < n_u:
                if inside[k]:
                    start = k
                    last = k
                    j = k + 1
                    while j < n_u and (inside[j] or j - last <= gap_tol):
                        if inside[j]:
                            last = j
                        j += 1
                    runs.append((u_samples[start], u_samples[last]))
                    k = j
                else:
                    k += 1

            for (u0, u1) in runs:
                if (u1 - u0) < min_len:
                    continue
                # La pennellata arriva al bordo con il bordo del tratto e lo
                # supera di una quantita' casuale.
                e0 = rng.uniform(0.2, 1.0) * overspill * w
                e1 = rng.uniform(0.2, 1.0) * overspill * w
                a0 = u0 - e0
                a1 = u1 + e1
                if a1 - a0 < 1.0:
                    mid = 0.5 * (u0 + u1)
                    a0, a1 = mid - 0.5, mid + 0.5
                vv = v + rng.normal(0, 0.09 * w)
                delta = float(np.clip(rng.normal(0, var), -2 * var, 2 * var))
                cu, half = 0.5 * (a0 + a1), 0.5 * (a1 - a0)
                cx = cu * ux + vv * vx
                cy = cu * uy + vv * vy
                dx, dy = math.cos(th0 + delta), math.sin(th0 + delta)
                sw = w * rng.uniform(0.92, 1.08)
                strokes.append((cx - dx * half, cy - dy * half,
                                cx + dx * half, cy + dy * half,
                                sw, alpha * rng.uniform(0.93, 1.05)))
            v += w * pitch * rng.uniform(0.9, 1.1)
    return strokes


def make_fill(mask, res_x, res_y, width_frac, base_angle, angle_var_deg,
              overspill, alpha):
    """Pennellate sulle sole ombre profonde. Ritorna la mappa di copertura
    0..1 alla risoluzione finale."""
    strokes = build_strokes(mask, res_x, res_y, width_frac, base_angle,
                            angle_var_deg, overspill, alpha)
    return rasterize(strokes, res_x, res_y)


def rasterize(strokes, res_x, res_y):
    """Mappa 0..1 della copertura. Ogni pennellata e' un rettangolo con gli
    angoli appena arrotondati (punta piatta). Le pennellate si sovrappongono
    come inchiostro (1 - prodotto di 1 - alpha): solo dove si incrociano il
    grigio diventa piu' scuro."""
    dark = np.zeros((res_y, res_x), dtype=np.float32)
    for x0, y0, x1, y1, w, a in strokes:
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy)
        if L < 1e-6:
            continue
        ux, uy = dx / L, dy / L
        hw, hl = 0.5 * w, 0.5 * L
        r = min(0.45 * hw, hl)
        cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
        ext = hl + hw + 2
        xa = int(max(0, math.floor(cx - ext)))
        xb = int(min(res_x, math.ceil(cx + ext)))
        ya = int(max(0, math.floor(cy - ext)))
        yb = int(min(res_y, math.ceil(cy + ext)))
        if xb <= xa or yb <= ya:
            continue
        X, Y = np.meshgrid(np.arange(xa, xb, dtype=np.float32) + 0.5,
                           np.arange(ya, yb, dtype=np.float32) + 0.5)
        s = (X - cx) * ux + (Y - cy) * uy
        n = -(X - cx) * uy + (Y - cy) * ux
        qs = np.maximum(np.abs(s) - (hl - r), 0.0)
        qn = np.maximum(np.abs(n) - (hw - r), 0.0)
        dist = np.hypot(qs, qn) - r
        cov = np.clip(0.5 - dist, 0.0, 1.0)
        patch = dark[ya:yb, xa:xb]
        patch[...] = 1.0 - (1.0 - patch) * (1.0 - a * cov)
    return dark
