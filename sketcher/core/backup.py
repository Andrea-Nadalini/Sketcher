"""Salvataggio e ripristino delle impostazioni della scena toccate da Sketcher.

Prima di applicare uno stile si salvano i valori originali in una custom
property della scena (JSON). Il ripristino li rimette com'erano.
"""

import json

from . import meshutil

BACKUP_KEY = "sketcher_backup"

# (percorso dall'oggetto scena, nome attributo)
# Il percorso usa solo attributi semplici, i casi particolari sono gestiti a parte.
SCENE_ATTRS = [
    ("render", "use_freestyle"),
    ("render", "line_thickness_mode"),
    ("render", "line_thickness"),
    ("view_settings", "view_transform"),
    ("view_settings", "look"),
    ("view_settings", "exposure"),
    ("view_settings", "gamma"),
    ("display_settings", "display_device"),
    ("render", "film_transparent"),
    ("render", "engine"),
]


def _resolve(scene, path):
    obj = scene
    for part in path.split("."):
        obj = getattr(obj, part)
    return obj


def has_backup(scene):
    return BACKUP_KEY in scene


def save(scene, view_layer):
    """Salva lo stato originale, solo se non esiste già un backup."""
    if has_backup(scene):
        return
    data = {"attrs": {}, "view_layer": {}, "world": None}

    for path, attr in SCENE_ATTRS:
        try:
            value = getattr(_resolve(scene, path), attr)
        except (AttributeError, TypeError):
            continue
        data["attrs"][f"{path}.{attr}"] = value

    data["view_layer"]["use_freestyle"] = view_layer.use_freestyle
    override = view_layer.material_override
    data["view_layer"]["material_override"] = override.name if override else None

    data["world"] = scene.world.name if scene.world else None

    data["linesets"] = {
        ls.name: ls.show_render for ls in view_layer.freestyle_settings.linesets
    }

    from . import paper
    data["compositor"] = paper.compositor_state(scene)

    scene[BACKUP_KEY] = json.dumps(data)


def restore(scene, view_layer):
    """Rimette le impostazioni originali. Ritorna True se c'era un backup."""
    if not has_backup(scene):
        return False
    import bpy

    data = json.loads(scene[BACKUP_KEY])

    for key, value in data["attrs"].items():
        path, attr = key.rsplit(".", 1)
        try:
            setattr(_resolve(scene, path), attr, value)
        except (AttributeError, TypeError, ValueError):
            pass

    view_layer.use_freestyle = data["view_layer"].get("use_freestyle", False)
    name = data["view_layer"].get("material_override")
    view_layer.material_override = bpy.data.materials.get(name) if name else None

    # Rimuove i lineset creati da Sketcher e riattiva quelli originali.
    linesets = view_layer.freestyle_settings.linesets
    original = data.get("linesets", {})
    for i in reversed(range(len(linesets))):
        if linesets[i].name not in original:
            meshutil.detach_collection(linesets[i])
            linesets.remove(linesets[i])
    for ls in linesets:
        ls.show_render = original.get(ls.name, ls.show_render)
    meshutil.remove_soft_collection()      # solo dopo i lineset che la usavano

    from . import paper
    paper.restore_compositor(scene, data.get("compositor"))

    world_name = data.get("world")
    scene.world = bpy.data.worlds.get(world_name) if world_name else None

    del scene[BACKUP_KEY]
    return True
