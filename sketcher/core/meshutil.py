"""Topologia degli spigoli con i vertici coincidenti uniti.

Molti modelli (importati da cataloghi, da CAD, con normali o UV spezzate) hanno
i vertici duplicati: ogni triangolo, o ogni piccola isola, ha i propri vertici.
Per Blender ogni spigolo e' allora un bordo aperto, e disegnarli tutti riempie
di linee l'interno delle superfici. Qui gli spigoli sono ricostruiti unendo
i vertici nella stessa posizione, senza toccare la mesh.
"""

import bpy
import numpy as np

SOFT_COLLECTION = "Sketcher_Soft"
SOFT_MIN_POLYS = 2000       # sotto questa soglia la mesh e' "a mano": niente deroghe
SOFT_SMOOTH_RATIO = 0.8     # quota minima di facce in ombreggiatura liscia


def welded_edges(me):
    """Ritorna (co, ev, loop_edge, ne):

    - co: coordinate dei vertici (nv, 3);
    - ev: per ogni spigolo unito, i due vertici (di un rappresentante), (ne, 2);
    - loop_edge: per ogni loop, l'indice dello spigolo unito;
    - ne: numero di spigoli uniti.
    Gli spigoli degeneri (i due estremi coincidono) sono esclusi: i loop che li
    usano ricevono -1.
    """
    nv = len(me.vertices)
    ne0 = len(me.edges)
    co = np.empty(nv * 3, dtype=np.float64)
    me.vertices.foreach_get("co", co)
    co = co.reshape(nv, 3)
    ev0 = np.empty(ne0 * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", ev0)
    ev0 = ev0.reshape(ne0, 2)
    loop_edge = np.empty(len(me.loops), dtype=np.int64)
    me.loops.foreach_get("edge_index", loop_edge)

    # Vertici nella stessa posizione (entro una tolleranza relativa alla mesh).
    diag = float(np.linalg.norm(co.max(axis=0) - co.min(axis=0))) if nv else 0.0
    tol = max(1e-7, diag * 1e-6)
    q = np.round(co / tol).astype(np.int64)
    _, vmap = np.unique(q, axis=0, return_inverse=True)
    vmap = vmap.reshape(-1)
    nvw = int(vmap.max()) + 1 if nv else 0

    a = vmap[ev0[:, 0]]
    b = vmap[ev0[:, 1]]
    lo = np.minimum(a, b)
    hi = np.maximum(a, b)
    degenerate = lo == hi
    key = lo * max(nvw, 1) + hi
    key[degenerate] = -1
    uniq, first, inv = np.unique(key, return_index=True, return_inverse=True)
    inv = inv.reshape(-1)

    valid = uniq >= 0
    new_id = np.cumsum(valid) - 1            # indice tra gli spigoli validi
    edge_map = np.where(valid[inv], new_id[inv], -1)
    ev = ev0[first[valid]]
    return co, ev, edge_map[loop_edge], int(valid.sum())


def is_soft(me):
    """Vero per i modelli organici o scansionati: molte facce, quasi tutte con
    ombreggiatura liscia (divani, cuscini, vegetazione dettagliata).

    Su questi la mesh e' una superficie continua che si piega dolcemente: gli
    spigoli "vivi" che Freestyle trova nelle pieghe non sono bordi voluti, ma
    spezzano le superfici con tratti corti. Restano i contorni.
    """
    npoly = len(me.polygons)
    if npoly < SOFT_MIN_POLYS:
        return False
    attr = me.attributes.get("sharp_face")
    if attr is None:
        return True                          # nessuna faccia piatta: tutte lisce
    flat = np.empty(npoly, dtype=bool)
    attr.data.foreach_get("value", flat)
    return (1.0 - flat.mean()) >= SOFT_SMOOTH_RATIO


def rebuild_soft_collection(scene, enabled):
    """Raccoglie i modelli morbidi in una collezione non collegata alla scena,
    per poterli escludere dagli spigoli vivi di Freestyle. Ritorna la
    collezione, o None se non ce ne sono (o la funzione e' spenta)."""
    remove_soft_collection()
    if not enabled:
        return None
    objs = [o for o in scene.objects
            if o.type == "MESH" and not o.hide_render and o.data is not None
            and is_soft(o.data)]
    if not objs:
        return None
    coll = bpy.data.collections.new(SOFT_COLLECTION)
    coll.use_fake_user = True      # i lineset la usano senza contarla tra gli utenti
    for o in objs:
        coll.objects.link(o)
    return coll


def detach_collection(lineset):
    """Stacca la collezione dal lineset prima di rimuoverlo (evita errori sul
    conteggio degli utenti)."""
    if lineset.collection is not None:
        lineset.select_by_collection = False
        lineset.collection = None


def remove_soft_collection():
    old = bpy.data.collections.get(SOFT_COLLECTION)
    if old is not None:
        old.use_fake_user = False
        bpy.data.collections.remove(old)
