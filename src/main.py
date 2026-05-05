"""Main entry point — runs the full routing pipeline.

Pipeline:
1. Load data
2. Validate data
3. Build graph
4. Compute reachability
5. Compute shortest paths
6. Generate candidate paths
7. Run MILP optimization
8. Save results
"""

import os
import sys
import yaml
import pandas as pd

# Add src to path so modules can be imported
sys.path.insert(0, os.path.dirname(__file__))

from data_loader import load_all
from validators import validate_nodes, validate_edges, validate_od
from graph_builder import build_graph
from reachability import batch_reachability, generate_connectivity_matrix
from shortest_path import batch_shortest_paths
from candidate_paths import batch_generate_candidate_paths
from milp_optimizer import solve_path_based_milp
from utils import ensure_dir


def load_config(config_path: str) -> dict:
    """Load configuration from YAML file."""
    with open(config_path, "r") as f:
        return yaml.safe_load(f)


def main(config_path: str = "config.yaml") -> None:
    """Run the full routing pipeline."""
    # 1. Load config
    print("=" * 60)
    print("Static Route Planning — Pipeline Start")
    print("=" * 60)

    config = load_config(config_path)
    input_cfg = config["input"]
    output_cfg = config["output"]
    routing_cfg = config["routing"]
    optim_cfg = config["optimization"]

    output_dir = output_cfg["output_dir"]
    ensure_dir(output_dir)

    # 2. Load data
    print("\n[1/6] Loading data...")
    nodes_df, edges_df, od_df = load_all(
        input_cfg["nodes_file"],
        input_cfg["edges_file"],
        input_cfg["od_file"],
    )
    print(f"  Nodes: {len(nodes_df)}, Edges: {len(edges_df)}, ODs: {len(od_df)}")

    # 3. Validate data
    print("\n[2/6] Validating data...")
    node_ids = set(nodes_df["node_id"])
    validate_nodes(nodes_df)
    validate_edges(edges_df, node_ids)
    validate_od(od_df, node_ids)
    print("  All validation passed.")

    # 4. Build graph
    print("\n[3/6] Building graph...")
    graph = build_graph(nodes_df, edges_df)
    print(f"  Nodes: {graph.number_of_nodes()}, Edges: {graph.number_of_edges()}")

    # 5. Reachability
    print("\n[4/6] Computing reachability...")
    reach_df = batch_reachability(graph, od_df)
    reach_file = os.path.join(output_dir, "reachability_result.csv")
    reach_df.to_csv(reach_file, index=False)
    print(f"  Results saved to {reach_file}")
    for _, row in reach_df.iterrows():
        status = "reachable" if row["reachable"] else "NOT reachable"
        print(f"  {row['od_id']}: {row['origin']} -> {row['destination']} ({status})")
        if row["path"]:
            print(f"    Path: {row['path']}")

    # Connectivity matrix
    conn_matrix = generate_connectivity_matrix(graph, nodes_df)
    conn_file = os.path.join(output_dir, "connectivity_matrix.csv")
    conn_matrix.to_csv(conn_file)
    print(f"  Connectivity matrix saved to {conn_file}")

    # 6. Shortest paths
    print("\n[5/6] Computing shortest paths...")
    for mode in ["hops", "travel_time", "cost"]:
        sp_df = batch_shortest_paths(graph, od_df, mode=mode)
        print(f"\n  Mode: {mode}")
        for _, row in sp_df.iterrows():
            if row["reachable"]:
                print(f"    {row['od_id']}: {row['path']} "
                      f"(hops={row['hop_count']}, time={row['total_travel_time']}, cost={row['total_cost']})")
            else:
                print(f"    {row['od_id']}: not reachable")

    sp_file = os.path.join(output_dir, "shortest_path_result.csv")
    sp_df.to_csv(sp_file, index=False)
    print(f"\n  Results saved to {sp_file}")

    # 7. Candidate paths
    print("\n[6/6] Generating candidate paths and running MILP...")
    k = routing_cfg.get("candidate_k", 3)
    weight = routing_cfg.get("shortest_path_weight", "travel_time")
    max_hops = routing_cfg.get("max_hops", None)

    candidate_df = batch_generate_candidate_paths(
        graph, od_df, k=k, weight=weight, max_hops=max_hops,
    )
    cand_file = os.path.join(output_dir, "candidate_paths_result.csv")
    candidate_df.to_csv(cand_file, index=False)
    print(f"  Generated {len(candidate_df)} candidate paths")
    print(f"  Results saved to {cand_file}")

    # 8. MILP optimization
    if not candidate_df.empty:
        print("\n  Running MILP optimization...")
        od_result, path_result, edge_util = solve_path_based_milp(
            candidate_df, od_df, edges_df, objective=optim_cfg.get("objective", "cost")
        )

        # Save MILP results
        od_file = os.path.join(output_dir, "milp_solution_od.csv")
        path_file = os.path.join(output_dir, "milp_solution_path.csv")
        edge_file = os.path.join(output_dir, "milp_edge_utilization.csv")

        od_result.to_csv(od_file, index=False)
        path_result.to_csv(path_file, index=False)
        edge_util.to_csv(edge_file, index=False)

        print(f"\n  OD-level results saved to {od_file}")
        print(f"  Path-level results saved to {path_file}")
        print(f"  Edge utilization saved to {edge_file}")

        print("\n  === MILP OD Results ===")
        print(od_result.to_string(index=False))
        print("\n  === MILP Path Results ===")
        print(path_result[path_result["allocated_flow"] > 0].to_string(index=False))
        print("\n  === Edge Utilization ===")
        print(edge_util.to_string(index=False))
    else:
        print("\n  No candidate paths available, skipping MILP.")

    print("\n" + "=" * 60)
    print("Pipeline complete.")
    print("=" * 60)


if __name__ == "__main__":
    config_file = sys.argv[1] if len(sys.argv) > 1 else "config.yaml"
    main(config_file)
