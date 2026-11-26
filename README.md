# Physical Interfaces / Human–robot interaction
winter term 2025/2026

Technical University of Applied Sciences Augsburg, Prof. Andreas Muxel

# Python setup (uv)
In the project folder, double-click `setup.command` (macOS) or `setup.bat` (Windows). It installs [uv](https://docs.astral.sh/uv/) if needed, creates a Python 3.12 environment in `.venv` and installs `ur-rtde` and `python-osc`. Running it again is safe.

If macOS blocks the file: System Settings → Privacy & Security → **Open Anyway**, or run `bash setup.command` in a terminal. On Windows: **More info → Run anyway**.

Then, in a terminal in the project folder:

macOS:
```bash
source .venv/bin/activate
cd Python/RTDE_OSC_write/src
python main.py --driverobot --docker
```

Windows: `.venv\Scripts\activate.bat`, then the same `cd` and `python` lines (with `\`).

In VS Code, open the project folder and choose the `.venv` interpreter (Python: Select Interpreter).

# How to use robot (UR5e)
visit https://github.com/HybridThingsLab/protobase/wiki/Robotics
