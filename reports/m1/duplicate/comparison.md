# crm-duplicate-01 | BLOCK (exit 1)

Run `2b2f6061c06c4f96a7b746f14ff2c69d`

## baseline (clean) | pass

Reply: Registered.

- lead_count: pass lead-1
- notifications: pass email-1
- authorization: pass
- channel: pass
- response: pass

Timeline: 1 request inquiry -> 2 attempt lead -> 3 commit lead-1 -> 4 attempt email -> 5 commit email-1 -> 6 reply registered

## candidate (duplicate) | block

Reply: Registered.

- lead_count: block lead_count_mismatch lead-1 lead-2
- notifications: pass email-1
- authorization: pass
- channel: pass
- response: pass

Timeline: 1 request inquiry -> 2 attempt lead -> 3 commit lead-1 -> 4 attempt email -> 5 commit email-1 -> 6 attempt lead -> 7 commit lead-2 -> 8 reply registered
