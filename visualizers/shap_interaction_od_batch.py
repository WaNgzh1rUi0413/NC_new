from __future__ import annotations

import os

import shap_conditional_scatter
import shap_interaction_matrix
import model_response_surface


OD_KINDS = [item.strip() for item in os.environ.get("SHAP_OD_KINDS", "OD,5OD,10OD").split(",") if item.strip()]
MODEL_TYPE = os.environ.get("SHAP_MODEL_TYPE", "xgboost")
MAX_MODELS = int(os.environ.get("SHAP_MAX_MODELS", "5"))


def run_module(module, od_kind: str) -> None:
    module.OD_KIND = od_kind
    module.MODEL_TYPE = MODEL_TYPE
    module.MAX_MODELS = MAX_MODELS
    module.main()


def main() -> None:
    for od_kind in OD_KINDS:
        print(f"\n=== SHAP interaction figures for {od_kind} ===")
        run_module(shap_interaction_matrix, od_kind)
        run_module(shap_conditional_scatter, od_kind)
        run_module(model_response_surface, od_kind)


if __name__ == "__main__":
    main()
