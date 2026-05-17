import argparse
from pathlib import Path

from pipeline import compute_emissions, get_repo_root


def main() -> None:
    parser = argparse.ArgumentParser(description="Compute emissions for a flow directory.")
    parser.add_argument("--flow-dir", type=str, required=True, help="Flow directory to process")
    parser.add_argument("--output-dir", type=str, required=True, help="Output directory")
    args = parser.parse_args()

    flow_dir = Path(args.flow_dir)
    output_dir = Path(args.output_dir)
    if not flow_dir.is_absolute():
        flow_dir = get_repo_root() / flow_dir
    if not output_dir.is_absolute():
        output_dir = get_repo_root() / output_dir

    if not flow_dir.exists():
        raise SystemExit(f"Flow directory not found: {flow_dir}")

    compute_emissions(flow_dir, output_dir)
    print("Done")


if __name__ == "__main__":
    main()
    # For testing, you can run the script with the following command:
    # python all_emissions.py --flow-dir=flows/flow1 --output-dir=