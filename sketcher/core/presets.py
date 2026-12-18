"""Preset di parametri.

SKETCH_SEED conserva il look a mano libera sviluppato nella Fase 2 (tremolio,
tratto doppio, overshoot, tratteggio irregolare). Non e' ancora collegato a uno
stile: sara' il punto di partenza dello stile Sketch (Fase 3), che andra'
comunque ridisegnato con pennarello a punta grossa e campiture grigie.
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
