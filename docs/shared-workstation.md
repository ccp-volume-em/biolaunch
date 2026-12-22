# A Linux workstation for a group

One copy of biolaunch, and one copy of each tool, for everyone in a group on a shared
Linux workstation. This page is for the person with administrator (`sudo`) rights. The
people using it need only [the last section](#for-the-people-using-it).

| Shared, changed only by you | Each person's own |
| --- | --- |
| The app, in `/opt/biolaunch` | Settings and favourites, in `~/.config/biolaunch` |
| The tools, downloaded once, in `/opt/biolaunch/sif` | Launch history and logs, in `~/.local/state/biolaunch` |
| Settings and the tool list, in `/etc/biolaunch` | Each tool's own settings, in `~/.local/share/biolaunch/homes` |
| | Results, wherever they choose |

Only members of a Linux group called `biolaunch` can open the app or read the tools.
Each tool runs as the person who started it, so it can only reach files they can.

!!! note "Before you start"
    You need a release **newer than 0.7.1**, an Intel/AMD computer, about 100 GB free in
    `/opt` for all the built-in tools, and an internet connection. For NVIDIA graphics
    cards, install the NVIDIA driver first; check it with `nvidia-smi`.

## 1. Install Apptainer and uv

[Apptainer](https://apptainer.org) runs the tools. [uv](https://docs.astral.sh/uv/)
installs biolaunch.

=== "Ubuntu"

    ```bash
    sudo add-apt-repository -y ppa:apptainer/ppa
    ```

    ```bash
    sudo apt update && sudo apt install -y apptainer curl libxcb-cursor0
    ```

=== "RHEL, Rocky, AlmaLinux"

    ```bash
    sudo dnf install -y epel-release
    ```

    ```bash
    sudo dnf install -y apptainer curl xcb-util-cursor
    ```

Then uv, for all users:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sudo env UV_INSTALL_DIR=/usr/local/bin sh
```

??? question "Why Apptainer, and not Podman or Docker?"
    With Apptainer, a tool is one ordinary file that everyone can open, so a 12 GB tool
    takes 12 GB however many people use it. With rootless Podman, each person downloads
    and keeps their own copy, and needs a range of user IDs set up. Never add people to
    the `docker` group on a shared computer: it gives them full control of it.

    Two things work differently from Podman. biolaunch's `memory:` and `cpus:` settings
    don't apply to Apptainer ([step 6](#6-stop-one-person-using-all-the-memory) covers
    memory instead). And a tool marked `network: false` still has network access.

## 2. Make the group and add people

```bash
sudo groupadd --system biolaunch
```

Add each person, using their user name in place of `ana`:

```bash
sudo usermod -aG biolaunch ana
```

They must **log out and in again** before it takes effect. Check who is in it with
`getent group biolaunch`.

If your user accounts come from a directory service (Active Directory, LDAP), you can
use a group from there instead. Put its name wherever this page says `biolaunch` after
`--group`, and add people the way you usually do.

## 3. Install biolaunch

Look up the newest version on the
[releases page](https://github.com/ccp-volume-em/biolaunch/releases), and put it in
place of `X.Y.Z`:

```bash
curl -LsSfO https://raw.githubusercontent.com/ccp-volume-em/biolaunch/main/packaging/linux/install-shared.sh
```

```bash
sudo sh install-shared.sh --prefix /opt/biolaunch --group biolaunch --site /etc/biolaunch --version X.Y.Z
```

Let people start it by typing `biolaunch`:

```bash
sudo ln -s /opt/biolaunch/bin/biolaunch /usr/local/bin/biolaunch
```

And add it to the applications menu. `TryExec` hides it from people outside the group:

```bash
sudo tee /usr/share/applications/biolaunch.desktop > /dev/null <<'END'
[Desktop Entry]
Type=Application
Name=biolaunch
Comment=Open curated bioimage-analysis containers (napari, Fiji, ilastik…)
Exec=/opt/biolaunch/bin/biolaunch-gui
TryExec=/opt/biolaunch/bin/biolaunch-gui
Terminal=false
Categories=Science;Biology;Graphics;
END
```

## 4. Choose the tools and settings

- **`/etc/biolaunch/catalog.yaml`** is the tool list. Everyone gets all the built-in
  tools unless you choose some with `builtin_tools:`. Add your group's own tools
  under `tools:`.
- **`/etc/biolaunch/site.yaml`** has the settings. The installer wrote a working one, so
  you can leave it. People can change settings for themselves, except those under
  `locked`.

If home folders are small or on a network drive, set `homes_dir` to a folder on a big
local disk with `$USER` in it, e.g. `homes_dir: /data/$USER/biolaunch/homes`.

The [administrator guide](admin.md#site-policy-etcbiolaunchsiteyaml) explains both files.

## 5. Download the tools

```bash
sudo /opt/biolaunch/bin/biolaunch fetch
```

This downloads every tool on the list and builds the shared display image, which shows
tools' windows. Allow a few hours for all of them; it's safe to stop and run again,
because finished tools are skipped. `biolaunch fetch --dry-run` shows what's missing.

If it runs out of space in `/tmp`, use a bigger disk for the conversion:

```bash
sudo env APPTAINER_TMPDIR=/var/tmp /opt/biolaunch/bin/biolaunch fetch
```

## 6. Stop one person using all the memory

Without a limit, one large volume can make the computer freeze for everyone. This gives
each person at most three quarters of the memory. It covers **everything** each user
runs, not only biolaunch:

```bash
sudo mkdir -p /etc/systemd/system/user-.slice.d
```

```bash
printf '[Slice]\nMemoryMax=75%%\n' | sudo tee /etc/systemd/system/user-.slice.d/50-memory.conf
```

```bash
sudo systemctl daemon-reload
```

When someone reaches the limit, Linux closes one of their programs, usually the one using
the most memory. Other people's work isn't affected.

## 7. Check it works

As a member of the group, not with `sudo`:

1. Run `biolaunch doctor`. **Apptainer engine** and **Display image** should have a ✓.
2. Open **biolaunch** from the applications menu, start a small tool, and save a file.
3. The tool should start **without downloading**. If it downloads, `sudo
   /opt/biolaunch/bin/biolaunch fetch --dry-run` shows whether that tool is in the shared folder.

Then, as someone **outside** the group, run `biolaunch list`. It should say *Permission
denied*.

## Looking after it

| To… | Do this |
| --- | --- |
| Add a person | `sudo usermod -aG biolaunch ana`, then they log out and in |
| Remove a person | `sudo gpasswd -d ana biolaunch`. It applies from their next login. Their own files stay in their home folder |
| Update biolaunch | Run [step 3's](#3-install-biolaunch) `install-shared.sh` line with the new version, then `sudo /opt/biolaunch/bin/biolaunch fetch` |
| Go back a version | The same line with the old version number: it's still there, so it takes seconds |
| Update tools that aren't pinned | `sudo /opt/biolaunch/bin/biolaunch fetch --refresh TOOL` (`biolaunch list` shows which aren't pinned) |
| Free up space | `sudo /opt/biolaunch/bin/biolaunch fetch` ends by listing files the current tools don't use. It never deletes them itself |
| See or stop people's sessions | Set up [administrator mode](admin.md#machine-wide-set-up-for-administrator-mode-linux) |

Update when few people are working. Open tools keep running, and each person gets the
new version the next time they start biolaunch. An earlier version stays in
`/opt/biolaunch/app` until you delete its folder.

## For the people using it

*Send this to your group:*

> biolaunch is installed on the workstation. Log out and in again once, then open
> **biolaunch** from the applications menu. The tools are already downloaded.
>
> Choose the folder with your images and a folder for your results, as usual. Your
> settings, favourites and history are your own, and nobody else's launches change them.
> [A tour of the app](https://ccp-volume-em.github.io/biolaunch/gui-tour/) shows what
> each part does.
