from pathlib import Path
import figure6_engine as engine


def run(panel):
    engine.configure_style()
    engine.OUTPUT_DIR = Path(__file__).resolve().parent.parent / "figures" / "submission_check" / panel
    engine.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    metadata, emission_long = engine.load_metadata()
    if panel == "Figure6b":
        engine.plot_6d_shap_mechanism(engine.load_shap_shares(metadata))
    elif panel == "Figure6c":
        engine.plot_6a_global_distribution(metadata, engine.gpd.read_file(engine.WORLD_PATH))
    elif panel == "Figure6d":
        engine.plot_6b_emission_trajectories(emission_long, engine.emission_tests(emission_long))
    elif panel == "Figure6e":
        data = engine.load_interventions(metadata)
        engine.plot_6e_intervention_distributions(data, engine.intervention_tests(data))
    else:
        raise ValueError(panel)

