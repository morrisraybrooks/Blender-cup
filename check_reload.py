#!/usr/bin/env python3
"""check_reload.py - does the panel tear itself down cleanly?

    blender -b --factory-startup -P check_reload.py

register() adds scene properties; unregister() is supposed to remove
them. A property that register() creates and unregister() forgets is
not a cosmetic untidiness: its getter and setter close over the module
that made them, so that module can never be freed, and the stale
setter can still fire after the panel is meant to be gone. Reload the
panel a few times - which is exactly what update_panel.py does - and
you accumulate one dead module per reload.

Nothing in Blender complains about this. It has to be counted.
"""

import os
import sys
import types

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, 'stage10_panel.py')).read()

mod = types.ModuleType('panel_under_test')
mod.__file__ = os.path.join(HERE, 'stage10_panel.py')
sys.modules['panel_under_test'] = mod
exec(compile(src, mod.__file__, 'exec'), mod.__dict__)


def props():
    return sorted(p for p in dir(bpy.types.Scene) if p.startswith('stage10_'))


clean = props()
mod.register()
registered = props()
print('register() adds %d scene properties' % (len(registered) - len(clean)))

mod.unregister()
left = [p for p in props() if p not in clean]
print('unregister() leaves behind: %s' % (left if left else 'nothing'))

# And it has to survive being done repeatedly, which is what a reload
# is: update_panel.py rewrites the text datablock and Blender runs it
# again.
err = None
for i in range(5):
    try:
        mod.register()
        mod.unregister()
    except Exception as e:                                   # noqa: BLE001
        err = '%s on cycle %d: %s' % (type(e).__name__, i + 1, e)
        break
after = [p for p in props() if p not in clean]
print('after 5 register/unregister cycles: %s'
      % (after if after else 'nothing left'))
if err:
    print('a cycle raised: %s' % err)

fails = []
if left:
    fails.append('unregister() left %d properties on the Scene type: %s'
                 % (len(left), left))
if after:
    fails.append('%d properties survived repeated cycles: %s'
                 % (len(after), after))
if err:
    fails.append(err)

print()
if fails:
    for f in fails:
        print('FAIL:', f)
    sys.exit(1)
print('PANEL TEARS DOWN CLEANLY')
