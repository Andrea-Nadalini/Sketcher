"""Applicazione completa di uno stile alla scena (usata da operatore e anteprima)."""

from . import backup, drawing_style, render_style, sketch_style


def apply_style(scene, view_layer, s):
    """Si riparte sempre dalla scena originale, cosi' gli stili si alternano
    senza lasciare residui (carta, lineset, override)."""
    backup.restore(scene, view_layer)
    backup.save(scene, view_layer)
    if s.style == "RENDER":
        render_style.apply(scene, view_layer, s)
    elif s.style == "DRAWING":
        drawing_style.apply(scene, view_layer, s)
    else:
        sketch_style.apply(scene, view_layer, s)
    s.is_applied = True


def update_layers(scene, view_layer, s):
    """Ricalcola gli strati che dipendono dall'inquadratura (fotogramma corrente).
    Lo stile Render non ne ha."""
    if s.style == "DRAWING":
        drawing_style.update_layers(scene, view_layer, s)
    elif s.style == "SKETCH":
        sketch_style.update_layers(scene, view_layer, s)
