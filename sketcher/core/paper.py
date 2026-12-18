"""Carta e finitura: immagine con grana e vignettatura moltiplicata sul render.

Il compositor di Blender 5.x non ha nodi per generare rumore, quindi la carta
e' un'immagine generata con numpy alla risoluzione del render e moltiplicata
sul risultato. Compatibile con l'API pre-5.0 (scene.node_tree) e 5.x
(scene.compositing_node_group).
"""

import bpy
import numpy as np

IMAGE_NAME = "Sketcher_Paper"
GROUP_NAME = "Sketcher_Compositor"


def _render_size(scene):
    r = scene.render
    scale = r.resolution_percentage / 100.0
    return max(16, int(r.resolution_x * scale)), max(16, int(r.resolution_y * scale))


def _upsample(small, h, w):
    """Ingrandisce un array 2D con interpolazione bilineare."""
    sh, sw = small.shape
    ys = np.linspace(0, sh - 1, h)
    xs = np.linspace(0, sw - 1, w)
    y0 = np.floor(ys).astype(int)
    x0 = np.floor(xs).astype(int)
    y1 = np.minimum(y0 + 1, sh - 1)
    x1 = np.minimum(x0 + 1, sw - 1)
    fy = (ys - y0)[:, None]
    fx = (xs - x0)[None, :]
    top = small[np.ix_(y0, x0)] * (1 - fx) + small[np.ix_(y0, x1)] * fx
    bot = small[np.ix_(y1, x0)] * (1 - fx) + small[np.ix_(y1, x1)] * fx
    return top * (1 - fy) + bot * fy


def make_image(scene, paper_color, grain, vignette, lines=None, lines_color=(0.3, 0.3, 0.3),
               fill=None, fill_color=(0.45, 0.45, 0.47),
               hatch=None, hatch_color=(0.25, 0.25, 0.27)):
    """Crea (o ricrea) l'immagine di carta alla risoluzione del render."""
    w, h = _render_size(scene)
    rng = np.random.default_rng(11)

    fine = rng.normal(0.0, 1.0, (h, w)).astype(np.float32)
    # Fibre: rumore a media scala, leggermente allungato in orizzontale.
    mid = _upsample(rng.normal(0.0, 1.0, (max(2, h // 6), max(2, w // 10))), h, w)
    # Macchie lente di luminosita'.
    low = _upsample(rng.normal(0.0, 1.0, (max(2, h // 90), max(2, w // 90))), h, w)

    tex = 0.55 * fine + 0.35 * mid + 0.25 * low
    tex = tex / max(1e-6, float(np.abs(tex).max()))

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # Distanza dal centro normalizzata: 0 al centro, ~1 negli angoli.
    d = np.sqrt(((xx / w - 0.5) * 2.0) ** 2 + ((yy / h - 0.5) * 2.0) ** 2) / np.sqrt(2.0)
    edge = np.clip((d - 0.45) / 0.55, 0.0, 1.0) ** 1.5 * vignette  # 0..1 verso i bordi

    base = np.array(paper_color, dtype=np.float32)
    lum = 1.0 - grain * 0.5 * (tex + 0.5)            # grana: scurisce a puntini
    rgb = base[None, None, :] * lum[:, :, None]
    # Verso i bordi la carta schiarisce fino al bianco.
    rgb = rgb + (1.0 - rgb) * edge[:, :, None]
    rgb = np.clip(rgb, 0.0, 1.0)

    if fill is not None:
        # Campitura a pennarello: moltiplica la carta verso il colore del
        # pennarello dove c'e' inchiostro (la copertura e' gia' sommata).
        c = np.array(fill_color, dtype=np.float32)[None, None, :]
        rgb = rgb * (1.0 - fill[:, :, None] * (1.0 - c))

    if lines is not None:
        # Linee di costruzione: moltiplicano la carta verso il colore matita,
        # spezzate dalla grana per sembrare grafite.
        gr = np.clip(0.75 + 0.5 * (fine * 0.5 + 0.5), 0.45, 1.0)
        dark = np.clip(lines * gr, 0.0, 1.0)[:, :, None]
        c = np.array(lines_color, dtype=np.float32)[None, None, :]
        rgb = rgb * (1.0 - dark * (1.0 - c))

    if hatch is not None:
        # Tratteggio a matita, spezzato dalla grana come la grafite.
        gr = np.clip(0.7 + 0.6 * (fine * 0.5 + 0.5), 0.4, 1.0)
        dark = np.clip(hatch * gr, 0.0, 1.0)[:, :, None]
        c = np.array(hatch_color, dtype=np.float32)[None, None, :]
        rgb = rgb * (1.0 - dark * (1.0 - c))

    px = np.ones((h, w, 4), dtype=np.float32)
    px[:, :, :3] = rgb
    # Blender vuole le righe dal basso verso l'alto.
    px = px[::-1].reshape(-1)

    img = bpy.data.images.get(IMAGE_NAME)
    if img is not None and (img.size[0], img.size[1]) != (w, h):
        bpy.data.images.remove(img)
        img = None
    if img is None:
        img = bpy.data.images.new(IMAGE_NAME, w, h, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(px)
    img.update()
    img.pack()
    return img


# ---------------------------------------------------------------------------
# Compositor
# ---------------------------------------------------------------------------

def _has_group_api(scene):
    return hasattr(scene, "compositing_node_group")


def _set_menu(inputs, name, candidates):
    """Imposta un socket di tipo menu provando piu' nomi (cambiano tra versioni)."""
    sock = inputs.get(name)
    if sock is None:
        return
    for c in candidates:
        try:
            sock.default_value = c
            return
        except (TypeError, ValueError):
            continue


def build_compositor(scene, image):
    """Render Layers x immagine carta. Ritorna True se riuscito."""
    if _has_group_api(scene):
        old = bpy.data.node_groups.get(GROUP_NAME)
        if old is not None:
            bpy.data.node_groups.remove(old)
        ng = bpy.data.node_groups.new(GROUP_NAME, "CompositorNodeTree")
        ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        nodes, links = ng.nodes, ng.links
        rl = nodes.new("CompositorNodeRLayers")
        rl.location = (-400, 0)
        img = nodes.new("CompositorNodeImage")
        img.image = image
        img.location = (-400, -300)
        scale = nodes.new("CompositorNodeScale")
        scale.location = (-250, -300)
        _set_menu(scale.inputs, "Type", ("Render Size", "Scene Size"))
        _set_menu(scale.inputs, "Frame Type", ("Stretch", "Fit"))
        links.new(img.outputs["Image"], scale.inputs["Image"])
        mix = nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs[0].default_value = 1.0
        mix.location = (-100, 0)
        out = nodes.new("NodeGroupOutput")
        out.location = (200, 0)
        links.new(rl.outputs["Image"], mix.inputs[6])
        links.new(scale.outputs["Image"], mix.inputs[7])
        links.new(mix.outputs[2], out.inputs[0])
        scene.compositing_node_group = ng
        scene.render.use_compositing = True
        return True

    # Blender < 5.0
    scene.use_nodes = True
    nt = scene.node_tree
    nt.nodes.clear()
    rl = nt.nodes.new("CompositorNodeRLayers")
    img = nt.nodes.new("CompositorNodeImage")
    img.image = image
    mix = nt.nodes.new("CompositorNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    comp = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(rl.outputs["Image"], mix.inputs[1])
    nt.links.new(img.outputs["Image"], mix.inputs[2])
    nt.links.new(mix.outputs["Image"], comp.inputs["Image"])
    scene.render.use_compositing = True
    return True


def compositor_state(scene):
    """Stato del compositor da salvare nel backup."""
    if _has_group_api(scene):
        g = scene.compositing_node_group
        return {"api": "group", "group": g.name if g else None,
                "use_compositing": scene.render.use_compositing}
    return {"api": "tree", "use_nodes": scene.use_nodes,
            "use_compositing": scene.render.use_compositing}


def restore_compositor(scene, state):
    if state is None:
        return
    if state["api"] == "group" and _has_group_api(scene):
        name = state.get("group")
        scene.compositing_node_group = bpy.data.node_groups.get(name) if name else None
    elif state["api"] == "tree" and not _has_group_api(scene):
        scene.use_nodes = state.get("use_nodes", False)
        if scene.node_tree and not state.get("use_nodes", False):
            scene.node_tree.nodes.clear()
    scene.render.use_compositing = state.get("use_compositing", True)

    g = bpy.data.node_groups.get(GROUP_NAME)
    if g is not None:
        bpy.data.node_groups.remove(g)
    img = bpy.data.images.get(IMAGE_NAME)
    if img is not None:
        bpy.data.images.remove(img)
