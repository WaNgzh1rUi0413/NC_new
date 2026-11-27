from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
MONTAGE_SCRIPT = ROOT_DIR / "visualizers" / "reconstruction_emissions_montage.py"
DEFAULT_CITY_IDS = [30, 128, 91, 112, 120, 88]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Reproduce the six continent-representative reconstruction heatmaps."
    )
    parser.add_argument(
        "--city-ids",
        type=int,
        nargs="+",
        default=DEFAULT_CITY_IDS,
        help="City IDs to render. Defaults to the six documented representative cities.",
    )
    parser.add_argument("--revision-label", default="revise_10pct")
    parser.add_argument(
        "--experiment-groups",
        default=None,
        help="Optional comma-separated neighbor_seed groups.",
    )
    args = parser.parse_args()

    for city_id in args.city_ids:
        command = [
            sys.executable,
            str(MONTAGE_SCRIPT),
            "--revision-label",
            args.revision_label,
            "--city-id",
            str(city_id),
            "--shared-edges-only",
        ]
        if args.experiment_groups:
            command.extend(["--experiment-groups", args.experiment_groups])
        print(f"Rendering City {city_id}...")
        subprocess.run(command, cwd=ROOT_DIR, check=True)


if __name__ == "__main__":
    main()
