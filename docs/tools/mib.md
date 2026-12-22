# Microscopy Image Browser (MIB)

[Microscopy Image Browser](https://mib.helsinki.fi) (MIB) is a program for segmenting,
annotating and analysing large 2D and 3D microscopy images, with manual tools,
semi-automatic methods and deep learning. Recent versions include Segment Anything
(SAM2) for interactive segmentation.

## At a glance

| | |
| --- | --- |
| In biolaunch | **Microscopy Image Browser 2** (`mib2`) |
| Image | `quay.io/rosalindfranklininstitute/mib-container:latest` |
| Processor types | Intel/AMD only (emulated on Apple Silicon) |
| GPU | Recommended: some segmentation features can use an NVIDIA card. Not needed for most work |
| Ways to open it | A window, a browser tab, or Xpra (no JupyterLab) |
| Licence | MIB is compiled with MATLAB. Using it means accepting the MATLAB Runtime licence |

!!! note "Which MIB version?"

    The catalogue entry is called *Microscopy Image Browser 2*, but it uses the
    image's `latest` tag. The RFI says `latest` now holds **MIB 3**. Check the
    version in MIB's **Help → About** and in your launch record (`image_digest`).
    The RFI also publishes MIB 2 under its own tag (`mib2-29102-r2024a`): your
    administrator, or you in your own catalogue, can add an entry for it.

## Opening it

**In the app:** **Tools → Microscopy Image Browser 2 → Open…**, add your data folder,
then **Launch**. MIB takes a little longer to start than other tools: the MATLAB
Runtime unpacks itself first.

The first time, biolaunch asks you to accept the
[MATLAB Runtime licence](https://mib.helsinki.fi/Matlab_MCR_license.txt). MIB can't
start without it. You don't need your own MATLAB licence. Your answer is remembered in
`licences.yaml` in your settings folder.

**From the command line:**

```bash
biolaunch run mib2 --ro ~/em/HeLa-01 --work ~/results/mib
```

The first time, run it in a terminal where you can answer the licence question. A batch
job can't ask, so it stops and says so. `--yes` doesn't accept the licence for you.

## Working with your data

- In MIB, open your data from `/data/<folder name>` and save models, masks and
  annotations to `/work`.
- By default MIB loads the whole dataset into memory. For very large volumes, open a
  cropped or downsampled region, use MIB's virtual-stack mode, or give the tool more memory (**More options → Memory limit**,
  and on Windows or macOS the engine's memory, see
  [Installing Podman](../install-podman.md#give-the-engine-enough-memory-and-disk)).

## Tips

- **Can't see MIB's menus?** Its window is about 1000 pixels high, so on a smaller screen
  or remote desktop the top can be hidden. Click in the MIB window and press **Alt+F10**
  to maximise it (on some desktops, **Super+Up**; Super is the Windows key). With a
  remote desktop, you can also connect with a taller screen, at least 1100 pixels.
- **Save your work to `/work` often.** Anything saved inside the container itself is
  lost when the session ends.
- **Deep learning** (training networks in MIB) needs an NVIDIA GPU to be practical.
  Prepare training data on a laptop, then train on a workstation or the cluster.

## Learn more

- RFI container page: [MIB](https://rosalindfranklininstitute.github.io/volume-em-container-documentation/software/mib/)
- [MIB home page and documentation](https://mib.helsinki.fi)
- Questions about MIB: the [image.sc forum](https://forum.image.sc/)
