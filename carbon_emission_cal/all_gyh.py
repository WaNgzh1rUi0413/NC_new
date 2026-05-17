import argparse
from pathlib import Path

from pipeline import get_repo_root, normalize_emissions


def main() -> None:
    parser = argparse.ArgumentParser(description="Normalize emissions for updated files.")
    parser.add_argument("--updated-dir", type=str, required=True, help="Directory with updated_*.csv")
    args = parser.parse_args()

    updated_dir = Path(args.updated_dir)
    if not updated_dir.is_absolute():
        updated_dir = get_repo_root() / updated_dir

    if not updated_dir.exists():
        raise SystemExit(f"Updated directory not found: {updated_dir}")

    normalize_emissions(updated_dir)
    print("Done")


if __name__ == "__main__":
    main()