# IMOD

[IMOD](https://bio3d.colorado.edu/imod/) is a set of programs for electron tomography:
aligning tilt series, reconstructing tomograms, and viewing, segmenting and modelling
3D data. biolaunch has two entries for the same IMOD image:

- **IMOD etomo: tomogram reconstruction** opens **etomo**, IMOD's step-by-step
  interface that takes you from a tilt series to a tomogram. etomo opens 3dmod,
  midas and the other IMOD programs itself as you go.
- **IMOD 3dmod viewer** opens **3dmod** alone, for viewing image stacks and
  tomograms and drawing models.

## At a glance

| | |
| --- | --- |
| In biolaunch | **IMOD etomo: tomogram reconstruction** (`imod-etomo`), **IMOD 3dmod viewer** (`imod`) |
| Version | IMOD 5.1.2, built with CUDA 12 |
| Image | `quay.io/rosalindfranklininstitute/imod-container:latest` |
| Processor types | Intel/AMD only (emulated on Apple Silicon) |
| GPU | Recommended: an NVIDIA card whose driver supports CUDA 12.0 or later. Reconstruction works without one, more slowly |
| Ways to open it | A window, a browser tab, or Xpra (no JupyterLab) |

## Opening it

**In the app:** **Tools → IMOD etomo: tomogram reconstruction → Open…** (or **IMOD
3dmod viewer**), add the folder with your tilt series, then **Launch**.

**From the command line:**

```bash
biolaunch run imod-etomo --rw ~/tomo/grid3 --work ~/results/tomo
biolaunch run imod --ro ~/tomo/grid3
```

**Another IMOD program, or a script, with no window** (e.g. on a cluster):

```bash
biolaunch run imod --mode headless --rw ~/tomo/grid3 -- batchruntomo -directive /data/grid3/batch.adoc
```

## Working with your data

etomo **writes its working files next to the tilt series**: the `.com` scripts, logs,
aligned stacks and the tomogram all go in the dataset's folder. So:

- Share the folder that holds the tilt series **read-write** (**Read-write** in the
  launch window, or `--rw` on the command line), or
- copy the tilt series into your results folder first, and work in `/work`.

In etomo's file dialogs, your folders are under `/data/<folder name>` and `/work`.

## Tips

- **One session is enough.** Programs that etomo opens (3dmod, midas, ctfplotter…)
  run in the same container and share its folders. You don't need to launch 3dmod
  separately.
- **GPU reconstruction** is much faster for large tomograms. On a computer without an
  NVIDIA GPU, IMOD falls back to the processor.
- **Long reconstructions on a cluster**: run etomo in a browser tab inside a job, or
  run `batchruntomo` with no window (above). See
  [Usage → HPC](../usage.md#on-an-hpc-cluster).
- **3dmod in a browser tab** works well for checking a reconstruction. For heavy model
  editing, **Windows on this screen** (Linux) or **Xpra** feel more responsive.

## Known issues

- The RFI is still collecting reports from users of this image. If something doesn't
  work, please [report it](../troubleshooting.md#reporting-a-problem).

## Learn more

- RFI container page: [IMOD](https://rosalindfranklininstitute.github.io/volume-em-container-documentation/software/imod/)
- [IMOD home page and documentation](https://bio3d.colorado.edu/imod/), including the
  etomo tutorial
- Questions about IMOD itself: the IMOD mailing list (see the IMOD home page) or the
  [image.sc forum](https://forum.image.sc/)
