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

from anatomy import retract_t, HEAD_FRAC, R_MAX, RETRACTIONS   # noqa: E402

fails = []


def check(cond, msg):
    if not cond:
        fails.append(msg)


t = np.linspace(0.0, 1.0, 181)

check(np.allclose(retract_t(t, 0.0), t), 'r=0 is not the identity')

post = t >= HEAD_FRAC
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

print('HEAD_FRAC %.4f  R_MAX %.3f' % (HEAD_FRAC, R_MAX))
print('free margin by r %s: %s'
      % (list(RETRACTIONS), ' '.join('%.4f' % s for s in starts)))

if fails:
    for f in fails:
        print('FAIL:', f)
    sys.exit(1)
print('ALL RETRACT CHECKS PASSED')
