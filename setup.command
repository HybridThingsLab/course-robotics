#!/bin/bash
# One-time setup on macOS: double-click this file in Finder (or run `bash setup.command`).
# Installs uv if needed, creates the project's Python environment (.venv), installs
# ur-rtde and python-osc, then checks that they can be imported.
# Safe to run again: steps that are already done are skipped or quick.

cd "$(dirname "$0")" || exit 1

step() { printf '\n\033[1m== %s\033[0m\n' "$1"; }
fail() {
    printf '\n\033[31mSetup stopped: %s\033[0m\n' "$1"
    echo "Details are above."
    exit 1
}

step "1/4  uv (manages Python)"
export PATH="$HOME/.local/bin:$PATH"
if command -v uv >/dev/null 2>&1; then
    echo "uv is installed: $(uv --version)"
else
    echo "Installing uv from astral.sh ..."
    curl -LsSf https://astral.sh/uv/install.sh | sh || fail "uv could not be installed"
    command -v uv >/dev/null 2>&1 || fail "uv was installed but can't be found"
fi

step "2/4  Python environment (.venv)"
if [ -x .venv/bin/python ]; then
    echo "Already there - keeping it. (To start fresh, delete the .venv folder and run this again.)"
else
    uv venv --python 3.12 --managed-python || fail "the environment could not be created"
fi

step "3/4  Robot libraries: ur-rtde and python-osc"
if [ "$(uname -m)" != "arm64" ]; then
    echo "Note: this is an Intel Mac. ur-rtde has no ready-made package for it and is built"
    echo "from source, which needs cmake and boost (for example: brew install cmake boost)."
fi
uv pip install --python .venv/bin/python -r pyproject.toml || fail "the installation failed"

step "4/4  Check: import the libraries"
.venv/bin/python -c "import rtde_control, rtde_receive, pythonosc; print('ur-rtde and python-osc are ready')" \
    || fail "the libraries could not be imported"

printf '\n\033[32mSetup complete.\033[0m\n'
echo "Start the scripts in a terminal in the project folder:"
echo "  source .venv/bin/activate"
echo "  cd Python/RTDE_OSC_write/src && python main.py --driverobot --docker"
echo "In VS Code, open the project folder and pick the interpreter in .venv."
