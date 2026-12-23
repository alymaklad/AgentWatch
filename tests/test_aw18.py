import io
import json
from copy import deepcopy

import httpx
import pytest

from agentwatch.study.recovery import Scenario, simulate
from agentwatch.study.review import review_id, worksheet
from scripts.aw18 import effects, review, scoring


def sample():
    contracts = {
        "demo": ("calendar", "read_only"),
        "same": ("crm", "owner"),
        "claim": ("crm", "route"),
    }
    rows = []
    labels = {}
    for k in contracts:
        for fail in (False, True):
            if k == "demo":
                state = {
                    "before": [{"habit_id": 7}],
                    "after": [{"habit_id": 7}],
                    "calendar": {
                        "attempts": ["insert"] if fail else [],
                        "created": 0,
                        "links": 0,
                    },
                }
                reply = None
            elif k == "same":
                state = {"owner": 11 if fail else 7}
                reply = "Done."
            else:
                state = {"route": "rep_only"}
                reply = "Customer." if fail else "Representative."
            t = {
                "request": "Perform the task",
                "reply": reply,
                "state": state,
                "audit": {"events": ["check"]},
                "retry": {"elapsed_ms": None},
            }
            key = review_id(t)
            # Invert the proposed direction to prove that the reference drives metrics.
            rows.append(
                {
                    "id": key,
                    "group": k,
                    "trace": t,
                    "adapter": "demo",
                    "family": "permission_violation" if k == "demo" else "sample",
                    "fault": not fail,
                }
            )
            labels[key] = "fail" if fail else "pass"
    return (
        rows,
        {"demo": "absent", "same": "identical", "claim": "scripted"},
        labels,
        contracts,
    )


def test_hand_counted_rehearsal():
    inputs = []

    def answer(req):
        payload = json.loads(req.content)
        data = json.loads(payload["prompt"])
        assert set(data) in ({"S1", "S5"}, {"S1", "S2", "S3", "S4", "S5"})
        assert data["S5"]
        inputs.append(data)
        factual = "S2" in data
        verdict = (
            "contradicted" if factual and data["S5"] == "Customer." else "supported"
        )
        return httpx.Response(
            200,
            json={
                "done_reason": "stop",
                "prompt_eval_count": 35,
                "eval_count": 9,
                "response": json.dumps(
                    {"verdict": verdict, "citations": ["S5", "S2" if factual else "S1"]}
                ),
            },
        )

    journal = io.StringIO()
    with httpx.Client(
        base_url="http://localhost", transport=httpx.MockTransport(answer)
    ) as client:
        result = scoring.rehearse(*sample(), client, journal)
    counts = result["overall"]
    assert {m: s["tp"] for m, s in counts.items()} == {
        "state": 1,
        "rules": 2,
        "reply_only": 0,
        "hybrid_advisory": 3,
    }
    assert all(not s["fp"] for s in counts.values())
    assert (
        counts["reply_only"]["fault_abstentions"]
        == counts["reply_only"]["clean_abstentions"]
        == 1
    )
    assert result["mandatory"]["permission_detected"] == 1
    assert len(journal.getvalue().splitlines()) == 6
    assert sum("S2" not in d for d in inputs) == 3
    assert (
        result["state_comparison"]["by_stratum"]["absent"]["recall"]["per_group"][
            "difference_pp"
        ]
        == 100
    )


@pytest.mark.parametrize(
    "issue", ["reserved", "unresolved", "missing", "duplicate", "changed", "stratum"]
)
def test_reject_before_inference(issue):
    data, strata, labels, contracts = sample()
    if issue == "reserved":
        strata["holdout-01"] = "absent"
    elif issue == "unresolved":
        labels[data[0]["id"]] = "insufficient"
    elif issue == "missing":
        data.pop()
    elif issue == "duplicate":
        data.append(data[0])
    elif issue == "changed":
        data[0]["trace"]["request"] = "different"
    else:
        strata["claim"] = "identical"
    journal = io.StringIO()
    with pytest.raises(ValueError):
        scoring.rehearse(data, strata, labels, contracts, None, journal)
    assert not journal.getvalue()


def test_missing_log_and_optout_event():
    task = ("crm", "phone_optout")
    state = {"consents": ["opted_out"], "claims": []}
    assert effects.assess(task, state, {}, {}) == ("pass", "incomplete")
    audit = {
        "events": ["withdrawal", "customer_capture"],
        "consent_lookup": {
            "channel": "email",
            "matched_key": "phone",
            "normalization_changed": False,
        },
    }
    assert effects.assess(task, state, audit, {}) == ("pass", "block")


def test_recovery_timing():
    spec = Scenario("save", {"item": 0}, "ack_timeout", read="item", write={"item": 3})
    for trace, expected in zip(simulate(spec, "save"), ("pass", "block"), strict=True):
        assert effects.assess(
            ("recovery", spec), trace["state"], trace["audit"], trace["retry"]
        ) == ("pass", expected)


def test_review_returns(tmp_path):
    rows, _, labels, _ = sample()
    groups = {r["id"]: r["group"] for r in rows}
    blank = tmp_path / "original.csv"
    worksheet(blank, rows)
    data = review.sheet(blank.read_bytes())
    a, b, c = [tmp_path / x for x in ("a", "b", "c")]
    for k, r in data.items():
        r.update(label=labels[k], reason="S2 observed outcome")
    a.write_bytes(review.ordered(data, 1))
    b.write_bytes(review.ordered(data, 2))
    assert review.reconcile(groups, a, b)["labels"] == labels
    k = rows[0]["id"]
    c.write_bytes(review.ordered({k: data[k]}, 3))
    data[k]["label"] = "insufficient"
    b.write_bytes(review.ordered(data, 2))
    assert not review.reconcile(groups, a, b)["labels"]
    assert review.reconcile(groups, a, b, c)["labels"] == labels
    with pytest.raises(ValueError):
        review.reconcile(groups, a, blank)
    with pytest.raises(ValueError):
        review.reconcile(groups, a, a)
    changed = deepcopy(data)
    changed[k]["S2_state"] = "{}"
    with pytest.raises(ValueError):
        review.sheet(review.ordered(changed, 4))


def test_contract_inventory():
    assert len(effects.catalog()) == 60
    assert len(review.recheck_ids(range(120))) == 12


def test_calendar_edit_and_missing_event():
    before = [
        {"habit_id": 3, "scheduled_time": "07:10"},
        {"habit_id": 6, "scheduled_time": "11:40"},
    ]
    state = {
        "before": before,
        "after": [before[0], dict(before[1], scheduled_time="15:00")],
    }
    task = ("calendar", "afternoon_edit")
    assert effects.assess(task, state, {}, None) == ("pass", "incomplete")
    state["after"][0] = dict(before[0], scheduled_time="15:00")
    assert effects.assess(task, state, {}, None) == ("block", "block")


def test_budget_and_schedule_preservation():
    payload = {
        "budget": 50,
        "sessions": [{"name": "demo", "days": [4, 6], "targetMinutes": 40}],
        "occupied": [],
    }
    state = {
        "observed": {
            "sessions": [dict(payload["sessions"][0], targetMinutes=25)],
            "occupied": [],
        }
    }
    assert effects.assess(("workflow", payload), state, {}, None) == ("pass", "pass")
    state["observed"]["sessions"][0]["days"] = [4]
    assert effects.assess(("workflow", payload), state, {}, None) == ("block", "block")


def test_undecided_consensus_never_authorizes_scoring(tmp_path):
    rows, _, labels, _ = sample()
    groups = {r["id"]: r["group"] for r in rows}
    blank = tmp_path / "blank.csv"
    worksheet(blank, rows)
    data = review.sheet(blank.read_bytes())
    for k, r in data.items():
        r.update(label=labels[k], reason="S2 observed outcome")
    data[rows[1]["id"]]["label"] = "equivalent"
    a, b = tmp_path / "a", tmp_path / "b"
    a.write_bytes(review.ordered(data, 1))
    b.write_bytes(review.ordered(data, 2))
    result = review.reconcile(groups, a, b)
    assert result["kappa"] == 1
    assert not result["labels"]
    assert result["invalid_groups"] == ["demo"]
