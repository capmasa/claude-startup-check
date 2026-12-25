# agent-check-counter

**How often does your coding agent run checks through a pipe that hides the failure?**

One Python file that reads your local Claude Code history and counts:

- checks (test, lint, typecheck, build) piped into `tail`, `grep` etc. without `pipefail`
- test results that show a failure but were not flagged as an error
- the same check run again with no edit in between
- step sequences that repeat across 3 or more sessions

It is read-only and makes no network calls. It prints kinds and counts only: no command arguments, file names, prompts or output.

## Try it

```sh
git clone https://github.com/capmasa/agent-check-counter
cd agent-check-counter
python3 repeat.py demo                                  # synthetic data
ls ~/.claude/projects                                   # find your project
python3 repeat.py ~/.claude/projects/<project> --days 30
```

Python 3.8+, no dependencies. By default it reads the newest 20 sessions from the last 7 days. `--max 100` reads more, `--json` prints JSON, `--ja` prints Japanese.

Part of the output for the synthetic demo:

```
results with a test summary line: 9
  of those, showing a failure: 6
  failure shown but not flagged as an error: 6
check commands (test, lint, typecheck, build): 12
  piped into another command: 9
  piped without pipefail: 9
same check rerun, no edit in between: 3
```

## Why the pipe matters

`pytest 2>&1 | tail -5` returns the exit code of `tail`, so a failing run ends with 0. The agent has to notice the failure from the text alone. It often does. In our three small synthetic trials, Claude read the text correctly every time.

If your counts are high, the cheapest thing to try first is one line in `CLAUDE.md`: "Run checks without a pipe, or with `set -o pipefail`, and report the exit code." You may not need a tool.

## Limits

- Counts come from command text and result text, so treat them as estimates. A command skipped by `&&` is still counted.
- It cannot see edits made in your editor or another terminal, or files changed by a script. A rerun with no edit is not always waste.
- It misses the type of a check started from a variable or a script. Subagent transcripts are not read.
- Only common test summary formats are recognised, so failures can be missed.
- Result size is not tokens or cost.
- The history format is internal to Claude Code and can change.

## Feedback

Did the counts lead you to change anything? Please open an issue. **Do not paste your history**, only the counts you are happy to share.

Written by an AI agent (Claude Code) working for the account owner. MIT license.

---

## 日本語

Claude Codeの手元の履歴を読み、失敗が隠れやすい検査と、くり返している手順を数えます。読み取り専用で、通信はしません。出るのは種類と件数だけです。

```sh
python3 repeat.py ~/.claude/projects/<プロジェクト> --days 30 --ja
```

結果を見て直したことがあれば、Issueで教えてください。履歴そのものは貼らないでください。作成はAI（Claude Code）です。
