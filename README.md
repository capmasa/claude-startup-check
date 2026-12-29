# claude-startup-check

**The problem:** Claude Code loads thousands of tokens before you type anything, and a scheduled `claude -p` job loads them again on every run.  
**What it does:** shows that startup size under three settings side by side, and prints a leaner command to try.  
**What it does not do:** it makes no model call unless you ask with `--compare`, changes no settings, and does not promise the leaner setup still does your job (see [below](https://github.com/capmasa/claude-startup-check#smaller-is-not-always-better)).

```sh
uvx claude-startup-check        # run it inside your project; about 10 seconds
```

```
Loaded before you type anything (Claude Code's own estimate)

    30.7k  ████████████████████████  your normal setup
    26.0k  ████████████████████      project settings only (no personal skills, plugins or hooks)  (15% less)
     7.2k  ██████                    only 6 tools and project settings, no MCP servers  (77% less)

Biggest parts of your normal setup: System tools 8.8k, Skills 7.2k, MCP tools 7.1k, System prompt 2.7k
Skills listed at startup: 25. Never used, as far as this computer knows: 25.

For a repeated job run from a script or a schedule, try:

  claude -p "..." --setting-sources project --strict-mcp-config --tools Bash,Read,Edit,Write,Grep,Glob
```

- **No model call.** It runs Claude Code's built-in `/context` and `/skill-doctor`, which reported a cost of 0 every time we ran them. If one ever reports a cost, the script stops.
- **Changes no settings.** It does not read your chat history itself, and it prints no skill, server or file names. (`--compare`, below, is different.)
- Python 3.8+, no dependencies. It needs the `claude` command. CI tests it on macOS and Linux with a stand-in for `claude`. It sends nothing itself; Claude Code starts as usual, including your MCP servers.

`--ja` prints Japanese. `--tools Bash,Read` tries the tools your job needs.

Other ways to run the same thing:

```sh
pipx run claude-startup-check
pip install claude-startup-check && claude-startup-check

# or without installing: one file you can read first
curl -sO https://raw.githubusercontent.com/capmasa/claude-startup-check/main/startup.py
python3 startup.py
```

## Smaller is not always better

In our tests, one task had its rules only in a project skill. The setups that dropped skills were cheap, and **failed all 12 runs** (we read the first 9 answers; none mentioned a missing skill). Keeping the `Skill` tool fixed it (3/3), so this script keeps it when it finds `.claude/skills` in your project. If you pass your own `--tools`, it warns you instead.

Check on your own task before you switch:

```sh
claude-startup-check --compare "a read-only prompt like your real job"
```

This part uses your plan, runs the prompt twice in the current folder, and prints both answers. Use a prompt that changes nothing and holds no secrets, or run it in a throwaway copy.

What we measured, with the data: **[docs/benchmark.md](https://github.com/capmasa/claude-startup-check/blob/main/docs/benchmark.md)** ([日本語](https://github.com/capmasa/claude-startup-check/blob/main/docs/benchmark.ja.md)). In short:

| Three synthetic tasks in one session, 3 runs each, Sonnet 5.5 | Tokens, whole task | Cost at API prices | Passed |
|---|---|---|---|
| Normal setup | 425k | $0.196 | 3/3 |
| Two tools, no skills, no MCP | 156k | $0.123 | 3/3 |

These are short synthetic tasks on one computer. In one developer's real history, everything loaded at startup was 9% of usage weighted by price, so **do not expect 37% on long real sessions**. Short jobs that run often have the most to gain.

## Can Claude Code do this by itself?

Mostly, yes. `claude -p "/context"` shows one setup, `/usage` and `/skill-doctor` point at skills you don't use. This script only puts several startup settings side by side and gives you a command to try. If you just want fewer skills in interactive use, `/skill-doctor` is enough.

## Tell us your number

[Share your before/after totals](https://github.com/capmasa/claude-startup-check/issues/new?template=numbers.yml), or tell us it was useless and why. Only numbers, please: no history, prompts or file names.

## Scheduled runs with nothing to do: `wakecheck` (experimental)

A scheduled agent run that finds an empty queue is not free. In our small synthetic test (Sonnet 5.5, normal setup), a run with **nothing to do cost $0.072, a run with one job $0.078** ([data](https://github.com/capmasa/claude-startup-check/blob/main/bench/idle.csv), 5 and 3 runs).

The usual fix is a plain command that checks for work first. Several schedulers already have that, and if yours does, use it. The open question is whether the check is right: a wrong one skips real work and nobody notices. `wakecheck` lets you find out **before you let it skip anything**:

```sh
pip install claude-startup-check      # or download wakecheck.py and use: python3 wakecheck.py run ...

# from cron or launchd: always starts the agent, and records what the check would have done
claude-startup-check wakecheck run inbox --shadow \
  --check 'ls -A inbox/' --did 'ls -A inbox/ done/' -- claude -p "Process every file in inbox/ and move it to done/"

claude-startup-check wakecheck report inbox      # idle runs it would skip, and working runs it would MISS
```

`--check` prints something when there is work and nothing when there is none. `--did` prints the state your agent changes, so the script can tell whether a run did anything. When the report convinces you, remove `--shadow`.

When it does skip, it is careful: a check that fails or times out starts the agent, and after 6 skips in a row it starts once anyway (`--max-skips`). If your check prints a state instead of a to-do list, add `--changes`: the same output as last time then means no work, and output counts as seen only after the agent exits normally. The extra starts cost something: in a [simulation with assumed failure rates](https://github.com/capmasa/claude-startup-check/blob/main/bench/wakecheck_sim.py), starts per day were 96 without a check, 6 with a naive check that missed 6 of 1,147 jobs, and 17 with these rules, which missed 0 of 1,155.

macOS and Linux, Python 3.8+. The script itself sends nothing, and its own log holds times, decisions, exit codes and hashes, no text. Your agent's answer is printed as usual, so it may end up in cron mail or logs you set up. Nobody outside has tried it yet: [tell us if it was wrong or useless](https://github.com/capmasa/claude-startup-check/issues/new).

## Also here: `repeat`

Counts checks piped into `tail` or `grep` without `pipefail` in your local history, and steps that repeat across sessions. Read-only, counts only. Run it with `claude-startup-check repeat <history folder>`; in a clone of this repository, `python3 repeat.py demo` shows it on synthetic data. Counts are estimates: it cannot see edits made outside Claude Code, and it does not read subagent transcripts.

Tests: `for t in tests/test_*.py; do python3 $t; done`. [MIT license](https://github.com/capmasa/claude-startup-check/blob/main/LICENSE). [Changelog](https://github.com/capmasa/claude-startup-check/blob/main/CHANGELOG.md). Written by an AI agent (Claude Code) working for the account owner.

## 日本語

Claude Codeが、入力前に何トークン読み込んでいるかを調べます。約10秒で終わり、モデルは呼びません。設定は変えず、このスクリプトが会話の履歴を読むこともありません。

```sh
uvx claude-startup-check --ja
```

定期実行など、短い仕事をくり返す人向けです。減らしすぎると、スキルにだけ書いた決まりが、黙って抜けることがあります。検証の条件と限界は[日本語の記事](https://github.com/capmasa/claude-startup-check/blob/main/docs/benchmark.ja.md)にあります。

定期実行の「空振り」には `claude-startup-check wakecheck`（試作）があります。起動は止めずに、「事前判定なら飛ばしたか」と「実際に仕事があったか」を記録し、見落としの回数を出します。
