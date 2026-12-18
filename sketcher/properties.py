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
    # --- Stile Drawing ----------------------------------------------------
    ink_thickness: FloatProperty(
        name="China", description="Spessore dei contorni a china (pixel)",
        default=2.0, min=0.2, max=10.0, precision=2,
    )
    ink_color: FloatVectorProperty(
        name="Colore china", subtype="COLOR", size=3, min=0.0, max=1.0,
        default=(0.03, 0.03, 0.035),
    )
    pencil_thickness: FloatProperty(
        name="Matita", description="Spessore delle linee a matita (pixel)",
        default=0.9, min=0.1, max=5.0, precision=2,
    )
    pencil_color: FloatVectorProperty(
        name="Colore matita", subtype="COLOR", size=3, min=0.0, max=1.0,
        default=(0.16, 0.16, 0.17),
    )
    tremor: FloatProperty(
        name="Tremolio",
        description="Imprecisione della mano, in pixel. Zero: linee esattamente "
                    "sulla geometria",
        default=0.0, min=0.0, max=8.0, precision=2,
    )
    overshoot: FloatProperty(
        name="Overshoot",
        description="Quanto la china supera gli angoli (pixel). Aggiunge una "
                    "seconda passata sul contorno dei volumi. Zero: nessuna",
        default=0.0, min=0.0, max=60.0, precision=1,
    )
    bow: FloatProperty(
        name="Incurvatura",
        description="Leggera curvatura delle linee troppo dritte (pixel)",
        default=1.4, min=0.0, max=6.0, precision=2,
    )
    double_near: BoolProperty(
        name="Raddoppia le vicine",
        description="Le linee piu' vicine alla camera vengono ripassate una "
                    "seconda volta, leggermente spostate",
        default=True,
    )
    double_stroke: BoolProperty(
        name="Tratto doppio",
        description="La matita ripassa gli stessi spigoli della china, spostata "
                    "a mano libera (look sketch)",
        default=False,
    )
    use_construction: BoolProperty(
        name="Linee di costruzione",
        description="Prolunga gli spigoli oltre i vertici con una linea tenue. "
                    "Su scene con arredi e vegetazione conviene limitarle ai volumi "
                    "dell'edificio con il campo Solo collezione",
        default=True,
    )
    construction_length: FloatProperty(
        name="Prolungamento", description="Lunghezza del prolungamento (pixel)",
        default=90.0, min=0.0, max=600.0, precision=0,
    )
    construction_density: FloatProperty(
        name="Densita'",
        description="Quante linee di costruzione tenere. Dove si addensano ne "
                    "restano poche, le piu' lunghe",
        default=0.5, min=0.05, max=1.0, precision=2,
    )
    construction_min_length: FloatProperty(
        name="Lunghezza minima",
        description="Solo gli spigoli piu' lunghi di cosi' (pixel) vengono prolungati",
        default=140.0, min=10.0, max=1000.0, precision=0,
    )
    construction_collection: PointerProperty(
        name="Solo collezione",
        description="Se impostata, le linee di costruzione partono solo dagli "
                    "oggetti di questa collezione (utile per escludere arredi e "
                    "vegetazione). Vuota: tutta la scena",
        type=bpy.types.Collection,
    )
    construction_color: FloatVectorProperty(
        name="Colore costruzione", subtype="COLOR", size=3, min=0.0, max=1.0,
        default=(0.3, 0.3, 0.32),
    )
    hatch_density: FloatProperty(
        name="Densita'", description="Numero di tratti per larghezza dell'immagine",
        default=110.0, min=10.0, max=400.0, precision=0,
    )
    hatch_angle: FloatProperty(
        name="Angolo", description="Inclinazione del tratteggio",
        subtype="ANGLE", default=0.7854, min=-3.14159, max=3.14159,
    )
    hatch_cross: BoolProperty(
        name="Tratteggio incrociato",
        description="Secondo tratteggio nelle ombre piu' scure",
        default=True,
    )
    hatch_gain: FloatProperty(
        name="Luminosita' scena",
        description="Moltiplicatore della luce: alzalo se tutto e' tratteggiato, "
                    "abbassalo se non compare nessun tratto",
        default=1.0, min=0.05, max=20.0, precision=2,
    )
    hatch_threshold: FloatProperty(
        name="Soglia ombra",
        description="Sotto questa luminosita' compare il tratteggio",
        default=0.7, min=0.05, max=1.5, precision=2,
    )
    hatch_strength: FloatProperty(
        name="Intensita' matita", default=0.8, min=0.0, max=1.0,
    )
    hatch_wobble: FloatProperty(
        name="Irregolarita'",
        description="Variazione di spaziatura, direzione e spessore dei tratti del "
                    "tratteggio. Zero: linee parallele e uniformi",
        default=0.55, min=0.0, max=3.0, precision=2,
    )
    ambient: FloatProperty(
        name="Luce ambiente", description="Intensita' del mondo: schiarisce le ombre",
        default=0.5, min=0.0, max=5.0, precision=2,
    )
    paper_color: FloatVectorProperty(
        name="Carta", subtype="COLOR", size=3, min=0.0, max=1.0,
        default=(0.80, 0.80, 0.79),
    )
    paper_grain: FloatProperty(
        name="Grana", default=0.12, min=0.0, max=0.6, precision=2,
    )
    paper_vignette: FloatProperty(
        name="Bordi chiari", description="Quanto la carta schiarisce verso i bordi",
        default=0.8, min=0.0, max=1.0, precision=2,
    )

    is_applied: BoolProperty(default=False, options={"HIDDEN"})


def register():
    bpy.utils.register_class(SketcherSettings)
    bpy.types.Scene.sketcher = PointerProperty(type=SketcherSettings)


def unregister():
    del bpy.types.Scene.sketcher
    bpy.utils.unregister_class(SketcherSettings)
