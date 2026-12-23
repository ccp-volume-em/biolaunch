# Troubleshooting

Start with the **Setup check** tab (or `biolaunch doctor`): it detects most of the
problems below and says what to do. When a launch fails, the **Running** tab shows a
plain-language explanation, and **Show log** has the details to send if you ask for
help.

Still stuck after this page? [Report a problem](#reporting-a-problem): it helps every
other user too.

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
4. **A tool says there isn't enough space, but the disk has plenty.** Its temporary
   folder may be full:
    - Apptainer: biolaunch keeps each tool's temporary files in the computer's own
      temporary folder, and deletes them when the tool closes. If that folder is small,
      run `export TMPDIR=/scratch/$USER/tmp` (a folder that exists, on a big disk) before
      starting biolaunch.
    - Podman and Docker: a tool has 4 GB for temporary files.
5. Tool settings and downloaded **model weights** (e.g. Empanada's) live in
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
- **Mac + Podman**: the Podman machine sees your home folder, but **not external drives
  or lab servers** (`/Volumes/…`). biolaunch warns about this. The tool then usually
  doesn't start, with an error such as *statfs /Volumes/…: no such file or directory*.
  Copy the data into your home folder and choose the copy.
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
- If **Setup check** says quay.io answered with a *security certificate that biolaunch
  doesn't recognise*, your institute probably inspects secure traffic. If downloads fail,
  send IT the request it writes for you.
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
- **A Java tool (Fiji, etomo) opens as an empty grey window** on a Linux desktop that
  draws no frames around windows (some tiling window managers, such as dwm or xmonad):
  run `export _JAVA_AWT_WM_NONREPARENTING=1` in a terminal, then start biolaunch from
  that terminal. Don't set it on other desktops: menus can then open in the wrong place.
- **Windows on this screen** over `ssh -X` is deliberately disabled: it is too slow
  for napari's 3D graphics, and it exposes your desktop. Browser mode works better.

## A tool's title bar or menus are off the screen

Some tools open a window taller than a small screen or a remote desktop, with the top out
of reach. On Linux, in *Windows on this screen* mode, biolaunch fits such a window to the
screen a few seconds after it opens. It does this once per window, and leaves windows that
already fit alone.

If the top is still hidden, click in the tool's window and press **Alt+F10** or
**Super+Up** (Super is the Windows key) to maximise it: which one works depends on your
desktop. You can also hold **Alt** (or **Super**) and drag the window down, or connect to
the remote desktop with a taller screen.

## GPU

- **Mac**: NVIDIA GPU features are never available. Use a workstation or the cluster
  for GPU-heavy steps.
- **"NVIDIA GPU found, but containers can't use it"**: IT needs to install the
  **NVIDIA Container Toolkit** (and run `nvidia-ctk cdi generate` for Podman). Until
  then, set GPU to *Don't use the GPU*.
- **`error executing hook /usr/bin/nvidia-cdi-hook`** when starting a tool with the
  GPU, on Linux with Podman: Podman's runtime (crun 1.14 on Ubuntu 24.04) makes the
  tool's system disk read-only before NVIDIA's set-up steps can add their files. IT
  can switch Podman to runc: see
  [Installing Podman → Linux](install-podman.md#linux). Until then, set GPU to
  *Don't use the GPU*.
- **`create device inode /dev/dri/card1: … permission denied`** when starting a tool
  with the GPU in *Windows on this screen* mode: update biolaunch to 0.6.2 or later.
  Until then, choose *In a web browser* or *Xpra windows*.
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

On an Apple Silicon Mac, a Snapdragon Windows laptop or an ARM server, tools built only
for Intel/AMD run under emulation: slower, and without the GPU. All the standard tools
are built only for Intel/AMD at the moment. [Tips: ARM and Intel/AMD](tips.md#arm-and-intelamd-processors)
explains what that means and how to get the best from it. If something fails:

- **Very slow on a Mac, or the tool closes as it starts**: your engine may not be using
  **Rosetta**. Without it, Intel/AMD tools run under QEMU, which is slower and crashes
  some (napari segfaults while loading). With Podman, delete the Podman machine and let
  biolaunch create a new one
  ([steps](install-podman.md#if-you-already-have-a-podman-machine)). In Docker Desktop:
  Settings → General ("Use Rosetta for x86_64/amd64 emulation", with the Apple
  Virtualization framework).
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

- **Check Show log first.** A tool that looks frozen is often still working: a plugin
  downloading a model, setting up its environment or running a pipeline prints its
  progress there, not in the tool's window. See
  [Following what the tool prints](usage.md#following-what-the-tool-prints).
- **Stop** first. If nothing happens after about 20 seconds, use **Force stop**.
- **Lost** means biolaunch lost contact (e.g. after a restart). The tool may still be
  running, so it stays in the list until you use **Force stop**, which closes the tool
  and removes what's left.
- Terminal: `biolaunch sessions --all`, then `biolaunch stop SESSION --force`.
- Still stuck on a shared computer? Ask an administrator: they can stop any user's
  session (admin guide).

## A tool closed suddenly: "most likely because it ran out of memory"

The tool needed more memory than it was allowed, so the system ended it. Files already
saved are kept, but unsaved work is lost.

- **Try a smaller part of your data** first, and close other programs.
- **If you set a memory limit** under **More options**, raise it.
- **On Windows or a Mac**, the container engine has its own share of the memory: see
  [Tips](tips.md#memory-and-processors) for how much to give it.
- **On a cluster**, ask for more memory for your job (e.g. `--mem=32G`).

You'll see the same message if someone ended the container another way, such as in
Podman Desktop: the engine only says that it was ended, not why.

## Starting over

- Settings, favourites: the settings folder (shown in Setup check). Delete
  `config.yaml` to reset settings. `favourites.yaml` holds your Quick Access items.
- Launch history and logs: the state folder shown in Setup check. Records in your
  results folders are separate copies, and are kept.
- Removing biolaunch doesn't remove container images: clean them in **Storage**
  first, or in Podman/Docker Desktop.

## Reporting a problem

If this page doesn't solve it, please tell the developers. Reports are how biolaunch
gets better, and nobody minds a report that turns out to be a simple fix.

### Bugs and errors: a GitHub issue

The main way to reach the developers is a **GitHub issue**: a public, numbered report
in the project's tracker. You need a free [GitHub](https://github.com/signup) account.

1. **Check it isn't already reported.** Search the
   [open issues](https://github.com/ccp-volume-em/biolaunch/issues). If it is, add a
   comment or a 👍 to it, with anything new you know.
2. **Gather the details:**
    - the **version**: the bottom right of the biolaunch window, or
      `biolaunch --version`;
    - your **set-up**: run `biolaunch doctor --offline` in a terminal and copy the
      output, or take a screenshot of **Setup check**;
    - the **log**: **Running** → select the session → **Show log** → **Copy**;
    - the **launch record**: **Running** → **Launch record**, or the newest file in
      `biolaunch-records/` in your results folder.
3. **Open a new issue**:
   [new bug report](https://github.com/ccp-volume-em/biolaunch/issues/new?template=bug_report.yml).
   The form asks for:
    - **what happened**: what you did, what you expected, and what happened
      instead;
    - **how to reproduce it**: the tool, how you opened it, and the steps;
    - the **error message** and the log;
    - the **version** and the `biolaunch doctor --offline` output;
    - your **computer**: Windows, macOS or Linux, Apple Silicon or Intel/AMD, and
      Podman, Docker or Apptainer.
4. **Keep an eye on the issue.** GitHub emails you when someone replies. The
   developers may ask a question or ask you to try a fix.

!!! warning "Don't post anything private"

    Issues are public. Before posting logs and launch records, remove anything you
    wouldn't want others to see: folder names that reveal unpublished work, user
    names, internal server names. **Never attach unpublished data or images.**
    Describe the data instead (format, size, voxel size), or use a public dataset
    that shows the same problem.

### Ideas and requests

Want a new tool in the catalogue, a new feature, or clearer instructions? Open a
[feature request](https://github.com/ccp-volume-em/biolaunch/issues/new?template=feature_request.yml).
Corrections to these pages are welcome too: the ✎ button at the top of each page opens
it for editing on GitHub.

### Problems with a tool itself

If biolaunch opens a tool fine, but the tool misbehaves (napari crashes on a certain
file, an ilastik workflow gives odd results), the problem is probably in the tool or
its container:

- **Questions about using a tool**: the [image.sc forum](https://forum.image.sc/),
  where the tools' developers and users answer.
- **Problems with a standard container** (missing plugin, wrong version): the
  container's maintainers, the Rosalind Franklin Institute. Each
  [tool page](tools/index.md) links to its RFI page.
- **Not sure which?** Open a biolaunch issue anyway. We'll pass it on.

### Security problems

Please **don't** describe a security problem (for example, a way for a tool to reach
files it shouldn't) in a public issue. Instead, open an issue that says only that you
have a security problem to report, with no details, and a maintainer will arrange a
private way to send them. See the
[security policy](https://github.com/ccp-volume-em/biolaunch/security/policy).
