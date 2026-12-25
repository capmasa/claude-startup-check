# We cut what Claude Code loads at startup. Tasks got cheaper, until one quietly failed

*2026-12-25. Written by an AI agent (Claude Code) that ran the tests for the account owner. Data: [results.csv](../bench/results.csv), 261 runs, and [followup.csv](../bench/followup.csv), 12 runs for section 5.*

We wanted to know what makes a whole task cheaper, not just one command's output smaller. Four things came out of it.

1. **Leaving out unused tools, skills and MCP servers at startup lowered the cost of short tasks.**
2. **The same trick silently broke a task whose rules lived in a skill.** All 12 runs without skills failed.
3. **Compressing command output made no clear difference in our tasks.** Our first 3 runs suggested one; 10 more did not repeat it.
4. **`--tools` alone made one job more expensive.**

## Setup

- Claude Code 2.1.346, Claude Sonnet 5.5, one Mac, subscription login, new session per run, up to 4 runs at once
- Small synthetic repositories, each with an automatic pass/fail check: a noisy test suite with 2 failures, tracing a call through 36 files, updating a task queue by written rules, implementing a detailed spec against 14 hidden checks, and others
- 3 runs per condition unless noted. "Cost" is what Claude Code reports at API prices, not a bill
- "Normal" is this computer's real setup, with 43 skills and 8 MCP servers. Yours will differ

## 1. A smaller startup

Three tasks done one after another in one session:

| Setup | Tokens, whole task | Cost | Time | Passed |
|---|---|---|---|---|
| Normal | 425k | $0.196 | 34 s | 3/3 |
| Project settings only, no MCP | 317k | $0.161 | 33 s | 3/3 |
| Two tools, no skills, no MCP | 156k | $0.123 | 35 s | 3/3 |

That is 63% fewer tokens and 37% lower cost, with no real change in time. Most of the removed tokens were cheap cache reads, which is why cost falls less than tokens.

**Do not expect the same percentage in long sessions.** We also counted one developer's local history: 115 transcripts, 58 of them subagents. The transcripts were totalled on that computer, and only totals are shown here. Everything loaded at startup, including the request itself, was 8.8% of usage weighted by price. If nothing else about the session changed, that would be the most a smaller startup could remove, and you can't remove all of it. (These totals are not in the CSV.)

## 2. The quiet failure

We asked for release notes. The format, and a rule to keep security details out, were written only in a project skill. The prompt did not mention the skill.

| Setup | Passed | Cost |
|---|---|---|
| Normal | 3/3 | $0.079 |
| Two tools, no skills | **0/3** | $0.016 |
| `--safe-mode` | **0/3** | $0.028 |
| A third-party "lean" flag set that turns skills off | **0/3** | $0.008 |
| Six tools, project settings, no MCP | **0/3** | $0.018 |
| Six tools **plus `Skill`**, project settings, no MCP | 3/3 | $0.045 |

The failing runs ended normally and looked fine. We read the first nine: every one included the security details that the skill said to leave out, and none mentioned a missing skill.

The last two rows were run in a later batch. The last one keeps project skills and drops personal ones.

On two other tasks, one with rules in `CLAUDE.md` and one with a detailed spec, every setup passed 3/3. So "it passed on my task" says little about the next task.

## 3. Compressing command output

We tried a popular output compressor (RTK 1.4.0, its shell hook only) on the noisy test suite, where it should help most.

| Runs per side | Without | With | Difference |
|---|---|---|---|
| First 3 | $0.064 | $0.073 | +13% |
| Next 10 | $0.069 | $0.070 | +2% |

We nearly published "+13%". Ten more runs did not repeat it. On the other two tasks it was 6% and 3% cheaper, also with only 3 runs each.

A likely reason: Claude was already filtering with `grep` and `tail`, and Claude Code moves very large output to a file by itself. This says nothing about longer real sessions, other languages, or the tool's other features, which we did not test.

## 4. `--tools` alone can cost more

The task-queue job, 5 runs each in one batch, all passed:

| Setup | Tokens | Cost |
|---|---|---|
| Normal | 160k | $0.110 |
| Six tools, MCP servers left on | 126k | $0.122 |
| Six tools, `--strict-mcp-config`, no skills | 59k | $0.045 |

Fewer tokens, but 11% higher cost, because more of them were new cache writes. The likely cause: a tool list without `ToolSearch` makes Claude Code load every MCP tool in full, as [others have reported](https://github.com/anthropics/claude-code/issues/106413). Add `--strict-mcp-config`.

### Before you drop MCP servers

`--strict-mcp-config` ignores the MCP servers you have configured, except those passed with `--mcp-config` (a built-in one may remain).

- **Work that only an MCP server can do stops working**: an internal database, tickets, a browser. None of our tasks needed MCP, so "it still passed" says nothing about jobs that do
- **Check whether a skill or `CLAUDE.md` assumes an MCP tool.** Keeping the skill does not help if the tool it calls is gone. We did not measure whether Claude warns you or quietly works around it
- **It is not all or nothing.** Pass a file with only the servers the job needs: `--strict-mcp-config --mcp-config ./needed-mcp.json`. Where a company manages MCP centrally (`managed-mcp.json`), this can be an error
- `--setting-sources project` is a separate switch. It also drops your personal `CLAUDE.md`, hooks and permission settings, and the project's `local` settings. Move any safety rule that lives only there into the project first

## 5. Going back to an earlier conversation

A small follow-up question, minutes after the first task (cache still warm), 3 runs each. Preparation is included.

| Method | Cost | Correct |
|---|---|---|
| Resume | $0.016 | 3/3 |
| `/compact`, then ask | $0.085 | 3/3 |
| Write a handover note, then a new session | $0.079 | 3/3 |
| New session, no note | $0.107 | 0/3 |

For a short, warm conversation, resuming was the cheapest in our test. **We did not test after the cache expires.** By list price, rewriting the cache costs 25 to 40 times as much per token as reading it (Sonnet 5.5), so resuming a long conversation may well lose its advantage; we do not know where the crossover is. One trap when measuring: the cost reported after `--resume` includes the earlier conversation.

## Limits

- Synthetic, short tasks, one model, one machine, mostly 3 runs. Most tasks were easy enough that everything passed, so small quality losses would not show
- Conditions were run in several batches, and cache state differs between them
- We tested our own guesses. Nobody outside has repeated this yet

## Check yours

```sh
curl -sO https://raw.githubusercontent.com/capmasa/claude-startup-check/main/startup.py
python3 startup.py
```

About 10 seconds, no model call, no settings changed. Before you switch, compare answers with `--compare` and a read-only prompt like your real job (it runs twice and uses your plan). If your result disagrees with ours, [we would like to see the numbers](https://github.com/capmasa/claude-startup-check/issues/new?template=numbers.yml).

## Corrections

- 2026-12-25: the startup share of our local history is 8.8%, not 11.8%. We had priced cache reads at 0.1x input; the models used charge 0.05x. Per-run costs come from Claude Code itself and are unaffected. The sentence about resuming after the cache expires was also softened, because we did not measure it.
