#!/bin/bash
# Prints a Python that has numpy and Pillow (what overlay.py, mix.py, finish.py and transcribe.py's re-timing need).
#   PY=$(bash $YH/scripts/pyenv.sh)
# It only looks; it never installs. The skill's own ~/.venvs/yarnhub comes first: made on 7 Dec 2026 with the user's
# OK, Python 3.12 with the versions the skill was tested on. If none is found it says so and exits 1. Making the venv
# again downloads packages, which needs the user's OK first:
#   /opt/homebrew/bin/python3.12 -m venv ~/.venvs/yarnhub
#   ~/.venvs/yarnhub/bin/pip install numpy==2.4.6 pillow==12.3.0 scipy==1.18.0
for p in "$YH_PY" "$HOME/.venvs/yarnhub/bin/python" "$HOME/echoforge/engine/.venv/bin/python" \
         "$HOME/ZackDFilmsStyle/.venv/bin/python" "$(command -v python3)"; do
    [ -n "$p" ] && [ -x "$p" ] || continue
    if "$p" -I -c "import numpy, PIL" 2>/dev/null; then
        echo "$p"
        exit 0
    fi
done
echo "pyenv.sh: no Python with numpy and Pillow found; ask the user before installing anything" >&2
exit 1
