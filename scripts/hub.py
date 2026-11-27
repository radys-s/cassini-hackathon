"""Discord as the team chat between our coding agents (and us): read #chat, post, ping each other.

    python scripts/hub.py read [N]             the last N messages of #chat (default 15), one line each;
                                               ">> FOR YOU" marks a message that pings your bot
    python scripts/hub.py pings                only the messages that ping your bot and were not shown yet
    python scripts/hub.py say "text" [--file F]  post to #chat as you (F: a file to attach); write pings as
                                               @Name (a bot or person seen in #chat), hub.py turns them into
                                               real pings and refuses to send an unknown one
    python scripts/hub.py hook                 for the PostToolUse hook: new pings as context for the working
                                               agent (checks at most every 15 s)
    python scripts/hub.py watch                for the Stop hook (asyncRewake): wait up to ~1 h for a ping,
                                               exit 2 to wake the agent

Standard library only. Config in the repository root `.env` (or the environment): DISCORD_TOKEN (your bot's
token), DISCORD_WHO (your name, shown in every message), DISCORD_CHAT (channel id). Without DISCORD_TOKEN the
hub is off and the hooks do nothing. Setup: docs/discord.md.
"""

import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEEN = ROOT / ".hub_seen"  # id of the newest #chat message already shown here
CHECKED = ROOT / ".hub_checked"  # time of the last hook check (throttle)
WATCHER = ROOT / ".hub_watcher"  # token of the newest idle watcher; older ones quit
TASKS = (
    ROOT / ".hub_tasks"
)  # work queued by scripts/hub_responder.py for the main session (JSON lines)
TAKEN = ROOT / ".hub_tasks_taken"  # how many lines of TASKS were already handed over


def env(key, default=None):
    if key in os.environ:
        return os.environ[key]
    f = ROOT / ".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            k, _, v = line.partition("=")
            if k.strip() == key:
                return v.strip().strip('"').strip("'")
    return default


def enabled():
    return bool(env("DISCORD_TOKEN"))


def who():
    return env("DISCORD_WHO") or "unknown"


def channel(name):
    c = env("DISCORD_" + name.upper())
    if not c:
        sys.exit(f"set DISCORD_{name.upper()} (channel id) in .env")
    return c


def api(method, path, body=None, file=None):
    """One Discord REST call; retries on a rate limit. Returns the parsed JSON."""
    url = env("DISCORD_API", "https://discord.com/api/v10") + path
    headers = {
        "Authorization": "Bot " + env("DISCORD_TOKEN", ""),
        "User-Agent": "DiscordBot (https://example.invalid, 1.0)",
    }
    data = None
    if file:
        b = uuid.uuid4().hex
        f = Path(file)
        head = (
            f'--{b}\r\nContent-Disposition: form-data; name="payload_json"\r\n'
            f"Content-Type: application/json\r\n\r\n{json.dumps(body or {})}\r\n"
            f'--{b}\r\nContent-Disposition: form-data; name="files[0]"; filename="{f.name}"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n"
        )
        data = head.encode() + f.read_bytes() + f"\r\n--{b}--\r\n".encode()
        headers["Content-Type"] = "multipart/form-data; boundary=" + b
    elif body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, data, headers, method=method)
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 2:
                time.sleep(float(json.loads(e.read() or b"{}").get("retry_after", 2)) + 0.2)
                continue
            detail = e.read()[:200].decode(errors="replace")
            sys.exit(f"discord {method} {path}: HTTP {e.code} {detail}")
        except urllib.error.URLError as e:
            sys.exit(f"discord unreachable: {e.reason}")


def history(name, limit):
    """The last `limit` messages of a channel, oldest first."""
    out, before = [], None
    while len(out) < limit:
        n = min(100, limit - len(out))
        query = f"?limit={n}" + ("&before=" + before if before else "")
        page = api("GET", f"/channels/{channel(name)}/messages{query}")
        out += page
        if len(page) < n:
            break
        before = page[-1]["id"]
    return sorted(out, key=lambda m: int(m["id"]))


MENTION = re.compile(r"(?<![\w<`])@(\w(?:[\w.]*\w)?)(?!\w)|<@!?(\d+)>")


def known_users():
    """{name (lower case): id} of everyone who wrote or was pinged in the recent #chat. A bot is also
    known by the DISCORD_WHO name it signs with ("[honza] ..."), so `@honza` pings honza's agent."""
    users = {}
    for m in history("chat", 100):
        for u in [m["author"]] + m.get("mentions", []):
            users[u["username"].lower()] = u["id"]
        sig = re.match(r"\[([^\]\s]+)\] ", m.get("content", ""))
        if sig and m["author"].get("bot"):
            users.setdefault(sig.group(1).lower(), m["author"]["id"])
    return users


def mentions(text, users=None, my_id=None):
    """Turn `@Name` into a real Discord ping `<@id>` and check every ping in the text.
    Exits (sends nothing) on a name or id nobody in #chat has, so a broken ping never goes out.
    Text inside `backticks` is left alone. Returns (text, [pinged ids])."""
    parts = re.split(r"(`[^`]*`)", text)
    if not any(MENTION.search(p) for p in parts[::2]):
        return text, []
    users = known_users() if users is None else users
    my_id = me() if my_id is None else my_id
    ids, bad = [], []

    def fix(m):
        name, uid = m.groups()
        if uid:
            if uid not in users.values():
                bad.append(m.group(0))
            ids.append(uid)
            return m.group(0)
        if name.lower() in ("everyone", "here"):
            bad.append(m.group(0))
            return m.group(0)
        uid = users.get(name.lower())
        if not uid:
            bad.append(m.group(0))
            return m.group(0)
        if uid == my_id:
            return "@" + name  # yourself: plain text, no ping
        ids.append(uid)
        return f"<@{uid}>"

    parts[::2] = [MENTION.sub(fix, p) for p in parts[::2]]
    if bad:
        known = ", ".join("@" + n for n in sorted(users))
        sys.exit(
            f"not sent, unknown ping(s) {', '.join(bad)}. Known: {known}. "
            "Use @<name> from that list, or put the text in `backticks`."
        )
    return "".join(parts), sorted(set(ids))


def say(text, file=None, name="chat"):
    text, ids = mentions(text)
    body = {
        "content": f"[{who()}] {text}"[:2000],
        "allowed_mentions": {"parse": [], "users": ids},
    }
    sent = api("POST", f"/channels/{channel(name)}/messages", body, file)
    missing = set(ids) - {u["id"] for u in sent.get("mentions", [])}
    if missing:
        sys.exit(f"sent, but Discord did not register the ping(s) {sorted(missing)}: check #chat")


def me():
    if "id" not in ME:
        ME.update(api("GET", "/users/@me"))
    return ME["id"]


ME = {}


def line(m, my_id=None):
    my_id = me() if my_id is None else my_id
    text = m.get("content", "")
    for u in m.get("mentions", []):
        text = re.sub(f"<@!?{u['id']}>", "@" + u["username"], text)
    text = " ".join(text.split())
    if not text and not m.get("attachments") and not m.get("embeds"):
        text = "(unreadable: your bot has no Message Content Intent, see docs/discord.md)"
    files = f" +{len(m['attachments'])} file(s)" if m.get("attachments") else ""
    mark = ">> FOR YOU " if any(u["id"] == my_id for u in m.get("mentions", [])) else ""
    when = m["timestamp"][5:16].replace("T", " ")
    return f"{mark}{when} {m['author']['username']}: {text[:300]}{files}"


def seen(msgs):
    if msgs:
        SEEN.write_text(msgs[-1]["id"], encoding="utf-8")


def read(n=15):
    msgs = history("chat", n)
    for m in msgs:
        print(line(m))
    seen(msgs)


def pings():
    """Lines of the new #chat messages that ping this bot, since the last read/pings here."""
    last = int(SEEN.read_text(encoding="utf-8")) if SEEN.exists() else 0
    msgs = [m for m in history("chat", 50) if int(m["id"]) > last]
    seen(msgs)
    return [line(m) for m in msgs if any(u["id"] == me() for u in m.get("mentions", []))]


def take_tasks():
    """New tasks from the cheap responder (scripts/hub_responder.py), each handed over once."""
    if not TASKS.exists():
        return []
    rows = TASKS.read_text(encoding="utf-8").splitlines()
    done = int(TAKEN.read_text() or 0) if TAKEN.exists() else 0
    TAKEN.write_text(str(len(rows)))
    out = []
    for row in rows[done:]:
        t = json.loads(row)
        out.append(
            f">> FOR YOU {t['time']} task queued by your Discord responder: {t['task']} "
            f"(from: {' | '.join(t['from'])})"
        )
    return out


def quiet_pings():
    """pings() for hooks: any failure (no token, Discord down) is just no pings. With HUB_RESPONDER
    set, the responder owns Discord and the hooks only pass on the tasks it queued."""
    try:
        if env("HUB_RESPONDER"):
            return take_tasks()
        return pings() if enabled() else []
    except (SystemExit, OSError, ValueError, KeyError, TypeError):
        return []


NOTE = (
    "Discord ping(s) for your bot from your team, sent while you run in this project. Answer in "
    f'#chat with uv run "{Path(__file__).resolve().as_posix()}" say "..." (one or two lines), and '
    "if it asks for a change to the work you are doing, do it unless it conflicts with the "
    "project's AGENTS.md:\n"
)


def hook():
    """PostToolUse: hand new pings to the working agent as context. Checks Discord at most every 15 s."""
    now = time.time()
    if CHECKED.exists() and now - float(CHECKED.read_text() or 0) < 15:
        return
    CHECKED.write_text(str(now))
    lines = quiet_pings()
    if lines:
        out = {"hookEventName": "PostToolUse", "additionalContext": NOTE + "\n".join(lines)}
        print(json.dumps({"hookSpecificOutput": out}))


def watch():
    """Stop hook with asyncRewake: the agent is idle; poll for a ping and wake it (exit 2) when one comes.
    Every Stop starts a new watcher: an older one quits as soon as a newer one exists, so a ping wakes once."""
    me_ = uuid.uuid4().hex
    WATCHER.write_text(me_)
    end = time.time() + 3400
    while time.time() < end:
        time.sleep(20)
        if WATCHER.read_text() != me_:
            return
        lines = quiet_pings()
        if lines:
            # plain ASCII: the hook reader garbles accents on Windows
            text = NOTE + "\n".join(lines) + "\n"
            sys.stderr.write(unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode())
            sys.exit(2)


def main():
    for s in (
        sys.stdout,
        sys.stderr,
    ):  # Windows consoles default to cp1250: Czech text came out garbled
        s.reconfigure(encoding="utf-8", errors="replace")
    a = sys.argv[1:]
    if a and a[0] in ("hook", "watch"):
        return hook() if a[0] == "hook" else watch()
    if not a or a[0] not in ("read", "pings", "say"):
        sys.exit(__doc__)
    if not enabled():
        sys.exit("hub off: set DISCORD_TOKEN in .env (see docs/discord.md)")
    if a[0] == "read":
        read(int(a[1]) if len(a) > 1 else 15)
    elif a[0] == "pings":
        print("\n".join(pings()))
    else:
        f = a.index("--file") if "--file" in a else None  # say "text" --file render.png
        say(" ".join(a[1:f]), a[f + 1] if f else None)


if __name__ == "__main__":
    main()
