# Fiji + MoBIE

[Fiji](https://imagej.net/software/fiji/) is ImageJ with a large set of plugins for
scientific image analysis. This image adds **[MoBIE](https://mobie.github.io)**, the
multimodal big-image browser: it views very large, multi-scale datasets (EM, light
microscopy, segmentations, tables) together, from your disk or streamed from the
web.

## At a glance

| | |
| --- | --- |
| In biolaunch | **Fiji + MoBIE** (`fiji-mobie`) |
| Versions | Fiji 2.16.1 with MoBIE |
| Image | `quay.io/rosalindfranklininstitute/fiji-mobie:latest` |
| Processor types | Intel/AMD only (emulated on Apple Silicon) |
| GPU | Not used |
| Ways to open it | A window, a browser tab, or Xpra (no JupyterLab) |
| Network | Yes: MoBIE streams remote OME-Zarr projects |

## Opening it

**In the app:** **Tools → Fiji + MoBIE → Open…**, add your data folder, then
**Launch**.

**From the command line:**

```bash
biolaunch run fiji-mobie --ro ~/em/HeLa-01 --work ~/results/fiji
```

## Working with your data

- In Fiji's file dialogs, look under `/data/<folder name>` for your data, and save to
  `/work`.
- **MoBIE**: **Plugins → MoBIE → Open → Open MoBIE Project…**. Projects can be a
  folder under `/data`, or a web address, for example a published project on GitHub or
  in the cloud. MoBIE then streams only the parts you look at.

## Tips

- **Say no to the Fiji Updater.** Fiji may offer to update itself when it starts.
  Updates can't be kept: the next session starts from the same image again. Decline
  it, so every session uses the same, recorded version.
- **Need extra update sites or plugins?** Make your own image on top of this one, so
  they're there every time, and colleagues get exactly the same set:
  [Make your own image with extra plugins](../tutorials/custom-images.md).
- **Macros and scripts**: keep them in your results folder (`/work`) or a data folder,
  and open them from there, so they're kept with your results and survive the
  session.
- **Large datasets**: MoBIE and BigDataViewer load only what's on screen, so they
  handle volumes far bigger than your memory. Opening a whole stack with
  **File → Open** loads all of it: use MoBIE or **Plugins → BigDataViewer** for big
  volumes.

## Learn more

- RFI container page: [Fiji with MoBIE](https://rosalindfranklininstitute.github.io/volume-em-container-documentation/software/fiji/)
- [Fiji documentation](https://imagej.net/software/fiji/)
- [MoBIE documentation](https://mobie.github.io)
- Questions about Fiji and MoBIE: the [image.sc forum](https://forum.image.sc/)
