"""Everything between "the person chose a tool" and "the plan is ready to run".

Shared by the command line and the desktop app, so both make the same
decisions and show the same warnings.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from . import engine, licences
from .binds import BindReport, check_binds
from .catalog import Settings, Tool, load_catalog, load_settings, split_image
from .decide import Option, choose_mode, choose_runtime, rank_modes
from .detect import HostFacts, detect
from .planner import Planner, RunFlags, ensure_work_bind
from .records import LaunchConfig
from .session import Session
from .spec import Plan


class LaunchBlocked(RuntimeError):
    """The launch can't go ahead as configured. ``report`` says why."""

    def __init__(self, message: str, report: BindReport | None = None):
        super().__init__(message)
        self.report = report


class LicenceNeeded(LaunchBlocked):
    """The person hasn't accepted the tool's licence yet. Ask, then prepare again."""

    def __init__(self, tool: Tool):
        self.licence = tool.licence
        super().__init__(
            f"{tool.title} can only run once you accept the {self.licence.name}:\n"
            f"  {self.licence.url}\n"
            "Open the tool from the biolaunch app, or with `biolaunch run "
            f"{tool.name}` in a terminal, to be asked. You are asked only once."
        )


@dataclass
class Prepared:
    """A launch that is ready to run (or to preview)."""

    tool: Tool
    facts: HostFacts
    settings: Settings
    cfg: LaunchConfig
    flags: RunFlags
    runtime: str
    mode: str
    mode_how: str
    ranked: list[Option]
    report: BindReport
    session: Session
    plan: Plan
    notes: list[str] = field(default_factory=list)

    @property
    def work(self) -> Path | None:
        w = next((b for b in self.cfg.binds if b.role == "work"), None)
        return Path(w.host) if w else None

    def discard(self) -> None:
        """Forget a prepared session that won't be run (e.g. after a preview)."""
        self.session.remove_files()


def find_tool(name: str, catalog: dict[str, Tool]) -> Tool:
    if name in catalog:
        return catalog[name]
    close = [n for n in catalog if name.lower() in n.lower()]
    hint = f" Did you mean: {', '.join(close)}?" if close else " See `biolaunch list`."
    raise LaunchBlocked(f"Unknown tool '{name}'.{hint}")


def select_version(tool: Tool, cfg: LaunchConfig, notes: list[str]) -> Tool:
    """The version of ``tool`` this launch runs.

    An explicit choice (``cfg.version``) wins. Otherwise an exact relaunch uses the
    version its record ran, so its settings (e.g. where Python is) match that build,
    even after the recommended version has changed. Anything else gets the
    recommended version.
    """
    recorded = ""
    if cfg.exact and cfg.image_digest and cfg.image:
        repo, tag = split_image(cfg.image)
        if repo == tool.repository and any(v.tag == tag for v in tool.versions):
            recorded = tag
    if cfg.version:
        try:
            chosen = tool.with_version(cfg.version)
        except ValueError as e:
            raise LaunchBlocked(str(e)) from None
        if cfg.exact and cfg.image and split_image(cfg.image)[1] != chosen.tag:
            # The recorded build belongs to another version: run the one chosen.
            notes.append(
                f"Running version {chosen.tag}, as chosen, not the recorded "
                f"{split_image(cfg.image)[1]} build."
            )
            cfg.exact, cfg.image_digest = False, None
        return chosen
    return tool.with_version(recorded)


def prepare(
    cfg: LaunchConfig,
    flags: RunFlags | None = None,
    *,
    catalog: dict[str, Tool] | None = None,
    facts: HostFacts | None = None,
    settings: Settings | None = None,
    session_id: str | None = None,
    interactive: bool = False,
    ask: Callable[[list[Option]], str] | None = None,
    start_engine: bool = False,
    progress: Callable[[str], None] = print,
    confirmed: bool = False,
    preview: bool = False,
) -> Prepared:
    """Decide engine and mode, check folders, and build the plan.

    Parameters
    ----------
    cfg : LaunchConfig
        What to launch. ``mode`` and ``runtime`` may be ``auto``.
    start_engine : bool
        Start the container engine if it isn't running (not for previews).
    confirmed : bool
        The person has agreed to the folder risks that need confirmation.
    preview : bool
        Only show the commands, so no licence needs accepting.

    Raises
    ------
    LicenceNeeded
        The person must accept the tool's licence first.
    LaunchBlocked
        A folder is not allowed, needs confirmation, or nothing can run here.
    """
    catalog = catalog if catalog is not None else load_catalog()
    settings = settings or load_settings()
    flags = flags or RunFlags()
    notes: list[str] = []
    tool = select_version(find_tool(cfg.tool, catalog), cfg, notes)
    if tool.licence and not preview and not licences.is_accepted(tool.licence):
        raise LicenceNeeded(tool)
    facts = facts or detect()
    try:
        runtime = choose_runtime(facts, settings, cfg.runtime)
    except SystemExit as e:
        raise LaunchBlocked(str(e)) from None
    if start_engine and not facts.runtimes[runtime].usable:
        try:
            engine.ensure_running(runtime, progress, machine_memory=settings.podman_machine_memory)
        except (RuntimeError, TimeoutError) as e:
            raise LaunchBlocked(str(e)) from None
        facts = detect()

    binds, note = ensure_work_bind(list(cfg.binds))
    if note:
        notes.append(note)
    cfg.binds = binds
    report = check_binds(
        binds, facts, facts.runtimes.get(runtime), settings.blocked_paths, settings.sensitive_paths
    )
    if report.blocked:
        raise LaunchBlocked(
            "Some folders can't be shared:\n" + "\n".join(f"  ✗ {f}" for f in report.at("block")),
            report,
        )
    if report.needs_confirmation and not confirmed:
        raise LaunchBlocked(
            "These folders need your explicit agreement:\n"
            + "\n".join(f"  ⚠ {f}" for f in report.at("confirm")),
            report,
        )

    ranked = rank_modes(tool, facts, settings, runtime=runtime, want_command=bool(cfg.command))
    try:
        mode, how = choose_mode(
            ranked,
            cfg.mode if cfg.mode != "auto" else settings.mode,
            interactive,
            ask or (lambda opts: opts[0].mode),
        )
    except SystemExit as e:
        raise LaunchBlocked(str(e)) from None

    rt = facts.runtimes[runtime]
    cfg.mode, cfg.runtime = mode, runtime
    if not (cfg.exact and cfg.image_digest):
        cfg.image = tool.image  # the record shows the version that runs, not an old one
    cfg.tool_title = tool.title
    cfg.runtime_version = rt.version
    cfg.display_image = settings.display_image if mode not in ("x11", "headless") else ""
    sess = Session.create(tool.name, mode, runtime, facts.user, facts.hostname, sid=session_id)
    try:
        plan = Planner(tool, facts, settings, sess, cfg, flags).build()
    except Exception:
        sess.remove_files()
        raise
    cfg.image_platform, cfg.emulated = plan.platform, plan.emulated
    return Prepared(
        tool, facts, settings, cfg, flags, runtime, mode, how, ranked, report, sess, plan, notes
    )
