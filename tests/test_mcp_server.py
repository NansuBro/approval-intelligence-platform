import mcp_server


def test_list_metrics_matches_the_engine():
    assert "peer_wait_ratio" in mcp_server.list_metrics()["metrics"]


def test_query_finds_the_bottleneck_approver():
    out = mcp_server.query_approvals("peer_wait_ratio", group_by="approver_id", limit=1)
    assert out["rows"][0]["group"] == "IT-L2-01"


def test_bad_requests_return_an_error_instead_of_raising():
    assert "error" in mcp_server.query_approvals("drop_table")
    assert "error" in mcp_server.query_approvals(
        "request_count", filters=[{"field": "password", "op": "eq", "value": "x"}])
    assert "error" in mcp_server.query_approvals("request_count", limit=500)


def test_policy_search_returns_clauses_and_nothing_for_unrelated():
    ids = [c["id"] for c in mcp_server.search_policy("Who must approve a 60,000 purchase?")["clauses"]]
    assert "3.2" in ids
    assert mcp_server.search_policy("What is the policy on lunch reimbursements?")["clauses"] == []