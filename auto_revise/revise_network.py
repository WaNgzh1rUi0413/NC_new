import argparse
import math
import os
from dataclasses import dataclass
from typing import Dict, Iterable, List, Tuple

import numpy as np
import pandas as pd
import warnings
warnings.filterwarnings("ignore")
from visualize_network import visualize_before_after
from realistic_builder import build_congested_edge_network, build_realistic_network
from neighbor_experiments import NEIGHBOR_EXPERIMENTS, NODE_OFFSET_FACTOR, derive_random_seed

try:
    from tqdm import tqdm
except ImportError:  # pragma: no cover - optional dependency
    def tqdm(iterable=None, **kwargs):
        return iterable if iterable is not None else range(kwargs.get("total", 0))

BASE_DIR = r"e:\PycharmProjects\NC_new"
NETWORK_DIR = os.path.join(BASE_DIR, "network")
FLOW_DIR = os.path.join(BASE_DIR, "flow", "flow10")
OUTPUT_DIR = os.path.join(BASE_DIR, "auto_revise", "output")
VIS_DIR = os.path.join(OUTPUT_DIR, "visualizations")

TOP_CONGESTED_PERCENT = 0.10
CAPACITY_MULTIPLIER = 1.2
SPEED_LIMIT_MULTIPLIER = 1.2
MAX_EXTRA_PER_NEW = 3
MAX_DEGREE = 4


def recalculate_free_flow_time(length: pd.Series, speed_limit: pd.Series, fallback: pd.Series) -> pd.Series:
    valid_speed = speed_limit > 0
    updated = fallback.copy()
    updated.loc[valid_speed] = length.loc[valid_speed] / speed_limit.loc[valid_speed] / 3600.0
    return updated


@dataclass
class EdgeTemplate:
    length: float
    capacity: float
    free_flow_time: float
    speed_limit: float
    attr6: float
    attr7: float


@dataclass
class RevisionResult:
    city_id: int
    scenario: str
    experiment_group: str
    neighbor_seed: int
    n_old: int
    e_old: int
    n_new: int
    e_new: int
    delta_n: int
    delta_e: int
    delta_e_actual: int
    density_old: float
    density_new: float
    avg_degree_old: float
    avg_degree_new: float


@dataclass
class RevisionOutput:
    result: RevisionResult
    original_node: str
    original_link: str
    revised_node: str
    revised_link: str
    scenario: str
    city_id: int
    experiment_group: str


def read_nodes(path: str) -> pd.DataFrame:
    nodes = pd.read_csv(path, header=None)
    nodes.columns = ["node_id", "x", "y"]
    return nodes


def read_links(path: str) -> pd.DataFrame:
    links = pd.read_csv(path, header=None)
    links.columns = [
        "from",
        "to",
        "length",
        "capacity",
        "free_flow_time",
        "speed_limit",
        "attr6",
        "attr7",
    ]
    return links


def read_flow(path: str) -> pd.DataFrame:
    # First two lines are metadata like AvePathNum and ConLinkPer
    flow = pd.read_csv(path, header=None, skiprows=2)
    flow.columns = [
        "from",
        "to",
        "length",
        "capacity",
        "free_flow_time",
        "speed_limit",
        "attr6",
        "attr7",
        "flow",
        "time",
        "speed",
    ]
    return flow


def find_flow_path(city_id: int) -> str:
    candidates = [
        os.path.join(FLOW_DIR, f"{city_id}-original_flow.csv"),
        os.path.join(FLOW_DIR, f"{city_id}_flow.csv"),
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return candidates[0]


def build_template_map(flow: pd.DataFrame, fallback: EdgeTemplate) -> Dict[int, EdgeTemplate]:
    flow = flow.copy()
    flow["ratio"] = flow["flow"] / flow["capacity"].replace(0, np.nan)
    flow["ratio"] = flow["ratio"].fillna(0)

    templates: Dict[int, EdgeTemplate] = {}
    for node_col in ["from", "to"]:
        grouped = flow.sort_values("ratio", ascending=False).groupby(node_col)
        for node_id, group in grouped:
            if node_id in templates:
                continue
            row = group.iloc[0]
            templates[int(node_id)] = EdgeTemplate(
                length=float(row["length"]),
                capacity=float(row["capacity"]),
                free_flow_time=float(row["free_flow_time"]),
                speed_limit=float(row["speed_limit"]),
                attr6=float(row["attr6"]),
                attr7=float(row["attr7"]),
            )
    return templates


def compute_node_congestion(flow: pd.DataFrame) -> pd.Series:
    flow = flow.copy()
    flow["ratio"] = flow["flow"] / flow["capacity"].replace(0, np.nan)
    flow["ratio"] = flow["ratio"].fillna(0)

    from_scores = flow[["from", "ratio"]].rename(columns={"from": "node"})
    to_scores = flow[["to", "ratio"]].rename(columns={"to": "node"})
    all_scores = pd.concat([from_scores, to_scores], axis=0, ignore_index=True)
    return all_scores.groupby("node")["ratio"].mean()


def pick_top_nodes(node_scores: pd.Series, nodes: Iterable[int], percent: float) -> List[int]:
    node_scores = node_scores.reindex(list(nodes)).fillna(0)
    top_n = max(1, math.ceil(len(node_scores) * percent))
    return node_scores.sort_values(ascending=False).head(top_n).index.astype(int).tolist()



def calc_delta_e_density(density_old: float, n_old: int, e_old: int, delta_n: int) -> int:
    n_new = n_old + delta_n
    e_needed = density_old * n_new * (n_new - 1) / 2
    return int(round(e_needed - e_old))


def calc_delta_e_avg_degree(avg_degree_old: float, delta_n: int) -> int:
    e_needed = avg_degree_old * delta_n / 2
    return int(round(e_needed))


def make_new_nodes(
    nodes: pd.DataFrame,
    base_nodes: List[int],
    delta_n: int,
) -> Tuple[pd.DataFrame, List[int], Dict[int, int]]:
    node_lookup = nodes.set_index("node_id")[["x", "y"]]
    max_id = int(nodes["node_id"].max())

    new_rows = []
    new_ids: List[int] = []
    base_map: Dict[int, int] = {}

    for i in range(delta_n):
        base = base_nodes[i % len(base_nodes)]
        base_x, base_y = node_lookup.loc[base]
        new_id = max_id + 1 + i
        offset = 5.0 + (i % 5) * 0.5
        new_rows.append([new_id, base_x + offset, base_y + offset])
        new_ids.append(new_id)
        base_map[new_id] = base

    new_nodes = pd.DataFrame(new_rows, columns=["node_id", "x", "y"])
    return new_nodes, new_ids, base_map


def build_edge_key(a: int, b: int) -> Tuple[int, int]:
    return (a, b) if a <= b else (b, a)


def build_ratio_map(flow: pd.DataFrame) -> Dict[Tuple[int, int], float]:
    flow = flow.copy()
    flow["ratio"] = flow["flow"] / flow["capacity"].replace(0, np.nan)
    flow["ratio"] = flow["ratio"].fillna(0.0)
    ratio_map: Dict[Tuple[int, int], float] = {}
    for a, b, r in flow[["from", "to", "ratio"]].values:
        ra = float(r)
        ratio_map[(int(a), int(b))] = ra
        ratio_map[(int(b), int(a))] = ra
    return ratio_map


def build_edge_ratio_list(flow: pd.DataFrame, links: pd.DataFrame) -> List[Tuple[int, int, float]]:
    flow = flow.copy()
    ratio_map = build_ratio_map(flow)
    seen = set()
    edge_list = []
    for u, v in links[["from", "to"]].values:
        u = int(u)
        v = int(v)
        key = build_edge_key(u, v)
        if key in seen:
            continue
        seen.add(key)
        ratio = ratio_map.get((u, v), ratio_map.get((v, u), 0.0))
        edge_list.append((u, v, float(ratio)))
    edge_list.sort(key=lambda x: x[2], reverse=True)
    return edge_list


def pick_top_edges(
    flow: pd.DataFrame,
    links: pd.DataFrame,
    percent: float,
) -> List[Tuple[int, int, float]]:
    edge_list = build_edge_ratio_list(flow, links)
    if not edge_list:
        return []
    top_n = max(1, math.ceil(len(edge_list) * percent))
    return edge_list[:top_n]


def make_new_edges(
    links: pd.DataFrame,
    new_ids: List[int],
    base_map: Dict[int, int],
    base_nodes: List[int],
    delta_e: int,
    templates: Dict[int, EdgeTemplate],
    fallback: EdgeTemplate,
) -> pd.DataFrame:
    existing = set(build_edge_key(int(a), int(b)) for a, b in links[["from", "to"]].values)

    new_rows = []
    used_edges = set()

    def add_edge(u: int, v: int) -> bool:
        key = build_edge_key(u, v)
        if key in existing or key in used_edges or u == v:
            return False
        template = templates.get(v, templates.get(u, fallback))
        new_rows.append(
            [
                u,
                v,
                template.length,
                template.capacity,
                template.free_flow_time,
                template.speed_limit,
                template.attr6,
                template.attr7,
            ]
        )
        used_edges.add(key)
        return True

    # First, connect each new node to its base congested node
    for new_id in new_ids:
        if len(new_rows) >= delta_e:
            break
        add_edge(new_id, base_map[new_id])

    # Add remaining edges by connecting new nodes to top congested nodes
    if len(new_rows) < delta_e:
        attempts = 0
        max_attempts = delta_e * 20
        i = 0
        while len(new_rows) < delta_e and attempts < max_attempts:
            new_id = new_ids[i % len(new_ids)]
            target = base_nodes[(i // len(new_ids)) % len(base_nodes)]
            add_edge(new_id, target)
            i += 1
            attempts += 1

    return pd.DataFrame(
        new_rows,
        columns=[
            "from",
            "to",
            "length",
            "capacity",
            "free_flow_time",
            "speed_limit",
            "attr6",
            "attr7",
        ],
    )


def calc_max_density_preserving_nodes(density_old: float, n_old: int, max_degree: int) -> int:
    if density_old <= 0 or max_degree <= 0:
        return 10**9
    max_n_new = int(math.floor(1.0 + max_degree / density_old))
    return max(0, max_n_new - n_old)


def revise_city(
    city_id: int,
    scenario: str,
    revision_strategy: str = "edge_count",
    experiment_group: str = "neighbor_seed_01",
    neighbor_seed: int = 101,
) -> RevisionOutput:
    node_path = os.path.join(NETWORK_DIR, f"{city_id}-original_node.csv")
    link_path = os.path.join(NETWORK_DIR, f"{city_id}-original_link.csv")
    flow_path = find_flow_path(city_id)

    nodes = read_nodes(node_path)
    links = read_links(link_path)
    flow = read_flow(flow_path)

    n_old = len(nodes)
    e_old = len(links)
    density_old = 2 * e_old / (n_old * (n_old - 1)) if n_old > 1 else 0.0
    avg_degree_old = 2 * e_old / n_old if n_old > 0 else 0.0
    random_seed = derive_random_seed(neighbor_seed, city_id, scenario)
    if scenario in {"modified_capacity", "modified_speed_limit"}:
        delta_n = 0
        delta_e = 0
        all_nodes = nodes.copy()
        all_links = links.copy()
        if scenario == "modified_capacity":
            all_links["capacity"] = all_links["capacity"] * CAPACITY_MULTIPLIER
        else:
            all_links["speed_limit"] = all_links["speed_limit"] * SPEED_LIMIT_MULTIPLIER
            all_links["free_flow_time"] = recalculate_free_flow_time(
                all_links["length"],
                all_links["speed_limit"],
                all_links["free_flow_time"],
            )
    else:
        candidates = build_edge_ratio_list(flow, links)
        target_count = max(1, math.ceil(len(candidates) * TOP_CONGESTED_PERCENT)) if candidates else 0
        delta_n = target_count

        if scenario == "modified_density":
            # Keep average degree fixed so density changes with N.
            delta_e = calc_delta_e_avg_degree(avg_degree_old, delta_n)
        elif scenario == "modified_degree":
            # Keep density fixed so average degree changes with N.
            max_delta_n = calc_max_density_preserving_nodes(density_old, n_old, MAX_DEGREE)
            delta_n = max(0, min(delta_n, max_delta_n))
            delta_e = calc_delta_e_density(density_old, n_old, e_old, delta_n)
        else:
            raise ValueError(f"Unknown scenario: {scenario}")

        if delta_e < 0:
            delta_e = 0

        fallback = EdgeTemplate(
            length=float(links["length"].median()),
            capacity=float(links["capacity"].median()),
            free_flow_time=float(links["free_flow_time"].median()),
            speed_limit=float(links["speed_limit"].median()),
            attr6=float(links["attr6"].median()),
            attr7=float(links["attr7"].median()),
        )
        templates = build_template_map(flow, fallback)

        if not candidates or delta_n == 0:
            all_nodes = nodes.copy()
            all_links = links.copy()
            edges_added = 0
        elif revision_strategy == "congested_edges":
            all_nodes, all_links, edges_added, actual_delta_n = build_congested_edge_network(
                nodes,
                links,
                candidates,
                delta_n,
                delta_e,
                templates,
                fallback,
                node_offset_factor=NODE_OFFSET_FACTOR,
                max_extra_per_new=MAX_EXTRA_PER_NEW,
                max_degree=MAX_DEGREE,
                random_seed=random_seed,
            )
            delta_n = actual_delta_n
            if scenario == "modified_density":
                delta_e = calc_delta_e_avg_degree(avg_degree_old, delta_n)
            elif scenario == "modified_degree":
                delta_e = calc_delta_e_density(density_old, n_old, e_old, delta_n)
        else:
            all_nodes, all_links, edges_added = build_realistic_network(
                nodes,
                links,
                flow,
                [],
                delta_n,
                delta_e,
                templates,
                fallback,
                candidate_edges=candidates,
                node_offset_factor=NODE_OFFSET_FACTOR,
                max_extra_per_new=MAX_EXTRA_PER_NEW,
                max_degree=MAX_DEGREE,
                random_seed=random_seed,
            )

    if scenario == "modified_density":
        out_dir = os.path.join(OUTPUT_DIR, experiment_group, "modified_density")
    elif scenario == "modified_degree":
        out_dir = os.path.join(OUTPUT_DIR, experiment_group, "modified_degree")
    elif scenario == "modified_capacity":
        out_dir = os.path.join(OUTPUT_DIR, experiment_group, "modified_capacity")
    else:
        out_dir = os.path.join(OUTPUT_DIR, experiment_group, "modified_speed_limit")
    os.makedirs(out_dir, exist_ok=True)

    if scenario == "modified_density":
        node_name = f"{city_id}-modified_density_node.csv"
        link_name = f"{city_id}-modified_density_link.csv"
    elif scenario == "modified_degree":
        node_name = f"{city_id}-modified_degree_node.csv"
        link_name = f"{city_id}-modified_degree_link.csv"
    elif scenario == "modified_capacity":
        node_name = f"{city_id}-modified_capacity_node.csv"
        link_name = f"{city_id}-modified_capacity_link.csv"
    else:
        node_name = f"{city_id}-modified_speed_limit_node.csv"
        link_name = f"{city_id}-modified_speed_limit_link.csv"

    out_node = os.path.join(out_dir, node_name)
    out_link = os.path.join(out_dir, link_name)

    all_nodes.to_csv(out_node, header=False, index=False)
    all_links.to_csv(out_link, header=False, index=False)

    n_new = len(all_nodes)
    e_new = len(all_links)
    delta_e_actual = e_new - e_old
    density_new = 2 * e_new / (n_new * (n_new - 1)) if n_new > 1 else 0.0
    avg_degree_new = 2 * e_new / n_new if n_new > 0 else 0.0

    result = RevisionResult(
        city_id=city_id,
        scenario=scenario,
        experiment_group=experiment_group,
        neighbor_seed=neighbor_seed,
        n_old=n_old,
        e_old=e_old,
        n_new=n_new,
        e_new=e_new,
        delta_n=delta_n,
        delta_e=delta_e,
        delta_e_actual=delta_e_actual,
        density_old=density_old,
        density_new=density_new,
        avg_degree_old=avg_degree_old,
        avg_degree_new=avg_degree_new,
    )

    return RevisionOutput(
        result=result,
        original_node=node_path,
        original_link=link_path,
        revised_node=out_node,
        revised_link=out_link,
        scenario=scenario,
        city_id=city_id,
        experiment_group=experiment_group,
    )


def choose_revision_strategy() -> str:
    print("Select revision strategy:")
    print("  1. edge_count       - previous behavior: delta_n is 10% of congested edges")
    print("  2. congested_edges  - split 10% congested edges, then add edges to satisfy controls")
    choice = input("Enter 1 or 2 [default: 1]: ").strip()
    if choice == "2":
        return "congested_edges"
    return "edge_count"


def choose_city_id() -> int | None:
    raw = input("Enter city id to run one city, or press Enter to run all: ").strip()
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        print(f"Invalid city id {raw!r}; running all cities.")
        return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate revised network variants.")
    parser.add_argument(
        "--strategy",
        choices=["edge_count", "congested_edges"],
        help="Revision strategy. If omitted, prompt interactively.",
    )
    parser.add_argument("--city-id", type=int, help="Run one city only.")
    parser.add_argument("--all-cities", action="store_true", help="Run all available cities without prompting.")
    parser.add_argument("--skip-plots", action="store_true", help="Skip before/after visualization generation.")
    parser.add_argument("--plots-only", action="store_true", help="Generate visualizations from existing revised CSV files.")
    parser.add_argument(
        "--experiment-group",
        choices=[experiment_group for experiment_group, _ in NEIGHBOR_EXPERIMENTS],
        help="Run one neighbor-seed experiment group only.",
    )
    args = parser.parse_args()

    if args.city_id is not None and args.all_cities:
        parser.error("--city-id and --all-cities cannot be used together")

    revision_strategy = args.strategy or choose_revision_strategy()
    if args.all_cities:
        city_id_filter = None
    elif args.city_id is not None:
        city_id_filter = args.city_id
    else:
        city_id_filter = choose_city_id()
    print(f"Revision strategy: {revision_strategy}")
    if city_id_filter is None:
        print("City selection: all")
    else:
        print(f"City selection: {city_id_filter}")
    if args.experiment_group is None:
        print("Experiment group selection: all")
    else:
        print(f"Experiment group selection: {args.experiment_group}")

    results: List[RevisionResult] = []
    outputs: List[RevisionOutput] = []

    tasks: List[Tuple[int, str, str, int]] = []
    city_ids = [city_id_filter] if city_id_filter is not None else range(1, 141)
    for city_id in city_ids:
        node_path = os.path.join(NETWORK_DIR, f"{city_id}-original_node.csv")
        link_path = os.path.join(NETWORK_DIR, f"{city_id}-original_link.csv")
        flow_path = find_flow_path(city_id)
        if not (os.path.exists(node_path) and os.path.exists(link_path) and os.path.exists(flow_path)):
            continue
        for experiment_group, neighbor_seed in NEIGHBOR_EXPERIMENTS:
            if args.experiment_group is not None and experiment_group != args.experiment_group:
                continue
            for scenario in [
                "modified_density",
                "modified_degree",
                "modified_capacity",
                "modified_speed_limit",
            ]:
                tasks.append((city_id, scenario, experiment_group, neighbor_seed))

    if args.plots_only:
        for city_id, scenario, experiment_group, _ in tqdm(tasks, desc="Plotting", unit="plot"):
            revised_node = os.path.join(OUTPUT_DIR, experiment_group, scenario, f"{city_id}-{scenario}_node.csv")
            revised_link = os.path.join(OUTPUT_DIR, experiment_group, scenario, f"{city_id}-{scenario}_link.csv")
            if not (os.path.exists(revised_node) and os.path.exists(revised_link)):
                continue
            vis_name = f"{city_id}-{scenario}.png"
            vis_path = os.path.join(VIS_DIR, experiment_group, scenario, vis_name)
            visualize_before_after(
                os.path.join(NETWORK_DIR, f"{city_id}-original_node.csv"),
                os.path.join(NETWORK_DIR, f"{city_id}-original_link.csv"),
                find_flow_path(city_id),
                revised_node,
                revised_link,
                vis_path,
                f"{city_id} {scenario}",
            )
        return

    for city_id, scenario, experiment_group, neighbor_seed in tqdm(tasks, desc="Revising", unit="case"):
        output = revise_city(
            city_id,
            scenario,
            revision_strategy,
            experiment_group=experiment_group,
            neighbor_seed=neighbor_seed,
        )
        results.append(output.result)
        outputs.append(output)

    if not results:
        checked_flow = find_flow_path(1)
        print(
            "No revision tasks found. Check NETWORK_DIR/FLOW_DIR and file naming. "
            f"Example expected files: {os.path.join(NETWORK_DIR, '1-original_node.csv')}, "
            f"{os.path.join(NETWORK_DIR, '1-original_link.csv')}, {checked_flow}"
        )
        return

    if not args.skip_plots:
        for output in tqdm(outputs, desc="Plotting", unit="plot"):
            vis_name = f"{output.city_id}-{output.scenario}.png"
            vis_path = os.path.join(VIS_DIR, output.experiment_group, output.scenario, vis_name)
            visualize_before_after(
                output.original_node,
                output.original_link,
                find_flow_path(output.city_id),
                output.revised_node,
                output.revised_link,
                vis_path,
                f"{output.city_id} {output.scenario}",
            )

    summary = pd.DataFrame([r.__dict__ for r in results])
    tol = 1e-6
    summary["density_match"] = (summary["density_new"] - summary["density_old"]).abs() <= tol
    summary["avg_degree_match"] = (summary["avg_degree_new"] - summary["avg_degree_old"]).abs() <= tol
    summary["delta_e_match"] = summary["delta_e_actual"] == summary["delta_e"]
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    summary_name = "revision_summary.csv"
    if args.experiment_group is not None:
        summary_name = f"revision_summary_{args.experiment_group}.csv"
    summary_path = os.path.join(OUTPUT_DIR, summary_name)
    summary.to_csv(summary_path, index=False)


if __name__ == "__main__":
    main()
