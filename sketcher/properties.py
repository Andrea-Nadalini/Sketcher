import bpy
from bpy.props import EnumProperty, PointerProperty

STYLES = [
    ("SKETCH", "Sketch", "Poche linee grosse, a mano libera, campiture di pennarello"),
    ("DRAWING", "Drawing", "Matita e china, linee di costruzione, tratteggio"),
    ("RENDER", "Render", "Tinte piatte clay, linee sottili e nette"),
]


class SketcherSettings(bpy.types.PropertyGroup):
    style: EnumProperty(
        name="Stile",
        description="Stile grafico da applicare",
        items=STYLES,
        default="RENDER",
    )


def register():
    bpy.utils.register_class(SketcherSettings)
    bpy.types.Scene.sketcher = PointerProperty(type=SketcherSettings)


def unregister():
    del bpy.types.Scene.sketcher
    bpy.utils.unregister_class(SketcherSettings)
