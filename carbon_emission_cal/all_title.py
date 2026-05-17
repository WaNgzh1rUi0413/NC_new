import argparse
from pathlib import Path

from pipeline import ensure_flow_header, get_repo_root


def main() -> None:
    parser = argparse.ArgumentParser(description="Add headers to flow CSV files.")
    parser.add_argument("--flow-dir", type=str, required=True, help="Flow directory to process")
    args = parser.parse_args()

    flow_dir = Path(args.flow_dir)
    if not flow_dir.is_absolute():
        flow_dir = get_repo_root() / flow_dir

    if not flow_dir.exists():
        raise SystemExit(f"Flow directory not found: {flow_dir}")

    ensure_flow_header(flow_dir)
    print("Done")


if __name__ == "__main__":
    main()