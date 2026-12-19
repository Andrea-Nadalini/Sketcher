"""Tratteggio a matita per superficie (stile Drawing).

Ogni faccia (oggetto + orientamento) e' un campo separato. Solo una parte dei
campi in ombra riceve il tratteggio, e ognuno ha il suo angolo, la sua
spaziatura e la sua curvatura: si legge come una serie di campiture fatte in
momenti diversi e non come una retinatura unica.

Due render rapidi a bassa risoluzione danno le facce (colore = oggetto +
normale) e le ombre; il tratteggio e' poi generato in Python e scritto sulla
carta, come le linee di costruzione.
"""

import math

import bpy
import numpy as np

from . import marker

ID_MAT = "Sketcher_Drawing_FaceIDs"
ID_NODE = "Sketcher_FaceIDs_v1"     # contrassegna il grafo gia' costruito


def _id_material():
    mat = bpy.data.materials.get(ID_MAT)
    if mat is None:
        mat = bpy.data.materials.new(ID_MAT)
    mat.use_nodes = True
    nt = mat.node_tree
    if ID_NODE in nt.nodes:        # il grafo non cambia: si costruisce una volta
        return mat
    nt.nodes.clear()
    N, L = nt.nodes, nt.links
    out = N.new("ShaderNodeOutputMaterial")
    out.name = ID_NODE
    emit = N.new("ShaderNodeEmission")
    L.new(emit.outputs["Emission"], out.inputs["Surface"])

    oi = N.new("ShaderNodeObjectInfo")
    geo = N.new("ShaderNodeNewGeometry")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(geo.outputs["Normal"], sep.inputs["Vector"])

    az = N.new("ShaderNodeMath")
    az.operation = "ARCTAN2"
    L.new(sep.outputs["Y"], az.inputs[0])
    L.new(sep.outputs["X"], az.inputs[1])
    azn = N.new("ShaderNodeMath")
    azn.operation = "MULTIPLY_ADD"
    L.new(az.outputs["Value"], azn.inputs[0])
    azn.inputs[1].default_value = 0.5 / math.pi
    azn.inputs[2].default_value = 0.5
    zn = N.new("ShaderNodeMath")
    zn.operation = "MULTIPLY_ADD"
    L.new(sep.outputs["Z"], zn.inputs[0])
    zn.inputs[1].default_value = 0.5
    zn.inputs[2].default_value = 0.5

    comb = N.new("ShaderNodeCombineXYZ")
    L.new(oi.outputs["Random"], comb.inputs["X"])
    L.new(azn.outputs["Value"], comb.inputs["Y"])
    L.new(zn.outputs["Value"], comb.inputs["Z"])
    L.new(comb.outputs["Vector"], emit.inputs["Color"])
    return mat


def _regions(ids, min_px):
    """Campi connessi di facce uguali. Ritorna (lista di bool (h,w), alpha)."""
    alpha = ids[:, :, 3] > 0.5
    c8 = np.clip(np.rint(ids[:, :, :3] * 255.0), 0, 255).astype(np.int32)
    key = (c8[:, :, 0] >> 4) * 4096 + (c8[:, :, 1] >> 3) * 64 + (c8[:, :, 2] >> 3)
    key[~alpha] = -1
    hm, wm = key.shape
    out = []
    vals, counts = np.unique(key[alpha], return_counts=True)
    cs = 2
    for k, n in zip(vals, counts):
        if n < min_px:
            continue
        m = key == k
        ys, xs = np.nonzero(m)
        y0, y1 = ys.min(), ys.max() + 1
        x0, x1 = xs.min(), xs.max() + 1
        sub = m[y0:y1, x0:x1]
        ch, cw = sub.shape[0] // cs, sub.shape[1] // cs
        if ch == 0 or cw == 0:
            continue
        coarse = sub[: ch * cs, : cw * cs].reshape(ch, cs, cw, cs).mean(axis=(1, 3)) > 0.5
        labels, nl = marker._label(coarse)
        for i in range(1, nl + 1):
            lab = np.repeat(np.repeat(labels == i, cs, axis=0), cs, axis=1)
            full = np.zeros((hm, wm), dtype=bool)
            region = np.zeros(sub.shape, dtype=bool)
            region[: lab.shape[0], : lab.shape[1]] = lab
            full[y0:y1, x0:x1] = region & sub
            if full.sum() >= min_px:
                out.append((int(k), full))
    return out, alpha


def _hatch_patch(mask, res_x, res_y, rng, spacing, angle, curve, wobble,
                 weight, pts):
    """Aggiunge a `pts` i punti (x, y, peso) delle linee di un campo."""
    hm, wm = mask.shape
    scale = res_x / float(wm)
    ys, xs = np.nonzero(mask)
    ux, uy = math.cos(angle), math.sin(angle)
    vx, vy = -uy, ux
    px_, py_ = (xs + 0.5) * scale, (ys + 0.5) * scale
    us = px_ * ux + py_ * uy
    vs = px_ * vx + py_ * vy
    umin, umax = float(us.min()) - 2, float(us.max()) + 2
    vmin, vmax = float(vs.min()), float(vs.max())

    step = 1.0
    n_u = int((umax - umin) / step) + 1
    u_s = umin + step * np.arange(n_u, dtype=np.float32)
    gap_tol = int(1.4 * spacing / step)
    min_len = 1.2 * spacing
    sag_base = rng.normal(0.0, 0.018) * curve      # curvatura propria del campo

    v = vmin + rng.uniform(0.1, 0.9) * spacing
    while v <= vmax:
        x = u_s * ux + v * vx
        y = u_s * uy + v * vy
        ix = np.clip((x / scale).astype(int), 0, wm - 1)
        iy = np.clip((y / scale).astype(int), 0, hm - 1)
        inside = (x >= 0) & (x < res_x) & (y >= 0) & (y < res_y) & mask[iy, ix]
        k = 0
        while k < n_u:
            if not inside[k]:
                k += 1
                continue
            start = last = k
            j = k + 1
            while j < n_u and (inside[j] or j - last <= gap_tol):
                if inside[j]:
                    last = j
                j += 1
            k = j
            length = (last - start) * step
            if length < min_len:
                continue
            # estremi: leggermente irregolari
            s0 = start + int(rng.uniform(0.0, 0.5) * spacing / step)
            s1 = last - int(rng.uniform(0.0, 0.5) * spacing / step)
            if s1 - s0 < 3:
                continue
            seg = np.arange(s0, s1 + 1)
            t = (seg - s0) / float(max(1, s1 - s0))
            L_run = (s1 - s0) * step
            sag = (sag_base + rng.normal(0.0, 0.006) * curve) * L_run
            off = sag * np.sin(math.pi * t)
            if wobble > 0:
                off = off + wobble * 0.012 * L_run * np.sin(
                    2 * math.pi * (t * rng.uniform(0.6, 1.6)) + rng.uniform(0, 6.28))
                off = off + rng.normal(0.0, 0.12 * wobble, size=t.shape).cumsum() * 0.05
            xx = x[seg] + vx * off
            yy = y[seg] + vy * off
            w = weight * rng.uniform(0.55, 1.0) * np.sin(math.pi * np.clip(t, 0.02, 0.98)) ** 0.35
            pts.append((xx, yy, w))
        v += spacing * (1.0 + wobble * rng.uniform(-0.18, 0.18))


def _splat(pts, res_x, res_y):
    """Disegna i punti con splat bilineare e una leggera sfocatura."""
    if not pts:
        return np.zeros((res_y, res_x), dtype=np.float32)
    x = np.concatenate([p[0] for p in pts]).astype(np.float32) - 0.5
    y = np.concatenate([p[1] for p in pts]).astype(np.float32) - 0.5
    w = np.concatenate([p[2] for p in pts]).astype(np.float32)
    x0 = np.floor(x).astype(np.int64)
    y0 = np.floor(y).astype(np.int64)
    fx, fy = x - x0, y - y0
    acc = np.zeros(res_x * res_y, dtype=np.float32)
    for dx, dy, ww in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)),
                       (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        xi, yi = x0 + dx, y0 + dy
        ok = (xi >= 0) & (xi < res_x) & (yi >= 0) & (yi < res_y)
        acc += np.bincount(yi[ok] * res_x + xi[ok], weights=(w * ww)[ok],
                           minlength=res_x * res_y).astype(np.float32)
    acc = acc.reshape(res_y, res_x)
    p = np.pad(acc, 1, mode="edge")
    blur = (p[1:-1, 1:-1] * 4 + p[:-2, 1:-1] * 2 + p[2:, 1:-1] * 2
            + p[1:-1, :-2] * 2 + p[1:-1, 2:] * 2 + p[:-2, :-2] + p[:-2, 2:]
            + p[2:, :-2] + p[2:, 2:]) / 16.0
    return np.clip(blur * 4.0, 0.0, 1.0)


def make_hatch(scene, view_layer, s, res_x, res_y):
    """Mappa 0..1 del tratteggio alla risoluzione finale."""
    rng = np.random.default_rng(int(s.hatch_seed))

    ids = marker.cached(("facce", 640),
                        lambda: marker.render_lowres(scene, view_layer, _id_material()))
    hm, wm = ids.shape[:2]
    shadow = marker.render_shadow_mask(scene, view_layer, s.hatch_gain, s.hatch_threshold)
    deep = marker.render_shadow_mask(scene, view_layer, s.hatch_gain, s.hatch_threshold * 0.7) \
        if s.hatch_cross else None

    total = hm * wm
    regions, _alpha = _regions(ids, int(0.0015 * total))

    # Raggruppa per faccia (oggetto + orientamento): la scelta e i parametri
    # dipendono dall'identita' della faccia e non dalla sua posizione nella
    # lista, cosi' restano stabili da un fotogramma all'altro.
    seed = int(s.hatch_seed)
    groups = {}
    for key, reg in regions:
        patch = marker.close_mask(reg & shadow, 2) & reg
        area = int(patch.sum())
        if area >= 0.0015 * total:
            groups.setdefault(key, []).append((patch, area))
    if not groups:
        return np.zeros((res_y, res_x), dtype=np.float32)

    shaded_total = sum(a for g in groups.values() for _, a in g)
    budget = float(s.hatch_coverage) * shaded_total
    order = sorted(groups, key=lambda k: np.random.default_rng([seed, k, 1]).random())
    chosen, used = [], 0
    for k in order:
        g_area = sum(a for _, a in groups[k])
        if used + g_area <= budget:
            for i, (patch, _a) in enumerate(groups[k]):
                chosen.append((k, i, patch))
            used += g_area

    base_spacing = res_x / max(10.0, float(s.hatch_density))
    var = math.radians(s.hatch_angle_var)
    pts = []
    for key, idx, patch in chosen:
        rng = np.random.default_rng([seed, key, 2, idx])
        spacing = base_spacing * rng.uniform(0.75, 1.35)
        ang = s.hatch_angle + float(np.clip(rng.normal(0.0, var), -2 * var, 2 * var))
        _hatch_patch(patch, res_x, res_y, rng, spacing, ang,
                     s.hatch_curve, s.hatch_wobble, s.hatch_strength, pts)
        if deep is not None:
            inner = patch & deep
            if inner.sum() > 0.002 * total:
                _hatch_patch(marker.close_mask(inner, 1) & patch, res_x, res_y, rng,
                             spacing * 1.35, ang + math.radians(rng.uniform(62, 80)),
                             s.hatch_curve, s.hatch_wobble, s.hatch_strength * 0.8, pts)
    return _splat(pts, res_x, res_y)
