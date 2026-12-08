"""zdstyle: a reusable animation style engine for vertical 3D explainer/story Shorts, built
from measurements of 42 reference Shorts (see ~/ZackDFilmsStyle/bible).

Pure-Python modules (usable anywhere): config, easing, timing.
Blender modules (import inside Blender 5.x): camera, look, fx, templates.
Finishing (project venv with Pillow + ffmpeg): ../finish.py
"""
from . import config, easing, timing  # noqa: F401
