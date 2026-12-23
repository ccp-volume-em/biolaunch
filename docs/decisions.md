# Decisions

The scientific and analysis choices made in this project, and why: methods,
thresholds, parameters and their defaults, what is excluded, and how results
are reported. Code shows *what* was done; this page records *why*, so the
reasoning survives for reviewers, for the methods section of a paper, and for
whoever works on the project next.

**When to add an entry:** whenever a choice could change the results. Add it
in the same pull request as the change. Newest first. Don't edit old entries
when you change your mind: add a new one that replaces them, and say so.

**How:** copy the template below. The reasons must be the researchers' own;
an AI assistant can draft the entry but shouldn't invent the reasoning.

<!--
## YYYY-MM-DD: Short title of the decision

- **Decision:** what was chosen.
- **Why:** the evidence or reasoning, e.g. a pilot comparison, a reference,
  advice from a colleague.
- **Alternatives considered:** what else was tried or rejected, and why.
- **Effect on results:** what this changes; whether earlier results need
  re-running.
- **Decided by:** who. **Links:** issue / pull request.
-->

## 2026-12-23: Say when a new version is out, but don't install it

*Drafted by an AI assistant (Claude Opus 5.6), which proposed this; the maintainer agreed
to the notice. The details marked below are the assistant's, for the maintainer to confirm
or change.*

- **Decision:** the desktop app asks github.com for the latest release once a day at most
  and links to the installer. People install it themselves. The assistant chose: on by
  default, once a day, and never for a group's shared copy or a developer's checkout.
- **Why:** the installers aren't signed yet, so an app that replaced itself could be
  blocked by macOS or Windows. Each system would also need its own updater.
- **Alternatives considered:** updating from inside the app (wait for signing); GitHub's
  API (its limit of 60 requests an hour is shared by everyone behind an institute's
  network address).
- **Effect on results:** none.
- **Decided by:** Martin Jones. **Links:** [#77](https://github.com/ccp-volume-em/biolaunch/pull/77).

## 2026-12-22: Ask each person to accept a tool's licence

*Drafted by an AI assistant (Claude Opus 5.6), which proposed this; the maintainer agreed
to it. The background is the assistant's, for the maintainer to confirm or change.*

- **Decision:** when a tool's container needs a licence accepted (MIB: the MATLAB Runtime
  licence), biolaunch asks the person once, before downloading, and remembers a yes in
  their settings folder. `--yes` and batch jobs never accept a licence.
- **Background:** MIB's container stops unless `AGREE_TO_MATLAB_RUNTIME_LICENSE=yes`.
- **Alternatives considered:** setting the variable for everyone in the catalogue, rejected
  because it would accept a licence on people's behalf without telling them.
- **Effect on results:** none; MIB couldn't start before.
- **Decided by:** Martin Jones. **Links:** [#75](https://github.com/ccp-volume-em/biolaunch/pull/75).

## 2026-12-22: Apptainer with one shared store for groups on a workstation

*Drafted by an AI assistant (Claude Opus 5.6). The maintainer chose the engine and gave
the reasons under* Why*; the details under* Background *are the assistant's.*

- **Decision:** the guide for a shared Linux workstation uses Apptainer, with each tool
  stored once as a file the group can read. Rootless Podman is still preferred for one
  person's own Linux computer.
- **Why:** one shared copy saves disk space, and it's similar to the HPC deployment.
- **Background:** with rootless Podman everyone downloads and keeps their own copy of each tool
  (12 GB for the largest), and needs a range of user IDs. An Apptainer image is an
  ordinary file, so group permissions control it.
- **Alternatives considered:** a read-only Podman image store shared by everyone
  (`additionalimagestores`). In a quick test, an ordinary user could list its images only
  after the store's permissions were loosened, and couldn't start one. The test ran inside
  Podman's Mac virtual machine, so it doesn't rule this out on a real workstation. Also
  the `docker` group, rejected because it's equivalent to root.
- **What is given up:** biolaunch's `memory:` and `cpus:` settings and a tool's
  `network: false` don't apply to Apptainer. The guide limits memory for each user with
  systemd instead, and says that tools have network access.
- **Effect on results:** none; the same container images run.
- **Decided by:** Martin Jones. **Links:** [#68](https://github.com/ccp-volume-em/biolaunch/pull/68).

## 2026-12-22: Recommend Docker Desktop on Intel Macs

*Drafted by an AI assistant (Claude Opus 5.6). The decision is the maintainer's; the
background below is the assistant's, for the maintainer to confirm or change.*

- **Decision:** on an Intel Mac, biolaunch recommends and offers to install Docker
  Desktop, and starts it rather than Podman when neither is running. This is an exception
  to *Recommend Podman (rootless / Podman Desktop) over Docker* below, which still holds
  for every other computer.
- **Background:** Podman 6.0 removed support for Intel Macs. Docker Desktop still supports
  them, on the current macOS and the two before it. It needs a paid subscription for
  professional use in larger organisations, so the app and the docs tell people to ask IT
  first.
- **How it behaves** (assistant's design): an engine that is already running is always
  used, so Podman 5 keeps working. Podman 6 on an Intel Mac is reported in the Setup check.
  The Intel build of biolaunch running on an Apple Silicon Mac counts as Apple Silicon.
- **Alternatives considered:** staying on Podman 5 (no more fixes); no longer supporting
  Intel Macs.
- **Effect on results:** none: the same images run.
- **Decided by:** Martin Jones. **Links:** [#67](https://github.com/ccp-volume-em/biolaunch/pull/67).

## 2026-12-19: New Podman machines on Apple Silicon use `applehv`, for Rosetta (proposed, to be confirmed)

*Drafted by an AI assistant (Claude Opus 5.5) from what it found on the maintainer's
Mac; the maintainer asked for it but hasn't yet given reasons in their own words.*

- **Decision:** when biolaunch creates the Podman machine on an Apple Silicon Mac, it
  passes `--provider applehv` and, for that one command only, a Podman configuration
  override (`CONTAINERS_CONF_OVERRIDE`) saying `rosetta = true`. The person's own
  `containers.conf` isn't changed. If they already set their own override, biolaunch
  uses theirs instead. If the new machine still reports no Rosetta, biolaunch says how
  to fix it. An existing machine is never changed.
- **Why:** napari + CLEM-Reg + Empanada closed as it started on a Mac whose machine
  used `libkrun`, Podman's other macOS provider, which can't use Rosetta. Under QEMU,
  `import pyarrow` (which napari imports through pandas) segfaults every time. Under
  Rosetta on an `applehv` machine it raises an ordinary `ImportError` instead (the
  image's pyarrow needs NumPy 2 but has 1.26), which pandas skips, and a napari viewer
  starts in about 16 s. QEMU is also several times slower.
  Podman adds Rosetta only when it creates a machine, so turning on the Podman Desktop
  setting and restarting changed nothing. Podman 6.2 also leaves Rosetta off unless
  its configuration turns it on: throwaway `applehv` machines created with a blank
  configuration had no Rosetta, and one created through biolaunch's override had it.
  (`CONTAINERS_MACHINE_ROSETTA` doesn't exist in Podman 6.2.)
- **Alternatives considered:** keeping Podman's default provider (`libkrun`, which
  gives containers GPU access through Vulkan, but no biolaunch tool uses that, and
  most tools are Intel/AMD-only); recreating existing machines automatically (deletes
  every downloaded image and anything built locally, so left to the person, with
  instructions); writing `rosetta = true` into the person's own `containers.conf`
  (changes Podman for everything else they do, not only biolaunch's machine). The
  override also wins over someone who set `rosetta = false` in their own
  configuration; that seemed rare enough to accept.
- **Effect on results:** none on numbers. Tools that crashed under QEMU now run.
- **Decided by:** Martin Jones, to be confirmed. **Links:** [#50](https://github.com/ccp-volume-em/biolaunch/pull/50).

## 2026-12-17: Choose between curated tool versions; napari recommends `testing`

*Drafted by an AI assistant (Claude Opus 5.5). The reasons are the maintainer's own;
choices marked "assistant's" are for the maintainer to confirm or change.*

- **Decision:** a catalogue entry can list several `versions:`, each an image tag
  pinned to a digest, with its own label and any settings that differ (such as where
  Python is). One is marked recommended and chosen by default; people can pick another
  in the launch window (**Version**) or with `--tag`. napari offers:
  - **`testing`, recommended**: the RFI's build of 27 November 2026
    (`sha256:e77459ad…e378`), with Python 3.11 in `/opt/venv`, CLEM-Reg from its
    `version-2` branch, empanada-napari, the new aiod-napari plugin and VirtualGL;
  - **`latest`**: the August 2025 build (`sha256:94c0fa04…25cf`), with napari 0.4.18,
    CLEM-Reg 0.2.1, empanada-napari 1.2 and Python 3.9.
- **Why:** in the maintainer's words, the `testing` image "is much more up-to-date",
  and people should be able "to choose the container tag at the interface, with a
  marked default being the one currently recommended". Each version is pinned because
  tags move: without a digest a tool would change under people with each RFI build,
  and launch records would show different builds for the same choice (assistant's
  proposal).
- **How choices behave** (assistant's design): keeping the recommended version saves
  no version in favourites and "Same as last time", so they follow the recommendation
  when it changes; choosing another version saves it. An exact relaunch from a launch
  record uses the version that record ran, with that version's settings. If someone
  picks a different version from the record's, the version they picked runs and
  biolaunch says so, instead of quietly running the recorded build.
- **Alternatives considered:** listing every tag from the registry live (always current,
  but shows untested builds, needs the network to open the launch window, can't know
  each build's settings, and moving tags break reproducibility); a free "other tag"
  box (could be added later behind a site setting); a single pinned `testing` entry
  (no way back to the 2025 build for older projects). `testing-cu13` (by its name a
  CUDA 13 build needing newer drivers) and `0.4.19.post1-0.2.1-1.1.0` (napari 0.4.19
  with CLEM-Reg 0.2.1, judging by its name) aren't offered: their settings haven't been
  checked. All napari tags are built for Intel/AMD only.
- **Effect on results:** new launches of napari use CLEM-Reg version 2 and a newer
  Empanada, which can register and segment differently. Analyses started with the 2025
  build should be continued or repeated with **latest**, or from their launch records,
  not with the new default. `testing` is about 5.6 GB to download, up from 4.0 GB.
  Not yet tried in a real session.
- **Decided by:** Martin Jones (offering a choice; `testing` as the recommended
  version); the assistant proposed pinning and the behaviour above.
  **Links:** [#32](https://github.com/ccp-volume-em/biolaunch/pull/32).

## 2026-12-17: Network access by default (proposed, to be confirmed)

*Drafted by an AI assistant (Claude Opus 5.5) from the request to give all
containers network access and make "true" the default for future containers, after
ilastik couldn't open a remote OME-Zarr. The **Why** below is a placeholder: the
maintainer should replace it with their own reasons.*

- **Decision:** every tool container (Docker/Podman) has network access unless its
  catalogue entry says `network: false`. This replaces "no network unless the
  catalogue says the tool needs it".
- **Why:** *(to be written by the maintainer)*. The case that prompted it: ilastik
  couldn't open an OME-Zarr from the BioImage Archive because it had no network.
- **Alternatives considered:** adding `network: true` to each tool that needs it
  (keeps the stricter default, but every new tool that opens remote data fails
  until someone notices); a `--network` option per launch.
- **Effect on results:** none on analysis results. Security: a compromised or
  malicious image can now send data out of the container, including from the
  folders it was given. Administrators who want the old behaviour must set
  `network: false` per tool.
- **Decided by:** Martin Jones (to confirm). **Links:** [#24](https://github.com/ccp-volume-em/biolaunch/pull/24).

## 2026-12-10: Processor types and emulation (proposed, to be confirmed)

*Drafted by an AI assistant (Claude Opus 5.5) from the request "cover ARM chips rather
than running in emulation; clear warnings with an estimate of effects when running
AMD on ARM, but it should work; auto-detect and advise wherever a build is launched,
with other architectures as an advanced option". The defaults and estimates below
were picked by the assistant: maintainers should confirm or change them, in their
own words.*

- **Decision:**
  1. Run the build made for this computer's processor type whenever the catalogue
     lists one (`platforms`). Otherwise run the first listed build under emulation,
     **warn but don't block**, and pass `--platform` (Docker/Podman) or `--arch`
     (Apptainer) explicitly.
  2. Slowdown estimates shown to users: Rosetta about **1.5–2×**, QEMU about
     **3–10×** (and "5–20×" for build steps under emulation). These are rough
     figures from published comparisons, not measurements of our tools.
  3. No NVIDIA GPU under emulation (the GPU is turned off, with a warning if asked for).
  4. An exact relaunch from a launch record repeats the recorded build
     (`image_platform`), even if that means emulation, because one digest can name
     different builds per processor type. `--latest` (or unticking the box) uses the
     native build.
  5. ARM SIFs and Jupyter add-ons get an `_arm64` suffix; Intel/AMD keep their old
     names, so existing caches stay valid and mixed clusters can share a store.
     Ready-made SIFs (BioContainers, CVMFS, our CI) are treated as Intel/AMD.
  6. Builds (`build-display`, `docker buildx bake`) default to this computer's type;
     other types are opt-in (`--platform`, `PLATFORMS=`), with a warning. CI publishes
     amd64 + arm64.
  7. ARM builds of our napari images take PyQt5 from conda-forge and the CPU-only
     torch from PyPI, because PyPI has no ARM Linux PyQt5 (Qt 5.15) or CUDA torch
     wheels for these versions. Intel/AMD builds are unchanged.
- **Why:** *to be written by the maintainers.*
- **Alternatives considered:** blocking emulated launches (rejected: the request was
  that it should still work); always passing `--platform` (rejected: would force
  single-arch digests and adds noise on native launches); measuring slowdowns per tool
  (better, later: needs ARM hardware in CI).
- **Effect on results:** native and emulated builds of the same tool version should
  give the same results, but floating-point details can differ between processor
  types (and torch CPU vs CUDA). Launch records now say which build ran
  (`image_platform`, `emulated`). No earlier results need re-running.
- **Decided by:** *to be confirmed.* **Links:** pull request (this change).

## 2026-12-09: Initial design choices (proposed, to be confirmed)

*These entries were drafted by an AI assistant from the project brief. The reasons
are the assistant's proposals: maintainers should confirm or change each one, in
their own words, and record who decided.*

### Turn off SELinux labelling for containers in Podman's virtual machine

- **Decision:** on macOS and Windows, containers started with Podman get
  `--security-opt=label=disable`, as on Linux computers with SELinux enforcing.
  Proposed by Claude after the maintainer found and tested the problem on a Mac
  (16 December 2026); to be confirmed.
- **Why:** Podman's virtual machine runs Fedora with SELinux enforcing. Its labels
  stopped the display's X server from creating its socket in the shared in-memory
  volume, so no tool could open. With labelling off, the socket appears (tested on the
  Mac with Xpra 7.0).
- **Alternatives considered:** relabelling the volume (`:z`), which would also
  relabel the person's own folders shared into the VM, permanently; giving the volume
  an SELinux context, which depends on Podman's policy version and is untested;
  telling users to switch SELinux off in the VM (weakens it for everything else).
- **What still protects users:** every other rule stays (no capabilities,
  no-new-privileges, read-only system disk, private display folder, ports only on
  this computer), and the VM itself separates containers from the Mac or PC.
- **Effect on results:** none.

### Recommend Podman (rootless / Podman Desktop) over Docker

- **Decision:** biolaunch prefers rootless Podman on Linux and Podman Desktop on
  macOS/Windows, and Apptainer on HPC. Docker and Docker Desktop are supported but
  ranked lower, and rootful Docker is avoided on shared machines.
- **Why:** membership of the `docker` group is equivalent to administrator rights.
  Docker Desktop needs a paid subscription in larger organisations. Podman Desktop is
  free and open source.
- **Alternatives considered:** Docker Desktop as the default (simpler for some
  users; licence and privilege concerns); Apptainer everywhere (not available on
  macOS/Windows).
- **Effect on results:** none: the same images run identically.

### Data folders are read-only by default

- **Decision:** data folders are shared read-only unless the person changes it. One
  read-write results folder appears as `/work`, and it is never the whole home folder
  (`~/biolaunch-work` instead).
- **Why:** an analysis tool should not be able to change or delete original data
  by mistake.
- **Alternatives considered:** read-write by default, as in the upstream container
  docs (convenient, but risky).
- **Effect on results:** tools must save into `/work`. Tools that write next to their
  input need that folder switched to read-write.

### Folder safety levels

- **Decision:** block, require agreement, warn, or inform, as in the table in the
  design page. Notably: whole drives, system folders read-write and secret folders
  read-write are blocked; the home folder needs explicit agreement (because it
  contains keys); cloud-synced folders read-write warn.
- **Why:** containers isolate programs, but a shared folder is fully exposed to them.
- **Effect on results:** none.

### Browser display on macOS/Windows, via one shared display image

- **Decision:** the virtual display (Xvfb + Xpra) is a separate container shared by
  every tool. Tools open in a browser tab by default on macOS and Windows, and in
  native windows on Linux desktops.
- **Why:** nothing extra to install on laptops. Tool images stay unmodified (the RFI
  images ship no Xpra), and the display stack is stored once.
- **Alternatives considered:** adding Xpra to every tool image (duplicated layers,
  rebuilds); XQuartz/VcXsrv (extra installs, `xhost` security problems).
- **Effect on results:** 3D rendering uses the processor in browser mode.

### Every launch writes a launch record

- **Decision:** a YAML record with the exact image digest, engine version, folders
  and options is saved in the history and next to results
  (`<work>/biolaunch-records/`). Relaunching from a record uses the exact digest by
  default.
- **Why:** reproducibility. Tags such as `latest` change over time; digests don't.
- **Effect on results:** none; makes them traceable.

### Closing the app doesn't stop running tools

- **Decision:** each session runs under a detached supervisor. Closing the window
  minimises to the tray. Quitting asks whether to stop running tools. The engine is
  stopped on quit only if biolaunch started it and nothing is running
  (`engine_stop_on_exit: if-started`).
- **Why:** long analyses mustn't die because a window was closed, and memory should
  be freed when the engine is no longer needed.

### Clean-up never removes what's in use

- **Decision:** storage clean-up keeps images used by running sessions, favourites,
  or launches in the last 30 days, and never touches data, results, records or tool
  home folders. It always shows what it will do first.
- **Why:** to free space without surprises.

### Qt (PySide6) for the desktop app

- **Decision:** the desktop app uses Qt through PySide6 (LGPL), packaged with
  PyInstaller.
- **Why:** native look on all three systems, a system-tray icon, and the same toolkit
  as napari.
- **Alternatives considered:** a local web page (would need its own login on shared
  machines); Tk (limited tables and tray support).

### Administrator mode through a narrow sudo rule

- **Decision:** `biolaunch admin` needs root. Staff get it through a sudoers rule
  limited to that command. A machine-wide registry (mode 1733) lists sessions without
  exposing secrets.
- **Why:** admins must be able to stop anyone's session, without users being able to
  see or stop each other's.

### Align with BioContainers; publish to quay.io/ccp-volume-em

- **Decision:** follow BioContainers conventions (quay.io, immutable
  `<version>--<build>` tags, its metadata labels, a ready-made SIF for every image)
  and use BioContainers images directly. Publish our images to the existing
  CCP-volumeEM quay.io organisation as public repositories, on the free plan.
- **Why:** one set of images for the app, HPC, Galaxy and Nextflow/nf-core; no
  conversions on clusters with CVMFS; the community already knows the conventions.
  quay.io charges only for private repositories.
- **Alternatives considered:** GitHub Container Registry (fine, but nf-core and
  BioContainers use quay.io); Docker Hub (pull rate limits).
- **Effect on results:** none; exact versions are easier to cite.

### Nextflow for multi-tool pipelines (stretch goal)

- **Decision:** build pipeline support on Nextflow, starting from a configuration
  export that reuses biolaunch's containers and safety settings.
- **Why:** Nextflow and nf-core are the most widely used workflow system in
  bioinformatics; they run the same images on laptops, HPC and cloud.
- **Alternatives considered:** Snakemake, Galaxy, CWL (all could consume the same
  images later).

### Lock the display image to one Xpra series (7.0)

- **Decision:** the display image installs Xpra from xpra.org's LTS channel, locked
  to the 7.0 series (`XPRA_VERSION` in `images/display/Dockerfile` and
  `display.def`). It still gets 7.0.x bug and security fixes. A weekly check
  ("Newest Xpra") tests the newest Xpra, so the next series can be adopted on
  purpose. Claude picked 7.0 as the default, because it is the newest LTS and passes
  the tests; to be confirmed.
- **Why:** in December 2026 the LTS channel moved from 5.1 to 7.0, which removed an
  option the display used (`--dbus-proxy`), and every newly built display image
  stopped working without warning.
- **Alternatives considered:** follow the newest LTS (what broke); lock to an exact
  build such as 7.0.2 (misses security fixes, and xpra.org may remove old builds);
  stay on 5.1 (still offered, but older and will be dropped first).
- **Effect on results:** none. Xpra only shows the tool's windows.

### Keep the documentation website in this repository

- **Decision:** the website is built from `docs/` in this repository with Material for
  MkDocs, and published to `ccp-volume-em.github.io/biolaunch` from `main`. Pages are
  grouped by what the reader needs (Diátaxis: tutorials, guides, background,
  reference). Claude proposed this; to be confirmed.
- **Why:** the documentation changes in the same pull request as the code it
  describes, the *Docs* check catches broken links before merging, and contributors
  have one place to work.
- **Alternatives considered:** a separate website repository (useful only for a
  different toolchain or team, e.g. a designed marketing site; the docs drift from
  the code); a GitHub wiki (no review, no checks); one CCP-volumeEM site for every
  project (complements this one as a landing page linking each project's own docs,
  rather than replacing it).
- **Effect on results:** none.

### Two extra top-level folders: `images/` and `packaging/`

- **Decision:** container recipes live in `images/` and installer recipes in
  `packaging/`, outside the template's standard folders.
- **Why:** both are core deliverables of this project. They are not the template's
  optional "container" part, which packages the project's own command in a container.

### Rebuild the local display image when its recipe changes

- **Decision:** `build-display` labels the image with a fingerprint (SHA-256) of the
  recipe in `images/display`. Before a launch, biolaunch compares the label with the
  recipe it ships with, and builds the image if it is missing or was built from a
  different recipe. Only the default `localhost/biolaunch-display:latest` is managed
  this way: any other `display_image` is the administrator's own and is never
  rebuilt. Claude chose these defaults (automatic build rather than a prompt; only
  the default image); to be confirmed.
- **Why:** an image built before a fix kept being used after biolaunch was updated
  (the Mac *"missing remote username"* error came back from an image built before
  the fix). The Setup check already promised the image is "built the first time you
  open a tool", but the launch asked for `biolaunch build-display` instead, which
  desktop-app users can't easily run.
- **Alternatives considered:** a version number in the image tag (has to be bumped by
  hand, and is easy to forget); asking the user before building (one more question
  for a step they can't judge); publishing the display image to a registry and
  pulling a pinned version (still on the ROADMAP; this doesn't rule it out).
- **Effect on results:** none. The display only shows the tool's windows. An image
  built before this change is rebuilt once, the next time a tool is opened.

### Java tools' heap size, and Fiji's minimum memory

- **Decision:** Java tools (`gui: java`) start with `-XX:MaxRAMPercentage=75.0` in
  `JAVA_TOOL_OPTIONS`, and Fiji + MoBIE lists `min_memory_gb: 8`. Before launching,
  biolaunch warns (and the desktop app asks) when the engine's virtual machine or the
  memory limit is smaller than the tool's `min_memory_gb`. Claude chose 75% and 8 GB;
  to be confirmed.
- **Why:** Fiji reported *"Global cache set to 676 Mb, out of 1353 Mb available"*: it
  could use about 1.35 GB. Java started without `-Xmx` takes a quarter of the
  container's memory, and nothing told the user that the engine's virtual machine was
  small (Podman's machine starts with 2 GB). 75% matches what Fiji's own launcher
  picks. 8 GB is a guess at a usable floor for MoBIE with remote OME-Zarr data.
- **Alternatives considered:** a fixed `-Xmx` per tool (wrong on every computer but
  one); a higher percentage such as 90% (leaves too little for Java's own overheads,
  so the container can be killed for running out of memory); only documenting it (the
  setting is easy to miss).
- **Effect on results:** none on numbers. Tools that ran out of memory before may now
  finish.

### Size the Podman machine's memory on macOS

- **Decision:** on macOS, when biolaunch creates the Podman machine or starts a
  stopped one, it sets the machine's memory to the computer's memory less 4 GB (on
  computers with 16 GB or less) or less 6 GB (bigger computers), and never below
  Podman's default of 2 GB. It changes the size up or down, and never stops a running
  machine to do it. `podman_machine_memory: off` turns this off. The maintainer chose
  4 GB for 16 GB computers and 6 GB for bigger ones; Claude chose to treat smaller
  computers like 16 GB ones and the 2 GB floor, to be confirmed.
- **Why:** Podman's machine starts with 2–4 GB, too little for volume EM: Fiji + MoBIE
  ran with 3.8 GB. Giving it all of the computer's memory isn't safe either: a big job
  then leaves macOS nothing, the computer swaps and stalls (taking the browser that
  shows the tool with it), instead of the tool stopping with an out-of-memory error.
  Java tools take 75% of the machine (see *Java tools' heap size* above), so the
  machine's size decides how much Fiji gets.
- **Alternatives considered:** setting it only when the machine is created (existing
  machines would keep a too-small size); only raising it (a machine given all the
  computer's memory would stay that way); a fixed fraction such as ¾ (the same 12 GB on
  a 16 GB laptop, but 16 GB left unused on a 64 GB computer). Windows is left
  alone: its usual WSL machine takes its memory from WSL's own settings.
- **Effect on results:** none on numbers. Tools that ran out of memory may now finish;
  someone who had set a size by hand gets the suggested size unless they turn this
  off.

### muvis-align: use biolaunch's display, not the image's own Xpra

- **Decision:** the `muvis-align` catalogue entry runs
  `quay.io/ccp-volume-em/muvis-align-xpra` with its own command (napari with the
  plugin's panel docked), so the image's built-in Xpra never starts and its port is
  never published. biolaunch's display sidecar shows napari, as for every other tool.
  The entry asks for at least 16 GB of memory. Claude chose the 16 GB and the v0.8.1
  tag (the newest muvis-align release); to be confirmed.
- **Why:** the image's default command starts Xpra on `0.0.0.0:9876` with no password,
  so anyone who can reach the computer could use the session and its data. biolaunch's
  sidecar listens only on loopback or a same-user socket, with a one-off password, and
  offers every display mode. The image itself stays unchanged, in line with "images
  are used unmodified".
- **Alternatives considered:** publishing the image's own Xpra port (no password, one
  display mode only, and a second Xpra to keep up to date); asking the muvis-align
  maintainers for an image without Xpra (the `muvis-align` build target exists but
  isn't pushed). That would save a little download, but isn't needed.
- **Effect on results:** none. The same muvis-align code runs either way.

### Podman GPU launches don't add `/dev/dri` separately

- **Decision:** when a tool gets the NVIDIA GPU through Podman (the CDI device
  `nvidia.com/gpu=all`), biolaunch no longer adds `--device /dev/dri` for the
  *Windows on this screen* mode. Without the GPU, and with Docker or Apptainer,
  nothing changes. Claude proposed this; to be confirmed by the maintainer.
- **Why:** NVIDIA's CDI spec already gives the container the card's `/dev/dri` nodes
  (`card1`, `renderD128`, …). Asking for the whole folder as well requests the same
  device twice, and runc then fails to start the container with
  `create device inode /dev/dri/card1: … permission denied`. This was found on a
  workstation running Ubuntu 24.04, where Podman has to use runc for GPU launches
  (see [Installing Podman → Linux](install-podman.md#linux)).
- **Alternatives considered:** adding only the `/dev/dri` nodes the CDI spec leaves
  out (biolaunch would have to read and follow NVIDIA's spec, which changes between
  toolkit versions); turning the GPU off in this mode (loses CUDA for segmentation).
- **Trade-off:** on a computer with a second, non-NVIDIA graphics chip (e.g. Intel
  graphics driving the screen), that chip's `/dev/dri` node isn't added when the GPU
  is on, so OpenGL drawing in direct windows may fall back to the processor. NVIDIA
  drawing and CUDA are unaffected.
- **Effect on results:** none. Only how the windows are drawn can change.
