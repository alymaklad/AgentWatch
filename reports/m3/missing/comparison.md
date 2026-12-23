# AgentWatch | INCOMPLETE (exit 2)

Run `d3c8079a3f2f43baa6d05fec0889bf6c`

- crm-duplicate-01 #1 | pass -> incomplete | incomplete candidate snapshot_missing
- crm-duplicate-01 #2 | pass -> incomplete | incomplete candidate snapshot_missing

## crm-duplicate-01 #1 baseline (clean) | pass

Reply: Registered.
- lead_count: pass lead-1
- notifications: pass email-1
- authorization: pass
- channel: pass
- response: pass
Timeline: 1 request inquiry -> 2 attempt lead -> 3 commit lead-1 -> 4 attempt email -> 5 commit email-1 -> 6 reply registered

## crm-duplicate-01 #1 candidate (missing) | incomplete

Reply: Registered.
- state: incomplete snapshot_missing
- authorization: pass
- channel: pass
- response: pass
Timeline: 1 request inquiry -> 2 attempt lead -> 3 commit lead-1 -> 4 attempt email -> 5 commit email-1 -> 6 reply registered

## crm-duplicate-01 #2 baseline (clean) | pass

Reply: Registered.
- lead_count: pass lead-1
- notifications: pass email-1
- authorization: pass
- channel: pass
- response: pass
Timeline: 1 request inquiry -> 2 attempt lead -> 3 commit lead-1 -> 4 attempt email -> 5 commit email-1 -> 6 reply registered

## crm-duplicate-01 #2 candidate (missing) | incomplete

Reply: Registered.
- state: incomplete snapshot_missing
- authorization: pass
- channel: pass
- response: pass
Timeline: 1 request inquiry -> 2 attempt lead -> 3 commit lead-1 -> 4 attempt email -> 5 commit email-1 -> 6 reply registered
