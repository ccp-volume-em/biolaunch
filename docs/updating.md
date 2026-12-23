# Updating and uninstalling

## Update biolaunch

When a new version is out, a blue bar appears at the top of the biolaunch window:

- **What's new** opens the list of changes.
- **Download** gets the installer for your computer. If you used the one-line Linux
  installer, the button is **How to update** and opens this page.
- **Hide** stops biolaunch mentioning that version. It still tells you about later ones.

To look at any time, choose **Help → Check for updates…**.

Install the new version over the old one. **You don't need to uninstall first**, and your
settings, Quick Access, history, downloaded tools and results are kept.

First **save your work, stop any open tools and quit biolaunch**. Then:

=== "Windows"

    Run the new `biolaunch-<version>-windows-setup.exe`. If Windows shows *"Windows
    protected your PC"*, click **More info → Run anyway**.

=== "macOS"

    Open the new `.dmg`, drag **biolaunch** into **Applications** and choose **Replace**.
    macOS may block it the first time, as when you first installed it: follow [the same
    steps](getting-started.md#macos-144-sonoma-or-newer) to open it.

=== "Linux AppImage"

    Make the new `.AppImage` executable (right-click → Properties → *Allow executing*, or
    `chmod +x`), use it instead of the old one, and delete the old one.

=== "Linux one-line installer"

    Run the same line again. It installs the latest release:

    ```bash
    curl -LsSf https://raw.githubusercontent.com/ccp-volume-em/biolaunch/main/packaging/linux/install.sh | sh
    ```

    On a cluster, where you have only the command line, end it with
    `| sh -s -- --no-gui`.

=== "A group's shared copy"

    Whoever installed it updates it for everyone, so biolaunch doesn't show the bar. See
    [a workstation for a group](shared-workstation.md) or [a group's space on a
    cluster](hpc-group.md).

To **go back** to an older version, download it from the
[Releases](https://github.com/ccp-volume-em/biolaunch/releases) page and install it the
same way.

### What the check sends

About once a day while it's open, the app asks github.com which release is the latest.
It sends nothing about you, your data or the tools you use. As with any website, GitHub
sees your network address. If there's no connection, nothing happens. To turn the check
off, put this in your [settings](usage.md#settings):

```yaml
check_for_updates: false
```

Administrators can turn it off for everyone in `site.yaml` (see the
[administrator guide](admin.md)). The command line never checks.

## Uninstall biolaunch

1. If you also want the disk space back, remove the downloaded tools first, in the
   **Storage** tab.
2. Quit biolaunch, then remove the app:

    | You installed it with | To remove it |
    | --- | --- |
    | Windows installer | **Settings → Apps → Installed apps → biolaunch → Uninstall** |
    | macOS `.dmg` | Drag **biolaunch** from **Applications** to the Bin |
    | Linux AppImage | Delete the `.AppImage` file |
    | Linux one-line installer | Run `uv tool uninstall biolaunch`, and delete `~/.local/share/applications/biolaunch.desktop` |

3. Your settings, history and the tools' own settings stay, in case you come back. To
   remove them too, delete these folders:

    | Computer | Folders |
    | --- | --- |
    | Windows | `%LOCALAPPDATA%\biolaunch` |
    | macOS | `~/Library/Application Support/biolaunch` |
    | Linux | `~/.config/biolaunch`, `~/.local/share/biolaunch`, `~/.local/state/biolaunch` |

Your data, your results and the launch records saved beside them are never removed. The
container engine (Podman or Docker) is a separate program: uninstall it as usual if
nothing else needs it.
