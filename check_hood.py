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

print()
if fails:
    for f in fails:
        print('FAIL:', f)
    sys.exit(1)
print('ALL HOOD CHECKS PASSED')
