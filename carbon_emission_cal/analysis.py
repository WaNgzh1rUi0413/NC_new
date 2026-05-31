import argparse
from pathlib import Path

from pipeline import analyze_groups, discover_flow_dirs, get_repo_root


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze normalized carbon results.")
    parser.add_argument("--flow-root", type=str, required=True, help="Flow root directory")
    parser.add_argument("--output-root", type=str, required=True, help="Output root directory")
    args = parser.parse_args()

    flow_root = Path(args.flow_root)
    output_root = Path(args.output_root)
    if not flow_root.is_absolute():
        flow_root = get_repo_root() / flow_root
    if not output_root.is_absolute():
        output_root = get_repo_root() / output_root

    groups = discover_flow_dirs(flow_root)
    analyze_groups(output_root, groups, flow_root)
    print("Done")


if __name__ == "__main__":
    main()


