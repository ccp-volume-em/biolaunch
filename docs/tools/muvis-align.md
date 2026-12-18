# muvis-align

[muvis-align](https://ccp-volume-em.github.io/muvis-align/) is a napari plugin for
registering and stitching large volume EM and light-microscopy datasets. It's built on
[multiview-stitcher](https://github.com/multiview-stitcher/multiview-stitcher). It
handles x-y stitching of tiles and z reconstruction across modalities, is designed for
datasets in the terabyte range, and reads and writes OME-Zarr throughout.

## At a glance

| | |
| --- | --- |
| In biolaunch | **muvis-align: registration and stitching** (`muvis-align`) |
| Version | muvis-align v0.8.1, with napari and Python 3.12 |
| Image | `quay.io/ccp-volume-em/muvis-align-xpra:v0.8.1` |
| Processor types | Intel/AMD only (emulated on Apple Silicon) |
| GPU | Not used |
| Memory | At least 16 GB. More helps: the plugin sizes its work to the memory it's given |
| Ways to open it | A window, a browser tab, or Xpra (no JupyterLab) |
| Network | Yes: napari can open remote OME-Zarr over HTTPS |

This image is packaged by CCP-volumeEM (`quay.io/ccp-volume-em`), from the
[muvis-align repository](https://github.com/ccp-volume-em/muvis-align).

## Opening it

**In the app:** **Tools → muvis-align: registration and stitching → Open…**, add your
data folder, then **Launch**. napari opens with the muvis-align panel docked on the
right.

**From the command line:**

```bash
biolaunch run muvis-align --ro ~/em/tiles --work ~/results/stitched
```

## Working with your data

- In the muvis-align panel, choose your input under `/data/<folder name>` and an output
  folder under `/work`.
- **Big datasets**: OME-Zarr input and output keep memory use down, because only the
  parts being worked on are read. Results are written as OME-Zarr.
- **Give it room**: registration and fusion of large datasets are memory- and
  processor-hungry. On a laptop, raise the container engine's memory (see
  [Troubleshooting](../troubleshooting.md)); for terabyte-scale data, use a workstation
  or the cluster.

## Tips

- **The image comes with its own Xpra, which biolaunch doesn't use.** Its built-in
  Xpra accepts connections from any computer on the network, with no password. So
  biolaunch starts napari directly and shows it with its own display, which listens
  only on your computer and uses a one-off password. You choose how to see it (a
  window, a browser tab or Xpra) as for any other tool.
- **On a Slurm cluster**, muvis-align's own `xpra-connect.sh` script is tuned for big
  jobs (it pins workers to cores and tunes memory). biolaunch works there too, with its
  usual safety checks and launch records. Use whichever your group prefers.

## Learn more

- [muvis-align documentation](https://ccp-volume-em.github.io/muvis-align/), including
  its [napari guide](https://ccp-volume-em.github.io/muvis-align/napari_guide/)
- [multiview-stitcher](https://github.com/multiview-stitcher/multiview-stitcher)
- Questions about muvis-align: its
  [GitHub issues](https://github.com/ccp-volume-em/muvis-align/issues)
