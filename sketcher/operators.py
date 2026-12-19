import bpy

import os

from .core import backup, marker, paper, preset_store, preview, styles


class SKETCHER_OT_apply(bpy.types.Operator):
    bl_idname = "sketcher.apply"
    bl_label = "Applica stile"
    bl_description = ("Applica lo stile scelto alla scena e lo mostra nel viewport "
                      "(si puo' annullare con Ripristina)")
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        scene = context.scene
        if scene.camera is None:
            self.report({"ERROR"}, "Serve una camera di scena: tratteggio e linee di "
                                   "costruzione si calcolano per la sua inquadratura")
            return {"CANCELLED"}
        if context.area and context.area.type == "VIEW_3D":
            preview.start(context)
        else:
            styles.apply_style(scene, context.view_layer, scene.sketcher)
        self.report({"INFO"}, f"Stile {scene.sketcher.style.title()} applicato")
        return {"FINISHED"}


class SKETCHER_OT_restore(bpy.types.Operator):
    bl_idname = "sketcher.restore"
    bl_label = "Ripristina scena"
    bl_description = "Rimette le impostazioni di render com'erano prima di Sketcher"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return backup.has_backup(context.scene)

    def execute(self, context):
        if preview.is_active():
            preview.stop(context)
        backup.restore(context.scene, context.view_layer)
        marker.clear_cache()
        paper.clear_cache()
        context.scene.sketcher.is_applied = False
        self.report({"INFO"}, "Scena ripristinata")
        return {"FINISHED"}


class SKETCHER_OT_preset_save(bpy.types.Operator):
    bl_idname = "sketcher.preset_save"
    bl_label = "Salva preset"
    bl_description = "Salva i parametri dello stile corrente come preset"
    bl_options = {"INTERNAL"}

    name: bpy.props.StringProperty(name="Nome", default="Il mio preset")

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        s = context.scene.sketcher
        if not self.name.strip():
            self.report({"ERROR"}, "Dai un nome al preset")
            return {"CANCELLED"}
        pid = preset_store.save_user(s, s.style, self.name)
        s.preset = pid
        self.report({"INFO"}, f"Preset salvato: {self.name.strip()}")
        return {"FINISHED"}


class SKETCHER_OT_preset_delete(bpy.types.Operator):
    bl_idname = "sketcher.preset_delete"
    bl_label = "Elimina preset"
    bl_description = "Elimina il preset selezionato (solo quelli salvati da te)"
    bl_options = {"INTERNAL"}

    @classmethod
    def poll(cls, context):
        return context.scene.sketcher.preset.startswith("user:")

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        s = context.scene.sketcher
        name = s.preset.partition(":")[2]
        preset_store.delete_user(s.style, name)
        s.preset = "NONE"
        self.report({"INFO"}, f"Preset eliminato: {name}")
        return {"FINISHED"}


class SKETCHER_OT_reset_style(bpy.types.Operator):
    bl_idname = "sketcher.reset_style"
    bl_label = "Valori predefiniti"
    bl_description = "Riporta ai valori predefiniti tutti i parametri dello stile corrente"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        s = context.scene.sketcher
        preset_store.reset_style(s, s.style)
        s.preset = "NONE"
        self.report({"INFO"}, f"Parametri {s.style.title()} ripristinati")
        return {"FINISHED"}


def _frame_path(scene, frame):
    """Percorso del file di un fotogramma, secondo le impostazioni di output."""
    return scene.render.frame_path(frame=frame)


class SKETCHER_OT_render_image(bpy.types.Operator):
    bl_idname = "sketcher.render_image"
    bl_label = "Render immagine"
    bl_description = ("Renderizza il fotogramma corrente con lo stile applicato "
                      "(strati di carta e tratteggio ricalcolati per questo fotogramma)")

    @classmethod
    def poll(cls, context):
        return backup.has_backup(context.scene)

    def execute(self, context):
        scene = context.scene
        styles.update_layers(scene, context.view_layer, scene.sketcher)
        bpy.ops.render.render("INVOKE_DEFAULT")
        return {"FINISHED"}


class SKETCHER_OT_render_animation(bpy.types.Operator):
    bl_idname = "sketcher.render_animation"
    bl_label = "Render animazione"
    bl_description = ("Renderizza l'intervallo di fotogrammi come sequenza di immagini, "
                      "ricalcolando per ogni fotogramma carta, tratteggio, pennellate e "
                      "linee di costruzione. Esc interrompe")

    _timer = None
    _frame = 0
    _saved = None
    _done = 0

    @classmethod
    def poll(cls, context):
        return backup.has_backup(context.scene)

    def _finish(self, context, message, level="INFO"):
        wm = context.window_manager
        if self._timer is not None:
            wm.event_timer_remove(self._timer)
            self._timer = None
        scene = context.scene
        if self._saved:
            scene.render.filepath = self._saved["filepath"]
            scene.render.use_file_extension = self._saved["ext"]
            scene.frame_set(self._saved["frame"])
        wm.progress_end()
        context.workspace.status_text_set(None)
        preview.suspend(False)
        self.report({level}, message)

    def invoke(self, context, event):
        scene = context.scene
        if scene.render.is_movie_format:
            self.report({"ERROR"}, "Scegli un formato a immagini (PNG, JPEG, ...) in "
                                   "Output: carta e tratteggio vanno ricalcolati per "
                                   "ogni fotogramma")
            return {"CANCELLED"}
        if scene.camera is None:
            self.report({"ERROR"}, "Serve una camera di scena")
            return {"CANCELLED"}
        self._saved = {"filepath": scene.render.filepath,
                       "ext": scene.render.use_file_extension,
                       "frame": scene.frame_current}
        self._frame = scene.frame_start
        self._done = 0
        preview.suspend(True)
        wm = context.window_manager
        wm.progress_begin(scene.frame_start, scene.frame_end)
        self._timer = wm.event_timer_add(0.1, window=context.window)
        wm.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        scene = context.scene
        if event.type == "ESC":
            self._finish(context, f"Render interrotto dopo {self._done} fotogrammi",
                         "WARNING")
            return {"CANCELLED"}
        if event.type != "TIMER":
            return {"PASS_THROUGH"}
        if self._frame > scene.frame_end:
            self._finish(context, f"Animazione renderizzata: {self._done} fotogrammi")
            return {"FINISHED"}

        frame = self._frame
        # Il percorso si calcola sempre dal valore originale: nel ciclo il
        # filepath viene sostituito con quello del singolo fotogramma.
        scene.render.filepath = self._saved["filepath"]
        scene.render.use_file_extension = self._saved["ext"]
        path = _frame_path(scene, frame)
        context.workspace.status_text_set(
            f"Sketcher: fotogramma {frame} di {scene.frame_end} (Esc per interrompere)")
        context.window_manager.progress_update(frame)
        if os.path.exists(path) and not scene.render.use_overwrite:
            self._frame += 1
            return {"RUNNING_MODAL"}
        try:
            scene.frame_set(frame)
            styles.update_layers(scene, context.view_layer, scene.sketcher)
            scene.render.use_file_extension = False
            scene.render.filepath = path
            bpy.ops.render.render(write_still=True)
        except Exception as exc:
            self._finish(context, f"Render fermato al fotogramma {frame}: {exc}", "ERROR")
            return {"CANCELLED"}
        self._done += 1
        self._frame += 1
        return {"RUNNING_MODAL"}

    def cancel(self, context):
        if self._timer is not None:
            self._finish(context, "Render interrotto", "WARNING")


classes = (SKETCHER_OT_apply, SKETCHER_OT_restore, SKETCHER_OT_preset_save,
           SKETCHER_OT_preset_delete, SKETCHER_OT_reset_style,
           SKETCHER_OT_render_image, SKETCHER_OT_render_animation)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
