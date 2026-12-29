#!/usr/bin/env python3
"""compare_to_page.py - does the Blender build agree with the page?

    blender -b stage10.blend -P compare_to_page.py -- exports/stage10-before.glb
    blender -b stage10.blend -P compare_to_page.py -- exports/stage10-after.glb engorged

The GLB is a capture of stage10.html's own scene, so this is the only
check that can fail honestly: same part, same vertex, how far apart in
millimetres. Matched by POSITION, not by index: the Blender parts are capped at
both ends and welded along their seams, so they carry neither the
page's duplicate seam vertices nor its vertex numbering. For every
vertex the page has, this finds the nearest one in Blender. A sweep
that had drifted would show up immediately as a distance.

Prints a table and the worst deviation. Nothing is "verified" by the
build running - only by this number being small.
"""

import json
import struct
import sys

import numpy as np
import bpy
import mathutils
from mathutils.kdtree import KDTree

import os                                                   # noqa: E402
import sys                                                  # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(
    os.path.abspath(__file__)), 'stage10'))
from state import set_state                                 # noqa: E402


a = sys.argv
args = a[a.index('--') + 1:] if '--' in a else []
glb = args[0] if args else 'exports/stage10-before.glb'
engorged = len(args) > 1 and args[1] == 'engorged'

if engorged:
    # The page's slider at 1, with the hood HELD FORWARD at r = 0.
    #
    # This used to say "every shape key at 1", which was the same thing
    # when every object had exactly one key. The minora now have nine,
    # and nine additive displacements at full value put the labium 40
    # mm from where it belongs - in the one script whose job is to
    # notice when geometry is 5e-05 mm from where it belongs. It
    # printed a number either way, which is what made it dangerous.
    #
    # r = 0 is not a default here, it IS the comparison: the page has
    # no hood retraction, so the only state of this model the page can
    # be compared against is the one with the hood forward.
    set_state(1.0, 0.0)
else:
    # Say what the rest state IS, rather than comparing against
    # whatever shape-key values happen to be saved in the .blend. They
    # are zero today; save the file from the GUI with a slider up and
    # this silently becomes a comparison of a half-engorged model
    # against the page's resting one.
    set_state(0.0, 0.0)

# GLB node names from labelScene(), in traverse order, to our names.
PAIRS = [('Erectile_0', 'Glans'), ('Erectile_1', 'Body'),
         ('Erectile_2', 'Crus_L'), ('Erectile_3', 'Crus_R'),
         ('Bulbs_0', 'Bulb_L'), ('Bulbs_1', 'Bulb_R'),
         ('Majora_0', 'Majora_L'), ('Majora_1', 'Majora_R'),
         ('Minora_0', 'Minora_L'), ('Minora_1', 'Minora_R')]


def read_glb(path):
    data = open(path, 'rb').read()
    off, js, bin_ = 12, None, None
    while off < len(data):
        ln, ty = struct.unpack_from('<II', data, off)
        chunk = data[off + 8:off + 8 + ln]
        if ty == 0x4E4F534A:
            js = json.loads(chunk)
        else:
            bin_ = chunk
        off += 8 + ln
    return js, bin_


def accessor(js, bin_, i):
    acc = js['accessors'][i]
    bv = js['bufferViews'][acc['bufferView']]
    start = bv.get('byteOffset', 0) + acc.get('byteOffset', 0)
    n = acc['count']
    arr = np.frombuffer(bin_, dtype=np.float32, count=n * 3, offset=start)
    return arr.reshape(n, 3).astype(np.float64)


def world_matrices(js):
    out = {}

    def walk(ni, parent):
        node = js['nodes'][ni]
        m = np.eye(4)
        if 'matrix' in node:
            m = np.array(node['matrix']).reshape(4, 4).T
        else:
            t = node.get('translation', [0, 0, 0])
            r = node.get('rotation', [0, 0, 0, 1])
            s = node.get('scale', [1, 1, 1])
            x, y, z, w = r
            rm = np.array([
                [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
            m[:3, :3] = rm * np.array(s)[None, :]
            m[:3, 3] = t
        m = parent @ m
        if 'mesh' in node and node.get('name'):
            out[node['name']] = (node['mesh'], m)
        for c in node.get('children', []):
            walk(c, m)

    for s in js['scenes'][js.get('scene', 0)]['nodes']:
        walk(s, np.eye(4))
    return out


js, bin_ = read_glb(glb)
nodes = world_matrices(js)

print('state: %s' % ('ENGORGED' if engorged else 'rest'))
print('%-12s %-10s %8s %12s %12s' % ('page', 'blender', 'verts', 'max mm', 'mean mm'))
# Parts that NO LONGER match the page, on purpose.
#
# A comparison with an exception list is only honest if the list works
# both ways: a part that diverges without being listed is a failure,
# and a listed part that has stopped diverging means the deliberate
# change is gone and nobody noticed.
DIVERGED = {
    'Glans': ('reshaped to the anatomical reference: broader than long, '
              'flattened front to back, necked where it meets the body'),
    'Minora_L': ('the resting prepuce is drawn back by REST_TRIM; the '
                 'page overshot the glans by 13.3 mm'),
    'Minora_R': ('the resting prepuce is drawn back by REST_TRIM; the '
                 'page overshot the glans by 13.3 mm'),
}
# The port's own floor, not an aspiration. The bulbs land at 5.021e-05
# mm in the engorged state and always have: mathutils is single
# precision and the comparison runs through it. A tolerance set at
# 5e-05 failed them by 2 parts in 10000 and said the port was broken.
TOL = 1e-4
worst = 0.0
seen = {}
missing = []
for gname, bname in PAIRS:
    ob = bpy.data.objects.get(bname)
    if ob is None or gname not in nodes:
        missing.append((gname, bname))
        continue
    mi, mat = nodes[gname]
    prim = js['meshes'][mi]['primitives'][0]
    pv = accessor(js, bin_, prim['attributes']['POSITION'])
    # glTF is Y-up and three exports it as-is; the importer's own axis
    # conversion is not in play here because we read the file directly.
    pw = pv @ mat[:3, :3].T + mat[:3, 3]
    if engorged:
        dg = bpy.context.evaluated_depsgraph_get()
        me = ob.evaluated_get(dg).to_mesh()
        bv = np.array([ob.matrix_world @ v.co for v in me.vertices])
        ob.evaluated_get(dg).to_mesh_clear()
    else:
        bv = np.array([ob.matrix_world @ v.co for v in ob.data.vertices])
    tree = KDTree(len(bv))
    for k, q in enumerate(bv):
        tree.insert(mathutils.Vector(q), k)
    tree.balance()
    d = np.array([tree.find(mathutils.Vector(q))[2] for q in pw])
    extra = len(bv) - len(pw)
    seen[bname] = float(d.max())
    if bname not in DIVERGED:
        worst = max(worst, d.max())
    print('%-12s %-10s %8d %12.3e %12.3e  %s%s'
          % (gname, bname, len(bv), d.max(), d.mean(),
             '%+d verts (caps, less welded seams)' % extra if extra else '',
             '   DIVERGED BY DESIGN' if bname in DIVERGED else ''))

if missing:
    print('missing:', missing)

problems = []
# A part that is absent on either side used to be printed and nothing
# more: it never reached `seen`, so neither gate below could see it.
# Delete Minora_L and the script said "9 parts match the page" and
# exited 0.
for pair in missing:
    problems.append('%s is missing, so nothing compared it' % (pair,))
for name, why in sorted(DIVERGED.items()):
    d = seen.get(name)
    if d is None:
        continue
    print('  %s diverges by %.3f mm - %s' % (name, d, why))
    if d <= TOL:
        problems.append('%s is listed as diverged by design but matches the '
                        'page to %.3e mm: the change is gone' % (name, d))
for name, d in sorted(seen.items()):
    if name not in DIVERGED and d > TOL:
        problems.append('%s diverges by %.3e mm and is NOT on the list'
                        % (name, d))

print('WORST DEVIATION FROM THE PAGE, parts that should match: %.3e mm'
      % worst)
if problems:
    print()
    for pr in problems:
        print('FAIL:', pr)
    sys.exit(1)
print('%d parts match the page within %.0e mm; %d diverge by design'
      % (len(seen) - len(DIVERGED), TOL, len(DIVERGED)))
