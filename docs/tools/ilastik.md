# ilastik

[ilastik](https://www.ilastik.org) segments and classifies images with interactive
machine learning. You paint a few example pixels or objects, ilastik trains a
classifier, and you see the result straight away and correct it. Its workflows include
pixel classification, autocontext, object classification, carving and tracking.

## At a glance

| | |
| --- | --- |
| In biolaunch | **ilastik 1.4.2** (`ilastik`) |
| Version | ilastik 1.4.2, GPU build |
| Image | `quay.io/ccp-volume-em/ilastik:1.4.2-gpu` |
| Processor types | Intel/AMD only (emulated on Apple Silicon) |
| GPU | Recommended: an NVIDIA card speeds up neural-network workflows. Classic pixel classification runs on the processor |
| Ways to open it | A window, a browser tab, or Xpra (no JupyterLab) |
| Network | Yes: ilastik can open remote OME-Zarr over HTTPS |

This image is packaged by CCP-volumeEM (`quay.io/ccp-volume-em`), not the RFI, but is
documented on the RFI site alongside the others.

## Opening it

**In the app:** **Tools → ilastik 1.4.2 → Open…**, add your data folder, then
**Launch**.

**From the command line:**

```bash
biolaunch run ilastik --ro ~/em/HeLa-01 --work ~/results/ilastik
```

**Applying a trained project to many files, with no window** (e.g. in a cluster job):
ilastik has a *headless* mode that runs a saved project on new data. Run it through
biolaunch with `--mode headless`, followed by `--` and ilastik's own headless command
(see ilastik's
[headless operation](https://www.ilastik.org/documentation/basics/headless) guide).
Give paths as they appear inside the container (`/data/…`, `/work/…`).

## Working with your data

- **Save the ilastik project (`.ilp`) in `/work`.** The project records where its
  input data is. If you open the same data again from the same
  `/data/<name>` path, the project finds it again. Keep the folder names in the launch
  window the same between sessions (the **Appears in the tool as** column), or save
  the set-up to **★ Quick Access**.
- **Large volumes**: ilastik works best on chunked formats (HDF5, N5, OME-Zarr). It
  can copy the data into the project file; for big volumes, keep it as a link instead.

## Tips

- **Same as last time** in the Tools tab reopens ilastik with the same folders, so your
  project's data paths still work.
- **Train on a crop, apply to everything.** Train the classifier interactively on a
  small representative region, then run the full volume or a batch with no window
  (above), on a workstation or the cluster.

## Learn more

- RFI container page: [ilastik](https://rosalindfranklininstitute.github.io/volume-em-container-documentation/software/ilastik/)
- [ilastik documentation](https://www.ilastik.org/documentation/)
- Questions about ilastik: the [image.sc forum](https://forum.image.sc/)
