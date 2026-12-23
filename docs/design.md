# Design

How biolaunch works, and why. For contributors, reviewers and administrators.

## Goals

1. **Biologist-friendly.** One app. The engine, displays, ports and clean-up are
   handled for the user. Problems come with plain-language fixes.
2. **Runs everywhere**: laptops (Windows, macOS, Linux), workstations, HPC and cloud,
   through Podman, Docker or Apptainer.
3. **Safe by default**, against malicious content *and* against accidental clashes
   between users on shared machines.
4. **Reproducible**: every launch is recorded with exact versions.
5. **No duplication**: no image is rebuilt or copied for a deployment mode.

## Architecture

```mermaid
flowchart TB
    subgraph host["Your computer (as you, no admin rights)"]
        gui["Desktop app<br>gui/"] --> prep["prepare.py<br>engine + mode + folder checks"]
        cli["Command line<br>cli.py"] --> prep
        prep --> plan["planner.py<br>hardened plan"]
        gui -- "spawns, then watches<br>status files" --> sup["Supervisor process<br>launcher.py"]
        sup --> plan
        sup --> rec[/"launch record<br>records.py"/]
        sup --> reg[/"session status<br>+ machine registry"/]
        eng["engine.py<br>start/stop engine"]
        prep --> eng
    end
    sup -- "docker / podman / apptainer" --> disp["display sidecar<br>Xvfb + Xpra (shared image)"]
    sup --> app["tool container<br>(unmodified image)"]
    app -- "X11 socket + cookie<br>(private folder)" --> disp
    disp -- "127.0.0.1 + password,<br>or same-user socket" --> user(["browser / Xpra / screen"])
```

| Module | Role |
| --- | --- |
| `detect.py` | What this computer is: OS, CPU type, display, SSH, scheduler, cloud, GPU, engines (running? rootless? in a VM? GPU toolkit?) |
| `engine.py` | Starts Podman's machine, Docker Desktop or rootless Docker when needed. Remembers whether *it* started it, so it stops only what it started |
| `arch.py` | Processor types: picks the native image build, or the emulated one with a warning and a slowdown estimate; the same advice for builds |
| `decide.py` | Scores each display mode, blocks impossible ones with a reason, then picks automatically or asks |
| `binds.py` | Folder safety checks (block / confirm / warn / info) |
| `planner.py` | Builds runtime-neutral `ContainerSpec`s with the hardened profile; `runtimes/` renders them for each engine |
| `launcher.py` | Runs a plan: status updates, Stop requests, launch records, failure explanations, guaranteed clean-up |
| `records.py` | Launch records, history, "same as last time", Quick Access favourites |
| `resources.py` / `storage.py` | CPU, memory and GPU per session, and for the whole computer; disk use and safe clean-up |
| `admin.py` / `registry.py` | Administrator mode: every user's sessions, from three independent sources |
| `net.py` | HTTPS requests that use the computer's own certificate authorities, which the packaged app's Python doesn't have |
| `doctor.py` / `troubleshoot.py` | Setup checks, the IT request, plain-language error explanations |

### Background supervisor

The desktop app never runs containers itself. Each launch starts a small detached
**supervisor** (`biolaunch run --config … --supervised`), so closing the app never
kills an analysis. The supervisor:

- writes the session's **status file** (starting → running → stopping →
  stopped/failed), which the app and `biolaunch sessions` read;
- watches for a **stop request** file. This works the same on Windows, where signals
  don't. On a request, it asks the tool to close (10 s grace) before removing it;
- always cleans up: containers, the display volume, and the private folder with its
  secrets, even after errors, Ctrl-C or Slurm's SIGTERM.

If the supervisor dies (crash, reboot), the app shows the session as **lost**, and
**Force stop** removes everything by its labels.

## Display modes

| Mode | Mechanism | Blocked when |
| --- | --- | --- |
| `x11` | Bind the host X socket + a copy of **this display's** cookie, hostname-wildcarded. Never `xhost +` | No local DISPLAY; DISPLAY is ssh-forwarded; engine in a VM |
| `xpra-seamless` | Sidecar + host `xpra attach` over a same-user unix socket (`auth=peercred`), or loopback TCP + password in a VM | No Xpra client (local) |
| `xpra-html5` | Sidecar serves the HTML5 client on `127.0.0.1:<random>`, one-off password | Never, for GUI tools |
| `jupyter` | JupyterLab from a per-digest add-on folder + sidecar for GUI windows | Tool marked `jupyter: no` |
| `headless` | `QT_QPA_PLATFORM=offscreen`, with a command | GUI tool without a command |

Scoring: x11 60; seamless 40 (+10 on macOS/Windows); html5 35 (+25 when remote).
Headless gets +30 when a command is given, +20 when non-interactive, and +50 more
when both apply (a batch job). The app counts as interactive. `auto` takes the
winner when it leads by 25 points or more, otherwise it asks.

The **display sidecar** (`images/display`) is one image shared by every tool. The app
container joins its X server through a private shared folder, so tool images (the RFI
images included) run unmodified, and Xpra upgrades never touch them. The sidecar
writes a `display` file only once the X socket exists *and* its cookie is
host-independent: one race-free readiness signal for every engine.

## Security model

**Against malicious or buggy content:**

- Every container runs as the user: `--user uid:gid`, or `--userns=keep-id` for
  rootless Podman. Never root.
- `--cap-drop=ALL`, `no-new-privileges`, `--pids-limit`, read-only system disk +
  `nosuid,nodev` `/tmp`.
- Memory and CPU limits come from site, user or launch settings; on Slurm they come
  from the job.
- No `--privileged`, no host network, IPC or PID namespace, and never a runtime
  socket. Volume Segmantics' upstream `--ipc=host` advice is replaced by a large
  `--shm-size`.
- Explicit mounts only (`--mount type=bind,…`, which is safe with Windows paths).
  Data is read-only by default. `/work` is never `$HOME`. Each tool gets its own home
  folder, so `~/.ssh`, tokens and other tools' settings are invisible.
- Network access by default, so tools can open remote data (e.g. OME-Zarr over
  HTTPS) and download model weights. A catalogue entry with `network: false` gets
  `--network=none`. Apptainer can't do this unprivileged.
- Supply chain: digest pinning (`require_pinned`), optional `cosign verify`, exact
  digests in every launch record.
- SELinux: labelling is turned off for the container rather than relabelling users'
  folders (`:z` would permanently change them).
- GPUs go through the vendor path (`--gpus`, CDI, `--nv`), and only when the engine is
  set up for it.

**Folder checks** (`binds.py`):

| Level | Cases |
| --- | --- |
| block | missing folder; whole drive; runtime socket; system folder read-write; inside `~/.ssh` and other secret folders read-write; biolaunch's own folders read-write; admin `blocked_paths`; read-write but not writable by the user; duplicate or invalid targets; commas in paths |
| confirm | a folder *containing* keys or passwords (e.g. home); home read-write; a system folder read-only; admin `sensitive_paths` |
| warn | cloud-synced folder read-write; outside Docker Desktop's or the Podman machine's shared folders; mapped network drives on Windows; no results folder |
| info | network file systems; online-only cloud files; single files; SELinux; more than one read-write folder |

**Shared machines:**

- Unique session ids name every container, instance, volume, folder and label.
- Private folders are verified to be real directories owned by the user with mode
  0700, which defeats `/tmp` symlink and pre-creation tricks. They live on node-local
  storage.
- Secrets (Xpra password, Jupyter token) are random per session, stored in 0600
  files, and **never on a command line**: `ps` shows argv to every user.
- Listeners are unix sockets where possible (Xpra `peercred`; Jupyter `sock_mode
  0600` on HPC), otherwise random loopback ports plus a password. A public interface
  requires `--public`, TLS, and site permission.
- On Apptainer (shared network namespace), the sidecar picks a random free display,
  checking lock files and abstract sockets in `/proc/net/unix`, and retries on a race.
- File locks and atomic renames stop parallel jobs colliding on SIF conversion and
  add-on installs.
- The admin registry (`1733`) lets users add entries but not list or touch others'.

## Minimising duplication

1. **Mode is a run-time choice**, not an image variant: one image per tool version.
2. **One shared display sidecar** for every tool and mode.
3. **Jupyter as an add-on folder**, installed once per image digest and mounted
   read-only. The kernel uses the image's own `ipykernel`, so tool packages are never
   shadowed.
4. **Layered in-house images** (`images/docker-bake.hcl`): `base → napari →
   napari-torch → plugin`. The ~4 GB CUDA/torch layer exists once. Reproducible
   timestamps make unchanged layers byte-identical, so registries and engines
   deduplicate them.
5. **Apptainer**: SIF files can't share layers, so each digest is converted **once**
   into a shared, read-only site store (lock-protected per-user fallback). The
   display SIF is one small shared file. The Apptainer cache is pointed at scratch
   space.
6. **Clean-up** never removes images used by running sessions, favourites, or
   launches in the last 30 days.

## Packaging

PyInstaller builds one folder with two programs, the `biolaunch` command line and the
`biolaunch-gui` app, sharing one copy of Python and Qt. It is wrapped as a per-user
Windows installer (Inno Setup, no admin), a macOS `.dmg` (signed and notarised when
credentials exist), and a Linux AppImage. Icons are drawn in code at build time, so
no image files live in the repository. On HPC and for developers, it is a normal
Python package (the one-line installer, which uses `uv`).

## Known limits

- GPU-accelerated OpenGL inside the virtual display would need VirtualGL. 3D views in
  browser/Xpra modes render on the processor; direct X11 uses the GPU.
- Apptainer can't isolate the network for unprivileged users.
- Docker Desktop and the Podman machine on macOS/Windows have their own memory and
  disk limits. biolaunch shows them and explains how to raise them, but can't change
  them itself.
- Administrator mode is Linux-only. Windows and macOS laptops are single-user.
