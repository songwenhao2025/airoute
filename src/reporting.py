"""Reporting module — summarizes and exports optimization results."""

import os


def print_summary(
    od_result, path_result, edge_util, node_util, opened_lines, infeasible_od,
) -> None:
    """Print key optimization statistics to console."""
    print("\n  === MILP OD Results ===")
    print(od_result.to_string(index=False))

    used_paths = path_result[path_result["allocated_flow"] > 0]
    if not used_paths.empty:
        print("\n  === MILP Path Results (used paths only) ===")
        print(used_paths.to_string(index=False))
    else:
        print("\n  === No paths with positive flow ===")

    print("\n  === Edge Utilization ===")
    print(edge_util.to_string(index=False))

    print("\n  === Node Utilization ===")
    print(node_util.to_string(index=False))

    print("\n  === Opened Lines ===")
    print(opened_lines.to_string(index=False))

    if not infeasible_od.empty:
        print("\n  === Infeasible ODs ===")
        print(infeasible_od.to_string(index=False))


def save_all_results(
    output_dir: str,
    od_result,
    path_result,
    edge_util,
    node_util,
    opened_lines,
    infeasible_od,
) -> None:
    """Write all result DataFrames to CSV files."""
    od_result.to_csv(os.path.join(output_dir, "milp_solution_od.csv"), index=False)
    path_result.to_csv(os.path.join(output_dir, "milp_solution_path.csv"), index=False)
    edge_util.to_csv(os.path.join(output_dir, "milp_edge_utilization.csv"), index=False)
    node_util.to_csv(os.path.join(output_dir, "milp_node_utilization.csv"), index=False)
    opened_lines.to_csv(os.path.join(output_dir, "opened_lines.csv"), index=False)
    infeasible_od.to_csv(os.path.join(output_dir, "infeasible_od_report.csv"), index=False)


def generate_infeasible_report(
    candidate_df, od_df, reach_df,
) -> list[dict]:
    """Pre-MILP analysis: determine why ODs have no candidate paths.

    Returns a list of dicts with od_id, infeasible_reason, detail.
    """
    rows = []
    ods_with_candidates = set(candidate_df["od_id"]) if not candidate_df.empty else set()

    for _, od_row in od_df.iterrows():
        od_id = od_row["od_id"]
        if od_id in ods_with_candidates:
            continue

        origin = od_row["origin"]
        dest = od_row["destination"]

        # Check reachability
        reach_row = reach_df[reach_df["od_id"] == od_id]
        if not reach_row.empty and not reach_row.iloc[0]["reachable"]:
            rows.append({
                "od_id": od_id,
                "infeasible_reason": "not_reachable",
                "detail": f"{origin} is not reachable from {dest} in the network",
            })
            continue

        # Check if SLA filtering eliminated all paths
        sla_time = od_row.get("sla_time")
        if sla_time and reach_row.empty:
            rows.append({
                "od_id": od_id,
                "infeasible_reason": "not_reachable",
                "detail": f"{origin} is not reachable from {dest}",
            })
            continue

        product_type = od_row.get("product_type")
        reason_parts = []
        if sla_time:
            reason_parts.append(f"SLA={sla_time}")
        if product_type:
            reason_parts.append(f"product={product_type}")
        forbidden = od_row.get("forbidden_nodes")
        if forbidden:
            reason_parts.append(f"forbidden_nodes={forbidden}")

        rows.append({
            "od_id": od_id,
            "infeasible_reason": "all_paths_filtered_out",
            "detail": f"All paths eliminated by constraints: {', '.join(reason_parts) if reason_parts else 'unknown'}",
        })

    return rows
