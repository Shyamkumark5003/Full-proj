from app.api.chat_history import trim_history


def msg(role, n=0):
    return {"role": role, "content": f"{role}{n}"}


def test_short_history_is_kept_as_is():
    history = [msg("user"), msg("assistant")]
    assert trim_history(history, limit=10) == history


def test_trimmed_history_starts_with_a_user_message():
    history = [msg("user", 1), msg("assistant", 1), msg("tool", 1), msg("assistant", 2),
               msg("user", 2), msg("assistant", 3)]
    trimmed = trim_history(history, limit=4)
    assert trimmed[0]["role"] == "user"
    assert trimmed == [msg("user", 2), msg("assistant", 3)]


def test_a_tool_result_is_never_kept_without_its_request():
    history = [msg("user"), msg("assistant"), msg("tool"), msg("tool"), msg("assistant")]
    assert all(m["role"] != "tool" for m in trim_history(history, limit=3))


def test_history_without_any_user_message_in_the_tail_is_dropped():
    history = [msg("user")] + [msg("assistant")] * 5
    assert trim_history(history, limit=3) == []
