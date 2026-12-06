import weekly_summary
from llm_client import LLMError


def test_facts_are_computed_from_data():
    facts = weekly_summary.build_facts("2026-03-02")
    assert facts["week_start"] == "2026-03-02" and facts["week_end"] == "2026-03-08"
    assert facts["this_week"]["requests"] > 0
    assert facts["slowest_approver_overall"]["approver_id"] == "IT-L2-01"


def test_falls_back_to_template_when_llm_unavailable(monkeypatch):
    def down(*args, **kwargs):
        raise LLMError("down")
    monkeypatch.setattr(weekly_summary, "chat", down)
    text, source = weekly_summary.write_summary(weekly_summary.build_facts("2026-03-02"))
    assert source == "template" and "IT-L2-01" in text


def test_llm_text_is_used_when_available(monkeypatch):
    monkeypatch.setattr(weekly_summary, "chat", lambda messages, json_mode=False: "Volume was steady.")
    result = weekly_summary.write_summary(weekly_summary.build_facts("2026-03-02"))
    assert result == ("Volume was steady.", "llm")