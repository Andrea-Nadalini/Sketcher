"""Sketcher: render e viewport in stile sketch architettonico.

Tre stili alternativi: Sketch, Drawing, Render.
Stato attuale: Fase 1, e' implementato lo stile Render.
"""

from . import operators, properties, ui


def register():
    properties.register()
    operators.register()
    ui.register()


def unregister():
    ui.unregister()
    operators.unregister()
    properties.unregister()
