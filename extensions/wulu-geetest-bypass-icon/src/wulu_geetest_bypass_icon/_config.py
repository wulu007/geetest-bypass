"""Constants and deployment settings for the icon solver.

Everything a downstream fork is expected to touch lives here: where the model
is hosted, how detections are thresholded, and the class tables.
"""

from __future__ import annotations

import os

CONF_THRES = float(os.environ.get('WULU_ICON_CONF_THRES') or 0.15)
IOU_THRES = float(os.environ.get('WULU_ICON_IOU_THRES') or 0.45)
MAX_DET = int(os.environ.get('WULU_ICON_MAX_DET') or 4)

# Similarity-type icon detection + Siamese matching defaults.
SIM_CONF_THRES = float(os.environ.get('WULU_ICON_SIM_CONF_THRES') or 0.25)
SIM_IOU_THRES = float(os.environ.get('WULU_ICON_SIM_IOU_THRES') or 0.45)
SIM_MAX_DET = int(os.environ.get('WULU_ICON_SIM_MAX_DET') or 5)
SIM_ANGLES = tuple(
    float(a)
    for a in os.environ.get('WULU_ICON_SIM_ANGLES', '0,45,-45').split(',')
    if a.strip()
) or (0.0,)
SIM_DEFAULT_SIZE = 64
SIM_DEFAULT_MEAN = (0.485, 0.456, 0.406)
SIM_DEFAULT_STD = (0.229, 0.224, 0.225)

# Direction-type question icons are fixed CDN assets whose filename equals the
# MD5 of their bytes. Hashing the question bytes recovers the arrow's direction
# without any image comparison. Keys: md5 hex; values: direction.
DIR_HASHES = {
    '8da090c135ff029f3b5e19f4c44f73c8': 'u',
    'cb0eaa639b2117a69a81af3d8c1496a1': 'd',
    '315ce8665e781dabcd1eb09d3e604803': 'l',
    '38bd9dda695098c7dfad74c921923a7d': 'lu',
    '502e51dbabf411beba2dcd55fd38ebbd': 'ld',
    '2b2387f566f6a03ed594d4d7cfda471f': 'r',
    '78dc29045d587ad054c7353732df53c5': 'ru',
    '23ef93e6b0e0df0e15b66667c99a5fb4': 'rd',
}

# Fallback channel order, used only when the model carries no ``names``
# metadata. ``WULU_ICON_DIRECTIONS`` (comma-separated) overrides it.
DIR_NAMES = os.environ.get('WULU_ICON_DIRECTIONS', 'u,d,l,r,lu,ld,ru,rd').split(',')
