# biolaunch

**Open curated bioimage-analysis tools (napari, Fiji, ilastik, IMOD, …) on your laptop,
a workstation, an HPC cluster or the cloud, with their windows on your screen or in a
browser.** No Docker knowledge needed. Your data is safe, and every run is recorded so
it can be repeated.

![The biolaunch Tools list](images/tools.png)

## Where to start

<div class="grid cards" markdown>

-   **New to biolaunch?**

    ---

    What to install on Windows, macOS, Linux or a cluster, including on
    institute-managed computers, then open your first tool.

    [Getting started](getting-started.md)

-   **Using the tools**

    ---

    Launching tools, sharing folders safely, watching running sessions, launch
    records and Quick Access.

    [User guide](usage.md)

-   **Adding your own plugins**

    ---

    Add the napari or Fiji plugins your lab uses, and share the result with
    colleagues.

    [Tutorial](tutorials/custom-images.md)

-   **Something not working?**

    ---

    Full disks, missing folders, permissions, proxies, GPUs, stuck sessions.

    [Troubleshooting](troubleshooting.md)

-   **Running a facility or cluster?**

    ---

    Site policy, HPC set-up, administrator mode, rolling out to managed laptops.

    [Administrator guide](admin.md)

-   **Curious how it works, or want to help?**

    ---

    Architecture and security, BioContainers and Nextflow, and how to contribute.

    [Design](design.md) · [Development](development.md)

</div>

## What biolaunch does for you

- **Picks how to show the tool**: directly on a Linux desktop, as normal windows, or
  in your web browser, whichever works on this computer.
- **Starts and stops the container engine** for you.
- **Protects your data**: folders are read-only unless you choose otherwise, with
  clear warnings before anything risky.
- **Shows what each tool is using**: processor, memory, GPU and disk.
- **Records every launch**, with exact versions, so you can repeat it or cite it.

## Getting help

Report bugs in the [issue tracker](https://github.com/ccp-volume-em/biolaunch/issues).
For questions about the analysis tools themselves, use the
[image.sc forum](https://forum.image.sc/).

## Citing

Please cite the version you used (`CITATION.cff` in the repository, or GitHub's
**Cite this repository** button) and the tools you ran. Your launch records list their
exact versions.
