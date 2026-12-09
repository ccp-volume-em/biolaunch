# Roadmap

What's left to do, most important first. Finished work moves to
[CHANGELOG.md](CHANGELOG.md). Link each item to its issue.

## Next

- [ ] Test the RFI napari-clemreg-empanada image end to end on real hardware (Linux
      workstation with an NVIDIA GPU, a Mac, a Windows laptop, a Slurm cluster). In
      particular: a read-only system disk and an arbitrary user ID. Set
      `readonly_rootfs: false` for tools that need it.
- [ ] Pin every catalogue image to a digest (`biolaunch pin`), then turn on
      `require_pinned` in the example site policy.
- [ ] Run the `engine` tests with Podman as well as Docker in CI. *(Docker done: the
      display image is built with Xpra 7.0 LTS and tested on every PR; a weekly
      check tests the newest Xpra.)*
- [ ] Publish the display image to a registry (immutable version tags), and make it
      the default `display_image`.
- [ ] Code-sign the Windows installer, and sign and notarise the macOS app.
- [ ] Usability test with biologists on managed laptops; simplify whatever confuses
      them.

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
      Silicon runs natively.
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

## Later

- [ ] Launch on a remote machine or cluster from the laptop app (SSH), with the tunnel
      set up automatically.
- [ ] Open OnDemand batch-connect app template.
- [ ] GPU-accelerated 3D in browser mode (VirtualGL in the display sidecar).
- [ ] Per-session disk-write monitoring for `/work`.
