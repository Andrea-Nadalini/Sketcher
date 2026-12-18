"""Scena di esempio e render di prova per il README di Sketcher.

Si lancia dentro Blender (finestra Scripting, oppure da riga di comando):

    blender --python examples/example_scene.py -- render
    blender --python examples/example_scene.py -- drawing
    blender --python examples/example_scene.py -- sketch

oppure, da una sessione Blender gia' aperta:

    exec(open(r"<percorso>/examples/example_scene.py").read())
    build_scene()
    render_style("DRAWING", r"<percorso>/docs/images/example_drawing.png")

Lo script costruisce una scena temporanea ("Sketcher_Example"), applica lo
stile, renderizza e rimuove la scena. La scena e' sempre la stessa, cosi' i
tre stili sono confrontabili.
"""

import math
import os
import sys

import bpy
from mathutils import Vector

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) \
    if "__file__" in globals() else None
SCENE_NAME = "Sketcher_Example"

STYLES = {
    # nome -> (stile, variante Render, file di uscita)
    "render": ("RENDER", "CLAY", "example_render.png"),
    "drawing": ("DRAWING", None, "example_drawing.png"),
    "sketch": ("SKETCH", None, "example_sketch.png"),
}


# ---------------------------------------------------------------------------
# Costruzione della scena
# ---------------------------------------------------------------------------

def _mat(name, color):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1.0)
    return m


def _box(name, loc, size, mat, collection):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    bpy.ops.object.transform_apply(scale=True)
    o.data.materials.append(mat)
    for c in o.users_collection:
        c.objects.unlink(o)
    collection.objects.link(o)
    return o


def _tree(x, y, h, mat_trunk, mat_leaf, collection, seed=0):
    bpy.ops.mesh.primitive_cylinder_add(radius=0.09, depth=h * 0.6,
                                        vertices=8, location=(x, y, h * 0.3))
    t = bpy.context.active_object
    t.name = "Tronco"
    t.data.materials.append(mat_trunk)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=h * 0.24,
                                          location=(x, y, h * 0.72))
    c = bpy.context.active_object
    c.name = "Chioma"
    c.scale = (1.0, 1.0, 1.35)
    c.rotation_euler = (0, 0, seed)
    bpy.ops.object.transform_apply(scale=True, rotation=True)
    c.data.materials.append(mat_leaf)
    for o in (t, c):
        for col in o.users_collection:
            col.objects.unlink(o)
        collection.objects.link(o)


def _bush(x, y, r, mat, collection):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=r, location=(x, y, r * 0.55))
    b = bpy.context.active_object
    b.name = "Cespuglio"
    b.scale = (1.3, 1.0, 0.7)
    bpy.ops.object.transform_apply(scale=True)
    b.data.materials.append(mat)
    for col in b.users_collection:
        col.objects.unlink(b)
    collection.objects.link(b)


def build_scene():
    """Crea la scena di esempio e la rende la scena attiva della finestra."""
    old = bpy.data.scenes.get(SCENE_NAME)
    if old is not None:
        remove_scene()
    sc = bpy.data.scenes.new(SCENE_NAME)
    bpy.context.window.scene = sc
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    sc.render.resolution_percentage = 100

    arch = bpy.data.collections.new("Architettura")
    veg = bpy.data.collections.new("Vegetazione")
    sc.collection.children.link(arch)
    sc.collection.children.link(veg)

    concrete = _mat("Ex_Calcestruzzo", (0.75, 0.75, 0.73))
    wood = _mat("Ex_Legno", (0.55, 0.4, 0.25))
    frame = _mat("Ex_Serramenti", (0.15, 0.15, 0.16))
    glass = _mat("Ex_Vetro", (0.7, 0.8, 0.85))
    ground = _mat("Ex_Terreno", (0.6, 0.62, 0.55))
    leaf = _mat("Ex_Fogliame", (0.4, 0.55, 0.35))
    trunk = _mat("Ex_Tronco", (0.35, 0.28, 0.2))

    # Terreno e percorso
    bpy.ops.mesh.primitive_plane_add(size=90, location=(0, 0, 0))
    g = bpy.context.active_object
    g.name = "Terreno"
    g.data.materials.append(ground)
    for c in g.users_collection:
        c.objects.unlink(g)
    veg.objects.link(g)
    for i in range(6):
        _box(f"Lastra{i}", (1.5 + i * 0.1, -4.2 - i * 1.6, 0.02), (1.6, 1.1, 0.04), concrete, arch)

    # Basamento: muro pieno a sinistra, facciata vetrata arretrata a destra
    _box("Muro", (-3.6, 0.0, 1.5), (4.4, 5.6, 3.0), concrete, arch)
    _box("Retro_vetrata", (2.4, 0.9, 1.5), (7.0, 0.2, 3.0), glass, arch)
    _box("Soletta_terra", (2.4, -1.1, 0.06), (7.0, 4.4, 0.12), concrete, arch)
    for i in range(7):  # montanti
        _box(f"Montante{i}", (-1.0 + i * 1.17, -0.15, 1.5), (0.07, 0.1, 3.0), frame, arch)
    _box("Traverso_alto", (2.4, -0.15, 2.9), (7.0, 0.1, 0.08), frame, arch)
    _box("Traverso_basso", (2.4, -0.15, 0.1), (7.0, 0.1, 0.08), frame, arch)
    _box("Traverso_medio", (2.4, -0.15, 2.2), (7.0, 0.08, 0.05), frame, arch)
    _box("Pilastro_a", (-1.2, -3.0, 1.5), (0.3, 0.3, 3.0), concrete, arch)
    _box("Pilastro_b", (6.0, -3.0, 1.5), (0.3, 0.3, 3.0), concrete, arch)

    # Gradini d'ingresso
    for i in range(3):
        _box(f"Gradino{i}", (2.5, -3.1 - i * 0.35, 0.1 - i * 0.03 + 0.05), (2.6, 0.35, 0.1 + 0.16 * (2 - i)), concrete, arch)

    # Volume superiore a sbalzo con frangisole in legno
    _box("Sbalzo", (1.4, -0.4, 4.35), (13.0, 6.2, 2.6), concrete, arch)
    _box("Copertura", (1.4, -0.4, 5.7), (13.8, 7.0, 0.18), concrete, arch)
    _box("Vano_finestra", (3.2, -3.52, 4.3), (5.4, 0.06, 1.7), glass, arch)
    for i in range(46):
        _box(f"Doga{i}", (-4.8 + i * 0.29, -3.62, 4.35), (0.09, 0.14, 2.45), wood, arch)

    # Volume basso a destra con portone
    _box("Garage", (9.2, 0.6, 1.4), (4.6, 4.6, 2.8), concrete, arch)
    _box("Portone", (9.2, -1.74, 1.2), (3.2, 0.06, 2.4), wood, arch)
    _box("Tettoia_garage", (9.2, 0.6, 2.85), (5.0, 5.0, 0.12), concrete, arch)

    # Vegetazione
    for (x, y, h, s) in [(-9.5, -5.0, 6.5, 0.3), (-6.0, -7.5, 5.0, 1.1),
                         (-12.5, -2.0, 5.5, 0.7), (13.5, 7.0, 6.2, 1.7),
                         (17.5, 4.0, 7.0, 2.2)]:
        _tree(x, y, h, trunk, leaf, veg, s)
    for (x, y, r) in [(-1.0, -4.0, 0.7), (-0.2, -4.6, 0.5), (5.8, -4.3, 0.8),
                      (7.2, -4.0, 0.55), (-5.5, -3.8, 0.9), (11.5, -3.0, 0.7),
                      (-8.0, -2.0, 0.8)]:
        _bush(x, y, r, leaf, veg)

    # Camera: angolo in prospettiva a due punti
    bpy.ops.object.camera_add(location=(22.0, -14.0, 2.5))
    cam = bpy.context.active_object
    cam.name = "Camera_esempio"
    target = Vector((3.0, -0.5, 3.0))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 30
    sc.camera = cam

    # Sole: da davanti a sinistra, cosi' i lati destri restano in ombra
    bpy.ops.object.light_add(type="SUN")
    sun = bpy.context.active_object
    sun.rotation_euler = (math.radians(38), math.radians(6), math.radians(-52))
    sun.data.energy = 3.0
    sun.data.angle = math.radians(3)
    return sc


# ---------------------------------------------------------------------------
# Render
# ---------------------------------------------------------------------------

def _load_addon():
    if REPO and REPO not in sys.path:
        sys.path.insert(0, REPO)
    for m in [k for k in sys.modules if k == "sketcher" or k.startswith("sketcher.")]:
        del sys.modules[m]
    import sketcher
    try:
        sketcher.register()
    except Exception:
        sketcher.unregister()
        sketcher.register()
    return sketcher


def render_style(style, out_path, variant=None, samples=32):
    """Applica lo stile alla scena attiva e salva il render."""
    sc = bpy.context.window.scene
    sk = _load_addon()
    try:
        sc.sketcher.style = style
        if variant:
            sc.sketcher.render_variant = variant
        sc.render.image_settings.file_format = "PNG"
        sc.render.filepath = out_path
        try:
            sc.eevee.taa_render_samples = samples
        except AttributeError:
            pass
        bpy.ops.sketcher.apply()
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        bpy.ops.render.render(write_still=True)
        bpy.ops.sketcher.restore()
    finally:
        try:
            sk.unregister()
        except Exception:
            pass
    return out_path


def remove_scene():
    sc = bpy.data.scenes.get(SCENE_NAME)
    if sc is None:
        return
    others = [s for s in bpy.data.scenes if s != sc]
    if others:
        bpy.context.window.scene = others[0]
    objs = list(sc.objects)
    bpy.data.scenes.remove(sc)
    for o in objs:
        bpy.data.objects.remove(o)
    for coll in (bpy.data.meshes, bpy.data.cameras, bpy.data.lights, bpy.data.collections):
        for item in [i for i in coll if i.users == 0]:
            coll.remove(item)


if __name__ == "__main__" and "--" in sys.argv:
    which = sys.argv[sys.argv.index("--") + 1]
    style, variant, fname = STYLES[which]
    build_scene()
    render_style(style, os.path.join(REPO, "docs", "images", fname), variant)
