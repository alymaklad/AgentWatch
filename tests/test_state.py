from agentwatch.evaluators.state import evaluate


def test_missing_snapshot_is_incomplete():
    result = evaluate(None, expected_leads=1, max_notifications=1)
    assert result[0].verdict == "incomplete"
    assert result[0].reason == "snapshot_missing"
