<div align="center">

# free-swarm

**Claude plans. Free models do the work.**

Parallel Claude Code workers on free NVIDIA NIM, OpenRouter and Cerebras models,<br>
built on [Free Claude Code](https://github.com/Alishahryar1/free-claude-code), with Claude as the safety net.

[![MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Release](https://img.shields.io/github/v/release/opencue/free-cc-swarm)](https://github.com/opencue/free-cc-swarm/releases)
[![Built on Free Claude Code](https://img.shields.io/badge/built%20on-Free%20Claude%20Code-d97757)](https://github.com/Alishahryar1/free-claude-code)
[![Claude Code](https://img.shields.io/badge/for-Claude%20Code-8a63d2)](https://docs.anthropic.com/en/docs/claude-code)

<img src="assets/demo-v2.svg" alt="free-swarm HUD: workers start, hit a 429, switch model, Claude takes over" width="820">

</div>

## Why

Claude Code's subagents all run on Claude and spend your Claude quota. One session has one API
endpoint, so a subagent can't go anywhere else.

free-swarm gives every worker **its own process and its own free model**. Your main Claude
session plans and checks the work. Claude only steps in when a free worker gets stuck.

| | Claude Code subagents | free-swarm |
|---|---|---|
| Runs on | Claude | free models, Claude as fallback |
| Costs | your Claude quota | free tiers |
| Stuck worker | no handover | next free model, then Claude, with a handoff note |
| Live view | agent panel | status line + tmux: model, steps, provider state |

## Quick start

```bash
git clone https://github.com/opencue/free-cc-swarm && cd free-cc-swarm && ./install.sh
```

Then, in Claude Code:

> **free swarm:** summarize every module in `src/` into `docs/`

Already running Free Claude Code? The installer keeps your keys and only adds the swarm.

## How routing works

```mermaid
flowchart LR
    You["🧠 Claude Code<br/>plans · verifies"] --> W["⚙️ free workers"]
    W --> R{"router<br/>healthy model<br/>+ free slot"}
    R --> FCC["Free Claude Code<br/>proxy"]
    FCC --> P["NVIDIA NIM<br/>OpenRouter<br/>Cerebras"]
    W -. stuck .-> CL["🛟 next free model,<br/>then Claude"]
```

1. **Probe:** `fcc-diag --auto` tests every free model and ranks the healthy ones.
2. **Spread:** each worker gets a different model, within each provider's slot limit
   (NVIDIA 3 · OpenRouter 4 · Cerebras 1). If a provider is full, the worker moves to one with room.
3. **Proxy:** Free Claude Code turns the request into the provider's API and retries on 429.
4. **Recover:** a stuck worker moves to another free model, then to Claude. Each move comes with
   a note on what was already done.

## What you get

| | |
|---|---|
| ⚡ **Parallel free workers** | `fcc-worker run -a read\|write "task"`, full shell, no `--dangerously-skip-permissions` |
| 🤖 **Codex engine** | `fcc-worker run -e codex ...` runs the free attempt as Codex CLI (`fcc-codex exec`) in a lean `~/.fcc/codex-home`; same routing, retry and Claude takeover; shows as `Codex · <model>`, no `msg` |
| 🐝 **Mixed swarm** | `fcc-worker swarm -f tasks.txt -w`: free Claude Code, free Codex and real Claude workers from one file, validated before anything starts |
| 🧭 **Smart routing** | health probes, per-provider slots, queue, model cooldown |
| 🛟 **Never stuck** | stall diagnosis → next free model → Claude takeover |
| 👀 **Live HUD** | Claude Code status line and `tmux` (`prefix + F`): model, last steps, provider 429s |
| 💬 **Steer while it runs** | `fcc-worker msg <id> "also update the tests"` |
| 🔍 **Free code review** | `fcc-worker review -b origin/main`, ends with `VERDICT: CLEAN\|BLOCKED` |
| 🧩 **Claude Code skill** | say *"free swarm: …"* and Claude splits, launches and verifies |

**`fcc-worker top`**: every worker of every session, live

<img src="assets/top-v2.svg" alt="fcc-worker top" width="820">

**`fcc-worker diag`**: a live health check of every free model

<img src="assets/diag-v2.svg" alt="fcc-worker diag" width="820">

## Free Claude Code + free-swarm

[Free Claude Code](https://github.com/Alishahryar1/free-claude-code) by Alishahryar1 does the hard
part: it makes Claude Code talk to free providers. free-swarm is the swarm on top.

| Free Claude Code | free-swarm |
|---|---|
| Anthropic API → NVIDIA NIM, OpenRouter, Cerebras, … | many workers in parallel |
| model and key fallback per request | routing per worker, slots, queue |
| concurrency limit per provider | stall diagnosis, cooldown, Claude takeover |
| Admin UI for keys and models | live HUD, messages, free review, skill, installer |

## Pair it with gitguardex

Running many workers at once? Use [gitguardex](https://github.com/opencue/gitguardex) to keep
them apart. Each worker gets its own git worktree and branch, so parallel workers never edit
the same checkout. Every change lands through a reviewed PR, and nothing goes straight to `main`.

## Honest limits

Free models are slower and weaker than Claude. Use them for search, summaries, boilerplate and
mechanical edits with a clear check. Free tiers rate-limit, and models drop out for hours.
A worker's "done" is a claim, so verify it. Free tiers are for development and evaluation:
read the NVIDIA, OpenRouter and Cerebras terms.

---

<details>
<summary><b>Install details</b>: requirements, keys, options</summary>

```bash
./install.sh            # or let Claude do it: SETUP_WITH_CLAUDE.md
```

Linux with a systemd user session (macOS: `--no-systemd`, start `fcc-server` yourself),
Python ≥ 3.10, [uv](https://docs.astral.sh/uv/), the Claude Code CLI, and at least one free key:

| Provider | Key | Get it |
|---|---|---|
| NVIDIA NIM | `NVIDIA_NIM_API_KEY` (`nvapi-…`) | build.nvidia.com |
| OpenRouter | `OPENROUTER_API_KEY` (`sk-or-…`) | openrouter.ai/keys |
| Cerebras | `CEREBRAS_API_KEY` (`csk-…`) | cloud.cerebras.ai |

No keys are stored in this repo. The installer asks for yours, or reads them from the
environment or an existing `~/.fcc/.env`, and writes them only to `~/.fcc/.env`.
Options: `--yes`, `--no-systemd`, `--no-claude`, `--no-tmux`, `--no-test`, `--no-route`.
Remove with `./uninstall.sh` (`--purge` also deletes `~/.fcc`).

`install.sh` patches one validation in the installed FCC so it accepts
`thinking.display: "updates"`, which current Claude Code sends. Re-run it after upgrading FCC.
</details>

<details>
<summary><b>All commands</b></summary>

```bash
fcc-worker run -n docs -d ~/scratch/docs -a write -t 900 "Write a README for ./tool.py"
fcc-worker run -n find -d ~/repo -a read "Where is the retry logic for uploads? file:line"
fcc-worker run -n hard -d ~/wt/feature -a write -m claude "…"   # real Claude in the same swarm
fcc-worker run -e codex -n x -d ~/wt/x -a write "…"            # free attempt as Codex CLI
fcc-worker swarm -f tasks.txt [-t SEC] [-w]   # mixed swarm; -w waits, exit 0 only if all done
fcc-worker top                     # live view, all sessions (tmux: prefix + F)
fcc-worker status | result ID | log ID
fcc-worker msg ID|all "text"       # steer a running worker
fcc-worker stop ID|all             # stop, no takeover
fcc-worker takeover ID|all         # hand to Claude now
fcc-worker retry ID [-m claude]
fcc-worker review -d WORKTREE -b origin/main [-r bughunter|classic]  # default: GitGuardex BugHunter
fcc-worker diag [--auto]           # server, load, errors, per-model health
```

A swarm file has one task per line, `KIND | NAME | DIR | ACCESS | TASK`. KIND is `free` (free
Claude Code), `codex` (free Codex) or `claude` (real Claude, no FCC slot). TASK is text or
`@brief.md`. `#` lines are comments. Every line is checked before any worker starts, so a typo
launches nothing. `-m` pinned to a model FCC does not list is rejected at launch.

```
# kind | name | dir | access | task
free   | docs     | ~/wt/a | write | Write the install section of README.md
codex  | refactor | ~/wt/b | write | @brief-b.md
claude | auth-fix | ~/wt/c | write | @brief-c.md
```

`-a read` gives the worker Read, Glob, Grep, web access and the full shell (tests, builds, any
CLI), and tells it not to modify files. `-a write` adds Edit and Write: use it only in a
worktree or scratch dir. A denied call never fails the task; the worker continues with another
tool. Workers never commit, never push, and cannot spawn agents.
</details>

<details>
<summary><b>How a model is chosen</b>: the exact order</summary>

1. `-m MODEL` pins it: the worker waits for a slot on that provider and never switches.
2. Otherwise it round-robins over the models `fcc-diag --auto` found usable. If two or more are
   `ok`, only those are used; otherwise `slow` and `limited` (429) ones join the rotation. Models that are down or
   cooling down are skipped. The probe refreshes itself after 15 minutes.
3. If the provider has no free slot, the worker moves to a provider with room. If none has
   room, it queues.
4. With no probe data, it uses the server's default `MODEL` from `~/.fcc/.env`. Without one,
   Claude Code would send its own model name, which FCC does not know.
5. On a stall, timeout, error, a "done" without tool calls, or a write task that reports
   "done" but changed no file (`FCC_REQUIRE_WRITES=0` turns this off), it tries one more free
   model (`FCC_FREE_RETRIES`), then Claude.

**Cooldown:** a model that is itself at fault sits out for 10 minutes. A provider-wide 429 storm
lowers that provider's slots instead. The last two usable models are never cooled.
**Budget:** a Claude Code request carries a ~20k-token prompt, so a Cerebras free key
(30k tokens/min) serves about one request per minute. Treat Cerebras as a fallback.
</details>

<details>
<summary><b>Tuning</b></summary>

- Slots: `FCC_MAX_NVIDIA_NIM` (3), `FCC_MAX_OPEN_ROUTER` (4), `FCC_MAX_CEREBRAS` (1), or
  `FCC_MAX_WORKERS` for all. These are capped by the server's `PROVIDER_MAX_CONCURRENCY`.
- `FCC_STALL` (seconds of silence before a stall, 150), `FCC_FREE_RETRIES` (1),
  `FCC_REQUIRE_WRITES` (1: a write task must change a file),
  `FCC_CLAUDE_MODEL` (takeover model, `sonnet`), `FCC_CLAUDE_BIN`, `FCC_LANG=en|hu`
  (otherwise Claude Code's `language` setting is used).
- Worker files: `~/.fcc/workers/<id>/{meta,out.json,attempts.log,diag.txt}`.
</details>

## Star history

<a href="https://star-history.com/#opencue/free-cc-swarm&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=opencue/free-cc-swarm&type=Date&theme=dark" />
    <img alt="Star history" src="https://api.star-history.com/svg?repos=opencue/free-cc-swarm&type=Date" width="600" />
  </picture>
</a>

<div align="center">

MIT · Not affiliated with Anthropic, NVIDIA, OpenRouter or Cerebras.

</div>
