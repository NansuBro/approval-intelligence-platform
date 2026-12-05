import policy_answer


def test_unanswerable_question_never_calls_llm(monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("LLM must not be called when nothing is retrieved")
    monkeypatch.setattr(policy_answer, "chat", boom)
    out = policy_answer.answer_policy_question("What is the policy on lunch reimbursements?")
    assert out["status"] == "not_covered" and out["retrieved"] == []


def test_valid_citation_is_accepted(monkeypatch):
    monkeypatch.setattr(policy_answer, "chat",
                        lambda messages, json_mode=False: "A Level 2 approver can approve up to 25,000 [2.1].")
    out = policy_answer.answer_policy_question("What is the limit for a Level 2 approver?")
    assert out["status"] == "answered" and out["citations"] == ["2.1"]
    assert out["sources"][0]["id"] == "2.1"


def test_invented_citation_is_rejected(monkeypatch):
    monkeypatch.setattr(policy_answer, "chat",
                        lambda messages, json_mode=False: "Up to 25,000 [9.9].")
    out = policy_answer.answer_policy_question("What is the limit for a Level 2 approver?")
    assert out["status"] == "ungrounded" and out["citations"] == []


def test_model_can_say_not_covered(monkeypatch):
    monkeypatch.setattr(policy_answer, "chat", lambda messages, json_mode=False: "NOT_COVERED")
    out = policy_answer.answer_policy_question("What is the limit for a Level 2 approver?")
    assert out["status"] == "not_covered"