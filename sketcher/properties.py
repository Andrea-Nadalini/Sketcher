import bpy
from bpy.props import (
    BoolProperty,
    EnumProperty,
    FloatProperty,
    FloatVectorProperty,
    PointerProperty,
)

STYLES = [
    ("SKETCH", "Sketch", "Poche linee grosse, a mano libera, campiture di pennarello"),
    ("DRAWING", "Drawing", "Matita e china, linee di costruzione, tratteggio"),
    ("RENDER", "Render", "Tinte piatte clay, linee sottili e nette"),
]

RENDER_VARIANTS = [
    ("LINES", "Solo linee", "Contorni neri su bianco puro, senza ombre"),
    ("CLAY", "Clay", "Superfici grigio chiaro in tinta unita con ombre morbide"),
]


class SketcherSettings(bpy.types.PropertyGroup):
    style: EnumProperty(
        name="Stile",
        description="Stile grafico da applicare",
        items=STYLES,
        default="RENDER",
    )

    # --- Stile Render -----------------------------------------------------
    render_variant: EnumProperty(
        name="Variante",
        items=RENDER_VARIANTS,
        default="CLAY",
    )
    line_thickness: FloatProperty(
        name="Spessore linea",
        description="Spessore base delle linee in pixel",
        default=1.2, min=0.1, max=10.0, step=10, precision=2,
    )
    line_color: FloatVectorProperty(
        name="Colore linea",
        subtype="COLOR", size=3, min=0.0, max=1.0,
        default=(0.05, 0.05, 0.05),
    )
    crease_angle: FloatProperty(
        name="Angolo spigoli",
        description="Angolo oltre il quale uno spigolo viene disegnato",
        subtype="ANGLE", default=1.8, min=0.0, max=3.14159,
    )
    use_material_boundary: BoolProperty(
        name="Bordi tra materiali",
        description="Disegna una linea dove cambia il materiale originale",
        default=False,
    )
    fade_with_distance: BoolProperty(
        name="Assottiglia con la distanza",
        description="Le linee lontane dalla camera diventano piu' sottili",
        default=True,
    )
    fade_near: FloatProperty(name="Inizio", default=5.0, min=0.0, unit="LENGTH")
    fade_far: FloatProperty(name="Fine", default=60.0, min=0.1, unit="LENGTH")
    fade_min_factor: FloatProperty(
        name="Spessore minimo",
        description="Frazione dello spessore base alla distanza massima",
        default=0.35, min=0.05, max=1.0,
    )
    clay_color: FloatVectorProperty(
        name="Colore clay",
        subtype="COLOR", size=3, min=0.0, max=1.0,
        default=(0.82, 0.82, 0.82),
    )
    background_color: FloatVectorProperty(
        name="Sfondo",
        subtype="COLOR", size=3, min=0.0, max=1.0,
        default=(0.9, 0.92, 0.94),
    )
    is_applied: BoolProperty(default=False, options={"HIDDEN"})


def register():
    bpy.utils.register_class(SketcherSettings)
    bpy.types.Scene.sketcher = PointerProperty(type=SketcherSettings)


def unregister():
    del bpy.types.Scene.sketcher
    bpy.utils.unregister_class(SketcherSettings)
