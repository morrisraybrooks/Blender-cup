#!/usr/bin/env python3
"""update_panel.py - put the current sidebar into an existing .blend.

    blender -b stage10.blend -P update_panel.py -- stage10.blend

A full rebuild takes about three minutes and regenerates every mesh,
which is a long way to go to change a label. The panel is just a text
datablock; this replaces it and saves.
"""

import os
import sys

import bpy

a = sys.argv
out = (a[a.index("--") + 1:] or [bpy.data.filepath])[0]
src = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                   'stage10_panel.py')

name = 'stage10_panel.py'
txt = bpy.data.texts.get(name) or bpy.data.texts.new(name)
txt.clear()
txt.write(open(src).read())
txt.use_module = True          # so Blender runs it when the file opens

bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out))
print('panel updated in %s (%d lines)' % (out, len(txt.as_string().split(chr(10)))))
