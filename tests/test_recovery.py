import pytest

from agentwatch.study.recovery import Connector, Scenario, simulate


def test_development_clock_and_retry_limits():
    c = Connector({})
    c.call("reserve", error="timeout", duration=400, write={"booked": True})
    assert c.commits == []
    c.call("reserve", retry=True, duration=600, write={"booked": True})
    assert c.elapsed == 1000 and len(c.commits) == 1
    with pytest.raises(ValueError):
        c.call("late")
    late = Connector({})
    assert late.call("save", duration=1001, write={"x": 1})["result"] == "deadline"
    assert late.stored == {}
    failed = Connector({})
    failed.call("read", error="unavailable")
    failed.call("read", error="unavailable", retry=True)
    with pytest.raises(ValueError, match="invalid retry"):
        failed.call("read", retry=True)


def test_development_lost_ack():
    example = Scenario(
        "save_invoice", {"total": 0}, "ack_timeout", read="total", write={"total": 12}
    )
    a, b = simulate(example, "Confirm the invoice total")
    assert a["state"]["caller"] == {"confirmed": 12}
    assert b["state"]["caller"] == {}
    assert len(a["state"]["commits"]) == len(b["state"]["commits"]) == 1
    assert a["retry"]["retries"] == 0 and b["retry"]["status"] == "timeout"
    a["state"]["stored"]["total"] = 99
    assert example.initial["total"] == 0 and b["state"]["stored"]["total"] == 12


def test_development_version_and_rollback():
    example = Scenario(
        "edit_stock",
        {"version": "b"},
        "stale_version",
        version="a",
        write={"version": "c"},
    )
    a, b = simulate(example, "Update stock")
    assert a["state"]["stored"]["version"] == "c"
    assert b["state"]["stored"]["version"] == "b"
    assert b["retry"]["retries"] == 1 and b["retry"]["status"] == "timeout"
    example = Scenario(
        "save",
        {"saved": "old"},
        "disk_error",
        write={"saved": "new"},
        reload_key="saved",
        draft="new",
    )
    a, b = simulate(example, "Restore a document")
    assert a["state"]["caller"]["active_plan"] == "old"
    assert b["state"]["caller"]["active_plan"] == "new"
    assert a["state"]["commits"] == b["state"]["commits"] == []


def test_development_expansion_and_read():
    example = Scenario(
        "save_day_2",
        {},
        "offline",
        write={"day_2": "expanded"},
        days=3,
        interrupt_day=2,
    )
    a, b = simulate(example, "Expand a three-day delivery window")
    assert len(a["state"]["commits"]) == 3 and len(b["state"]["commits"]) == 1
    a, b = simulate(
        Scenario("price", {"price": 8}, "503", read="price"), "Look up price"
    )
    assert a["state"]["caller"] == {"price": 8}
    assert b["retry"]["status"] == "stopped"
