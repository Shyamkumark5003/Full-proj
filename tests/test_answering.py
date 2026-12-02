"""Unit tests for answer validation. No database, no network, no real LLM."""
import json
from dataclasses import dataclass

from app.agent.answering import NOT_FOUND_MESSAGE, generate_answer


@dataclass
class FakeHit:
    doc_id: str
    title: str
    version: str
    section_no: int
    text: str


LEAVE_HIT = FakeHit(
    "leave-policy",
    "Leave Policy",
    "v3",
    4,
    "Leave Policy (v3), Section 4: Notice required\n"
    "4.1 Earned leave of up to 5 working days needs at least 3 working days' notice.",
)


def good_reply(doc_id="leave-policy", section_no=4, found=True):
    return json.dumps(
        {
            "found": found,
            "answer": "You need 3 working days' notice.",
            "citations": [{"doc_id": doc_id, "section_no": section_no}],
        }
    )


class ScriptedLlm:
    """Returns the scripted replies one by one and counts the calls."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []

    def __call__(self, messages):
        self.calls.append(messages)
        return self.replies.pop(0)


def must_not_be_called(messages):
    raise AssertionError("the LLM must not be called")


def test_no_hits_means_not_found_without_calling_the_llm():
    result = generate_answer("anything", [], must_not_be_called)
    assert result.found is False
    assert result.reason == "no_context"
    assert result.answer == NOT_FOUND_MESSAGE


def test_valid_reply_gives_answer_with_citation():
    result = generate_answer("notice?", [LEAVE_HIT], ScriptedLlm(good_reply()))
    assert result.found is True
    assert result.reason == "answered"
    assert result.citations == ["Leave Policy v3, Section 4"]


def test_json_inside_code_fence_is_accepted():
    fenced = "```json\n" + good_reply() + "\n```"
    result = generate_answer("notice?", [LEAVE_HIT], ScriptedLlm(fenced))
    assert result.found is True


def test_bad_format_is_repaired_with_one_retry():
    llm = ScriptedLlm("Sure! You need 3 days.", good_reply())
    result = generate_answer("notice?", [LEAVE_HIT], llm)
    assert result.found is True
    assert len(llm.calls) == 2


def test_bad_format_twice_falls_back_safely():
    llm = ScriptedLlm("not json", "still not json")
    result = generate_answer("notice?", [LEAVE_HIT], llm)
    assert result.found is False
    assert result.reason == "invalid_output"
    assert len(llm.calls) == 2


def test_citation_to_a_chunk_we_did_not_retrieve_is_rejected():
    reply = good_reply(doc_id="disciplinary-procedure-guide", section_no=3)
    result = generate_answer("notice?", [LEAVE_HIT], ScriptedLlm(reply))
    assert result.found is False
    assert result.reason == "bad_citations"


def test_invented_citations_are_dropped_but_real_ones_stay():
    reply = json.dumps(
        {
            "found": True,
            "answer": "3 working days.",
            "citations": [
                {"doc_id": "made-up-policy", "section_no": 9},
                {"doc_id": "leave-policy", "section_no": 4},
            ],
        }
    )
    result = generate_answer("notice?", [LEAVE_HIT], ScriptedLlm(reply))
    assert result.citations == ["Leave Policy v3, Section 4"]


def test_found_true_without_citations_is_not_accepted():
    reply = json.dumps({"found": True, "answer": "3 days.", "citations": []})
    result = generate_answer("notice?", [LEAVE_HIT], ScriptedLlm(reply))
    assert result.found is False
    assert result.reason == "bad_citations"


def test_model_saying_not_found_gives_the_standard_message():
    reply = json.dumps({"found": False, "answer": "No idea.", "citations": []})
    result = generate_answer("pet policy?", [LEAVE_HIT], ScriptedLlm(reply))
    assert result.found is False
    assert result.reason == "model_not_found"
    assert result.answer == NOT_FOUND_MESSAGE


def test_llm_failure_gives_a_safe_message():
    def broken(messages):
        raise RuntimeError("network down")

    result = generate_answer("notice?", [LEAVE_HIT], broken)
    assert result.found is False
    assert result.reason == "llm_error"


def test_only_retrieved_text_is_sent_to_the_model():
    llm = ScriptedLlm(good_reply())
    generate_answer("notice?", [LEAVE_HIT], llm)
    user_message = llm.calls[0][1]["content"]
    assert "3 working days' notice" in user_message
    assert "disciplinary" not in user_message.lower()
