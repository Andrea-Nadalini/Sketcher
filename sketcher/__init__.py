"""Sketcher: render e viewport in stile sketch architettonico.

Tre stili alternativi: Sketch, Drawing, Render.
Stato attuale: scheletro (Fase 0). Il pannello e il selettore di stile
esistono, i motori di rendering arrivano nelle fasi successive.
"""

from . import properties, ui


def register():
    properties.register()
    ui.register()


def unregister():
    ui.unregister()
    properties.unregister()
