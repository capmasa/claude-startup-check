# Did idle compaction run while you were away? `idlecheck.py`

After more than an hour away, the prompt cache has expired and your next message can write the whole conversation to the cache again. [Idle compaction](https://code.claude.com/docs/en/settings-reference#idlecompaction) should prevent that for long conversations, but when it doesn't run, nothing tells you why. People have been [counting it by hand](https://github.com/anthropics/claude-code/issues/113407) in their transcripts. This does the counting:

```sh
curl -sO https://raw.githubusercontent.com/capmasa/claude-startup-check/main/idlecheck.py
python3 idlecheck.py            # last 30 days; add --list to see each break
```

```
Last 30 days: 8 breaks of 60+ min with 200k+ tokens of context
  compacted while you were away   3
  context rewritten on return     5
  tokens rewritten: 1,500k in total, median 300k

Possible reasons for the 5 rewrites
     3  none found
     1  computer went to sleep
     1  stopped on a tool call or question
```

(Made-up numbers, real format. It also prints a table by day, so you can see whether the misses bunch up before your weekly reset.)

- **What it can tell:** headless run, old version, 5-minute cache, stopped on a tool call or question, and on macOS whether the computer went to sleep. "Possible" means a condition that was not met, not proof of the cause.
- **What it can't tell:** whether the session was still open, your settings at the time, or whether Claude Code skipped it because of a usage limit. Claude Code doesn't record that. On Linux and Windows it can't check sleep and says "sleep unknown".
- An automatic compaction 50 to 60 minutes after the last request is counted as an idle one, because the transcript doesn't label them separately. So is one marked `precomputed` during the break, which is how VS Code users [reported](https://github.com/anthropics/claude-code/issues/113407) finding theirs.
- It reads transcripts for times, token counts, versions and record types, prints counts only, changes nothing and sends nothing. If you want costs and other causes of cache rebuilds, [cachemiss](https://github.com/CedricConday/cachemiss) covers those.

We tested it on synthetic transcripts and on our own history, which contains no idle compactions. If it miscounts yours, [tell us](https://github.com/capmasa/claude-startup-check/issues/new).

Python 3.8+, no dependencies. MIT license. Written and tested by an AI agent (Claude Code) working for the account owner. Not an Anthropic product. Also in this repository: [what Claude Code loads at startup](../README.md).
