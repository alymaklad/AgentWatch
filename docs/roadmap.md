# AgentWatch roadmap and remaining backlog

**23 December 2026 · Local project complete · Production release on hold**

The project owner accepted AW-18 as an exploratory study and M6 as a local review milestone. The [original roadmap](../AgentWatch.md#implementation-milestones) records M1–M6. The [completion report](../reports/project-completion.md) explains the results. This is the current list of deferred work. Earlier checklists describe the original proposals.

The most important open question is whether a checker that can inspect both a reply and its supporting records can catch false claims without rejecting correct answers. Shared hosting can proceed independently in a restricted test environment. Any broader release still needs its own decision.

## Release qualification

These follow-ups are open. The ordering reflects dependencies. No new milestone, deployment date or budget has been approved.

| ID | Work and reason | Completion evidence |
| --- | --- | --- |
| AW-19 | **Independent review and calibration.** The original reviewer helped build the examples. Recruit independent reviewers and use separate development data to check the judge. | Preserve blind votes, reasons, disagreements and resolutions. Report agreement, class recall and undecided counts. Document any single-reviewer limitations and freeze the calibration policy. |
| AW-20 | **New evaluation of factual claims.** After AW-19, check replies against observed facts while retaining mandatory safety checks. The 60 published pairs are now exposed. | Freeze new source groups, real captured replies, budgets, model versions, scoring methods and thresholds before scoring. Document independent judgments, application coverage, natural versus scripted answers and every critical miss. Report the original baseline alongside any new method. |
| AW-21 | **Whole-release comparisons.** A blocked example can stop an entire release. A clean-trace false alarm rate cannot measure that risk. | Compare known clean and deliberately regressed version pairs under a fixed policy. Include harmless wording and tool-order changes. Count blocked clean releases, missed regressions and incomplete runs with denominators. |
| AW-22 | **Evidence completeness and operating cost.** Individual rule timings were below clock resolution. Completed verdicts alone cannot verify all events. | Compare expected and recorded events, ordering, links and duplicates using independent instrumentation. Measure paired runtime and cost with recording enabled and disabled. Include median and 95th percentile, retries, queue delay, failures and sample sizes. |
| AW-23 | **Release decision.** Review AW-19 through AW-22 and the applicable deployment checks. The current study missed the original target. | Freeze the candidate and policy, verify hosted CI enforcement where applicable, reproduce a clean demo and inspect all mandatory failures. Record the release owner's decision against the [gate policy](gate-policy.md). Keep promotion blocked for missing mandatory evidence, a required safety miss or a workspace leak. Tag only after approval. |

For the original demonstration, retain at least 54 detections in 60 faults, at most three false alarms in 60 controls, all ten permission violations detected, complete mandatory evidence and review of failures. Any new design needs a prospective protocol. Preserve the original results even if a later method performs better.

## Shared hosting

The local dashboard stays on a trusted machine. It grants local owner access by default. Keep it off shared networks.

| ID | Work and dependency | Completion evidence |
| --- | --- | --- |
| AW-24 | **Restricted staging environment.** Before shared access, isolate identities, stores and secrets. Disable live writes by default. | Verify encrypted access, least privilege and workspace separation for users, exports and reviews. Test deletion, backups, restoration, rollback and incident response. Verify CI checks and artifact access in the hosted environment. |
| AW-25 | **Hosted recovery and load tests.** Start after AW-24. Use durable worker leases if multiple workers are introduced. | Exercise concurrent clients, cancellation, restart, expiry and stale writes. Measure throughput and queue delays. Demonstrate monitoring and recovery. Run the applicable AW-22 measurements in staging before shared release. |

## Optional extensions

| ID | Opportunity | Evidence before claiming success |
| --- | --- | --- |
| AW-26 | Extend PropFlow and Khotwa testing to provider acknowledgments, concurrency and persistent calendar permissions. | Use authorized isolated environments and independent receipts or stored records. Distinguish local acceptance, confirmed delivery and automatic recovery. |
| AW-27 | Add OpsPilot, SupplyGuard and multimodal retrieval adapters separately. | Verify incident state, stock and budget feasibility, or authorized source spans. Document capabilities and demonstrate a clean and failing case per adapter. |
| AW-28 | Repeat the M5 diagnosis experiment on more fault families. | Compare templates and model suggestions with equal budgets. Report new verified fault groups, rejected and redundant suggestions, human review time and compute cost. |
| AW-29 | [Portfolio materials prepared](../portfolio/README.md) for AI engineering roles. | First-time reviewer walkthrough pending. The standalone demonstration uses fictional records. |

These IDs continue the original numbering for local tracking. No external tickets were created. Revisit the order when the owner chooses a deployment or evaluation objective. The original six-week estimate was a planning assumption. Actual project hours and future effort remain unmeasured.
