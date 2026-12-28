"""detail.py - the surface relief, ported from clitoris-stage10.js and
vulva-stage10.js and kept in their terms.

Every function here takes arrays of (t, a) - position along the part
and around it - and returns a displacement in MILLIMETRES, exactly as
the JS does. Nothing is driven by world position, so a lobe stays on
the same patch of tissue as it swells.

The one change from the JS is that the loops are gone: a vertex there
walks every seed in a Python loop, which for the crura is 12k vertices
against a few thousand seeds and would take minutes per mesh. Here the
same arithmetic runs as chunked numpy. Chunked rather than one array
because the full distance matrix for the majora is several gigabytes.
"""

import numpy as np

from jsmath import hash2, lerp, clamp01

CHUNK = 4096


def scatter(radius_at, length, step, seed, jitter=0.45):
    """Seeds on a jittered grid over the surface, spaced `step` mm."""
    seeds_t, seeds_a, seeds_h = [], [], []
    n_t = max(2, int(round(length / step)))
    for j in range(n_t):
        t_c = (j + 0.5) / n_t
        circ = 2.0 * np.pi * max(0.5, float(radius_at(np.array(t_c))))
        n_a = max(3, int(round(circ / step)))
        i = np.arange(n_a)
        seeds_t.append(t_c + (hash2(i, j, seed) - 0.5) * jitter / n_t)
        seeds_a.append((i + 0.5 + (hash2(i, j, seed + 101) - 0.5) * jitter)
                       / n_a * np.pi * 2)
        seeds_h.append(hash2(i, j, seed + 211))
    return (np.concatenate(seeds_t), np.concatenate(seeds_a),
            np.concatenate(seeds_h))


def _surf_d2(t, a, rr, st, sa, length):
    """Squared surface distance in mm, points (N,1) against seeds (1,M)."""
    da = a[:, None] - sa[None, :]
    da = np.arctan2(np.sin(da), np.cos(da))
    dx = da * rr[:, None]
    dy = (t[:, None] - st[None, :]) * length
    return dx * dx + dy * dy


def mulberry(radius_at, length, h_max, lobe_r, seed=11):
    st, sa, sh = scatter(radius_at, length, lobe_r * 1.9, seed)
    sr = lobe_r * (0.80 + sh * 0.40)
    r2 = sr * sr

    def f(t, a):
        t = np.asarray(t, dtype=np.float64).ravel()
        a = np.asarray(a, dtype=np.float64).ravel()
        rr = np.maximum(0.5, radius_at(t))
        best = np.zeros(t.shape)
        for s in range(0, t.size, CHUNK):
            e = min(s + CHUNK, t.size)
            d2 = _surf_d2(t[s:e], a[s:e], rr[s:e], st, sa, length)
            inside = d2 < r2[None, :]
            cap = np.where(inside, np.sqrt(np.maximum(0.0, r2[None, :] - d2))
                           / sr[None, :], 0.0)
            best[s:e] = cap.max(axis=1)
        fade = np.sin(np.pi * clamp01(t)) ** 0.5
        return h_max * fade * (best - 0.75)

    return f


ARTERY = np.array([1.38, 0.26, 0.26])
VEIN = np.array([0.36, 0.46, 1.60])


def vessels(radius_at, length, amp, cell, seed=29):
    """Cell-boundary vein network. Returns (displacement, cord weight,
    artery flag) - the same three things the JS returns."""
    st, sa, sh = scatter(radius_at, length, cell, seed, 0.95)
    w = cell * 0.085

    def f(t, a):
        t = np.asarray(t, dtype=np.float64).ravel()
        a = np.asarray(a, dtype=np.float64).ravel()
        rr = np.maximum(0.5, radius_at(t))
        edge = np.zeros(t.shape)
        i1 = np.zeros(t.shape, dtype=np.int64)
        i2 = np.zeros(t.shape, dtype=np.int64)
        for s in range(0, t.size, CHUNK):
            e = min(s + CHUNK, t.size)
            d2 = _surf_d2(t[s:e], a[s:e], rr[s:e], st, sa, length)
            part = np.argpartition(d2, 1, axis=1)[:, :2]
            rows = np.arange(e - s)[:, None]
            two = d2[rows, part]
            order = np.argsort(two, axis=1)
            part = np.take_along_axis(part, order, axis=1)
            two = np.take_along_axis(two, order, axis=1)
            i1[s:e] = part[:, 0]
            i2[s:e] = part[:, 1]
            edge[s:e] = np.sqrt(two[:, 1]) - np.sqrt(two[:, 0])
        on = edge < w
        u = np.where(on, edge / w, 1.0)
        k = np.where(on, np.sqrt(np.maximum(0.0, 1.0 - u * u)), 0.0)
        fade = np.sin(np.pi * np.clip(t, 0.0, 1.0)) ** 0.35
        lo = np.minimum(i1, i2)
        hi = np.maximum(i1, i2)
        artery = np.where(on, hash2(lo, hi, seed + 7) < 0.45, False)
        return amp * fade * k, k, artery

    return f


def cord_tint(k, artery):
    """Per-vertex colour multiplier for the vein cords."""
    kk = (k * k)[:, None]
    tint = np.where(artery[:, None], ARTERY[None, :], VEIN[None, :])
    return 1.0 + (tint - 1.0) * kk


def groove(depth, width, phase=0, frm=0.04, to=0.92):
    def f(t, a):
        b = a + phase * np.pi / 2.0
        d0 = np.abs(np.arctan2(np.sin(b), np.cos(b)))
        d1 = np.abs(np.arctan2(np.sin(b - np.pi), np.cos(b - np.pi)))
        cut = np.exp(-(d0 / width) ** 2) + np.exp(-(d1 / width) ** 2)
        u = (t - frm) / (to - frm)
        fade = np.where((u > 0) & (u < 1), np.sin(np.pi * np.clip(u, 0, 1)) ** 0.7, 0.0)
        return -depth * fade * np.minimum(1.0, cut)

    return f


def teardrop(rmax, prof):
    top, mid, tail = prof

    def f(t):
        t = np.asarray(t, dtype=np.float64)
        s = np.where(t < 0.55, lerp(top, mid, t / 0.55),
                     lerp(mid, tail, (t - 0.55) / 0.45))
        return rmax * s * np.sin(np.pi * np.minimum(1.0, 0.12 + t * 0.92)) ** 0.35

    return f


def creases(amp, along=17, seed=5):
    def f(t, a):
        i = np.floor(t * along)
        fr = t * along - i
        s = fr * fr * (3 - 2 * fr)
        n = lerp(hash2(i, 0, seed), hash2(i + 1, 0, seed), s)
        wrap = np.sin(a * 3.0 + t * 9.0) * 0.4 + np.sin(a * 7.0) * 0.2
        return amp * (n - 0.5 + wrap * 0.5) * np.sin(np.pi * clamp01(t))

    return f


def vnoise(seed, n_t, n_a):
    def h(i, j):
        return hash2(i, np.mod(np.mod(j, n_a) + n_a, n_a), seed)

    def f(t, a):
        u = t * n_t
        w = a / (np.pi * 2) * n_a
        i0 = np.floor(u)
        j0 = np.floor(w)
        fu = u - i0
        fw = w - j0
        su = fu * fu * (3 - 2 * fu)
        sw = fw * fw * (3 - 2 * fw)
        return lerp(lerp(h(i0, j0), h(i0 + 1, j0), su),
                    lerp(h(i0, j0 + 1), h(i0 + 1, j0 + 1), su), sw) - 0.5

    return f


def rugae(amp, pitch, seed):
    wander = vnoise(seed + 5, 3, 14)
    depth = vnoise(seed + 9, 7, 5)

    def f(t, a):
        x = t * pitch + wander(t, a) * 2.4
        v = np.abs(np.cos(np.pi * x))
        d = 0.30 + 0.70 * clamp01(depth(t, a) + 0.5)
        return -amp * d * np.power(1 - v, 0.55) * np.sin(np.pi * clamp01(t))

    return f


def follicles(amp, n_t, n_a, seed):
    def f(t, a):
        u = t * n_t
        w = a / (np.pi * 2) * n_a
        i0 = np.floor(u)
        j0 = np.floor(w)
        best = np.zeros(np.broadcast(u, w).shape)
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                i = i0 + di
                jr = j0 + dj
                jw = np.mod(np.mod(jr, n_a) + n_a, n_a)
                grows = hash2(i, jw, seed + 2) <= 0.52
                cu = i + 0.5 + (hash2(i, jw, seed) - 0.5) * 0.85
                cw = jr + 0.5 + (hash2(i, jw, seed + 1) - 0.5) * 0.85
                d = np.hypot(u - cu, w - cw)
                r = 0.42
                val = np.where((d < r) & grows, np.cos(d / r * np.pi / 2), 0.0)
                best = np.maximum(best, val)
        outward = np.maximum(0.0, np.sin(a))
        return amp * best * np.power(outward, 1.5) * np.sin(np.pi * clamp01(t))

    return f


def fold_section(width, thick, ruffle, phase, seed=9, flip=1):
    """The wedge section of a labium minus, radius solved by bisection -
    18 steps, the same count as the JS, run on the whole array at once."""

    def as_f(x):
        return x if callable(x) else (lambda t: np.full_like(np.asarray(t, dtype=np.float64), x))

    wf, tf, rf = as_f(width), as_f(thick), as_f(ruffle)

    def wob(t, n, k):
        i = np.floor(t * n)
        fr = t * n - i
        sm = fr * fr * (3 - 2 * fr)
        return lerp(hash2(i, k, seed), hash2(i + 1, k, seed), sm) - 0.5

    def f(t, a):
        t = np.asarray(t, dtype=np.float64)
        a = np.asarray(a, dtype=np.float64)
        b = a + phase * np.pi / 2
        cap = np.minimum(1.0, clamp01(t) / 0.05) * np.minimum(1.0, clamp01(1 - t) / 0.05)
        w0 = wf(t)
        th = tf(t)
        rfv = rf(t)
        W = np.maximum(th * 1.2,
                       w0 * (1 + rfv * (wob(t, 6, 1) * 1.5 + wob(t, 17, 2) * 0.5))
                       * (0.45 + 0.55 * np.sqrt(cap)))
        c = np.cos(b) * flip
        sn = np.sin(b)

        def half(x):
            u = clamp01((x / W + 1) / 2)
            return th * np.power(1 - u, 0.75) * np.power(1 - u * 0.08, 0.5)

        def inside(r):
            x = r * c
            y = r * sn
            return (np.abs(x) <= W) & (np.abs(y) <= half(x))

        lo = np.zeros_like(W)
        hi = W * 1.02
        done = inside(hi)
        for _ in range(18):
            mid = (lo + hi) / 2
            ok = inside(mid)
            lo = np.where(ok, mid, lo)
            hi = np.where(ok, hi, mid)
        return np.where(done, W * 1.02, lo)

    return f


def taper(abc):
    a, b, c = abc

    def f(t):
        t = np.asarray(t, dtype=np.float64)
        return np.where(t < 0.5, lerp(a, b, t * 2), lerp(b, c, (t - 0.5) * 2))

    return f


def taper_at(abc, pk):
    a, b, c = abc

    def f(t):
        t = np.asarray(t, dtype=np.float64)
        return np.where(t < pk, lerp(a, b, t / pk), lerp(b, c, (t - pk) / (1 - pk)))

    return f
