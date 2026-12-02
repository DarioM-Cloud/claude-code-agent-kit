# Architecture

## The idea

One capable main model does the thinking. Sub-agents are specialists it calls only when they
**pay for themselves**: each one starts with an empty context and costs 10k to 30k tokens before it
does anything useful. Hooks enforce the few rules that must never depend on the model remembering
them.

```mermaid
flowchart TD
    U[User request] --> M[Main model: plans, decides, reviews]
    M -->|1 to 3 tool calls| M
    M -->|mechanical volume| E[explorer - haiku: search, count, summarise]
    M -->|closed plan, bounded files| X[executor - sonnet: writes code and tests]
    M -->|plan of 4+ steps or 3+ files changed| C[critic - sonnet: before and after modes]
    M -->|large or unknown tables| S[sql-cost-estimator - sonnet]
    M -->|new concept or repeated mistake| T[mentor - sonnet]
    X --> M
    M -->|before publishing| G[data-guard - haiku]
    M -->|after an external write| V[verifier - sonnet]
    G --> P[Publish]
    V --> D[Say done, with evidence]

    subgraph Hooks [Hooks: always on, no model involved]
      H1[data_shield: block credentials, ask on personal data]
      H2[backup_before_write: copy before overwrite]
      H3[context_reminders: routing rule, verify after writes]
      H4[status_line: model, context, deadline]
    end
```

## Routing by weight

| Work | Who | Why |
|---|---|---|
| 1 to 3 tool calls | main model | Cheaper than starting any agent |
| Read or search across many files, pages or tickets | `explorer` (haiku) | Volume work; only the conclusion comes back |
| Execute a plan that is already decided | `executor` (sonnet) | Bounded file list, no design decisions |
| Judgment, design, final review | main model | Needs the whole context |
| Check a plan before, or the scope after | `critic` | An independent read, not anchored on the author |
| Before anything leaves the team | `data-guard` | Last barrier for sensitive data |
| After a write to an external system | `verifier` | Connectors can say "OK" and do nothing |

Two budget rules sit on top of everything: **at most one reviewer per message**, and **no agents
at all** for questions, conversation or one-file changes.

## Why hooks, not only instructions

Instructions are followed most of the time. Hooks are followed every time.

| Rule | As an instruction | As a hook |
|---|---|---|
| Never write a credential | The model may paste a token from a log | `data_shield` denies the tool call |
| Back up before overwriting | Easy to forget in a long session | `backup_before_write` copies every file |
| Verify after external writes | Tends to be skipped when the tool says "OK" | `context_reminders` injects the reminder right after the write |

Every hook fails safe: the data shield exits with an error (the call is not silently allowed) and
the backup hook never blocks the edit.

## Lessons that shaped the agents

- **"OK" is not evidence.** A wiki connector reported a page move as successful and moved nothing.
  That is why `verifier` exists and why it runs the tests itself instead of trusting a summary.
- **Sub-agents drift out of scope.** One changed a user interface to dark mode without being asked.
  The `critic` got an AFTER mode that classifies every change as Asked, Needed or Extra.
- **Reviewers can run out of budget before reading.** A data review that spends its calls on
  pattern searches can call something safe without having read the files. `data-guard` now reads
  first and lists what it could not read.
- **Masking can hide numbers.** Eight different e-mails masked the same way looked like one; the
  data shield now counts distinct values before masking (covered by a test).
- **`LIMIT` does not make a query cheap.** Without pruning, a sample scans the whole table. That is
  the job of `sql-cost-estimator`, which never runs the query it evaluates.
