"""biolaunch command line. Most people use the desktop app (``biolaunch gui``) instead.

Examples
--------
    biolaunch                                   # open the desktop app
    biolaunch list                              # the curated tools
    biolaunch doctor                            # is this computer ready? what to do if not
    biolaunch run napari-clemreg-empanada --ro ~/em/vol1 --work ~/results
    biolaunch run --last                        # same as last time
    biolaunch run --config biolaunch-records/20261209-101500_napari.yaml
    biolaunch sessions / stop ID / stats / storage
"""

from __future__ import annotations

import argparse
import functools
import json
import shutil
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

from . import (
    __version__,
    admin,
    display,
    engine,
    fetch,
    launcher,
    licences,
    paths,
    records,
    resources,
    storage,
)
from .binds import parse_bind
from .catalog import load_catalog, load_settings
from .decide import DESCRIPTIONS, MODES, Option, choose_runtime, rank_modes
from .detect import detect, restore_host_libraries
from .display import build_command as build_display_command
from .doctor import it_request, run_checks
from .planner import RunFlags
from .prepare import LaunchBlocked, LicenceNeeded, prepare
from .records import LaunchConfig
from .session import Session

ICON = {"ok": "✓", "info": "·", "warn": "⚠", "fail": "✗"}


def _ask_mode(options: list[Option]) -> str:
    print("\nHow would you like to open this tool?\n", file=sys.stderr)
    for i, o in enumerate(options, 1):
        star = "  (recommended)" if i == 1 else ""
        print(f"  {i}. {DESCRIPTIONS[o.mode]}{star}", file=sys.stderr)
    while True:
        try:
            raw = input(f"\nChoose 1-{len(options)} [1]: ").strip() or "1"
        except EOFError:
            return options[0].mode
        if raw.isdigit() and 1 <= int(raw) <= len(options):
            return options[int(raw) - 1].mode


def _confirm(question: str) -> bool:
    try:
        return input(f"{question} Type 'yes' to continue: ").strip().lower() == "yes"
    except EOFError:
        return False


# --------------------------------------------------------------------------
def cmd_list(args, catalog, settings):
    favs = {c.tool for c in records.favourites()}
    for t in catalog.values():
        star = "★" if t.name in favs else " "
        pin = "" if t.pinned else "  (version not pinned)"
        print(f"{star} {t.name:<26} {t.title:<34} GPU: {t.gpu}{pin}")
        if len(t.versions) > 1:
            for v in t.versions:
                mark = "★" if v.recommended else " "
                note = " (recommended)" if v.recommended else ""
                print(f"      {mark} --tag {v.tag:<22} {v.label}{note}")


def cmd_doctor(args, catalog, settings):
    facts = detect()
    if args.json:
        print(json.dumps(facts.to_dict(), indent=2, default=str))
        return 0
    checks = run_checks(facts, settings, list(catalog.values()), network=not args.offline)
    for c in checks:
        print(f" {ICON[c.status]} {c.name}: {c.summary}")
        if c.fix and c.status in ("warn", "fail"):
            print(f"     → {c.fix}")
    req = it_request(checks, facts)
    if req:
        print("\nSome steps need administrator rights. Send this to your IT team:\n")
        print(req)
    if args.tool:
        tool = catalog[args.tool]
        try:
            rt = choose_runtime(facts, settings, "auto")
        except SystemExit as e:
            print(e)
            return 1
        print(f"\nWays to open {tool.title} here (engine: {rt}):")
        for o in rank_modes(tool, facts, settings, runtime=rt):
            mark = "✗" if o.blocked else "✓"
            print(f"  {mark} {o.mode:<14} {o.blocked or DESCRIPTIONS[o.mode]}")
    return 1 if any(c.status == "fail" for c in checks) else 0


def _config_from_args(args, catalog) -> LaunchConfig:
    if args.config:
        cfg = LaunchConfig.load(Path(args.config))
        cfg.exact = not args.latest
    elif args.last:
        cfg = records.last_config(args.tool)
        if cfg is None:
            raise SystemExit("No previous launch found.")
        cfg.exact = not args.latest
    elif args.favourite:
        match = [c for c in records.favourites() if c.name == args.favourite]
        if not match:
            raise SystemExit(f"No favourite called '{args.favourite}'. See `biolaunch favourites`.")
        cfg = match[0]
    else:
        if not args.tool:
            raise SystemExit("Which tool? See `biolaunch list`.")
        cfg = LaunchConfig(tool=args.tool)
    if args.tool and cfg.tool != args.tool:
        cfg.tool = args.tool
    binds = list(cfg.binds) if (args.config or args.last or args.favourite) else []
    if args.ro or args.rw or args.work:
        binds = [b for b in binds if b.role != "work" or not args.work]
    binds += [parse_bind(s, "ro") for s in args.ro or []]
    binds += [parse_bind(s, "rw") for s in args.rw or []]
    if args.work:
        from .binds import WORK_TARGET, Bind

        Path(args.work).expanduser().mkdir(parents=True, exist_ok=True)
        binds.append(Bind(args.work, WORK_TARGET, "rw", role="work"))
    cfg.binds = binds
    for attr in ("mode", "runtime", "gpu", "memory", "cpus", "platform"):
        if getattr(args, attr, None):
            setattr(cfg, attr, getattr(args, attr))
    if args.tag:
        cfg.version = args.tag
    if args.command:
        cfg.command = args.command
    return cfg


def cmd_run(args, catalog, settings):
    cfg = _config_from_args(args, catalog)
    flags = RunFlags(
        detach=args.detach,
        public=args.public,
        ssl_cert=args.ssl_cert,
        ssl_key=args.ssl_key,
        open_browser=not args.no_browser,
    )
    facts = detect()
    interactive = facts.interactive and not args.supervised and not args.dry_run
    confirmed = args.yes
    while True:  # again after each question the person says yes to
        try:
            prep = prepare(
                cfg,
                flags,
                catalog=catalog,
                facts=facts,
                settings=settings,
                session_id=args.session_id,
                interactive=interactive,
                ask=_ask_mode,
                start_engine=not args.dry_run and settings.engine_autostart,
                progress=lambda m: print(f"» {m}", file=sys.stderr),
                confirmed=confirmed,
                preview=args.dry_run,
            )
            break
        except LaunchBlocked as e:
            if isinstance(e, LicenceNeeded) and interactive:
                # Not covered by --yes, which is only about folders.
                print(f"This tool needs the {e.licence.name}: {e.licence.url}", file=sys.stderr)
                if not _confirm("\nHave you read it, and do you accept it?"):
                    return 2
                licences.accept(e.licence)
                continue
            risky = e.report and e.report.needs_confirmation and not e.report.blocked
            if risky and interactive:
                print(e, file=sys.stderr)
                if not _confirm("\nShare these folders anyway?"):
                    return 2
                confirmed = True
                continue
            if args.supervised and args.session_id:
                s = Session(args.session_id, cfg.tool, cfg.mode, cfg.runtime, "", "", "")
                s.save(status="failed", message=str(e))
            print(e, file=sys.stderr)
            return 2
    for f in prep.report.findings:
        if f.level in ("warn", "info", "confirm"):
            print(f"» {f}", file=sys.stderr)
    for n in prep.notes:
        print(f"» {n}", file=sys.stderr)
    if prep.mode_how == "auto":
        top = next(o for o in prep.ranked if o.mode == prep.mode)
        print(
            f"» opening with {prep.mode} via {prep.runtime} ({top.reasons[0][4:]}); "
            f"change with --mode",
            file=sys.stderr,
        )
    if prep.plan.platform:
        how = "emulated, slower: see the note below" if prep.plan.emulated else "native"
        print(f"» image build: {prep.plan.platform} ({how})", file=sys.stderr)
    if args.dry_run:
        for w in prep.plan.warnings:
            print(f"# note: {w}")
        print(launcher.render_dry_run(prep.plan, prep.session))
        prep.discard()
        return 0
    prep.session.detached = args.detach
    return launcher.execute(
        prep.plan,
        prep.session,
        prep.cfg,
        _renderer(prep),
        work=prep.work if settings.records_in_workdir else None,
        history_keep=settings.history_keep,
        registry_dir=settings.registry_dir,
    )


def _renderer(prep):
    from .runtimes import renderer_for

    return renderer_for(prep.runtime, prep.facts)


def cmd_sessions(args, catalog, settings):
    rows = [s for s in Session.load_all() if args.all or s.alive]
    if not rows:
        print("Nothing running." if not args.all else "No sessions recorded.")
        return 0
    usage = resources.session_usage(rows)
    print(f"{'SESSION':<34} {'TOOL':<22} {'STATUS':<9} {'CPU':>6} {'MEMORY':>9}  OPEN")
    for s in rows:
        u = usage.get(s.id)
        cpu = f"{u.cpu_percent:.0f}%" if u and u.cpu_percent is not None else "–"
        mem = paths.human_bytes(u.mem_used) if u and u.mem_used else "–"
        if s.alive and not launcher.supervisor_alive(s) and not s.detached:
            s.status = "orphaned"
        print(
            f"{s.id:<34} {s.tool:<22} {s.status:<9} {cpu:>6} {mem:>9}  "
            f"{', '.join(s.endpoints.values())}"
        )
    return 0


def cmd_stop(args, catalog, settings):
    targets = [s for s in Session.load_all() if s.alive and (args.session in (s.id, "all"))]
    if not targets:
        print("No such running session. See `biolaunch sessions`.")
        return 1
    for s in targets:
        if args.force or not launcher.supervisor_alive(s):
            launcher.force_stop(s)
            print(f"force-stopped {s.id}")
        else:
            launcher.request_stop(s)
            print(f"asked {s.id} to stop (it has {launcher.GRACE_SECONDS} s to save and close)")
    return 0


def cmd_open(args, catalog, settings):
    s = Session.load(args.session)
    url = s.open_url() if s else None
    if not url:
        print("This session has nothing to open in a browser.")
        return 1
    import webbrowser

    webbrowser.open(url)
    return 0


def cmd_history(args, catalog, settings):
    for f, cfg in records.history(args.limit, args.tool):
        print(f"{cfg.created:<25} {cfg.summary():<50} {f}")
    return 0


def cmd_favourites(args, catalog, settings):
    if args.action == "add":
        cfg = LaunchConfig.load(Path(args.config)) if args.config else records.last_config()
        if cfg is None:
            raise SystemExit("Nothing to add: launch something first, or give --config.")
        records.add_favourite(cfg, args.name)
        print(f"★ saved '{args.name}'")
    elif args.action == "remove":
        records.remove_favourite(args.name)
    else:
        for c in records.favourites():
            print(f"★ {c.name:<30} {c.summary()}")
    return 0


def cmd_storage(args, catalog, settings):
    engines = [e for e in ("docker", "podman") if shutil.which(e)]
    rep = storage.report(settings, engines, storage.local_storage_roots(detect()))
    for label, (free, total) in rep.free.items():
        print(f"{label:<20} {paths.human_bytes(free)} free of {paths.human_bytes(total)}")
    print()
    for it in rep.items:
        recl = f"  (can free {paths.human_bytes(it.reclaimable)})" if it.reclaimable else ""
        print(f"{it.label:<45} {paths.human_bytes(it.size):>9}{recl}")
    for w in rep.warnings:
        print(f"⚠ {w.message}")
    if args.clean is not None:
        keys = args.clean or [i.key for i in rep.items if i.can_clean]
        plan = storage.clean(settings, keys, dry_run=True, engines=engines)
        print("\nClean-up plan:\n  " + "\n  ".join(plan or ["nothing to do"]))
        if plan and (args.yes or _confirm("Go ahead?")):
            storage.clean(settings, keys, dry_run=False, engines=engines)
            print("Done.")
    return 0


def cmd_stats(args, catalog, settings):
    h = resources.host_usage()
    print(
        f"Computer: {h.cpus} processors, memory {paths.human_bytes(h.mem_used)} used of "
        f"{paths.human_bytes(h.mem_total)}"
    )
    for g in h.gpus:
        print(
            f"GPU {g['name']}: {g['util']:.0f}% busy, {paths.human_bytes(g['mem_used'])} of "
            f"{paths.human_bytes(g['mem_total'])}"
        )
    return cmd_sessions(args, catalog, settings)


def cmd_engine(args, catalog, settings):
    facts = detect()
    if args.action == "status":
        for r in facts.runtimes.values():
            print(f"{r.name:<10} {r.version:<10} {'running' if r.usable else 'not running'}")
        return 0
    name = args.name or choose_runtime(facts, settings)
    if args.action == "start":
        engine.ensure_running(name, machine_memory=settings.podman_machine_memory)
    else:
        engine.stop_engine(name)
    return 0


def cmd_pin(args, catalog, settings):
    t = catalog[args.tool]
    # Any tag, listed or not: this is how a new version's digest is found.
    image = f"{t.repository}:{args.tag}" if args.tag else t.image
    for argv in (
        ["skopeo", "inspect", "--format", "{{.Digest}}", f"docker://{image}"],
        ["crane", "digest", image],
        [
            "docker",
            "buildx",
            "imagetools",
            "inspect",
            "--format",
            "{{json .Manifest.Digest}}",
            image,
        ],
    ):
        if shutil.which(argv[0]):
            r = subprocess.run(argv, capture_output=True, text=True)
            digest = r.stdout.strip().strip('"')
            if r.returncode == 0 and digest.startswith("sha256:"):
                print(f"  {t.name} ({image}):\n    digest: {digest}")
                return 0
    raise SystemExit("Couldn't look up the digest: install skopeo or crane, and check the network.")


def cmd_build_display(args, catalog, settings):
    ctx = display.recipe_dir()
    if ctx is None:
        raise SystemExit(
            "The display image recipe isn't included in this installation; "
            "use a published display image (setting display_image)."
        )
    sif = str(Path(args.sif).resolve()) if args.sif else None
    argv, choice = build_display_command(detect(), settings, ctx, args.platform, sif)
    for m in choice.messages:
        print(f"» {m}", file=sys.stderr)
    for w in choice.warnings:
        print(f"⚠ {w}", file=sys.stderr)
    if choice.cross and not args.yes and sys.stdin.isatty():
        if not _confirm("\nBuild for another processor type anyway?"):
            return 2
    print("+ " + " ".join(argv), file=sys.stderr)
    # The Apptainer recipe names its files relative to its own folder.
    code = subprocess.call(argv, cwd=ctx if sif else None)
    if sif and code == 0:
        note = display.write_sif_note(Path(sif), ctx)
        print(f"» If you move the image, move {note.name} with it: it says which version it is.")
    return code


def cmd_fetch(args, catalog, settings):
    unknown = [n for n in args.tools if n not in catalog]
    if unknown:
        raise SystemExit(f"Unknown tool '{unknown[0]}'. See `biolaunch list`.")
    store = fetch.store_dir(settings)
    everything = fetch.wanted(catalog.values(), store)
    items = fetch.wanted([catalog[n] for n in args.tools], store) if args.tools else everything
    # Flushed, so messages stay in order with Apptainer's own output in a log file.
    say = functools.partial(print, flush=True)
    say(f"Store: {store}")
    if args.dry_run:
        for i in items:
            print(f"{'✓ there  ' if i.present else '· missing'} {i.title}: {i.dest.name}")
        return 0
    facts = detect()
    try:
        ok = args.tools or fetch.fetch_display(facts, settings, say)
        failed = fetch.fetch(items, facts, settings, args.refresh, say)
    except fetch.FetchError as e:
        raise SystemExit(str(e)) from None
    if old := fetch.leftovers(everything, store, settings.display_sif):
        print("\nNot used by the current tools. Delete them once nobody has them open:")
        for f in old:
            print(f"  {f}  ({paths.human_bytes(f.stat().st_size)})")
    return 1 if failed or not ok else 0


def cmd_admin(args, catalog, settings):
    if args.action == "setup":
        print(admin.SETUP_STEPS)
        return 0
    if not admin.is_admin():
        raise SystemExit("Admin mode needs administrator rights: run `sudo biolaunch admin …`.")
    sessions = admin.list_all(settings.registry_dir)
    if args.action == "list":
        if args.json:
            print(json.dumps([asdict(s) for s in sessions], default=str))
            return 0
        if not sessions:
            print("No biolaunch sessions on this computer.")
        for s in sessions:
            mem = paths.human_bytes(s.mem_used) if s.mem_used else "–"
            print(
                f"{s.id:<34} {s.user:<12} {s.tool:<22} {s.runtime:<9} {mem:>9}  "
                f"found via {','.join(s.sources)}"
            )
        return 0
    chosen = [
        s
        for s in sessions
        if (args.target == "all" or s.id == args.target or s.user == args.target)
    ]
    if not chosen:
        print("No matching session (give a session id, a user name, or 'all').")
        return 1
    for s in chosen:
        for line in admin.stop(s, force=args.action == "kill"):
            print(f"{s.id}: {line}")
    return 0


def cmd_biocontainers(args, catalog, settings):
    from . import biocontainers as bc

    try:
        if args.action == "search":
            for t in bc.search(args.term):
                print(f"{t['name']:<28} {t['description'][:70]}")
            return 0
        c = bc.resolve(args.term)
        if args.action == "info":
            print(
                f"tool:     {c.tool}\ntag:      {c.tag}\ndocker:   {c.docker}\n"
                f"apptainer: {c.sif_url}\ncvmfs:    {c.cvmfs_path}"
                f"{' (mounted here)' if c.cvmfs_present else ''}"
            )
            return 0
        key = bc.add_to_catalog(c, args.name)
        print(
            f"Added '{key}' ({c.docker}) to {bc.user_catalog_file()}.\n"
            f"It is a command-line tool: run it with\n"
            f"  biolaunch run {key} --ro DATA --work RESULTS -- {c.tool} --help"
        )
        return 0
    except bc.BioContainersError as e:
        raise SystemExit(str(e)) from None


def cmd_export(args, catalog, settings):
    from .nextflow import export_config

    tools = [catalog[n] for n in args.tools] if args.tools else list(catalog.values())
    text = export_config(tools, settings)
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"wrote {args.output}")
    else:
        print(text)
    return 0


def cmd_gui(args, catalog, settings):
    try:
        from .gui.app import main as gui_main
    except ImportError as e:
        raise SystemExit(
            f"The desktop app needs PySide6: install biolaunch[gui] (or use the installer). ({e})"
        ) from None
    return gui_main()


# --------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="biolaunch", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--version", action="version", version=f"biolaunch {__version__}")
    p.add_argument("--catalog", type=Path, help="extra catalogue file")
    sub = p.add_subparsers(dest="cmd")

    sub.add_parser("gui", help="open the desktop app (the default)")
    sub.add_parser("list", help="list the tools")
    d = sub.add_parser("doctor", help="check this computer and explain how to fix problems")
    d.add_argument("tool", nargs="?")
    d.add_argument("--json", action="store_true")
    d.add_argument("--offline", action="store_true", help="skip the network check")

    r = sub.add_parser(
        "run",
        help="start a tool",
        epilog="Anything after a bare `--` is the command to run in the container.",
    )
    r.add_argument("tool", nargs="?")
    src = r.add_mutually_exclusive_group()
    src.add_argument("--config", metavar="FILE", help="launch from a saved launch record")
    src.add_argument("--last", action="store_true", help="same as the last launch (of TOOL)")
    src.add_argument("--favourite", metavar="NAME", help="launch a Quick Access favourite")
    r.add_argument(
        "--latest",
        action="store_true",
        help="with --config/--last: use the current catalogue version, not the exact recorded one",
    )
    r.add_argument(
        "--tag",
        metavar="TAG",
        help="which version of the tool to run (see `biolaunch list`; default: the "
        "recommended one, marked ★)",
    )
    r.add_argument("--mode", choices=["auto", "ask", *MODES])
    r.add_argument("--runtime", choices=["auto", "docker", "podman", "apptainer"])
    r.add_argument(
        "--ro",
        "--data",
        action="append",
        metavar="DIR[=NAME]",
        help="share a folder read-only, at /data/NAME (repeatable)",
    )
    r.add_argument(
        "--rw",
        action="append",
        metavar="DIR[=NAME]",
        help="share a folder read-write (the tool can change and delete files)",
    )
    r.add_argument(
        "--work",
        metavar="DIR",
        help="results folder, read-write at /work "
        "(default: the current folder, unless that's your home folder)",
    )
    r.add_argument("--gpu", choices=["auto", "on", "off"])
    r.add_argument(
        "--platform",
        metavar="auto|linux/amd64|linux/arm64",
        help="advanced: which build of the image to run (default auto: this computer's own "
        "processor type when there is one; others run under emulation, more slowly)",
    )
    r.add_argument("--memory", help="memory limit, e.g. 32g")
    r.add_argument("--cpus", help="processor limit, e.g. 8")
    r.add_argument("--detach", action="store_true", help="keep running after this command ends")
    r.add_argument("--yes", action="store_true", help="agree to folder warnings that need it")
    r.add_argument("--public", action="store_true")
    r.add_argument("--ssl-cert")
    r.add_argument("--ssl-key")
    r.add_argument("--no-browser", action="store_true")
    r.add_argument("--dry-run", action="store_true", help="show the commands; run nothing")
    r.add_argument("--supervised", action="store_true", help=argparse.SUPPRESS)
    r.add_argument("--session-id", help=argparse.SUPPRESS)

    s = sub.add_parser("sessions", help="what's running")
    s.add_argument("--all", action="store_true", help="include finished sessions")
    st = sub.add_parser("stop", help="stop a session (saves and closes; --force to kill)")
    st.add_argument("session", help="session id, or 'all'")
    st.add_argument("--force", action="store_true")
    o = sub.add_parser("open", help="open a session in the browser again")
    o.add_argument("session")
    sts = sub.add_parser("stats", help="resource use of the computer and your sessions")
    sts.add_argument("--all", action="store_true")

    h = sub.add_parser("history", help="past launches (launch records)")
    h.add_argument("--tool")
    h.add_argument("--limit", type=int, default=20)
    f = sub.add_parser("favourites", help="Quick Access favourites")
    f.add_argument("action", nargs="?", choices=["list", "add", "remove"], default="list")
    f.add_argument("name", nargs="?", default="")
    f.add_argument("--config", help="launch record to save (default: the last launch)")

    sg = sub.add_parser("storage", help="disk space used, and clean-up")
    sg.add_argument("--clean", nargs="*", metavar="ITEM", help="clean (all, or the named items)")
    sg.add_argument("--yes", action="store_true")

    e = sub.add_parser("engine", help="start/stop/status of the container engine")
    e.add_argument("action", choices=["status", "start", "stop"])
    e.add_argument("name", nargs="?")

    pn = sub.add_parser("pin", help="look up the exact digest of a tool's image")
    pn.add_argument("tool")
    pn.add_argument("--tag", help="look up another tag of the tool's image, e.g. a new version")
    b = sub.add_parser("build-display", help="build the shared display image")
    b.add_argument("--sif", help="build an Apptainer SIF at this path instead")
    b.add_argument(
        "--platform",
        action="append",
        metavar="linux/ARCH[,…]",
        help="advanced: processor types to build for, e.g. linux/amd64,linux/arm64 "
        "(default: this computer's own, detected automatically)",
    )
    b.add_argument("--yes", action="store_true", help="don't ask before a cross-platform build")

    ft = sub.add_parser("fetch", help="download tools ahead of time, e.g. for a group (Apptainer)")
    ft.add_argument("tools", nargs="*", help="tools to download (default: all, and the display)")
    ft.add_argument("--refresh", action="store_true", help="download again what's already there")
    ft.add_argument("--dry-run", action="store_true", help="show what's missing; download nothing")

    bcp = sub.add_parser("biocontainers", help="find and add BioContainers tools")
    bcp.add_argument("action", choices=["search", "info", "add"])
    bcp.add_argument("term", help="search text, or TOOL[:VERSION--BUILD] for info/add")
    bcp.add_argument("--name", help="catalogue name (default bc-TOOL)")

    ex = sub.add_parser("export", help="export the catalogue for workflow managers")
    ex.add_argument("format", choices=["nextflow"])
    ex.add_argument("tools", nargs="*", help="tools to include (default: all)")
    ex.add_argument("-o", "--output", help="file to write (default: print)")

    a = sub.add_parser("admin", help="administrator mode (needs sudo)")
    a.add_argument("action", choices=["list", "stop", "kill", "setup"])
    a.add_argument("target", nargs="?", default="", help="session id, user name, or 'all'")
    a.add_argument("--json", action="store_true")
    return p


def main(argv: list[str] | None = None) -> int:
    """Entry point of the ``biolaunch`` command."""
    restore_host_libraries()
    argv = list(sys.argv[1:] if argv is None else argv)
    command: list[str] = []
    if "--" in argv:  # everything after a bare `--` belongs to the container
        i = argv.index("--")
        argv, command = argv[:i], argv[i + 1 :]
    p = build_parser()
    args = p.parse_args(argv)
    args.command = command
    if not args.cmd:
        args.cmd = "gui"
    catalog = load_catalog(args.catalog)
    settings = load_settings()
    if args.cmd == "doctor" and args.tool and args.tool not in catalog:
        raise SystemExit(f"Unknown tool '{args.tool}'.")
    handler = {
        "gui": cmd_gui,
        "list": cmd_list,
        "doctor": cmd_doctor,
        "run": cmd_run,
        "sessions": cmd_sessions,
        "stop": cmd_stop,
        "open": cmd_open,
        "stats": cmd_stats,
        "history": cmd_history,
        "favourites": cmd_favourites,
        "storage": cmd_storage,
        "engine": cmd_engine,
        "pin": cmd_pin,
        "build-display": cmd_build_display,
        "fetch": cmd_fetch,
        "admin": cmd_admin,
        "biocontainers": cmd_biocontainers,
        "export": cmd_export,
    }[args.cmd]
    try:
        return handler(args, catalog, settings) or 0
    except LaunchBlocked as e:
        print(e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
