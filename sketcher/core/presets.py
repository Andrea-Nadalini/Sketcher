"""Preset di parametri.

SKETCH_SEED conserva il look a mano libera della prima versione del Drawing
(tremolio, tratto doppio, overshoot, tratteggio irregolare). Lo stile Sketch
vero e proprio ha ora parametri propri (`sk_*`) e non lo usa: resta come
riferimento storico e come preset per chi vuole quel look nel Drawing.
"""

SKETCH_SEED = {
    "tremor": 1.2,
    "overshoot": 7.0,
    "double_stroke": True,
    "hatch_wobble": 0.5,
    "ink_thickness": 2.0,
    "pencil_thickness": 0.9,
}


def apply_preset(settings, preset):
    for key, value in preset.items():
        setattr(settings, key, value)
