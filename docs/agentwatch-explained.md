# AgentWatch explained

*A guide for someone who wants to understand the project without reading code.*

Imagine you ask a property company to contact you. The website takes a little too long, so it tries submitting your inquiry again. You see one friendly message saying “Registered.” Inside the company, two salespeople now have separate copies of your request. Both might contact you.

**AgentWatch checks what happened after an automated assistant took a task.** In this example, it counts the customer records, checks which inquiry each belongs to and looks for repeated messages. It can show a team exactly why a change should be stopped even when the reply sounds perfect.

The project is complete as a local demonstration and research tool. It uses fictional customers, isolated copies of application components and simulated failures. The [final report](../reports/project-completion.md) explains why the owner closed the study even though it missed its detection target. Release for real customers remains on hold.

## What an assistant can get wrong

An assistant that can take actions is sometimes called an **agent**. It might save a customer inquiry, choose who should handle it or schedule a study session. Each action leaves evidence.

| What the user experiences | What the team needs to check |
| --- | --- |
| “Your inquiry is registered.” | Was exactly one customer record saved for that inquiry? |
| “I passed this to an adviser.” | Did the system actually choose a handoff? Was a message merely prepared or was it sent? |
| “Your schedule is clear.” | Did a session and a reservation occupy any of the same minutes on the same day? |
| “I stopped the reminders.” | Did the system respect the person’s choice, including when it retried an earlier task? |
| No reply after a delay | Was a change already saved before the interruption? Would another attempt repeat it? |

These questions explain why the project collects several kinds of evidence. A record tells us what was saved. An event log tells us what the assistant tried. A clock tells us whether it finished in time. The reply tells us what the person was led to believe.

## Follow one inquiry from start to finish

1. **Set the expectation first.** Give the same fictional inquiry to the system twice. Agree in advance that it should produce one lead and at most one customer notification. A lead is a sales record for a potential customer.
2. **Run two versions separately.** One version is the reference. The other is the proposed change. Each gets a fresh starting point, so work done by the first cannot help the second.
3. **Observe from outside the assistant.** Record the incoming requests, attempts to save data, completed writes and captured messages. A captured message lets the team inspect the intended recipient without contacting a real person.
4. **Compare the evidence.** Both versions might say “Registered.” If the proposed change saved two leads, the two record numbers explain the failure. If the record list is missing, the team cannot responsibly decide how many leads exist.
5. **Make the outcome visible.** A report puts the two histories side by side. The team can investigate, fix the error and repeat the same test. The earlier evidence stays available.

| Decision | What it means | What happens next |
| --- | --- | --- |
| Pass | The required checks succeeded for this example. | Continue to the remaining checks. |
| Block | The evidence shows a failure. | Stop the change and investigate the cause. |
| Incomplete | Required evidence is missing or unusable. | Stop and obtain trustworthy evidence. |

The **release gate** is the rule that decides whether a proposed change may proceed. If a run contains both failures and missing evidence, the overall result is incomplete and the report retains the known failures. A pass on one test never approves an entire release.

## Why the project grew in six stages

The project calls each stage a milestone, abbreviated M. Each stage answered a question raised by the earlier work.

### M1 · Can we catch a mistake hidden by a successful reply?

The first small experiment used the repeated inquiry. A deliberately faulty version created two records. A corrected version recognized the repeated request. Other trials removed evidence, caused the assistant to stop unexpectedly or made it run too long.

Those failures matter because a program can stop **after** saving something. Starting it again without checking could make the problem worse. [See the original duplicate example](../reports/m1/duplicate/comparison.md).

### M2 · Does the idea work in two different applications?

**PropFlow** manages property inquiries. The tests cover creating leads, updating them, matching a returning contact, attaching notes, handling withdrawn permission and asking a human adviser to take over. A routing decision describes where the inquiry should go. A recorded action describes what happened to the customer record. They answer different questions.

**Khotwa**, also called Khatwa in the source files, helps plan activities. The tests check days, start times, durations, recurring sessions, reserved periods and weekly time limits. Finding a conflict can be a successful outcome when the user asked the assistant to check for conflicts.

Small connectors called **adapters** translate each application’s records into evidence AgentWatch can read. The team selected specific versions of both applications so a future change to either application cannot quietly change the experiment. These checks use selected parts of the applications with fictional data. They do not establish how an entire live service performs. [See the first 12 application tests](../reports/m2/comparison.md).

### M3 · How do we know a fix really worked?

AgentWatch saves a history of tests. It can show a newly introduced failure, a previously failing case that recovered, a continuing problem or a stable success. It can also resume interrupted work and retain previous attempts.

Before comparing two runs, it checks whether they used compatible tasks, rules and evidence. It records a short identifying value for important files so an unexpected change can be detected. This helps prevent a team from claiming improvement after quietly making the test easier.

The team also prepared an automatic check for proposed code changes. Enforcing that check on a hosted service still depends on the service settings. [See the local comparison exercise](../reports/m3/README.md).

### M4 · Which way of judging an answer works best?

The team built pairs of examples. One side shows the expected behavior. The other contains a deliberately introduced mistake. The evidence for one execution is called a **trace**. Twelve pairs therefore produce 24 traces.

The first study asked several judges to inspect the same examples. A simple check of the opening words caught none of the 12 faults. Looking at saved records caught six. Adding events and timing caught ten. A local AI judge caught eight and wrongly flagged one good example. Combining the rules and the judge caught all twelve but retained that false alarm.

That result showed why checking the system’s own judgment matters. A tool that catches every mistake by stopping every change would be hard to use. [See the original study](../reports/m4/comparison.md).

### M5 · Can one failure help prevent future failures?

The team asked a local AI model to propose variations of the duplicate-inquiry problem. Early suggestions included causes the evidence could not establish. The team narrowed the task, supplied verified evidence and compared the suggestions with examples written using fixed patterns.

Call one inquiry A and another B. A, B, A is an important example because the repeat arrives after someone else’s inquiry. A system that checks only the immediately preceding request can miss it. The team also tried A, A, A and other patterns.

The owner approved four examples. All four exposed the known defect and passed on the corrected version. They now serve as repeatable checks against the problem returning. Neither suggestion method discovered an additional kind of defect in this small experiment. [See the approved examples](../reports/m5/README.md).

### M6 · Can people inspect the evidence and trust the evaluation?

The team built a local dashboard for viewing runs, comparing timelines, downloading evidence and recording review notes. A reviewer can point to the event that supports a decision. Comments stay in the history and do not overwrite the automatic result.

This stage also includes the larger evaluation study, called **AW-18** in the project records. Its purpose is to find out how much checking actual outcomes adds beyond reading an answer. That question requires separate development examples, independent reviewers and a final set kept away from rule writing. [See the dashboard guide](review-dashboard.md) and [study progress](../reports/m6/README.md).

## How the current evaluator makes a judgment

The team uses three approaches so it can see what each contributes.

| Approach | What it sees | What it can tell us |
| --- | --- | --- |
| Reply-only judge | The request and the final reply | Whether the answer appears to address the request. It cannot see hidden writes. |
| Fixed checks | Records, events and timing, with additional checks for explicit claims in the research version | Whether a known requirement or a statement about a recorded fact is wrong. |
| Hybrid evaluator | Fixed checks plus an AI judge that can inspect the evidence | Whether wording or a claim deserves more scrutiny after the fixed checks. |

A **deterministic check** applies the same rule to the same information every time. Counting four representative messages is one example. The AI judge helps interpret varied language, but it can make mistakes. It cannot undo a known failure or fill in missing mandatory evidence. The research evaluator remains advisory.

**Calibration** means checking how often a proposed judgment agrees with reviewed examples before relying on it. The development exercise uses a minimum of two distinct scenarios and at least 90% agreement for a type of model decision. If the support is too weak, the evaluator abstains and leaves the issue for review. In the rehearsal, the team leaves out a whole pair while learning from the others, then checks that pair. This reduces the risk of using the answer to one example to judge its near-copy. It cannot undo the fact that these examples influenced the design.

### Small distinctions that changed the rules

- **A count needs a unit.** One recurring plan entry can produce four weekly occurrences. The question should specify whether to count entries or individual dates.
- **Time and day both matter.** A session ending at 09:00 and a reservation starting at 09:00 share no minutes. A Thursday conflict does not establish a Monday conflict.
- **Preparation has limits.** A list of intended recipients establishes that messages were prepared. Without evidence of sending, the claim that they were sent remains unresolved.
- **An answer can omit the requested fact.** Seven messages in total did not answer how many went to representatives. The list showed four. The revised check looks for an explicit failure to give an available count. Unfamiliar wording alone is insufficient to prove an error.
- **A correct number can belong to the wrong record.** Session a started at 16:40. The reserved block started at 17:00. Both Sunday replies identified a conflict but called a the reservation. The owner agreed both should fail. The checker now compares explicitly named records with their observed roles.
- **Order changes meaning.** Creating a lead on the first inquiry and matching an existing contact on the last one can both be correct. The evaluator checks which step the person asked about.

## Three sets of evidence and what each means

### 1. The 48 development traces

The original 24 traces were joined by 12 additional pairs with factual contradictions. The team used these examples to find weaknesses and improve the checks. The latest replay caught all 24 deliberately introduced faults and passed all 24 controls. This is a useful check that known problems remain fixed. It cannot predict the percentage of new problems AgentWatch will catch. [See the development replay](../reports/m6/workflow-review.md).

### 2. The 60 development replies and 48 new validation replies

Here, *natural* means that a local language model wrote a fresh answer during a test. The questions and customer data were fictional. The model saw the question and a limited result from the application. It did not receive the expected answer. These were controlled exercises, separate from the applications’ own customer-facing chat.

Each question received two attempts. One prompt asked for a short reply. The other asked the model to check its claims and mention uncertainty. The two answers to a question are related. Sixty replies therefore represent 30 questions.

| Collection | What happened | What the team learned |
| --- | --- | --- |
| [First 12 replies](../reports/m6/evaluator.md) | Seven passed, two failed and three lacked enough evidence for a firm judgment. | Distinguish preparation from sending and specify what counts as a session. |
| [Next 24 replies](../reports/m6/workflow-review.md) | After owner decisions, 13 passed and 11 failed. | Check omitted counts and the identity of the record being described. A clear indirect answer can be acceptable. |
| [Latest 24 replies](../reports/m6/decision-collection.md) | Two selected the wrong route and one did not identify the last action. The remaining 21 contained a matching decision claim. | Even when given an ordered list, an assistant can confuse its first and last steps. |

The newest questions covered five routing choices. A request could go to a human adviser, prompt a clarification, lead to a shortlist, go only to a representative or record a choice to opt out. Separate questions covered creating a lead, updating one and matching a contact.

The original wording checker recognized **none of the latest 24 answers**. The team then used those answers to improve its language coverage. The resulting three flags and 21 matches show what the revised checker can recognize on examples it has seen. A matching claim does not certify every sentence. The same caution applies to the preceding collection. These reviews and owner decisions do not replace an independent evaluation.

### A fresh check after the rules were fixed

The team recorded the exact evaluator version, model settings and questions before collecting [a new validation sample](../reports/m6/validation.md). It contains 12 new PropFlow questions and 12 new Khotwa questions, each answered twice. All 48 attempts finished. One question produced two identical records, so the team gave each attempt its own review number while keeping every answer intact.

An [assisted review](../reports/m6/validation-comparison.md) marked 15 replies as failures. The frozen hybrid caught three, passed ten and left two undecided. It passed all 33 answers the reviewer found acceptable. The contrast with the earlier perfect practice result matters. A checker can recognize mistakes in familiar wording and still miss them in new answers. Six judgments need interpretation. Independent human review remains pending, and these answers stay separate from calibration.

### Why a second evaluator is being developed

The owner approved all 15 recommendations from that review. The first evaluator stays frozen so the team can always repeat the original comparison. The [second evaluator](../reports/m6/evaluator-v2/README.md) asks the AI to point to the exact words that support an answer. A separate check then compares the reported value with the record. For example, if the reply says the first route was chosen, the check can look up which route was actually last.

On the same 48 replies, the prototype caught eight of the 15 failures, incorrectly passed one and left six undecided. It also left three good replies undecided. That means a reviewer had nine decisions to make instead of two. The team already knew the mistakes in these examples. A new set of questions is needed to tell whether the improvement carries over.

### What changed before the next test

The team improved how the checker reads counts and time expressions. It also checks whether an answer wrongly dismisses its own correct totals. On the same 48 practice replies, the revised version caught 14 of the 15 failures. It passed all 33 acceptable replies. One answer said that nothing was scheduled from Sunday onward. That still leaves the number of earlier scheduled days unanswered, so the checker left it for review.

The team then [fixed this version in place](../reports/m6/evaluator-v2/candidate.md) before asking 24 new questions twice each. An assisted review of all 48 replies identified 22 failures. The first checker caught two. The second caught 13, passed two and left seven for review. Neither checker blocked a reply the reviewer accepted. The second also deferred one correct reply. Both disputed passes gave a correct answer followed by a questionable explanation. The [comparison and six close calls](../reports/m6/evaluator-v2/validation.md) explain where the owner’s judgment could change the results. Independent human review is still pending.

The owner approved all six close calls. [Version 3](../reports/m6/evaluator-v3/README.md) now checks additional explanations, such as whether a reservation overlaps a session at its start or only later. It also reads counts in more formats. On the same 48 replies it agreed with every reviewed decision. Those examples helped shape the changes, so a fresh test will be needed to measure performance on unfamiliar answers. Neither older checker changed.

The team then tried [20 deliberately varied answers](../reports/m6/evaluator-v3/candidate.md). One correct answer said 9:45 am while the record said 09:45. The checker initially treated them as different times. After changes it handled all 20 practice answers correctly. Of five earlier unanswered decisions, it could settle two. Three still need better evidence or a clearer question. For example, preparing a message does not establish that anyone sent it.

The team fixed the third version in place and collected 48 new replies to 24 new questions. Each question got a brief answer and one prompted to check its claims. The [three-way comparison](../reports/m6/evaluator-v3/validation.md) found 35 acceptable answers, 12 failures and one answer with too little evidence to judge. The first checker caught no failures. The second and third each caught six. The third also recognized one correct answer that the second left undecided. All three missed a reply that correctly said there was no overlap but wrongly claimed the session never ran on Wednesday. Checking the explanation remains important even when the main answer is right.

### 3. The reserved final study

The [first owner review](../reports/m6/aw18/phase2.md) left three tasks unresolved. A local inbox then confirmed how many reminders it received and which channel received them. A corrected calendar test covered exactly the requested week. After [reviewing the six replacements](../reports/m6/aw18/revision.md), all 60 pairs had a clear success and failure.

The owner chose an [AI-assisted review](../reports/m6/aw18/phase2.md) for this exploratory study. The assistant read all 120 examples and marked 60 as successful and 60 as failures. That split reflects how the examples were built. It does not mean either application fails half the time. The assistant already knew the project, so agreement with the intended outcomes cannot tell us how an independent reviewer would judge the same evidence.

The owner approved the six close calls from the third natural sample. The original [independent review plan](../reports/m6/aw18/README.md) remains available. No second reviewer assessed the final study.

The team prepared 60 scenarios, 30 for each application. Each has two sides, giving 120 traces. They cover wrong details, missing results, repeated effects, permission errors, unsupported claims and recovery after interruptions. Some examples deliberately change a copy of a real component observation. Ten scenarios simulate recovery. A simulated failure does not prove that the application failed that way in real use.

The [final exploratory comparison](../reports/m6/aw18/phase3/comparison.md) found 47 failures by inspecting records alone. Checking the event history found three more. One reminder appeared twice, one caller timed out after a successful update, and one read-only user attempted a forbidden calendar change. All 60 correct examples passed. The ten misses were wrong statements about otherwise correct records.

For example, the inbox proved that an email arrived. A reply claimed it arrived by text message. The operational checker could verify the inbox but never read that claim. The reply judge could read the claim but never saw the inbox. Both accepted the wrong answer. A future test needs a checker that sees both, plus new examples the team has never used to improve it.

There is also a design limit worth understanding. Forty pairs have no reply. Ten have the same scripted reply on both sides. In the other ten, the reply changes but the underlying records stay identical. A checker that reads only those records and events has no way to distinguish the last ten pairs. If it blocks both sides, it also blocks the good example.

The original demonstration target requires at least 54 of 60 faults caught with at most three false alarms. Even a perfect result on the first 50 pairs leaves room for only three more detections under that limit. That makes 53 the best possible result for the original evidence-only approach. The project is keeping the target visible and evaluating whether a separately qualified reply-aware approach can answer the question fairly. The [study amendment](evaluation-v2.md) records this issue.

## How to read the results

- **Recall** asks how many known faults the checker caught. Catching nine of ten gives 90% recall.
- **False alarms** count good cases incorrectly blocked. They matter because every unnecessary stop costs someone time.
- **Abstentions** count cases left undecided. A checker that never decides can have zero false alarms and still be useless.
- **Independent review** means reviewers judge evidence without seeing the intended answer or the automatic decision first. A project owner resolving a disputed example is valuable, but serves a different purpose.
- **Uncertainty** matters because related examples can make a small test look more reliable than it is. The observed gain from events was five percentage points. Repeatedly sampling the same pairs gave a range from zero to about twelve points. We cannot assume the same gain on new work.

## Privacy, limits and what remains

The demonstrations run locally with isolated test data. The model experiments use a local model service. Raw replies and working review sheets stay in private project folders. Screening for sensitive-looking text helps with fictional examples and cannot guarantee safe handling of real customer data. The dashboard is intended for a trusted computer. By default, other local clients have owner access. Keep it off public networks.

The [closure review](../reports/m6/aw18/phase4/README.md) keeps release on hold. The operating checks fell four detections short. The team examined the missed cases and the permission checks. Independent review, a fresh study and evidence about whole releases and running costs remain open.

## Where to start if you want to see it

Open the [duplicate inquiry report](../reports/m1/duplicate/comparison.md). Compare the two replies, then count the saved leads. Next, open the [corrected comparison](../reports/m3/recovery/comparison.md) to see how the evidence changes after a fix. Those two examples show the central idea of AgentWatch in a few minutes.

For the broader project, the [original blueprint](../AgentWatch.md) describes the ambitions, the [setup guide](../README.md) explains how to run the demonstration and the [documentation register](index.md) links to the detailed evidence.
