#!/bin/bash
# The Python for zack-d's measuring and finishing scripts (numpy, opencv, scipy, Pillow).
# Prints the interpreter to use as $ZPY; creates ~/.venvs/zack-d only if no suitable one exists.
#   ZPY=$(bash $ZD/scripts/setup_env.sh)
# (The engine's Blender modules use Blender's own Python; tests/test_easing.py and plan_shots.py need plain python3.)
set -e
for p in "$HOME/ZackDFilmsStyle/.venv/bin/python" "$HOME/.venvs/zack-d/bin/python"; do
  if [ -x "$p" ] && "$p" -c "import cv2, numpy, scipy, PIL" 2>/dev/null; then echo "$p"; exit 0; fi
done
V="$HOME/.venvs/zack-d"
if command -v uv >/dev/null 2>&1; then
  uv venv -q --python 3.12 "$V" >&2 && uv pip install -q --python "$V/bin/python" opencv-python-headless numpy scipy pillow >&2
else
  python3 -m venv "$V" >&2 && "$V/bin/pip" install -q opencv-python-headless numpy scipy pillow >&2
fi
echo "$V/bin/python"
