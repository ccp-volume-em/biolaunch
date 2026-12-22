# Installing Podman

biolaunch needs a **container engine**: the program that actually runs the tools. We
recommend **Podman**, except on [Intel Macs](#intel-macs-docker-desktop), which it no
longer supports. It is free for everyone, including large institutes, and on
Linux it runs entirely as you, without administrator rights day to day. Docker
Desktop and Apptainer work too (see [Which engine?](#which-engine) below).

You install the engine **once per computer**. After that, biolaunch starts and stops
it for you, and you never need to open it yourself.

!!! tip "Podman or Podman Desktop?"

    **Podman** is the engine itself. **Podman Desktop** is a free app that installs
    Podman for you on Windows and macOS, and gives you a window to change its
    settings (memory, disk, proxy). On Windows and macOS, install Podman Desktop. On
    Linux, Podman comes from the normal software repositories and Podman Desktop is
    optional.

## Windows 10 or 11

Podman on Windows runs inside the **Windows Subsystem for Linux (WSL 2)**, a small
Linux virtual machine built into Windows. Switching WSL 2 on needs administrator
rights once, and a restart.

1. **Download Podman Desktop** from
   [podman-desktop.io/downloads](https://podman-desktop.io/downloads) and run the
   installer. If it asks, choose to install it *for me only*.

    *No rights to install software?* Your institute may offer Podman Desktop in
    **Company Portal** or **Software Center**. If not, install biolaunch first: its
    **Setup check** tab has a **Copy request for IT** button that writes the email
    for you.

2. **Open Podman Desktop.** Its dashboard says *Podman is not installed* or *No
   Podman machine*. Click **Set up** (or **Install**) and accept the defaults.
    - If WSL 2 isn't switched on yet, Podman Desktop offers to do it. That needs
      administrator rights and a **restart**. After restarting, open Podman Desktop
      again to finish.
    - IT can do this step instead by running, in an administrator terminal:
      `wsl --install --no-distribution`, then restarting.
3. **Create the Podman machine.** Podman Desktop offers to create one. Accept. If
   you work with large volumes, raise its **Memory** now (see
   [Give the engine enough memory and disk](#give-the-engine-enough-memory-and-disk)).
4. **Start it.** The dashboard should show the machine as **Running**.

!!! note "Virtualisation must be on"

    WSL 2 needs hardware virtualisation (*Intel VT-x* or *AMD-V*) switched on in the
    computer's BIOS/UEFI settings. It is on for most modern laptops. If Podman Desktop
    says virtualisation is disabled, ask IT.

## macOS 14.4 (Sonoma) or newer

Podman on a Mac also runs a small Linux virtual machine (the *Podman machine*),
because containers are always Linux.

These steps are for **Apple Silicon** (M1, M2, M3, M4…). To check, click the Apple menu →
**About This Mac**: it says **Chip: Apple M…**. If it says **Processor: … Intel**, go to
[Intel Macs](#intel-macs-docker-desktop) instead.

1. **Download Podman Desktop** from
   [podman-desktop.io/downloads](https://podman-desktop.io/downloads) (the build for Apple
   Silicon), or install it from your institute's **Self Service** app if it's there. With
   [Homebrew](https://brew.sh) you can instead run `brew install --cask podman-desktop`.
2. **Open Podman Desktop** and follow its set-up to install Podman. It may ask for your
   Mac password.
3. **If it offers to create a Podman machine, skip that**, and close Podman Desktop.
4. **Open biolaunch and launch a tool.** biolaunch creates the Podman machine for you, the
   first time only. It downloads about 1 GB, so allow a few minutes.

*Or start with biolaunch:* if it finds no container engine when it opens, it offers to
install Podman Desktop for you (with Homebrew if you have it, otherwise by opening the
download page). You still do steps 2 to 4.

### Why let biolaunch create the machine?

Most bioimage tools are built only for Intel/AMD processors. Apple's **Rosetta** makes them
run much faster on your Mac, and without it some (such as napari) crash. Rosetta is set
when a machine is created, and only for the **Apple HyperVisor** kind of machine, not
*LibKrun*. biolaunch chooses both, and gives the machine a sensible amount of memory. See
[Tips: ARM and Intel/AMD](tips.md#arm-and-intelamd-processors).

### If you already have a Podman machine

It may not have Rosetta. If tools are very slow, or close as they start:

1. In Podman Desktop, go to **Settings → Resources**. Stop the Podman machine, then delete
   it. **This deletes the tools you've downloaded**, and any images you built yourself. It
   doesn't touch your data or results.
2. Launch a tool in biolaunch. It creates a new machine with Rosetta, and downloads the
   tool again.

Restarting the machine, or turning Rosetta on later, isn't enough.

## Intel Macs: Docker Desktop

Podman [no longer supports Intel Macs](https://github.com/containers/podman/releases/tag/v6.0.0)
from version 6, so use **Docker Desktop**. biolaunch works the same with it.

!!! warning "Ask IT about a licence first"

    Docker Desktop is free for personal use, education, small businesses and
    non-commercial open-source projects. Other professional use needs a
    [paid subscription](https://docs.docker.com/subscription/desktop-license/). Your
    institute may already have one: ask IT which applies to you.

1. **Check your macOS version**: Apple menu → **About This Mac**. Docker Desktop supports
   only the current macOS and the two before it. On an older one, update macOS first
   (**System Settings → General → Software Update**), or ask IT.
2. **Download Docker Desktop** from
   [Docker's Mac page](https://docs.docker.com/desktop/setup/install/mac-install/): choose
   **Docker Desktop for Mac with Intel chip**. Or install it from your institute's **Self
   Service** app if it's there.
3. **Open the downloaded `Docker.dmg`** and drag **Docker** into **Applications**.
4. **Open Docker** from Applications. Read its agreement, and accept it if it covers your
   use. If it asks about settings, keep the recommended ones; it may ask for your Mac
   password.
5. **Skip signing in**, if it asks: biolaunch doesn't need a Docker account.
6. **Wait until Docker Desktop says the engine is running**, then close its window.
7. **Open biolaunch.** On the **Setup check** tab, click **Run checks again**. *Docker
   engine* should have a ✓. From now on, biolaunch starts Docker Desktop when you need it.

For large volumes, give it more memory: Docker Desktop → **Settings → Resources**.

*Already using Podman 5 on an Intel Mac?* biolaunch still works with it, but it gets no
more updates for Intel Macs, so plan to move to Docker Desktop.

## Linux

On Linux, Podman runs directly, with no virtual machine. It runs **rootless**: as
your own user, with no special rights once it's set up. Installing it needs
administrator rights once.

=== "Ubuntu / Debian"

    ```bash
    sudo apt update
    sudo apt install podman uidmap slirp4netns
    ```

=== "Fedora / RHEL / Rocky / Alma"

    ```bash
    sudo dnf install podman
    ```

=== "openSUSE"

    ```bash
    sudo zypper install podman
    ```

**Rootless set-up.** Each user needs a range of *subordinate user IDs*, so Podman can
run containers as them. Most distributions add this for new accounts automatically.
For accounts from a central directory (LDAP, Active Directory) IT often has to add it:

```bash
sudo usermod --add-subuids 100000-165535 --add-subgids 100000-165535 <your-username>
```

Check it with `grep $USER /etc/subuid /etc/subgid`: each file should have a line for
you. biolaunch's **Setup check** tests this too, and writes the request for IT if
it's missing.

!!! warning "Don't add yourself to the `docker` group on a shared computer"

    Membership of the `docker` group is equivalent to full administrator rights on
    that computer. Rootless Podman gives you the same tools without that risk.

**NVIDIA GPUs.** For the GPU to work in containers, IT installs the
[NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html)
and describes the GPUs for Podman:

```bash
sudo nvidia-ctk cdi generate --output=/etc/cdi/nvidia.yaml
```

Run this again after every NVIDIA driver update (and reboot first), or containers
can't find the driver's files.

!!! note "Ubuntu 24.04 (Podman 4.9): two extra steps for the GPU"

    - **Use runc instead of crun.** biolaunch starts tools with a read-only system
      disk. The crun 1.14 that comes with Ubuntu 24.04 makes it read-only *before*
      NVIDIA's set-up steps run, and those steps need to add a few files, so GPU
      launches fail with `error executing hook /usr/bin/nvidia-cdi-hook`. runc runs
      them first, and the system disk stays read-only afterwards:

        ```bash
        sudo apt install runc
        ```

        Then set it as Podman's runtime, for everyone in
        `/etc/containers/containers.conf` or for one person in
        `~/.config/containers/containers.conf`:

        ```toml
        [engine]
        runtime = "runc"
        ```

    - **Podman 4.9 can't read the newest GPU description.** Recent NVIDIA Container
      Toolkit versions (1.20, for example) write `cdiVersion: 0.7.0` with an
      `additionalGids` field, which Podman 4.9 rejects (*unresolvable CDI devices*). After
      generating it, change `cdiVersion` to `0.6.0` and delete the `additionalGids`
      lines in `/etc/cdi/nvidia.yaml`. Also stop the toolkit's
      `nvidia-cdi-refresh` service from writing the 0.7 version back.

**No administrator rights at all?** Use Apptainer instead, which you can install into
your own account. See [Installation → Linux](getting-started.md#linux-desktop-or-workstation).

## Check that Podman works

Open a terminal (on Windows, *PowerShell*) and run:

```bash
podman --version
podman run --rm quay.io/podman/hello
```

The second command downloads a tiny test container and prints a greeting with a seal.
If it does, Podman is ready. Then open biolaunch: its **Setup check** tab should show
the engine with a ✓.

If `podman run` says it *cannot connect to Podman* or that the machine isn't running,
start the machine in Podman Desktop (or `podman machine start`) and try again.

## Give the engine enough memory and disk

On **Windows and macOS** the Podman machine is a virtual machine with its **own
memory and disk limits**, separate from your computer's. The defaults (often 2–4 GB
of memory) are too small for volume EM.

**On a Mac, biolaunch sets the memory for you** each time it creates or starts the
Podman machine: all of your computer's memory except 4 GB on a computer with 16 GB or
less, or except 6 GB on a bigger one. For example, 12 GB on a 16 GB laptop and 26 GB on
a 32 GB one. It can only change the size while the machine is stopped, so a machine
that is already running keeps its size until biolaunch next starts it. To choose the
size yourself, set `podman_machine_memory: off` in your [settings](usage.md#settings).

Don't give the machine all of your computer's memory. A big job would then leave
nothing for your operating system: the computer starts swapping and stalls, and the
browser showing the tool freezes with it, instead of the tool stopping with a clear
out-of-memory message.

To set the rest, or the memory on Windows, go to **Settings → Resources** in Podman
Desktop and edit the Podman machine:

| Setting | Suggested | Why |
| --- | --- | --- |
| Memory | All but 4 GB (16 GB computers) or all but 6 GB (bigger) | Big volumes need memory, but your operating system needs some too. napari with deep-learning plugins asks for 16 GB, so it needs a 24 GB computer or more |
| CPUs | All but one or two | Leaves your computer responsive |
| Disk size | 100 GB or more | The standard tools together take 30–50 GB of images |

The disk size is the most the machine's virtual disk may grow to, not space it takes
straight away. On a laptop with less disk or 16 GB of memory, see
[Laptops with little disk space or memory](tips.md#laptops-with-little-disk-space-or-memory)
for smaller settings.

The machine restarts to apply the change. biolaunch's **Running** tab shows the
engine's current memory limit at the top. On Linux there is no virtual machine: tools
can use all of the computer's memory unless you set a limit in biolaunch.

## Which engine?

| Engine | Good for | Notes |
| --- | --- | --- |
| **Podman** (recommended) | Laptops and workstations, except Intel Macs | Free for everyone. Rootless on Linux. |
| **Docker Desktop** | Intel Macs. Also Windows and Apple Silicon, if your institute already has it | Large organisations need a paid licence. Ask IT. |
| **Docker Engine** (Linux) | Workstations already set up for Docker | Needs the `docker` group or administrator rights. Prefer rootless Podman on shared computers. |
| **Apptainer** | HPC clusters; Linux without administrator rights | Usually already installed on clusters. |

biolaunch finds whichever of these is installed. If there are several, it prefers one
that is already running, then Podman, then Docker (on an Intel Mac, Docker first). On a
cluster it prefers Apptainer.
To choose yourself, put `runtime: podman` (or `docker`, `apptainer`) in your
[settings](usage.md#settings), or add `--runtime podman` on the command line. Your
administrator can choose for everyone (see the [Administrator guide](admin.md)).
