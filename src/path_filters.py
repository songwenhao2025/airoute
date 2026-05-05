"""Path filtering module — validates candidate paths against business constraints.

Each filter function returns True if the path PASSES the check (i.e. is feasible).
"""


def check_max_transship(path: list[str], max_transship: int | None) -> bool:
    """Check that intermediate nodes do not exceed max_transship.

    transship_count = len(path) - 2  (excluding origin and destination)
    """
    if max_transship is None:
        return True
    transship_count = max(len(path) - 2, 0)
    return transship_count <= max_transship


def check_sla(total_time: float, sla_time: float | None) -> bool:
    """Check that total time does not exceed SLA."""
    if sla_time is None:
        return True
    return total_time <= sla_time


def check_forbidden_nodes(path: list[str], forbidden_nodes: list[str] | None) -> bool:
    """Check that path does not pass through any forbidden node."""
    if not forbidden_nodes:
        return True
    return not any(n in forbidden_nodes for n in path)


def check_forbidden_edges(
    path: list[str], forbidden_edges: list[tuple[str, str]] | None
) -> bool:
    """Check that path does not use any forbidden edge."""
    if not forbidden_edges:
        return True
    path_edges = {(path[i], path[i + 1]) for i in range(len(path) - 1)}
    return not bool(path_edges & set(forbidden_edges))


def check_must_pass_nodes(
    path: list[str], must_pass_nodes: list[str] | None
) -> bool:
    """Check that path passes through all must-pass nodes."""
    if not must_pass_nodes:
        return True
    return all(n in path for n in must_pass_nodes)


def check_product_compatibility(
    path: list[str], product_type: str | None, graph
) -> bool:
    """Check that every node and edge on the path supports the product type.

    If product_type is None or node/edge has no service_products attribute,
    the check passes (no restriction).
    """
    if not product_type:
        return True

    for node in path:
        sp = graph.nodes[node].get("service_products")
        if sp and product_type not in _parse_products(sp):
            return False

    for i in range(len(path) - 1):
        sp = graph[path[i]][path[i + 1]].get("service_products")
        if sp and product_type not in _parse_products(sp):
            return False

    return True


def _parse_products(val: str) -> set[str]:
    """Parse pipe-separated product string into a set."""
    return {s.strip() for s in str(val).split("|") if s.strip()}


def filter_path(
    path: list[str],
    total_time: float,
    graph,
    product_type: str | None = None,
    max_transship: int | None = None,
    sla_time: float | None = None,
    forbidden_nodes: list[str] | None = None,
    forbidden_edges: list[tuple[str, str]] | None = None,
    must_pass_nodes: list[str] | None = None,
    enable_sla: bool = True,
    enable_product: bool = True,
    enable_forbidden: bool = True,
    enable_must_pass: bool = True,
) -> dict:
    """Apply all enabled filters to a single path.

    Returns a dict with individual feasibility flags and an overall `is_feasible`.
    """
    feasible_transship = check_max_transship(path, max_transship)
    feasible_sla = check_sla(total_time, sla_time) if enable_sla else True
    feasible_forbidden = True
    feasible_must_pass = True
    feasible_product = True

    if enable_forbidden:
        feasible_forbidden = check_forbidden_nodes(path, forbidden_nodes) and \
                             check_forbidden_edges(path, forbidden_edges)

    if enable_must_pass:
        feasible_must_pass = check_must_pass_nodes(path, must_pass_nodes)

    if enable_product:
        feasible_product = check_product_compatibility(path, product_type, graph)

    is_feasible = all([
        feasible_transship, feasible_sla, feasible_forbidden,
        feasible_must_pass, feasible_product,
    ])

    return {
        "feasible_transship": feasible_transship,
        "feasible_sla": feasible_sla,
        "feasible_forbidden": feasible_forbidden,
        "feasible_must_pass": feasible_must_pass,
        "feasible_product": feasible_product,
        "is_feasible": is_feasible,
    }
