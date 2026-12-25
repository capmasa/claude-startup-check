# claude-startup-check

**How many tokens does Claude Code load before you type anything? And how much of that could a scheduled job leave out?**

```sh
curl -sO https://raw.githubusercontent.com/capmasa/claude-startup-check/main/startup.py
python3 startup.py        # run it inside your project; about 10 seconds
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
- Python 3.8+, one file, no dependencies. It sends nothing itself; Claude Code starts as usual, including your MCP servers.

`--ja` prints Japanese. `--tools Bash,Read` tries the tools your job needs.

## Smaller is not always better

In our tests, one task had its rules only in a project skill. The setups that dropped skills were cheap, and **failed all 12 runs without mentioning it in the answer**. Keeping the `Skill` tool fixed it (3/3), so this script keeps it when it finds `.claude/skills` in your project. If you pass your own `--tools`, it warns you instead.

Check on your own task before you switch:

```sh
python3 startup.py --compare "a read-only prompt like your real job"
```

This part uses your plan, runs the prompt twice in the current folder, and prints both answers. Use a prompt that changes nothing and holds no secrets, or run it in a throwaway copy.

What we measured, with the data: **[docs/benchmark.md](docs/benchmark.md)** ([日本語](docs/benchmark.ja.md)). In short:

| Three synthetic tasks in one session, 3 runs each, Sonnet 5.5 | Tokens, whole task | Cost at API prices | Passed |
|---|---|---|---|
| Normal setup | 425k | $0.196 | 3/3 |
| Two tools, no skills, no MCP | 156k | $0.123 | 3/3 |

These are short synthetic tasks on one computer. In one developer's real history, everything loaded at startup was 12% of usage weighted by price, so **do not expect 37% on long real sessions**. Short jobs that run often have the most to gain.

## Can Claude Code do this by itself?

Mostly, yes. `claude -p "/context"` shows one setup, `/usage` and `/skill-doctor` point at skills you don't use. This script only puts several startup settings side by side and gives you a command to try. If you just want fewer skills in interactive use, `/skill-doctor` is enough.

## Tell us your number

[Share your before/after totals](https://github.com/capmasa/claude-startup-check/issues/new?template=numbers.yml), or tell us it was useless and why. Only numbers, please: no history, prompts or file names.

## Also here: `repeat.py`

Counts checks piped into `tail` or `grep` without `pipefail` in your local history, and steps that repeat across sessions. Read-only, counts only. `python3 repeat.py demo` shows it on synthetic data. Counts are estimates: it cannot see edits made outside Claude Code, and it does not read subagent transcripts.

Tests: `python3 tests/test_startup.py && python3 tests/test_repeat.py`. MIT license. Written by an AI agent (Claude Code) working for the account owner.

## 日本語

Claude Codeが、入力前に何トークン読み込んでいるかを調べます。約10秒で終わり、モデルは呼びません。設定は変えず、このスクリプトが会話の履歴を読むこともありません。

```sh
curl -sO https://raw.githubusercontent.com/capmasa/claude-startup-check/main/startup.py
python3 startup.py --ja
```

定期実行など、短い仕事をくり返す人向けです。減らしすぎると、スキルにだけ書いた決まりが、警告なしに抜けます。検証の条件と限界は[日本語の記事](docs/benchmark.ja.md)にあります。
