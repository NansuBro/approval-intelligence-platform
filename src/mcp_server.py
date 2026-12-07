"""Step 7: MCP server exposing the safe query engine and policy search as read-only tools.

Run by an MCP client over stdio. Never print() here: stdout carries the protocol.
"""
try:
    from mcp.server import MCPServer              # current SDK
except ImportError:                               # older SDK
    from mcp.server.fastmcp import FastMCP as MCPServer

from policy_search import PolicyIndex, load_chunks
from query_engine import FILTER_FIELDS, GROUP_FIELDS, METRICS, QuerySpec, load_tables, run_query

TABLES = load_tables()
POLICY = PolicyIndex(load_chunks())


def list_metrics() -> dict:
    """List the metrics, group-by fields and filter fields that query_approvals accepts.
    Call this first. The data is synthetic procurement approval data."""
    return {
        "metrics": {name: {"table": table, "description": desc}
                    for name, (table, _, _, desc) in METRICS.items()},
        "group_by_fields_by_table": GROUP_FIELDS,
        "filter_fields_by_table": FILTER_FIELDS,
        "filter_ops": ["eq", "gte", "lte", "contains"],
        "note": "group_by and filters must use fields from the same table as the metric.",
    }


def query_approvals(metric: str, group_by: str | None = None, filters: list[dict] | None = None,
                    sort: str = "desc", limit: int = 10) -> dict:
    """Run a read-only aggregate query on synthetic procurement approval data.
    metric and fields must come from list_metrics. filters is a list of
    {"field": ..., "op": "eq"|"gte"|"lte"|"contains", "value": ...}. sort is "asc" or
    "desc"; limit is 1 to 20. Example: metric="peer_wait_ratio", group_by="approver_id",
    limit=1 returns the approver who is slowest compared with peers."""
    try:
        spec = QuerySpec(metric=metric, group_by=group_by, filters=filters or [],
                         sort=sort, limit=limit)
        return run_query(spec, TABLES)
    except ValueError as e:                       # pydantic validation errors are ValueErrors
        return {"error": str(e)}


def search_policy(question: str, k: int = 5) -> dict:
    """Find the clauses of the (synthetic) Delegation of Authority policy relevant to a
    question. Answer only from the returned clauses and cite their ids. An empty list
    means the policy does not cover the question."""
    hits = POLICY.search(question, max(1, min(int(k), 10)))
    return {"question": question,
            "clauses": [{"id": h["id"], "section": h["section"], "text": h["text"]} for h in hits]}


mcp = MCPServer("approval-intelligence")
for tool in (list_metrics, query_approvals, search_policy):
    mcp.tool()(tool)

if __name__ == "__main__":
    mcp.run(transport="stdio")