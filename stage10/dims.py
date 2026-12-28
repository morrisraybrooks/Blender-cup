"""dims.py - the measured numbers, transcribed from clitoris-stage10.js
and vulva-stage10.js without change. ALL IN MILLIMETRES.

This file is the one place the two models can drift apart, so it is
kept as a plain transcription with no arithmetic in it: if the JS
changes, change these numbers and nothing else.

LOCAL FRAME, shared by both: origin at the GLANS TIP,
+x lateral, +y superior, +z anterior (out of the body).
"""

DIMS = {
    'glans': {'centre': [0, 0, -4.2], 'semi': [4.0, 4.0, 4.8],
              'swell': [1.85, 1.85, 2.05],
              'pivot': [0, 0, -8.0], 'pivotErect': [0.0, 9.7, 4.68]},
    'body': {
        'path': [[0, 0, -7.5], [0, 5.5, -10.5], [0, 11.5, -15.5],
                 [0, 16, -21], [0, 18, -26]],
        'pathErect': [[0, 9.77, 5.17], [0, 12.21, -1.8], [0, 14.99, -9.83],
                      [0, 17.19, -18.28], [0, 18.0, -26.0]],
        'r': [[4.0, 5.5], [6.5, 8.5]]},
    'crus': {
        'path': [[0, 18, -26], [11, 17.6, -24.6], [20, 15.4, -22.8],
                 [26.5, 11.2, -21], [30.8, 5.4, -19.4], [33.4, -1.6, -18.2],
                 [34.6, -9.2, -17.6], [34.4, -17, -17.8], [32.6, -25, -18.8],
                 [29.5, -32, -20.6]],
        'r': [[5.0, 2.2], [7.5, 3.4]]},
    'bulb': {
        'path': [[16, 4, -26], [21, -5, -31], [25, -15, -35], [26, -26, -37],
                 [24, -37, -37]],
        'prof': [[0.42, 1.0, 0.62], [0.42, 1.0, 0.66]],
        'rmax': [7.0, 12.0]},
}

VDIMS = {
    'majora': {
        'path': [[2.4, 28, -29], [17, 12, -25], [26, -6, -23], [27, -25, -23],
                 [25, -45, -25], [16, -65, -30], [2, -84, -37]],
        'width': [8, 17, 6], 'thick': [6, 11.5, 4.5],
        'swell': 1.10},
    'minora': {
        'path': [[0.0, 27.4, 18], [3.5, 28.2, 14], [6.0, 27.0, 6],
                 [7.0, 22.5, -2], [7.2, 19.0, -10], [7.3, 17.5, -15],
                 [8.6, 14.0, -19], [12.3, 2.0, -28], [12.4, -18.0, -30],
                 [10.2, -36.0, -30], [5.6, -52.0, -31]],
        'width': [6.5, 6.0, 4.0], 'thick': [2.2, 2.65, 1.6],
        'ruffle': 0.44, 'swell': 1.0},
}

# Which way round the body's furrow runs; set by looking, in the JS.
BODY_GROOVE_PHASE = 1
MINORA_FLIP = 1

# The bore, measured in this frame: axis at (0, 20.8) running along z.
BORE_AXIS_PT = [0.0, 20.8, 0.0]
BORE_AXIS_DIR = [0.0, 0.0, 1.0]

# The genu, anchored at the symphysis: the stand rotations turn about it.
GENU = {'y': 18.0, 'z': -26.0}

# The page's seated pose (SEATED_POSE in stage10.html), and the bore it
# registers against (BORE there). Placement, not shape.
SEATED_POSE = {'depth': 18, 'cupY': 20, 'cupZ': -16, 'cupP': 18,
               'cscale': 111, 'cdrop': -7, 'restand': 40, 'stand': 18}
BORE = {'x': 0.0, 'y': 93.0, 'mouthZ': 8.25}
SHELL_H = 147.4
