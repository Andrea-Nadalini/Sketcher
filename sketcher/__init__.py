"""Sketcher: render e viewport in stile sketch architettonico.

Tre stili alternativi: Sketch, Drawing, Render.
Stato attuale: Fase 1, e' implementato lo stile Render.
"""

from . import operators, properties, ui
from .core import preview


def register():
    properties.register()
    operators.register()
    ui.register()
    preview.register()


def unregister():
    preview.unregister()
    ui.unregister()
    operators.unregister()
    properties.unregister()
