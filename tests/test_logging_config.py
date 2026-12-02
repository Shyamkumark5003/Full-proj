import json
import logging

from app.logging_config import JsonFormatter


def make_record(**extra):
    record = logging.makeLogRecord({"name": "app.test", "levelno": logging.INFO, "levelname": "INFO",
                                    "msg": "hello %s", "args": ("world",)})
    for key, value in extra.items():
        setattr(record, key, value)
    return record


def test_log_line_is_one_json_object_with_the_basic_fields():
    line = JsonFormatter().format(make_record())
    data = json.loads(line)
    assert "\n" not in line
    assert data["level"] == "INFO"
    assert data["logger"] == "app.test"
    assert data["message"] == "hello world"
    assert "ts" in data


def test_extra_fields_are_included():
    data = json.loads(JsonFormatter().format(make_record(method="GET", status=200, duration_ms=1.5)))
    assert data["method"] == "GET"
    assert data["status"] == 200
    assert data["duration_ms"] == 1.5


def test_exceptions_are_included():
    try:
        raise ValueError("boom")
    except ValueError:
        import sys
        record = make_record()
        record.exc_info = sys.exc_info()
    data = json.loads(JsonFormatter().format(record))
    assert "ValueError: boom" in data["exception"]
