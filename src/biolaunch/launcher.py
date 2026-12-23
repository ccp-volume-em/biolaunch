"""Run a plan: prepare → start the display → wait → start the tool → clean up.

The same code runs in a terminal (``biolaunch run``) and in the background
*supervisor* process the desktop app starts for each session. The supervisor
keeps the session's status file up to date, notices the Stop button (a stop
request file), records the launch, and always cleans up: containers, the
display volume, and the private folder holding secrets.
"""

from __future__ import annotations

import contextlib
import json
import os
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

from . import onscreen, records, registry
from .detect import hidden_window
from .records import LaunchConfig
from .session import Session
from .spec import Plan
from .troubleshoot import explain_failure, out_of_memory_advice

GRACE_SECONDS = 10
# Killed by the system: 137 from an engine (128 + signal 9), -9 when it's our own process.
KILLED_CODES = (137, -9)


def fmt(argv: list[str]) -> str:
    return " ".join(shlex.quote(a) for a in argv)


def render_dry_run(plan: Plan, sess: Session) -> str:
    """The commands a plan would run, as text (secrets are never on command lines)."""
    out = [f"# session {sess.id}   mode={sess.mode}   engine={sess.runtime}"]
    for st in plan.steps:
        if st.kind == "cleanup":
            continue
        out.append(f"\n# [{st.kind}] {st.describe}")
        if st.argv:
            out.append(fmt(st.argv))
        elif st.argv_fn:
            out.append(fmt(st.argv_fn()))
        else:
            out.append("#   (done by biolaunch itself)")
    cleanups = [s for s in plan.steps if s.kind == "cleanup" and s.argv]
    if cleanups:
        out.append("\n# when the session ends:")
        out += [fmt(s.argv) for s in cleanups]
    return "\n".join(out)


def cli_command() -> list[str]:
    """How to run the biolaunch command line from here (source install or packaged app)."""
    if getattr(sys, "frozen", False):
        exe = Path(sys.executable)
        for name in ("biolaunch", "biolaunch.exe", "biolaunch-cli", "biolaunch-cli.exe"):
            cand = exe.with_name(name)
            if cand.exists() and cand != exe:
                return [str(cand)]
        return [str(exe)]
    return [sys.executable, "-m", "biolaunch"]


def start_background(config_file: Path, session_id: str, extra: list[str] | None = None) -> int:
    """Start a detached supervisor for a session; return its process id.

    The supervisor outlives the desktop app, so closing the window never kills
    a running analysis.
    """
    from . import paths

    log = paths.state_dir() / "logs" / f"{session_id}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    argv = [
        *cli_command(),
        "run",
        "--config",
        str(config_file),
        "--supervised",
        "--session-id",
        session_id,
        *(extra or []),
    ]
    kw: dict = {
        "stdin": subprocess.DEVNULL,
        "stdout": open(log, "ab"),  # noqa: SIM115
        "stderr": subprocess.STDOUT,
    }
    if sys.platform.startswith("win"):
        kw["creationflags"] = 0x00000008 | 0x00000200 | 0x08000000  # detached, new group, no window
    else:
        kw["start_new_session"] = True
    return subprocess.Popen(argv, **kw).pid


def _wait_tcp(host: str, port: int, timeout: float = 90) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with contextlib.suppress(OSError), socket.create_connection((host, port), timeout=1):
            return True
        time.sleep(0.5)
    return False


def say(msg: str) -> None:
    print(f"» {msg}", file=sys.stderr, flush=True)


def _resolve_digest(renderer, image: str) -> str | None:
    """The sha256 digest of the image that actually ran (for the launch record)."""
    if "@sha256:" in image:
        return image.split("@", 1)[1]
    if renderer.kind != "oci":
        return None
    out = subprocess.run(
        renderer.image_digests(image), capture_output=True, text=True, **hidden_window()
    )
    with contextlib.suppress(ValueError, IndexError, AttributeError):
        digests = json.loads(out.stdout or "[]")
        return digests[0].split("@", 1)[1] if digests else None
    return None


def execute(
    plan: Plan,
    sess: Session,
    cfg: LaunchConfig,
    renderer,
    *,
    work: Path | None = None,
    keep_records: bool = True,
    history_keep: int = 500,
    registry_dir: str | None = None,
) -> int:
    """Run ``plan`` for ``sess``; return the tool's exit code.

    Parameters
    ----------
    plan : Plan
        From [`Planner`][biolaunch.planner.Planner].
    sess : Session
        The session; its status file is updated as things happen.
    cfg : LaunchConfig
        Written as the launch record once the tool has started.
    renderer : OCIRenderer or ApptainerRenderer
        The engine's command renderer, used for stopping and digests.
    work : Path, optional
        The work folder; a copy of the launch record is saved there.
    """
    os.environ["BIOLAUNCH_SESSION"] = sess.id  # inherited, so admins can find our processes
    cleanups = [s for s in plan.steps if s.kind == "cleanup"]
    helpers: list[subprocess.Popen] = []
    app: subprocess.Popen | None = None
    app_spec = None
    rc = 0
    stop_reason = ""
    failure = ""
    watching: threading.Event | None = None
    sess.save(status="starting", supervisor_pid=os.getpid(), message="Preparing…")
    registry.register(sess, registry_dir)

    def cleanup() -> None:
        for p in helpers:
            if p.poll() is None:
                p.terminate()
        for st in reversed(cleanups):
            if st.argv:
                subprocess.run(st.argv, capture_output=True, **hidden_window())
        sess.remove_files()
        registry.unregister(sess, registry_dir)

    def on_signal(signum, _frame):
        raise KeyboardInterrupt

    for sig in ("SIGINT", "SIGTERM", "SIGHUP"):
        if hasattr(signal, sig):
            with contextlib.suppress(ValueError):  # not in the main thread (tests)
                signal.signal(getattr(signal, sig), on_signal)

    for w in plan.warnings:
        say(f"note: {w}")
    try:
        for st in plan.steps:
            if st.kind == "cleanup":
                continue
            if sess.stop_request.exists():
                raise KeyboardInterrupt
            say(st.describe)
            sess.save(message=st.describe[:1].upper() + st.describe[1:] + "…")
            if st.kind in ("prepare", "wait") and st.fn:
                st.fn()
            elif st.kind in ("prepare", "start"):
                subprocess.run(st.argv, check=True, stdout=subprocess.DEVNULL, **hidden_window())
            elif st.kind == "app":
                argv = st.argv_fn() if st.argv_fn else st.argv
                app_spec = st.spec
                if app_spec is not None and app_spec.detach:
                    subprocess.run(argv, check=True, stdout=subprocess.DEVNULL, **hidden_window())
                else:
                    app = subprocess.Popen(argv, **hidden_window())
                    if renderer.kind == "apptainer":
                        sess.app_pid = app.pid
            elif st.kind == "host":
                helpers.append(
                    subprocess.Popen(
                        st.argv,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        **hidden_window(),
                    )
                )

        if plan.wait_tcp and not _wait_tcp(*plan.wait_tcp):
            say("the tool's web page didn't answer in time; see the log")
        for m in plan.messages:
            print(f"\n{m}", file=sys.stderr)

        # Record exactly what ran, now that the image is on this computer.
        if app_spec is not None:
            cfg.session = sess.id
            if not (cfg.exact and cfg.image_digest):
                cfg.image_digest = _resolve_digest(renderer, app_spec.image) or cfg.image_digest
            cfg.exact = bool(cfg.exact and cfg.image_digest)
            if keep_records:
                files = records.save_record(cfg, work, history_keep)
                sess.record = str(files[-1])
                say(f"launch record: {files[-1]}")
        if plan.session_url:
            sess.set_open_url(plan.session_url)
        if plan.open_url:
            with contextlib.suppress(Exception):
                webbrowser.open(plan.open_url)
        sess.save(status="running", message="Running")

        if app is None:  # detached (--detach): leave it running
            say(f"Running in the background. Stop it with:  biolaunch stop {sess.id}")
            sess.save(detached=True)
            return 0
        say(f"Session {sess.id} is running. Close the tool, or press Ctrl-C, to stop it.")
        if sess.mode == "x11" and sys.platform.startswith("linux"):
            watching = onscreen.start(sess.id, say)
        while app.poll() is None:
            if sess.stop_request.exists():
                stop_reason = "stopped by you"
                sess.save(status="stopping", message="Stopping…")
                _graceful_stop(app, app_spec, renderer)
                break
            time.sleep(0.5)
        rc = app.wait()
    except KeyboardInterrupt:
        stop_reason = stop_reason or "stopped"
        sess.save(status="stopping", message="Stopping…")
        if app is not None and app.poll() is None:
            _graceful_stop(app, app_spec, renderer)
        rc = 130
    except Exception as e:  # noqa: BLE001 - every failure must still clean up
        rc = getattr(e, "returncode", None) or 1
        advice = explain_failure(f"{e}\n{_log_tail(sess)}")
        if advice and "\n" in str(e):
            say(str(e))  # details (e.g. the display's own log lines) before the advice
        failure = advice or f"Couldn't start: {e}"
        say(failure)
    finally:
        if watching is not None:
            watching.set()
        if app_spec is None or not app_spec.detach:
            cleanup()
            if rc in KILLED_CODES and not stop_reason and not failure:
                failure = out_of_memory_advice(renderer.kind, cfg.memory)
                say(failure)
            if failure or (rc not in (0, 130, 143) and not stop_reason):
                msg = (
                    failure
                    or explain_failure(_log_tail(sess))
                    or (f"The tool closed with an error (code {rc}). See the log.")
                )
                sess.save(status="failed", message=msg)
            else:
                sess.save(status="stopped", message=(stop_reason or "finished").capitalize())
            sess.stop_request.unlink(missing_ok=True)
    return rc


def _graceful_stop(app: subprocess.Popen, spec, renderer) -> None:
    """Ask the tool to close (so it can save), then force it after a grace period."""
    if renderer.kind == "oci" and spec is not None:
        subprocess.run(
            renderer.stop(spec.name, GRACE_SECONDS), capture_output=True, **hidden_window()
        )
    else:
        app.terminate()
    try:
        app.wait(GRACE_SECONDS + 5)
    except subprocess.TimeoutExpired:
        app.kill()


def _log_tail(sess: Session, n: int = 4000) -> str:
    try:
        with open(sess.log, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            fh.seek(max(0, fh.tell() - n))
            return fh.read().decode("utf-8", "replace")
    except OSError:
        return ""


def request_stop(sess: Session) -> None:
    """Ask a session's supervisor to stop it gracefully (works on every OS)."""
    sess.stop_request.write_text(str(time.time()))


def force_stop(sess: Session, renderer=None) -> None:
    """Stop a session immediately, even if its supervisor has died.

    Kills its containers (or Apptainer processes), then the supervisor, then
    removes the private folder and marks the session as killed.
    """
    import psutil

    exe = (
        sess.runtime
        if sess.runtime != "apptainer"
        else (shutil.which("apptainer") or shutil.which("singularity"))
    )
    for name in sess.containers:
        if sess.runtime == "apptainer":
            if exe:
                subprocess.run([exe, "instance", "stop", "-F", name], capture_output=True)
        elif exe:
            subprocess.run([exe, "rm", "-f", name], capture_output=True, **hidden_window())
    if sess.runtime != "apptainer" and exe:
        subprocess.run(
            [exe, "volume", "rm", "-f", f"bl-{sess.id}-x11"], capture_output=True, **hidden_window()
        )
    for pid in filter(None, [sess.app_pid, sess.supervisor_pid]):
        with contextlib.suppress(psutil.Error):
            proc = psutil.Process(pid)
            if "biolaunch" in " ".join(proc.cmdline()) or pid == sess.app_pid:
                for child in proc.children(recursive=True):
                    child.kill()
                proc.kill()
    sess.remove_files()
    registry.unregister(sess, None)
    sess.save(status="killed", message="Force-stopped")
    sess.stop_request.unlink(missing_ok=True)


def supervisor_alive(sess: Session) -> bool:
    """Is the session's supervisor process still running?"""
    import psutil

    if not sess.supervisor_pid:
        return False
    try:
        p = psutil.Process(sess.supervisor_pid)
        return p.is_running() and p.status() != psutil.STATUS_ZOMBIE
    except psutil.Error:
        return False


def threaded(fn, *a, **kw) -> threading.Thread:
    t = threading.Thread(target=fn, args=a, kwargs=kw, daemon=True)
    t.start()
    return t
