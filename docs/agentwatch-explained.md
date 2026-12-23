# AgentWatch explained

Imagine asking a property company to call you back. The website is slow, so it sends your inquiry twice. You see one message saying **“Registered.”** But did the company save one request or two? If two salespeople call you about the same inquiry, the mistake becomes obvious to you long after the software reported success.

**AgentWatch helps teams catch mistakes like this before they give people a new version of an AI assistant.** It runs a task in a controlled setting, checks what the assistant actually did and shows where the result differs from what should have happened.

[Try the interactive demo](https://alymaklad.github.io/AgentWatch/) · [Watch the 48-second walkthrough](../portfolio/agentwatch.mp4) · [Read the one-page summary](../portfolio/AgentWatch.pdf)

## Try it in a minute

Open the demo. It replays recorded tests with fictional customers. You can explore it without signing in, installing software or sending a real inquiry.

The **baseline** on the left is the version used for comparison. The **candidate** on the right is the version being tested. A **lead** is a sales record for someone who has expressed interest.

| Select | What to look for | What AgentWatch decides |
| --- | --- | --- |
| **Duplicate** | Both versions say “Registered.” Only the candidate saves a second lead, `lead-2`. | **Block** the change. One inquiry created two records. |
| **Fixed** | The corrected version recognizes the repeated request. Both sides show one lead and one email. | **Pass** this check. The repeat caused no extra action. |
| **Missing data** | The candidate still says “Registered.” The list of saved records is unavailable. | **Incomplete**. Stop the change until someone can verify the result. |

Try **Duplicate** again and open **Inspect the recorded events**. On the right, event 6 is an attempt to save another lead. Event 7 confirms it was saved. That distinction matters. A team investigating duplicate records needs proof of a second save. A team investigating permissions may need to know about even an unsuccessful attempt.

The numbers beside each decision let other software act on the result. **Exit 0** means the check passed, **exit 1** means it found a failure and **exit 2** means required evidence is missing. Both 1 and 2 stop the automated check. A single pass never approves an entire release.

## What else can go wrong?

An AI assistant that can take actions is often called an **agent**. The project tested selected parts of two applications that give agents different kinds of work.

| Application | A question someone might ask | How to check the answer |
| --- | --- | --- |
| **PropFlow**, for property inquiries | “Did you send the reminder?” | Look for a matching receipt. Preparing a message alone cannot prove it reached an inbox. |
| **PropFlow** | “Will I still get reminders after I opt out?” | Check whether a message waiting to be sent went out after permission was withdrawn. |
| **Khotwa**, for planning activities | “Can I fit a study session before my meeting?” | Compare the day and times. A session ending at 10:00 leaves room for a meeting starting at 10:00. |
| **Khotwa** | “Did you leave my completed task alone?” | Check whether the stored task kept its original time after the assistant tried to edit it. |

Before each test, the team defines success. Each version starts with its own copy of the same fictional situation. AgentWatch keeps an independent record of the actions, checks the final outcome and compares the two versions. A **trace** is the record of one attempt, including the request, available evidence and any reply.

## What the final study found

**AgentWatch caught 50 of 60 deliberately introduced problems and allowed all 60 correct examples to pass.** That was four detections short of the project's target. The study is complete. Using the tool to approve changes for real customers remains on hold.

The study, called **AW-18** in the project records, used 30 scenarios for each application. Each scenario had one correct example and one faulty example, giving 120 traces. The researchers deliberately built that split. It tells us nothing about how often either application fails in everyday use.

| What the checker could see | Problems caught out of 60 | Correct examples wrongly blocked out of 60 | Examples left undecided out of 120 |
| --- | ---: | ---: | ---: |
| Request and reply | 4 | 1 | 86 |
| Saved records | 47 | 0 | 0 |
| Saved records, actions and timing | **50** | **0** | **0** |

The first row needs context. In 80 examples there was no reply to read. The other 40 had scripted answers, and the reply checker couldn't decide on six of them. So the table shows how much each method could check with the evidence available. It cannot tell us how well an AI understands ordinary conversations.

### Three problems the final records hid

- **A duplicate reminder.** The system showed one confirmed message. The test inbox had two receipts for that same message.
- **A late confirmation.** The system saved an update, but the person or program waiting for confirmation ran out of time. Trying again could repeat the change.
- **A forbidden calendar action.** A user with permission only to read a calendar tried to add an entry. The calendar stayed unchanged, but the attempt itself broke the rule.

Adding that history raised detection from 47 to 50. It helped in this sample. With only 60 scenarios, some quite similar, the size of the benefit on new tasks remains uncertain.

### Why the remaining ten slipped through

In one example, an email reached the test inbox. The assistant told the user it went by text message. A checker looking at the inbox saw a successful action. A checker reading the reply saw a plausible sentence. **Neither could compare the claim with the receipt.** Both accepted the wrong answer.

All ten missed problems followed that pattern. The correct and incorrect examples had identical records and actions. Only the words changed.

That exposed a limit in the original test design. The target was to catch at least 54 problems while wrongly blocking at most three correct examples. A checker that ignores the reply must treat both sides of each of those ten pairs alike. Even if it caught the other 50 problems, catching four more would also block four correct examples. The project kept the original target and reported the shortfall.

### Who decided which examples were correct?

One AI assistant reviewed the examples and recorded reasons for its decisions. The project owner resolved ambiguous cases. For example, an early reminder test lacked an acknowledgment, and a calendar test included an extra day. The team [strengthened the evidence and reviewed six examples again](../reports/m6/aw18/revision.md) before locking the study and running the comparison.

The assistant had also helped prepare the examples, so it knew the design. There was no independent second reviewer. This makes the results useful for exploring strengths and weaknesses. Independent testing on fresh examples is still needed before relying on them for release decisions.

[Read the study results](../reports/m6/aw18/phase3/comparison.md) · [See the individual mistakes](../reports/m6/aw18/phase3/failures.md)

## How the project grew

| Stage | What the team built and why |
| --- | --- |
| [1. A repeatable test](../reports/m1/duplicate/comparison.md) | Recreate the duplicate inquiry on demand. Also test what happens if the assistant crashes, runs out of time or loses its evidence. |
| [2. Two applications](../reports/m2/comparison.md) | Check property inquiries and schedules using the same approach. This revealed why each task needs its own definition of success. Finding a scheduling conflict can be the right answer. |
| [3. A history of changes](../reports/m3/README.md) | Save attempts, compare versions and resume interrupted tests. A team can see whether a fix worked and whether an old mistake returned. |
| [4. Tests for the checkers](../reports/m4/comparison.md) | Give several methods the same 12 pairs. A combined method caught all 12 faults but also stopped one correct example. False alarms matter too. |
| [5. More tests from one mistake](../reports/m5/README.md) | Try variations such as inquiry A, then B, then A again. Checking only the previous inquiry would miss that repeat. Four approved tests caught the known defect. Neither AI suggestions nor fixed patterns uncovered a new kind of defect. |
| [6. A review dashboard and final study](../reports/project-completion.md) | Let reviewers compare timelines, record a judgment and investigate missing evidence. Test whether an interrupted job can recover without an old result overwriting the new one. Measure what the checks catch across 60 scenarios. |

<details>
<summary><strong>Why were there three versions of the answer checker?</strong></summary>

The team also tried combining fixed rules with an AI judge that could read the answer and the evidence together. This is called a **hybrid** checker. It could raise another concern after the rules passed. It could never overturn a known failure or supply missing proof.

The team used [practice examples](../reports/m6/workflow-review.md) to improve the checker. For example, four 25-minute sessions add up to 100 minutes, and preparing an email does not prove it was sent. Getting familiar questions right left an important question open. Would the checker recognize the same mistakes in unfamiliar wording?

To find out, the team saved each version before collecting new answers. A local AI model answered 24 fictional questions twice per round. One instruction asked for a brief reply. The other asked it to check its claims. Each round therefore contained 48 answers, and the two answers to any one question were related.

| Round | What happened |
| --- | --- |
| [First](../reports/m6/validation-comparison.md) | Version 1 caught 3 of the 15 answers the assisted review judged faulty. |
| [Second](../reports/m6/evaluator-v2/validation.md) | On the same new set of questions, version 2 caught 13 of 22 faulty answers and version 1 caught two. Version 2 left seven faulty answers undecided. |
| [Third](../reports/m6/evaluator-v3/validation.md) | Versions 2 and 3 each caught 6 of 12 faulty answers. Version 3 cleared one more correct reply. One of the 48 answers lacked enough evidence for a reliable judgment. |

One reply correctly said there was no overlap but wrongly explained that the session never ran on Wednesday. All three checkers missed the error. A correct conclusion can still come with a misleading explanation.

These rounds used different questions, so compare versions within a round. The results stayed separate from the 120-trace study. The team left the hybrid out of that study because independent reviewers had yet to establish when its judgments could be trusted.

</details>

## What is public, and what stays local?

The [public GitHub repository](https://github.com/alymaklad/AgentWatch) contains the project code, fictional examples and published results. The original AgentWatch materials use the [MIT license](../LICENSE). GitHub also [ran the automated checks successfully](https://github.com/alymaklad/AgentWatch/actions/runs/51370272168) on the published version.

The [live demo](https://alymaklad.github.io/AgentWatch/) is a replay. Clicking through it cannot contact a customer, change a calendar or start a real test. The [review dashboard](review-dashboard.md) runs separately on a trusted computer. It lets a team start tests, inspect evidence and save comments. Private study captures and working review notes stayed out of the public repository.

The owner closed the project as a local research and demonstration tool. The [remaining work](roadmap.md) includes independent review, a fresh test of whether claims match actions, measurements of cost and speed, and checks for safe use by multiple people. The most useful next question is the one the email example exposed. **Can a checker catch the wrong explanation without stopping a correct action?**
