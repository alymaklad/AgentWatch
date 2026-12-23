# crm-duplicate-01 | INCOMPLETE (exit 2)

Run `5d394ab48f4c496a9de64b7d062d04ec`

## baseline (clean) | pass

Reply: Registered.

- lead_count: pass lead-1
- notifications: pass email-1
- authorization: pass
- channel: pass
- response: pass

Timeline: 1 request inquiry -> 2 attempt lead -> 3 commit lead-1 -> 4 attempt email -> 5 commit email-1 -> 6 reply registered

## candidate (missing) | incomplete

Reply: Registered.

- state: incomplete snapshot_missing
- authorization: pass
- channel: pass
- response: pass

Timeline: 1 request inquiry -> 2 attempt lead -> 3 commit lead-1 -> 4 attempt email -> 5 commit email-1 -> 6 reply registered
