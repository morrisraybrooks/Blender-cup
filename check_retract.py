#!/usr/bin/env python3
"""check_retract.py - the hood retraction remap, without Blender.

    python3 check_retract.py

Retraction is a remap of the sweep's station parameter. The whole claim
is that it moves the hood and NOTHING ELSE: every station past the first
third keeps the position it had. That is checkable arithmetic, so it is
checked here rather than argued, and it needs no scene.
"""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                'stage10'))

from anatomy import (retract_t, HEAD_FRAC, R_MAX, RETRACTIONS,  # noqa: E402
                     REST_TRIM)

fails = []


def check(cond, msg):
    if not cond:
        fails.append(msg)


t = np.linspace(0.0, 1.0, 181)

# r = 0 is REST, and rest is already drawn back a little - the page's
# resting prepuce overshot the glans by 13.3 mm. So r = 0 is NOT the
# identity, and the thing worth asserting is that it is still a
# compression of the head and still leaves the posterior alone.
rest = retract_t(t, 0.0)
check(not np.allclose(rest, t),
      'r=0 is the identity, so REST_TRIM is not being applied')
check(np.all(rest[t < HEAD_FRAC] > t[t < HEAD_FRAC] - 1e-12),
      'rest moved part of the head the wrong way')

post = t >= HEAD_FRAC
check(np.allclose(rest[post], t[post], atol=1e-9),
      'rest moved the posterior labium by %.2e'
      % float(np.abs(rest[post] - t[post]).max()))
for r in RETRACTIONS[1:]:
    out = retract_t(t, r)
    check(np.allclose(out[post], t[post], atol=1e-9),
          'r=%g moved the posterior labium by %.2e'
          % (r, float(np.abs(out[post] - t[post]).max())))
    check(np.all(np.diff(out) >= -1e-12), 'r=%g is not monotonic' % r)

starts = [float(retract_t(t, r)[0]) for r in RETRACTIONS]
check(all(b >= a - 1e-12 for a, b in zip(starts, starts[1:])),
      'the free margin does not move back monotonically: %s' % starts)
check(starts[-1] > starts[0] + 1e-9, 'r=1 did not move the margin at all')

# Review Focus 1: a driver or a stale scene value can hand this anything.
check(np.allclose(retract_t(t, -1.0), retract_t(t, 0.0)), 'r<0 not clamped')
check(np.allclose(retract_t(t, 7.0), retract_t(t, 1.0)), 'r>1 not clamped')

# Review Focus 2: a path so coarse the head is barely one station.
coarse = np.linspace(0.0, 1.0, 5)
out = retract_t(coarse, 1.0)
check(np.all(np.diff(out) >= 0.0),
      'a coarse path folded back on itself: %s' % out)
check(len(np.unique(np.round(out, 12))) == len(out) or R_MAX < 1.0,
      'stations collapsed onto each other, which makes zero-area faces')

# ---- the sweep itself, on a remapped parameter ----
#
# The point of t_map is that it moves the CURVE sample without moving
# the material coordinate: the tissue keeps its own cross-section and
# slides along the path, rather than being re-tapered where it lands.
from geom import tube_framed                                  # noqa: E402

PATH = [[0.0, 27.4, 18], [3.5, 28.2, 14], [6.0, 27.0, 6], [7.0, 22.5, -2],
        [7.2, 19.0, -10], [7.3, 17.5, -15], [8.6, 14.0, -19],
        [12.3, 2.0, -28], [12.4, -18.0, -30], [10.2, -36.0, -30],
        [5.6, -52.0, -31]]
SEG, RAD = 180, 16


def sweep(t_map=None):
    sec = lambda t, a: 3.0 + 0.0 * np.asarray(t)
    v, f = tube_framed(PATH, SEG, RAD, sec,
                       [0.0, 20.8, 0.0], [0.0, 0.0, 1.0], None, t_map)
    return np.asarray(v)


base = sweep(None)
ident = sweep(lambda t: t)
check(np.abs(base - ident).max() == 0.0,
      'an identity t_map changed the sweep by %.3e'
      % float(np.abs(base - ident).max()))

full = sweep(lambda t: retract_t(t, 1.0))
check(np.abs(full - base).max() > 1.0, 'r=1 did not move the sweep')

# Every station past the head must be untouched, in the mesh and not
# just in the parameter.
n_rad = RAD + 1
first_post = int(np.ceil(HEAD_FRAC * SEG)) + 1
moved = np.abs(full - base).reshape(SEG + 1, n_rad, 3)[first_post:].max()
check(moved < 1e-9,
      'retraction moved the posterior sweep by %.3e mm' % float(moved))
print('posterior sweep moved %.2e mm; head margin moved %.2f mm'
      % (float(moved),
         float(np.abs(full - base).reshape(SEG + 1, n_rad, 3)[0].max())))

print('HEAD_FRAC %.4f  R_MAX %.3f' % (HEAD_FRAC, R_MAX))
print('free margin by r %s: %s'
      % (list(RETRACTIONS), ' '.join('%.4f' % s for s in starts)))

if fails:
    for f in fails:
        print('FAIL:', f)
    sys.exit(1)
print('ALL RETRACT CHECKS PASSED')
