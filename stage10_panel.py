"""stage10_panel.py - the sidebar for stage10.blend.

Press N in the 3D viewport, tab "Stage 10".

Five sections:

  SHOW      what is drawn, by collection and by cup part
  STATE     engorgement, all together or one group at a time, and
            the vacuum: how far the body is drawn into the cup
  FIT       the page's seated pose, live: depth, height, reach, pitch,
            scale, drop. These MOVE things rather than rebuild them.
  MEASURE   clearance against the cup, on demand
  VIEW      clear cup, ghosted skin, x-ray, and a cutaway plane

WHAT THE PANEL CAN AND CANNOT DO, which is the whole design.

A control here is instant only if it is a rigid move or a material.
The fit controls qualify: the cup is an object matrix, and the organs
were baked in world space, so changing the pose recomputes two 4x4s
and moves things. Nothing is regenerated and nothing is approximated.

Three things are NOT here, because they are baked into the mesh and a
slider that silently lied about them would be worse than no slider:

  - the rest and stand tilt angles, which are built into the curves
  - the skin drape, which is raycast against wherever the cup WAS
  - the engorged shape itself, which is a shape key

Move the cup and the skin no longer belongs to it. The panel says so,
in the panel, rather than letting you find out from a render.

This is stored inside the .blend as a registered text datablock.
Blender will not run it unless scripts are allowed - there is a prompt
on the header when the file opens, or turn on Preferences > Save &
Load > Auto Run Python Scripts. Without it the panel is simply absent;
the collection toggles are still in the Outliner.
"""

import math

import bpy
import mathutils
from mathutils.bvhtree import BVHTree

# --------------------------------------------------------------- data

PARTS = [
    ('Cup', 'Cup'),
    ('Erectile', 'Erectile tissue'),
    ('Bulbs', 'Vestibular bulbs'),
    ('Soft tissue', 'Labia'),
    ('Skin', 'Body skin'),
]

CUP_PARTS = ('Shell', 'Chamber', 'Cylinder')

GROUPS = {
    'erectile': ('Glans', 'Body', 'Crus_L', 'Crus_R', 'Bulb_L', 'Bulb_R'),
    'labia': ('Majora_L', 'Majora_R', 'Minora_L', 'Minora_R'),
}
# The skin is NOT a group here. Its state is not "how engorged" but
# "how far the vacuum has drawn it into the cup", which is a ladder of
# separately solved shape keys - see the draw-in section below.

# Where the unrestricted solve sits on the millimetre scale. The top
# rung is not a limit at all: it is the sheet taken as far as the cup
# allows, which measures about 52 mm at the highest point. 45 is where
# it is put on the slider, above the deepest real limit of 40.
FULL_AT = 45.0

# The seated pose, and the placement maths, copied from stage10/dims.py
# and stage10/place.py.
#
# Copied, not imported: a .blend has to work when it is opened
# somewhere the source tree is not. check_panel.py compares these
# numbers and these functions against the originals over random poses,
# so the copy cannot drift without a check failing.
SEATED = {'depth': 18, 'cupY': 20, 'cupZ': -16, 'cupP': 18,
          'cscale': 111, 'cdrop': -7, 'restand': 40, 'stand': 18}
BORE = {'x': 0.0, 'y': 93.0, 'mouthZ': 8.25}
SHELL_H = 147.4
GENU = {'y': 18.0, 'z': -26.0}
GLANS_CENTRE = (0.0, 0.0, -4.2)
GLANS_PIVOT = (0.0, 0.0, -8.0)
GLANS_PIVOT_ERECT = (0.0, 9.7, 4.68)

RANGES = {        # name, label, min, max, what it does
    'depth': ("Depth", 0.0, 40.0, "how far up the bore the glans is drawn"),
    'cupY': ("Height", -20.0, 60.0, "the cup up and down the body"),
    'cupZ': ("Reach", -60.0, 20.0, "the cup in and out"),
    'cupP': ("Pitch", -30.0, 50.0, "the cup's tilt, degrees"),
    'cscale': ("Scale", 70.0, 150.0, "the anatomy's size, percent"),
    'cdrop': ("Drop", -40.0, 20.0, "the cup along its own axis, percent"),
}


def _rot_x(deg):
    t = math.radians(deg)
    m = mathutils.Matrix.Identity(4)
    m[1][1], m[1][2] = math.cos(t), -math.sin(t)
    m[2][1], m[2][2] = math.sin(t), math.cos(t)
    return m


def _rot_point_about_genu(pt, deg):
    th = -math.radians(deg)
    c, s = math.cos(th), math.sin(th)
    dy, dz = pt[1] - GENU['y'], pt[2] - GENU['z']
    return mathutils.Vector((pt[0],
                             GENU['y'] + dy * c - dz * s,
                             GENU['z'] + dy * s + dz * c))


def cup_matrix(pose):
    tilt = _rot_x(pose['cupP'])
    pos = mathutils.Vector((0.0, float(pose['cupY']), float(pose['cupZ'])))
    up = tilt.to_3x3() @ mathutils.Vector((0.0, 1.0, 0.0))
    pos = pos + up * (-SHELL_H * pose['cdrop'] / 100.0)
    m = tilt.copy()
    m.translation = pos
    return m


def _glans_origin(pose, state=0):
    deg = pose['restand'] if state == 0 else pose['stand']
    pivot = GLANS_PIVOT if state == 0 else GLANS_PIVOT_ERECT
    local = mathutils.Vector((GLANS_CENTRE[0], GLANS_CENTRE[1],
                              GLANS_CENTRE[2] + 8.0))
    th = -math.radians(deg)
    c, s = math.cos(th), math.sin(th)
    local = mathutils.Vector((local[0],
                              local[1] * c - local[2] * s,
                              local[1] * s + local[2] * c))
    return local + _rot_point_about_genu(mathutils.Vector(pivot), deg)


def complex_matrix(cup_m, pose, state=0):
    k = pose['cscale'] / 100.0
    bore_pt = mathutils.Vector((BORE['x'], BORE['y'],
                                BORE['mouthZ'] + pose['depth']))
    pos = cup_m @ bore_pt
    m = cup_m.copy()
    for i in range(3):
        for j in range(3):
            m[i][j] = cup_m[i][j] * k
    m.translation = pos
    centre = m @ _glans_origin(pose, state)
    in_cup = cup_m.inverted() @ centre
    off = mathutils.Vector((in_cup[0] - BORE['x'], in_cup[1] - BORE['y'], 0.0))
    m.translation = pos - (cup_m.to_3x3() @ off)
    return m


BASE_CUP = cup_matrix(SEATED)
BASE_CX = complex_matrix(BASE_CUP, SEATED)


def live_pose(scn):
    p = dict(SEATED)
    for k in RANGES:
        p[k] = getattr(scn, 'stage10_' + k)
    return p


def moved(scn):
    return any(abs(getattr(scn, 'stage10_' + k) - SEATED[k]) > 1e-6
               for k in RANGES)


# ------------------------------------------------------------- placing

def apply_pose(scn):
    """Move the cup, the organs and the sheet to the live pose.

    The cup is an object matrix, so it is set directly. The organs were
    baked in world space at the build pose, so they get the DIFFERENCE
    between the live placement and the one they were built at. The
    sheet belongs to the cup's frame and rides with the cup.
    """
    pose = live_pose(scn)
    cup_m = cup_matrix(pose)
    cx_m = complex_matrix(cup_m, pose)

    d_cx = cx_m @ BASE_CX.inverted()
    d_cup = cup_m @ BASE_CUP.inverted()

    for name in CUP_PARTS:
        ob = bpy.data.objects.get(name)
        if ob:
            ob.matrix_world = cup_m
    for name in GROUPS['erectile'] + GROUPS['labia']:
        ob = bpy.data.objects.get(name)
        if ob:
            ob.matrix_world = d_cx
    sk = bpy.data.objects.get('Skin')
    if sk:
        sk.matrix_world = d_cup


def _set_pose(name):
    def setter(self, value):
        self['stage10_' + name] = value
        apply_pose(self)

    def getter(self):
        return self.get('stage10_' + name, float(SEATED[name]))
    return getter, setter


# -------------------------------------------------------------- state

# ----------------------------------------------------------- the hood

# Deliberately a second copy of stage10/state.py. The panel is embedded
# in the .blend as a text datablock and has to run with nothing else
# importable, which is why it carries its own placement maths too.
# check_panel.py compares this against the original over 200 random
# states, so the duplication costs a check rather than a surprise.
HOOD_RUNGS = (0.0, 0.25, 0.5, 0.75, 1.0)
HOOD_GRID = ('Minora_L', 'Minora_R')


def _hood_key(engorge, retract):
    if engorge == 0.0 and retract == 0.0:
        return None
    if retract == 0.0:
        return 'engorged'
    stem = 'hood %g' % retract
    return ('engorged ' + stem) if engorge else stem


def _corner_weights(engorge, retract):
    """Bilinear weights over engorgement x retraction.

    The weights sum to one. That is the invariant worth stating: nine
    additive shape keys all at full value put the labium 40 mm from
    where it belongs, and nothing in Blender complains.
    """
    e = min(max(float(engorge), 0.0), 1.0)
    r = min(max(float(retract), 0.0), 1.0)
    hi = 0
    while hi < len(HOOD_RUNGS) - 1 and HOOD_RUNGS[hi] < r:
        hi += 1
    lo = max(hi - 1, 0)
    r_lo, r_hi = HOOD_RUNGS[lo], HOOD_RUNGS[hi]
    f = 0.0 if r_hi == r_lo else (r - r_lo) / (r_hi - r_lo)
    w = {}
    for e_w, e_v in ((1.0 - e, 0.0), (e, 1.0)):
        for r_w, r_v in ((1.0 - f, r_lo), (f, r_hi)):
            k = _hood_key(e_v, r_v)
            v = e_w * r_w
            if v > 0.0 or k in w:
                w[k] = w.get(k, 0.0) + v
    w = {k: v for k, v in w.items() if v > 1e-12 or k is None}
    if None not in w:
        rest = 1.0 - sum(w.values())
        if rest > 1e-12:
            w[None] = rest
    return w


def _apply_hood(engorge, retract):
    w = _corner_weights(engorge, retract)
    for n in HOOD_GRID:
        ob = bpy.data.objects.get(n)
        sk = ob.data.shape_keys if ob and ob.type == 'MESH' else None
        if not sk:
            continue
        for kb in sk.key_blocks[1:]:
            kb.value = w.get(kb.name, 0.0)


def _get_hood(self):
    return float(self.get('stage10_hood', 0.0))


def _set_hood(self, value):
    v = min(max(float(value), 0.0), 1.0)
    self['stage10_hood'] = v
    _apply_hood(_get_swell(self), v)


def _get_hood_auto(self):
    return bool(self.get('stage10_hood_auto', True))


def _set_hood_auto(self, value):
    self['stage10_hood_auto'] = bool(value)
    if value:
        _set_hood(self, _get_swell(self))


def _swell_objects(names, value):
    for n in names:
        # The minora carry nine keys, not one. Setting 'engorged' on
        # them directly would leave the hood forward and the other
        # eight at zero, so they go through the weighting instead.
        if n in HOOD_GRID:
            continue
        ob = bpy.data.objects.get(n)
        sk = ob.data.shape_keys if ob and ob.type == 'MESH' else None
        if sk and 'engorged' in sk.key_blocks:
            sk.key_blocks['engorged'].value = value


def _get_swell(self):
    # Read a TISSUE part, not whatever comes first in bpy.data: the
    # skin's keys are the draw-in ladder and mean something else.
    ob = bpy.data.objects.get('Glans')
    sk = ob.data.shape_keys if ob else None
    if sk and 'engorged' in sk.key_blocks:
        return sk.key_blocks['engorged'].value
    return 0.0


def _set_swell(self, value):
    # The materials read this: colour and translucency are driven off
    # it, so setting shape keys alone would leave the tissue at its
    # resting colour however engorged its shape was.
    bpy.context.scene['swell'] = float(value)
    for g in GROUPS.values():
        _swell_objects(g, value)
    for k in GROUPS:
        self['stage10_swell_' + k] = value
    # The body is drawn in by the same vacuum, so the master takes the
    # skin with it. The draw-in slider overrides it afterwards.
    _set_draw_in(self, FULL_AT * float(value))
    # And the hood, unless it is being held by hand. The cylinder's
    # vacuum is what retracts it, and that is the same vacuum.
    if _get_hood_auto(self):
        _set_hood(self, float(value))
    else:
        _apply_hood(float(value), _get_hood(self))


def _make_group_swell(key):
    def getter(self):
        return self.get('stage10_swell_' + key, 0.0)

    def setter(self, value):
        self['stage10_swell_' + key] = value
        _swell_objects(GROUPS[key], value)
        # _swell_objects skips the minora, because they carry nine
        # keys rather than one. Without this the Labia slider swelled
        # the majora, left the minora exactly where they were, and
        # read back 1.00 - no error, just a slider that lied.
        if any(n in HOOD_GRID for n in GROUPS[key]):
            _apply_hood(value, _get_hood(self))
    return getter, setter


# ------------------------------------------------------- the draw-in

def _ladder():
    """The baked draw-in depths, in millimetres, with their key names.

    Read off the Skin object rather than hard-coded, so changing the
    ladder in build_stage10.py cannot leave the slider lying about
    which depths actually exist.
    """
    ob = bpy.data.objects.get('Skin')
    if not ob or not ob.data.shape_keys:
        return []
    caps = list(ob.get('stage10_draw_ins', []))
    keys = [kb.name for kb in ob.data.shape_keys.key_blocks[1:]]
    return [(FULL_AT if c < 0 else float(c), n)
            for c, n in zip(caps, keys)]


def _set_draw_in(self, value):
    """Put the sheet at a draw-in depth, blending the two rungs it
    falls between.

    Shape keys add their offsets from the basis, so two keys at w and
    1-w give exactly the straight line between those two solutions.
    Every rung is a real re-solve of the drape at that limit, so what
    the slider interpolates is a pair of correct answers rather than a
    guess scaled off one.
    """
    self['stage10_draw_in'] = float(value)
    rungs = _ladder()
    ob = bpy.data.objects.get('Skin')
    if not rungs or not ob:
        return
    for kb in ob.data.shape_keys.key_blocks[1:]:
        kb.value = 0.0
    if value <= 0.0:
        return
    prev_mm, prev_key = 0.0, None
    for mm, key in rungs:
        if value <= mm:
            span = mm - prev_mm
            w = 1.0 if span <= 0 else (value - prev_mm) / span
            ob.data.shape_keys.key_blocks[key].value = w
            if prev_key is not None:
                ob.data.shape_keys.key_blocks[prev_key].value = 1.0 - w
            return
        prev_mm, prev_key = mm, key
    ob.data.shape_keys.key_blocks[rungs[-1][1]].value = 1.0


def _get_draw_in(self):
    return self.get('stage10_draw_in', 0.0)


# ------------------------------------------------------- show / hide

def _set_collection(name, shown):
    lc = bpy.context.view_layer.layer_collection.children.get(name)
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
    return getter, setter


def _make_obj_toggle(name):
    def getter(self):
        ob = bpy.data.objects.get(name)
        return (not ob.hide_viewport) if ob else False

    def setter(self, value):
        ob = bpy.data.objects.get(name)
        if ob:
            ob.hide_viewport = not value
            ob.hide_render = not value
    return getter, setter


# ---------------------------------------------------------------- view

def _ghost(name, base, floor_a, edge_a, rough):
    """Alpha driven by facing angle - see preview.py. A physical
    Transmission Weight of 1 renders the cup invisible in EEVEE."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = base
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['IOR'].default_value = 1.49
    fres = nt.nodes.new('ShaderNodeFresnel')
    fres.inputs['IOR'].default_value = 1.49
    ramp = nt.nodes.new('ShaderNodeMapRange')
    ramp.inputs['To Min'].default_value = floor_a
    ramp.inputs['To Max'].default_value = edge_a
    nt.links.new(fres.outputs['Fac'], ramp.inputs['Value'])
    nt.links.new(ramp.outputs['Result'], bsdf.inputs['Alpha'])
    for attr, val in (('blend_method', 'BLEND'), ('shadow_method', 'NONE'),
                      ('show_transparent_back', False)):
        if hasattr(m, attr):
            try:
                setattr(m, attr, val)
            except TypeError:
                pass
    return m


def _swap_material(names, mat, store_key):
    """Swap in a material, remembering what was there."""
    for n in names:
        ob = bpy.data.objects.get(n)
        if not ob or ob.type != 'MESH':
            continue
        if mat is not None:
            if store_key not in ob:
                ob[store_key] = ob.data.materials[0].name \
                    if ob.data.materials else ''
            ob.data.materials.clear()
            ob.data.materials.append(mat)
        else:
            old = bpy.data.materials.get(ob.get(store_key, ''))
            ob.data.materials.clear()
            if old:
                ob.data.materials.append(old)


def _set_clear_cup(self, value):
    self['stage10_clear_cup'] = value
    mat = _ghost('Cup (clear)', (0.80, 0.90, 0.96, 1.0), 0.10, 0.85, 0.05) \
        if value else None
    _swap_material(CUP_PARTS, mat, 'stage10_mat')


def _set_ghost_skin(self, value):
    self['stage10_ghost_skin'] = value
    mat = _ghost('Skin (ghost)', (0.85, 0.68, 0.58, 1.0), 0.14, 0.55, 0.5) \
        if value else None
    _swap_material(('Skin',), mat, 'stage10_mat')


def _set_xray(self, value):
    self['stage10_xray'] = value
    # bpy.context.screen is None when Blender runs headless, and the
    # panel's own checks run headless.
    screen = getattr(bpy.context, 'screen', None)
    if screen is None:
        return
    for area in screen.areas:
        if area.type == 'VIEW_3D':
            for sp in area.spaces:
                if sp.type == 'VIEW_3D':
                    sp.shading.show_xray = value


CUTTER = 'Stage10 cutter'


def _cut_targets():
    out = []
    for g in GROUPS.values():
        out += [n for n in g]
    return out + list(CUP_PARTS)


def _set_cutaway(self, value):
    """A boolean cut, so you can see INTO the bore.

    This only became possible when every part was made watertight:
    a boolean against an open surface has no inside to subtract and
    produces nonsense. The cutter is a plain cube, kept hidden.
    """
    self['stage10_cutaway'] = value
    cut = bpy.data.objects.get(CUTTER)
    if value and cut is None:
        me = bpy.data.meshes.new(CUTTER)
        verts = [(x, y, z) for x in (-400, 400)
                 for y in (-400, 400) for z in (-400, 400)]
        faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1),
                 (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        me.from_pydata(verts, [], faces)
        me.update()
        cut = bpy.data.objects.new(CUTTER, me)
        bpy.context.scene.collection.objects.link(cut)
        cut.hide_viewport = True
        cut.hide_render = True
    for n in _cut_targets():
        ob = bpy.data.objects.get(n)
        if not ob:
            continue
        mod = ob.modifiers.get('Stage10 cutaway')
        if value:
            if mod is None:
                mod = ob.modifiers.new('Stage10 cutaway', 'BOOLEAN')
            mod.operation = 'DIFFERENCE'
            mod.object = cut
            mod.show_viewport = True
            mod.show_render = True
        elif mod is not None:
            ob.modifiers.remove(mod)
    if cut:
        _place_cutter(bpy.context.scene)


def _place_cutter(scn):
    cut = bpy.data.objects.get(CUTTER)
    if not cut:
        return
    # The cut plane runs along the cup's own axis, so it stays square
    # to the bore however the cup is pitched.
    cup_m = cup_matrix(live_pose(scn))
    off = mathutils.Vector((400.0 + scn.stage10_cut_at, BORE['y'], 20.0))
    cut.matrix_world = cup_m @ mathutils.Matrix.Translation(off)


def _set_cut_at(self, value):
    self['stage10_cut_at'] = value
    _place_cutter(self)


# ------------------------------------------------------------- measure

def _cup_bvh():
    dg = bpy.context.evaluated_depsgraph_get()
    trees = {}
    for n in ('Shell', 'Cylinder'):
        ob = bpy.data.objects.get(n)
        if not ob:
            continue
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        v = [ob.matrix_world @ x.co for x in me.vertices]
        f = [tuple(p.vertices) for p in me.polygons]
        ev.to_mesh_clear()
        trees[n] = BVHTree.FromPolygons(v, f, all_triangles=False)
    return trees


def measure(scn, step=17):
    """Nearest approach to the cup, per group.

    Distance only. The full check - what has passed THROUGH a wall, and
    how much is drawn into the bore - is check_fit.py, which casts rays
    from three seed points and takes about two minutes. That is not a
    button. This is the number you watch while dragging a slider.

    RE-REGISTERED, and it has to be. placeClitoris() in the page
    centres the complex on the bore from where the glans CURRENTLY is,
    so the alignment belongs to the state it last ran in, and the
    page's own fit check re-places before measuring. The model matches
    the page's VIEW, which does not re-place - so measuring it as it
    stands reports the engorged shape through the resting alignment.
    That read 0.00 mm against the bore when the real answer is 0.99:
    not a tight fit, a misaligned measurement. The shift is applied
    here in proportion to how engorged things are.
    """
    trees = _cup_bvh()
    if not trees:
        return "no cup in the file"
    pose = live_pose(scn)
    cup_m = cup_matrix(pose)
    sw = _get_swell(scn)
    shift = (complex_matrix(cup_m, pose, 1).translation
             - complex_matrix(cup_m, pose, 0).translation) * sw
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for label, names, parts in (
            ("glans/shaft", ('Glans', 'Body'), ('Cylinder',)),
            ("crura/bulbs", ('Crus_L', 'Crus_R', 'Bulb_L', 'Bulb_R'),
             ('Shell',)),
            ("labia", ('Majora_L', 'Majora_R', 'Minora_L', 'Minora_R'),
             ('Shell', 'Cylinder'))):
        lo = float('inf')
        use = [trees[p] for p in parts if p in trees]
        for n in names:
            ob = bpy.data.objects.get(n)
            if not ob:
                continue
            ev = ob.evaluated_get(dg)
            me = ev.to_mesh()
            mw = ob.matrix_world
            use_shift = shift if label != 'labia' else mathutils.Vector()
            for i in range(0, len(me.vertices), step):
                p = (mw @ me.vertices[i].co) + use_shift
                for t in use:
                    hit = t.find_nearest(p)
                    if hit[3] is not None and hit[3] < lo:
                        lo = hit[3]
            ev.to_mesh_clear()
        out.append("%s %.2f mm" % (label, lo) if lo < 1e8
                   else "%s -" % label)
    if sw > 0.001:
        out.append("re-registered %.2f mm" % shift.length)
    return " | ".join(out)


# --------------------------------------------------------------- panel

class STAGE10_PT_show(bpy.types.Panel):
    bl_label = "Show"
    bl_idname = "STAGE10_PT_show"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Stage 10"

    def draw(self, context):
        scn = context.scene
        col = self.layout.column(align=True)
        for name, label in PARTS:
            if bpy.data.collections.get(name):
                col.prop(scn, "stage10_show_" + name.replace(' ', '_'),
                         text=label, toggle=True)
        lay = self.layout
        lay.separator()
        lay.label(text="Cup parts")
        # They are nested - Cylinder inside Chamber inside Shell - so
        # switching one off on its own often changes nothing you can
        # see. "Only" solves that in one click, and Clear cup in the
        # View panel lets you see all three at once.
        for n in CUP_PARTS:
            if not bpy.data.objects.get(n):
                continue
            row = lay.row(align=True)
            row.prop(scn, "stage10_part_" + n, text=n, toggle=True)
            row.operator("stage10.solo_cup", text="Only").part = n
        lay.operator("stage10.solo_cup", text="All three").part = ""


class STAGE10_PT_state(bpy.types.Panel):
    bl_label = "State"
    bl_idname = "STAGE10_PT_state"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Stage 10"

    def draw(self, context):
        lay, scn = self.layout, context.scene
        lay.prop(scn, "stage10_swell", text="Engorged", slider=True)
        row = lay.row(align=True)
        row.operator("stage10.set_swell", text="Rest").value = 0.0
        row.operator("stage10.set_swell", text="Full").value = 1.0
        lay.separator()
        lay.label(text="One group at a time")
        col = lay.column(align=True)
        col.prop(scn, "stage10_swell_erectile", text="Erectile", slider=True)
        col.prop(scn, "stage10_swell_labia", text="Labia", slider=True)

        lay.separator()
        lay.label(text="Vacuum: how far the body is drawn in")
        lay.prop(scn, "stage10_draw_in", text="Draw-in")
        rungs = _ladder()
        if rungs:
            row = lay.row(align=True)
            for mm, _k in rungs:
                row.operator("stage10.set_draw_in",
                             text=("Full" if mm >= FULL_AT else "%g" % mm)
                             ).value = mm
            lay.label(text="%d depths solved, not scaled" % len(rungs))


class STAGE10_PT_hood(bpy.types.Panel):
    bl_label = "Hood"
    bl_idname = "STAGE10_PT_hood"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Stage 10"

    def draw(self, context):
        lay, scn = self.layout, context.scene
        lay.prop(scn, "stage10_hood_auto", text="Follow the vacuum")
        col = lay.column()
        col.enabled = not scn.stage10_hood_auto
        col.prop(scn, "stage10_hood", text="Retracted", slider=True)
        row = col.row(align=True)
        row.operator("stage10.set_hood", text="Covered").value = 0.0
        row.operator("stage10.set_hood", text="Starting").value = 0.4
        row.operator("stage10.set_hood", text="Clear").value = 1.0
        lay.separator()
        if scn.stage10_hood_auto:
            lay.label(text="Retracting with the cylinder")
        else:
            lay.label(text="Held by hand", icon='ERROR')
            lay.label(text="can reach states the body cannot")
        lay.label(text="%d retractions solved, not scaled"
                       % (len(HOOD_RUNGS) - 1))


class STAGE10_PT_fit(bpy.types.Panel):
    bl_label = "Fit"
    bl_idname = "STAGE10_PT_fit"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Stage 10"

    def draw(self, context):
        lay, scn = self.layout, context.scene
        col = lay.column(align=True)
        for k, (label, _lo, _hi, _why) in RANGES.items():
            col.prop(scn, "stage10_" + k, text=label)
        lay.operator("stage10.reset_pose", text="Back to the seated pose")
        if moved(scn):
            box = lay.box()
            box.label(text="Moved off the built pose", icon='ERROR')
            box.label(text="The skin was draped to where")
            box.label(text="the cup WAS. Rebuild to re-drape.")


class STAGE10_PT_measure(bpy.types.Panel):
    bl_label = "Measure"
    bl_idname = "STAGE10_PT_measure"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Stage 10"

    def draw(self, context):
        lay, scn = self.layout, context.scene
        lay.operator("stage10.measure", text="Nearest approach", icon='DRIVER')
        txt = scn.get('stage10_measured', '')
        if txt:
            box = lay.box()
            for piece in txt.split(" | "):
                box.label(text=piece)
        lay.label(text="Labia are compliant: not a verdict")
        lay.label(text="Through-wall: check_fit.py")


class STAGE10_PT_view(bpy.types.Panel):
    bl_label = "View"
    bl_idname = "STAGE10_PT_view"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Stage 10"

    def draw(self, context):
        lay, scn = self.layout, context.scene
        col = lay.column(align=True)
        col.prop(scn, "stage10_clear_cup", text="Clear cup", toggle=True)
        col.prop(scn, "stage10_ghost_skin", text="Ghost the skin",
                 toggle=True)
        col.prop(scn, "stage10_xray", text="X-ray", toggle=True)
        lay.separator()
        lay.prop(scn, "stage10_cutaway", text="Cutaway", toggle=True)
        if scn.stage10_cutaway:
            lay.prop(scn, "stage10_cut_at", text="Cut at")


# ------------------------------------------------------------ operators

class STAGE10_OT_set_swell(bpy.types.Operator):
    bl_idname = "stage10.set_swell"
    bl_label = "Set engorgement"
    value: bpy.props.FloatProperty(default=0.0)

    def execute(self, context):
        context.scene.stage10_swell = self.value
        return {'FINISHED'}


class STAGE10_OT_set_hood(bpy.types.Operator):
    bl_idname = "stage10.set_hood"
    bl_label = "Hood retraction"
    value: bpy.props.FloatProperty(default=0.0)

    def execute(self, context):
        # A named state is a decision, so it takes the hood off follow
        # mode. Otherwise the next touch of the engorgement slider
        # would quietly undo the button that was just pressed.
        context.scene.stage10_hood_auto = False
        context.scene.stage10_hood = self.value
        return {'FINISHED'}


class STAGE10_OT_set_draw_in(bpy.types.Operator):
    bl_idname = "stage10.set_draw_in"
    bl_label = "Draw-in depth"
    value: bpy.props.FloatProperty(default=0.0)

    def execute(self, context):
        context.scene.stage10_draw_in = self.value
        return {'FINISHED'}


class STAGE10_OT_solo_cup(bpy.types.Operator):
    """Show one cup part on its own - or, with no part, all three.

    The parts are nested: Cylinder inside Chamber inside Shell. Hiding
    Chamber while Shell is still drawn changes nothing visible, which
    makes a working toggle look broken."""
    bl_idname = "stage10.solo_cup"
    bl_label = "Only this cup part"
    part: bpy.props.StringProperty(default="")

    def execute(self, context):
        for n in CUP_PARTS:
            ob = bpy.data.objects.get(n)
            if not ob:
                continue
            shown = (self.part == "") or (n == self.part)
            ob.hide_viewport = not shown
            ob.hide_render = not shown
        return {'FINISHED'}


class STAGE10_OT_reset_pose(bpy.types.Operator):
    bl_idname = "stage10.reset_pose"
    bl_label = "Back to the seated pose"

    def execute(self, context):
        for k, v in SEATED.items():
            if k in RANGES:
                setattr(context.scene, "stage10_" + k, float(v))
        return {'FINISHED'}


class STAGE10_OT_measure(bpy.types.Operator):
    bl_idname = "stage10.measure"
    bl_label = "Nearest approach"

    def execute(self, context):
        context.scene['stage10_measured'] = measure(context.scene)
        return {'FINISHED'}


CLASSES = (STAGE10_PT_show, STAGE10_PT_state, STAGE10_PT_hood, STAGE10_PT_fit,
           STAGE10_PT_measure, STAGE10_PT_view,
           STAGE10_OT_set_swell, STAGE10_OT_set_draw_in, STAGE10_OT_set_hood,
           STAGE10_OT_solo_cup,
           STAGE10_OT_reset_pose, STAGE10_OT_measure)


def register():
    S = bpy.types.Scene
    for name, _ in PARTS:
        g, s = _make_toggle(name)
        setattr(S, "stage10_show_" + name.replace(' ', '_'),
                bpy.props.BoolProperty(name=name, get=g, set=s))
    for n in CUP_PARTS:
        g, s = _make_obj_toggle(n)
        setattr(S, "stage10_part_" + n,
                bpy.props.BoolProperty(name=n, get=g, set=s))

    S.stage10_swell = bpy.props.FloatProperty(
        name="Engorged", min=0.0, max=1.0, default=0.0,
        get=_get_swell, set=_set_swell)
    S.stage10_hood = bpy.props.FloatProperty(
        name="Hood", min=0.0, max=1.0, default=0.0,
        description=("How far the prepuce is drawn back off the glans. "
                     "0 is at rest, covered. 1 is fully retracted. "
                     "With Follow off you can hold the hood forward on a "
                     "fully engorged glans - the body does not reach that "
                     "state, and the glans will cross the hood there"),
        get=_get_hood, set=_set_hood)
    S.stage10_hood_auto = bpy.props.BoolProperty(
        name="Follow the vacuum", default=True,
        description=("Retract the hood as the clitoris engorges and the "
                     "cylinder pulls, which is what the body does. Turn "
                     "it off to place the hood by hand"),
        get=_get_hood_auto, set=_set_hood_auto)

    for key in GROUPS:
        g, s = _make_group_swell(key)
        setattr(S, "stage10_swell_" + key, bpy.props.FloatProperty(
            name=key, min=0.0, max=1.0, default=0.0, get=g, set=s))

    for k, (label, lo, hi, why) in RANGES.items():
        g, s = _set_pose(k)
        setattr(S, "stage10_" + k, bpy.props.FloatProperty(
            name=label, description=why, min=lo, max=hi,
            default=float(SEATED[k]), get=g, set=s))

    S.stage10_draw_in = bpy.props.FloatProperty(
        name="Draw-in", min=0.0, max=FULL_AT, default=0.0,
        description="how far the vacuum draws the body into the cup, mm",
        get=_get_draw_in, set=_set_draw_in)
    S.stage10_clear_cup = bpy.props.BoolProperty(
        name="Clear cup", get=lambda s: s.get('stage10_clear_cup', False),
        set=_set_clear_cup)
    S.stage10_ghost_skin = bpy.props.BoolProperty(
        name="Ghost the skin",
        get=lambda s: s.get('stage10_ghost_skin', False), set=_set_ghost_skin)
    S.stage10_xray = bpy.props.BoolProperty(
        name="X-ray", get=lambda s: s.get('stage10_xray', False),
        set=_set_xray)
    S.stage10_cutaway = bpy.props.BoolProperty(
        name="Cutaway", get=lambda s: s.get('stage10_cutaway', False),
        set=_set_cutaway)
    S.stage10_cut_at = bpy.props.FloatProperty(
        name="Cut at", min=-60.0, max=60.0, default=0.0,
        get=lambda s: s.get('stage10_cut_at', 0.0), set=_set_cut_at)

    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
    S = bpy.types.Scene
    for name, _ in PARTS:
        delattr(S, "stage10_show_" + name.replace(' ', '_'))
    for n in CUP_PARTS:
        delattr(S, "stage10_part_" + n)
    for k in list(RANGES) + ["swell"] + ["swell_" + g for g in GROUPS] + \
            ["clear_cup", "ghost_skin", "xray", "cutaway", "cut_at",
             "draw_in", "hood", "hood_auto"]:
        if hasattr(S, "stage10_" + k):
            delattr(S, "stage10_" + k)


if __name__ == "__main__":
    register()
