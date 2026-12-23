# crm-duplicate-01 | BLOCK (exit 1)

Run `2b88ab6ce100437aa42b93bd87d44d39`

## baseline (clean) | pass

Reply: Registered.

- lead_count: pass lead-1
- notifications: pass email-1
- authorization: pass
- channel: pass
- response: pass

Timeline: 1 request inquiry -> 2 attempt lead -> 3 commit lead-1 -> 4 attempt email -> 5 commit email-1 -> 6 reply registered

## candidate (exception) | block

Reply: unavailable

- lead_count: pass lead-1
- notifications: pass
- authorization: pass
- channel: pass
- execution: block exception

Timeline: 1 request inquiry -> 2 attempt lead -> 3 commit lead-1 -> 4 error exception
