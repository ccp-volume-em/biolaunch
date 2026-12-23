# Changelog

All notable changes to this project are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project follows [Semantic Versioning](https://semver.org/).
Sections: Added, Changed, Deprecated, Removed, Fixed, Security, and
Development (tests, CI and developer docs).

## [Unreleased]

### Added

- **One copy of biolaunch for a whole group.** New step-by-step guides for a [Linux
  workstation](docs/shared-workstation.md) and a [group's space on a
  cluster](docs/hpc-group.md): one app, one list of tools and one download of each tool,
  while everyone keeps their own settings, history and results. An installer script sets
  it up, updates it and goes back a version
  ([#68](https://github.com/ccp-volume-em/biolaunch/pull/68)).
- `biolaunch fetch` downloads every tool on the list ahead of time, so a group shares one
  copy of each (Apptainer, on Intel/AMD computers)
  ([#68](https://github.com/ccp-volume-em/biolaunch/pull/68)).
- A site's `catalog.yaml` can choose which built-in tools to offer, with `builtin_tools:`
  ([#68](https://github.com/ccp-volume-em/biolaunch/pull/68)).
- **biolaunch says when a new version is out**, with buttons to see what's new and download
  it. It asks github.com once a day at most; `check_for_updates: false` turns that off.
  **Help → Check for updates…** looks straight away. A new guide covers [updating and
  uninstalling](docs/updating.md)
  ([#77](https://github.com/ccp-volume-em/biolaunch/pull/77)).

### Changed

- **The Tools tab is now a searchable list.** Search by name or by what you want to do,
  sort A–Z or by last used, and see a tool's details beside the list. Tags say what each
  standard tool does, in the same words as [biii.eu](https://biii.eu). Microscopy Image
  Browser and ilastik now have descriptions
  ([#74](https://github.com/ccp-volume-em/biolaunch/pull/74)).
- **Folder settings can contain `~` and `$USER`**, so one site file can give each person
  their own folders. A variable that isn't set is reported, instead of being used as a
  folder name
  ([#68](https://github.com/ccp-volume-em/biolaunch/pull/68)).
- **Stop** now asks first, naming the tool and when it was started, and reminds you to
  save your work
  ([#66](https://github.com/ccp-volume-em/biolaunch/pull/66)).
- **Intel Macs: biolaunch recommends Docker Desktop**, because Podman 6 no longer supports
  them. The app offers to install it, *Setup check* and the request for IT ask for it, and
  there are step-by-step instructions. Your institute may need a licence. Podman 5 keeps
  working
  ([#67](https://github.com/ccp-volume-em/biolaunch/pull/67)).
- **Simpler Podman set-up on Apple Silicon Macs:** let biolaunch create the Podman machine.
  The old steps could create one without Rosetta, and napari then crashed
  ([#67](https://github.com/ccp-volume-em/biolaunch/pull/67)).

### Fixed

- **biolaunch no longer hangs when you quit on computers where `sudo` is slow (Linux).** It
  asks `sudo` whether to show the **Admin** tab, and now stops waiting after 5 seconds
  ([#78](https://github.com/ccp-volume-em/biolaunch/pull/78)).
- **The one-line Linux installer installs the latest release.** It installed unreleased
  code that called itself the last version. Run it again to update. The README's command
  for clusters didn't work, and now points to this installer
  ([#77](https://github.com/ccp-volume-em/biolaunch/pull/77)).
- **Microscopy Image Browser no longer stops as soon as it starts because of its licence.**
  biolaunch asks you once to accept the MATLAB Runtime licence, before downloading the
  tool. Catalogue entries for other tools can ask too, with `licence:`
  ([#75](https://github.com/ccp-volume-em/biolaunch/pull/75)).
- **Tools' menus no longer open out of reach above the screen (Linux).** On a small screen
  or remote desktop, a tool such as Microscopy Image Browser could open with its title bar
  and menus hidden. In *Windows on this screen* mode, biolaunch now fits such a window to
  the screen a few seconds after it opens
  ([#76](https://github.com/ccp-volume-em/biolaunch/pull/76)).
- **Tools have room for temporary files with Apptainer.** They were limited to 64 MB, so
  steps such as CLEM-Reg's segmentation failed with *Not enough free space*, however
  empty the disk was. Each tool now uses the computer's own temporary folder (`$TMPDIR`),
  and its files are deleted when it closes
  ([#71](https://github.com/ccp-volume-em/biolaunch/pull/71)).
- **Setup check gives the right advice about the shared display image (Apptainer).** It
  says when the image hasn't been built yet or was built by a different version of
  biolaunch, and how to fix it. Before, it said the image wasn't set up, or showed a ✓ for
  one that couldn't start
  ([#70](https://github.com/ccp-volume-em/biolaunch/pull/70),
  [#69](https://github.com/ccp-volume-em/biolaunch/issues/69)).
- **Tools open in Xpra windows and the browser with Apptainer.** The shared display
  stopped as it started, because it tried to use a home folder that doesn't exist inside
  it. Run `biolaunch fetch` or `biolaunch build-display --sif FILE` again to rebuild it
  ([#68](https://github.com/ccp-volume-em/biolaunch/pull/68)).
- `biolaunch build-display --sif` finds its own files, whichever folder it's run from
  ([#68](https://github.com/ccp-volume-em/biolaunch/pull/68)).
- The example cluster settings gave everyone one Apptainer cache, which Apptainer doesn't
  support. Each person now gets their own
  ([#68](https://github.com/ccp-volume-em/biolaunch/pull/68)).
- **Stop and the other Running tab buttons act on the tool you selected.** When another
  tool started or finished, the highlight could move to a different one
  ([#66](https://github.com/ccp-volume-em/biolaunch/pull/66)).
- **A tool that runs out of memory is no longer shown as finished.** It's marked as
  failed, with what most likely happened and what to try
  ([#66](https://github.com/ccp-volume-em/biolaunch/pull/66)).
- **Clear finished** keeps *lost* tools in the list, because they may still be running
  ([#66](https://github.com/ccp-volume-em/biolaunch/pull/66)).
- **Menus and drop-down lists in etomo open where you click.** On Linux desktops, etomo
  could lose track of where its window was, so long menus opened away from the pointer and
  some lists didn't appear. Other tools that use a recent Java could be affected too
  ([#72](https://github.com/ccp-volume-em/biolaunch/pull/72)).
- **The installed Mac app no longer says it can't reach quay.io when it can.** This also
  stopped its BioContainers search and download sizes from working
  ([#67](https://github.com/ccp-volume-em/biolaunch/pull/67)).
- On a Mac with Podman, biolaunch warns that external drives and lab servers
  (`/Volumes`) aren't shared with it, instead of saying that they are
  ([#67](https://github.com/ccp-volume-em/biolaunch/pull/67)).
- The Intel version of the app recognises when it's running on an Apple Silicon Mac
  ([#67](https://github.com/ccp-volume-em/biolaunch/pull/67)).

### Development

- The roadmap has the suggestions from a review of the whole repository, ordered by what
  helps wet-lab biologists most: installing, launches they can trust, then everyday use
  ([#65](https://github.com/ccp-volume-em/biolaunch/pull/65)).

## [0.7.1] - 2026-12-20

**AI use.** The changes in this release were made with Claude Code (Anthropic's Claude
Opus 5.5). It helped write the launch window fix, and the change to the screenshot
script so its pictures are sized after the window fits its screen. It found the
disk-space check measuring the system disk after Podman's images were moved to another
disk, and wrote the per-disk check and its tests (expected values worked out by hand).
It also wrote the **Show log** documentation. Tried on the maintainer's Ubuntu 24.04
workstation: **Setup check** and `biolaunch storage` with Podman's images on a second
disk. The maintainer reviewed every change through pull requests. Not tried: the
per-disk check with Docker, or on macOS or Windows by hand.

### Changed

- **The docs explain following a tool's terminal output** with **Show log**: what
  appears there (napari plugins' progress and errors, model downloads, Nextflow and
  other pipelines), in *Using biolaunch*, the tool pages, napari-clemreg's segmentation
  tips and Troubleshooting ([#62](https://github.com/ccp-volume-em/biolaunch/pull/62)).

### Fixed

- **The disk-space check looks at the right disks.** It only measured your home
  folder and biolaunch's data folder, so after moving Podman's images or the tool home
  folders to another disk it reported (and warned about) the wrong one. **Setup check**, the
  **Storage** tab and `biolaunch storage` now show free space for every disk in use,
  including the container engine's images on Linux
  ([#63](https://github.com/ccp-volume-em/biolaunch/pull/63)).
- The launch window no longer runs off the bottom of the screen on Linux, where the
  window manager's title bar was added on top of a window already as tall as the
  screen (seen over Windows App remote desktop), hiding the **Launch** button
  ([#61](https://github.com/ccp-volume-em/biolaunch/pull/61)).

## [0.7.0] - 2026-12-20

**AI use.** The changes in this release were made with Claude Code (Anthropic's Claude
Opus 5.5). It wrote the live log window, its text clean-up (colour codes, progress
bars, Windows code-page logs) and their tests, and found that **Show log** looked
broken after a failed launch because no session was selected. It also found that GPU
start-up errors got folder advice, and wrote the new advice and its tests from the
exact messages seen on the maintainer's Ubuntu 24.04 workstation. Expected test values
were worked out by hand. Tried there: the text clean-up on a real napari-clemreg log;
the Windows tests ran on GitHub. The maintainer reviewed every change through pull
requests. Not tried: the log window on a real screen (tests run it without one), and
on macOS or Windows by hand.

### Changed

- **Show log updates live.** It now opens a window that follows everything the tool
  prints, such as model downloads and Nextflow progress, while it's open. Progress bars
  and colour codes show as plain text. You can keep it open beside the tool
  ([#58](https://github.com/ccp-volume-em/biolaunch/pull/58)).

### Fixed

- **GPU start-up errors get the right advice.** For `create device inode
  /dev/dri/card1: … permission denied`, biolaunch said a data folder was read-only;
  `error executing hook /usr/bin/nvidia-cdi-hook` got no explanation. Both now say the
  GPU or graphics card couldn't be given to the container, and what to do
  ([#59](https://github.com/ccp-volume-em/biolaunch/pull/59)).
- **Show log works straight after a launch, even a failed one.** The new session is
  selected in the Running tab, so its buttons work without clicking it first
  ([#58](https://github.com/ccp-volume-em/biolaunch/pull/58)).

## [0.6.2] - 2026-12-20

**AI use.** The changes in this release were made with Claude Code (Anthropic's Claude
Opus 5.5). On the maintainer's Ubuntu 24.04 workstation, it found why GPU launches
failed with Podman (crun applying read-only before NVIDIA's set-up steps, then the
same graphics device requested twice under runc), tested runc as the fix, and wrote
the code change, its test, the docs and the decision-log entry. Tried there: a
napari-clemreg launch in Xpra windows mode with runc, with the segmentation on the
GPU, and a dry run showing the new podman command. The maintainer reviewed every
change through a pull request. Not tried: a GPU launch in *Windows on this screen*
mode from a build with this fix, other Linux distributions, and Docker.

### Fixed

- **GPU tools start in *Windows on this screen* mode with Podman and runc.** They
  failed with `create device inode /dev/dri/card1: … permission denied`, because the
  graphics devices were requested twice. biolaunch now leaves them to NVIDIA's GPU
  set-up ([#56](https://github.com/ccp-volume-em/biolaunch/pull/56)).

### Changed

- **GPU set-up for Podman on Linux is documented**, with two extra steps for Ubuntu 24.04:
  switch Podman to runc, because its crun makes GPU launches fail with
  `error executing hook /usr/bin/nvidia-cdi-hook`, and adjust the GPU description
  that Podman 4.9 can't read. Troubleshooting explains the hook error
  ([#56](https://github.com/ccp-volume-em/biolaunch/pull/56)).

## [0.6.1] - 2026-12-19

**AI use.** The fixes in this release were made with Claude Code (Anthropic's Claude
Opus 5.5). For the Linux fix, it found from the launch log why podman's helper failed
(the AppImage's bundled libraries leaking into programs it starts), and wrote the fix
and its test. For the macOS fix, it wrote the change that gives the app its version.
The Linux fix was tried on the maintainer's Ubuntu workstation with podman 4.9: napari
and napari-clemreg launched from a rebuilt AppImage, with and without the GPU. The
maintainer reviewed every change through pull requests. Not tried: Docker or Apptainer
from the AppImage, and other Linux distributions.

### Fixed

- **Containers start from the Linux AppImage with podman.** Launches failed just after
  the download with `conmon: symbol lookup error: … g_assertion_message_cmpint`, because
  podman's helper picked up the app's own bundled libraries. The app now gives the
  programs it starts the computer's normal library path
  ([#54](https://github.com/ccp-volume-em/biolaunch/pull/54)).
- **The macOS app shows its version.** Finder's *Get Info* and the app's *About* box
  showed 0.0.0; they now show biolaunch's real version
  ([#53](https://github.com/ccp-volume-em/biolaunch/pull/53)).

## [0.6.0] - 2026-12-19

**AI use.** The changes in this release were made with Claude Code (Anthropic's Claude
Opus 5.5). For the download progress, it looked into what each engine reports while
downloading, proposed the approach the maintainer chose (the engine's API, falling
back to the command line), and wrote the code, tests and docs. For the Rosetta fix, it
found why napari crashed on an Apple Silicon Mac (pyarrow under QEMU, from the crash's
core file), and wrote the fix, tests and docs after a first version was shown, with
throwaway Podman machines, not to turn Rosetta on. Expected test values were worked
out by hand. Both were tried on the maintainer's Mac with Podman 6.2: a small image's
download progress, and a napari viewer starting under Rosetta. The maintainer reviewed
every change through pull requests. Not tried: a full multi-GB download from the app,
biolaunch creating the Podman machine end to end, Docker Desktop, Windows, Linux and
Apptainer.

### Added

- **See a tool's first download happening.** The first launch of a tool (or a new
  version) downloads its container image, often several GB. biolaunch now says so,
  shows how far it has got (*1.2 GB of 2.3 GB, 52%*) with a bar in the **Running**
  tab, and explains that this happens only once: the image is kept on your computer,
  so later launches start without downloading. Before, Docker and Podman downloaded
  it silently while the status said *"Start the tool"*. On Windows and with
  Apptainer, the bar shows that it is busy, with the size and the time so far
  ([#49](https://github.com/ccp-volume-em/biolaunch/pull/49)).

### Fixed

- **napari no longer closes as it starts on an Apple Silicon Mac** whose Podman machine
  biolaunch creates. biolaunch now creates the machine with Rosetta, so Intel/AMD tools
  run faster, and napari no longer crashes while loading under the slower QEMU
  emulation. A machine you already have is left alone, because giving it Rosetta means
  deleting it: the
  [install guide](docs/install-podman.md#macos-144-sonoma-or-newer) and biolaunch's
  messages now say so, instead of "turn on Rosetta and restart", which didn't work
  ([#50](https://github.com/ccp-volume-em/biolaunch/pull/50)).

## [0.5.0] - 2026-12-18

**AI use.** The changes in this release were made with Claude Code (Anthropic's Claude
Opus 5.5). It found why Fiji wouldn't start in 0.4.0 (Java 8 rejecting the memory
setting) and wrote the fix, and wrote the Podman memory sizing, its tests and the
updated memory advice, after the maintainer chose the sizes and when to apply them.
Expected test values were worked out by hand. The Java fix was checked with the Java
inside the Fiji + MoBIE image, and the memory sizing on the maintainer's Mac (16 GB:
the machine went from 3.7 GB to 12 GB). The maintainer reviewed every change through
pull requests. A full Fiji + MoBIE launch was not tried before this release.

### Added

- **biolaunch sizes the Podman machine's memory on a Mac.** Whenever it creates or
  starts the Podman machine, it gives the machine all of your computer's memory except
  4 GB (16 GB computers or smaller) or 6 GB (bigger ones), so tools get enough memory
  without the computer stalling. A running machine is never stopped for this. Keep
  your own size with `podman_machine_memory: off` in your settings
  ([#45](https://github.com/ccp-volume-em/biolaunch/pull/45)).

### Changed

- **Memory advice in the docs**: give the container engine all but 4–6 GB of your
  computer's memory, not all of it, and why
  ([#45](https://github.com/ccp-volume-em/biolaunch/pull/45)).

### Fixed

- **Fiji starts again.** In 0.4.0, Fiji + MoBIE and other Java tools stopped at once
  with *"Improperly specified VM option 'MaxRAMPercentage=75'"*: the Java 8 that Fiji
  bundles needs that memory setting written as `75.0`. Java tools now get three
  quarters of the container's memory as intended, and older Java versions that don't
  know the setting start with their default instead of stopping
  ([#44](https://github.com/ccp-volume-em/biolaunch/pull/44)).

### Development

- **The API reference reads properly**: links between functions work instead of
  showing raw `:func:` markup, the four levels of folder-check findings are a list,
  each module has its own heading, and `check_binds`, `Finding` and `execute` are
  fully described ([#48](https://github.com/ccp-volume-em/biolaunch/pull/48)).

## [0.4.0] - 2026-12-18

**AI use.** The changes in this release were made with Claude Code (Anthropic's Claude
Opus 5.5): the version choice and the new napari build's catalogue entries, the launch
window fixes, the screenshot script and its workflow, the docs check, and the Fiji
memory fix. For the memory fix, it found why Fiji started with about 1.3 GB (Java's
default share of a small container engine), and wrote the fix, the memory warning and
their tests, from expected values worked out by hand. The maintainer reviewed every
change through pull requests. The memory fix was not tried with the real Fiji image
before this release.

### Added

- **Choose a tool's version.** Tools can offer several versions: pick one under
  **Version** in the launch window, or with `biolaunch run TOOL --tag TAG`. ★ marks
  the recommended one, which is used unless you choose another. `biolaunch list`
  shows each tool's versions, and `biolaunch pin TOOL --tag TAG` looks up a tag's exact
  build. Every version is pinned to an exact build, and relaunching from a launch
  record uses the version it ran. Site and personal catalogues can list versions too
  (see the administrator guide) ([#32](https://github.com/ccp-volume-em/biolaunch/pull/32)).
- **muvis-align**, a new tool for stitching and registering large EM and LM datasets
  (OME-Zarr), built on multiview-stitcher. Its image's own Xpra isn't used: biolaunch
  shows napari with its usual display, password and display choices
  ([#40](https://github.com/ccp-volume-em/biolaunch/pull/40)).
- **Guide for laptops with little disk space or memory** (Tips and tricks): what the
  disk space is for, why the suggested 100 GB engine disk is a ceiling rather than
  space taken up front, and suggested settings for a 16 GB laptop
  ([#42](https://github.com/ccp-volume-em/biolaunch/pull/42)).

### Changed

- **A new app icon**: a cube of volume EM data with organelles
  ([#39](https://github.com/ccp-volume-em/biolaunch/pull/39)).
- **Fiji and other Java tools can use more memory.** They may now use three quarters of
  the container's memory, not Java's default of a quarter. Fiji + MoBIE now asks for at
  least 8 GB ([#35](https://github.com/ccp-volume-em/biolaunch/pull/35)).
- **A warning when a tool will get too little memory.** If the container engine's
  virtual machine (Podman Desktop, Docker Desktop) or the memory limit you set is
  smaller than the tool needs, biolaunch says so before launching and explains how to
  give it more. Before, Fiji could start with about 1.3 GB without saying why
  ([#35](https://github.com/ccp-volume-em/biolaunch/pull/35)).
- **napari + CLEM-Reg + Empanada** now recommends the Rosalind Franklin Institute's
  newest build (its `testing` image of 27 November 2026), with CLEM-Reg version 2, a
  newer Empanada, the aiod-napari plugin and Python 3.11. The 2025 build (napari
  0.4.18, CLEM-Reg 0.2.1) is still available as version `latest`. Results can differ
  between them: to continue a project started with the 2025 build, choose `latest`, or
  relaunch from its launch record. The first launch of `testing` downloads about
  5.6 GB ([#32](https://github.com/ccp-volume-em/biolaunch/pull/32)).

### Fixed

- **The launch window's folder list no longer shrinks to less than one row** when a
  long message (such as the warning about Intel-only tools on Apple Silicon Macs)
  needs the space, as happened with macOS's larger font. The list always has room for
  four folders, and if the whole window doesn't fit on the screen, its contents
  scroll instead of being squeezed ([#34](https://github.com/ccp-volume-em/biolaunch/pull/34)).
- **The first launch from the app is no longer blocked** by a results folder that
  doesn't exist yet. Opened from the Finder or the Start menu, the launch window
  offers `biolaunch-work` in your home folder, and now creates it, as the command line
  already did ([#34](https://github.com/ccp-volume-em/biolaunch/pull/34)).

### Development

- The documentation's screenshots are made by a script
  (`.github/tools/make_screenshots.py`), showing a made-up user and folders, instead
  of by hand. After each change to the app, a workflow remakes them and, if any
  changed, opens an issue with a one-click link to the pull request. They now show
  the current app, including the Version choice and IMOD etomo
  ([#33](https://github.com/ccp-volume-em/biolaunch/pull/33)).
- Tests fail when a command, option or catalogue tool isn't described in the docs, and
  pull requests that change the app without the docs get a reminder comment. Missing
  options (`--ssl-cert`, `--ssl-key`, `history --tool`/`--limit`,
  `biocontainers --name` and others) are now documented
  ([#33](https://github.com/ccp-volume-em/biolaunch/pull/33)).
- The README links to the documentation site at the top
  ([#38](https://github.com/ccp-volume-em/biolaunch/pull/38)).

## [0.3.0] - 2026-12-17

**AI use.** The changes in this release were made with Claude Code (Anthropic's Claude
Opus 5.5). It found why IMOD's 3dmod and etomo closed at start-up by replaying the
launch by hand, and wrote the fix, its tests and the changelog entries. It wrote the fix
to the *Installers* workflow, and drafted the new user guide pages, checking them
against the code, the catalogue and the RFI's container documentation. The maintainer
reviewed every change through pull requests. The tests were written from the expected
behaviour (3dmod's and etomo's own launch scripts), not copied from the code's output,
and the IMOD fix was tried in real launches on an Apple Silicon Mac.

### Added

- **IMOD etomo: tomogram reconstruction**, a new catalogue entry that opens IMOD's
  step-by-step reconstruction interface. etomo opens 3dmod and the other IMOD
  programs itself, in the same container
  ([#28](https://github.com/ccp-volume-em/biolaunch/pull/28)).
- A fuller user guide on the documentation site: *Installing Podman* (Windows, macOS
  and Linux, checking it works, and giving it enough memory and disk), *A tour of the
  app*, a page for each standard tool (linking to the Rosalind Franklin Institute's
  page for its container), *Tips and tricks* (including Apple Silicon and other ARM
  computers), and *Reporting a problem* on the Troubleshooting page ([#29](https://github.com/ccp-volume-em/biolaunch/pull/29)).

### Changed

- *Getting started* is now called *Installation*, in the documentation and in
  `biolaunch doctor`'s advice ([#29](https://github.com/ccp-volume-em/biolaunch/pull/29)).

### Fixed

- IMOD's 3dmod viewer now stays open. Before, it closed as soon as it started,
  because 3dmod moves itself into the background and the container stopped with it
  ([#28](https://github.com/ccp-volume-em/biolaunch/pull/28)).
- Java tools (those with `gui: java`, such as etomo and Fiji) now keep their settings
  in the tool's own home folder. Java looked for its home folder in the container's
  read-only system files, so etomo stopped at start-up
  ([#28](https://github.com/ccp-volume-em/biolaunch/pull/28)).

### Development

- The *Installers* workflow attaches only the installers to a release. Called from
  the *Release* workflow, it also tried to upload the wheel and source archive the
  release already had, so v0.2.0 came out without installers
  ([#27](https://github.com/ccp-volume-em/biolaunch/pull/27)).

## [0.2.0] - 2026-12-17

**AI use.** The change in this release was made with Claude Code (Anthropic's Claude
Opus 5.5): it found why ilastik couldn't reach remote OME-Zarr, and wrote the change,
tests and documentation. The maintainer reviewed it through pull requests. The tests
were written from the expected behaviour, not copied from the code's output.

### Changed

- Tools now have network access by default, so they can open remote data such as
  OME-Zarr over HTTPS and download model weights. Before, only tools whose catalogue
  entry said `network: true` had it. To keep a tool off the network, give its entry
  (in your site or personal catalogue) `network: false`. Tools found through
  BioContainers get network access too ([#24](https://github.com/ccp-volume-em/biolaunch/pull/24)).

### Fixed

- ilastik, IMOD, MIB and Volume Segmantics can reach remote files. They used to fail
  with a connection error because their containers had no network ([#24](https://github.com/ccp-volume-em/biolaunch/pull/24)).

### Development

- The *Release* workflow now builds the installers and attaches them to the release
  itself. Before, it relied on the release starting the *Installers* workflow, which
  GitHub doesn't do for a release made by a workflow, so v0.1.0 came out without
  installers. *Installers* also takes a tag when run by hand, to attach installers
  to an existing release ([#22](https://github.com/ccp-volume-em/biolaunch/pull/22)).

## [0.1.0] - 2026-12-17

The first release of biolaunch.

**Known limitations.** The installers aren't code-signed yet, so Windows and macOS
warn the first time you open them (the Getting started guide says what to click). The
macOS app has only been tried on macOS 26, not 14 or 15. On Windows,
`biolaunch doctor` can crash when its output is redirected to a file. The *Container
engine* page of the Windows installer hasn't been tried on a real Windows computer.

**AI use.** Much of biolaunch 0.1.0 was written with Claude Code (Anthropic's Claude
Opus 5.5): the initial design proposals, most of the launcher and desktop-app code,
tests, installer recipes and documentation. The maintainer chose the design, reviewed
every change through pull requests, and tested on their own Mac. Tests were written
from expected behaviour rather than copied from the code's output. Design choices the
AI proposed are marked "to be confirmed" in `docs/decisions.md`.

### Added

- Desktop app (Windows, macOS, Linux) to launch curated bioimage-analysis tools:
  Tools, Running (CPU, memory and GPU use; Open, Stop, Force stop), Storage (disk use
  and safe clean-up), Setup check (with a ready-made request for IT) and, for
  administrators, an Admin tab. A system-tray icon keeps tools manageable when the
  window is closed.
- Automatic choice of display mode (native X11, Xpra windows, browser, JupyterLab,
  headless) and container engine (Podman, Docker, Apptainer), or the person's choice.
- The container engine is started and stopped automatically (Podman machine, Docker
  Desktop, rootless Docker).
- Folder sharing with read-only or read-write access per folder, read-only by
  default, with safety checks that block, require agreement, warn or inform.
- A launch record (YAML) for every launch, in the history and next to the results.
  Relaunch exactly with `--config`, or "same as last time".
- Quick Access favourites, in the sidebar, the menu bar and the tray.
- Administrator mode (`sudo biolaunch admin list|stop|kill`) across all users.
- Hardened containers: non-root, no capabilities, read-only system disk, no network
  unless needed, loopback-only ports, per-session secrets never on command lines.
- Shared display sidecar image, and layered in-house tool images
  (`base → napari → napari-torch → plugin`).
- Installers: per-user Windows setup (no admin rights), macOS disk image, Linux
  AppImage, and a one-line installer for Linux and HPC.
- Each release has the installers also under fixed names (e.g.
  `biolaunch-windows-setup.exe`), so download links always get the newest version,
  and a `SHA256SUMS` file to check the downloads
  ([#13](https://github.com/ccp-volume-em/biolaunch/pull/13)).
- BioContainers: search and add tools (`biolaunch biocontainers`, or **Add from
  BioContainers…**). On HPC, ready-made Apptainer images are used from CVMFS or
  downloaded, instead of converted.
- `biolaunch export nextflow`: the catalogue as a Nextflow configuration (same
  containers, versions and safety settings).
- Images carry BioContainers metadata labels and use immutable `<version>--<build>`
  tags. An *Images* workflow publishes OCI images and SIFs to quay.io.
- Guides: getting started for each OS and for managed laptops, usage,
  troubleshooting, administrator guide, and design.
- Tutorial: [Make your own image with extra plugins](docs/tutorials/custom-images.md),
  for adding napari or Fiji plugins to a curated tool and sharing the result.
- The documentation website has a new home page, with a starting point for each kind
  of reader, and navigation grouped into getting started, tutorials, user guide,
  administrators, background, reference and contributing.
- The administrator guide shows the desktop app's **Admin** tab, with a screenshot,
  and says when it appears and how to use it
  ([#8](https://github.com/ccp-volume-em/biolaunch/pull/8)).
- If the virtual display can't start, biolaunch says so at once (instead of after a
  minute) and shows the last lines of Xpra's own log, ready to send to IT.

- ARM computers (Apple Silicon, Windows on ARM, ARM servers and clusters): biolaunch
  detects the processor type and runs a tool's native ARM build when it has one. A tool
  with only an Intel/AMD build still works, under emulation, with a clear warning
  before launching that estimates the slowdown and says how to reduce it (Rosetta).
  The launch window shows which build will run; **More options → Processor type** and
  `biolaunch run --platform` choose another (advanced). Launch records note the build
  that ran, and exact relaunches repeat it.
- `biolaunch build-display` builds for this computer's processor type by default and
  explains the choice; `--platform linux/amd64,linux/arm64` builds for others
  (advanced). The in-house images do the same with `docker buildx bake`
  (`PLATFORMS=…`), and are published for both Intel/AMD and ARM.
- `biolaunch doctor` lists the tools that will run under emulation here, and whether
  emulation is set up. New explanations for "no matching manifest", "exec format
  error" and "Illegal instruction" errors.

- When no container engine is found, biolaunch offers to install Podman Desktop: the
  Windows installer has a *Container engine* page, and the desktop app asks the first
  time it opens (and from **Install container engine…** on the Setup check tab). It
  uses `winget` on Windows or Homebrew on macOS in a window you can watch, or opens
  the download page. If Podman Desktop is installed but not set up yet, it says so
  instead ([#12](https://github.com/ccp-volume-em/biolaunch/pull/12)).

### Fixed

- The install instructions said biolaunch runs on macOS 12 or newer, but the Mac app
  needs macOS 14.4 (Sonoma) or newer. On an older Mac, macOS now says the app needs
  a newer version instead of it failing to start. The guide also explains how to
  open an unsigned app on recent macOS (*System Settings → Privacy & Security →
  Open Anyway*), as right-click → Open no longer works
  ([#20](https://github.com/ccp-volume-em/biolaunch/pull/20)).
- The display image built on your computer is rebuilt automatically when it was made
  from an older recipe, e.g. after updating biolaunch, so display fixes reach
  computers that already had it (such as *"missing remote username"* on a Mac). It
  is also built automatically the first time you open a tool, instead of asking you to
  run `biolaunch build-display`. The Setup check says when it's out of date
  ([#18](https://github.com/ccp-volume-em/biolaunch/pull/18)).
- The desktop app on macOS didn't find Podman installed by Podman Desktop or
  Homebrew, because an app opened from the Finder doesn't see `/opt/podman/bin` or
  `/opt/homebrew/bin`. It now looks there too, and on Windows in Podman's and
  Docker's install folders, so an engine installed while biolaunch is open is found
  ([#12](https://github.com/ccp-volume-em/biolaunch/pull/12)).
- Tools didn't open with Podman on a Mac (or Windows): the virtual display stopped
  with "the virtual display :100 did not start". Podman's virtual machine runs with
  SELinux on, which stopped the display from making its connection point; biolaunch
  now turns SELinux labelling off for its containers there, as it already did on
  Linux computers with SELinux
  ([#9](https://github.com/ccp-volume-em/biolaunch/pull/9)).
- With Podman on a Mac (or Windows), the browser page then said "missing remote
  username": Xpra 7 asks for an account name when it runs as root, as it does in
  Podman's virtual machine. biolaunch now tells Xpra to check only the session's
  one-time password, as on Linux
  ([#10](https://github.com/ccp-volume-em/biolaunch/pull/10)).
- Intel/AMD-only tools failed to start on Apple Silicon with recent Docker Desktop
  ("no matching manifest for linux/arm64"): biolaunch now asks for the Intel/AMD build
  explicitly.
- The display image works with Xpra 7.0, now xpra.org's long-term-support version,
  and is locked to the 7.0 series so a new Xpra can't break it unannounced.

### Development

- CI image builds fetch Ubuntu from `public.ecr.aws` and micromamba from `ghcr.io`
  (the same images as on Docker Hub, with identical digests), because Docker Hub's
  per-address download limit failed builds on GitHub's shared runners. Builds on your
  own computer still use Docker Hub; set `UBUNTU` / `MICROMAMBA` to change that
  ([#19](https://github.com/ccp-volume-em/biolaunch/pull/19)).
- The display and base images retry `apt` from `archive.ubuntu.com` when
  `security.ubuntu.com` is mid-sync or missing a package file, so these Ubuntu faults
  no longer fail image builds and the *engine* tests
  ([#17](https://github.com/ccp-volume-em/biolaunch/pull/17)).
- macOS tests run in their own *Tests (macOS)* workflow, with Python 3.12, on pull
  requests that change code, on `main` and nightly. A shortage of GitHub's macOS
  runners no longer fails the required *Tests* checks or the README badge. Linux and
  Windows still test Python 3.11–3.13
  ([#15](https://github.com/ccp-volume-em/biolaunch/pull/15),
  [#16](https://github.com/ccp-volume-em/biolaunch/pull/16)).
- The *Images* workflow builds and tests the display image natively on an ARM runner
  for every pull request, and publishes multi-platform (amd64 + arm64) images.
- Weekly *Newest Xpra* check: builds the display with the newest Xpra and runs the
  real-container tests, as early warning before moving to a new Xpra series.
- The real-container test no longer fails at random: it gives Docker a few seconds
  to remove stopped containers before checking that none are left.
- `START_HERE.md`, `AGENTS.md` and `data/README.md` describe biolaunch, not the
  analysis project the template starts from: no notebooks, Fiji-script or example-data
  instructions, and the folder list matches the repository
  ([#7](https://github.com/ccp-volume-em/biolaunch/pull/7)).
- The *Installers* workflow builds the Intel macOS disk image on the `macos-15-intel`
  runner: GitHub retired `macos-13`, so that job waited in the queue and never ran
  ([#14](https://github.com/ccp-volume-em/biolaunch/pull/14)).

[Unreleased]: https://github.com/ccp-volume-em/biolaunch/compare/v0.7.1...HEAD
[0.7.1]: https://github.com/ccp-volume-em/biolaunch/compare/v0.7.0...v0.7.1
[0.7.0]: https://github.com/ccp-volume-em/biolaunch/compare/v0.6.2...v0.7.0
[0.6.2]: https://github.com/ccp-volume-em/biolaunch/compare/v0.6.1...v0.6.2
[0.6.1]: https://github.com/ccp-volume-em/biolaunch/compare/v0.6.0...v0.6.1
[0.6.0]: https://github.com/ccp-volume-em/biolaunch/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/ccp-volume-em/biolaunch/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/ccp-volume-em/biolaunch/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/ccp-volume-em/biolaunch/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/ccp-volume-em/biolaunch/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/ccp-volume-em/biolaunch/releases/tag/v0.1.0
