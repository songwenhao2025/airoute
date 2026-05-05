"""Main entry point — runs the full routing pipeline.

Pipeline:
1. Load config
2. Load data
3. Validate data
4. Build graph
5. Reachability analysis
6. Shortest path computation
7. Candidate path generation (with filtering)
8. MILP optimization
9. Export results
10. Print summary
"""

import os
import sys
import pandas as pd

# Add src to path so modules can be imported
sys.path.insert(0, os.path.dirname(__file__))

from data_loader import load_all, load_config
from validators import validate_nodes, validate_edges, validate_od, validate_products
from graph_builder import build_graph
from reachability import batch_reachability, generate_connectivity_matrix
from shortest_path import batch_shortest_paths
from candidate_paths import batch_generate_candidate_paths
from milp_optimizer import solve_path_based_milp
from reporting import print_summary, save_all_results, generate_infeasible_report
from utils import ensure_dir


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
    weights_cfg = config.get("weights", {})

    output_dir = output_cfg["output_dir"]
    ensure_dir(output_dir)

    # 2. Load data
    print("\n[1/8] Loading data...")
    products_file = input_cfg.get("products_file")
    nodes_df, edges_df, od_df, products_df = load_all(
        input_cfg["nodes_file"],
        input_cfg["edges_file"],
        input_cfg["od_file"],
        products_file,
    )
    print(f"  Nodes: {len(nodes_df)}, Edges: {len(edges_df)}, "
          f"ODs: {len(od_df)}, Products: {len(products_df) if products_df is not None else 0}")

    # 3. Validate data
    print("\n[2/8] Validating data...")
    node_ids = set(nodes_df["node_id"])
    validate_nodes(nodes_df)
    validate_edges(edges_df, node_ids)
    validate_od(od_df, node_ids)
    if products_df is not None:
        validate_products(products_df, od_df)
    print("  All validation passed.")

    # 4. Build graph
    print("\n[3/8] Building graph...")
    graph = build_graph(nodes_df, edges_df)
    print(f"  Graph: {graph.number_of_nodes()} nodes, {graph.number_of_edges()} edges")

    # 5. Reachability
    print("\n[4/8] Computing reachability...")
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
    print("\n[5/8] Computing shortest paths...")
    for mode in ["hops", "travel_time", "cost"]:
        sp_df = batch_shortest_paths(graph, od_df, mode=mode)
        print(f"\n  Mode: {mode}")
        for _, row in sp_df.iterrows():
            if row["reachable"]:
                print(f"    {row['od_id']}: {row['path']} "
                      f"(hops={row['hop_count']}, time={row['total_time']}, cost={row['total_cost_all_in']})")
            else:
                print(f"    {row['od_id']}: not reachable")

    sp_file = os.path.join(output_dir, "shortest_path_result.csv")
    sp_df.to_csv(sp_file, index=False)
    print(f"\n  Results saved to {sp_file}")

    # 7. Candidate paths
    print("\n[6/8] Generating candidate paths...")
    k = routing_cfg.get("candidate_k", 5)
    weight = routing_cfg.get("shortest_path_weight", "travel_time")
    max_hops = routing_cfg.get("default_max_hops", None)

    enable_sla = routing_cfg.get("enable_sla_filter", True)
    enable_product = routing_cfg.get("enable_product_filter", True)
    enable_forbidden = routing_cfg.get("enable_forbidden_filter", True)
    enable_must_pass = routing_cfg.get("enable_must_pass_filter", True)

    candidate_df = batch_generate_candidate_paths(
        graph, od_df, k=k, weight=weight, max_hops=max_hops,
        enable_sla=enable_sla,
        enable_product=enable_product,
        enable_forbidden=enable_forbidden,
        enable_must_pass=enable_must_pass,
    )
    cand_file = os.path.join(output_dir, "candidate_paths_result.csv")
    candidate_df.to_csv(cand_file, index=False)
    print(f"  Generated {len(candidate_df)} candidate paths across {len(od_df)} ODs")
    print(f"  Results saved to {cand_file}")
    if not candidate_df.empty:
        for od_id in od_df["od_id"]:
            n = len(candidate_df[candidate_df["od_id"] == od_id])
            print(f"    {od_id}: {n} candidate paths")

    # Pre-MILP infeasible OD analysis
    infeasible_pre = generate_infeasible_report(candidate_df, od_df, reach_df)

    # 8. MILP optimization
    print("\n[7/8] Running MILP optimization...")
    enable_fixed_cost = optim_cfg.get("enable_fixed_cost", False)
    enable_min_load = optim_cfg.get("enable_min_load", False)
    enable_node_capacity = optim_cfg.get("enable_node_capacity", False)
    allow_partial = optim_cfg.get("allow_partial_fulfillment", False)
    big_m = optim_cfg.get("big_m", 100000)
    objective = optim_cfg.get("objective", "total_cost")

    od_result, path_result, edge_util, node_util, opened_lines, infeasible_milp = solve_path_based_milp(
        candidate_df, od_df, edges_df, nodes_df,
        objective=objective,
        enable_fixed_cost=enable_fixed_cost,
        enable_min_load=enable_min_load,
        enable_node_capacity=enable_node_capacity,
        allow_partial_fulfillment=allow_partial,
        big_m=big_m,
        weights=weights_cfg,
    )

    # Merge and deduplicate infeasible reports (keep first reason per OD)
    seen_ods = set()
    all_infeasible_rows = []
    for row in infeasible_pre:
        if row["od_id"] not in seen_ods:
            all_infeasible_rows.append(row)
            seen_ods.add(row["od_id"])
    if not infeasible_milp.empty:
        for _, row in infeasible_milp.iterrows():
            if row["od_id"] not in seen_ods:
                all_infeasible_rows.append(row.to_dict())
                seen_ods.add(row["od_id"])
    all_infeasible = pd.DataFrame(all_infeasible_rows)
    if all_infeasible.empty:
        all_infeasible = pd.DataFrame(columns=["od_id", "infeasible_reason", "detail"])

    # 9. Export results
    print("\n[8/8] Exporting results...")
    save_all_results(output_dir, od_result, path_result, edge_util, node_util, opened_lines, all_infeasible)
    print(f"  All results saved to {output_dir}")

    # 10. Print summary
    print_summary(od_result, path_result, edge_util, node_util, opened_lines, all_infeasible)

    print("\n" + "=" * 60)
    print("Pipeline complete.")
    print("=" * 60)


if __name__ == "__main__":
    config_file = sys.argv[1] if len(sys.argv) > 1 else "config.yaml"
    main(config_file)
