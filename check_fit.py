#!/usr/bin/env python3
"""check_fit.py - the clearance check, in Blender.

    blender -b stage10.blend -P check_fit.py

The same test stage10.html runs on its "Check fit in both states"
button, by the same definitions, so the two can be compared:

  INTAKE    the glans and shaft are drawn INTO the bore, so they are
            measured against Cylinder and Chamber
  ENVELOPE  the crura and bulbs stay OUTSIDE the bore, under the
            shell, so they are measured against Shell

  nearest   distance from each sample to the nearest cup surface
  seated    closer than 1.5 mm, or pressed into the material
  through   on the far side of a wall. Depth-into-material cannot see
            this - it caps at half the wall thickness, so tissue that
            punches clean through reads as outside again. Crossings are
            counted along the segment from a seed point known to be in
            the cavity instead; an odd number means the sample escaped.
            Counted from THREE seeds and decided by majority, the same
            way the page makes its parity test robust: a single ray
            that clips an edge or a shared vertex counts a crossing
            twice, and one such fluke in 4574 samples was reporting
            tissue through the shell that a second seed could not
            find.

RE-REGISTRATION. The page re-places the complex on the bore in each
state before measuring, because the alignment is derived from where the
glans currently is. Its view does not do this, and neither does the
Blender model - so the engorged samples are shifted here by the
difference between the two registrations, which is what the page is
measuring. Without it the engorged shape is measured through the
resting alignment and the answer is wrong in a way that looks
plausible: 52 samples through the bore wall that are not really there.

The labia are NOT measured, exactly as in the page: soft tissue is
compliant and a rigid check would report hundreds of samples through
the shell - true geometrically, meaningless physically.

Sampling is every 11th vertex, as the page does, but the Blender meshes
are welded and capped so the 11th vertex is not the same vertex. The
counts are therefore close, not identical; the minimum clearance is the
number to compare.
"""

import os
import sys

import numpy as np
import bpy
import mathutils
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                'stage10'))
from place import cup_matrix, complex_matrix          # noqa: E402
from state import set_state                          # noqa: E402

STEP = 11
SEATED_MM = 1.5
DIRS = [mathutils.Vector(v) for v in
        ((0.577, 0.577, 0.577), (-0.577, 0.577, -0.577), (0.577, -0.577, 0.577))]
INTAKE = ['Glans', 'Body']
ENVELOPE = ['Crus_L', 'Crus_R', 'Bulb_L', 'Bulb_R']


def set_swell(v):
    # One shared setter - see stage10/state.py. Setting the 'engorged'
    # key alone would measure the body fully swollen with its hood
    # still forward, and report that clearance as if the cup had to
    # accommodate it.
    set_state(v)


def world_mesh(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    v = [ob.matrix_world @ x.co for x in me.vertices]
    f = [tuple(p.vertices) for p in me.polygons]
    ev.to_mesh_clear()
    return v, f


def bvh(ob):
    v, f = world_mesh(ob)
    return BVHTree.FromPolygons(v, f, all_triangles=False, epsilon=0.0)


def crossings(trees, origin, direction, limit):
    """How many times a segment crosses the cup's walls."""
    n = 0
    for t in trees:
        d = 0.0
        while d < limit:
            hit = t.ray_cast(origin + direction * (d + 1e-4), direction,
                             limit - d)
            if hit[0] is None:
                break
            d += hit[3] + 1e-4
            if d <= limit:
                n += 1
    return n


def inside_solid(trees, p):
    """Parity per part, majority of three directions - as the page does.
    Parity across the union of parts is not valid; each STL part is a
    watertight solid on its own."""
    for t in trees:
        votes = 0
        for d in DIRS:
            if crossings([t], p, d, 1e5) % 2 == 1:
                votes += 1
        if votes >= 2:
            return True
    return False


CUP_M = cup_matrix()
SHIFT = mathutils.Vector(
    (complex_matrix(CUP_M, 1)[:3, 3] - complex_matrix(CUP_M, 0)[:3, 3]).tolist())


def escaped(trees, seeds, p):
    votes = 0
    for sd in seeds:
        seg = p - sd
        L = seg.length
        if L < 1e-6:
            continue
        if crossings(trees, sd, seg / L, L) % 2 == 1:
            votes += 1
    return votes > len(seeds) // 2


def measure(names, part_names, seeds, shift=None):
    trees = [bvh(bpy.data.objects[n]) for n in part_names]
    lo = float('inf')
    seated = through = total = 0
    for n in names:
        v, _f = world_mesh(bpy.data.objects[n])
        if shift is not None:
            v = [q + shift for q in v]
        for p in v[::STEP]:
            total += 1
            if escaped(trees, seeds, p):
                through += 1
                continue
            if inside_solid(trees, p):
                seated += 1
                continue
            d = min(t.find_nearest(p)[3] for t in trees)
            lo = min(lo, d)
            if d < SEATED_MM:
                seated += 1
    return total, lo, seated, through


cyl = bpy.data.objects['Cylinder']
# Three points known to be in the cavity, not one.
seeds = [cyl.matrix_world @ mathutils.Vector(v) for v in
         ((0.0, 93.0, 22.0), (0.0, 93.0, 30.0), (2.0, 91.0, 26.0))]

for state, sw in (('rest', 0.0), ('engorged', 1.0)):
    set_swell(sw)
    shift = SHIFT if sw else None
    print('--- %s ---%s' % (state,
          '  (re-registered on the bore: %.2f mm)' % SHIFT.length if sw else ''))
    t, lo, se, th = measure(INTAKE, ['Cylinder', 'Chamber'], seeds, shift)
    print('  intake   (glans + shaft vs bore) : %4d samples,'
          ' nearest wall %6.2f mm, %3d seated, %d through' % (t, lo, se, th))
    t, lo, se, th = measure(ENVELOPE, ['Shell'], seeds, shift)
    print('  envelope (crura + bulbs vs shell): %4d samples,'
          ' nearest wall %6.2f mm, %3d seated, %d through' % (t, lo, se, th))

# how much of the glans and shaft is actually in the bore
set_swell(0.0)
bb = [cyl.matrix_world @ mathutils.Vector(c) for c in cyl.bound_box]
bb = np.array(bb)
lo_b, hi_b = bb.min(axis=0), bb.max(axis=0)
for state, sw in (('rest', 0.0), ('engorged', 1.0)):
    set_swell(sw)
    n = inb = 0
    for name in INTAKE:
        v, _f = world_mesh(bpy.data.objects[name])
        if sw:
            v = [q + SHIFT for q in v]
        for p in v[::STEP]:
            n += 1
            q = np.array(p)
            if np.all(q >= lo_b) and np.all(q <= hi_b):
                inb += 1
    print('  drawn into the bore, %-8s: %.0f%%' % (state, 100.0 * inb / n))
