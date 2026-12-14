#!/usr/bin/env python3
"""quant-stack: install 20 open-source trading-agent, research, quant and backtest repos in one go.

Usage (the install.ps1 / install.sh wrappers call this for you):
  quant-stack                         interactive menu
  quant-stack install all             everything that runs on this OS
  quant-stack install agents brain    whole categories
  quant-stack install 3 4 lumibot     single repos, by number or id
  quant-stack list                    what is installed
  quant-stack doctor                  check git, uv, node, docker, conda
  quant-stack update [targets]        pull sources and upgrade packages
  quant-stack run <env> -- <cmd>      run a command inside one of the Python envs (lab, openbb, ...)
  quant-stack claude                  use your Claude Code login as the agents' brain (installs Claude Code if needed)
  quant-stack mcp                     connect Alpaca, Kraken and OpenBB to Claude as MCP servers
  quant-stack remove <targets>        uninstall

Options: --dry-run (print the commands only), --no-source (skip cloning source code), --yes (no prompts)
Set QUANT_STACK_HOME to install somewhere other than ~/quant-stack.
Only the Python standard library is used, so the script runs on any Python 3.10+.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
CATALOG = json.loads((HERE / "catalog.json").read_text(encoding="utf-8"))
CATS = {c["id"]: c for c in CATALOG["categories"]}
ITEMS = CATALOG["items"]
OS = {"Windows": "windows", "Darwin": "darwin"}.get(platform.system(), "linux")
WIN = OS == "windows"
HOME = Path(os.environ.get("QUANT_STACK_HOME") or Path.home() / "quant-stack").expanduser()
SRC, ENVS, STATE = HOME / "src", HOME / "envs", HOME / "state.json"
SKILLS_DIR = Path.home() / ".claude" / "skills"
DRY = False

# ---------- output ----------
for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(errors="replace")  # never crash on a character the console can't show
    except Exception: pass
_tty = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
if WIN and _tty:
    os.system("")  # turns on ANSI colours in Windows terminals
def c(code, s): return f"\033[{code}m{s}\033[0m" if _tty else s
def bold(s): return c("1", s)
def dim(s): return c("2", s)
def green(s): return c("32", s)
def red(s): return c("31", s)
def yellow(s): return c("33", s)
def cyan(s): return c("36", s)
def say(s=""): print(s, flush=True)

# ---------- helpers ----------
def which(name):
    p = shutil.which(name)
    if p: return p
    for extra in (Path.home() / ".local" / "bin", Path.home() / ".cargo" / "bin"):
        for n in ([name + ".exe", name + ".cmd", name] if WIN else [name]):
            if (extra / n).exists(): return str(extra / n)
    return None

def run(cmd, cwd=None, env=None, check=True):
    shown = " ".join(f'"{a}"' if " " in str(a) else str(a) for a in cmd)
    say(dim(f"    $ {shown}"))
    if DRY: return 0
    e = dict(os.environ, **(env or {}))
    r = subprocess.run([str(a) for a in cmd], cwd=cwd, env=e)
    if check and r.returncode != 0:
        raise Failed(f"command failed ({r.returncode}): {shown}")
    return r.returncode

def capture(cmd):
    try:
        return subprocess.run([str(a) for a in cmd], capture_output=True, text=True, timeout=60).stdout.strip()
    except Exception:
        return ""

class Failed(Exception): pass

def load_state():
    try: return json.loads(STATE.read_text(encoding="utf-8"))
    except Exception: return {}

def save_state(st):
    if DRY: return
    HOME.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(st, indent=2), encoding="utf-8")

def uv():
    p = which("uv")
    if not p:
        raise Failed("uv is not installed. Run install.ps1 (Windows) or install.sh (macOS/Linux), which installs it.")
    return p

def env_dir(env): return ENVS / env
def env_python(env):
    d = env_dir(env)
    return d / "Scripts" / "python.exe" if WIN else d / "bin" / "python"
def env_bin(env, name):
    d = env_dir(env)
    return d / "Scripts" / (name + ".exe") if WIN else d / "bin" / name

def src_dir(it): return SRC / it["cat"] / it["repo"].split("/")[1]

def tool_bin_dir():
    out = capture([uv(), "tool", "dir", "--bin"]) if which("uv") else ""
    return Path(out) if out else Path.home() / ".local" / "bin"

def supported(it):
    oses = it["install"].get("os")
    return not oses or OS in oses

# ---------- status ----------
def dist_installed(env, pkg):
    norm = re.sub(r"[-_.]+", "_", re.split(r"[<>=!~\[;\s]", pkg)[0]).lower()
    d = env_dir(env)
    sp = list((d / "Lib" / "site-packages").glob("*")) if WIN else list(d.glob("lib/python*/site-packages/*"))
    return any(p.name.lower().startswith(norm + "-") and p.name.endswith(".dist-info") for p in sp)

def status(it, binpath=None):
    """Return True when the item is installed and usable on this machine."""
    ins, st = it["install"], load_state().get(it["id"], {})
    t = ins["type"]
    if t == "venv":
        if "pkgs" in ins: return all(dist_installed(ins["env"], p) for p in ins["pkgs"])
        return env_python(ins["env"]).exists() and st.get("ok", False)
    if t == "tool":
        b = (binpath or tool_bin_dir()) / (ins["bin"] + (".exe" if WIN else ""))
        return b.exists()
    if t == "skills":
        names = st.get("skills") or []
        return bool(names) and all((SKILLS_DIR / n / "SKILL.md").exists() for n in names)
    return bool(which(ins["bin"])) or (it["id"] == "hummingbot" and st.get("ok", False))

# ---------- installers ----------
def clone(it, update=False):
    dest = src_dir(it)
    url = f"https://github.com/{it['repo']}.git"
    if (dest / ".git").exists():
        if update: run(["git", "-C", dest, "pull", "--ff-only", "--depth", "1"], check=False)
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    run(["git", "-c", "core.longpaths=true", "clone", "--depth", "1", url, dest])
    return dest

def ensure_env(env, python):
    if not env_python(env).exists():
        run([uv(), "venv", env_dir(env), "--python", python, "--seed"])

def install_item(it, source=True, update=False):
    ins, t = it["install"], it["install"]["type"]
    needs_src = t in ("skills", "make") or "req" in ins
    want_src = needs_src or (source and it.get("source", True))
    if want_src:
        if not which("git"): raise Failed("git is not installed (https://git-scm.com/downloads)")
        clone(it, update)
    extra = {}
    if t == "venv":
        ensure_env(ins["env"], ins["python"])
        args = [uv(), "pip", "install", "--python", env_python(ins["env"])]
        if update: args.append("--upgrade")
        if "pkgs" in ins: args += ins["pkgs"]
        else: args += ["-r", src_dir(it) / ins["req"]]
        run(args)
    elif t == "tool":
        if update and status(it): run([uv(), "tool", "upgrade", ins["pkg"]])
        else: run([uv(), "tool", "install", "--python", ins["python"], ins["pkg"]])
    elif t == "npm":
        npm = which("npm")
        node = which("node")
        if not (npm and node): raise Failed("Node.js 18+ is needed for this one: https://nodejs.org (then run this again)")
        major = int((capture([node, "--version"]).lstrip("v").split(".") or ["0"])[0] or 0)
        if major and major < 18: raise Failed(f"Node.js {major} is too old, version 18+ is needed: https://nodejs.org")
        run([npm, "install", "-g", ins["pkg"] + ("@latest" if update else "")])
    elif t == "script":
        say(dim(f"    downloading {ins['url']}"))
        if not DRY:
            with urllib.request.urlopen(ins["url"], timeout=60) as r, tempfile.NamedTemporaryFile("wb", suffix=".sh", delete=False) as f:
                f.write(r.read())
            run(["sh", f.name])
            os.unlink(f.name)
    elif t == "skills":
        names = []
        root = src_dir(it)
        for skill in sorted(root.rglob("SKILL.md")):
            d = skill.parent
            if ".git" in d.parts: continue
            target = SKILLS_DIR / d.name
            say(dim(f"    copy {d.relative_to(root)} -> {target}"))
            if not DRY:
                if target.exists(): shutil.rmtree(target)
                shutil.copytree(d, target)
            names.append(d.name)
        if not names and not DRY: raise Failed("no SKILL.md folders found in the repo")
        extra["skills"] = names
    elif t == "make":
        missing = [n for n in it.get("needs", []) if not which(n)]
        if missing:
            raise Failed(f"needs {', '.join(missing)} first. Install Miniconda (https://docs.conda.io/en/latest/miniconda.html) and make, then run this again")
        run(["make", ins["target"]], cwd=src_dir(it))
    return extra

def post_check(it, extra=None):
    ins = it["install"]
    if DRY: return True
    if ins["type"] == "skills":
        return all((SKILLS_DIR / n / "SKILL.md").exists() for n in (extra or {}).get("skills", []))
    if ins["type"] == "venv" and it.get("check"):
        return subprocess.run([env_python(ins["env"]), "-c", it["check"]], capture_output=True).returncode == 0
    if ins["type"] == "make": return True
    return status(it)

# ---------- target selection ----------
def resolve(targets):
    if not targets or "all" in targets: return list(ITEMS)
    out = []
    for t in targets:
        t = t.lower().strip().rstrip(",")
        if not t: continue
        if t in CATS:
            out += [i for i in ITEMS if i["cat"] == t]; continue
        envs = [i for i in ITEMS if i["install"].get("env") == t]
        if envs and not any(i["id"] == t for i in ITEMS):
            out += envs; continue
        if "-" in t and t.replace("-", "").isdigit():
            a, b = map(int, t.split("-")); out += [i for i in ITEMS if a <= i["n"] <= b]; continue
        hit = [i for i in ITEMS if str(i["n"]) == t or i["id"] == t or i["repo"].lower().split("/")[1] == t or i["repo"].lower() == t]
        if not hit: raise Failed(f"unknown target '{t}'. Use a number 1-20, an id from 'list', a category ({', '.join(CATS)}) or 'all'")
        out += hit
    seen, res = set(), []
    for i in out:
        if i["id"] not in seen: seen.add(i["id"]); res.append(i)
    return sorted(res, key=lambda i: i["n"])

# ---------- commands ----------
def cmd_install(targets, source=True, update=False, yes=False):
    items = resolve(targets)
    skip = [i for i in items if not supported(i)]
    items = [i for i in items if supported(i)]
    heavy = [i for i in items if i.get("heavy")]
    verb = "Updating" if update else "Installing"
    say(bold(f"\n{verb} {len(items)} repo{'s' * (len(items) != 1)} into {HOME}"))
    for i in skip:
        say(yellow(f"  skip {i['n']:>2} {i['repo']}: ") + i.get("why_os", "not supported on this OS"))
    if heavy and not yes and not DRY and sys.stdin.isatty():
        for i in heavy: say(yellow(f"  note {i['n']:>2} {i['repo']} is large ({i['heavy']})"))
        if input("  Continue? [Y/n] ").strip().lower() in ("n", "no"): return 1
    state, results = load_state(), []
    for i in items:
        say(f"\n{cyan(f'[{i['n']:>2}/20]')} {bold(i['repo'])}  {dim(CATS[i['cat']]['name'])}")
        missing = [n for n in i.get("needs", []) if not which(n) and i["install"]["type"] != "make"]
        t0 = time.time()
        try:
            extra = install_item(i, source=source, update=update)
            ok = post_check(i, extra)
            if not ok: raise Failed("installed, but the check afterwards failed")
            state[i["id"]] = {"ok": True, "at": time.strftime("%Y-%m-%d %H:%M"), **extra}
            note = f" {yellow('(also needs ' + ', '.join(missing) + ' to run)')}" if missing else ""
            say(green(f"    ok") + dim(f" in {time.time() - t0:.0f}s") + note)
            results.append((i, True, None))
        except (Failed, OSError, subprocess.SubprocessError) as e:
            state[i["id"]] = {"ok": False, "at": time.strftime("%Y-%m-%d %H:%M"), "error": str(e)}
            say(red(f"    failed: {e}"))
            results.append((i, False, str(e)))
        save_state(state)
    good = [r for r in results if r[1]]
    bad = [r for r in results if not r[1]]
    say(bold(f"\nDone: {len(good)} ready, {len(bad)} failed, {len(skip)} skipped on {OS}."))
    for i, _, err in bad: say(red(f"  x {i['n']:>2} {i['repo']}: {err}"))
    if good and not DRY:
        say(bold("\nTry these next:"))
        for i, _, _ in good: say(f"  {i['n']:>2} {i['id']:<14} {dim(i['try'])}")
        tb = str(tool_bin_dir())
        if any(i["install"]["type"] == "tool" for i, _, _ in good) and tb not in os.environ.get("PATH", ""):
            say(yellow(f"\nOpen a new terminal so the new commands are on your PATH (or run: uv tool update-shell)."))
        if not update and not load_state().get("claude") and sys.stdin.isatty() and not yes:
            say("")
            if ask("Use your Claude Code login as the brain for the agents (no API key needed)?", default=True):
                cmd_claude()
        else:
            say(dim("\nUse your Claude Code login as the agents' brain with:  quant-stack claude"))
    return 1 if bad else 0

def cmd_list():
    tb = tool_bin_dir() if which("uv") else None
    for cat in CATALOG["categories"]:
        say(bold(f"\n{cat['name']}") + dim(f"  ·  {cat['id']}  ·  {cat['blurb']}"))
        for i in [x for x in ITEMS if x["cat"] == cat["id"]]:
            if not supported(i): mark = dim("n/a ")
            else: mark = green("ok  ") if status(i, tb) else dim("--  ")
            say(f"  {mark}{i['n']:>2}  {i['id']:<14} {i['repo']:<34} {dim(i['desc'])}")
    say(dim(f"\nInstalled into {HOME}.  ok = installed, -- = not installed, n/a = not available on {OS}"))
    return 0

def cmd_doctor():
    rows = [("git", "clone source code", "https://git-scm.com/downloads", True),
            ("uv", "Python envs and tools", "https://docs.astral.sh/uv/getting-started/installation/", True),
            ("node", "TradingAgents (3), Node 18+", "https://nodejs.org", False),
            ("claude", "Claude Code: the agents' brain (quant-stack claude)", "https://claude.com/claude-code", False),
            ("docker", "Lean backtests (18), RD-Agent (6)", "https://www.docker.com/products/docker-desktop/", False),
            ("conda", "hummingbot (20)", "https://docs.conda.io/en/latest/miniconda.html", False)]
    say(bold(f"\nquant-stack doctor  ·  {platform.system()} {platform.machine()}  ·  home {HOME}"))
    bad = 0
    for name, why, url, req in rows:
        p = which(name)
        ver = capture([p, "--version"]).splitlines()[0] if p else ""
        if p: say(f"  {green('ok')}   {name:<7} {dim(ver[:40]):<50} {dim(why)}")
        else:
            bad += req
            say(f"  {(red if req else yellow)('miss')} {name:<7} {'needed' if req else 'optional'} for {why}: {url}")
    if WIN: say(dim("\n  TradingAgents, RD-Agent, kraken-cli and hummingbot need Linux or macOS. On Windows, run install.sh inside WSL for those four."))
    return 1 if bad else 0

def cmd_run(env, rest):
    envs = sorted({i["install"]["env"] for i in ITEMS if i["install"]["type"] == "venv"})
    if env not in envs:
        alias = {i["id"]: i["install"].get("env") for i in ITEMS if i["install"]["type"] == "venv"}
        env = alias.get(env, env)
    if env not in envs: raise Failed(f"unknown env '{env}'. Choose one of: {', '.join(envs)}")
    py = env_python(env)
    if not py.exists(): raise Failed(f"env '{env}' is not installed yet. Install one of its repos first: quant-stack list")
    if not rest: rest = ["python"]
    bindir = py.parent
    e = dict(os.environ, VIRTUAL_ENV=str(env_dir(env)), PATH=str(bindir) + os.pathsep + os.environ.get("PATH", ""))
    exe = shutil.which(rest[0], path=str(bindir)) or rest[0]
    return subprocess.run([exe] + rest[1:], env=e).returncode

def mcp_servers():
    tb = tool_bin_dir()
    ext = ".exe" if WIN else ""
    servers = {}
    a = tb / f"alpaca-mcp-server{ext}"
    if a.exists():
        servers["alpaca"] = {"command": str(a), "args": [], "env": {
            "ALPACA_API_KEY": os.environ.get("ALPACA_API_KEY", "your_alpaca_paper_key"),
            "ALPACA_SECRET_KEY": os.environ.get("ALPACA_SECRET_KEY", "your_alpaca_paper_secret"),
            "ALPACA_PAPER_TRADE": "true"}}
    k = which("kraken-mcp")
    if k: servers["kraken"] = {"command": k, "args": ["-s", "market,paper"]}
    o = env_bin("openbb", "openbb-mcp")
    if o.exists(): servers["openbb"] = {"command": str(o), "args": ["--transport", "stdio"]}
    return servers

def ask(question, default=True, yes=False):
    """Yes/no question. --yes or no terminal means the default."""
    if yes or DRY or not sys.stdin.isatty(): return default
    hint = "[Y/n]" if default else "[y/N]"
    ans = input(f"  {question} {hint} ").strip().lower()
    return default if not ans else ans in ("y", "yes")

def claude_logged_in(cl):
    out = capture([cl, "auth", "status", "--json"])
    try: return bool(json.loads(out).get("loggedIn"))
    except Exception: return False

def alpaca_keys(servers, yes=False):
    """Fill in Alpaca paper keys from the environment or a prompt; drop Alpaca when there are none."""
    if "alpaca" not in servers: return
    env = servers["alpaca"]["env"]
    if not env["ALPACA_API_KEY"].startswith("your_"): return
    if not yes and not DRY and sys.stdin.isatty():
        import getpass
        say(dim("  Alpaca paper-trading keys: free at https://app.alpaca.markets (Paper account > API keys)."))
        k = input("  Alpaca API key (Enter to skip Alpaca for now): ").strip()
        if k:
            sec = getpass.getpass("  Alpaca secret key (hidden): ").strip()
            if sec:
                env["ALPACA_API_KEY"], env["ALPACA_SECRET_KEY"] = k, sec
                return
    say(yellow("  Skipping Alpaca: no keys yet. Add them later with: quant-stack mcp --add"))
    servers.pop("alpaca")

def add_to_claude_code(cl, servers):
    for name, s in servers.items():
        subprocess.run([cl, "mcp", "remove", "--scope", "user", name], capture_output=True)
        cmd = [cl, "mcp", "add", "--scope", "user", name]
        for kk, vv in s.get("env", {}).items(): cmd += ["-e", f"{kk}={vv}"]
        cmd += ["--", s["command"]] + s["args"]
        shown = [x if not re.match(r"ALPACA_(API|SECRET)_KEY=", str(x)) else str(x).split("=")[0] + "=****" for x in cmd]
        say(dim("    $ " + " ".join(map(str, shown))))
        if not DRY:
            r = subprocess.run([str(a) for a in cmd], capture_output=True, text=True)
            say(green(f"    added {name}") if r.returncode == 0 else red(f"    could not add {name}: {(r.stderr or r.stdout).strip()[:200]}"))

def cmd_mcp(add=False, yes=False):
    servers = mcp_servers()
    if not servers:
        say(yellow("No MCP servers installed yet. Install alpaca-mcp (8), kraken-cli (7) or openbb (11) first."))
        return 1
    claude = which("claude")
    if add and claude: alpaca_keys(servers, yes)
    cfg = {"mcpServers": servers}
    out = HOME / "mcp.json"
    if not DRY:
        HOME.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    say(bold(f"\nMCP servers ready: {', '.join(servers) or 'none'}"))
    say(f"  Config written to {out}")
    say(dim("  Paste its \"mcpServers\" entries into Claude Desktop: Settings > Developer > Edit Config."))
    if "alpaca" in servers and servers["alpaca"]["env"]["ALPACA_API_KEY"].startswith("your_"):
        say(yellow("  Alpaca: put your paper-trading keys from https://app.alpaca.markets into the env block,"))
        say(yellow("  or run 'quant-stack mcp --add' to type them in."))
    if claude and add:
        say(bold("\nAdding to Claude Code:"))
        add_to_claude_code(claude, servers)
    elif claude:
        say(dim("\n  Add them to Claude Code with: quant-stack mcp --add"))
    else:
        say(dim("\n  Claude Code isn't installed. Set it up with: quant-stack claude"))
    return 0

def setup_vibe_trading(yes=False):
    path = Path.home() / ".vibe-trading" / ".env"
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    cur = next((l.split("=", 1)[1].strip() for l in lines if l.strip().startswith("LANGCHAIN_PROVIDER=")), None)
    if cur == "claude-cli":
        say(green("  ok") + f"  Vibe-Trading already uses Claude Code ({path})"); return True
    if cur and not ask(f"Vibe-Trading uses '{cur}' now. Switch it to your Claude Code login?", default=True, yes=yes):
        say(dim("  Vibe-Trading left as it is.")); return False
    lines = [l for l in lines if not l.strip().startswith("LANGCHAIN_PROVIDER=")] + ["LANGCHAIN_PROVIDER=claude-cli"]
    say(dim(f"    write LANGCHAIN_PROVIDER=claude-cli to {path}"))
    if not DRY:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    say(green("  ok") + "  Vibe-Trading will think with Claude Code: no API key needed")
    return True

def cmd_claude(yes=False):
    """Use the person's Claude Code login as the brain: install Claude Code, sign in, wire up agents and MCP."""
    say(bold("\nClaude Code setup") + dim("  ·  your Claude login becomes the brain for the agents, no API key"))
    cl = which("claude")
    if not cl:
        if not ask("Claude Code isn't installed. Install it with Anthropic's official installer?", default=True, yes=yes):
            say(dim("  Skipped. Run 'quant-stack claude' any time.")); return 0
        if WIN: run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", "irm https://claude.ai/install.ps1 | iex"], check=False)
        else: run(["bash", "-c", "curl -fsSL https://claude.ai/install.sh | bash"], check=False)
        cl = which("claude")
        if not cl and not DRY:
            say(yellow("  Claude Code installed, but this window can't see it yet. Open a new terminal and run: quant-stack claude"))
            return 1
    if cl: say(green("  ok") + f"  Claude Code {capture([cl, '--version']).split(' ')[0]}")
    if cl and not DRY and not claude_logged_in(cl):
        if sys.stdin.isatty():
            say("  Sign in with your Claude account (a browser window opens)...")
            subprocess.run([cl, "auth", "login"])
        if not claude_logged_in(cl):
            say(yellow("  Not signed in yet. Run 'claude auth login', then 'quant-stack claude' again."))
    elif cl and not DRY:
        say(green("  ok") + "  signed in")
    if status(next(i for i in ITEMS if i["id"] == "vibe-trading")) or DRY:
        setup_vibe_trading(yes)
    else:
        say(dim("  Vibe-Trading isn't installed, so there was nothing to point at Claude Code (install it with: quant-stack install 4)"))
    servers = mcp_servers()
    if servers and cl:
        say(bold("\n  Trading tools for Claude Code (MCP):"))
        alpaca_keys(servers, yes)
        add_to_claude_code(cl, servers)
    st = load_state(); st["claude"] = {"ok": True, "at": time.strftime("%Y-%m-%d %H:%M")}; save_state(st)
    say(bold("\nReady. Try:"))
    say("  vibe-trading                      " + dim("AI investment committee, thinking with Claude"))
    say("  claude                            " + dim('then ask: "use openbb to compare NVDA and AMD fundamentals"'))
    if "alpaca" in servers: say("  claude                            " + dim('then ask: "paper-buy 1 share of SPY on alpaca"'))
    say(dim("  ai-hedge-fund (aihf) and the OpenAI Agents SDK still need an API key: they can't use a Claude subscription."))
    return 0

def cmd_remove(targets, yes=False):
    items = resolve(targets)
    if not yes and sys.stdin.isatty():
        say("Remove: " + ", ".join(i["id"] for i in items))
        if input("Continue? [y/N] ").strip().lower() not in ("y", "yes"): return 1
    state = load_state()
    for i in items:
        ins = i["install"]
        say(f"{bold(i['repo'])}")
        try:
            if ins["type"] == "tool" and status(i): run([uv(), "tool", "uninstall", ins["pkg"]], check=False)
            elif ins["type"] == "npm" and which("npm"): run([which("npm"), "uninstall", "-g", ins["pkg"]], check=False)
            elif ins["type"] == "venv":
                others = [x for x in ITEMS if x is not i and x["install"].get("env") == ins["env"] and status(x)]
                if others and "pkgs" in ins:
                    run([uv(), "pip", "uninstall", "--python", env_python(ins["env"])] + ins["pkgs"], check=False)
                elif env_dir(ins["env"]).exists():
                    say(dim(f"    delete {env_dir(ins['env'])}"))
                    if not DRY: shutil.rmtree(env_dir(ins["env"]))
            elif ins["type"] == "skills":
                for n in state.get(i["id"], {}).get("skills", []):
                    if (SKILLS_DIR / n).exists() and not DRY: shutil.rmtree(SKILLS_DIR / n)
            elif ins["type"] == "script": say(dim("    kraken-cli: delete ~/.cargo/bin/kraken and kraken-mcp to remove it"))
            elif ins["type"] == "make": say(dim("    hummingbot: run 'conda env remove -n hummingbot'"))
            if src_dir(i).exists():
                say(dim(f"    delete {src_dir(i)}"))
                if not DRY: shutil.rmtree(src_dir(i), onerror=lambda f, p, _: (os.chmod(p, 0o700), f(p)))
            state.pop(i["id"], None)
        except Exception as e:
            say(red(f"    {e}"))
    save_state(state)
    return 0

def menu():
    say(bold("\n  quant-stack") + dim("  ·  20 repos from hedge funds, quants and exchanges, installed for free"))
    tb = tool_bin_dir() if which("uv") else None
    for cat in CATALOG["categories"]:
        say(bold(f"\n  {cat['name']}") + dim(f"   type: {cat['id']}"))
        for i in [x for x in ITEMS if x["cat"] == cat["id"]]:
            mark = dim("n/a") if not supported(i) else (green(" ok") if status(i, tb) else "   ")
            say(f"   {mark} {i['n']:>2}  {i['owner']:<16} {i['repo'].split('/')[1]:<22} {dim(i['desc'][:70])}")
    if not sys.stdin.isatty():
        say(dim("\n  Run 'quant-stack install all' (or a category or numbers) to install."))
        return 0
    say(dim("\n  Pick: all  ·  a category (agents research brain backtests more)  ·  numbers like 1 3 5 or 10-15"))
    try:
        choice = input(bold("  Install what? [all] ")).strip() or "all"
    except EOFError:
        return 0
    if choice in ("q", "quit", "exit"): return 0
    return cmd_install(re.split(r"[\s,]+", choice), yes=False)

def main(argv=None):
    global DRY
    argv = list(sys.argv[1:] if argv is None else argv)
    rest = []
    if "--" in argv:
        k = argv.index("--"); rest = argv[k + 1:]; argv = argv[:k]
    p = argparse.ArgumentParser(prog="quant-stack", description="Install 20 trading-agent, research, quant and backtest repos.")
    p.add_argument("command", nargs="?", default="menu", choices=["menu", "install", "list", "doctor", "update", "run", "mcp", "claude", "remove"])
    p.add_argument("targets", nargs="*")
    p.add_argument("--dry-run", action="store_true", help="print the commands without running them")
    p.add_argument("--no-source", action="store_true", help="do not clone source code where it is optional")
    p.add_argument("--yes", "-y", action="store_true", help="do not ask questions")
    p.add_argument("--add", action="store_true", help="with mcp: add the servers to Claude Code now")
    a = p.parse_args(argv)
    DRY = a.dry_run
    try:
        if a.command == "menu": return menu()
        if a.command == "install": return cmd_install(a.targets, source=not a.no_source, yes=a.yes)
        if a.command == "update": return cmd_install(a.targets or [i["id"] for i in ITEMS if supported(i) and status(i)] or ["all"], source=not a.no_source, update=True, yes=True)
        if a.command == "list": return cmd_list()
        if a.command == "doctor": return cmd_doctor()
        if a.command == "run":
            if not a.targets: raise Failed("usage: quant-stack run <env> -- <command>")
            return cmd_run(a.targets[0], a.targets[1:] + rest)
        if a.command == "mcp": return cmd_mcp(add=a.add, yes=a.yes)
        if a.command == "claude": return cmd_claude(yes=a.yes)
        if a.command == "remove": return cmd_remove(a.targets, yes=a.yes)
    except Failed as e:
        say(red(f"error: {e}")); return 1
    except KeyboardInterrupt:
        say(red("\ncancelled")); return 130

if __name__ == "__main__":
    sys.exit(main())
