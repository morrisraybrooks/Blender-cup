"""stage10_panel.py - the sidebar for stage10.blend.

Press N in the 3D viewport, tab "Stage 10". The toggles are the page's
Show checkboxes, and the slider is its engorgement slider: it drives the
`engorged` shape key on every soft part at once.

This is stored inside the .blend as a registered text datablock. Blender
will not run it unless scripts are allowed - there is a prompt on the
header when the file opens, or turn on Preferences > Save & Load >
Auto Run Python Scripts. Without it the panel is simply absent; the same
toggles are still in the Outliner, one per collection.
"""

import bpy

PARTS = [
    ('Cup', 'Cup'),
    ('Erectile', 'Erectile tissue'),
    ('Bulbs', 'Vestibular bulbs'),
    ('Soft tissue', 'Labia'),
    ('Skin', 'Skin plane'),
]


def _set_collection(name, shown):
    vl = bpy.context.view_layer
    lc = vl.layer_collection.children.get(name)
    if lc:
        lc.hide_viewport = not shown
    col = bpy.data.collections.get(name)
    if col:
        col.hide_render = not shown


def _make_toggle(name):
    def getter(self):
        lc = bpy.context.view_layer.layer_collection.children.get(name)
        return (not lc.hide_viewport) if lc else False

    def setter(self, value):
        _set_collection(name, value)

    return bpy.props.BoolProperty(name=name, get=getter, set=setter)


def _get_swell(self):
    for ob in bpy.data.objects:
        sk = ob.data.shape_keys if ob.type == 'MESH' else None
        if sk and 'engorged' in sk.key_blocks:
            return sk.key_blocks['engorged'].value
    return 0.0


def _set_swell(self, value):
    # The materials read this: colour and translucency are driven off
    # it, so setting shape keys alone would leave the tissue at its
    # resting colour however engorged its shape was.
    bpy.context.scene['swell'] = float(value)
    for ob in bpy.data.objects:
        sk = ob.data.shape_keys if ob.type == 'MESH' else None
        if sk and 'engorged' in sk.key_blocks:
            sk.key_blocks['engorged'].value = value


class STAGE10_PT_panel(bpy.types.Panel):
    bl_label = "Stage 10"
    bl_idname = "STAGE10_PT_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Stage 10"

    def draw(self, context):
        lay = self.layout
        scn = context.scene

        lay.label(text="Show")
        col = lay.column(align=True)
        for name, label in PARTS:
            if bpy.data.collections.get(name):
                col.prop(scn, "stage10_show_" + name.replace(' ', '_'),
                         text=label, toggle=True)

        lay.separator()
        lay.label(text="State")
        lay.prop(scn, "stage10_swell", text="Engorged", slider=True)
        row = lay.row(align=True)
        row.operator("stage10.set_swell", text="Before").value = 0.0
        row.operator("stage10.set_swell", text="After").value = 1.0


class STAGE10_OT_set_swell(bpy.types.Operator):
    bl_idname = "stage10.set_swell"
    bl_label = "Set engorgement"
    value: bpy.props.FloatProperty(default=0.0)

    def execute(self, context):
        context.scene.stage10_swell = self.value
        return {'FINISHED'}


CLASSES = (STAGE10_PT_panel, STAGE10_OT_set_swell)


def register():
    for name, _ in PARTS:
        setattr(bpy.types.Scene, "stage10_show_" + name.replace(' ', '_'),
                _make_toggle(name))
    bpy.types.Scene.stage10_swell = bpy.props.FloatProperty(
        name="Engorged", min=0.0, max=1.0, default=0.0,
        get=_get_swell, set=_set_swell)
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
    for name, _ in PARTS:
        delattr(bpy.types.Scene, "stage10_show_" + name.replace(' ', '_'))
    del bpy.types.Scene.stage10_swell


if __name__ == "__main__":
    register()
