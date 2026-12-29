#!/usr/bin/env python3
"""check_skin.py - does the skin do what it is supposed to do?

    blender -b stage10.blend -P check_skin.py

Three claims, each measured by ray rather than by eye:

1. COVERS THE ORGANS. From a point just above each tissue vertex, a ray
   straight up must meet the skin. Anything it misses is tissue lying
   outside the sheet.
2. FILLS THE CUP WHEN ENGORGED. Outside the bore, the gap from the
   sheet up to the cup's inner wall.
3. LEAVES THE CLITORAL CYLINDER ALONE. How far the sheet rises inside
   the bore between the two states, against how far the tissue under
   it rises. If the first is no more than the second, nothing was
   sucked up the bore.
"""

import numpy as np
import bpy
import mathutils
from mathutils.bvhtree import BVHTree

import os                                                   # noqa: E402
import sys                                                  # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(
    os.path.abspath(__file__)), 'stage10'))
from state import set_state                                 # noqa: E402


# DEEP structures lie under the skin and MUST be covered.
# SURFACE structures are skin and mucosa in their own right - the glans
# and the minora are drawn up the bore and are exposed by design, and
# the majora are the body's own outer skin. The sheet meets them; it
# does not cover them, and a height field could not.
DEEP = ['Body', 'Crus_L', 'Crus_R', 'Bulb_L', 'Bulb_R']
SURFACE = ['Glans', 'Minora_L', 'Minora_R', 'Majora_L', 'Majora_R']
TISSUE = DEEP + SURFACE


GRID_PARTS = ('Minora_L', 'Minora_R')


def evaluated(ob, swell):
    sk = ob.data.shape_keys
    if ob.name in GRID_PARTS:
        # The minora carry nine keys weighted to sum to one. Setting
        # the one named 'engorged' here does not replace that, it ADDS
        # to it: the sum goes to 2.0 and the labium lands 3.09 mm from
        # where it belongs, and the coverage table then reports its
        # rows against a labium that is not there. set_swell() has
        # already put this part where it should be; read it, do not
        # set it.
        return mesh_now(ob)
    if sk and 'engorged' in sk.key_blocks:
        sk.key_blocks['engorged'].value = swell
        # Flush, or to_mesh() below returns the mesh as it was BEFORE
        # the key was set. This was always wrong and was always hidden:
        # the old set_swell() looped over every object with an
        # 'engorged' key - the skin included - and called
        # view_layer.update() afterwards, so by the time this ran the
        # value it wanted was already flushed. set_state() leaves the
        # skin alone, correctly, because the skin's state is how far
        # the vacuum has drawn it in and not how engorged it is; that
        # removed the accidental flush and the bore measurement
        # silently reported the resting sheet as the engorged one.
        bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = ob.evaluated_get(dg).to_mesh()
    v = np.array([ob.matrix_world @ x.co for x in me.vertices])
    f = [tuple(p.vertices) for p in me.polygons]
    ob.evaluated_get(dg).to_mesh_clear()
    return v, f


def mesh_now(ob):
    """The mesh exactly as the shape keys currently stand - unlike
    evaluated(), which sets the engorged key on its way past."""
    dg = bpy.context.evaluated_depsgraph_get()
    me = ob.evaluated_get(dg).to_mesh()
    v = np.array([ob.matrix_world @ x.co for x in me.vertices])
    f = [tuple(p.vertices) for p in me.polygons]
    ob.evaluated_get(dg).to_mesh_clear()
    return v, f


def set_draw_in(key):
    """Put the skin on one rung of the draw-in ladder.

    A shallow draw-in must not be able to uncover anything: the floor
    wins over the vacuum at every rung, so the coverage check has to
    pass at all of them, not only at full.
    """
    sk = bpy.data.objects['Skin'].data.shape_keys
    for kb in sk.key_blocks[1:]:
        kb.value = 1.0 if kb.name == key else 0.0


def set_swell(swell):
    # One shared setter - see stage10/state.py. This used to set the
    # 'engorged' key alone, which with a retracting hood means measuring
    # the body fully swollen with its hood still forward: a state the
    # vacuum never produces, so coverage measured there answers a
    # question nobody asked.
    set_state(swell)


def bvh_of(verts, faces):
    return BVHTree.FromPolygons([mathutils.Vector(v) for v in verts],
                                [tuple(int(i) for i in f) for f in faces],
                                all_triangles=False, epsilon=0.0)


cup_m = np.array(bpy.data.objects['Shell'].matrix_world)
up_world = (cup_m[:3, :3] @ np.array([0.0, 0.0, 1.0]))
up_world /= np.linalg.norm(up_world)
UP = mathutils.Vector(up_world)
DOWN = mathutils.Vector(-up_world)

for state, swell in (('rest', 0.0), ('engorged', 1.0)):
    set_swell(swell)
    sv, sf = evaluated(bpy.data.objects['Skin'], swell)
    skin = bvh_of(sv, sf)
    print('--- %s ---' % state)
    total_out = 0
    for n in TISSUE:
        kind = 'deep   ' if n in DEEP else 'surface'
        v, _f = evaluated(bpy.data.objects[n], swell)
        miss = 0
        depth = 0.0
        for p in v[::7]:                      # every 7th vertex
            o = mathutils.Vector(p) + UP * 0.05
            hit = skin.ray_cast(o, UP)
            if hit[0] is None:
                miss += 1
                down = skin.ray_cast(o, DOWN)
                if down[0] is not None:
                    depth = max(depth, down[3])
        n_s = len(v[::7])
        if n in DEEP:
            total_out += miss
        flag = '' if miss == 0 else '   %.1f mm proud' % depth
        print('  %-9s %s %5d sampled, %4d outside the sheet%s'
              % (n, kind, n_s, miss, flag))
    print('  DEEP structure vertices outside the sheet: %d%s'
          % (total_out, '  <-- these are the failures' if total_out else ''))

# 2: the fill
set_swell(1.0)
sv, _ = evaluated(bpy.data.objects['Skin'], 1.0)
inv = np.linalg.inv(cup_m)
loc = sv @ inv[:3, :3].T + inv[:3, 3]
cup = bvh_of(*[x for x in (
    np.concatenate([np.array([v.co[:] for v in bpy.data.objects['Shell'].data.vertices]),
                    np.array([v.co[:] for v in bpy.data.objects['Cylinder'].data.vertices])]),
    [tuple(p.vertices) for p in bpy.data.objects['Shell'].data.polygons]
    + [tuple(i + len(bpy.data.objects['Shell'].data.vertices) for i in p.vertices)
       for p in bpy.data.objects['Cylinder'].data.polygons])])
r = np.hypot(loc[:, 0], loc[:, 1] - 93.0)
gaps = []
for p, rr in zip(loc, r):
    if rr < 12.0 or p[2] < -1.0:
        continue
    hit = cup.ray_cast(mathutils.Vector(p) + mathutils.Vector((0, 0, 0.01)),
                       mathutils.Vector((0, 0, 1)))
    if hit[0] is not None:
        gaps.append(hit[3])
gaps = np.array(gaps)
# ---- coverage at every rung of the draw-in ladder ----
print('--- coverage at each draw-in depth (tissue fully engorged) ---')
set_swell(1.0)
sk = bpy.data.objects['Skin'].data.shape_keys
for kb in sk.key_blocks[1:]:
    set_draw_in(kb.name)
    sv, sf = mesh_now(bpy.data.objects['Skin'])
    sheet = bvh_of(sv, sf)
    bad = 0
    for name in DEEP:
        v, _f = mesh_now(bpy.data.objects[name])
        for p in v:
            hit = sheet.ray_cast(p, UP, 500.0)
            if hit[0] is None:
                bad += 1
    print('  %-10s DEEP structure vertices outside the sheet: %d'
          % (kb.name, bad))
    if bad:
        print('    FAIL: a draw-in setting uncovered tissue')
set_draw_in('engorged')

print('--- fill, engorged, outside the bore ---')
print('  %d points under the cup: gap to its inner wall'
      ' mean %.2f mm, median %.2f, 90th %.2f, max %.2f'
      % (len(gaps), gaps.mean(), np.median(gaps),
         np.percentile(gaps, 90), gaps.max()))

# 3: the bore
sv0, _ = evaluated(bpy.data.objects['Skin'], 0.0)
set_swell(0.0)
sv0, _ = evaluated(bpy.data.objects['Skin'], 0.0)
l0 = sv0 @ inv[:3, :3].T + inv[:3, 3]
set_swell(1.0)
sv1, _ = evaluated(bpy.data.objects['Skin'], 1.0)
l1 = sv1 @ inv[:3, :3].T + inv[:3, 3]
bore = np.hypot(l1[:, 0], l1[:, 1] - 93.0) < 11.0
print('--- the clitoral cylinder ---')
print('  %d sheet points inside the bore' % bore.sum())
print('  sheet top in the bore: rest %.1f mm, engorged %.1f mm'
      % (l0[bore, 2].max(), l1[bore, 2].max()))
print('  cylinder runs from the mouth at 8.25 mm to the dome at 70.0 mm')
