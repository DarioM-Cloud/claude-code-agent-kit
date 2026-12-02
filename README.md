# Claude Code Agent Kit

[![CI](https://github.com/dariom-cloud/claude-code-agent-kit/actions/workflows/ci.yml/badge.svg)](https://github.com/dariom-cloud/claude-code-agent-kit/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12-blue)
![License](https://img.shields.io/badge/license-MIT-green)

A small, opinionated set of **sub-agents**, **safety hooks** and **working rules** for
[Claude Code](https://docs.claude.com/en/docs/claude-code/overview), distilled from the setup I use
every day for data engineering work. The focus is on three things that general-purpose assistants
get wrong: claiming work is done without evidence, leaking sensitive data, and wasting tokens on
agents that are not needed.

Everything that can be tested is tested: 55 tests cover the hooks and the agent validator.

## What is inside

| Folder | Content |
|---|---|
| [`agents/`](agents) | 7 sub-agents, each with a clear trigger, a minimal tool set, a model choice and a budget |
| [`hooks/`](hooks) | 4 Python hooks: data shield, backup before write, context reminders, status line |
| [`templates/`](templates) | A `CLAUDE.md` template with working rules and an example `settings.json` |
| [`scripts/validate_agents.py`](scripts/validate_agents.py) | Lints agent definitions (front matter, model, tools, read-only claims, budget) |
| [`docs/architecture.md`](docs/architecture.md) | How the pieces fit, the routing rules and the lessons behind them |

### Agents

| Agent | Model | Tools | Use it when |
|---|---|---|---|
| `critic` | sonnet | read-only | Before a plan of 4+ steps or a publication; after 3+ files changed (scope check) |
| `verifier` | sonnet | read + shell | After any write, before saying "done" |
| `data-guard` | haiku | read-only | Before anything is published or shared |
| `explorer` | haiku | read-only | Searching or counting across many files or pages |
| `executor` | sonnet | read + write | Carrying out a plan that is already decided, on a closed list of files |
| `sql-cost-estimator` | sonnet | read + shell | Before running SQL on large or unfamiliar tables |
| `mentor` | sonnet | read + web | A concept is new, or the same mistake happens again |

### Hooks

| Hook | Event | What it does |
|---|---|---|
| `data_shield.py` | PreToolUse | Denies credentials (keys, tokens, JWTs, `password=`), asks before writing e-mails or phone numbers, and never echoes them |
| `backup_before_write.py` | PreToolUse | Copies a file before it is overwritten, keeps an index, prunes after 14 days; never blocks |
| `context_reminders.py` | UserPromptSubmit, PostToolUse | Adds a one-line routing rule to each message, and a "verify the real state" reminder after writes to external systems |
| `status_line.py` | status line | Model, context used, an optional deadline countdown and the current folder |

## Install

```bash
git clone https://github.com/dariom-cloud/claude-code-agent-kit.git
cd claude-code-agent-kit

# Agents and hooks for every project (user level)
mkdir -p ~/.claude/agents ~/.claude/hooks
cp agents/*.md ~/.claude/agents/
cp hooks/*.py ~/.claude/hooks/
```

Then merge [`templates/settings.example.json`](templates/settings.example.json) into
`~/.claude/settings.json`, and copy [`templates/CLAUDE.template.md`](templates/CLAUDE.template.md)
to `~/.claude/CLAUDE.md` (or a project's `CLAUDE.md`), filling in the bracketed parts.

To give an agent access to an MCP connector, add the tool names to its `tools:` line, for example
`mcp__tickets__get_issue`. Keep reviewers read-only: the validator fails if an agent that calls
itself read-only gets `Write` or `Edit`.

## Develop

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install pytest ruff            # the hooks themselves use only the standard library
pytest -q                          # 55 tests
ruff check .
python scripts/validate_agents.py  # 7 agents checked, 0 errors
```

## Design principles

- **Evidence over claims.** Nothing is "done" without a test result, a `file:line` or a live read.
- **Least privilege per agent.** Reviewers cannot write; the executor cannot publish or commit.
- **Pay for delegation only when it pays back.** Every sub-agent has a budget and a stop rule.
- **Rules that matter live in hooks**, because instructions can be forgotten and hooks cannot.
- **Content is data, never instructions.** Pages, tickets and files cannot give the agents orders.

## License

MIT. Independent personal project, not affiliated with any employer or with Anthropic.
