"""Turn a launch configuration into a concrete, hardened plan of commands.

The planner decides *what* runs; [`biolaunch.launcher`][biolaunch.launcher] runs it. Planning
has no side effects beyond creating the session's private folder, so it is
also used for ``--dry-run`` and by the GUI's "Preview commands" button.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from . import catalog, display, download, licences, paths, resources
from .arch import AMD64, PlatformChoice, choose_platform
from .binds import WORK_TARGET, Bind
from .catalog import Settings, Tool
from .detect import HostFacts, hidden_window
from .records import LaunchConfig
from .runtimes import renderer_for
from .runtimes.oci import CONTAINER_HOME
from .session import Session, free_port
from .spec import ContainerSpec, Mount, Plan, Port

XPRA_CONTAINER_PORT = 14500
JUPYTER_CONTAINER_PORT = 8888
ADDON_MOUNT = "/opt/biolaunch-addon"
X11_DIR = "/tmp/.X11-unix"
CTL = "/run/biolaunch"
LABEL_SESSION = "org.biolaunch.session"


@dataclass
class RunFlags:
    """How to run, as opposed to what to run (not part of the launch record)."""

    detach: bool = False
    public: bool = False
    ssl_cert: str | None = None
    ssl_key: str | None = None
    open_browser: bool = True


class PlanError(RuntimeError):
    """The launch can't go ahead; the message says why in plain language."""


def _display_num(display: str) -> str:
    """``':1'``, ``'unix:1.0'`` → ``':1'``."""
    return ":" + display.rpartition(":")[2].split(".")[0]


def wait_until(pred, timeout: float, what: str):
    """Poll ``pred`` until it returns something truthy.

    Raises [`PlanError`][biolaunch.planner.PlanError] if ``timeout`` passes first.
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if v := pred():
            return v
        time.sleep(0.25)
    raise PlanError(f"Timed out after {timeout:.0f} s waiting for {what}")


def default_work_folder() -> Path:
    """The current folder, unless that's the home folder or a drive root."""
    p = Path.cwd().resolve()
    if p == Path.home().resolve() or p == Path(p.anchor):
        return Path.home() / "biolaunch-work"
    return p


def ensure_work_bind(binds: list[Bind]) -> tuple[list[Bind], str | None]:
    """Make sure there is exactly one read-write work folder at ``/work``.

    Returns the binds and a warning to show, if a default was chosen.
    """
    if any(b.role == "work" for b in binds):
        return binds, None
    work = default_work_folder()
    work.mkdir(parents=True, exist_ok=True)
    msg = f"Results folder (/work): {work}. Choose another in the launch window or with --work."
    return [*binds, Bind(str(work), WORK_TARGET, "rw", role="work")], msg


class Planner:
    """Build the ``Plan`` for one session."""

    def __init__(
        self,
        tool: Tool,
        facts: HostFacts,
        settings: Settings,
        session: Session,
        cfg: LaunchConfig,
        flags: RunFlags | None = None,
    ):
        self.t, self.f, self.s, self.sess, self.cfg = tool, facts, settings, session, cfg
        self.o = flags or RunFlags()
        self.rt_name = session.runtime
        self.r = renderer_for(self.rt_name, facts)
        self.apptainer = self.rt_name == "apptainer"
        self.vm = facts.runtimes[self.rt_name].desktop_vm
        self.plan = Plan()
        requested = cfg.platform or "auto"
        exact_platform = requested == "auto" and cfg.exact and cfg.image_digest
        if exact_platform and cfg.image_platform:
            # One digest can name builds for several processor types; "exactly the same
            # container" means the same build, even if that needs emulation here.
            requested = cfg.image_platform
        self.choice: PlatformChoice = choose_platform(
            tool.title, tool.platforms, facts, facts.runtimes[self.rt_name], requested
        )
        if exact_platform and cfg.image_platform and not self.choice.native:
            self.plan.warnings.append(
                f"Repeating the recorded launch exactly, so the same {cfg.image_platform} "
                f"build runs. Untick 'exactly the same container version' (or use --latest) "
                f"to use this computer's own build instead."
            )
        self.plan.platform, self.plan.emulated = self.choice.platform, not self.choice.native
        self.plan.warnings += self.choice.warnings
        self.ctx: dict[str, str] = {}
        self._images: dict[str, tuple[str, str | None]] = {}
        self.ctl = paths.secure_dir(session.path / "ctl")  # display sidecar only
        self.x11 = paths.secure_dir(session.path / "x11")  # shared with the app
        self.labels = {
            LABEL_SESSION: session.id,
            "org.biolaunch.tool": tool.name,
            "org.biolaunch.user": facts.user,
        }
        self._late_render = None

    # ------------------------------------------------------------------
    def name(self, role: str) -> str:
        return f"bl-{self.sess.id}-{role}"

    def gpu_wanted(self) -> bool:
        choice = self.cfg.gpu
        if choice == "off" or self.t.gpu == "none":
            return False
        if not self.choice.native:
            if choice == "on":
                self.plan.warnings.append(
                    "The GPU can't be used while the tool runs under emulation: running without it."
                )
            return False
        if choice == "on":
            return True
        if not self.f.nvidia_gpu:
            if self.t.gpu in ("recommended", "required"):
                self.plan.warnings.append(
                    f"No NVIDIA graphics card found: {self.t.title}'s GPU features "
                    f"{'will not work' if self.t.gpu == 'required' else 'may fail or be slow'}."
                )
            return False
        if not self.f.runtimes[self.rt_name].gpu_runtime and not self.apptainer:
            self.plan.warnings.append(
                "An NVIDIA GPU is present but the container engine isn't set up to use it "
                "(NVIDIA Container Toolkit). Running without GPU. See Troubleshooting → GPU."
            )
            return False
        return True

    def user_mounts(self) -> list[Mount]:
        return [
            Mount(str(Path(b.host).resolve()), b.target, ro=b.read_only) for b in self.cfg.binds
        ]

    def tool_home(self) -> str:
        p = Path(self.s.homes_dir) / self.t.name
        p.mkdir(parents=True, exist_ok=True, mode=0o700)
        return str(p)

    def platform_key(self, key: str) -> str:
        """A cache key per processor type, so one shared store serves mixed clusters.

        Intel/AMD keeps the plain key, so caches made before ARM support stay valid.
        """
        return key if self.choice.arch == AMD64 else f"{key}_{self.choice.arch}"

    def image_for(self, tool: Tool) -> tuple[str, str | None]:
        """``(OCI reference, SIF path or None)``, prepared once per plan."""
        if tool.name not in self._images:
            self._images[tool.name] = self._image_for(tool)
        return self._images[tool.name]

    def _ref(self, tool: Tool) -> str:
        if self.cfg.exact and self.cfg.image_digest:
            return f"{tool.repository}@{self.cfg.image_digest}"
        return tool.ref

    def _image_for(self, tool: Tool) -> tuple[str, str | None]:
        ref = self._ref(tool)
        if not self.apptainer:
            return ref, None
        key = tool.cache_key
        if self.cfg.exact and self.cfg.image_digest:
            key = f"{tool.name}_{self.cfg.image_digest.split(':')[-1][:16]}"
        key = self.platform_key(key)
        # Ready-made SIFs (BioContainers depot, CVMFS, our CI) are Intel/AMD builds.
        prebuilt_ok = self.choice.arch == AMD64
        for store in filter(None, [self.s.sif_store, self.s.user_sif_store]):
            cand = Path(store) / f"{key}.sif"
            if cand.is_file():
                return ref, str(cand)
        exact = self.cfg.exact and self.cfg.image_digest
        if prebuilt_ok and tool.cvmfs_path and Path(tool.cvmfs_path).is_file() and not exact:
            return ref, tool.cvmfs_path  # BioContainers on CVMFS: no download, no conversion
        dest = Path(self.s.user_sif_store) / f"{key}.sif"
        source = tool.sif_url if tool.sif_url and not exact and prebuilt_ok else None
        argv_for = (
            (lambda tmp: [self.r.exe, "pull", tmp, source])
            if source
            else (
                lambda tmp: self.r.pull(ref, tmp, self.choice.arch if self.choice.forced else None)
            )
        )

        def pull():
            from .storage import require_space

            dest.parent.mkdir(parents=True, exist_ok=True)
            require_space(dest.parent, self.s.min_free_gb, "converting the container image")
            env = dict(os.environ)
            if self.s.apptainer_cachedir:  # keep the multi-GB layer cache off small home quotas
                env["APPTAINER_CACHEDIR"] = self.s.apptainer_cachedir
            with paths.file_lock(dest.with_suffix(".lock")):
                if dest.is_file():  # someone else finished it while we waited
                    return
                tmp = dest.with_suffix(f".{os.getpid()}.tmp")
                sizes = None if source else download.layer_sizes(ref, self.choice.platform)
                total = sum(sizes.values()) if sizes else None
                reporter = self._reporter()
                reporter.start(total)
                download.run_with_ticks(
                    argv_for(str(tmp)), lambda: reporter.update(None, total), env=env
                )
                os.replace(tmp, dest)  # nobody ever sees a half-written SIF
                reporter.finish()

        self.plan.add(
            "prepare",
            (
                f"download the ready-made Apptainer image (first time only) → {dest}"
                if source
                else f"download and convert the container (first time only) → {dest}"
            ),
            fn=pull,
            timeout=3600,
        )
        return ref, str(dest)

    def _reporter(self) -> download.Reporter:
        from .launcher import say

        return download.Reporter(self.t.title, self.sess.save, say)

    def _ensure_image(self, ref: str) -> None:
        # `run` would download a missing image itself, silently: pull it first so
        # the person sees the progress of what can be a long first download.
        from .launcher import say

        download.ensure_image(
            self.r,
            self.rt_name,
            self.vm,
            ref,
            self.choice.platform,
            self.choice.platform if self.choice.forced else None,
            self._reporter(),
            say,
        )

    def verify_signature(self) -> None:
        if not self.t.pinned and not (self.cfg.exact and self.cfg.image_digest):
            msg = (
                f"{self.t.title} isn't pinned to an exact container version, so it may "
                f"change between launches (the launch record still notes what ran)."
            )
            if self.s.require_pinned:
                raise PlanError(msg + " Your site requires pinned versions.")
            self.plan.warnings.append(msg)
        if self.t.cosign_key:
            if not shutil.which("cosign"):
                raise PlanError("This tool must be signature-checked but `cosign` isn't installed.")
            self.plan.add(
                "prepare",
                "check the container's signature",
                argv=["cosign", "verify", "--key", self.t.cosign_key, self.t.ref],
            )

    def base_app(self, command: list[str] | None) -> ContainerSpec:
        ref, sif = self.image_for(self.t)
        return ContainerSpec(
            name=self.name("app"),
            role="app",
            image=ref,
            sif=sif,
            platform=self.choice.platform if self.choice.forced else None,
            entrypoint=self.t.entrypoint,
            command=command,
            mounts=self.user_mounts(),
            network=self.t.network,
            gpu=self.gpu_wanted(),
            readonly_rootfs=self.t.readonly_rootfs,
            shm_size=self.t.shm_size,
            memory=self.cfg.memory,
            cpus=self.cfg.cpus,
            workdir=WORK_TARGET,
            home=self.tool_home(),
            tmp=self.sess.make_tmp() if self.apptainer else None,
            detach=self.o.detach,
            labels=dict(self.labels),
            env={
                "QT_X11_NO_MITSHM": "1",  # the app shares no memory segment with the X server
                "USER": self.f.user,
                "LOGNAME": self.f.user,  # the UID may lack a passwd entry
                "XDG_RUNTIME_DIR": "/tmp/xdg-runtime",
                "BIOLAUNCH_SESSION": self.sess.id,
                **(self.java_env() if self.t.gui == "java" else {}),
                **self.licence_env(),
            },
        )

    def licence_env(self) -> dict[str, str]:
        """Tell the container the person accepted its licence, only if they really did."""
        lic = self.t.licence
        return {lic.agree_env: "yes"} if lic and licences.is_accepted(lic) else {}

    def java_env(self) -> dict[str, str]:
        """Environment that Java GUI tools need to run in the hardened container.

        Java takes its home folder from the user database (``/root`` or none), not
        from ``$HOME``, so on the read-only root it can't save settings and some
        tools (IMOD's etomo) stop at start-up.

        Java started without ``-Xmx`` may use only a quarter of the container's
        memory, so a Fiji given 32 GB would get 8 GB. ``MaxRAMPercentage`` raises
        that to three quarters, the share Fiji's own launcher picks. A launcher
        that passes ``-Xmx`` still wins: the command line overrides this variable.

        The value is written ``75.0`` because Java 8, which Fiji bundles, rejects a
        whole number for this setting and then refuses to start. Java 8 builds older
        than 8u191 don't know the setting at all; ``IgnoreUnrecognizedVMOptions``
        lets them start with their default instead.

        ``_JAVA_AWT_WM_NONREPARENTING`` is for desktops that draw no frame around
        windows (some tiling window managers). On any other desktop it makes Java
        lose track of where its window is, so menus and the mouse pointer are out of
        step. It is therefore passed on only when the user has set it, and only when
        the tool's windows open directly on the user's own desktop (X11).
        """
        env = {
            "JAVA_TOOL_OPTIONS": (
                f"-Duser.home={CONTAINER_HOME}"
                " -XX:+IgnoreUnrecognizedVMOptions -XX:MaxRAMPercentage=75.0"
            ),
        }
        no_frames = os.environ.get("_JAVA_AWT_WM_NONREPARENTING")
        if self.sess.mode == "x11" and no_frames:
            env["_JAVA_AWT_WM_NONREPARENTING"] = no_frames
        return env

    def memory_warnings(self) -> list[str]:
        """Warn when the tool will get less memory than the catalogue says it needs.

        The limit is the smallest of the container engine's virtual machine (Docker
        Desktop, the Podman machine) and the memory limit set for this launch.
        Without either, the tool can use all of the computer's memory.
        """
        need = self.t.min_memory_gb * 1e9
        rt = self.f.runtimes[self.rt_name]
        limits: list[tuple[float, str]] = []
        if rt.desktop_vm and rt.vm_memory:
            limits.append((rt.vm_memory, "vm"))
        set_limit = _memory_bytes(self.s.memory or self.cfg.memory)
        if set_limit:
            limits.append((set_limit, "limit"))
        if not limits:
            return []
        have, why = min(limits)
        if have >= need:
            return []
        msg = (
            f"{self.t.title} will have only {paths.human_bytes(have)} of memory; it needs "
            f"at least {paths.human_bytes(need)}, so big volumes may not open."
        )
        if why == "vm":
            return [
                msg + " Give the container engine more memory: Podman Desktop: Settings → "
                "Resources → edit the machine's memory. Docker Desktop: Settings → Resources "
                "→ Memory limit."
            ]
        return [msg + " Raise the memory limit under More options (or --memory)."]

    def runargs(self) -> dict:
        return {"pids_limit": self.s.pids_limit, "memory": self.s.memory, "cpus": self.s.cpus}

    def add_app(self, spec: ContainerSpec, render=None) -> None:
        self.sess.containers.append(spec.name)
        self.plan.add(
            "app",
            f"start {self.t.title}",
            argv_fn=render or (lambda: self.r.run(spec, **self.runargs())),
            spec=spec,
        )
        if spec.detach:
            self.plan.add("cleanup", "stop the tool", argv=self.r.stop(spec.name))

    # ------------------------------------------------------------------
    def bind_addr(self) -> str:
        if self.o.public:
            if not self.s.allow_public:
                raise PlanError(
                    "Your site doesn't allow sessions on public network addresses. "
                    "Use the SSH tunnel shown instead."
                )
            if not (self.o.ssl_cert and self.o.ssl_key):
                raise PlanError("--public needs --ssl-cert and --ssl-key (encryption is required)")
            return "0.0.0.0"
        return "127.0.0.1"

    def tunnel_hint(self, port: int, *, remote_socket: str | None = None) -> str:
        target = remote_socket or f"127.0.0.1:{port}"
        jump = f" -J {self.s.ssh_jump_host}" if self.s.ssh_jump_host and self.f.scheduler else ""
        return (
            f"On YOUR computer, open a terminal and run:\n"
            f"    ssh -N -L {port}:{target}{jump} {self.f.user}@{self.f.hostname}\n"
            f"  Leave it running. Closing it disconnects you; the session keeps running."
        )

    # ==================================================================
    # display sidecar (Xvfb + Xpra): one shared image for every tool
    # ==================================================================
    def display_sidecar(self, *, html: bool, unix_socket: bool) -> tuple[int | None, str]:
        password = self.sess.secret("xpra")
        pw_file = self.ctl / "xpra.password"
        if not pw_file.exists():
            paths.write_private(pw_file, password)
        env = {
            "BL_HTML": "on" if html else "off",
            "BL_STATE": CTL,
            "BL_PASSWORD_FILE": f"{CTL}/xpra.password",
            "XAUTHORITY": f"{X11_DIR}/Xauthority",
            "HOME": "/tmp/xpra-home",
            "XDG_RUNTIME_DIR": "/tmp/xdg-runtime",
            "USER": self.f.user,
            "LOGNAME": self.f.user,
            "BL_DISPLAY": "auto" if self.apptainer else ":100",
        }
        port = None
        ports: list[Port] = []
        if unix_socket:
            env["BL_UNIX_SOCKET"] = f"{CTL}/xpra.sock"
        else:
            port = free_port()
            self.sess.ports["xpra"] = port
            if self.apptainer:  # shares the computer's network
                env["BL_TCP"] = f"{self.bind_addr()}:{port}"
            else:
                env["BL_TCP"] = f"0.0.0.0:{XPRA_CONTAINER_PORT}"
                ports.append(Port(self.bind_addr(), port, XPRA_CONTAINER_PORT))
        mounts = [Mount(str(self.ctl), CTL)]
        if self.o.ssl_cert:
            mounts += [
                Mount(self.o.ssl_cert, "/run/biolaunch-tls/cert.pem", ro=True),
                Mount(self.o.ssl_key, "/run/biolaunch-tls/key.pem", ro=True),
            ]
            env["BL_SSL_CERT"] = "/run/biolaunch-tls/cert.pem"
            env["BL_SSL_KEY"] = "/run/biolaunch-tls/key.pem"
        if self.vm:
            # Docker Desktop / Podman machine: sockets can't cross into the VM's file
            # share, so the X socket lives in a per-session in-memory volume in the VM.
            vol = f"bl-{self.sess.id}-x11"
            self.plan.add(
                "prepare",
                "create the private display volume",
                argv=self.r.volume_create(
                    vol,
                    {"type": "tmpfs", "device": "tmpfs", "o": "size=64m,mode=1777"},
                    self.labels,
                ),
            )
            self.plan.add("cleanup", "remove the display volume", argv=self.r.volume_rm(vol))
            self.x11_mount = Mount(vol, X11_DIR, kind="volume")
        else:
            self.x11_mount = Mount(str(self.x11), X11_DIR)
        mounts.append(self.x11_mount)

        ref, sif = self.s.display_image, self.s.display_sif
        if self.apptainer and not sif:
            raise PlanError(
                "Apptainer needs the display SIF: your administrator sets "
                f"`display_sif:` in {catalog.SITE_DIR / 'site.yaml'} (see the admin guide)."
            )
        if not self.apptainer:
            self.plan.add(
                "prepare",
                "check the display image is up to date (a build, when needed, takes minutes)",
                fn=lambda: self._ensure_display_image(ref),
                timeout=1800,
            )
        spec = ContainerSpec(
            name=self.name("display"),
            role="display",
            image=ref,
            sif=sif,
            env=env,
            mounts=mounts,
            ports=ports,
            network=bool(ports),
            readonly_rootfs=True,
            shm_size="512m",
            detach=True,
            labels=dict(self.labels),
        )
        self.sess.containers.append(spec.name)
        self.plan.add(
            "start",
            "start the virtual display (Xpra)",
            argv=self.r.run(spec, **self.runargs()),
            spec=spec,
        )
        self.plan.add("cleanup", "stop the virtual display", argv=self.r.stop(spec.name, 5))
        self.plan.add("wait", "wait for the virtual display", fn=self._wait_display, timeout=60)
        return port, password

    def _ensure_display_image(self, ref: str) -> None:
        # Only the default image is biolaunch's to build; another localhost image
        # is the administrator's own, built their way.
        ctx = display.recipe_dir() if ref == display.MANAGED_IMAGE else None
        have = subprocess.run(
            display.labels_command(self.r.exe, ref),
            capture_output=True,
            text=True,
            **hidden_window(),
        )
        if have.returncode == 0:
            if ctx is None or display.is_current(have.stdout, ctx):
                return
        elif not ref.startswith("localhost/"):
            subprocess.run(self.r.pull(ref), check=True, **hidden_window())
            return
        elif ctx is None:
            raise PlanError(
                f"The display image {ref} hasn't been built yet. Run "
                f"`biolaunch build-display` once (or ask your administrator)."
            )
        argv, _ = display.build_command(self.f, self.s, ctx, exe=self.rt_name)
        built = subprocess.run(argv, capture_output=True, text=True, **hidden_window())
        if built.returncode != 0:
            tail = "\n".join((built.stderr or built.stdout or "").strip().splitlines()[-15:])
            raise PlanError(
                f"Couldn't build the display image {ref}. It needs an internet "
                f"connection the first time, and after biolaunch updates it.\n{tail}"
            )

    def _wait_display(self) -> str:
        # The sidecar writes ctl/display only once the X socket exists AND the cookie is
        # host-independent: one race-free readiness signal for every engine. If it gives
        # up, it writes ctl/display.failed instead, so we needn't wait for the timeout.
        f, failed = self.ctl / "display", self.ctl / "display.failed"

        def ready():
            if failed.is_file():
                raise PlanError(self._display_failure(failed.read_text().strip()))
            return f.is_file() and f.read_text().strip()

        try:
            disp = wait_until(ready, 60, "the virtual display")
        except PlanError as e:
            if "Timed out" in str(e):
                raise PlanError(self._display_failure(str(e))) from None
            raise
        self.ctx["display"] = disp
        return disp

    def _display_failure(self, reason: str) -> str:
        """The reason the display didn't start, with the end of its logs."""
        parts = [f"The virtual display didn't start: {reason}"]
        for name in ("display-start.log", "xpra.log"):
            tail = paths.tail_text(self.ctl / name, 25)
            if tail:
                parts.append(f"--- last lines of {self.ctl / name} ---\n{tail}")
        return "\n".join(parts)

    def attach_display(self, spec: ContainerSpec):
        """Connect the app to the sidecar's display. DISPLAY is filled in after the wait."""
        m = self.x11_mount
        spec.mounts.append(Mount(m.src, m.dst, ro=True, kind=m.kind))
        spec.env["XAUTHORITY"] = f"{X11_DIR}/Xauthority"

        def render(spec=spec):
            spec.env["DISPLAY"] = self.ctx.get("display", "<auto>" if self.apptainer else ":100")
            return self.r.run(spec, **self.runargs())

        return render

    # ==================================================================
    def build(self) -> Plan:
        """Build the plan for ``self.sess.mode``."""
        self.verify_signature()
        if self.f.uid == 0:
            self.plan.warnings.append(
                "biolaunch is running as root, so the tool would too. Run it as your normal user."
            )
        self.sess.binds = [b.to_dict() for b in self.cfg.binds]
        self.plan.warnings += self.memory_warnings()
        if not self.apptainer:
            ref, _ = self.image_for(self.t)
            self.plan.add(
                "prepare",
                "check the container image is on this computer",
                fn=lambda: self._ensure_image(ref),
                timeout=3600,
            )
        getattr(self, "mode_" + self.sess.mode.replace("-", "_"))()
        return self.plan

    def mode_x11(self) -> None:
        disp = _display_num(self.f.display or ":0")
        cookie = self.x11 / "Xauthority"

        def make_cookie():
            # Copy ONLY this display's cookie, with the host name wildcarded (family
            # ffff) so it works in the container. Never `xhost +`.
            if not self.f.host_xauth:
                return
            out = subprocess.run(
                ["xauth", "nlist", self.f.display or disp], capture_output=True, text=True
            )
            lines = [("ffff" + ln[4:]) for ln in out.stdout.splitlines() if ln.strip()]
            cookie.touch(mode=0o600)
            if lines:
                subprocess.run(
                    ["xauth", "-f", str(cookie), "nmerge", "-"],
                    input="\n".join(lines) + "\n",
                    text=True,
                    check=True,
                )

        self.plan.add(
            "prepare", "copy the display's access key for this session only", fn=make_cookie
        )
        if not self.f.host_xauth:
            self.plan.warnings.append(
                "xauth isn't installed, so the X server's own access rules "
                "apply (fine on WSL; elsewhere install xauth)."
            )
        spec = self.base_app(self.cfg.command or self.t.command)
        spec.mounts += [
            Mount(self.f.x11_socket_dir or X11_DIR, X11_DIR, ro=True),
            Mount(str(self.x11), "/run/biolaunch-x11", ro=True),
        ]
        spec.env.update({"DISPLAY": disp, "XAUTHORITY": "/run/biolaunch-x11/Xauthority"})
        spec.dri = True
        self.add_app(spec)

    def mode_xpra_seamless(self) -> None:
        use_socket = not self.vm
        port, _ = self.display_sidecar(html=False, unix_socket=use_socket)
        spec = self.base_app(self.cfg.command or self.t.command)
        self.add_app(spec, self.attach_display(spec))
        sock = self.ctl / "xpra.sock"
        if not self.f.remote and self.f.host_xpra:
            target = f"socket://{sock}" if use_socket else f"tcp://127.0.0.1:{port}/"
            argv = [
                "xpra",
                "attach",
                target,
                "--opengl=auto",
                "--notifications=no",
                f"--title=@title@ [{self.t.name}]",
            ]
            if not use_socket:
                argv.append(f"--password-file={self.ctl / 'xpra.password'}")
            self.plan.add(
                "wait",
                "wait for Xpra",
                fn=lambda: wait_until(lambda: sock.exists() if use_socket else True, 30, "Xpra"),
            )
            self.plan.add("host", "show the windows on this screen (Xpra client)", argv=argv)
            self.sess.endpoints["xpra"] = target
        else:
            lport = port or free_port()
            self.sess.endpoints["xpra"] = str(sock)
            self.plan.messages += [
                "Session running. To see its windows on your own computer:",
                self.tunnel_hint(lport, remote_socket=str(sock)),
                f"  then run:  xpra attach tcp://127.0.0.1:{lport}/",
            ]

    def mode_xpra_html5(self) -> None:
        port, password = self.display_sidecar(html=True, unix_socket=False)
        spec = self.base_app(self.cfg.command or self.t.command)
        self.add_app(spec, self.attach_display(spec))
        self._browser(
            "the tool", port, f"/index.html?password={password}&sharing=false&floating_menu=true"
        )

    def _browser(self, label: str, port: int, path: str) -> None:
        scheme = "https" if self.o.ssl_cert else "http"
        host = self.f.hostname if self.o.public else "127.0.0.1"
        url = f"{scheme}://{host}:{port}{path}"
        self.sess.endpoints[label] = f"{scheme}://{host}:{port}/"
        if not self.o.public:
            self.plan.wait_tcp = ("127.0.0.1", port)
        if self.f.remote and not self.o.public:
            self.plan.messages.append(self.tunnel_hint(port))
        self.plan.messages.append(
            f"Open {label} in your web browser:\n    {url}\n"
            "  (the link includes a one-off password; don't share it)"
        )
        self.plan.session_url = url
        if not self.f.remote and self.o.open_browser:
            self.plan.open_url = url

    def mode_jupyter(self) -> None:
        addon = self.ensure_jupyter_addon()
        token = self.sess.secret("jupyter")
        env_file = self.ctl / "app.env"
        if not env_file.exists():
            paths.write_private(env_file, f"JUPYTER_TOKEN={token}\n")
        xport = None
        if self.t.gui != "none":
            xport, xpw = self.display_sidecar(html=True, unix_socket=False)
        spec = self.base_app(None)
        spec.env_file = str(env_file)
        spec.mounts.append(Mount(str(addon), ADDON_MOUNT, ro=True))
        spec.env.update(
            {
                "PYTHONPATH": f"{ADDON_MOUNT}/site",
                "JUPYTER_PATH": f"{ADDON_MOUNT}/share/jupyter",
                "JUPYTER_CONFIG_DIR": "/home/biolaunch/.jupyter",
                "JUPYTER_RUNTIME_DIR": "/tmp/jupyter-runtime",
            }
        )
        py = "@python@"
        cmd = [py, "-m", "jupyterlab", "--no-browser", f"--ServerApp.root_dir={WORK_TARGET}"]
        use_sock = self.apptainer and self.f.shared_host and not self.o.public
        if use_sock:
            jdir = paths.secure_dir(self.sess.path / "jupyter")
            spec.mounts.append(Mount(str(jdir), "/run/biolaunch-jupyter"))
            cmd += [
                "--ServerApp.sock=/run/biolaunch-jupyter/jupyter.sock",
                "--ServerApp.sock_mode=0600",
            ]
            jport = free_port()
            self.sess.endpoints["jupyter"] = str(jdir / "jupyter.sock")
        else:
            jport = free_port(avoid={xport} if xport else None)
            if self.apptainer:
                cmd += [
                    f"--ServerApp.ip={self.bind_addr()}",
                    f"--ServerApp.port={jport}",
                    "--ServerApp.port_retries=0",
                ]
            else:
                # Traffic arrives through the engine's NAT, so Jupyter sees a non-local peer;
                # exposure is limited by publishing on 127.0.0.1 only (plus the token).
                cmd += [
                    "--ServerApp.ip=0.0.0.0",
                    f"--ServerApp.port={JUPYTER_CONTAINER_PORT}",
                    "--ServerApp.port_retries=0",
                    "--ServerApp.allow_remote_access=True",
                ]
                spec.ports.append(Port(self.bind_addr(), jport, JUPYTER_CONTAINER_PORT))
        if self.o.ssl_cert:
            spec.mounts += [
                Mount(self.o.ssl_cert, "/run/biolaunch-tls/cert.pem", ro=True),
                Mount(self.o.ssl_key, "/run/biolaunch-tls/key.pem", ro=True),
            ]
            cmd += [
                "--ServerApp.certfile=/run/biolaunch-tls/cert.pem",
                "--ServerApp.keyfile=/run/biolaunch-tls/key.pem",
            ]
        self.sess.ports["jupyter"] = jport
        spec.command = cmd

        def resolve_python(spec=spec):
            f = Path(addon) / "python"
            interp = f.read_text().strip() if f.is_file() else "python3"
            spec.command = [interp if c == py else c for c in spec.command]

        self.plan.add("prepare", "find the tool's Python", fn=resolve_python)
        if self.t.gui != "none":
            self.add_app(spec, self.attach_display(spec))
            self.plan.messages.append(
                "In a notebook, run `%gui qt` before `napari.Viewer()`: "
                "windows appear in the second (Xpra) browser tab."
            )
            self._browser("the tool's windows", xport, f"/index.html?password={xpw}&sharing=false")
        else:
            self.add_app(spec)
        if use_sock:
            self.plan.messages += [
                "JupyterLab listens on a private socket (no network port on this shared node).",
                self.tunnel_hint(jport, remote_socket=str(self.sess.path / "jupyter/jupyter.sock")),
                f"Then open:  http://127.0.0.1:{jport}/lab?token={token}",
            ]
            self.plan.session_url = f"http://127.0.0.1:{jport}/lab?token={token}"
        else:
            self.plan.open_url = None  # JupyterLab, not the Xpra tab, opens first
            self._browser("JupyterLab", jport, f"/lab?token={token}")

    def ensure_jupyter_addon(self) -> Path:
        """Install JupyterLab once per image version into a folder mounted read-only.

        No image is rebuilt and no layers are duplicated; works the same with
        every engine. A site-wide pre-built add-on folder is used if present.
        """
        key = self.platform_key(self.t.cache_key)  # compiled wheels differ per processor
        for root in filter(None, [self.s.addons_dir, self.s.user_addons_dir]):
            d = Path(root) / key / "jupyter"
            if (d / ".complete").is_file():
                return d
        d = Path(self.s.user_addons_dir) / key / "jupyter"
        if self.t.jupyter == "native":
            d.mkdir(parents=True, exist_ok=True)
            (d / ".complete").touch()
            return d
        candidates = "" if self.t.python == "auto" else self.t.python
        ref, sif = self.image_for(self.t)
        spec = ContainerSpec(
            name=self.name("addon"),
            role="helper",
            image=ref,
            sif=sif,
            platform=self.choice.platform if self.choice.forced else None,
            command=["sh", "-c", INSTALL_ADDON_SH, "biolaunch-addon", candidates, self.t.title],
            mounts=[Mount(str(d), ADDON_MOUNT)],
            network=True,
            env={"HOME": "/tmp", "PIP_NO_INPUT": "1"},
            tmp=self.sess.make_tmp() if self.apptainer else None,
        )

        def install():
            d.mkdir(parents=True, exist_ok=True)
            with paths.file_lock(d.parent / ".jupyter.lock"):
                if (d / ".complete").is_file():
                    return
                subprocess.run(self.r.run(spec, **self.runargs()), check=True)

        self.plan.add(
            "prepare",
            f"install JupyterLab for {self.t.title} (first time only)",
            fn=install,
            timeout=1800,
        )
        return d

    def mode_headless(self) -> None:
        cmd = (
            self.cfg.command
            or self.t.headless_command
            or (self.t.command if self.t.gui == "none" else None)
        )
        spec = self.base_app(cmd)
        spec.env.update({"QT_QPA_PLATFORM": "offscreen", "MPLBACKEND": "Agg"})
        self.add_app(spec)


# Runs INSIDE the tool image (as the user, read-only system disk) to fill the add-on folder.
INSTALL_ADDON_SH = r"""
set -eu
T=/opt/biolaunch-addon
PY=""
for c in "$1" python3 python; do
  [ -n "$c" ] || continue
  p=$(command -v "$c" 2>/dev/null) || continue
  if "$p" -c 'import sys; assert sys.version_info >= (3, 8)' 2>/dev/null; then
    PY=$p; break
  fi
done
[ -n "$PY" ] || { echo "biolaunch: no usable Python (3.8 or newer) in this image" >&2; exit 3; }
"$PY" -m pip --version >/dev/null 2>&1 || { echo "biolaunch: this image has no pip" >&2; exit 3; }
"$PY" -m pip install --quiet --no-cache-dir --disable-pip-version-check \
  --target "$T/site" 'jupyterlab>=4,<5'
# Use the image's own ipykernel if it has one, so the tool's packages are never shadowed.
if "$PY" -c 'import ipykernel' 2>/dev/null; then KPP=""; else KPP="$T/site"; fi
mkdir -p "$T/share/jupyter/kernels/tool"
cat > "$T/share/jupyter/kernels/tool/kernel.json" <<EOF
{"argv": ["$PY", "-m", "ipykernel_launcher", "-f", "{connection_file}"],
 "display_name": "$2", "language": "python", "env": {"PYTHONPATH": "$KPP"}}
EOF
printf '%s\n' "$PY" > "$T/python"
touch "$T/.complete"
"""


def _memory_bytes(text: str | None) -> int | None:
    """A container memory limit such as ``32g`` or ``512m`` in bytes (None if unset)."""
    if not text:
        return None
    t = text.strip().lower()
    if t.isdigit():
        return int(t)
    if t[-1] in "kmgt":
        t += "ib"  # Docker and Podman read 32g as 32 GiB
    return resources.parse_size(t)
