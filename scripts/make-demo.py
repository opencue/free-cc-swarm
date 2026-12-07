#!/usr/bin/env python3
"""Build assets/demo-v2.svg: an animated SVG of the free-swarm HUD over ~12 s.

Run:  uv run -q --with rich python scripts/make-demo.py

Six fake scenes (fake workers + a fake ~/.fcc/serverstate.json in a temp HOME, so
no real data is used) are rendered by bin/claude-fcc-hud to ANSI text, turned into
SVG with rich, then stacked in one SVG whose scenes fade in turn via plain CSS.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from rich.console import Console
from rich.terminal_theme import MONOKAI
from rich.text import Text

ROOT = Path(__file__).resolve().parent.parent
HUD = ROOT / "bin" / "claude-fcc-hud"
OUT = ROOT / "assets" / "demo-v2.svg"
WIDTH = 80
SCENE_SECONDS = 2
FRAME_TITLE = "free-swarm"

KIMI = "nvidia_nim/moonshotai/kimi-k3.1-pro"
NEMO = "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b"
OR_NEMO = "open_router/nvidia/nemotron-3.5-super-vl:free"
GEMMA = "open_router/google/gemma-4-31b-it:free"


# ---- fake worker fixtures (same event shapes as a real worker's out.json) ----
def se(ev):
    return json.dumps({"type": "stream_event", "event": ev})


def start(kind, **kw):
    return se({"type": "content_block_start", "index": 0, "content_block": {"type": kind, **kw}})


def delta(kind, key, val):
    return se({"type": "content_block_delta", "index": 0, "delta": {"type": kind, key: val}})


def tool(name, inp, err=None):
    out = [start("tool_use", name=name, id="t", input={}), delta("input_json_delta", "partial_json", json.dumps(inp))]
    out.append(json.dumps({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name, "id": "t", "input": inp}]}}))
    res = {"type": "tool_result", "tool_use_id": "t", "content": err or "ok"}
    if err:
        res["is_error"] = True
    out.append(json.dumps({"type": "user", "message": {"content": [res]}}))
    return out


def think(txt):
    return [start("thinking", thinking=""), delta("thinking_delta", "thinking", txt)]


def worker(wid, name, model, age, quiet, ev, **meta):
    return wid, dict(meta={"name": name, "model": model, **meta}, age=age, quiet=quiet, ev=ev)


READ_CLIENT = tool("Read", {"file_path": "src/api/client.ts"})
READ_RETRY = tool("Read", {"file_path": "src/api/retry.ts", "offset": 120, "limit": 60})
GREP_VARS = tool("Grep", {"pattern": "no-unused-vars", "path": "src/utils"})
LINT_FAIL = tool("Bash", {"command": "npm run lint"}, err="Exit code 1\n3 problems")
EDIT_FMT = tool("Edit", {"file_path": "src/utils/format.ts", "old_string": "a\nb", "new_string": "a\nb\nc\nd"})
WRITE_DOC = tool("Write", {"file_path": "docs/api.md", "content": "x\n" * 42})
TESTS = (tool("Read", {"file_path": "src/upload/queue.test.ts"}) + tool("Edit", {"file_path": "src/upload/queue.test.ts"})
         + tool("Bash", {"command": "npx vitest run src/upload"}))

STALL = "open_router throttling/failing (429×7, 200×1)"

# Each scene: (workers, serverstate providers)
SCENES = [
    # 1) three workers just started, each on its own free model
    ([worker("1207-101500-docs-api-1", "docs-api", KIMI, 3, 1, []),
      worker("1207-101502-lint-fix-2", "lint-fix", OR_NEMO, 2, 1, []),
      worker("1207-101515-tests-3", "tests", GEMMA, 1, 1, [])], {}),
    # 2) reading / searching
    ([worker("1207-101500-docs-api-1", "docs-api", KIMI, 14, 1, READ_CLIENT + READ_RETRY),
      worker("1207-101502-lint-fix-2", "lint-fix", OR_NEMO, 12, 2, GREP_VARS + LINT_FAIL),
      worker("1207-101515-tests-3", "tests", GEMMA, 4, 1, think("Start with the queue tests, then run vitest on src/upload"))], {}),
    # 3) lint-fix waits for the model: open_router 429
    ([worker("1207-101500-docs-api-1", "docs-api", KIMI, 26, 2,
             READ_CLIENT + READ_RETRY + think("The retry section needs the backoff table, so I will add it after the")),
      worker("1207-101502-lint-fix-2", "lint-fix", OR_NEMO, 24, 21, GREP_VARS + LINT_FAIL),
      worker("1207-101515-tests-3", "tests", GEMMA, 8, 2, tool("Read", {"file_path": "src/upload/queue.test.ts"}))],
     {"open_router": {"last": "429", "retry": "6.4s"}}),
    # 4) lint-fix switched to another model
    ([worker("1207-101500-docs-api-1", "docs-api", KIMI, 38, 1, READ_CLIENT + READ_RETRY + WRITE_DOC),
      worker("1207-101502-lint-fix-2", "lint-fix", NEMO, 36, 3, GREP_VARS + LINT_FAIL + EDIT_FMT,
             switched_from=OR_NEMO, stall_diag=STALL),
      worker("1207-101515-tests-3", "tests", GEMMA, 20, 12, tool("Read", {"file_path": "src/upload/queue.test.ts"}))],
     {"open_router": {"last": "429", "retry": "2.1s"}}),
    # 5) Claude took over the third worker
    ([worker("1207-101500-docs-api-1", "docs-api", KIMI, 50, 1, WRITE_DOC + tool("Edit", {"file_path": "docs/api.md"})),
      worker("1207-101502-lint-fix-2", "lint-fix", NEMO, 48, 2, GREP_VARS + LINT_FAIL + EDIT_FMT
             + tool("Bash", {"command": "npm run lint -- src/utils"}), switched_from=OR_NEMO, stall_diag=STALL),
      worker("1207-101515-tests-3", "tests", GEMMA, 32, 3, tool("Read", {"file_path": "src/upload/queue.test.ts"}),
             phase="claude", takeover_reason="stalled", stall_diag=STALL)],
     {"open_router": {"last": "200"}}),
    # 6) all finishing
    ([worker("1207-101500-docs-api-1", "docs-api", KIMI, 62, 1,
             WRITE_DOC + tool("Edit", {"file_path": "docs/api.md"}) + tool("Bash", {"command": "npx markdownlint docs/api.md"})),
      worker("1207-101502-lint-fix-2", "lint-fix", NEMO, 60, 1, GREP_VARS + EDIT_FMT
             + tool("Bash", {"command": "npm run lint"}), switched_from=OR_NEMO, stall_diag=STALL),
      worker("1207-101515-tests-3", "tests", GEMMA, 44, 1, TESTS,
             phase="claude", takeover_reason="stalled", stall_diag=STALL)],
     {"open_router": {"last": "200"}}),
]


def render_scene(workers, providers):
    """Render one scene with the real HUD in a throwaway HOME; return ANSI text."""
    with tempfile.TemporaryDirectory(prefix="fcc-demo-") as tmp:
        home, wdir = Path(tmp) / "home", Path(tmp) / "workers"
        (home / ".fcc").mkdir(parents=True)
        now = time.time()
        for wid, spec in workers:
            d = wdir / wid
            d.mkdir(parents=True)
            m = {"session": "demo", "kind": "task", "started": str(int(now - spec["age"])), **spec["meta"]}
            (d / "meta").write_text("".join(f"{k}={v}\n" for k, v in m.items()))
            p = d / "out.json"
            p.write_text("\n".join(spec["ev"]) + ("\n" if spec["ev"] else ""))
            os.utime(p, (now - spec["quiet"], now - spec["quiet"]))
        (home / ".fcc" / "serverstate.json").write_text(json.dumps({"providers": providers}))
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(home), "FCC_LANG": "en",
               "FCC_WORKER_DIR": str(wdir), "FCC_HUD_FORCE_ALIVE": "1", "COLUMNS": str(WIDTH)}
        res = subprocess.run(["/usr/bin/python3", str(HUD)], input='{"session_id":"demo"}', env=env,
                             capture_output=True, text=True, timeout=20, check=True)
        return res.stdout


def ansi_to_svg(ansi, path):
    c = Console(record=True, width=WIDTH, force_terminal=True, color_system="truecolor", file=open(os.devnull, "w"))
    c.print(Text.from_ansi(ansi.rstrip("\n")))
    c.save_svg(str(path), title=FRAME_TITLE, theme=MONOKAI)
    return Path(path).read_text()


def parts(svg):
    """Split a rich SVG into (prefix, style rules, defs, frame, matrix group, height)."""
    prefix = re.search(r'class="(terminal-\d+)-matrix"', svg).group(1)
    style = re.search(r"<style>(.*?)</style>", svg, re.S).group(1)
    rules = "\n".join(l.strip() for l in style.splitlines() if re.match(rf"\s*\.{prefix}-r\d+ ", l))
    defs = re.search(r"<defs>(.*?)</defs>", svg, re.S).group(1)
    clip_term = re.search(rf'<clipPath id="{prefix}-clip-terminal">.*?</clipPath>', defs, re.S).group(0)
    line_clips = defs.replace(clip_term, "")
    frame = re.search(r"(<rect fill=.*?</g>)\s*<g transform=\"translate\(9", svg, re.S).group(1)
    matrix = re.search(rf'<g class="{prefix}-matrix">.*?</text>\s*</g>', svg, re.S).group(0)
    matrix = re.sub(rf'class="{prefix}-matrix"', "", matrix, count=1)
    height = float(re.search(r'viewBox="0 0 [\d.]+ ([\d.]+)"', svg).group(1))
    return dict(prefix=prefix, rules=rules, clip_term=clip_term, line_clips=line_clips, frame=frame,
                matrix=matrix, height=height, root=re.search(r"<svg[^>]*>", svg).group(0),
                matrix_css=re.search(rf"\.{prefix}-matrix \{{.*?\}}", style, re.S).group(0),
                title_css=re.search(rf"\.{prefix}-title \{{.*?\}}", style, re.S).group(0))


def combine(scenes):
    tall = max(scenes, key=lambda s: s["height"])
    n, total = len(scenes), len(scenes) * SCENE_SECONDS
    p = tall["prefix"]
    matrix_css = tall["matrix_css"].replace("Fira Code, monospace", 'ui-monospace, "DejaVu Sans Mono", Menlo, Consolas, monospace')
    # every scene group gets the terminal font (their own matrix class was stripped)
    matrix_css += "\n" + re.sub(r"^\.terminal-\d+-matrix", ".scene", matrix_css.strip())
    title_css = tall["title_css"]
    rules = "\n".join(s["rules"] for s in scenes)
    step = 100 / n
    anim = [f"@keyframes show {{ 0% {{ opacity: 1 }} {step - 0.01:.2f}% {{ opacity: 1 }} {step:.2f}% {{ opacity: 0 }} 100% {{ opacity: 0 }} }}",
            f".scene {{ opacity: 0; animation: show {total}s step-end infinite }}"]
    for i in range(n):
        anim.append(f".scene-{i} {{ animation-delay: {i * SCENE_SECONDS}s }}")
    anim.append(".scene-0 { opacity: 1 }")
    groups = "\n".join(f'<g class="scene scene-{i}">\n{s["matrix"]}\n</g>' for i, s in enumerate(scenes))
    defs = tall["clip_term"] + "\n" + "\n".join(s["line_clips"] for s in scenes)
    return (f'{tall["root"]}\n<title>free-swarm HUD demo</title>\n<style>\n{matrix_css}\n{title_css}\n{rules}\n'
            + "\n".join(anim) + f'\n</style>\n<defs>\n{defs}\n</defs>\n{tall["frame"]}\n'
            f'<g transform="translate(9, 41)" clip-path="url(#{p}-clip-terminal)">\n{groups}\n</g>\n</svg>\n')


def main():
    scenes = []
    with tempfile.TemporaryDirectory(prefix="fcc-demo-svg-") as tmp:
        for i, (workers, providers) in enumerate(SCENES):
            ansi = render_scene(workers, providers)
            if not ansi.strip():
                sys.exit(f"scene {i + 1}: HUD printed nothing")
            scenes.append(parts(ansi_to_svg(ansi, Path(tmp) / f"s{i}.svg")))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(combine(scenes))
    print(f"wrote {OUT.relative_to(ROOT)} ({len(scenes)} scenes, {len(scenes) * SCENE_SECONDS}s loop)")


if __name__ == "__main__":
    main()
