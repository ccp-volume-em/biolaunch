# biolaunch

[![Tests](https://github.com/ccp-volume-em/biolaunch/actions/workflows/tests.yml/badge.svg)](https://github.com/ccp-volume-em/biolaunch/actions/workflows/tests.yml)

**Documentation: <https://ccp-volume-em.github.io/biolaunch/>.** How to install
biolaunch and a container engine, a tour of the app, a page for each tool,
troubleshooting, and the administrator guide.

Open curated bioimage-analysis tools (napari, Fiji, ilastik, IMOD, …) packaged as
containers. They run on your laptop, a lab workstation, an HPC cluster or a cloud
machine, with their windows on your screen or in a web browser. You don't need to
learn Docker. biolaunch starts and stops everything for you, shows you what is
running and how much memory it uses, and keeps your data safe. It also writes down
exactly what ran, so you can repeat it.

```text
├── src/biolaunch/        the launcher: desktop app (gui/), command line, engine handling
├── images/               container recipes: the shared display image, layered tool images
├── packaging/            installers for Windows, macOS and Linux
├── examples/             site settings, an HPC job script, the admin sudo rule
├── docs/                 user guide, troubleshooting, admin guide, design, decision log
├── tests/                tests (tests/repository/: the template's checks on the repository)
├── guidance/             the CCP-volumeEM good-practice guide, distilled
└── .github/              how to contribute, and the checks and builds that run on GitHub
```

## Installation

<!-- The text between the --8<-- markers also appears on the documentation
site (docs/getting-started.md), so it's written only once. Keep links out of
it: they would break on the site. -->
<!-- --8<-- [start:install] -->
You need two things: **biolaunch** itself, and a **container engine**. The
container engine is the program that actually runs the tools. biolaunch starts
and stops it for you, so you never have to use it directly.

| Your computer | 1. Container engine (once) | 2. biolaunch |
| --- | --- | --- |
| Windows 10/11 | Podman Desktop (free). Needs administrator rights once, to switch on WSL 2. | [`biolaunch-windows-setup.exe`](https://github.com/ccp-volume-em/biolaunch/releases/latest/download/biolaunch-windows-setup.exe): no administrator rights needed |
| macOS 14.4+ | Apple Silicon: Podman Desktop (free). Intel: Docker Desktop (your institute may need a licence) | [`biolaunch-macos-arm64.dmg`](https://github.com/ccp-volume-em/biolaunch/releases/latest/download/biolaunch-macos-arm64.dmg) (Apple Silicon) or [`…-x86_64.dmg`](https://github.com/ccp-volume-em/biolaunch/releases/latest/download/biolaunch-macos-x86_64.dmg) (Intel) |
| Linux desktop | Podman (ask IT), or Apptainer (you can install it yourself) | [`biolaunch-linux-x86_64.AppImage`](https://github.com/ccp-volume-em/biolaunch/releases/latest/download/biolaunch-linux-x86_64.AppImage), or the one-line installer |
| HPC cluster | Apptainer, usually already installed | The one-line installer, with `--no-gui` (no administrator rights needed) |

The links download the newest release. Older versions, release notes and a
`SHA256SUMS` file to check the downloads are on the project's
[Releases](https://github.com/ccp-volume-em/biolaunch/releases) page. Docker Desktop
also works on other computers, if your institute has a Docker licence. The Installation guide walks
through each step with pictures. It covers institute-managed laptops, and the
**Setup check** in the app tells you exactly what is missing, including a request
you can send to IT.
<!-- --8<-- [end:install] -->

## Quick start

<!-- --8<-- [start:quickstart] -->
1. Open **biolaunch**. The **Setup check** tab shows whether your computer is ready.
2. On the **Tools** tab, choose a tool, e.g. *napari + CLEM-Reg + Empanada*, and click
   **Open…**.
3. Under **Folders the tool can use**, click **Add data folder…** and choose your
   data. It is shared **read-only**, so the tool can't change your originals.
   Results go in the **results folder**, which the tool sees as `/work`.
4. Click **Launch**. The tool opens in its own window or a browser tab. The
   **Running** tab shows its memory and processor use, with **Stop** and
   **Force stop** buttons.
5. Like this set-up? Click **★ Add to Quick Access**. Next time it's one click.

Every launch saves a small **launch record** (a text file) in
`biolaunch-records/` inside your results folder. It lists the exact container
version, the folders and the options, so the analysis can be repeated:
`biolaunch run --config <record>`.

Prefer a terminal?

```bash
biolaunch doctor                                    # is this computer ready?
biolaunch run napari-clemreg-empanada --ro ~/em/vol1 --work ~/results
biolaunch sessions          # what's running, with memory and CPU
biolaunch stop <session>    # graceful; add --force to kill
```
<!-- --8<-- [end:quickstart] -->

## Getting help

Start with the **Setup check** tab or `biolaunch doctor`. Then read the
[troubleshooting guide](docs/troubleshooting.md), which covers full disks,
folders that don't appear, permissions, proxies, GPUs and managed laptops.
Report bugs in the [issue tracker](https://github.com/ccp-volume-em/biolaunch/issues).
For questions about the image-analysis tools themselves, use the
[image.sc forum](https://forum.image.sc/).

To add your lab's napari or Fiji plugins to a tool and share it, follow the tutorial
[Make your own image with extra plugins](docs/tutorials/custom-images.md).

Administrators: see the [admin guide](docs/admin.md) for site policy, HPC set-up and
administrator mode. [Interoperability](docs/interoperability.md) covers BioContainers,
publishing images on quay.io, and Nextflow pipelines.

## Contributing

Contributions are welcome. New to coding or GitHub? Start with
[START_HERE.md](START_HERE.md). The full details are in
[CONTRIBUTING.md](.github/CONTRIBUTING.md), and the design is described in
[docs/design.md](docs/design.md).

## Citation

If you use this software, please cite it using [CITATION.cff](CITATION.cff)
(GitHub's **Cite this repository** button). In a paper's methods, also cite the tools
you ran. Each launch record lists their exact container versions.

This project was set up with the
[CCP-volumeEM project template](https://github.com/ccp-volume-em/vem-project-template).

## Use of AI

Generative AI coding assistants (Claude) were used to design and write this
software and its documentation. All changes are reviewed by a maintainer before
merging, and are covered by the automated tests.

## Licence

[BSD-3-Clause](LICENSE).
