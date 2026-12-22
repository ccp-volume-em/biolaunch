"""Choose how to show a tool (the deployment mode) and which container engine to use.

Every mode is scored against the detected host facts.  Modes that cannot work
are *blocked* (with a human-readable reason); the rest are ranked.  The launcher
then either takes the winner (high confidence) or asks the user.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from . import arch
from .catalog import Settings, Tool
from .detect import HostFacts

MODES = ("x11", "xpra-seamless", "xpra-html5", "jupyter", "headless")

DESCRIPTIONS = {
    "x11": "Windows appear directly on this screen (fastest; local Linux/WSL only)",
    "xpra-seamless": "Windows appear on your desktop via the Xpra app; survives disconnects",
    "xpra-html5": "Opens in a web browser tab; works anywhere, including over an SSH tunnel",
    "jupyter": "JupyterLab using the tool's Python, with GUI windows in a browser tab",
    "headless": "No display: run a script/batch command (offscreen rendering)",
}

# If the best mode beats the runner-up by at least this much we don't bother asking.
CONFIDENT_MARGIN = 25


@dataclass
class Option:
    mode: str
    score: int = 0
    reasons: list[str] = field(default_factory=list)
    blocked: str | None = None

    def add(self, pts: int, why: str) -> None:
        self.score += pts
        self.reasons.append(f"{pts:+d} {why}")


def rank_modes(
    tool: Tool, f: HostFacts, s: Settings, *, runtime: str, want_command: bool = False
) -> list[Option]:
    opts = {m: Option(m) for m in MODES}
    rt = f.runtimes.get(runtime)
    in_vm = bool(rt and rt.desktop_vm)

    # ---- hard blocks ---------------------------------------------------
    for m in MODES:
        if m not in s.allowed_modes:
            opts[m].blocked = "disabled by site policy"
    if tool.gui == "none":
        for m in ("x11", "xpra-seamless", "xpra-html5"):
            opts[m].blocked = opts[m].blocked or "tool has no GUI"
    if tool.jupyter == "no":
        opts["jupyter"].blocked = opts["jupyter"].blocked or "tool not Jupyter-capable"
    if tool.gui != "none" and not tool.headless_command and not want_command:
        opts["headless"].blocked = (
            opts["headless"].blocked
            or "GUI tool: headless needs a command (biolaunch run TOOL --mode headless -- CMD...)"
        )
    if not f.display_local:
        why = "no local X server (DISPLAY unset/remote)"
        if f.display_ssh_forwarded:
            why = "DISPLAY is SSH-forwarded; too slow/insecure for OpenGL apps (use xpra)"
        opts["x11"].blocked = opts["x11"].blocked or why
    if in_vm:
        opts["x11"].blocked = (
            opts["x11"].blocked
            or f"{runtime} runs containers inside a VM; host X socket not reachable"
        )
    if not f.host_xpra and not f.remote:
        opts["xpra-seamless"].blocked = (
            opts["xpra-seamless"].blocked
            or "needs the free Xpra client installed on this computer (https://xpra.org)"
        )

    # ---- preferences ---------------------------------------------------
    o = opts["x11"]
    o.add(60, "native X11: lowest latency, direct GPU OpenGL")
    if f.wslg:
        o.add(5, "WSLg provides an X server")

    o = opts["xpra-seamless"]
    o.add(40, "native-looking windows, session survives disconnects")
    if f.remote:
        o.add(5, "remote host: persistent session is valuable")
        o.add(-15, "needs a matching Xpra client on *your* computer and an SSH route")
    if f.os in ("darwin", "windows"):
        o.add(10, "best native-window option on macOS/Windows")

    o = opts["xpra-html5"]
    o.add(35, "only needs a web browser")
    if f.remote:
        o.add(25, "remote/HPC/cloud: browser via SSH tunnel is the most robust route")
    if not f.host_xpra and not f.display_local:
        o.add(10, "no local display or Xpra client available")

    o = opts["jupyter"]
    o.add(10 if tool.gui != "none" else 30, "notebook workflow available")

    o = opts["headless"]
    if want_command:
        o.add(30, "a command was given (GUI modes still preferred when a display is available)")
    elif tool.gui == "none":
        o.add(50, "tool has no GUI")
    if not f.interactive:
        o.add(20, "non-interactive session (batch job / pipe)")
        if want_command:
            o.add(50, "batch job with a command: nobody is watching a GUI")

    if tool.gui == "none":
        opts["jupyter"].add(-10, "batch tool: notebook is secondary")

    ranked = sorted(opts.values(), key=lambda o: (o.blocked is not None, -o.score))
    return ranked


def choose_mode(
    ranked: list[Option], policy: str, interactive: bool, ask: Callable[[list[Option]], str]
) -> tuple[str, str]:
    """Return (mode, how) where how is 'forced' | 'auto' | 'asked'."""
    usable = [o for o in ranked if not o.blocked]
    if policy in MODES:
        match = next(o for o in ranked if o.mode == policy)
        if match.blocked:
            raise SystemExit(f"Mode '{policy}' is not possible here: {match.blocked}")
        return policy, "forced"
    if not usable:
        lines = "\n".join(f"  {o.mode}: {o.blocked}" for o in ranked)
        raise SystemExit(f"No deployment mode can work on this host:\n{lines}")
    confident = len(usable) == 1 or usable[0].score - usable[1].score >= CONFIDENT_MARGIN
    if policy == "ask" or (policy == "auto" and not confident and interactive):
        return ask(usable), "asked"
    return usable[0].mode, "auto"


def choose_runtime(f: HostFacts, s: Settings, requested: str = "auto") -> str:
    """Pick the container engine.

    Engines that are installed but not running count too: the launcher starts
    them (see [`biolaunch.engine`][biolaunch.engine]).
    """
    want = requested if requested != "auto" else s.runtime
    found = f.runtimes
    if want != "auto":
        if want not in found:
            raise SystemExit(
                f"The '{want}' container engine isn't installed here "
                f"(found: {', '.join(found) or 'none'}). Run `biolaunch doctor` for help."
            )
        return want
    if not found:
        raise SystemExit(
            "No container engine found. biolaunch needs one to run the tools: "
            "run `biolaunch doctor` (or open the Setup tab) for step-by-step instructions."
        )
    # HPC and shared machines: unprivileged engines only, Apptainer first.
    if f.scheduler or f.hpc_login_node:
        for name in ("apptainer", "podman"):
            if name in found and found[name].rootless:
                return name

    intel = arch.intel_mac(f)  # Podman no longer supports these, so Docker comes first

    def rank(name: str) -> tuple[int, int]:
        r = found[name]
        if name == "docker" and intel:
            score = 0
        elif name == "podman" and (r.rootless or r.desktop_vm):
            score = 1 if intel else 0
        elif name == "docker" and (r.rootless or r.desktop_vm):
            score = 1
        elif name == "podman":
            score = 2
        elif name == "docker":
            score = 6 if f.shared_host else 3
        else:
            score = 4
        return (0 if r.usable else 1, score)  # a running engine beats one we must start

    return min(found, key=rank)
