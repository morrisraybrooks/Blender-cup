"""place.py - where the cup and the complex sit, as stage10.html puts them.

Kept in one place because two things need it and they must agree: the
build, and the fit check.

THE RE-REGISTRATION, which is easy to miss.

placeClitoris() in the page centres the complex on the bore using the
glans's CURRENT position, so the alignment belongs to the state it last
ran in. The page's own fit check therefore re-places in each state
before measuring, and its comment records what happens otherwise:
"depth 18 with tilt 18 read both 0 through the bore wall and 54 through
from identical settings".

The page's VIEW does not re-place - the slider only blends the shape -
so the Blender model matches the view and the fit check re-registers
for itself, exactly as the page does.
"""

import math

import numpy as np

from dims import DIMS, SEATED_POSE, BORE, SHELL_H, GENU


def rot_x(deg):
    t = math.radians(deg)
    c, s = math.cos(t), math.sin(t)
    m = np.eye(4)
    m[1, 1], m[1, 2] = c, -s
    m[2, 1], m[2, 2] = s, c
    return m


def apply(m, pts):
    pts = np.asarray(pts, dtype=np.float64)
    return pts @ m[:3, :3].T + m[:3, 3]


def rot_point_about_genu(pt, deg):
    th = -math.radians(deg)
    c, s = math.cos(th), math.sin(th)
    dy = pt[1] - GENU['y']
    dz = pt[2] - GENU['z']
    return np.array([pt[0], GENU['y'] + dy * c - dz * s,
                     GENU['z'] + dy * s + dz * c])


def cup_matrix(pose=None):
    """placeCup(), with cupOffset zero. Defaults to SEATED_POSE."""
    p = dict(SEATED_POSE)
    if pose:
        p.update(pose)
    tilt = rot_x(p['cupP'])
    pos = np.array([0.0, float(p['cupY']), float(p['cupZ'])])
    up = tilt[:3, :3] @ np.array([0.0, 1.0, 0.0])
    pos = pos + up * (-SHELL_H * p['cdrop'] / 100.0)
    m = tilt.copy()
    m[:3, 3] = pos
    return m


def glans_origin(state, pose=None):
    """Where the glans object's origin sits in the complex's own frame:
    the pivot swung about the genu, then the tilt, then its own offset.
    state 0 uses the resting pivot and tilt, state 1 the engorged ones."""
    gd = DIMS['glans']
    p = dict(SEATED_POSE)
    if pose:
        p.update(pose)
    deg = p['restand'] if state == 0 else p['stand']
    pivot = gd['pivot'] if state == 0 else gd['pivotErect']
    local = np.array([gd['centre'][0], gd['centre'][1], gd['centre'][2] + 8.0])
    th = -math.radians(deg)
    c, s = math.cos(th), math.sin(th)
    y, z = local[1], local[2]
    local = np.array([local[0], y * c - z * s, y * s + z * c])
    return local + rot_point_about_genu(
        np.array(pivot, dtype=np.float64), deg)


def complex_matrix(cup_m, state=0, pose=None):
    """placeClitoris(): registered to the bore, turned with the cup, then
    shifted so the glans runs ON the bore axis."""
    p = dict(SEATED_POSE)
    if pose:
        p.update(pose)
    k = p['cscale'] / 100.0
    bore_pt = np.array([BORE['x'], BORE['y'],
                        BORE['mouthZ'] + p['depth']])
    pos = apply(cup_m, bore_pt[None, :])[0]

    m = cup_m.copy()
    m[:3, :3] = cup_m[:3, :3] * k
    m[:3, 3] = pos

    centre = apply(m, glans_origin(state, pose)[None, :])[0]
    in_cup = apply(np.linalg.inv(cup_m), centre[None, :])[0]
    off_cup = np.array([in_cup[0] - BORE['x'], in_cup[1] - BORE['y'], 0.0])
    m[:3, 3] = pos - cup_m[:3, :3] @ off_cup
    return m
