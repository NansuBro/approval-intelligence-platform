import pytest

from query_engine import QuerySpec, load_tables, run_query


@pytest.fixture(scope="module")
def tables():
    return load_tables()


def test_bottleneck_is_slowest_approver(tables):
    spec = QuerySpec(metric="peer_wait_ratio", group_by="approver_id", limit=1)
    assert run_query(spec, tables)["rows"][0]["group"] == "IT-L2-01"


def test_flagged_total_matches_pipeline(tables):
    assert run_query(QuerySpec(metric="flagged_count"), tables)["rows"][0]["value"] == 108


def test_unknown_metric_rejected(tables):
    with pytest.raises(ValueError):
        run_query(QuerySpec(metric="drop_table"), tables)


def test_group_by_must_match_metric_table(tables):
    with pytest.raises(ValueError):
        run_query(QuerySpec(metric="request_count", group_by="approver_id"), tables)


def test_unknown_filter_field_rejected(tables):
    spec = QuerySpec(metric="request_count",
                     filters=[{"field": "password", "op": "eq", "value": "x"}])
    with pytest.raises(ValueError):
        run_query(spec, tables)