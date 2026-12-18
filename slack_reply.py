"""
Send the approved reply to a Slack DM or thread, as you (user token, chat.postMessage).

Guarded by default: without `--send --confirm yes` it only prints the draft and where it would go.
It also refuses any channel that slack_to_orca.py has not handed to a session (state.json "targets"),
so a session cannot be talked into posting somewhere else.

Usage:
  python3 -I slack_reply.py --channel D0123 --text-file /tmp/reply.txt                       # draft only
  python3 -I slack_reply.py --channel D0123 --text-file /tmp/reply.txt --send --confirm yes  # send
  python3 -I slack_reply.py --channel C0456 --thread-ts 1765432100.123456 --text "..." --send --confirm yes

Reads SLACK_USER_TOKEN from the environment or ~/.hermes/slack-orca/.env (SLACK_ORCA_DIR moves it).
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = Path(os.environ.get("SLACK_ORCA_DIR") or Path.home() / ".hermes" / "slack-orca").expanduser()
TARGET_TTL = 3 * 24 * 3600


def token() -> str:
    """
    Return SLACK_USER_TOKEN from the environment or the private .env.

    Raises:
        SystemExit: the token is not set.
    """
    value = os.environ.get("SLACK_USER_TOKEN", "")
    if not value:
        try:
            for line in (BASE / ".env").read_text().splitlines():
                if line.strip().removeprefix("export ").startswith("SLACK_USER_TOKEN="):
                    value = line.split("=", 1)[1].strip().strip("\"'")
        except OSError:
            pass
    if not value:
        raise SystemExit("SLACK_USER_TOKEN missing")
    return value.split()[0]


def known_target(channel: str) -> bool:
    """True when slack_to_orca.py handed this channel to a session within the last 3 days."""
    import time

    try:
        targets = json.loads((BASE / "state.json").read_text()).get("targets", {})
    except (OSError, ValueError):
        return False
    return channel in targets and time.time() - float(targets[channel]) < TARGET_TTL


def post(channel: str, text: str, thread_ts: str | None) -> str:
    """
    Post the message.

    Args:
        channel: DM or channel id.
        text: Message text (Slack mrkdwn).
        thread_ts: Thread to reply in, None for a normal DM message.

    Returns:
        The ts of the posted message.

    Raises:
        SystemExit: HTTP or Slack error (the token is never printed).
    """
    params = {"channel": channel, "text": text, "thread_ts": thread_ts}
    body = urllib.parse.urlencode({k: v for k, v in params.items() if v}).encode()
    request = urllib.request.Request(
        "https://slack.com/api/chat.postMessage", data=body, method="POST",
        headers={"Authorization": f"Bearer {token()}", "Content-Type": "application/x-www-form-urlencoded"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as resp:
            data = json.load(resp)
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"Slack HTTP {exc.code}") from None
    if not data.get("ok"):
        raise SystemExit(f"Slack error: {data.get('error')}")
    return data.get("ts", "")


def main() -> None:
    """Parse arguments, print the draft, and send only behind both gates."""
    p = argparse.ArgumentParser(description="Draft (default) or send (--send --confirm yes) a Slack reply")
    p.add_argument("--channel", required=True, help="DM or channel id (given in the session's opening prompt)")
    p.add_argument("--thread-ts", help="Reply inside this thread (tags); omit for a DM")
    p.add_argument("--text", help="Reply text")
    p.add_argument("--text-file", help="File holding the reply text")
    p.add_argument("--send", action="store_true", help="Actually post (needs --confirm yes)")
    p.add_argument("--confirm", help="Must be exactly 'yes' together with --send")
    args = p.parse_args()

    text = Path(args.text_file).read_text(encoding="utf-8") if args.text_file else (args.text or "")
    text = text.strip()
    if not text:
        raise SystemExit("Reply text is empty")
    where = f"{args.channel}" + (f" thread {args.thread_ts}" if args.thread_ts else "")
    print(f"--- DRAFT -> {where}\n{text}\n---")

    if not (args.send and args.confirm == "yes"):
        print("DRAFT ONLY, nothing sent. Send needs --send --confirm yes after the human approved this text.",
              file=sys.stderr)
        return
    if not known_target(args.channel):
        raise SystemExit(f"Refused: {args.channel} was not handed to a session by slack_to_orca.py")
    print(f"SENT ts={post(args.channel, text, args.thread_ts)}", file=sys.stderr)


if __name__ == "__main__":
    main()
