"""
Cluster cities by road-network features instead of carbon emissions.

This is the feature-based counterpart of cluster_all_scenarios.py:
- use Average capacity, Average speed limit, Average degree, Density
- standardize features before clustering
- evaluate multiple clustering methods
- choose k by silhouette score where applicable
- save per-method outputs and visualizations
"""

from __future__ import annotations

import argparse
from pathlib import Path

import jenkspy
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering, DBSCAN, KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import calinski_harabasz_score, davies_bouldin_score, silhouette_score
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler
from sklearn_extra.cluster import KMedoids


FEATURE_COLUMNS = [
    "Average capacity",
    "Average speed limit",
    "Average degree",
    "Density",
]
ANALYSIS_TYPE = "FEATURES"
METHODS = ["kmeans", "hierarchical", "kmedoids", "jenks", "dbscan"]


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def parse_args() -> argparse.Namespace:
    root = project_root()
    parser = argparse.ArgumentParser(
        description="Cluster cities by standardized road-network features."
    )
    parser.add_argument("--input", type=Path, default=root / "data" / "数据_0307.xlsx")
    parser.add_argument("--sheet", default="Sheet3")
    parser.add_argument("--output-dir", type=Path, default=root / "cluster" / "cluster_result")
    parser.add_argument("--max-k", type=int, default=10)
    parser.add_argument("--eps", type=float, default=0.55)
    parser.add_argument("--min-samples", type=int, default=5)
    parser.add_argument("--random-state", type=int, default=42)
    return parser.parse_args()


def load_data(input_path: Path, sheet_name: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = pd.read_excel(input_path, sheet_name=sheet_name)
    missing = [col for col in FEATURE_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required feature columns: {missing}")

    features = df[FEATURE_COLUMNS].apply(pd.to_numeric, errors="coerce")
    valid_mask = features.notna().all(axis=1)
    if not valid_mask.all():
        print(f"Warning: dropping {(~valid_mask).sum()} rows with missing/non-numeric features.")

    return df.loc[valid_mask].copy(), features.loc[valid_mask].copy()


def label_strength(labels: np.ndarray, scaled_features: np.ndarray) -> dict[int, int]:
    valid_labels = sorted(label for label in np.unique(labels) if label != -1)
    strengths = []
    for label in valid_labels:
        strengths.append((label, scaled_features[labels == label].mean()))
    strengths.sort(key=lambda item: item[1])
    return {old_label: new_label for new_label, (old_label, _) in enumerate(strengths)}


def reorder_labels(labels: np.ndarray, scaled_features: np.ndarray) -> np.ndarray:
    labels = labels.copy()
    mapping = label_strength(labels, scaled_features)
    reordered = np.full_like(labels, fill_value=-1)
    for old_label, new_label in mapping.items():
        reordered[labels == old_label] = new_label
    return reordered


def jenks_labels(values: np.ndarray, n_clusters: int) -> np.ndarray:
    try:
        breaks = jenkspy.jenks_breaks(values, n_classes=n_clusters)
        return np.digitize(values, breaks[1:-1])
    except Exception as exc:
        print(f"Warning: Jenks failed ({exc}); falling back to equal-width bins.")
        return pd.cut(values, bins=n_clusters, labels=False).astype(int).to_numpy()


def fit_labels(
    method: str,
    scaled_features: np.ndarray,
    n_clusters: int | None,
    eps: float,
    min_samples: int,
    random_state: int,
    pca1: np.ndarray,
) -> np.ndarray:
    if method == "kmeans":
        model = KMeans(n_clusters=n_clusters, random_state=random_state, n_init=10)
        labels = model.fit_predict(scaled_features)
    elif method == "hierarchical":
        model = AgglomerativeClustering(n_clusters=n_clusters, linkage="ward")
        labels = model.fit_predict(scaled_features)
    elif method == "kmedoids":
        model = KMedoids(n_clusters=n_clusters, random_state=random_state, method="pam")
        labels = model.fit_predict(scaled_features)
    elif method == "jenks":
        labels = jenks_labels(pca1, n_clusters)
    elif method == "dbscan":
        model = DBSCAN(eps=eps, min_samples=min_samples)
        labels = model.fit_predict(scaled_features)
    else:
        raise ValueError(f"Unknown method: {method}")

    return reorder_labels(np.asarray(labels, dtype=int), scaled_features)


def clustering_metrics(scaled_features: np.ndarray, labels: np.ndarray) -> dict[str, float]:
    valid = labels != -1
    valid_labels = labels[valid]
    n_clusters = len(np.unique(valid_labels))
    if n_clusters <= 1 or n_clusters >= valid.sum():
        return {
            "silhouette_score": -999.0,
            "calinski_harabasz_score": -999.0,
            "davies_bouldin_score": -999.0,
        }
    return {
        "silhouette_score": float(silhouette_score(scaled_features[valid], valid_labels)),
        "calinski_harabasz_score": float(calinski_harabasz_score(scaled_features[valid], valid_labels)),
        "davies_bouldin_score": float(davies_bouldin_score(scaled_features[valid], valid_labels)),
    }


def choose_best_k(
    method: str,
    scaled_features: np.ndarray,
    pca1: np.ndarray,
    max_k: int,
    random_state: int,
) -> tuple[int, pd.DataFrame]:
    max_valid_k = min(max_k, scaled_features.shape[0] - 1)
    rows = []
    for k in range(2, max_valid_k + 1):
        labels = fit_labels(
            method=method,
            scaled_features=scaled_features,
            n_clusters=k,
            eps=0.55,
            min_samples=5,
            random_state=random_state,
            pca1=pca1,
        )
        metrics = clustering_metrics(scaled_features, labels)
        rows.append({"k": k, **metrics})

    evaluation = pd.DataFrame(rows)
    best = evaluation.sort_values(
        ["silhouette_score", "calinski_harabasz_score", "davies_bouldin_score"],
        ascending=[False, False, True],
    ).iloc[0]
    return int(best["k"]), evaluation


def save_silhouette_plot(method: str, evaluation: pd.DataFrame, best_k: int, output_dir: Path) -> None:
    plt.figure(figsize=(10, 6))
    plt.plot(
        evaluation["k"],
        evaluation["silhouette_score"],
        "o-",
        linewidth=2.4,
        markersize=7,
        color="#4E79A7",
    )
    best_score = evaluation.loc[evaluation["k"] == best_k, "silhouette_score"].iloc[0]
    plt.scatter([best_k], [best_score], s=140, color="#E15759", zorder=3, label=f"Best k={best_k}")
    plt.xlabel("Number of clusters (k)")
    plt.ylabel("Silhouette score")
    plt.title(f"{method.upper()} silhouette analysis ({ANALYSIS_TYPE})")
    plt.xticks(evaluation["k"])
    plt.grid(True, alpha=0.25, linestyle="--")
    plt.legend()
    plt.tight_layout()
    path = output_dir / f"{method}_silhouette_analysis_{ANALYSIS_TYPE}.png"
    plt.savefig(path, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"  Saved silhouette plot: {path}")


def save_k_distance_plot(scaled_features: np.ndarray, min_samples: int, output_dir: Path) -> None:
    neighbors = NearestNeighbors(n_neighbors=min_samples)
    neighbors.fit(scaled_features)
    distances, _ = neighbors.kneighbors(scaled_features)
    k_distances = np.sort(distances[:, -1])

    plt.figure(figsize=(10, 6))
    plt.plot(k_distances, linewidth=2.2, color="#59A14F")
    plt.xlabel("Points sorted by distance")
    plt.ylabel(f"{min_samples}-NN distance")
    plt.title(f"DBSCAN k-distance plot ({ANALYSIS_TYPE})")
    plt.grid(True, alpha=0.25, linestyle="--")
    plt.tight_layout()
    path = output_dir / f"dbscan_k_distance_{ANALYSIS_TYPE}.png"
    plt.savefig(path, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"  Saved DBSCAN k-distance plot: {path}")


def save_pca_plot(
    method: str,
    result_df: pd.DataFrame,
    pca_features: np.ndarray,
    output_dir: Path,
) -> None:
    plot_df = result_df.copy()
    plot_df["PC1"] = pca_features[:, 0]
    plot_df["PC2"] = pca_features[:, 1]

    plt.figure(figsize=(9, 7))
    for label in sorted(plot_df["Cluster"].dropna().unique()):
        subset = plot_df[plot_df["Cluster"] == label]
        name = "Noise" if label == -1 else f"Cluster {int(label)}"
        plt.scatter(subset["PC1"], subset["PC2"], s=42, alpha=0.8, label=name)
    plt.xlabel("PC1")
    plt.ylabel("PC2")
    plt.title(f"{method.upper()} clusters on standardized feature PCA")
    plt.legend()
    plt.grid(True, alpha=0.2, linestyle="--")
    plt.tight_layout()
    path = output_dir / f"{method}_pca_clusters_{ANALYSIS_TYPE}.png"
    plt.savefig(path, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"  Saved PCA cluster plot: {path}")


def save_method_comparison(summary: pd.DataFrame, output_dir: Path) -> None:
    csv_path = output_dir / f"clustering_method_comparison_{ANALYSIS_TYPE}.csv"
    summary.to_csv(csv_path, index=False, encoding="utf-8-sig")

    valid = summary[summary["silhouette_score"] != -999].copy()
    if valid.empty:
        return

    plt.figure(figsize=(10, 6))
    plt.bar(valid["method"], valid["silhouette_score"], color="#4E79A7", alpha=0.85)
    plt.xlabel("Method")
    plt.ylabel("Silhouette score")
    plt.title(f"Clustering method comparison ({ANALYSIS_TYPE})")
    plt.grid(axis="y", alpha=0.25, linestyle="--")
    plt.tight_layout()
    png_path = output_dir / f"clustering_method_comparison_{ANALYSIS_TYPE}.png"
    plt.savefig(png_path, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"Saved method comparison: {csv_path}")
    print(f"Saved method comparison plot: {png_path}")


def make_result_df(original_df: pd.DataFrame, scaled_df: pd.DataFrame, labels: np.ndarray) -> pd.DataFrame:
    id_cols = [col for col in ["NO", "City", "Country", "Continent"] if col in original_df.columns]
    result = original_df[id_cols + FEATURE_COLUMNS].copy()
    for col in FEATURE_COLUMNS:
        result[f"{col}_scaled"] = scaled_df[col].to_numpy()
    result["Cluster"] = labels
    return result


def run() -> None:
    args = parse_args()
    if args.max_k < 2:
        raise ValueError("--max-k must be at least 2")

    output_dir = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    original_df, feature_df = load_data(args.input, args.sheet)
    scaler = StandardScaler()
    scaled_features = scaler.fit_transform(feature_df)
    scaled_df = pd.DataFrame(scaled_features, columns=FEATURE_COLUMNS, index=feature_df.index)

    pca = PCA(n_components=2, random_state=args.random_state)
    pca_features = pca.fit_transform(scaled_features)
    pca1 = pca_features[:, 0]

    save_k_distance_plot(scaled_features, args.min_samples, output_dir)

    results = {}
    summary_rows = []

    print("Start feature-based clustering method comparison...")
    print("=" * 72)
    print(f"Features after StandardScaler normalization: {FEATURE_COLUMNS}")

    for method in METHODS:
        print(f"\nTesting method: {method.upper()}")
        try:
            best_k = None
            k_eval = pd.DataFrame()
            if method in {"kmeans", "hierarchical", "kmedoids", "jenks"}:
                best_k, k_eval = choose_best_k(
                    method=method,
                    scaled_features=scaled_features,
                    pca1=pca1,
                    max_k=args.max_k,
                    random_state=args.random_state,
                )
                k_eval_path = output_dir / f"{method}_k_evaluation_{ANALYSIS_TYPE}.csv"
                k_eval.to_csv(k_eval_path, index=False, encoding="utf-8-sig")
                save_silhouette_plot(method, k_eval, best_k, output_dir)
                labels = fit_labels(
                    method=method,
                    scaled_features=scaled_features,
                    n_clusters=best_k,
                    eps=args.eps,
                    min_samples=args.min_samples,
                    random_state=args.random_state,
                    pca1=pca1,
                )
                n_clusters = best_k
            else:
                labels = fit_labels(
                    method=method,
                    scaled_features=scaled_features,
                    n_clusters=None,
                    eps=args.eps,
                    min_samples=args.min_samples,
                    random_state=args.random_state,
                    pca1=pca1,
                )
                n_clusters = len([label for label in np.unique(labels) if label != -1])

            metrics = clustering_metrics(scaled_features, labels)
            result_df = make_result_df(original_df, scaled_df, labels)
            result_path = output_dir / f"clustered_data_{method}_{n_clusters}_clusters_{ANALYSIS_TYPE}.xlsx"
            result_df.to_excel(result_path, index=False)
            save_pca_plot(method, result_df, pca_features, output_dir)

            centers = result_df[result_df["Cluster"] != -1].groupby("Cluster")[
                FEATURE_COLUMNS + [f"{col}_scaled" for col in FEATURE_COLUMNS]
            ].mean()
            centers_path = output_dir / f"cluster_centers_{method}_{n_clusters}_clusters_{ANALYSIS_TYPE}.csv"
            centers.to_csv(centers_path, encoding="utf-8-sig")

            noise_points = int((labels == -1).sum())
            summary_rows.append(
                {
                    "method": method,
                    "optimal_k": best_k if best_k is not None else np.nan,
                    "n_clusters_found": n_clusters,
                    "noise_points": noise_points,
                    **metrics,
                }
            )
            results[method] = {"labels": labels, "metrics": metrics, "result_df": result_df}

            print(f"  Saved clustered data: {result_path}")
            print(f"  Saved cluster centers: {centers_path}")
            if best_k is not None:
                print(f"  Best k: {best_k}")
            print(f"  Clusters found: {n_clusters}; noise points: {noise_points}")
            print(f"  Silhouette: {metrics['silhouette_score']:.4f}")
            print(f"  CH: {metrics['calinski_harabasz_score']:.2f}")
            print(f"  DB: {metrics['davies_bouldin_score']:.4f}")
        except Exception as exc:
            print(f"  Error: {exc}")
            summary_rows.append(
                {
                    "method": method,
                    "optimal_k": np.nan,
                    "n_clusters_found": np.nan,
                    "noise_points": np.nan,
                    "silhouette_score": -999.0,
                    "calinski_harabasz_score": -999.0,
                    "davies_bouldin_score": -999.0,
                    "error": str(exc),
                }
            )

    summary = pd.DataFrame(summary_rows)
    save_method_comparison(summary, output_dir)

    valid = summary[summary["silhouette_score"] != -999]
    if not valid.empty:
        best = valid.sort_values(
            ["silhouette_score", "calinski_harabasz_score"],
            ascending=[False, False],
        ).iloc[0]
        print("\n" + "=" * 72)
        print("Feature-based clustering summary:")
        print(summary.to_string(index=False))
        print(f"\nRecommended method: {best['method'].upper()}")


if __name__ == "__main__":
    run()
