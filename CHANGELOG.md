# Changelog

All notable changes to this project are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project follows [Semantic Versioning](https://semver.org/).
Sections: Added, Changed, Deprecated, Removed, Fixed, Security, and
Development (tests, CI and developer docs).

## [Unreleased]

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
- If the virtual display can't start, biolaunch says so at once (instead of after a
  minute) and shows the last lines of Xpra's own log, ready to send to IT.

### Fixed

- The display image works with Xpra 7.0, now xpra.org's long-term-support version,
  and is locked to the 7.0 series so a new Xpra can't break it unannounced.

### Development

- Weekly *Newest Xpra* check: builds the display with the newest Xpra and runs the
  real-container tests, as early warning before moving to a new Xpra series.

[Unreleased]: https://github.com/ccp-volume-em/biolaunch/commits/main
