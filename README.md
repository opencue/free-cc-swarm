# free-swarm

free-swarm is a worker layer for Claude Code on top of Free Claude Code. Claude Code's own subagents all run on Claude models and spend your Claude quota (one session has one API endpoint, so a subagent cannot go to another provider). free-swarm keeps Claude as the planner and verifier and sends grunt work to parallel workers on free models, with Claude as the safety net when a free worker fails.

![free-swarm HUD: workers start, hit a 429, switch model, Claude takes over](assets/demo.svg)

## Quick start

```bash
git clone https://github.com/opencue/free-swarm && cd free-swarm && ./install.sh
```

In Claude Code: "free swarm: summarize every module in src/ into docs/"

## Why not just Claude Code subagents?

| | Claude Code subagents | free-swarm |
|---|---|---|
| runs on | Claude only | free models + Claude fallback |
| quota | your Claude plan/API | free tiers, Claude only on takeover |
| provider per worker | no, one endpoint per session | yes, each worker its own process |
| stalled worker | no automatic handover | next free model, then Claude with a handoff note |
| live view | agent panel | status line HUD + tmux with model, steps and provider state |

## What you get

- **One command:** `fcc-worker run -d DIR -a read|write "task"` starts a headless Claude Code
  worker on the best healthy free model.
- **Auto routing:** `fcc-diag --auto` probes every model at its provider and routes to the
  healthy ones; each worker in a swarm gets a different model/provider.
- **Fallback chain:** a free worker that fails, stalls (150 s silence), times out or "finishes"
  without real tool calls is first moved to **another free model**, then to Claude — each time
  with a handoff note of what it already did.
- **Per-provider slots:** FCC limits concurrency per provider, so fcc-worker does too
  (NVIDIA 3, OpenRouter 4, Cerebras 1 by default; a provider answering mostly 429 gets fewer).
  A worker whose provider is full moves to a model on a provider with room; only when all are
  full does it wait in a queue (`⏳ queued for a free slot`) instead of stalling inside the server.
- **Live HUD:** in the Claude Code status line and in tmux (`prefix + F`): model, tool count,
  time, and the last steps of every worker (`✓ reading foo.ts` … `▸ thinking 3s · “…”`), with
  the live thinking text and the provider state while waiting (`· nvidia_nim 429 → retry in 8.9s`).
- **Stall diagnosis:** when a worker stalls, the server log of that window is analysed
  (per-provider 429 / 5xx / timeouts, overload), shown in the HUD (`⚕ switched from …: …`); a model that is itself
  at fault is kept out of rotation for 10 minutes (not for a provider-wide 429 storm, and never
  one of the last two usable models).
- **Free review:** `fcc-worker review -d <worktree> -b <base>` ends with `VERDICT: CLEAN|BLOCKED`.
- **Skill:** say *"free swarm: …"* in Claude Code (Hungarian *"ingyenes swarmmal …"* works too).
- **Language:** English by default; follows Claude Code's `language` setting (Hungarian
  supported), or force it with `FCC_LANG=en|hu`.

![Claude Code status line with the free swarm HUD](assets/hud-v2.svg)

No API keys are stored in this repo. The installer asks for yours (or reads them from the
environment) and writes them only to `~/.fcc/.env`.

## Install

```bash
git clone https://github.com/opencue/free-swarm && cd free-swarm
./install.sh
```

Or let Claude do it: see [SETUP_WITH_CLAUDE.md](SETUP_WITH_CLAUDE.md).

Requirements: Linux with a systemd user session (macOS works with `--no-systemd`; start
`fcc-server` yourself), Python ≥ 3.10, [uv](https://docs.astral.sh/uv/), the Claude Code CLI,
and at least one free key:

| Provider | Key | Get it |
|---|---|---|
| NVIDIA NIM | `NVIDIA_NIM_API_KEY` (`nvapi-…`) | build.nvidia.com |
| OpenRouter | `OPENROUTER_API_KEY` (`sk-or-…`) | openrouter.ai/keys |
| Cerebras | `CEREBRAS_API_KEY` (`csk-…`) | cloud.cerebras.ai |

Options: `--yes` (no prompts), `--no-systemd`, `--no-claude`, `--no-tmux`, `--no-test`, `--no-route`.
Remove with `./uninstall.sh` (`--purge` also deletes `~/.fcc`).

## Use

```bash
fcc-worker run -n docs -d ~/scratch/docs -a write -t 900 "Write a README for ./tool.py"
fcc-worker run -n find -d ~/repo -a read "Where is the retry logic for uploads? file:line"
fcc-worker run -n hard -d ~/wt/feature -a write -m claude "…"   # real Claude in the same swarm
fcc-worker top                     # live view, all sessions (tmux: prefix + F)
fcc-worker status | result ID | log ID
fcc-worker stop ID|all             # stop, no takeover
fcc-worker takeover ID|all         # hand to Claude now
fcc-worker msg ID|all "text"      # tell a running worker something; it acts on it after its current step
fcc-worker retry ID [-m claude]
fcc-worker review -d WORKTREE -b origin/main [-f focus]
fcc-worker diag [--auto]           # server, load, errors, per-model health
```

`-a read` = Read, Glob, Grep, web and the **full shell** (run tests, builds, `pnpm`, any CLI);
the worker is told not to modify files. `-a write` = everything plus Edit/Write — use it only
in a worktree or scratch dir. A denied call never fails the task: the worker gets the error,
continues with another tool, and the count is recorded.
Workers never get `--dangerously-skip-permissions`, never commit or push, and cannot spawn
agents.

## Screens

**`fcc-worker top`** — every worker of every session, refreshed each second (tmux: `prefix + F`):

![fcc-worker top](assets/top-v2.svg)

**`fcc-worker diag`** — server, load, errors and a live probe of every free model; `--auto`
routes to the healthy ones:

![fcc-worker diag](assets/diag-v2.svg)

## Built on Free Claude Code

[Free Claude Code](https://github.com/Alishahryar1/free-claude-code) (by Alishahryar1) is the proxy that does the real work: it translates the Anthropic API to free providers, with per-provider concurrency limits and a fallback chain. free-swarm is a swarm FOR Free Claude Code users; if you already run FCC, one ./install.sh adds the swarm.

| Free Claude Code gives you | free-swarm adds |
|---|---|
| Anthropic API → NVIDIA NIM / OpenRouter / Cerebras / … | parallel headless workers (`fcc-worker run`) |
| model and API-key fallback inside one request | per-worker routing to healthy models, per-provider slots and a queue |
| per-provider concurrency limit | stall detection, diagnosis and cooldown |
| Admin UI for keys and models | fallback to another free model, then Claude, with a handoff note |
| | live HUD (status line, tmux), messages to running workers, free code review |
| | Claude Code skill and a one-command installer |

## Limits — read before you rely on it

- Free models are slower and weaker than Claude. They suit search, summaries, boilerplate and
  mechanical edits with a clear check — not hard design or security work.
- Free tiers are rate-limited and models come and go. A model can be down or answer 429 for hours.
- A worker's "done" is a claim. Verify the diff and run the checks yourself.
- Each provider's free tier is meant for development and evaluation, not production traffic.
  Read the terms of NVIDIA, OpenRouter and Cerebras.
- No warranty.

## Notes

- `install.sh` patches one validation in the installed FCC so it accepts
  `thinking.display: "updates"` (sent by current Claude Code); without it every worker start
  costs two rejected requests. Re-run `install.sh` after upgrading FCC.
- Tuning slots: `FCC_MAX_NVIDIA_NIM` (3), `FCC_MAX_OPEN_ROUTER` (4), `FCC_MAX_CEREBRAS` (1), or
  `FCC_MAX_WORKERS` for all; never above the server's `PROVIDER_MAX_CONCURRENCY`.
- Tuning: `FCC_STALL` (stall seconds, 150), `FCC_CLAUDE_MODEL` (takeover model, `sonnet`),
  `FCC_CLAUDE_BIN` (path to the real `claude` binary), `PROVIDER_MAX_CONCURRENCY` in `~/.fcc/.env`.

MIT. Not affiliated with Anthropic, NVIDIA, OpenRouter or Cerebras.
