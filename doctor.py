"""
Read-only setup check for slack-orca-bridge.

Prints one line per check, "PASS", "WARN" or "FAIL" plus what to do, and exits 1 when any check fails.
It never sends a Slack message, never opens an Orca session and never writes state: the Slack calls are
auth.test (token + scopes) and nothing else.

Usage:
  python3 -I doctor.py            # checks ~/.hermes/slack-orca (SLACK_ORCA_DIR moves it)
"""

import json
import os
import re
import shutil
import stat
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

HOME = Path.home()
BASE = Path(os.environ.get("SLACK_ORCA_DIR") or HOME / ".hermes" / "slack-orca").expanduser()
SCRIPTS = HOME / ".hermes" / "scripts"
MODES = ("self", "target", "multi")
SCOPES = {
    "im:read": "find DMs", "im:history": "read DMs", "chat:write": "send replies",
}
TAG_SCOPES = {"search:read": "tag source", "channels:history": "read channel threads"}
failed = False


def report(level: str, name: str, detail: str = "") -> None:
    """Print one check result and remember failures."""
    global failed
    failed = failed or level == "FAIL"
    print(f"{level:4} {name}" + (f": {detail}" if detail else ""))


def env_file() -> dict:
    """Return KEY=VALUE pairs of the private .env, inline comments dropped."""
    values = {}
    try:
        for line in (BASE / ".env").read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                value = re.split(r"\s+#", value.strip(), maxsplit=1)[0]
                values[key.strip().removeprefix("export ").strip()] = value.strip().strip("\"'")
    except OSError:
        pass
    return values


def setting(name: str, env: dict) -> str | None:
    """Process environment first, then the private .env."""
    return os.environ.get(name, env.get(name))


def off(value: str | None) -> bool:
    """True for the values the scripts treat as off."""
    return value is not None and value.strip().lower() in {"0", "false", "off", "no"}


def placeholder(user_id: str) -> bool:
    """True for the example IDs in config.example.json (U0 followed by one repeated letter)."""
    return bool(re.fullmatch(r"U0([A-Z])\1+", user_id))


def orca(cli: str, *args: str) -> dict | None:
    """Run an orca command with --json; None on any failure."""
    try:
        proc = subprocess.run([cli, *args, "--json"], capture_output=True, text=True, timeout=25)
        return json.loads(proc.stdout) if proc.returncode == 0 else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def main() -> int:
    """Run every check and return the exit code."""
    for f in ("slack_to_orca.py", "slack_reply.py"):
        p = SCRIPTS / f
        report("PASS" if p.exists() else "FAIL", f"script {p}", "" if p.exists() else "copy it from the repo")

    env_path = BASE / ".env"
    if env_path.exists():
        mode = stat.S_IMODE(env_path.stat().st_mode)
        report("PASS" if mode & 0o077 == 0 else "WARN", f".env {env_path}",
               "" if mode & 0o077 == 0 else f"permissions {oct(mode)}, run chmod 600")
    else:
        report("FAIL", f".env {env_path}", "copy .env.example there and chmod 600")
    env = env_file()

    try:
        cfg = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
        report("PASS", "config.json readable")
    except (OSError, ValueError) as exc:
        cfg = {}
        report("FAIL", "config.json", f"{type(exc).__name__}; copy config.example.json and fill it")
    if cfg:
        my_id = str(cfg.get("my_slack_id", ""))
        ok_id = bool(re.fullmatch(r"[UW][A-Z0-9]{6,}", my_id)) and not placeholder(my_id)
        report("PASS" if ok_id else "FAIL", "config my_slack_id", "" if ok_id else "needs your Slack member ID (U...)")
        allowed = cfg.get("allowed") or {}
        placeholders = [u for u in allowed if placeholder(u)]
        if not allowed:
            report("FAIL", "config allowed", "add at least one Slack member ID -> name")
        elif placeholders:
            report("FAIL", "config allowed", f"still the example IDs {placeholders}")
        else:
            report("PASS", "config allowed", f"{len(allowed)} sender(s)")

    mode = (setting("SLACK_ORCA_REPO_MODE", env) or "self").strip().lower()
    report("PASS" if mode in MODES else "FAIL", f"SLACK_ORCA_REPO_MODE={mode}",
           "" if mode in MODES else f"must be one of {', '.join(MODES)}")
    dm_on = not off(setting("SLACK_ORCA_DM", env))
    tag_on = setting("SLACK_ORCA_TAG", env) is not None and not off(setting("SLACK_ORCA_TAG", env))
    report("PASS" if dm_on or tag_on else "FAIL", f"sources DM={'on' if dm_on else 'off'} TAG={'on' if tag_on else 'off'}",
           "" if dm_on or tag_on else "both off, nothing will be polled")
    draft_on = not off(setting("SLACK_ORCA_DRAFT", env))
    report("PASS" if draft_on else "WARN", f"SLACK_ORCA_DRAFT={'on' if draft_on else 'off'}",
           "" if draft_on else "sessions may send replies by themselves under your name")

    wanted = []
    if mode == "self":
        wanted = [cfg.get("home_repo", "slack-orca-bridge")]
    elif mode == "target":
        if cfg.get("target_repo"):
            wanted = [cfg["target_repo"]]
        else:
            report("FAIL", "config target_repo", "mode target needs it")
    elif mode == "multi":
        try:
            reg = json.loads((BASE / "repo_registry.json").read_text(encoding="utf-8"))
            wanted = [r["name"] for r in reg["repos"]]
            report("PASS" if reg.get("default") in wanted else "FAIL", "repo_registry.json",
                   f"{len(wanted)} repo(s)" if reg.get("default") in wanted else "default is not one of the repos")
        except (OSError, ValueError, KeyError) as exc:
            report("FAIL", "repo_registry.json", f"{type(exc).__name__}; copy repo_registry.example.json and fill it")

    cli = str(Path(cfg.get("orca_cli", "~/.config/orca/linux-orca-cli-shim/orca")).expanduser())
    if not Path(cli).exists():
        report("FAIL", f"orca_cli {cli}", "not found; open a terminal inside Orca and run `command -v orca`")
    else:
        status = orca(cli, "status")
        result = (status or {}).get("result") or {}
        running = bool(result.get("appRunning") or (result.get("app") or {}).get("running"))
        report("PASS" if running else "FAIL", "Orca app running", "" if running else "open Orca desktop")
        if running and wanted:
            repos = (orca(cli, "repo", "list") or {}).get("result", [])
            repos = repos.get("repos", repos) if isinstance(repos, dict) else repos
            names = {r.get("displayName") for r in repos}
            for name in wanted:
                report("PASS" if name in names else "FAIL", f"Orca repo {name}",
                       "" if name in names else "add it: orca repo add --path <path>, or fix the name in config")

    if mode == "self":
        kb = Path(__file__).resolve().parent / "kb"
        own = [p for p in kb.glob("*.md") if p.name not in {"README.md", "example-faq.md"}] if kb.exists() else []
        report("PASS" if own else "WARN", f"kb {kb}", f"{len(own)} file(s)" if own else "only the samples; add your own .md files")

    token = setting("SLACK_USER_TOKEN", env) or ""
    if not token:
        report("FAIL", "SLACK_USER_TOKEN", "missing in .env")
    else:
        try:
            req = urllib.request.Request("https://slack.com/api/auth.test", method="POST",
                                         headers={"Authorization": f"Bearer {token.split()[0]}"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.load(resp)
                granted = {s.strip() for s in (resp.headers.get("x-oauth-scopes") or "").split(",") if s.strip()}
            if not data.get("ok"):
                report("FAIL", "Slack token", f"auth.test: {data.get('error')}")
            else:
                same = data.get("user_id") == cfg.get("my_slack_id")
                report("PASS" if same else "WARN", "Slack token valid",
                       "" if same else "token belongs to another user than my_slack_id")
                need = dict(SCOPES, **(TAG_SCOPES if tag_on else {}))
                missing = [f"{s} ({why})" for s, why in need.items() if granted and s not in granted]
                report("PASS" if not missing else "FAIL", "Slack scopes", ", ".join(missing) if missing else "")
        except (OSError, urllib.error.URLError) as exc:
            report("WARN", "Slack token", f"could not reach Slack: {type(exc).__name__}")

    report("PASS" if shutil.which("claude") else ("FAIL" if mode == "multi" else "WARN"), "claude CLI on PATH",
           "" if shutil.which("claude") else "needed by mode multi; Orca sessions need Claude Code too")
    hermes = shutil.which("hermes") or str(HOME / ".local" / "bin" / "hermes")
    try:
        jobs = subprocess.run([hermes, "cron", "list"], capture_output=True, text=True, timeout=30).stdout
        has = "slack_to_orca.py" in jobs
        report("PASS" if has else "WARN", "hermes cron job",
               "" if has else 'not created yet: hermes cron create "every 1m" --name slack-orca --script slack_to_orca.py --no-agent --deliver local')
    except (OSError, subprocess.SubprocessError):
        report("FAIL", "hermes", "not installed or not on PATH")

    print("RESULT", "FAIL" if failed else "OK")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
