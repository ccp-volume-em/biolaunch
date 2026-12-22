"""Find out what this computer is and what it can run.

Every probe is quick, time-limited and changes nothing. Nothing here starts a
container, or contacts the network.
"""

from __future__ import annotations

import getpass
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

import psutil

PROBE_TIMEOUT = 10


def run_probe(argv: list[str], timeout: float = PROBE_TIMEOUT) -> str | None:
    """Run a read-only command; return its stdout, or None if it fails or hangs."""
    exe = shutil.which(argv[0])
    if not exe:
        return None
    try:
        out = subprocess.run(
            [exe, *argv[1:]],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            **hidden_window(),
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def hidden_window() -> dict:
    """Popen arguments that stop a console window flashing up on Windows."""
    if sys.platform.startswith("win"):
        return {"creationflags": 0x08000000}  # CREATE_NO_WINDOW
    return {}


def restore_host_libraries(environ=None) -> None:
    """Stop the packaged app's own libraries leaking into the programs it starts.

    The packaged Linux app (PyInstaller, AppImage) puts its bundled libraries
    first on ``LD_LIBRARY_PATH``. Children inherit that, so podman's helper
    ``conmon`` picked up the bundled, older GLib and died with
    ``undefined symbol: g_assertion_message_cmpint``. PyInstaller keeps the
    original value in ``LD_LIBRARY_PATH_ORIG``; put that back, or remove the
    variable when there was none. The app itself is unaffected: the dynamic
    loader reads the variable only when a process starts.

    Parameters
    ----------
    environ : MutableMapping, optional
        Environment to fix; defaults to ``os.environ``. Changed only when
        running as the packaged app.
    """
    if not getattr(sys, "frozen", False):
        return
    env = os.environ if environ is None else environ
    orig = env.pop("LD_LIBRARY_PATH_ORIG", None)
    if orig:
        env["LD_LIBRARY_PATH"] = orig
    else:
        env.pop("LD_LIBRARY_PATH", None)


@dataclass
class RuntimeInfo:
    """A container engine found on this computer."""

    name: str  # docker | podman | apptainer
    path: str
    version: str = ""
    installed: bool = True
    usable: bool = False  # engine answers (daemon/VM running)
    rootless: bool = False  # container root is not host root
    desktop_vm: bool = False  # containers run in a VM (Docker Desktop, podman machine)
    vm_memory: int | None = None  # bytes available to the engine (VM size)
    vm_cpus: int | None = None
    storage_root: str | None = None
    gpu_runtime: bool = False  # NVIDIA container toolkit / CDI configured
    notes: list[str] = field(default_factory=list)


@dataclass
class HostFacts:
    """Everything the decision engine and the safety checks need to know."""

    os: str  # linux | darwin | windows
    arch: str  # x86_64 | arm64
    hostname: str
    user: str
    uid: int | None
    gid: int | None
    memory: int = 0
    cpus: int = 1
    wsl: bool = False
    wslg: bool = False
    display: str | None = None
    display_local: bool = False
    display_ssh_forwarded: bool = False
    x11_socket_dir: str | None = None
    wayland: bool = False
    ssh_session: bool = False
    scheduler: str | None = None
    job_id: str | None = None
    hpc_login_node: bool = False
    cloud: str | None = None
    shared_host: bool = False
    interactive: bool = False
    host_xpra: str | None = None
    host_xauth: bool = False
    nvidia_gpu: bool = False
    dri: bool = False
    selinux: bool = False
    binfmt: list[str] = field(default_factory=list)  # Linux emulators, e.g. qemu-x86_64
    runtimes: dict[str, RuntimeInfo] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)

    @property
    def remote(self) -> bool:
        """The person is probably not sitting at this computer."""
        return (
            self.ssh_session
            or self.scheduler is not None
            or (self.cloud is not None and not self.display_local)
        )


def _os_name() -> tuple[str, bool, bool]:
    system = platform.system().lower()
    if system.startswith(("cygwin", "msys")):
        system = "windows"
    wsl = wslg = False
    if system == "linux":
        try:
            rel = Path("/proc/sys/kernel/osrelease").read_text().lower()
            wsl = "microsoft" in rel or "wsl" in rel
        except OSError:
            pass
        wslg = wsl and Path("/mnt/wslg").is_dir()
    return system, wsl, wslg


def intel_app_on_apple_silicon(probe=run_probe) -> bool:
    """Is this the Intel build of biolaunch, translated by Rosetta on an Apple Silicon Mac?

    ``platform.machine()`` then says ``x86_64``, but the containers run on the real
    processor. An Intel Mac doesn't have this setting at all.
    """
    return probe(["/usr/sbin/sysctl", "-n", "hw.optional.arm64"]) == "1"


def _arch() -> str:
    m = platform.machine().lower()
    if m in ("arm64", "aarch64"):
        return "arm64"
    if m in ("x86_64", "amd64"):
        translated = sys.platform == "darwin" and intel_app_on_apple_silicon()
        return "arm64" if translated else "x86_64"
    return m


def _binfmt() -> list[str]:
    """Names of the emulators registered with the Linux kernel (binfmt_misc).

    An x86-64 emulator here (``qemu-x86_64``, ``rosetta``) lets an ARM computer run
    Intel/AMD images, and vice versa.
    """
    root = Path("/proc/sys/fs/binfmt_misc")
    try:
        names = sorted(p.name for p in root.iterdir() if p.name not in ("register", "status"))
    except OSError:
        return []
    enabled = []
    for n in names:
        try:
            if (root / n).read_text().startswith("enabled"):
                enabled.append(n)
        except OSError:
            continue
    return enabled


def _display(os_name: str) -> tuple[str | None, bool, bool, str | None]:
    display = os.environ.get("DISPLAY") or None
    if not display or os_name != "linux":
        return display, False, False, None
    host, _, rest = display.rpartition(":")
    num = rest.split(".")[0]
    ssh_fwd = (
        host in ("localhost", "127.0.0.1")
        and num.isdigit()
        and int(num) >= 10
        and bool(os.environ.get("SSH_CONNECTION"))
    )
    sock_dir = Path("/tmp/.X11-unix").resolve()  # WSLg: link to /mnt/wslg/.X11-unix
    local = host in ("", "unix") and num.isdigit() and (sock_dir / f"X{num}").exists()
    return display, local, ssh_fwd, str(sock_dir) if local else None


def _scheduler() -> tuple[str | None, str | None, bool]:
    env = os.environ
    for sched, var in (("slurm", "SLURM_JOB_ID"), ("pbs", "PBS_JOBID"), ("lsf", "LSB_JOBID")):
        if env.get(var):
            return sched, env[var], False
    if env.get("JOB_ID") and env.get("SGE_ROOT"):
        return "sge", env["JOB_ID"], False
    login = any(shutil.which(t) for t in ("sbatch", "qsub", "bsub"))
    return None, None, login


def _cloud() -> str | None:
    try:
        vendor = Path("/sys/class/dmi/id/sys_vendor").read_text().strip().lower()
        product = Path("/sys/class/dmi/id/product_name").read_text().strip().lower()
    except OSError:
        return None
    if "amazon" in vendor:
        return "aws"
    if "google" in vendor:
        return "gcp"
    if "microsoft" in vendor and "virtual machine" in product:
        return "azure"
    return None


def _other_humans_logged_in() -> bool:
    try:
        users = {u.name for u in psutil.users()}
    except Exception:  # noqa: BLE001 - psutil may be unsupported in containers
        return False
    return len(users) > 1


def _podman(os_name: str) -> RuntimeInfo | None:
    path = shutil.which("podman")
    if not path:
        return None
    info = RuntimeInfo("podman", path, desktop_vm=os_name != "linux")
    raw = run_probe(["podman", "info", "--format", "json"])
    if not raw:
        info.notes.append(
            "Podman is installed but not running"
            + (" (its virtual machine is stopped)" if info.desktop_vm else "")
        )
        ver = run_probe(["podman", "--version"])
        info.version = ver.split()[-1] if ver else ""
        return info
    try:
        data = json.loads(raw)
    except ValueError:
        info.notes.append("podman info returned unreadable output")
        return info
    host = data.get("host", {})
    info.version = (data.get("version") or {}).get("Version", "")
    info.rootless = bool(host.get("security", {}).get("rootless"))
    info.vm_memory = host.get("memTotal")
    info.vm_cpus = host.get("cpus")
    info.storage_root = (data.get("store") or {}).get("graphRoot")
    info.gpu_runtime = any(
        Path(p).exists() for p in ("/etc/cdi/nvidia.yaml", "/var/run/cdi/nvidia.yaml")
    )
    info.usable = True
    if not info.rootless and os_name == "linux":
        info.notes.append("rootful Podman: containers start as root on this computer")
    return info


def _docker(os_name: str) -> RuntimeInfo | None:
    path = shutil.which("docker")
    if not path:
        for candidate in (
            "/Applications/Docker.app/Contents/Resources/bin/docker",
            r"C:\Program Files\Docker\Docker\resources\bin\docker.exe",
        ):
            if Path(candidate).exists():
                path = candidate
                break
    if not path:
        return None
    info = RuntimeInfo("docker", path)
    raw = run_probe([path, "info", "--format", "{{json .}}"])
    if not raw:
        info.notes.append("Docker is installed but the Docker engine isn't running")
        info.desktop_vm = os_name != "linux"
        return info
    try:
        data = json.loads(raw)
    except ValueError:
        info.notes.append("docker info returned unreadable output")
        return info
    osname = (data.get("OperatingSystem") or "").lower()
    if "podman" in osname:
        info.notes.append("the docker command is Podman in disguise")
    info.version = data.get("ServerVersion") or ""
    info.rootless = any("rootless" in s for s in data.get("SecurityOptions") or [])
    info.desktop_vm = "docker desktop" in osname or os_name != "linux"
    info.vm_memory = data.get("MemTotal")
    info.vm_cpus = data.get("NCPU")
    info.storage_root = data.get("DockerRootDir")
    info.gpu_runtime = "nvidia" in (data.get("Runtimes") or {}) or bool(data.get("CDISpecDirs"))
    info.usable = True
    if not info.rootless and not info.desktop_vm:
        info.notes.append(
            "rootful Docker: anyone in the docker group can act as administrator on this "
            "computer; prefer rootless Podman on shared machines"
        )
    return info


def _apptainer() -> RuntimeInfo | None:
    for name in ("apptainer", "singularity"):
        if path := shutil.which(name):
            info = RuntimeInfo("apptainer", path, rootless=True)
            ver = run_probe([name, "--version"])
            if ver:
                info.version = ver.split()[-1]
                info.usable = True
            info.gpu_runtime = bool(shutil.which("nvidia-smi"))
            return info
    return None


def engine_dirs(os_name: str) -> list[str]:
    """Folders where the engine installers put ``podman`` and ``docker``.

    An app opened from the Finder gets only the system PATH, without the folders
    the Podman and Homebrew installers add in shell profiles. On Windows, an engine
    installed while biolaunch runs adds its folder to the PATH of new processes
    only.
    """
    if os_name == "darwin":
        return [
            "/opt/podman/bin",
            "/opt/homebrew/bin",
            "/usr/local/bin",
            "/Applications/Docker.app/Contents/Resources/bin",
        ]
    if os_name == "windows":
        pf = os.environ.get("ProgramFiles", r"C:\Program Files")
        return [rf"{pf}\RedHat\Podman", rf"{pf}\Docker\Docker\resources\bin"]
    return []


def add_engine_dirs_to_path(os_name: str, env: dict | None = None) -> list[str]:
    """Append the ``engine_dirs`` that exist and are missing to ``PATH``.

    Returns the folders added. Every later ``podman``/``docker`` call, here and in
    the engine and admin code, then finds the engine by name.
    """
    env = os.environ if env is None else env
    current = env.get("PATH", "").split(os.pathsep)
    added = [d for d in engine_dirs(os_name) if d not in current and Path(d).is_dir()]
    if added:
        env["PATH"] = os.pathsep.join([p for p in current if p] + added)
    return added


def detect_runtimes(os_name: str) -> dict[str, RuntimeInfo]:
    """Find docker, podman and apptainer, and whether each is ready to use."""
    add_engine_dirs_to_path(os_name)
    found = {}
    for probe in (_podman, _docker):
        if r := probe(os_name):
            found[r.name] = r
    if os_name == "linux" and (r := _apptainer()):
        found["apptainer"] = r
    return found


def _username() -> str:
    try:
        return getpass.getuser()
    except Exception:  # noqa: BLE001 - no passwd entry (some containers / HPC)
        return os.environ.get("USER") or os.environ.get("USERNAME") or "user"


def detect() -> HostFacts:
    """Collect ``HostFacts`` for this computer."""
    os_name, wsl, wslg = _os_name()
    display, local, ssh_fwd, sock = _display(os_name)
    sched, job, login = _scheduler()
    xpra = run_probe(["xpra", "--version"], timeout=5)
    facts = HostFacts(
        os=os_name,
        arch=_arch(),
        hostname=socket.getfqdn() or platform.node(),
        user=_username(),
        uid=os.getuid() if hasattr(os, "getuid") else None,
        gid=os.getgid() if hasattr(os, "getgid") else None,
        memory=psutil.virtual_memory().total,
        cpus=psutil.cpu_count() or 1,
        wsl=wsl,
        wslg=wslg,
        display=display,
        display_local=local,
        display_ssh_forwarded=ssh_fwd,
        x11_socket_dir=sock,
        wayland=bool(os.environ.get("WAYLAND_DISPLAY")),
        ssh_session=bool(os.environ.get("SSH_CONNECTION") or os.environ.get("SSH_TTY")),
        scheduler=sched,
        job_id=job,
        hpc_login_node=login,
        cloud=_cloud() if os_name == "linux" else None,
        interactive=sys.stdin is not None and sys.stdin.isatty() and sys.stdout.isatty(),
        host_xpra=xpra.split()[-1].lstrip("v") if xpra else None,
        host_xauth=bool(shutil.which("xauth")),
        nvidia_gpu=Path("/dev/nvidia0").exists() or bool(run_probe(["nvidia-smi", "-L"], 5)),
        dri=Path("/dev/dri").is_dir(),
        selinux=Path("/sys/fs/selinux/enforce").exists()
        and Path("/sys/fs/selinux/enforce").read_text().strip() == "1",
        binfmt=_binfmt() if os_name == "linux" else [],
        runtimes=detect_runtimes(os_name),
    )
    facts.shared_host = facts.scheduler is not None or login or _other_humans_logged_in()
    return facts
