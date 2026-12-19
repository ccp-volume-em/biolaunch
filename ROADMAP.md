# Roadmap

What's left to do, most important first. Finished work moves to
[CHANGELOG.md](CHANGELOG.md). Link each item to its issue.

## Next

- [ ] Say when a tool crashes as it starts. When napari segfaulted under QEMU, the
      session still said it was running and the browser showed an empty desktop.
      Notice the tool's process ending and show the last lines of its output, with
      advice from `troubleshoot.py`.
- [ ] Keep core dumps out of the person's work folder: a crash under QEMU wrote an
      830 MB `qemu_python3.11_*.core` into `/work` (e.g. run tools with a core size
      limit of 0, or a working directory that isn't the shared folder).
- [ ] Tell people with an existing Podman machine without Rosetta (`podman machine
      inspect` reports `"Rosetta": false`, or the provider is `libkrun`) that
      Intel/AMD tools run under QEMU, and how to recreate the machine. The emulation
      note now says "Rosetta or QEMU" even when it could tell which.
- [ ] Only stop a Podman machine biolaunch really started. Closing the app shut down a
      machine created by hand after biolaunch had started an earlier one the same day
      (the "engine started by biolaunch" marker outlived that machine), cutting off a
      12 GB download. Record which machine was started, e.g. its creation time
      ([#50](https://github.com/ccp-volume-em/biolaunch/pull/50)).
- [ ] Check what the Intel macOS app does on an Apple Silicon Mac: running under
      Rosetta, it probably sees an `x86_64` processor, so it wouldn't create the
      Podman machine with Rosetta
      ([#50](https://github.com/ccp-volume-em/biolaunch/pull/50)).
- [ ] Check the napari-clemreg-empanada catalogue entry's `python:` path: it gives
      `/opt/Python-3.9.21/python`, but the `testing` image runs
      `/opt/venv/bin/python3.11`.
- [ ] Tell the RFI that their napari-clemreg-empanada `testing` image ships a pyarrow
      that needs NumPy 2 with NumPy 1.26.4: `import pyarrow` fails (pandas skips it,
      so napari still starts, but anything that needs pyarrow won't work).
- [ ] Test the RFI napari-clemreg-empanada image end to end on real hardware (Linux
      workstation with an NVIDIA GPU, a Mac, a Windows laptop, a Slurm cluster). In
      particular: a read-only system disk and an arbitrary user ID. Set
      `readonly_rootfs: false` for tools that need it. The catalogue now uses the
      RFI's `testing` build: also check JupyterLab mode with its Python
      (`/opt/venv/bin/python`), and whether aiod-napari's Nextflow workflows run in
      biolaunch's locked-down container.
- [ ] Pin every catalogue image to a digest (`biolaunch pin`), then turn on
      `require_pinned` in the example site policy. *(napari done.)*
- [ ] Decide whether to add an advanced "other tag…" box to the launch window, for
      tags not in the catalogue's `versions:` list, switched off by site policy and
      always off with `require_pinned`
      ([#32](https://github.com/ccp-volume-em/biolaunch/pull/32)).
- [ ] Run the `engine` tests with Podman as well as Docker in CI. *(Docker done: the
      display image is built with Xpra 7.0 LTS and tested on every PR; a weekly
      check tests the newest Xpra.)*
- [ ] Publish the display image to a registry (immutable version tags), and make it
      the default `display_image`.
- [ ] Check the macOS app opens on macOS 14.4 and 15, not only on 26. The Qt
      package says it supports macOS 14, but some of its files in the app are marked
      as built for macOS 26. Nobody has tried an older Mac yet.
- [ ] `biolaunch doctor` on Windows crashes with `UnicodeEncodeError` when its output
      is redirected (the ✓/✗ symbols aren't in the cp1252 console encoding). Found by
      the installers' smoke test, which ends in `|| true` and so doesn't fail; make it
      fail on a crash once this is fixed.
- [ ] Code-sign the Windows installer, and sign and notarise the macOS app.
- [ ] Try the *Container engine* page of the Windows installer on a clean Windows 10
      and 11 (with and without `winget`, with and without administrator rights), and
      the first-start offer on a Mac without Podman Desktop. Neither has been run yet.
- [ ] Decide whether to offer a macOS `.pkg` as well as the `.dmg`, for institutes
      that deploy software with Jamf or Intune. It needs a separate "Developer ID
      Installer" certificate.
- [ ] Decide how to keep the Intel macOS `.dmg` after August 2027, when GitHub stops
      offering Intel (x86_64) Mac runners (`macos-15-intel` is the last). Options:
      cross-build x86_64 on Apple Silicon (an x86_64 Python under Rosetta, or a
      universal2 build), or stop offering an Intel download.
- [ ] Usability test with biologists on managed laptops; simplify whatever confuses
      them.
- [ ] Confirm the network-by-default decision: write the reasons in
      `docs/decisions.md` (the entry is still "to be confirmed"), or go back to
      per-tool `network: true` ([#24](https://github.com/ccp-volume-em/biolaunch/pull/24)).
- [ ] Try ilastik opening a remote OME-Zarr (e.g. from the BioImage Archive) in a
      real session. So far only the dry run is checked
      ([#24](https://github.com/ccp-volume-em/biolaunch/pull/24)).
- [ ] Check the Fiji + MoBIE entry with the Java settings from
      [#28](https://github.com/ccp-volume-em/biolaunch/pull/28) and
      [#44](https://github.com/ccp-volume-em/biolaunch/pull/44): it starts, keeps its
      settings between sessions, and Fiji reports about three quarters of the engine's
      memory (*Edit → Options → Memory & Threads*). #44 was checked only with Fiji's
      Java on its own, not a full launch.
- [ ] Confirm the Java heap share (75%) and Fiji + MoBIE's 8 GB minimum: both are
      still "to be confirmed" in `docs/decisions.md`
      ([#35](https://github.com/ccp-volume-em/biolaunch/pull/35)).
- [ ] Try the IMOD 3dmod and etomo entries on Linux, Windows and a cluster (so far
      only an Apple Silicon Mac).
- [ ] The *Microscopy Image Browser 2* entry (`mib2`) uses `mib-container:latest`,
      which the RFI now says is MIB 3. Decide whether to rename the entry, or offer
      MIB 3 and MIB 2 (`mib2-29102-r2024a`) as two `versions:` of one entry, each
      pinned, as napari now does.
- [ ] Check MIB starts in biolaunch. The RFI runs it with
      `AGREE_TO_MATLAB_RUNTIME_LICENSE=yes`, and biolaunch doesn't set that (catalogue
      entries can't set environment variables yet).
- [ ] Try the first-download progress
      ([#49](https://github.com/ccp-volume-em/biolaunch/pull/49)) with a real
      multi-GB tool from the app, on Docker Desktop (Mac), Docker and Podman on Linux,
      and Windows. So far only checked with a small image through the Podman machine's
      API on a Mac.
- [ ] Show byte progress on Windows too: Docker Desktop and Podman there offer their
      API on a named pipe, which biolaunch doesn't read yet, so Windows gets a busy
      bar ([#49](https://github.com/ccp-volume-em/biolaunch/pull/49)).
- [ ] Show progress while the display image is downloaded or built (first launch in
      Xpra and browser modes). It still happens silently, under *"check the display
      image is up to date"*.
- [ ] All six standard images are published for Intel/AMD only (`linux/amd64`), so
      Apple Silicon and ARM computers emulate them. Ask the RFI about `linux/arm64`
      builds, and add `platforms:` to the catalogue entries that get one.

## Documentation website

The site is live at <https://ccp-volume-em.github.io/biolaunch/>: `docs/`, built with
Material for MkDocs, grouped by what readers need (see docs/development.md), and
published from `main` by the *Docs* workflow.

- [ ] Move the build to Zensical before Material for MkDocs reaches end of life (May
      2027). Zensical already builds this site unchanged.
- [ ] Once there are releases, keep each release's documentation available (a version
      menu), so instructions always match the version people installed.
- [ ] Screenshots or short screen recordings for each tutorial and each tool page
      (public data only), and more step-by-step pages split out of the user guide as it
      grows (e.g. sharing folders, Slurm).
- [ ] Check the tool pages' instructions in a real session of each tool (menu paths,
      where projects and settings are saved, Volume Segmantics' commands), and keep
      their versions in step with the catalogue.
- [ ] Add a contact address to `.github/SECURITY.md` (it has a placeholder), and turn
      on private vulnerability reporting (Settings → Advanced Security), which
      `SECURITY.md` mentions but is off. Then point *Reporting a problem → Security
      problems* on the Troubleshooting page at it.
- [ ] A CCP-volumeEM landing page (`ccp-volume-em.github.io`) linking biolaunch, the
      project template and the good practice guide, if there isn't one already.

## Interoperability principles (apply to all new work)

- [ ] **Follow BioContainers conventions** for everything we publish: OCI images on
      quay.io, immutable `<version>--<build>` tags (never `latest`), BioContainers
      metadata labels plus OCI annotations, and a ready-made Apptainer SIF next to
      every OCI image. Command-line tools go to Bioconda/BioContainers rather than
      our own registry. *(Started: labels, tags, `images.yml`, BioContainers search
      and add, CVMFS/SIF use. See docs/interoperability.md.)*
- [ ] **Publish to `quay.io/ccp-volume-em`** (free plan, public repositories):
      create the public repositories and a robot account, set `PUBLISH_IMAGES`, and
      check that SIF push over `oras://` works on quay.io.
- [ ] Register our GUI images in the BioContainers registry / bio.tools, with
      `extra.identifiers.biotools` filled in.
- [ ] Accept Seqera Containers (Wave) references alongside BioContainers, as nf-core
      is moving to them; offer multi-architecture (amd64 + arm64) builds so Apple
      Silicon runs natively. *(Started: native-build selection and emulation warnings,
      multi-platform `images/` builds and publishing. Still to do: check the arm64
      napari/torch images on real ARM hardware; ARM SIFs; a CUDA torch build for ARM
      GPU servers.)*
- [ ] Use GA4GH TRS for our own catalogue (serve `catalog.yaml` as a TRS endpoint),
      so Galaxy, Nextflow and other tools can discover our images.

## Stretch goal: end-to-end multimodal pipelines with Nextflow

Experiments increasingly combine imaging, bioinformatics and statistics. The aim is
to let biologists chain tools into reproducible pipelines without writing workflow
code. *(Done so far: `biolaunch export nextflow` maps every catalogue tool to a
Nextflow label with the same containers and safety settings.)*

- [ ] **Phase 1, shared foundations:** test the exported config with real Nextflow
      on Docker, Podman and Apptainer/Slurm. Add GPU (`accelerator`) and resource
      defaults per tool. Document using nf-core modules and our GUI tools in the same
      pipeline.
- [ ] **Phase 2, launch records → pipeline steps:** turn a launch record (tool,
      exact digest, folders, command) into a Nextflow process, so an analysis
      explored interactively becomes a repeatable batch step. Write a provenance
      file (RO-Crate) per run, combining launch records and Nextflow's reports.
- [ ] **Phase 3, interactive checkpoints:** let a pipeline pause for a human GUI
      step (e.g. proofreading a segmentation in napari) using biolaunch's browser
      mode on the cluster, then resume with the edited result.
- [ ] **Phase 4, a friendly front end:** a pipeline builder in the desktop app (pick
      tools, connect inputs and outputs, check formats such as OME-Zarr, AnnData,
      BAM), run on a laptop, a workstation or HPC through Nextflow, with
      progress and resource use in the Running tab. Consider Seqera Platform /
      nf-core launch schemas rather than building everything ourselves.
- [ ] **Phase 5, community pipelines:** template pipelines for common multimodal
      studies (e.g. CLEM + spatial transcriptomics), contributed back to nf-core
      where they fit.

## Custom images: add plugins to Fiji and napari, then share them

Let users install plugins and save the result as a new, named and tagged image that
others can install. Until then, the tutorial
[Make your own image with extra plugins](docs/tutorials/custom-images.md) does the same
by hand. Build each one from a **recipe** (the exact original image
plus the exact plugins), not a snapshot of a running container: tools run with a
read-only system disk, Apptainer can't save running containers, and a recipe can be
reviewed, rebuilt and moved onto a newer base. Each custom image adds one thin layer,
so the original's layers stay shared on disk.

- [ ] **Phase 1: recipes and building.** Recipe format (base image by digest, plugins
      by exact version). `biolaunch extend <tool> --pip … --name … --tag …` builds
      one layer `FROM` the base, with a constraints file so plugins can't silently
      upgrade the tool's own packages. BioContainers/OCI labels record the base
      digest, recipe, author and date. A start-up check confirms the plugins load. The
      image is added to the user's catalogue, marked *custom*.
- [ ] **Phase 2: napari install session.** **Customise…** in the app starts the tool
      with internet access (clearly warned) and a private writable folder
      (`PYTHONUSERBASE`), so napari's own plugin manager works. On closing, show what
      changed, flag anything not reproducible (local files, unpinned git), then ask
      for a name and tag and build. Check first that this works in external images
      (e.g. the RFI napari-clemreg-empanada image).
- [ ] **Phase 3: Fiji.** A writable copy of the Fiji folder (pre-filled volume, or an
      Apptainer overlay) for *Help → Update…*. Update sites always serve their latest
      files, so save the changed files themselves, with checksums, as the new layer,
      and record the update sites as provenance. Check the layer size with large
      sites (e.g. MoBIE).
- [ ] **Phase 4: sharing.** Share the recipe file (others build it in minutes);
      export an image archive or SIF for offline machines and clusters; push to a
      registry the user has an account for (login kept in the engine's credential
      store). For `quay.io/ccp-volume-em`: open a pull request adding the recipe, so
      the *Images* workflow builds, tests and publishes it after review.
- [ ] **Phase 5: HPC and administrators.** Build on HPC with Apptainer; site policy
      `allow_custom_images`, an optional plugin allowlist and `allowed_registries`;
      show the recipe before first use of someone else's image; signing (cosign) and
      signature checks.
- Decisions for the maintainers (record in docs/decisions.md once made): who may
  publish to `quay.io/ccp-volume-em` (proposed: only via a reviewed pull request);
  whether install sessions may install anything or only allowlisted plugins on
  managed sites; whether saving Fiji's files (bigger layers, reproducible) is
  acceptable.

## Later

- [ ] Launch on a remote machine or cluster from the laptop app (SSH), with the tunnel
      set up automatically.
- [ ] Open OnDemand batch-connect app template.
- [ ] GPU-accelerated 3D in browser mode (VirtualGL in the display sidecar).
- [ ] Per-session disk-write monitoring for `/work`.
