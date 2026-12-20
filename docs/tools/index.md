# Standard tools

biolaunch comes with a curated set of volume EM and CLEM tools. Most are packaged by the
[Rosalind Franklin Institute (RFI)](https://rosalindfranklininstitute.github.io/volume-em-container-documentation/)
as part of CCP-volumeEM. ilastik and muvis-align are packaged by CCP-volumeEM. biolaunch uses the images
**unchanged**: it adds the display, the folder checks and the launch records around
them.

Each page below says what the tool is for, how biolaunch opens it, what it needs, and
tips for using it. It links to the RFI page for that container and to the tool's own
documentation.

| Tool | For | Window | GPU | Page |
| --- | --- | --- | --- | --- |
| napari + CLEM-Reg + Empanada | Viewing EM, CLEM registration, deep-learning segmentation | Yes | Recommended | [napari](napari-clemreg-empanada.md) |
| Fiji + MoBIE | General image analysis; browsing big multimodal datasets | Yes | No | [Fiji + MoBIE](fiji-mobie.md) |
| IMOD | Tomogram reconstruction (etomo) and viewing/modelling (3dmod) | Yes | Recommended | [IMOD](imod.md) |
| Microscopy Image Browser | Segmentation and annotation of large 3D volumes | Yes | Recommended | [MIB](mib.md) |
| Volume Segmantics | Training and applying 2D U-Nets to 3D volumes | No (command line) | Required | [Volume Segmantics](volume-segmantics.md) |
| ilastik | Interactive machine-learning pixel and object classification | Yes | Recommended | [ilastik](ilastik.md) |
| muvis-align | Stitching and registering large EM and LM datasets (OME-Zarr) | Yes | No | [muvis-align](muvis-align.md) |

## What every tool page covers

- **At a glance**: versions, the container image, what it needs.
- **Opening it**: in the app and from the command line.
- **Working with your data**: where your folders appear inside the tool.
- **Tips** and **known issues** for that tool.

## Things that apply to every tool

- **Your data** appears inside the tool under `/data/<folder name>`, read-only.
  Save results to **`/work`**, your results folder. See
  [Using biolaunch](../usage.md#launching-a-tool).
- **Processor type**: every standard image is currently built only for **Intel/AMD**
  processors (`linux/amd64`). On an Apple Silicon Mac or another ARM computer they run
  under emulation: slower, and without the GPU. See
  [Tips: ARM and Intel/AMD](../tips.md#arm-and-intelamd-processors).
- **GPU** means an **NVIDIA** graphics card, on Linux or Windows. Macs, and AMD or Intel
  graphics, can't be used for the GPU features.
- **Versions**: napari offers two versions, each pinned to an exact build: choose one
  under **Version** in the launch window, where ★ marks the recommended one. The other
  tools use each image's `latest` tag until they are pinned too. Your launch record
  always notes the exact version (`image_digest`) you ran, so you can cite and repeat
  it.
- **Messages a tool prints**, such as a plugin's progress, model downloads, warnings
  and errors, appear in **Running** → **Show log**, which updates live. See
  [Following what the tool prints](../usage.md#following-what-the-tool-prints).
- **First launch** downloads the image: several GB, so allow time and disk space. Later
  launches start in seconds.

## Other tools

- **Add plugins** to napari or Fiji, and share the result:
  [Make your own image with extra plugins](../tutorials/custom-images.md).
- **Command-line tools from BioContainers**: **Tools → Add from BioContainers…**, or
  `biolaunch biocontainers search NAME`.
- **Your own catalogue**: add entries to `catalog.yaml` in your settings folder (same
  format as the built-in catalogue). Administrators can add tools for everyone (see the
  [Administrator guide](../admin.md)).
