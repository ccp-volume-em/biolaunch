# Tips and tricks

Ways to get the most out of biolaunch: faster launches, smoother windows, the right
computer for the job, and your work kept safe and repeatable.

## ARM and Intel/AMD processors

Computers have one of two main kinds of processor:

- **Intel/AMD** (also called *x86-64* or *amd64*): most Windows laptops, Intel Macs,
  most workstations and HPC clusters.
- **ARM** (*arm64* or *aarch64*): Apple Silicon Macs (M1, M2, M3, M4…), Windows
  laptops with Snapdragon processors, and some cloud and HPC servers (AWS Graviton,
  NVIDIA Grace).

A container is built for one or more of these types (its *platforms*, such as
`linux/amd64` or `linux/arm64`). A build for your own type runs **natively**, at full
speed. A build for the other type can still run, under **emulation**: the computer
translates every instruction as it goes. It works, but it is slower, and the GPU can't
be used.

### What this means for the standard tools

**All the [standard tools](tools/index.md) are currently built only for Intel/AMD.**
So:

| Your computer | The standard tools run… | Speed | GPU |
| --- | --- | --- | --- |
| Intel/AMD Windows, Linux or Mac; most clusters | Natively | Full | Yes, with an NVIDIA card (not on a Mac) |
| Apple Silicon Mac | Under emulation (Rosetta) | About 1.5–2× slower with Rosetta on; 3–10× without | No |
| Windows on ARM (Snapdragon), ARM Linux, ARM servers | Under emulation (QEMU) | About 3–10× slower, sometimes more | No |

These are rough estimates from published comparisons, not measurements of each tool.
Start-up, deep learning, segmentation and 3D rendering slow down most. Browsing and
annotating data is usually fine.

biolaunch's own display container is built for both types, so it always runs natively.

### How biolaunch handles it

You don't have to choose: biolaunch detects your processor and, for each tool, uses a
native build if the tool has one. If it doesn't, biolaunch asks the engine for the
Intel/AMD build and emulates it. Before launching, it tells you:

- the **Processor** line in the launch window says which build will run, with ✓ for
  native or ⚠ with an estimate of the slowdown for emulated;
- **Setup check** (`biolaunch doctor`) shows your processor type, whether emulation is
  set up, and how to fix it if not.

To choose a build yourself (to compare them, or to avoid a broken one), use **More
options → Processor type**, or `--platform linux/amd64` / `--platform linux/arm64` on
the command line. Leave it on *Automatic* otherwise.

### Getting the best from an Apple Silicon Mac

1. **Turn on Rosetta** in your engine. Emulated tools run much faster with it (see
   the table above).
    - Podman: a machine biolaunch creates has Rosetta already. Otherwise, turn on
      **Settings → Preferences → Rosetta** in Podman Desktop, then delete the machine
      and create a new one with the **Apple HyperVisor** provider (restarting isn't
      enough). See [Installing Podman](install-podman.md#macos-144-sonoma-or-newer).
    - Docker Desktop: **Settings → General → Use Rosetta for x86_64/amd64
      emulation** (with the *Apple Virtualization framework*).
2. **Give the engine plenty of memory.** Emulation itself uses some. See
   [Installing Podman](install-podman.md#give-the-engine-enough-memory-and-disk).
3. **Use the Mac for looking, the workstation for crunching.** Viewing data,
   annotating, checking results and setting up a workflow are fine on a Mac. Train
   networks, run big segmentations and reconstruct tomograms on an Intel/AMD
   workstation with an NVIDIA GPU, or on the cluster. The same launch record runs on
   both (`biolaunch run --config RECORD`).

### Windows on ARM and ARM Linux

Emulation uses QEMU, which is slower than Rosetta. On ARM Linux, IT has to install it
once (`qemu-user-static`, with `binfmt-support` on Ubuntu/Debian): **Setup check**
says if it's missing, and writes the request. For heavy work, use an Intel/AMD
computer.

### Adding a tool that has an ARM build

biolaunch takes a tool's processor types from its catalogue entry, not from the
registry. Entries without a `platforms:` line count as Intel/AMD only. If an image is
published for both types, list them, so ARM computers run it natively:

```yaml
tools:
  my-tool:
    image: quay.io/my-lab/my-tool:1.0
    platforms: [linux/amd64, linux/arm64]
```

When you [build your own image](tutorials/custom-images.md), it is built for your own
computer's type by default. An image built on an Apple Silicon Mac on top of an
Intel/AMD-only image (such as the standard napari image) is itself Intel/AMD-only,
and the build is emulated, so it's slow.

## Choosing how to show the tool

*Automatic* is usually right. When you want to choose:

| You want… | Choose |
| --- | --- |
| The fastest, smoothest 3D on a Linux workstation | **Windows on this screen**: uses the GPU directly |
| Normal-looking windows on a Mac or Windows | **Windows via the Xpra app** (install the free [Xpra](https://xpra.org) app) |
| Nothing to install, or a remote computer or cluster | **In a web browser tab** |
| To close your laptop and come back later | **Xpra** or **browser**: the session keeps running, reconnect with **Open** |
| Notebooks next to the GUI | **JupyterLab** (napari and Volume Segmantics) |
| A batch job | **No window**, with a command |

Browser and Xpra modes draw 3D views on the processor, not the GPU. For most data
that's fine. For large 3D renderings, use a Linux workstation's own screen.

## Faster launches

- **The first launch of a tool downloads it** (several GB). Do this on a fast network,
  ideally wired, before you need it, for example the day before a session. The
  **Running** tab shows the download's progress. After that, the tool starts without
  downloading, until you choose a new version.
- **Same as last time** (Tools tab), **★ Quick Access** and **Recent** skip the set-up
  questions entirely.
- **Leave the engine running** if you launch tools often: set
  `engine_stop_on_exit: never` in your [settings](usage.md#settings). The default
  (`if-started`) frees the engine's memory when you quit.

## Your data, safely and quickly

- **Keep data read-only** (the default) and write results to `/work`. Then no tool can
  damage your originals, whatever goes wrong.
- **Give folders short, clear names** in **Appears in the tool as**, such as `em` or
  `lm`. Your paths inside tools stay the same from session to session, which
  matters for projects that remember file paths (ilastik, MoBIE, etomo).
- **Local disk is fastest.** Network drives work, but are slower for big volumes.
  For heavy work, copy the part you need to a local disk, or run on a computer close
  to the storage (a workstation on the institute network, or the cluster).
- **Use chunked formats** such as OME-Zarr for big volumes: tools then read only the
  part on screen. OME-Zarr can also be opened straight from the web, without
  downloading it first.
- **Cloud-synced folders** (OneDrive, Dropbox): mark data folders *Always keep on
  this device*, and don't share them read-write unless you must; deletions sync too.

## Memory and processors

- On **Windows and macOS**, the engine has its own memory limit, separate from your
  computer's. Raise it for volume EM (16 GB or more). The **Running** tab shows the
  current limit at the top.
- On a **shared workstation**, set a **Memory limit** and **Processor limit** in **More
  options** (or `--memory 32g --cpus 8`), so one tool can't slow everyone down. You can
  set a default with `memory:` in your settings.
- On a **cluster**, run tools inside a job, so they use the job's resources, and ask
  only for what you need.

## Reproducible, citable work

- **Every launch writes a launch record** next to your results, with the exact
  container version (`image_digest`). Keep it with the results, and quote the digest
  in your methods.
- **Relaunch exactly**: **Recent → right-click → Launch again (same container
  version)**, **File → Open launch record…**, or `biolaunch run --config RECORD`.
- **Share a set-up with a colleague** by sending them the launch record. They open it
  with **File → Open launch record…** and choose their own folders.
- **Cite** biolaunch and the tools you used: see [Citing](index.md#citing).

## Keeping disk space under control

- Look at **Storage** now and then, and clean up tools you no longer use. Images
  used by running or ★ Quick Access tools are never removed.
- On **Windows and macOS**, the engine's virtual disk doesn't shrink by itself after
  a clean-up. See *The disk is full* in [Troubleshooting](troubleshooting.md).
- On a **cluster**, point the Apptainer cache at scratch space
  (`apptainer_cachedir` in your [settings](usage.md#settings)), not your home folder.

## Laptops with little disk space or memory

biolaunch runs on a laptop with 16 GB of memory and well under 100 GB of free disk.
The app itself is small (a 30–70 MB download). The bigger figures elsewhere in these
docs are for the **tools**, and you only need room for the tools you actually use.

### What the disk space is for

| What | Where it lives | Size |
| --- | --- | --- |
| The biolaunch app | Your computer | Under 100 MB |
| Tool images | Inside the engine's virtual disk (Windows, macOS); your home folder (Linux) | 4–6 GB each for napari; the standard tools together take 30–50 GB |
| Your data and results | The folders you choose, written straight to them | Depends on your data |
| Tool settings and downloaded model weights | biolaunch's data folder (see **Storage**) | Usually under a few GB |

The **100 GB disk size** suggested in
[Installing Podman](install-podman.md#give-the-engine-enough-memory-and-disk) is the
most the engine's **virtual disk** may grow to, so that every standard tool fits. It
is not taken from your disk when you create the Podman machine, and biolaunch doesn't
need it free to open. The virtual disk starts small and grows as you download tools.

Two things to know:

- **Results don't go into the virtual disk.** What a tool saves to `/work` is written
  directly to the folder you chose, so that folder's disk needs room for results. An
  external drive works well for data and results. On a Mac with Podman, an external
  drive (`/Volumes/…`) may not be shared with the Podman machine by default: biolaunch
  warns you when a folder isn't shared (see *My data folder is empty* in
  [Troubleshooting](troubleshooting.md)).
- **The virtual disk doesn't give space back** when you remove tools (see *The disk is
  full* in [Troubleshooting](troubleshooting.md)). So set its size to what you can
  spare, rather than letting it grow to fill your computer.

### Suggested settings for a 16 GB laptop

| Setting | Suggested | Why |
| --- | --- | --- |
| Engine disk size (Windows, macOS) | About 10 GB per tool you plan to use, plus 10 GB. For example, 30 GB for napari and Fiji | Room for the tools, a version update and the display image |
| Free space left on your computer | At least 10 GB, plus room for results | Your operating system needs free space to run well; biolaunch's **Storage** tab warns below 10 GB (`min_free_gb`) |
| Engine memory | 12 GB (biolaunch sets this on a Mac) | Leaves 4 GB for your operating system and browser |
| Engine CPUs | All but one or two | Keeps your computer responsive |

On a Mac, biolaunch sets the engine's memory when it starts the Podman machine (see
[Installing Podman](install-podman.md#give-the-engine-enough-memory-and-disk)). Set the
disk size in Podman Desktop → **Settings → Resources**.
The disk size can only be changed when the machine is created, so choose it then (or
recreate the machine). On Windows, the Podman machine runs in WSL and shares WSL's
memory and disk limits, which by default are half your computer's memory and a 1 TB
virtual disk that grows as needed.

### What to expect with 16 GB of memory

napari + CLEM-Reg + Empanada, muvis-align and Volume Segmantics ask for at least
16 GB. On a 16 GB laptop the engine can't be given all of it, so biolaunch warns you
before launching. You can still launch: browsing, annotating, small volumes and
cropped regions usually work. Fiji + MoBIE asks for 8 GB, and IMOD, MIB and ilastik
for less, so they fit comfortably.

For deep learning (Empanada segmentation, Volume Segmantics training) and big
volumes, use a workstation or the cluster. Volume Segmantics also needs an NVIDIA
GPU, which laptops rarely have.

### Working habits that help

- **Download only the tools you need.** Each tool, and each extra version of a tool,
  can add several GB. Remove the ones you no longer use in **Storage**.
- **Run one tool at a time**, and **Stop** it when you finish, so its memory is freed.
  Close other big programs, especially browsers with many tabs.
- **Let biolaunch stop the engine when you quit** (the default,
  `engine_stop_on_exit: if-started`), so the Podman machine gives its memory back.
- **Open less of the volume.** Use OME-Zarr, so tools read only the part on screen.
  Open a crop or a downsampled copy, or use a tool's virtual-stack mode (for example
  MIB's) rather than loading the whole dataset into memory.
- **Keep large data on an external drive** or institute storage, and save results
  there too, rather than filling your laptop's disk.

## Handy commands

```bash
biolaunch doctor napari-clemreg-empanada   # which display modes work here, for this tool
biolaunch run TOOL --dry-run               # show exactly what would run, without running it
biolaunch run TOOL --last                  # same as last time, from a terminal
biolaunch run TOOL --favourite NAME        # a ★ Quick Access set-up
biolaunch stats                            # what's running, and the whole computer's load
biolaunch storage                          # what uses disk space
```
