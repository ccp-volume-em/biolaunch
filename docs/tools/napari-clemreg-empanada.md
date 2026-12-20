# napari + CLEM-Reg + Empanada

[napari](https://napari.org) is a fast viewer for large 2D and 3D images, extended with
plugins. This image adds three plugins for volume EM:

- **CLEM-Reg** registers light-microscopy (fluorescence) volumes to EM volumes
  automatically, by matching point clouds from segmented mitochondria in both.
- **Empanada** segments 2D and 3D EM with deep learning (panoptic segmentation, e.g.
  mitochondria), with ready-trained models and fine-tuning.
- **aiod-napari** (AI on Demand) runs ready-made segmentation models and workflows
  from inside napari.

## At a glance

| | |
| --- | --- |
| In biolaunch | **napari + CLEM-Reg + Empanada** (`napari-clemreg-empanada`) |
| Versions | **★ `testing` (recommended)**: the RFI's current build (27 November 2026), with CLEM-Reg version 2, empanada-napari and aiod-napari, on Python 3.11. **`latest`**: the 2025 build, with napari 0.4.18, CLEM-Reg 0.2.1 and empanada-napari 1.2, on Python 3.9. For exact package versions, run `pip list` in JupyterLab mode |
| Image | `quay.io/rosalindfranklininstitute/napari-clemreg-empanada`, each version pinned to one exact build |
| Download | About 5.6 GB (`testing`) or 4.0 GB (`latest`) |
| Processor types | Intel/AMD only (emulated on Apple Silicon) |
| GPU | Recommended: NVIDIA, for Empanada and CLEM-Reg's segmentation. napari itself doesn't need one |
| Memory | At least 16 GB |
| Ways to open it | A window, a browser tab, Xpra, or **JupyterLab** |
| Network | Yes: Empanada downloads its models the first time you use them |

## Opening it

**In the app:** **Tools → napari + CLEM-Reg + Empanada → Open…**, add your data folder,
then **Launch**. napari opens with both plugins in the **Plugins** menu.

**From the command line:**

```bash
biolaunch run napari-clemreg-empanada --ro ~/em/HeLa-01 --work ~/results/clem
```

**In JupyterLab:** choose *JupyterLab* under **Show it**
(`--mode jupyter`). Notebooks use the image's own Python 3.11, with napari and the
plugins importable, and napari's window opens in a second browser tab. The first time,
biolaunch installs JupyterLab for this image, which takes a few minutes.

## Choosing a version

The launch window's **Version** list offers both builds. Keep **★ testing** for new
work. Choose **latest** to carry on with, or repeat, a project started with the 2025
build: CLEM-Reg 2 and the newer Empanada can give different results. On the command
line, add `--tag latest`. Relaunching from a launch record (**Recent → Launch again**)
picks the version that record used.

## Working with your data

- In napari, **File → Open File(s)…** and look under `/data/<folder name>`. Save
  layers and results to `/work`.
- **Big volumes**: open OME-Zarr or other chunked formats where you can, so napari
  loads only what's on screen. Converting a large TIFF stack to OME-Zarr first is
  usually worth it.
- **Remote data**: napari can open OME-Zarr over HTTPS (for example from the
  BioImage Archive) directly, without downloading the whole volume.

## Tips

- **Use a computer with an NVIDIA GPU for segmentation.** Empanada's inference and
  training, and CLEM-Reg's segmentation step, are many times faster on a GPU. Viewing
  and annotating work fine without one, so you can do those on a laptop and run the
  heavy steps on a workstation or the cluster.
- **Follow the segmentation in Show log.** CLEM-Reg's segmentation runs MitoNet through
  a Nextflow pipeline (Segment-Flow), which reports only to the terminal: setting up
  its Python environment and downloading the model (first run only, which takes several
  minutes), then its progress table (`runModel … 2 of 4`) and any errors. Open
  **Running** → **Show log** before you start, and keep it open while it runs. See
  [Following what the tool prints](../usage.md#following-what-the-tool-prints).
- **Empanada models** are downloaded once and kept in the tool's own settings folder,
  so later sessions start straight away. **Storage → Tool settings & caches** shows
  how much space they use.
- **Browser and Xpra modes draw 3D on the processor.** That's fine for most data, but
  large 3D renderings are smoother in **Windows on this screen** on a Linux
  workstation, which uses the GPU directly.
- **Need another plugin?** Build your own image on top of this one:
  [Make your own image with extra plugins](../tutorials/custom-images.md).

## Known issues

- **The recommended version is a testing build.** The RFI publishes it ahead of a
  numbered release, so expect rough edges. If something that worked in the older build
  doesn't now, choose **latest** to carry on, and please
  [report it](../troubleshooting.md#reporting-a-problem). biolaunch pins one exact build
  of each version, so neither changes under you; new builds arrive with biolaunch
  updates.

- **Without an NVIDIA GPU** (including every Mac), biolaunch warns that the GPU
  features *may fail or be slow*. napari itself works. Empanada and CLEM-Reg's
  segmentation may be very slow or fail.
- **"Unable to find target for this triple"** means the plugin couldn't see a GPU.
  Check the GPU line in **Setup check**, and see
  [Troubleshooting → GPU](../troubleshooting.md#gpu).
- **On Apple Silicon** the image runs under emulation. Expect start-up and
  segmentation to be noticeably slower; turn on Rosetta (see
  [Tips](../tips.md#arm-and-intelamd-processors)).

## Learn more

- RFI container page: [Napari with CLEM-Reg and Empanada](https://rosalindfranklininstitute.github.io/volume-em-container-documentation/software/napari/)
- [napari documentation](https://napari.org)
- [CLEM-Reg](https://github.com/krentzd/napari-clemreg) on GitHub
- [Empanada documentation](https://empanada.readthedocs.io)
- Questions about napari and its plugins: the [image.sc forum](https://forum.image.sc/)
