# Installation

--8<-- "README.md:install"

This page walks you through it step by step. You only do this once per computer.
For more detail on the container engine, including Linux distributions, checking it
works and giving it enough memory, see [Installing Podman](install-podman.md).

!!! tip "What is a container, and why do I need an engine?"

    A **container** is a sealed box that holds a tool (say, napari with its
    plugins) together with everything it needs, so it runs the same on every
    computer. A **container engine** opens those boxes. biolaunch is the friendly
    front door: it starts the engine, opens the box, gives the tool only the
    folders you choose, and closes everything properly afterwards.

## Before you start: is your computer managed by IT?

Most institute laptops are. Typical signs: you can't install software yourself,
software comes from a **Company Portal**, **Software Center** or **Self Service** app,
or installing asks for an administrator password you don't have.

- **biolaunch itself never needs administrator rights.** It installs into your own
  user account.
- **The container engine needs administrator rights once** on Windows (to switch on
  WSL 2) and usually on macOS and Linux (to install the engine).
- If you can't do that yourself, install biolaunch first and open its **Setup check**
  tab. Click **Copy request for IT** and email the text to your IT team. It says
  exactly what to install and why, and that day-to-day use needs no special rights.
- Ask IT whether your institute has a **Docker Desktop licence**. Large organisations
  must pay for Docker Desktop, so the free **Podman Desktop** is the recommended
  choice, except on Intel Macs, which Podman no longer supports.

## Windows 10 or 11

1. **Install Podman Desktop.** Download it from
   [podman-desktop.io/downloads](https://podman-desktop.io/downloads) and run the
   installer. Choose *install for me only* if offered.
2. **Let it set up Podman.** Open Podman Desktop. Its first screen offers to install
   Podman and create a *Podman machine*. Accept. It switches on the Windows
   Subsystem for Linux (**WSL 2**) if needed, which asks for administrator rights
   and a restart. *No rights?* Send IT the request from biolaunch's Setup check. It
   asks them to run `wsl --install --no-distribution` and restart.

    *Or start with biolaunch:* if its installer finds no Podman or Docker, it offers
    to install Podman Desktop for you (with `winget`, or by opening the download
    page). You still do step 2 afterwards.

3. **Install biolaunch.** Download `biolaunch-<version>-windows-setup.exe` from the
   Releases page and run it. It installs for you only, with no administrator
   prompt.
    - If Windows shows **"Windows protected your PC"**, click **More info → Run
      anyway**. This appears for new software that hasn't built up a reputation yet.
      If your institute blocks it, ask IT to approve biolaunch.
4. **Open biolaunch** from the Start menu. The **Setup check** tab should be all ✓
   or ℹ.

!!! note "Memory"

    Podman and Docker on Windows run inside a small virtual machine that, by default,
    may use only part of your memory. For large EM volumes, give it more: Podman
    Desktop → **Settings → Resources** → edit the machine. biolaunch's Running tab
    shows the current limit.

## macOS 14.4 (Sonoma) or newer

**First, check which Mac you have:** click the Apple menu → **About This Mac**. If it
says **Chip: Apple M1** (or M2, M3, …), you have **Apple Silicon**. If it says
**Processor: … Intel**, you have an **Intel Mac**.

1. **Install the container engine.**
    - **Apple Silicon:** install Podman Desktop from
      [podman-desktop.io/downloads](https://podman-desktop.io/downloads), or from your
      institute's **Self Service** app if it's there. Open it once and let it install
      Podman. If it also offers to **create a Podman machine, skip that**: biolaunch
      creates one the first time you open a tool, set up to run every tool properly.
      ([Why, and what to do if you already have one](install-podman.md#macos-144-sonoma-or-newer).)
    - **Intel Mac:** install **Docker Desktop**, because Podman no longer supports Intel
      Macs. Follow [the steps for Intel Macs](install-podman.md#intel-macs-docker-desktop),
      and ask IT about a licence first.

    *Or start with biolaunch:* if it finds no container engine when it opens, it
    offers to install the right one for your Mac (with Homebrew, if you have it,
    otherwise by opening the download page).

2. **What to expect on Apple Silicon.** All the standard tools are currently built only
   for Intel/AMD processors ([more](tips.md#arm-and-intelamd-processors)). They run under
   emulation, about 1.5–2× slower with Apple's Rosetta, and the launch window tells you
   so. **NVIDIA GPU features are not available on any Mac**. GPU-heavy steps, like
   Empanada training, belong on a workstation or the cluster.
3. **Install biolaunch.** Open the `.dmg` for your Mac (`arm64` for Apple Silicon,
   `x86_64` for Intel) and drag **biolaunch** into **Applications**.
    - The first time you open it, macOS may say *"biolaunch" Not Opened* (or that
      Apple could not check it for malicious software), because this release isn't
      signed by Apple yet. Click **Done**, then:
        1. Open **System Settings → Privacy & Security**.
        2. Scroll down to **Security**. Next to *"biolaunch" was blocked to protect
           your Mac*, click **Open Anyway**.
        3. Click **Open Anyway** again, and type your Mac password if asked.

        You only do this once. On an institute-managed Mac, the button may be
        missing: ask IT to allow biolaunch. Releases signed by the maintainers don't
        show this.

    - On a Mac older than macOS 14.4, biolaunch won't open: macOS says it needs a
      newer version. Update macOS (Apple menu → **System Settings → General →
      Software Update**), or ask IT if your Mac is managed.

4. **Open biolaunch.** Tools open in your web browser by default, with nothing else
   to install. If you'd rather have tools in their own windows, install the free
   [Xpra](https://xpra.org) app. biolaunch then offers *Windows via the Xpra app*.

## Linux desktop or workstation

=== "Recommended: Podman (ask IT once)"

    Ask IT to run, once:

    ```bash
    sudo apt install podman uidmap          # Ubuntu/Debian; Fedora/RHEL: sudo dnf install podman
    sudo usermod --add-subuids 100000-165535 --add-subgids 100000-165535 <your-username>
    ```

    Then install biolaunch (no administrator rights needed): download the
    `.AppImage`, make it executable (right-click → Properties → *Allow executing*,
    or `chmod +x biolaunch-*.AppImage`) and double-click it. Or use the one-line
    installer, which also adds biolaunch to your applications menu:

    ```bash
    curl -LsSf https://raw.githubusercontent.com/ccp-volume-em/biolaunch/main/packaging/linux/install.sh | sh
    ```

=== "No administrator rights at all: Apptainer"

    Apptainer can be installed into your own account, if your Linux allows
    unprivileged user namespaces (most modern distributions do):

    ```bash
    curl -s https://raw.githubusercontent.com/apptainer/apptainer/main/tools/install-unprivileged.sh | \
        bash -s - ~/apptainer
    echo 'export PATH=$HOME/apptainer/bin:$PATH' >> ~/.bashrc
    ```

    Then install biolaunch as above. Your administrator, or the maintainers, also
    need to provide the display image as a file (`display_sif`, see the admin guide).

!!! warning "Don't add yourself to the `docker` group on shared computers"

    Being in the `docker` group is equivalent to having full administrator rights on
    that computer. On a shared workstation, use rootless Podman instead. biolaunch
    warns you about this.

If the app doesn't start and says *could not load the Qt platform plugin "xcb"*, ask
IT to install `libxcb-cursor0` (see [Troubleshooting](troubleshooting.md)).

## A shared workstation or a group's cluster space

Someone may have installed biolaunch for your group already. Ask before installing your
own copy: a shared one opens tools without downloading them again. To set one up, see
[a workstation for a group](shared-workstation.md) or [a group's space on a
cluster](hpc-group.md).

## HPC cluster

Clusters usually have Apptainer already. Install the command line into your
account (no administrator rights):

```bash
curl -LsSf https://raw.githubusercontent.com/ccp-volume-em/biolaunch/main/packaging/linux/install.sh | sh -s -- --no-gui
biolaunch doctor
```

Your HPC team may have done this for you (e.g. `module load biolaunch`). Inside a job,
biolaunch opens tools in your browser and prints the one `ssh` command to run on your
own computer to reach them. See [Usage → HPC](usage.md#on-an-hpc-cluster).

## Check it worked

Open biolaunch and look at **Setup check**, or run `biolaunch doctor`:

![Setup check](images/setup-check.png)

- **✓** fine, **ℹ** good to know, **⚠** works, but read the advice, **✗** must be fixed.
- Select a line to see **What to do**.
- **Copy request for IT** gathers everything that needs administrator rights into one
  email.

## Try it

--8<-- "README.md:quickstart"
