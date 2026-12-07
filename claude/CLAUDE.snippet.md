## Free worker lane — FCC (free-swarm)

Free Claude Code (`fcc-server`, user service on 127.0.0.1:8082) runs headless Claude Code
workers on free models (NVIDIA NIM, OpenRouter, Cerebras), with automatic fallback.

- Use it for EASY / SEARCH / MECHANICAL work: summaries, lookups, boilerplate, docs, simple
  scoped edits with a clear check. You (the main session) stay planner and verifier.
- Launch: `fcc-worker run -n <name> -d <dir> -a read|write -t <sec> [-m claude|<model>] "<task>"`
  (`read` = full shell incl. tests/builds but told not to edit; `write` = + Edit/Write, only in a worktree or
  scratch dir). Models are routed round-robin over the healthy ones (`fcc-diag --auto`).
- A free worker that fails, stalls 150 s or does no real work is handed to Claude automatically,
  with a handoff note of what it already did (`-F off` disables). `-m claude` = real Claude worker.
- Control: `fcc-worker status|top|result <id>|log <id>|stop <id|all>|takeover <id|all>|msg <id|all> "text"|retry <id> [-m claude]|clean|diag`.
- Max 4 workers at once, disjoint files per worker, never edit in a repo's primary checkout.
  A worker's "done" is a claim: read its diff and run the check yourself.
- Free review: `fcc-worker review -d <worktree> -b <base> [-f <focus>]` (ends with VERDICT: CLEAN|BLOCKED).
- Server down → `systemctl --user restart fcc-server`; logs `journalctl --user -u fcc-server`.
