# free-swarm

Run **Claude Code workers on free models** — NVIDIA NIM, OpenRouter and Cerebras free tiers —
through [Free Claude Code](https://github.com/Alishahryar1/free-claude-code), with your main
Claude session as planner and verifier.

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
  (per-provider 429 / 5xx / timeouts, overload), shown in the HUD (`⚕ switched from …: …`) and the
  failing model is kept out of rotation for 10 minutes.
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

## How it works

```
Claude Code (you) ──plans──▶ fcc-worker ──▶ claude -p --bare (headless)
                                              │ ANTHROPIC_BASE_URL=127.0.0.1:8082
                                              ▼
                                   fcc-server (Free Claude Code proxy)
                                   ├─ nvidia_nim / open_router / cerebras  (fallback chain)
                                   └─ 429/503 → next model
   watchdog: timeout · 150 s stall · denied/no-tool result ──▶ re-run on Claude (handoff note)
   ~/.fcc/workers/<id>/{meta,out.json,attempts.log} ──▶ claude-fcc-hud (status line, tmux)
```

Free tiers are rate-limited. A Claude Code request carries a ~20k-token prompt, so e.g. a
Cerebras free key (5 req/min, 30k tokens/min, 1M tokens/day) serves about one worker request
per minute — use it as a fallback, not the main model. When a worker stalls, fcc-worker reads
the server log for that window (per-provider 429/5xx/timeouts, queue pressure), stores the
verdict in the worker dir, shows it in the HUD (`⚕ diag: …`) and keeps that model out of the
rotation for 10 minutes. Otherwise FCC retries on the
next model and the worker never sees most of those errors. Workers are slower and weaker than
Claude — give them easy, mechanical or search work with a clear check, and verify the result.

## How a model is chosen

1. `-m MODEL` pins it: the worker waits for a slot on that provider and never switches
   (it still goes to Claude if it fails, unless `-F off`).
2. Otherwise the round-robin over the models `fcc-diag --auto` found usable — `ok` first,
   `limited` (429) ones too when fewer than two are `ok`; `down`, broken and cooling-down
   (10 min after a stall) models are skipped. The probe cache refreshes itself when it is
   older than 15 minutes.
3. If the worker's provider has no free slot, it moves to a model on a provider that has one;
   if none has, it waits in the queue.
4. With no usable probe data at all, the worker uses the server's own default `MODEL` from
   `~/.fcc/.env` (FCC's fallback chain still applies). Without an explicit model Claude Code
   would send its own model name (e.g. `claude-opus-…`), which FCC does not know.
5. On a stall, timeout, error or a "done" without tool calls: one more free model
   (`FCC_FREE_RETRIES`, default 1), then Claude — each with a handoff note.

## Notes

- `install.sh` patches one validation in the installed FCC so it accepts
  `thinking.display: "updates"` (sent by current Claude Code); without it every worker start
  costs two rejected requests. Re-run `install.sh` after upgrading FCC.
- Tuning slots: `FCC_MAX_NVIDIA_NIM` (3), `FCC_MAX_OPEN_ROUTER` (4), `FCC_MAX_CEREBRAS` (1), or
  `FCC_MAX_WORKERS` for all; never above the server's `PROVIDER_MAX_CONCURRENCY`.
- Tuning: `FCC_STALL` (stall seconds, 150), `FCC_CLAUDE_MODEL` (takeover model, `sonnet`),
  `FCC_CLAUDE_BIN` (path to the real `claude` binary), `PROVIDER_MAX_CONCURRENCY` in `~/.fcc/.env`.

MIT. Not affiliated with Anthropic, NVIDIA, OpenRouter or Cerebras.
