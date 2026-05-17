from pathlib import Path

from pipeline import get_repo_root, run_pipeline
import warnings
warnings.filterwarnings("ignore")

def main() -> None:
    repo_root = get_repo_root()
    flow_root = repo_root / "flow"
    output_root = repo_root / "carbon_emission_cal" / "output"
    run_pipeline(flow_root, output_root, suffix_filter=None)


if __name__ == "__main__":
    main()
