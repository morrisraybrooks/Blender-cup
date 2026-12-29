#!/usr/bin/env python3
"""check_hood.py - the retracting hood, and the glans under it.

    blender -b stage10.blend -P check_hood.py

The hood is the one part of this model that MOVES relative to the part
it covers, so almost everything that can go wrong here is something
that looks right in a render: a hood that drags the labium with it, a
blend that lands between the wrong pair of solved shapes, a gap that is
positive on one side and negative on the other because the two
prepuces carry different noise seeds.

None of that is judged by eye here.
"""

import json
import os
import sys

import numpy as np
import bpy
import mathutils
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'stage10'))
sys.path.insert(0, HERE)

from anatomy import RETRACTIONS, ENGORGEMENTS, key_name      # noqa: E402
from state import set_state, corner_weights                 # noqa: E402
from place import cup_matrix, complex_matrix                # noqa: E402

fails = []


def check(cond, msg):
    if not cond:
        fails.append(msg)


def keyblocks(name='Minora_L'):
    ob = bpy.data.objects[name]
    return ob.data.shape_keys.key_blocks if ob.data.shape_keys else []


def key_verts(obname, keyname):
    kb = keyblocks(obname)
    return np.array([list(v.co) for v in kb[keyname].data])


# ---- the grid exists, and is named the way everything else expects ----
want = [key_name(e, r) for e in ENGORGEMENTS for r in RETRACTIONS]
want = [w for w in want if w]
for side in ('Minora_L', 'Minora_R'):
    got = [kb.name for kb in keyblocks(side)[1:]]
    check(got == want, '%s keys are %s, wanted %s' % (side, got, want))
print('minora shape keys: %s' % ', '.join(want))

# ---- the two states the rest of the project already relies on ----
# The basis and the 'engorged' key must still be the page's shapes, or
# every other check in this project has been quietly re-based.
try:
    from io_scene_gltf2.blender.imp.gltf2_blender_gltf import BlenderGlTF  # noqa
    HAVE_GLTF = True
except Exception:                                            # noqa: BLE001
    HAVE_GLTF = False

for side in ('Minora_L', 'Minora_R'):
    ob = bpy.data.objects[side]
    basis = np.array([list(v.co) for v in keyblocks(side)[0].data])
    mesh = np.array([list(v.co) for v in ob.data.vertices])
    check(np.abs(basis - mesh).max() < 1e-6,
          '%s basis has drifted from the mesh' % side)

# ---- retraction moved the hood and nothing else ----
#
# The EXACT pin - posterior stations displaced by 0.00e+00 mm - is
# proved on the raw sweep in check_retract.py, before the seam weld
# renumbers the vertices. Here, after welding, the test is
# containment: only a minority of the mesh may move at all, and what
# moves has to be the hood.
#
# The prepuce is the first third of the sweep, so anything much past a
# third of the vertices moving means retraction is dragging the
# labium, whatever the render looks like.
HEAD = 1.0 / 3.0
for side in ('Minora_L', 'Minora_R'):
    base = key_verts(side, 'engorged')
    n = len(base)
    prev_frac = -1.0
    for r in RETRACTIONS[1:]:
        v = key_verts(side, key_name(1.0, r))
        d = np.linalg.norm(v - base, axis=1)
        frac = float((d > 0.01).sum()) / n
        check(frac <= HEAD + 0.07,
              '%s at r=%g moved %.1f%% of the labium; the hood is %.0f%%'
              % (side, r, 100 * frac, 100 * HEAD))
        check(frac >= prev_frac - 1e-9,
              '%s moving region shrank between rungs' % side)
        prev_frac = frac
    v1 = key_verts(side, key_name(1.0, 1.0))
    d1 = np.linalg.norm(v1 - base, axis=1)
    print('%s: %.1f%% of vertices move, the rest by 0; furthest %.2f mm'
          % (side, 100.0 * (d1 > 0.01).sum() / n, float(d1.max())))
    check(float(d1.max()) > 1.0, '%s free margin did not move' % side)

# Retraction must be the same on both sides. The two labia are
# mirrored but carry different noise seeds, so they are NOT identical
# meshes and a one-sided bug would not show up in either side alone.
#
# Measured on the mean travel and the count, not the maximum: the
# furthest-travelling vertex is whichever one the ruffle noise happens
# to push out hardest, and it differed by 1.35 mm between sides on a
# build whose retraction was identical - same 3841 vertices moving,
# means 0.22 mm apart. Gating on the max would have failed a correct
# build every time the seed changed.
stats = {}
for side in ('Minora_L', 'Minora_R'):
    d = np.linalg.norm(key_verts(side, key_name(1.0, 1.0))
                       - key_verts(side, 'engorged'), axis=1)
    m = d > 0.01
    stats[side] = (int(m.sum()), float(d[m].mean()), float(d.max()))
(nl, ml, xl), (nr, mr, xr) = stats['Minora_L'], stats['Minora_R']
print('retraction travel: left %d verts mean %.2f max %.2f mm'
      ' | right %d verts mean %.2f max %.2f mm'
      % (nl, ml, xl, nr, mr, xr))
check(nl == nr,
      'the two sides retract over different amounts of tissue: %d vs %d'
      % (nl, nr))
check(abs(ml - mr) < 0.5,
      'the two sides retract differently: mean %.2f vs %.2f mm' % (ml, mr))

# ---- the blend between rungs ----
#
# Nine additive shape keys is the shape of a silent failure. Set them
# all to 1 and the labium flies 40 mm off; every check still "passes"
# because nothing asserts on the total. So the weights are asserted
# directly, and they are asserted to SUM TO ONE - a sum of 0.9999
# scales the whole labium toward the origin and looks like nothing.
for e in (0.0, 0.3, 0.5, 1.0):
    for r in (0.0, 0.1, 0.25, 0.6, 0.75, 1.0):
        w = corner_weights(e, r)
        tot = sum(w.values())
        check(abs(tot - 1.0) < 1e-9,
              'weights at (%g, %g) sum to %.12f' % (e, r, tot))
        check(all(v >= -1e-12 for v in w.values()),
              'negative weight at (%g, %g): %s' % (e, r, w))
        for k in w:
            check(k is None or k in [key_name(a, b) for a in ENGORGEMENTS
                                     for b in RETRACTIONS],
                  'weights name a key that does not exist: %s' % k)

check(corner_weights(1.0, 0.0) == {'engorged': 1.0},
      'full engorgement, hood forward is not the plain engorged key: %s'
      % corner_weights(1.0, 0.0))
check(corner_weights(0.0, 0.0) == {None: 1.0},
      'rest is not the basis alone: %s' % corner_weights(0.0, 0.0))

# Review Focus 4: between rungs at full engorgement - the far corner is
# the one most likely to be mis-indexed.
w = corner_weights(1.0, 0.6)
live = set(k for k, v in w.items() if v > 1e-12)
check(live == {'engorged hood 0.5', 'engorged hood 0.75'},
      'r=0.6 at full engorgement blends %s' % sorted(live, key=str))

# And it has to actually land there in the scene, between the two
# solved shapes rather than past either.
lo = key_verts('Minora_L', 'engorged hood 0.5')
hi = key_verts('Minora_L', 'engorged hood 0.75')
set_state(1.0, 0.6)
ob = bpy.data.objects['Minora_L']
got = np.array([list(v.co) for v in ob.evaluated_get(
    bpy.context.evaluated_depsgraph_get()).data.vertices])
span = np.linalg.norm(hi - lo, axis=1)
off = (np.linalg.norm(got - lo, axis=1) + np.linalg.norm(got - hi, axis=1)
       - span)
check(float(np.abs(off).max()) < 1e-3,
      'r=0.6 does not lie between its two rungs; off by %.4f mm'
      % float(np.abs(off).max()))
print('r=0.6 at full engorgement lies between its rungs within %.1e mm'
      % float(np.abs(off).max()))
set_state(0.0, 0.0)

# ---- the glans is shaped like a glans ----
#
# The page's glans is a 4.0 x 4.0 x 4.8 ellipsoid: longer than it is
# wide, which is a bullet. The real one is the opposite - broader than
# long, blunt, slightly flattened front to back.
set_state(0.0, 0.0)
g = bpy.data.objects['Glans']
co = np.array([list(v.co) for v in g.data.vertices])
M = np.array(g.matrix_world)[:3, :3]
# Measure in the glans's OWN frame, not the world's: the complex is
# rotated into the cup, so world extents mix the axes.
loc = co @ np.linalg.inv(M).T if abs(np.linalg.det(M)) > 1e-9 else co
w, h, L = (loc.max(axis=0) - loc.min(axis=0))
print('glans in its own frame: %.2f wide, %.2f front-to-back, %.2f long'
      % (w, h, L))
check(w > L, 'the glans is longer (%.2f) than it is wide (%.2f): a bullet'
      % (L, w))
check(h < w, 'the glans is not flattened front to back: %.2f vs %.2f'
      % (h, w))

# Reshaping the glans must NOT re-register the complex. place.py reads
# centre, pivot and pivotErect - never the semi-axes - so this holds by
# construction, and it is asserted because an accidental edit to
# centre would move all ten parts at once and look like a modelling
# choice.
cup_m = np.array(cup_matrix()).tolist()
cx_m = np.array(complex_matrix(cup_matrix())).tolist()
ref = os.path.join(HERE, 'registration.json')
if os.path.exists(ref):
    z = json.load(open(ref))
    dc = float(np.abs(np.array(cup_m) - np.array(z['cup'])).max())
    dx = float(np.abs(np.array(cx_m) - np.array(z['complex'])).max())
    print('registration unchanged: cup %.2e mm, complex %.2e mm' % (dc, dx))
    check(dc < 1e-9, 'the cup matrix moved by %.3e mm' % dc)
    check(dx < 1e-9, 'the complex re-registered by %.3e mm' % dx)
else:
    # Tracked in git, NOT in the git-ignored scratch workspace: a
    # baseline that git clean can delete is a baseline that silently
    # re-records itself as whatever the broken build produced.
    json.dump({'cup': cup_m, 'complex': cx_m,
               'note': 'Registration of the complex in the cup, recorded '
                       'before the glans was reshaped. place.py reads '
                       'centre, pivot and pivotErect - never the '
                       'semi-axes - so reshaping must not move these. '
                       'If a change moves them, it has moved all ten '
                       'parts at once.'},
              open(ref, 'w'), indent=1)
    print('registration baseline recorded in registration.json')

# ---- does the hood cover the glans, and does it let go? ----
#
# Coverage is measured, not looked at: a ray from each glans vertex
# along its own normal, against the two minora together. "The hood" is
# the union of Minora_L and Minora_R - the prepuce is the first third
# of each, not a separate object.
def mesh_world(name):
    dg = bpy.context.evaluated_depsgraph_get()
    ob = bpy.data.objects[name]
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    M = ob.matrix_world
    vs = [M @ v.co for v in me.vertices]
    fs = [tuple(p.vertices) for p in me.polygons]
    ev.to_mesh_clear()
    return vs, fs


def hood_bvh():
    vs, fs = [], []
    for n in ('Minora_L', 'Minora_R'):
        v, f = mesh_world(n)
        off = len(vs)
        vs += v
        fs += [tuple(i + off for i in p) for p in f]
    return BVHTree.FromPolygons(vs, fs, all_triangles=False, epsilon=0.0)


def coverage(engorge, retract):
    """Fraction of the glans with hood over it, and the nearest gap."""
    set_state(engorge, retract)
    bvh = hood_bvh()
    dg = bpy.context.evaluated_depsgraph_get()
    g = bpy.data.objects['Glans']
    ev = g.evaluated_get(dg)
    me = ev.to_mesh()
    M = g.matrix_world
    N = M.to_3x3().inverted_safe().transposed()
    hit = 0
    n = 0
    gap = 1e9
    for v in me.vertices:
        p = M @ v.co
        d = (N @ v.normal).normalized()
        loc, _nor, _i, dist = bvh.ray_cast(p + d * 0.01, d, 30.0)
        n += 1
        if loc is not None:
            hit += 1
            gap = min(gap, dist + 0.01)
    ev.to_mesh_clear()
    return (float(hit) / max(n, 1), gap if gap < 1e8 else float('nan'))


cov_rest, gap_rest = coverage(0.0, 0.0)
cov_fwd, _ = coverage(1.0, 0.0)
cov_full, gap_full = coverage(1.0, 1.0)
print('glans covered by the hood: %.1f%% at rest, %.1f%% engorged with the'
      ' hood forward, %.1f%% fully retracted'
      % (100 * cov_rest, 100 * cov_fwd, 100 * cov_full))

# Coverage at rest is INHERITED, not chosen here. At r = 0 the minora
# are the page's own geometry to 5e-05 mm, so this figure is whatever
# the page always had; retraction did not reduce it. The gate is only
# that the hood is meaningfully there to retract.
check(cov_rest > 0.15,
      'the hood barely covers the glans at rest: %.1f%%' % (100 * cov_rest))

# How far the hood OVERSHOOTS the glans at rest.
#
# This is the number Morris spotted by eye: the page's resting prepuce
# ran 13.3 mm past the glans tip, more than the glans is long, so it
# read as a hood sticking out rather than a hood covering. A resting
# prepuce covers the glans and stops just past it.
set_state(0.0, 0.0)
cup_i = np.linalg.inv(np.array(cup_matrix()))


def _local(name):
    dg = bpy.context.evaluated_depsgraph_get()
    ob = bpy.data.objects[name]
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    v = np.array([list(ob.matrix_world @ x.co) for x in me.vertices])
    ev.to_mesh_clear()
    return v @ cup_i[:3, :3].T + cup_i[:3, 3]


gtop = _local('Glans')[:, 2].max()
over = {n: float(_local(n)[:, 2].max() - gtop)
        for n in ('Minora_L', 'Minora_R')}
print('hood overshoot past the glans at rest: %s mm'
      % {n: round(v, 1) for n, v in over.items()})
for n, v in over.items():
    check(v > 0.0,
          '%s does not reach the glans at rest (%.1f mm): it is not a '
          'hood any more' % (n, v))
    check(v < 6.0,
          '%s overshoots the glans by %.1f mm at rest; the glans is only '
          '8.6 mm long' % (n, v))

# It must LET GO. Not "reach zero": coverage bottoms out near 1% at
# every R_MAX tried, because those vertices face the posterior labium,
# which does not move and should not. Demanding zero would have been
# demanding that the labia minora cease to be beside the clitoris. So
# the test is that retraction removes nearly all of what it can.
shed = 1.0 - cov_full / max(cov_fwd, 1e-9)
print('retraction sheds %.1f%% of the hood over the glans' % (100 * shed))
check(cov_full < 0.02,
      'the hood still covers %.1f%% of the glans at full retraction'
      % (100 * cov_full))
check(shed > 0.90,
      'retraction only sheds %.1f%% of the covering hood' % (100 * shed))

# Monotonic: each rung must uncover at least as much as the last.
seq = [coverage(1.0, r)[0] for r in RETRACTIONS]
print('coverage by retraction: %s'
      % ' '.join('%.0f%%' % (100 * c) for c in seq))
check(all(b <= a + 1e-9 for a, b in zip(seq, seq[1:])),
      'retraction does not uncover monotonically: %s' % seq)

# ---- and no interpenetration where the body actually sits ----
#
# At r = 0 with the glans at rest the hood must lie OVER the glans, not
# through it. Checked per side: the two prepuces carry different noise
# seeds, so a gap that is positive on the left can be negative on the
# right, and the union would hide it (Review Focus 5).
DIRS = [mathutils.Vector(d) for d in
        ((1.0, 0.13, 0.07), (0.11, 1.0, 0.09), (0.05, 0.08, 1.0))]
for _d in DIRS:
    _d.normalize()


def _pierces(bvh, p, d, limit=1e5):
    """How many times a ray from p crosses the surface."""
    n = 0
    t = 0.0
    while t < limit:
        hit = bvh.ray_cast(p + d * (t + 1e-4), d, limit - t)
        if hit[0] is None:
            break
        t += hit[3] + 1e-4
        n += 1
    return n


def _inside(bvh, p):
    """Parity, majority of three directions - the same test check_fit
    uses, and for the same reason.

    The obvious test - is the nearest face pointing away from me -
    reported all 6818 glans vertices inside a labium the glans is
    plainly outside of. A swept tube's winding is not guaranteed to
    put its normals outward, so the normal's sign answers a question
    about the mesh, not about the point. Parity does not care.
    """
    votes = sum(1 for d in DIRS if _pierces(bvh, p, d) % 2 == 1)
    return votes >= 2


def crossings(engorge, retract):
    set_state(engorge, retract)
    out = {}
    dg = bpy.context.evaluated_depsgraph_get()
    g = bpy.data.objects['Glans']
    ev = g.evaluated_get(dg)
    me = ev.to_mesh()
    M = g.matrix_world
    pts = [M @ v.co for v in me.vertices]
    ev.to_mesh_clear()
    for side in ('Minora_L', 'Minora_R'):
        vs, fs = mesh_world(side)
        bvh = BVHTree.FromPolygons(vs, fs, all_triangles=False, epsilon=0.0)
        out[side] = sum(1 for p in pts if _inside(bvh, p))
    return out


c0 = crossings(0.0, 0.0)
print('glans vertices inside the hood at rest, hood forward: %s' % c0)
for side, bad in c0.items():
    check(bad == 0,
          '%d glans vertices are inside %s at rest' % (bad, side))

# Review Focus / check 4b: the DRIVEN walk. The manual slider can reach
# the unphysical corner on purpose, but nothing the vacuum itself does
# may put the glans through the hood.
worst = {}
for i in range(21):
    e = i / 20.0
    c = crossings(e, None)
    for k, v in c.items():
        worst[k] = max(worst.get(k, 0), v)
print('driven walk 0 -> 1 in 21 steps, worst crossings: %s' % worst)
for side, bad in worst.items():
    check(bad == 0,
          '%d glans vertices cross %s somewhere on the driven walk'
          % (bad, side))

set_state(0.0, 0.0)

print()
if fails:
    for f in fails:
        print('FAIL:', f)
    sys.exit(1)
print('ALL HOOD CHECKS PASSED')
