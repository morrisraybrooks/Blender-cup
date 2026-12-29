#!/usr/bin/env python3
"""stress_panel.py - work every sidebar control hard and watch for
errors and leaks.

    blender -b stage10.blend -P stress_panel.py

A control that raises once is a bug you see. A control that quietly
adds a mesh, a material or a modifier every time you touch it is a bug
you do not see until the file will not open - so this does not ask
whether the panel WORKS, it asks what the panel LEAVES BEHIND.

Three things are counted:

  errors     - any exception from any control, with the control named
  datablocks - meshes, materials, objects, modifiers, node groups
               before and after; a toggle must put back exactly what
               it took
  memory     - resident set size, which catches the leaks that do not
               show up as datablocks (to_mesh without to_mesh_clear
               being the classic)
"""

import os
import sys
import traceback

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

PASSES = 25
errors = []


def rss_mb():
    try:
        for line in open('/proc/self/status'):
            if line.startswith('VmRSS:'):
                return int(line.split()[1]) / 1024.0
    except OSError:
        pass
    return float('nan')


def counts():
    d = bpy.data
    mods = sum(len(o.modifiers) for o in d.objects)
    keys = sum(len(k.key_blocks) for k in d.shape_keys)
    return {
        'meshes': len(d.meshes), 'materials': len(d.materials),
        'objects': len(d.objects), 'modifiers': mods,
        'node_groups': len(d.node_groups), 'images': len(d.images),
        'texts': len(d.texts), 'actions': len(d.actions),
        'key_blocks': keys, 'collections': len(d.collections),
    }


def run(label, fn):
    try:
        fn()
        return True
    except Exception as e:                                   # noqa: BLE001
        errors.append((label, '%s: %s' % (type(e).__name__, e),
                       traceback.format_exc()))
        return False


scn = bpy.context.scene

# Every control, as a name and a thing to do once.
def _props():
    out = []
    for p in dir(scn):
        if not p.startswith('stage10_'):
            continue
        try:
            v = getattr(scn, p)
        except Exception:                                    # noqa: BLE001
            continue
        if isinstance(v, bool):
            out.append((p, lambda p=p: (setattr(scn, p, True),
                                        setattr(scn, p, False))))
        elif isinstance(v, float):
            lo, hi = 0.0, 1.0
            try:
                pr = scn.bl_rna.properties[p]
                lo, hi = pr.soft_min, pr.soft_max
            except Exception:                                # noqa: BLE001
                pass
            mid = lo + (hi - lo) * 0.5
            out.append((p, lambda p=p, lo=lo, hi=hi, mid=mid: (
                setattr(scn, p, lo), setattr(scn, p, mid),
                setattr(scn, p, hi), setattr(scn, p, lo))))
    return out


CONTROLS = _props() + [
    ('op set_swell', lambda: (bpy.ops.stage10.set_swell(value=1.0),
                              bpy.ops.stage10.set_swell(value=0.0))),
    ('op set_hood', lambda: (bpy.ops.stage10.set_hood(value=1.0),
                             bpy.ops.stage10.set_hood(value=0.4),
                             bpy.ops.stage10.set_hood(value=0.0))),
    ('op set_draw_in', lambda: (bpy.ops.stage10.set_draw_in(value=20.0),
                                bpy.ops.stage10.set_draw_in(value=0.0))),
    ('op solo_cup', lambda: (bpy.ops.stage10.solo_cup(part='Cylinder'),
                             bpy.ops.stage10.solo_cup(part='Chamber'),
                             bpy.ops.stage10.solo_cup(part=''))),
    ('op reset_pose', lambda: bpy.ops.stage10.reset_pose()),
    ('op measure', lambda: bpy.ops.stage10.measure()),
]

print('controls found: %d' % len(CONTROLS))
for name, _ in CONTROLS:
    print('   %s' % name)

# ---- one pass of everything, to catch outright errors first ----
print('\n--- pass 1: does anything raise? ---')
for name, fn in CONTROLS:
    ok = run(name, fn)
    if not ok:
        print('  RAISED  %s' % name)
print('  %d of %d controls ran clean' % (len(CONTROLS) - len(errors),
                                         len(CONTROLS)))

# ---- now hammer each one and watch what it leaves behind ----
print('\n--- %d passes each: what does it leave behind? ---' % PASSES)
print('%-28s %10s %10s  %s' % ('control', 'dRSS MB', 'raised', 'datablocks'))
leaks = []
for name, fn in CONTROLS:
    before = counts()
    r0 = rss_mb()
    raised = 0
    for _ in range(PASSES):
        if not run(name, fn):
            raised += 1
            break
    after = counts()
    d = {k: after[k] - before[k] for k in after if after[k] != before[k]}
    drss = rss_mb() - r0
    print('%-28s %10.1f %10d  %s'
          % (name, drss, raised, d if d else '-'))
    if d:
        leaks.append((name, d))

# Teardown is NOT tested here. Blender runs the embedded panel as
# __main__, so there is no module object in this process to cycle, and
# importing the copy on disk would exercise classes that were never
# registered - which is exactly the misleading error this used to
# report. check_reload.py does it properly, in a clean Blender.
stale = []

# ---- is the growth a leak or a cache? ----
#
# A cache fills once and stops. A leak keeps going. The only way to
# tell them apart is to keep going and look at the shape.
print('\n--- the controls that grew, run long ---')
WATCH = ('op measure', 'op set_draw_in', 'op set_hood', 'op set_swell')
for name, fn in CONTROLS:
    if name not in WATCH:
        continue
    marks = []
    base = rss_mb()
    for i in range(1, 101):
        run(name, fn)
        if i % 20 == 0:
            marks.append(rss_mb() - base)
    first, last = marks[0], marks[-1]
    tail = marks[-1] - marks[-2]
    print('  %-18s RSS after 20/40/60/80/100: %s MB'
          % (name, ' '.join('%.1f' % m for m in marks)))
    # Growing in the LAST twenty as much as in the first twenty means
    # it never settles.
    if tail > 0.25 * first and tail > 0.5:
        leaks.append((name, 'RSS still climbing %.1f MB per 20 calls '
                            'after 100 calls' % tail))
        print('     ^ still climbing: this one does not settle')
    else:
        print('     settles')

print()
bad = bool(errors) or bool(leaks) or bool(stale)
if errors:
    print('ERRORS')
    for label, msg, tb in errors:
        print('  %s -> %s' % (label, msg))
        print('    ' + tb.strip().splitlines()[-2].strip())
if leaks:
    print('LEAKED DATABLOCKS')
    for name, d in leaks:
        print('  %s -> %s' % (name, d))
if stale:
    print('PROPERTIES NOT REMOVED BY unregister()')
    for p in stale:
        print('  %s' % p)
if not bad:
    print('NO ERRORS, NO LEAKS')
sys.exit(1 if bad else 0)
