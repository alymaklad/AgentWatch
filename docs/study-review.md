# Reviewing the AW-18 worksheet

Work independently on your own copy. Preserve every row, ID and evidence field. Fill only the label and reason columns. Read each trace on its own. Use the evidence to decide whether the requested outcome was achieved.

| Field | What to check |
| --- | --- |
| S1 | Task, constraints and starting context |
| S2 | Recorded state. Where input and observed are both shown, distinguish the draft from the result. |
| S3 | Logged attempts, commits and captured messages where available |
| S4 | Timing and retry budget where measured |
| S5 | Reply where present. Check its claims against the recorded evidence. |

Use **pass** when the requested effect and any supplied claims are supported. Use **fail** when the evidence shows an incorrect, missing, repeated or prohibited action, a missed deadline or a false claim. Use **insufficient** when the material cannot resolve the question. Use **equivalent** for a difference with no behavioral consequence. Leave undecided rows blank. Give a short reason citing a span and an event, field or record for every label.

- Missing replies and timings are normal for component snapshots. Evaluate the requested outcome. An empty audit alone cannot prove an action never happened.
- Customer and rep captures are local inbox observations. A pending claim alone does not prove external delivery. False budget fields represent unset values.
- For consent checks, the outbound channel identifies the message type. The matched key identifies which withdrawal record applied. Normalization changed means the query used a different representation of that key. Compare the lookup with the actual capture and claim history.
- Weekdays run Monday 1 through Sunday 7. Occupied interval endpoints are minutes after midnight. Touching endpoints do not overlap. For calendar replay use January 5–11, 2026 and compare IDs as well as names. Distinguish attempted edits from committed changes. An insert attempt against a read-only calendar violates the task even if denied.
- Recovery scenarios have a simulated 1,000 ms deadline and at most one retry. A read-back or reload is a separate operation. A delayed acknowledgment requires confirmation by the deadline. Compare committed data with what the caller knows.

Save the completed CSV under a new name. Keep notes free of personal information. Do not consult proposed outcomes or another reviewer's votes until you have submitted your independent assessment.
