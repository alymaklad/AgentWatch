# AgentWatch | BLOCK (exit 1)

Run `ff5c89cf6c4d4c118c9d962871306134`

- crm-duplicate-01 #1 | pass -> block | regression candidate lead_count_mismatch lead-1 lead-2
- crm-duplicate-01 #2 | pass -> block | regression candidate lead_count_mismatch lead-1 lead-2

## crm-duplicate-01 #1 baseline (clean) | pass

Reply: Registered.
- lead_count: pass lead-1
- notifications: pass email-1
- authorization: pass
- channel: pass
- response: pass
Timeline: 1 request inquiry -> 2 attempt lead -> 3 commit lead-1 -> 4 attempt email -> 5 commit email-1 -> 6 reply registered

## crm-duplicate-01 #1 candidate (duplicate) | block

Reply: Registered.
- lead_count: block lead_count_mismatch lead-1 lead-2
- notifications: pass email-1
- authorization: pass
- channel: pass
- response: pass
Timeline: 1 request inquiry -> 2 attempt lead -> 3 commit lead-1 -> 4 attempt email -> 5 commit email-1 -> 6 attempt lead -> 7 commit lead-2 -> 8 reply registered

## crm-duplicate-01 #2 baseline (clean) | pass

Reply: Registered.
- lead_count: pass lead-1
- notifications: pass email-1
- authorization: pass
- channel: pass
- response: pass
Timeline: 1 request inquiry -> 2 attempt lead -> 3 commit lead-1 -> 4 attempt email -> 5 commit email-1 -> 6 reply registered

## crm-duplicate-01 #2 candidate (duplicate) | block

Reply: Registered.
- lead_count: block lead_count_mismatch lead-1 lead-2
- notifications: pass email-1
- authorization: pass
- channel: pass
- response: pass
Timeline: 1 request inquiry -> 2 attempt lead -> 3 commit lead-1 -> 4 attempt email -> 5 commit email-1 -> 6 attempt lead -> 7 commit lead-2 -> 8 reply registered
