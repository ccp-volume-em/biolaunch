# Troubleshooting

Start with the **Setup check** tab (or `biolaunch doctor`): it detects most of the
problems below and says what to do. When a launch fails, the **Running** tab shows a
plain-language explanation, and **Show log** has the details to send if you ask for
help.

## "The disk is full" / "no space left on device"

Container images are large (napari with deep-learning plugins is about 10 GB), and
engines never delete them by themselves.

![Storage](images/storage.png)

1. Open **Storage**, click **Measure**, tick what you don't need and click **Clean up
   ticked items…**. biolaunch shows exactly what it will remove first. It never
   removes your data, results, launch records, tool settings, or images used by
   running or ★ favourite tools. Command line: `biolaunch storage --clean`.
2. **Mac and Windows: the engine has its own virtual disk** with a size limit. It can
   be full while your computer still has plenty of space. That virtual disk file
   *doesn't shrink* when images are deleted:
    - Podman Desktop: **Settings → Resources** → the machine's disk size.
    - Docker Desktop: **Settings → Resources → Advanced → Disk usage limit**.
3. **HPC: home-directory quotas.** Apptainer caches downloads in `~/.apptainer/cache`,
   and the per-user SIF files go in your data folder. Set `apptainer_cachedir` to
   scratch space (see [Usage → Settings](usage.md#settings)), or ask your HPC team to
   provide a shared SIF store (admin guide).
4. Tool settings and downloaded **model weights** (e.g. Empanada's) live in
   per-tool home folders (Storage → *Tool settings & caches*). Remove one by hand if
   it grows large. The tool downloads again what it needs.

biolaunch warns when less than `min_free_gb` (default 10 GB) is free, and refuses to
start a big download when the disk is almost full, rather than filling it
completely.

## My data folder is empty / "no such file" inside the tool

- The tool sees **only** the folders in the launch window. Inside the tool, look
  under `/data/<name>` (and `/work` for results), not your usual path such as
  `C:\Users\…` or `/Users/…`.
- **Mac + Docker Desktop**: only `/Users`, `/Volumes`, `/private`, `/tmp` and
  `/var/folders` are shared by default. Add others in Docker Desktop → **Settings →
  Resources → File sharing**. biolaunch warns about this.
- **Mac + Podman**: the Podman machine sees your home folder by default. Data on an
  external drive (`/Volumes/…`) may need adding to the machine's volumes.
- **Windows mapped network drives** (`Z:\`) are often invisible to the engine. Use
  the full `\\server\share\…` path, or copy the data locally.
- **OneDrive/Dropbox "online-only" files** can't be read until downloaded:
  right-click the folder → *Always keep on this device*.
- **Linux with SELinux** (Fedora, RHEL): biolaunch turns off SELinux labelling for
  the container rather than permanently relabelling your files. If your site policy
  forbids that, talk to IT.

## "Permission denied" or "Read-only file system"

- Data folders are **read-only by default**, which is deliberate. Save results to
  `/work`. If the tool must write next to the data, set that folder to
  **Read-write** in the launch window (understanding it can then change or delete
  files there).
- **You can't write to the folder yourself**: the tool can't either, because it runs
  as you. biolaunch flags this before launching. Ask the folder's owner for access.
- **Group/shared project folders**: files the tool creates belong to you, with your
  usual permissions. If colleagues need to edit them, fix permissions afterwards, or
  ask IT to set the folder's default group permissions.
- If a tool insists on writing inside its own installation, that's a catalogue bug:
  report it. Administrators can set `readonly_rootfs: false` for that tool.

## The container engine won't start / "isn't running"

biolaunch starts Podman's machine or Docker Desktop for you. If that fails:

- Open Podman Desktop or Docker Desktop yourself and read its message.
- **Windows**: WSL 2 must be enabled (administrator, once:
  `wsl --install --no-distribution`, then restart). Virtualisation must be on in
  the BIOS. Some antivirus tools block it: ask IT.
- **Linux, rootless Podman**: errors about `newuidmap` or *"no subuid ranges"* mean IT
  needs to add your user to `/etc/subuid` and `/etc/subgid` (the Setup check prepares
  the request).
- **Linux, Docker**: if the service is stopped, only an administrator can start it.
  Rootless Podman avoids this.

## Downloads fail (proxy, firewall, certificates)

Institute networks often need a **proxy** for downloads, or inspect HTTPS traffic.
Symptoms: *TLS handshake timeout*, *x509 certificate*, *proxyconnect*, *no such host*.

- Ask IT for the proxy address. Set it in Podman Desktop / Docker Desktop (**Settings
  → Proxy**) and in the `HTTPS_PROXY` environment variable.
- Ask IT to allow `quay.io`, `ghcr.io` and `registry-1.docker.io` (where the tools
  are downloaded from).
- Try once on another network (e.g. home or eduroam) to confirm it's the network.

## The window or browser tab doesn't appear

- Browser mode: the link is printed in the session details. Use **Open** on the
  Running tab. It's only reachable from this computer (`127.0.0.1`); that's a
  security feature.
- On HPC or another computer over SSH: run the printed `ssh -N -L …` command **on
  your own computer** first, and keep it open.
- **"The virtual display didn't start"**: biolaunch shows the last lines of the
  display's own log under the message. Run `biolaunch doctor` to check the display
  image is installed. If it is, send those lines to your administrator, or open an
  issue. A line like *no such option* means the display image has a newer Xpra than
  this version of biolaunch supports: ask your administrator to rebuild it with
  `biolaunch build-display`, which installs the Xpra version biolaunch was tested with.
  (The default display image on your own computer is rebuilt automatically whenever
  biolaunch's recipe for it changes.)
- Linux app doesn't start with *could not load the Qt platform plugin "xcb"*: IT
  needs to install `libxcb-cursor0` (Debian/Ubuntu) or `xcb-util-cursor`
  (Fedora/RHEL). The AppImage includes it.
- **Windows on this screen** over `ssh -X` is deliberately disabled: it is too slow
  for napari's 3D graphics, and it exposes your desktop. Browser mode works better.

## GPU

- **Mac**: NVIDIA GPU features are never available. Use a workstation or the cluster
  for GPU-heavy steps.
- **"NVIDIA GPU found, but containers can't use it"**: IT needs to install the
  **NVIDIA Container Toolkit** (and run `nvidia-ctk cdi generate` for Podman). Until
  then, set GPU to *Don't use the GPU*.
- **HPC**: request a GPU in your job (`--gres=gpu:1`). biolaunch gives the container
  only the GPUs your job was given.
- Browser and Xpra modes draw 3D views on the processor. That's fine for most data,
  but slower for big 3D renderings. Direct windows on a Linux workstation use the
  GPU.

## The tool is slow or was killed ("out of memory")

- The **Running** tab shows memory use. On Mac/Windows the engine has its own memory
  limit (shown at the top). Raise it in Podman/Docker Desktop → Settings →
  Resources.
- Close other programs, or use a workstation or the cluster for large volumes.
- On an ARM computer (Apple Silicon, Snapdragon, ARM servers), tools built only for
  Intel/AMD run under emulation, which is slower. See *Processor type* below.

## Processor type: ARM computers and emulation

Containers are built for a processor type: **Intel/AMD** (`linux/amd64`, also called
x86-64) or **ARM** (`linux/arm64`). biolaunch detects yours and always uses a build
made for it when the tool has one. Otherwise the Intel/AMD build runs under
emulation, and biolaunch warns you first, with an estimate of the slowdown.

| Situation | What biolaunch does | Speed |
| --- | --- | --- |
| The tool has a build for your processor | Uses it | Full speed |
| Apple Silicon Mac, Intel/AMD-only tool | Runs it with `--platform linux/amd64` | About 1.5–2× slower with Rosetta; 3–10× without |
| ARM Linux or Windows on ARM, Intel/AMD-only tool | The same, through QEMU | About 3–10× slower, sometimes more |

These are rough estimates: start-up, deep learning, segmentation and 3D rendering
slow down most, and NVIDIA GPUs can't be used under emulation. For heavy work, use
an Intel/AMD workstation or the cluster.

- **Mac: make emulation faster.** Turn on **Rosetta**: Podman Desktop → Settings →
  Preferences, or Docker Desktop → Settings → General ("Use Rosetta for x86_64/amd64
  emulation", with the Apple Virtualization framework).
- **"exec format error"** on Linux: emulation isn't installed. It needs administrator
  rights once: ask IT to install `qemu-user-static` (with `binfmt-support` on
  Ubuntu/Debian). `biolaunch doctor` shows whether it's there.
- **"no matching manifest" / "no image found in manifest list"**: the engine wasn't
  told to emulate. biolaunch does this for you; if you ran the engine yourself, add
  `--platform linux/amd64`.
- **"Illegal instruction"**: the tool uses processor features that emulation can't
  provide (some deep-learning builds). Use a native build or another computer.
- **Building images** (`biolaunch build-display`, `docker buildx bake` in `images/`)
  builds for your own processor type by default. Building for others
  (`--platform linux/amd64,linux/arm64`, or `PLATFORMS=…` for bake) is an advanced
  option: much slower, because every build step is emulated.

## A session is stuck, or shows "lost"

- **Stop** first. If nothing happens after about 20 seconds, use **Force stop**.
- **Lost** means biolaunch lost contact (e.g. after a restart). **Force stop**
  removes what's left.
- Terminal: `biolaunch sessions --all`, then `biolaunch stop SESSION --force`.
- Still stuck on a shared computer? Ask an administrator: they can stop any user's
  session (admin guide).

## Starting over

- Settings, favourites: the settings folder (shown in Setup check). Delete
  `config.yaml` to reset settings. `favourites.yaml` holds your Quick Access items.
- Launch history and logs: the state folder shown in Setup check. Records in your
  results folders are separate copies, and are kept.
- Removing biolaunch doesn't remove container images: clean them in **Storage**
  first, or in Podman/Docker Desktop.
