from policy_search import PolicyIndex, load_chunks, tokenize


def ids(question, k=3):
    return [h["id"] for h in PolicyIndex(load_chunks()).search(question, k)]


def test_tokenizer_joins_numbers_and_stems():
    assert "60000" in tokenize("a 60,000 purchase")
    assert tokenize("approvers limits") == ["approver", "limit"]


def test_chunks_have_ids_and_sections():
    chunks = load_chunks()
    found = [c["id"] for c in chunks]
    assert "2.3" in found and "5.2" in found
    assert all(c["section"] for c in chunks)


def test_example_amount_finds_its_clause():
    assert "3.2" in ids("Who must approve a 60,000 purchase?")


def test_split_question_finds_split_section():
    assert any(i.startswith("5.") for i in ids("What happens if someone splits a purchase to avoid a limit?"))


def test_turnaround_question_finds_clause_6_2():
    assert "6.2" in ids("How fast must a Level 4 approver decide?")


def test_unrelated_question_matches_nothing():
    assert ids("What is the policy on lunch reimbursements?") == []