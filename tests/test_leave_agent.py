"""Unit tests for the leave agent. Fake LLM and fake service: no network, no database."""
import json
from datetime import date
from types import SimpleNamespace

from app.agent.answering import UNAVAILABLE_MESSAGE
from app.agent.leave_agent import (
    GIVE_UP_MESSAGE,
    MAX_STEPS,
    NEEDS_CONFIRMATION_ERROR,
    run_turn,
)

TODAY = date(2026, 12, 1)  # a Tuesday


def tool_call(name, args, call_id="c1"):
    arguments = args if isinstance(args, str) else json.dumps(args)
    return SimpleNamespace(id=call_id, function=SimpleNamespace(name=name, arguments=arguments))


def wants_tools(*calls):
    return SimpleNamespace(content=None, tool_calls=list(calls))


def says(text):
    return SimpleNamespace(content=text, tool_calls=None)


class ScriptedLlm:
    def __init__(self, *messages):
        self.messages = list(messages)
        self.seen = []

    def __call__(self, messages, tools):
        self.seen.append(list(messages))
        return self.messages.pop(0)


class FakeService:
    def __init__(self):
        self.calls = []

    def get_leave_summary(self, employee_id):
        self.calls.append(("balance", employee_id))
        return {"employee_id": employee_id, "available": {"earned": 9, "casual": 6, "sick": 8}}

    def preview_request(self, employee_id, leave_type, start, end, today=None):
        self.calls.append(("preview", employee_id, leave_type, start, end))
        return {"ok": True, "preview": True, "summary": "casual leave, Mon 2026-12-07 to Wed 2026-12-09 (3 working days)"}

    def create_pending_request(self, employee_id, leave_type, start, end, reason, today=None):
        self.calls.append(("create", employee_id, leave_type, start, end, reason, today))
        return {"ok": True, "request_id": 7, "status": "pending", "manager_id": "E002"}


CHECK_ARGS = {"leave_type": "casual", "start_date": "2026-12-07", "end_date": "2026-12-09"}
CREATE_ARGS = dict(CHECK_ARGS, reason="family function")


def run(llm, service, text="3 days casual leave next week", history=None):
    return run_turn("E004", history or [], text, llm=llm, service=service, today=TODAY)


def tool_results(history):
    return [json.loads(m["content"]) for m in history if m["role"] == "tool"]


def checked_history(args=CHECK_ARGS):
    """A conversation in which the request was checked and shown to the employee."""
    return [
        {"role": "user", "content": "casual leave Monday to Wednesday"},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {"id": "h1", "type": "function",
                 "function": {"name": "check_leave_request", "arguments": json.dumps(args)}}
            ],
        },
        {"role": "tool", "tool_call_id": "h1", "content": json.dumps({"ok": True})},
        {"role": "assistant", "content": "Please confirm: casual leave Mon to Wed."},
    ]


def test_check_then_confirm_in_a_later_message_creates_the_request():
    service = FakeService()
    llm = ScriptedLlm(
        wants_tools(tool_call("check_leave_request", CHECK_ARGS)),
        says("Please confirm: casual leave, Mon 2026-12-07 to Wed 2026-12-09 (3 working days)."),
        wants_tools(tool_call("create_leave_request", CREATE_ARGS)),
        says("Your request was sent to your manager for approval."),
    )
    first_reply, history = run(llm, service)
    assert "Please confirm" in first_reply
    assert [c[0] for c in service.calls] == ["preview"]

    reply, _ = run(llm, service, text="yes", history=history)
    assert reply == "Your request was sent to your manager for approval."
    assert service.calls[1] == (
        "create", "E004", "casual", date(2026, 12, 7), date(2026, 12, 9),
        "family function", TODAY,
    )


def test_create_without_an_earlier_check_is_blocked():
    service = FakeService()
    llm = ScriptedLlm(wants_tools(tool_call("create_leave_request", CREATE_ARGS)), says("Let me check first."))
    reply, history = run(llm, service)
    assert service.calls == []
    assert tool_results(history)[0]["errors"] == [NEEDS_CONFIRMATION_ERROR]


def test_a_check_in_the_same_message_is_not_enough():
    service = FakeService()
    llm = ScriptedLlm(
        wants_tools(
            tool_call("check_leave_request", CHECK_ARGS, "c1"),
            tool_call("create_leave_request", CREATE_ARGS, "c2"),
        ),
        says("Please confirm."),
    )
    reply, history = run(llm, service)
    assert [c[0] for c in service.calls] == ["preview"]
    assert tool_results(history)[1]["errors"] == [NEEDS_CONFIRMATION_ERROR]


def test_confirmation_must_match_the_checked_dates():
    service = FakeService()
    other_dates = dict(CREATE_ARGS, start_date="2026-12-04", end_date="2026-12-06")
    llm = ScriptedLlm(wants_tools(tool_call("create_leave_request", other_dates)), says("Let me check."))
    reply, history = run(llm, service, text="yes", history=checked_history())
    assert service.calls == []
    assert tool_results(history)[-1]["errors"] == [NEEDS_CONFIRMATION_ERROR]


def test_a_failed_check_does_not_unlock_creation():
    failed = checked_history()
    failed[2] = {"role": "tool", "tool_call_id": "h1", "content": json.dumps({"ok": False})}
    service = FakeService()
    llm = ScriptedLlm(wants_tools(tool_call("create_leave_request", CREATE_ARGS)), says("Sorry."))
    run(llm, service, text="yes", history=failed)
    assert service.calls == []


def test_system_prompt_has_today_and_a_calendar_with_weekdays():
    llm = ScriptedLlm(says("Which leave type?"))
    run(llm, FakeService())
    system = llm.seen[0][0]
    assert system["role"] == "system"
    assert "Tue 2026-12-01 (today)" in system["content"]
    assert "Mon 2026-12-07" in system["content"]
    assert "Wed 2026-12-09" in system["content"]


def test_employee_id_given_by_the_model_is_ignored():
    service = FakeService()
    args = dict(CREATE_ARGS, employee_id="E999")
    llm = ScriptedLlm(wants_tools(tool_call("create_leave_request", args)), says("Done."))
    run(llm, service, text="yes", history=checked_history())
    assert service.calls[0][1] == "E004"


def test_balance_tool_uses_the_signed_in_employee():
    service = FakeService()
    llm = ScriptedLlm(wants_tools(tool_call("get_leave_balance", {})), says("You have 6 casual days."))
    reply, history = run(llm, service, text="what is my balance?")
    assert service.calls == [("balance", "E004")]
    assert tool_results(history)[0]["available"]["casual"] == 6


def test_invalid_json_arguments_are_reported_back_to_the_model():
    service = FakeService()
    llm = ScriptedLlm(
        wants_tools(tool_call("check_leave_request", "not json")),
        says("Sorry, could you repeat the dates?"),
    )
    reply, history = run(llm, service)
    assert service.calls == []
    assert "not valid JSON" in tool_results(history)[0]["errors"][0]


def test_bad_date_is_rejected_before_reaching_the_service():
    service = FakeService()
    args = dict(CHECK_ARGS, start_date="next monday")
    llm = ScriptedLlm(wants_tools(tool_call("check_leave_request", args)), says("Which dates?"))
    reply, history = run(llm, service)
    assert service.calls == []
    assert tool_results(history)[0]["ok"] is False


def test_missing_reason_is_rejected():
    service = FakeService()
    args = dict(CREATE_ARGS, reason="  ")
    llm = ScriptedLlm(wants_tools(tool_call("create_leave_request", args)), says("What is the reason?"))
    reply, history = run(llm, service, text="yes", history=checked_history())
    assert service.calls == []
    assert "reason" in tool_results(history)[-1]["errors"][0].lower()


def test_unknown_tool_is_rejected():
    service = FakeService()
    llm = ScriptedLlm(wants_tools(tool_call("approve_leave_request", {"id": 1})), says("I cannot do that."))
    reply, history = run(llm, service)
    assert service.calls == []
    assert "Unknown tool" in tool_results(history)[0]["errors"][0]


def test_only_one_request_is_created_per_message():
    service = FakeService()
    second = dict(CREATE_ARGS, start_date="2026-12-14", end_date="2026-12-16")
    history = checked_history() + checked_history(
        dict(CHECK_ARGS, start_date="2026-12-14", end_date="2026-12-16")
    )
    llm = ScriptedLlm(
        wants_tools(
            tool_call("create_leave_request", CREATE_ARGS, "c1"),
            tool_call("create_leave_request", second, "c2"),
        ),
        says("Done."),
    )
    reply, new_history = run(llm, service, text="yes to both", history=history)
    assert len([c for c in service.calls if c[0] == "create"]) == 1
    results = tool_results(new_history)
    assert results[-2]["ok"] is True
    assert results[-1]["ok"] is False


def test_endless_tool_calls_stop_after_the_step_limit():
    class Endless:
        calls = 0

        def __call__(self, messages, tools):
            Endless.calls += 1
            return wants_tools(tool_call("get_leave_balance", {}, f"c{Endless.calls}"))

    reply, _ = run(Endless(), FakeService())
    assert reply == GIVE_UP_MESSAGE
    assert Endless.calls == MAX_STEPS


def test_llm_failure_is_retried_once_then_gives_a_safe_message():
    class Broken:
        calls = 0

        def __call__(self, messages, tools):
            Broken.calls += 1
            raise RuntimeError("network down")

    reply, _ = run(Broken(), FakeService())
    assert reply == UNAVAILABLE_MESSAGE
    assert Broken.calls == 2


def test_history_is_kept_between_turns_and_the_system_prompt_is_not_duplicated():
    llm = ScriptedLlm(says("Which leave type?"), says("Okay."))
    first_reply, history = run(llm, FakeService(), text="I need leave next week")
    run(llm, FakeService(), text="casual", history=history)
    second_call = llm.seen[1]
    assert [m["role"] for m in second_call] == ["system", "user", "assistant", "user"]
    assert second_call[1]["content"] == "I need leave next week"


def test_empty_message_is_rejected():
    try:
        run(ScriptedLlm(), FakeService(), text="   ")
    except ValueError:
        return
    raise AssertionError("expected ValueError")
