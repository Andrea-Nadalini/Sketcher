"""Preset di parametri: predefiniti (nel codice) e dell'utente (file JSON).

Un preset contiene solo i parametri dello stile a cui appartiene. Caricandolo,
i parametri di quello stile tornano prima ai valori predefiniti e poi si
applicano quelli del preset, quindi il risultato non dipende da cio' che c'era
prima. I preset dell'utente stanno nella cartella di configurazione di Blender.
"""

import json
import os
import re

import bpy

RENDER_ONLY = {"render_variant", "clay_color", "background_color",
               "line_thickness", "line_color"}
SHARED = {"crease_angle", "min_stroke_length", "soft_outline_only", "use_material_boundary", "fade_with_distance",
          "fade_near", "fade_far", "fade_min_factor"}
EXCLUDE = {"rna_type", "style", "preset", "is_applied", "preview_active",
           "construction_collection"}

BUILTIN = {
    "RENDER": {
        "Clay": {"render_variant": "CLAY"},
        "Clay, linee sottili": {"render_variant": "CLAY", "line_thickness": 0.8},
        "Linee su bianco": {"render_variant": "LINES", "line_thickness": 1.4},
    },
    "DRAWING": {
        "Predefinito": {},
        "Matita fine": {"ink_thickness": 1.1, "pencil_thickness": 0.55,
                        "hatch_density": 190.0, "hatch_coverage": 0.4,
                        "hatch_strength": 0.65, "construction_density": 0.4},
        "China decisa": {"ink_thickness": 2.3, "pencil_thickness": 0.9,
                         "hatch_density": 130.0, "hatch_coverage": 0.65,
                         "hatch_cross": True},
        "Solo linee": {"hatch_coverage": 0.0},
    },
    "SKETCH": {
        "Predefinito": {},
        "Marker deciso": {"sk_thickness": 3.8, "sk_overshoot": 14.0, "sk_tremor": 1.8,
                          "sk_fill_strength": 0.65, "sk_marker_width": 0.026},
        "Marker leggero": {"sk_thickness": 1.9, "sk_tremor": 1.0, "sk_overshoot": 8.0,
                           "sk_bow": 1.6, "sk_fill_strength": 0.35,
                           "sk_repass": False, "sk_outline": False},
        "Campitura tenue": {"sk_fill_strength": 0.1, "sk_marker_width": 0.05},
    },
}

_items_cache = []


# ---------------------------------------------------------------------------
# Chiavi per stile
# ---------------------------------------------------------------------------

def style_keys(s, style):
    names = [p.identifier for p in s.bl_rna.properties if p.identifier not in EXCLUDE]
    if style == "SKETCH":
        return [k for k in names if k.startswith("sk_") or k in SHARED]
    if style == "RENDER":
        return [k for k in names if k in RENDER_ONLY or k in SHARED]
    return [k for k in names if not k.startswith("sk_") and k not in RENDER_ONLY]


def reset_style(s, style):
    for k in style_keys(s, style):
        s.property_unset(k)


def _to_json(v):
    try:
        return [float(x) for x in v]
    except TypeError:
        return v


def collect(s, style):
    return {k: _to_json(getattr(s, k)) for k in style_keys(s, style)}


def _apply_values(s, values):
    keys = set(p.identifier for p in s.bl_rna.properties)
    for k, v in values.items():
        if k not in keys or k in EXCLUDE:
            continue
        try:
            setattr(s, k, tuple(v) if isinstance(v, list) else v)
        except (TypeError, ValueError, AttributeError):
            pass


# ---------------------------------------------------------------------------
# Archivio dei preset dell'utente
# ---------------------------------------------------------------------------

def user_dir(style):
    base = bpy.utils.user_resource("CONFIG", path="sketcher_presets", create=True)
    path = os.path.join(base, style.lower())
    os.makedirs(path, exist_ok=True)
    return path


def _safe(name):
    return re.sub(r"[^\w\- ]+", "_", name, flags=re.UNICODE).strip() or "preset"


def list_presets(style):
    """Lista di (id, nome, predefinito?). Gli id sono 'builtin:Nome' e 'user:Nome'."""
    out = [(f"builtin:{n}", n, True) for n in BUILTIN.get(style, {})]
    try:
        for fn in sorted(os.listdir(user_dir(style))):
            if fn.lower().endswith(".json"):
                name = os.path.splitext(fn)[0]
                out.append((f"user:{name}", name, False))
    except OSError:
        pass
    return out


def enum_items(self, context):
    items = [("NONE", "Preset...", "Scegli un preset per questo stile")]
    for pid, name, builtin in list_presets(self.style):
        items.append((pid, name, "Predefinito" if builtin else "Salvato da te"))
    _items_cache[:] = items          # Blender richiede che la lista resti viva
    return _items_cache


def load(s, style, preset_id):
    kind, _, name = preset_id.partition(":")
    reset_style(s, style)
    if kind == "builtin":
        values = BUILTIN.get(style, {}).get(name)
    else:
        path = os.path.join(user_dir(style), name + ".json")
        with open(path, encoding="utf8") as f:
            values = json.load(f).get("values")
    if values is None:
        raise KeyError(preset_id)
    _apply_values(s, values)


def save_user(s, style, name):
    name = _safe(name)
    path = os.path.join(user_dir(style), name + ".json")
    with open(path, "w", encoding="utf8") as f:
        json.dump({"name": name, "style": style, "values": collect(s, style)},
                  f, indent=2, ensure_ascii=False)
    return f"user:{name}"


def delete_user(style, name):
    path = os.path.join(user_dir(style), name + ".json")
    if os.path.exists(path):
        os.remove(path)
        return True
    return False


def on_preset_changed(self, context):
    """update della proprieta' `preset`: carica il preset scelto."""
    if self.preset == "NONE":
        return
    try:
        load(self, self.style, self.preset)
    except (KeyError, OSError, ValueError) as exc:
        print("Sketcher: preset non caricato:", exc)
