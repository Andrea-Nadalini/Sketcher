"""Linee di costruzione: prolungamenti degli spigoli lunghi e visibili.

Freestyle non puo' diradarle quando si addensano (sugli arredi nascono
raggiere), quindi le calcoliamo qui:

1. si prendono gli spigoli vivi delle mesh (bordi e angoli piu' netti
   dell'angolo spigoli);
2. si proiettano nell'immagine e si tengono solo i tratti lunghi e visibili
   dalla camera (raycast);
3. i tratti allineati si fondono in linee lunghe;
4. si prolungano le estremita', ma al massimo una o due per zona, scegliendo
   le linee piu' lunghe: dove si addensano ne restano poche.

Il risultato e' una maschera 0..1 che paper.make_image disegna sulla carta.
Dipende dalla camera al momento dell'applicazione.
"""

import math

import numpy as np
from mathutils import Vector

from . import meshutil


# ---------------------------------------------------------------------------
# Spigoli vivi di una mesh
# ---------------------------------------------------------------------------

def _feature_edges(me, crease_angle, soft=False):
    """Indici degli spigoli di bordo o con angolo tra le normali > soglia."""
    n_poly = len(me.polygons)
    if len(me.edges) == 0 or n_poly == 0:
        return None

    # Spigoli con i vertici coincidenti uniti (vedi meshutil).
    co, ev, loop_edge, n_edges = meshutil.welded_edges(me)
    if n_edges == 0:
        return None
    loop_start = np.empty(n_poly, dtype=np.int64)
    loop_total = np.empty(n_poly, dtype=np.int64)
    me.polygons.foreach_get("loop_start", loop_start)
    me.polygons.foreach_get("loop_total", loop_total)
    normals = np.empty(n_poly * 3, dtype=np.float64)
    me.polygons.foreach_get("normal", normals)
    normals = normals.reshape(-1, 3)

    loop_poly = np.repeat(np.arange(n_poly), loop_total)
    ok = loop_edge >= 0
    loop_edge, loop_poly = loop_edge[ok], loop_poly[ok]
    counts = np.bincount(loop_edge, minlength=n_edges)

    feature = counts == 1  # bordi aperti

    two = np.flatnonzero(counts == 2)
    if two.size:
        order = np.argsort(loop_edge, kind="stable")
        sorted_edges = loop_edge[order]
        first = np.searchsorted(sorted_edges, two, side="left")
        pa = loop_poly[order[first]]
        pb = loop_poly[order[first + 1]]
        dots = np.einsum("ij,ij->i", normals[pa], normals[pb])
        # Freestyle: angolo tra le facce < crease_angle  <=>  angolo tra le
        # normali > pi - crease_angle.
        thr = math.cos(max(0.05, math.pi - crease_angle))
        if not soft:                      # modelli morbidi: solo i bordi aperti
            feature[two[dots < thr]] = True
    idx = np.flatnonzero(feature)
    return co, ev[idx]


def _collect(depsgraph, scene, collection):
    """Estremita' 3D (mondo) degli spigoli vivi di tutte le mesh visibili."""
    a_list, b_list = [], []
    allowed = None
    if collection is not None:
        allowed = {o.name for o in collection.all_objects}
    crease = scene.view_layers[0].freestyle_settings.crease_angle

    for inst in depsgraph.object_instances:
        obj = inst.object
        if obj.type != "MESH" or obj.hide_render:
            continue
        if allowed is not None and obj.original.name not in allowed:
            continue
        try:
            me = obj.to_mesh()
        except RuntimeError:
            continue
        if me is None:
            continue
        try:
            feat = _feature_edges(
                me, crease, bool(scene.sketcher.soft_outline_only) and meshutil.is_soft(me))
            if feat is None or len(feat[1]) == 0:
                continue
            verts, ev = feat
            m = np.array(inst.matrix_world, dtype=np.float64)
            pa = verts[ev[:, 0]] @ m[:3, :3].T + m[:3, 3]
            pb = verts[ev[:, 1]] @ m[:3, :3].T + m[:3, 3]
            a_list.append(pa)
            b_list.append(pb)
        finally:
            obj.to_mesh_clear()

    if not a_list:
        return np.zeros((0, 3)), np.zeros((0, 3))
    return np.vstack(a_list), np.vstack(b_list)


# ---------------------------------------------------------------------------
# Proiezione e visibilita'
# ---------------------------------------------------------------------------

def _project(cam, depsgraph, res_x, res_y, pts):
    """Punti mondo -> pixel (y verso il basso) e w di clip."""
    view = np.array(cam.matrix_world.inverted(), dtype=np.float64)
    proj = np.array(cam.calc_matrix_camera(depsgraph, x=res_x, y=res_y), dtype=np.float64)
    hom = np.hstack([pts, np.ones((len(pts), 1))])
    clip = hom @ (proj @ view).T
    w = clip[:, 3]
    safe = np.where(np.abs(w) < 1e-9, 1e-9, w)
    ndc = clip[:, :2] / safe[:, None]
    px = np.stack([(ndc[:, 0] * 0.5 + 0.5) * res_x, (1.0 - (ndc[:, 1] * 0.5 + 0.5)) * res_y], axis=1)
    return px, w


def _visible(scene, depsgraph, cam, mids):
    """Raycast dalla camera verso il punto medio: True se non c'e' ostacolo."""
    cam_pos = cam.matrix_world.translation
    view_dir = (cam.matrix_world.to_3x3() @ Vector((0, 0, -1))).normalized()
    ortho = cam.data.type == "ORTHO"
    out = np.zeros(len(mids), dtype=bool)
    for i, m in enumerate(mids):
        target = Vector(m)
        if ortho:
            origin = target - view_dir * 1000.0
            direction = view_dir
            dist = 1000.0
        else:
            origin = cam_pos
            d = target - cam_pos
            dist = d.length
            if dist < 1e-6:
                continue
            direction = d / dist
        hit, loc, _n, _i, _o, _m = scene.ray_cast(depsgraph, origin, direction, distance=dist * 1.01)
        if not hit:
            out[i] = True
            continue
        hit_dist = (loc - origin).length
        out[i] = hit_dist >= dist * (1.0 - 0.004) - 1e-3
    return out


# ---------------------------------------------------------------------------
# Fusione di tratti allineati
# ---------------------------------------------------------------------------

def _merge_collinear(p0, p1, ang_tol, off_tol, gap_tol):
    """Fonde segmenti 2D quasi allineati e contigui. Ritorna array (n, 4)."""
    d = p1 - p0
    length = np.hypot(d[:, 0], d[:, 1])
    ok = length > 1e-6
    p0, p1, d, length = p0[ok], p1[ok], d[ok], length[ok]
    theta = np.mod(np.arctan2(d[:, 1], d[:, 0]), math.pi)
    nrm = np.stack([-np.sin(theta), np.cos(theta)], axis=1)
    rho = np.einsum("ij,ij->i", p0, nrm)

    tq = np.round(theta / ang_tol).astype(np.int64)
    rq = np.round(rho / off_tol).astype(np.int64)
    keys = tq * 1_000_003 + rq
    order = np.argsort(keys, kind="stable")

    merged = []
    i = 0
    n = len(order)
    while i < n:
        j = i
        while j < n and keys[order[j]] == keys[order[i]]:
            j += 1
        grp = order[i:j]
        u = np.array([math.cos(theta[grp].mean()), math.sin(theta[grp].mean())])
        t0 = p0[grp] @ u
        t1 = p1[grp] @ u
        lo = np.minimum(t0, t1)
        hi = np.maximum(t0, t1)
        o = np.argsort(lo)
        lo, hi = lo[o], hi[o]
        base = p0[grp].mean(axis=0)
        base = base - (base @ u) * u  # componente perpendicolare media
        cur_lo, cur_hi = lo[0], hi[0]
        for a, b in zip(lo[1:], hi[1:]):
            if a <= cur_hi + gap_tol:
                cur_hi = max(cur_hi, b)
            else:
                merged.append((*(base + u * cur_lo), *(base + u * cur_hi)))
                cur_lo, cur_hi = a, b
        merged.append((*(base + u * cur_lo), *(base + u * cur_hi)))
        i = j
    return np.array(merged, dtype=np.float64).reshape(-1, 4)


# ---------------------------------------------------------------------------
# Selezione dei prolungamenti
# ---------------------------------------------------------------------------

def build_extensions(scene, depsgraph, s, res_x, res_y):
    """Lista di (x0, y0, x1, y1) in pixel: prolungamenti da disegnare."""
    cam = scene.camera
    if cam is None:
        return []

    k = res_x / 1920.0
    a3, b3 = _collect(depsgraph, scene, s.construction_collection)
    if len(a3) == 0:
        return []

    pa, wa = _project(cam, depsgraph, res_x, res_y, a3)
    pb, wb = _project(cam, depsgraph, res_x, res_y, b3)
    front = (wa > 1e-4) & (wb > 1e-4)
    pa, pb, a3, b3 = pa[front], pb[front], a3[front], b3[front]

    d = pb - pa
    length = np.hypot(d[:, 0], d[:, 1])
    min_piece = 6.0 * k
    keep = length >= min_piece
    # fuori inquadratura (con margine)
    mx, my = res_x * 0.15, res_y * 0.15
    inside = (
        (np.maximum(pa[:, 0], pb[:, 0]) > -mx) & (np.minimum(pa[:, 0], pb[:, 0]) < res_x + mx)
        & (np.maximum(pa[:, 1], pb[:, 1]) > -my) & (np.minimum(pa[:, 1], pb[:, 1]) < res_y + my)
    )
    keep &= inside
    pa, pb, a3, b3, length = pa[keep], pb[keep], a3[keep], b3[keep], length[keep]
    if len(pa) == 0:
        return []

    # Per contenere il costo del raycast si testano i tratti piu' lunghi.
    cap = 6000
    if len(pa) > cap:
        top = np.argsort(-length)[:cap]
        pa, pb, a3, b3, length = pa[top], pb[top], a3[top], b3[top], length[top]

    vis = _visible(scene, depsgraph, cam, (a3 + b3) * 0.5)
    pa, pb = pa[vis], pb[vis]
    if len(pa) == 0:
        return []

    lines = _merge_collinear(
        pa, pb,
        ang_tol=math.radians(0.6), off_tol=1.6 * k, gap_tol=3.0 * k,
    )
    if len(lines) == 0:
        return []
    L = np.hypot(lines[:, 2] - lines[:, 0], lines[:, 3] - lines[:, 1])
    lines, L = lines[L >= s.construction_min_length * k], L[L >= s.construction_min_length * k]
    if len(lines) == 0:
        return []

    # Selezione: per ogni zona (cella) al massimo `cap_cell` estremita',
    # scegliendo le linee piu' lunghe. Piu' bassa la densita', piu' grandi le celle.
    density = min(1.0, max(0.05, s.construction_density))
    cell = res_x * (0.17 - 0.13 * density)
    cap_cell = 1 if density < 0.75 else 2
    rng = np.random.default_rng(5)
    order = np.argsort(-L)
    taken = {}
    ext = []
    base_len = s.construction_length * k
    for i in order:
        x0, y0, x1, y1 = lines[i]
        ux, uy = (x1 - x0) / L[i], (y1 - y0) / L[i]
        for (tx, ty, dx, dy) in ((x1, y1, ux, uy), (x0, y0, -ux, -uy)):
            c = (int(tx // cell), int(ty // cell))
            if taken.get(c, 0) >= cap_cell:
                continue
            taken[c] = taken.get(c, 0) + 1
            # lunghezza leggermente variabile, mai oltre la lunghezza della linea
            ln = min(base_len * rng.uniform(0.7, 1.3), L[i] * 0.8)
            ext.append((tx, ty, tx + dx * ln, ty + dy * ln))
    return ext


# ---------------------------------------------------------------------------
# Rasterizzazione
# ---------------------------------------------------------------------------

def rasterize(extensions, res_x, res_y, width, alpha_start, alpha_end):
    """Mappa di opacita' 0..1 (riga 0 in alto) dei prolungamenti."""
    dark = np.zeros((res_y, res_x), dtype=np.float32)
    hw = max(0.3, width * 0.5)
    for x0, y0, x1, y1 in extensions:
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy
        if L2 < 1e-6:
            continue
        pad = hw + 2
        xa = int(max(0, math.floor(min(x0, x1) - pad)))
        xb = int(min(res_x, math.ceil(max(x0, x1) + pad)))
        ya = int(max(0, math.floor(min(y0, y1) - pad)))
        yb = int(min(res_y, math.ceil(max(y0, y1) + pad)))
        if xb <= xa or yb <= ya:
            continue
        X, Y = np.meshgrid(np.arange(xa, xb, dtype=np.float32) + 0.5,
                           np.arange(ya, yb, dtype=np.float32) + 0.5)
        t = np.clip(((X - x0) * dx + (Y - y0) * dy) / L2, 0.0, 1.0)
        dist = np.hypot(X - (x0 + t * dx), Y - (y0 + t * dy))
        cov = np.clip(hw + 0.5 - dist, 0.0, 1.0)
        a = alpha_start + (alpha_end - alpha_start) * t
        patch = dark[ya:yb, xa:xb]
        np.maximum(patch, cov * a, out=patch)
    return dark
