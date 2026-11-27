from __future__ import annotations

import subprocess
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent


def run(script: str, *args: str) -> None:
    command = [sys.executable, str(HERE / script), *args]
    subprocess.run(command, cwd=HERE.parents[1], check=True)


def main() -> None:
    run("bubble_2d.py", "--od", "all")
    run("shap_reference_style.py", "--od", "10", "--max-models", "all")
    run("shap_demand_transition.py")


if __name__ == "__main__":
    main()
