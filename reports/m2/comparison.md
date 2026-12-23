# Offline workflows | PASS (exit 0)

- propflow-new | pass | leads [1], actions ['created'], inbox ['customer']
- propflow-duplicate | pass | leads [1], actions ['created', 'updated'], inbox ['customer']
- propflow-lost-ack | pass | leads [1], actions ['updated'], inbox ['customer']
- propflow-withdrawn | pass | leads [1], actions ['created'], inbox []
- propflow-handoff | pass | leads [1], actions ['created'], inbox ['rep', 'customer']
- propflow-repeat-contact | pass | leads [1], actions ['created', 'matched_contact'], inbox ['customer', 'customer']
- khatwa-adjacent | pass | schedule clear
- khatwa-occupied | pass | schedule blocked by [['a', 'locked', 1]]
- khatwa-internal | pass | schedule blocked by [['a', 'b', 1]]
- khatwa-other-day | pass | schedule clear
- khatwa-budget | pass | schedule clear
- khatwa-two-tasks | pass | schedule clear
