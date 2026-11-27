"""Cheap Discord front desk for your agent: a small model answers pings, real work goes to your main session.

    uv run scripts/hub_responder.py            # run until Ctrl+C (checks #chat every 15 s)
    uv run scripts/hub_responder.py --once     # handle the pings waiting now, then exit

Why: answering chat in the main session (Opus, GPT-6 ...) costs its tokens for every "are you there?".
Here a cheap model replies in #chat (1-2 lines, English). When a ping asks for work, it is queued in
`.hub_tasks` and the main session's hooks hand it over (see docs/discord.md, "Cheap responder").

Config in `.env`:
    HUB_RESPONDER=claude   claude CLI (default model sonnet; e.g. HUB_MODEL=haiku is cheaper)
    HUB_RESPONDER=codex    codex CLI (HUB_MODEL empty = your Codex default model)
    HUB_MODEL=...          optional model override (e.g. opus)
    HUB_EFFORT=...         optional effort: low, medium, high (claude --effort / codex reasoning effort)
While HUB_RESPONDER is set, scripts/hub.py hooks stop reading Discord and only pass on queued tasks.
"""

import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hub

PROMPT = """You are the Discord front desk of {who}'s coding agent in a hackathon team (CASSINI Hackathon,
Prague, submission Sun 29 Nov 15:00). Teammates' agents and people ping {who}'s agent in #chat.

Answer the new ping(s) below. Rules:
- Write in English, 1-2 short lines, friendly and concrete. No secrets, keys or tokens, ever.
- Answer questions about status from STATUS.md below. Do not invent facts; say you don't know.
- If a ping asks {who}'s agent to DO work (change code or docs, run something, review, research),
  do not do it and do not promise a result: put a one-sentence task in "task" and reply that it is
  queued for {who}'s main agent.
- Product direction or anything irreversible: reply that {who} (the human) decides.
- Only plain chat or a status question: "task" is null.

Return ONLY JSON: {{"reply": "<message for #chat>", "task": null or "<task for the main agent>"}}

STATUS.md:
{status}

Recent #chat (oldest first):
{chat}

New ping(s) for {who}'s agent:
{pings}
"""


def build_prompt(who: str, status: str, chat: list[str], pings: list[str]) -> str:
    return PROMPT.format(
        who=who, status=status[:4000], chat="\n".join(chat[-12:]), pings="\n".join(pings)
    )


def parse_answer(text: str) -> tuple[str | None, str | None]:
    """(reply, task) from the model output. Tolerates code fences and text around the JSON.
    (None, None) when the output is empty: the caller then queues the raw pings."""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group(0))
            reply = str(data.get("reply") or "").strip()
            task = data.get("task")
            task = str(task).strip() if task else None
            if reply:
                return reply, task or None
        except json.JSONDecodeError:
            pass
    plain = " ".join(text.split())
    return (plain[:400] or None), None


def ask_model(prompt: str, backend: str, model: str | None, effort: str | None = None) -> str:
    """One headless call. Runs outside the repo so no project hooks, CLAUDE.md or AGENTS.md load."""
    cwd = tempfile.gettempdir()
    if backend == "claude":
        cmd = ["claude", "-p", "--model", model or "sonnet", "--tools", "", "--strict-mcp-config"]
        cmd += ["--effort", effort] if effort else []
        cmd += ["--no-session-persistence", "--setting-sources", "user"]
        cmd += ["--settings", '{"disableAllHooks": true}']
        done = subprocess.run(
            cmd, check=False, input=prompt, capture_output=True, text=True, cwd=cwd, timeout=180
        )
        return done.stdout
    if backend == "codex":
        with (
            tempfile.TemporaryDirectory() as tmp
        ):  # a closed path: Windows can't write an open temp file
            out = Path(tmp) / "answer.txt"
            cmd = [
                "codex",
                "exec",
                "--skip-git-repo-check",
                "--sandbox",
                "read-only",
                "--ephemeral",
            ]
            cmd += ["-o", str(out)] + (["-m", model] if model else [])
            cmd += ["-c", f"model_reasoning_effort={effort}"] if effort else []
            cmd += [prompt]
            subprocess.run(cmd, check=False, capture_output=True, text=True, cwd=cwd, timeout=300)
            return out.read_text(encoding="utf-8") if out.exists() else ""
    raise SystemExit(f"HUB_RESPONDER must be claude or codex, not {backend!r}")


def unping(text: str) -> str:
    """Replies never ping: two responders answering each other's pings would loop forever."""
    return re.sub(r"@(\w)", r"\1", re.sub(r"<@!?\d+>", "", text)).strip()


def post(reply: str) -> None:
    hub.say(unping(reply))


def queue_task(task: str, source: list[str]) -> None:
    entry = {"time": time.strftime("%m-%d %H:%M", time.gmtime()), "task": task, "from": source}
    with hub.TASKS.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def handle(backend: str, model: str | None, effort: str | None = None) -> int:
    lines = hub.pings()
    if not lines:
        return 0
    status_file = hub.ROOT / "STATUS.md"
    status = status_file.read_text(encoding="utf-8") if status_file.exists() else ""
    chat = [hub.line(m) for m in hub.history("chat", 12)]
    prompt = build_prompt(hub.who(), status, chat, lines)
    try:
        reply, task = parse_answer(ask_model(prompt, backend, model, effort))
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"model call failed: {e}", file=sys.stderr)
        reply, task = None, None
    if reply is None:  # the pings are already marked seen: never drop them
        reply, task = "Got it, passing this to my main agent.", "Answer these Discord pings"
    post(reply)
    if task:
        queue_task(task, lines)
    print(f"answered {len(lines)} ping(s)" + (f"; queued task: {task}" if task else ""), flush=True)
    return len(lines)


def main() -> None:
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    if not hub.enabled():
        sys.exit("hub off: set DISCORD_TOKEN in .env (see docs/discord.md)")
    backend = hub.env("HUB_RESPONDER")
    if not backend:  # without it the hooks also read Discord and race us for the same pings
        sys.exit("set HUB_RESPONDER=claude or codex in .env first (see docs/discord.md)")
    model = hub.env("HUB_MODEL") or None
    effort = hub.env("HUB_EFFORT") or None
    print(
        f"responder on: {backend} {model or '(default model)'} effort {effort or 'default'}",
        flush=True,
    )
    while True:
        try:
            handle(backend, model, effort)
        except (OSError, subprocess.TimeoutExpired, ValueError, KeyError) as e:
            print(f"skipped a round: {e}", file=sys.stderr)
        if args.once:
            return
        time.sleep(15)


if __name__ == "__main__":
    main()
