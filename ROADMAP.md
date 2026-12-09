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
- [ ] Build the display image with Xpra 6 (xpra.org LTS) in CI, and run the `engine`
      tests there (Docker and Podman).
- [ ] Publish the display image to a registry (immutable version tags), and make it
      the default `display_image`.
- [ ] Code-sign the Windows installer, and sign and notarise the macOS app.
- [ ] Usability test with biologists on managed laptops; simplify whatever confuses
      them.

## Later

- [ ] Launch on a remote machine or cluster from the laptop app (SSH), with the tunnel
      set up automatically.
- [ ] Open OnDemand batch-connect app template.
- [ ] GPU-accelerated 3D in browser mode (VirtualGL in the display sidecar).
- [ ] Per-session disk-write monitoring for `/work`.
