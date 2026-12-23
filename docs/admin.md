# Administrator guide

For IT teams, HPC support staff and facility managers who install biolaunch for
others, set policy, or need to stop other people's sessions.

**Setting up one copy for a group?** Follow the step-by-step guide for
[a Linux workstation](shared-workstation.md) (you're the system administrator) or
[a group's space on a cluster](hpc-group.md) (no administrator rights needed). This
page is the reference for everything they use.

## What runs, and with which rights

- biolaunch runs as the **user**. Containers run as that user (`--user uid:gid`, or
  `--userns=keep-id` with rootless Podman) with **all Linux capabilities dropped**,
  `no-new-privileges`, a read-only system disk, a process limit, network access
  unless the catalogue entry says `network: false`, ports bound to `127.0.0.1`
  only, and only the folders the user chose. The [design page](design.md) has the
  full security model.
- No component needs administrator rights day to day. You need them once, to install
  the engine (and WSL 2 on Windows), and optionally for the machine-wide set-up
  below.
- **Recommended engines**: rootless Podman (Linux), Podman Desktop (macOS/Windows),
  Apptainer (HPC). Avoid adding users to the `docker` group on shared machines: it's
  equivalent to root. biolaunch prefers unprivileged engines automatically, and warns
  users when only rootful Docker is available.

## Site policy: `/etc/biolaunch/site.yaml`

```yaml
--8<-- "examples/site.yaml"
```

- Users override settings in their own `config.yaml`, **except** keys listed in
  `locked`. They can only *narrow* `allowed_modes`, only *add* to `blocked_paths`,
  and can never turn on `allow_public`.
- `/etc/biolaunch/catalog.yaml` adds or overrides tools (same format as the built-in
  `catalog.yaml`). Pin every image to a digest (`biolaunch pin TOOL`) and set
  `require_pinned: true` for reproducibility and supply-chain safety. Add
  `cosign_key:` to a tool to require a signature check before every launch.
- A tool can offer several **versions**, which people choose in the launch window
  (`--tag` on the command line). List them under `versions:`, each with its `tag`, a
  `label`, its `digest`, and any settings that differ for that version (e.g.
  `python:`). Mark one `recommended: true`; otherwise the first is. See
  `napari-clemreg-empanada` in the built-in catalogue, and
  `examples/catalog-extra.yaml`. `biolaunch pin TOOL --tag TAG` looks up a new tag's
  digest. An entry with the same name in your catalogue replaces the built-in one
  whole, so list every version you want to offer.
- To offer only some of the built-in tools, list their names in the same file:
  `builtin_tools: [fiji-mobie, ilastik]`. People can still add tools for themselves.
- Folder settings can contain `~` and `$USER`, so one site file gives each person their
  own place, e.g. `homes_dir: /scratch/$USER/biolaunch/homes`.
- Set `BIOLAUNCH_SITE_DIR` to use a folder other than `/etc/biolaunch` (e.g. a
  shared software area on a cluster).

## Machine-wide set-up for administrator mode (Linux)

```bash
sudo biolaunch admin setup      # prints these steps
sudo install -d -m 1733 /var/lib/biolaunch/sessions
sudo install -d -m 0755 /etc/biolaunch
sudo groupadd -f biolaunch-admins
sudo install -m 0440 examples/sudoers-biolaunch /etc/sudoers.d/biolaunch
sudo usermod -aG biolaunch-admins <staff-username>
```

- `/var/lib/biolaunch/sessions` is the **session registry**. With mode `1733`, every
  user can register their sessions, but can't list or change anyone else's. Entries
  hold no secrets. On clusters, use node-local storage (e.g. `/run/biolaunch`) and
  set `registry_dir`.
- The sudo rule lets members of `biolaunch-admins` run only `biolaunch admin …` as
  root, with no other root access. When it's in place, their desktop app shows an
  **Admin** tab.

## Administrator mode

```bash
sudo biolaunch admin list [--json]    # every user's sessions: user, tool, engine, memory
sudo biolaunch admin stop SESSION     # graceful (10 s to save), by id
sudo biolaunch admin stop alice       # all of one user's sessions
sudo biolaunch admin kill all         # immediately, everyone's (e.g. before maintenance)
sudo biolaunch admin list --json      # for scripts and monitoring
```

In the desktop app, administrators get an extra **Admin** tab with the same list:
select sessions, then **Stop selected** (graceful) or **Kill selected**
(immediately). biolaunch asks you to confirm first. On Linux the tab appears when
you run the app as root or the `sudo` rule from the previous section is in place.
If the rule is in place but the tab is missing, `sudo` may have taken more than 5
seconds to answer when the app started. Restart biolaunch to check again.

![The Admin tab, listing sessions of three users](images/admin.png)

Sessions are found three ways, so none slip through: the registry; each engine's
containers labelled `org.biolaunch.session` (rootful Docker/Podman, and every user's
rootless Podman via `runuser`); and processes carrying `BIOLAUNCH_SESSION` in their
environment (Apptainer). *Found via* shows which sources saw each session.

Users always see and can stop their own sessions in the app (**Running** tab) and
with `biolaunch sessions` / `biolaunch stop`.

## HPC

- **Display image**: build it once and set `display_sif`:

    ```bash
    biolaunch build-display --sif /apps/biolaunch/sif/biolaunch-display_6.sif
    ```

    This also saves a small `.recipe` file beside it. Keep the two together: it's how
    `biolaunch doctor` can tell you when an update needs the image rebuilt.

- **Shared SIF store** (`sif_store`): convert each tool image once, so users don't
  each download and convert 10 GB. `biolaunch fetch` fills it with every tool in the
  catalogue, and builds the display image if `display_sif` is set. Files are named
  `<tool>_<first 16 hex of the digest>.sif` (`<tool>_<tag>.sif` if not pinned). Users
  then read them in place. Per-user conversions are lock-protected
  and written atomically, so parallel jobs don't collide.
- **ARM nodes** (e.g. Grace, Graviton, Ampere): biolaunch pulls the ARM build when a
  tool has one, and otherwise the Intel/AMD build with `apptainer pull --arch amd64`,
  which needs `qemu-user-static` registered with binfmt_misc on the nodes. SIFs for
  ARM are stored as `<tool>_<digest16>_arm64.sif` (Jupyter add-ons likewise), so one
  shared store serves mixed Intel and ARM partitions. Ready-made SIFs (BioContainers,
  CVMFS) are Intel/AMD builds and are used on ARM only under emulation. Build the
  display SIF on a node of each type you support.
- **Apptainer cache**: set `apptainer_cachedir` to scratch space. The default
  (`~/.apptainer/cache`) easily fills home quotas. Give each person their own (put
  `$USER` in the path): [Apptainer's cache can't be
  shared](https://apptainer.org/docs/user/main/build_env.html#cache-folders). The SIF
  store is what a group shares.
- **Temporary files**: each tool's `/tmp` is a private folder in `$TMPDIR` (or `/tmp`) on
  the node, deleted when the tool closes. Apptainer's own `/tmp` holds only 64 MB by
  default. Tools can write volumes there, so point `$TMPDIR` at a big local disk.
- **Jupyter add-ons** (`addons_dir`): pre-install once per image digest so compute
  nodes without internet access work. The layout is
  `<addons_dir>/<tool>_<digest16>/jupyter/` (see `ensure_jupyter_addon` in the API
  reference).
- **Login node** for the tunnel instructions: `ssh_jump_host`.
- Example job script: `examples/slurm-napari.sh`. biolaunch stops everything cleanly
  when Slurm sends SIGTERM at the end of the job.
- **Open OnDemand**: `biolaunch run TOOL --mode xpra-html5 --detach --no-browser`
  maps onto a batch-connect app. Connection details are in the session's status file.

## Distributing to managed laptops

- **Windows**: the installer is per-user (`PrivilegesRequired=lowest`) and can be
  deployed silently: `biolaunch-…-setup.exe /VERYSILENT /SUPPRESSMSGBOXES`. Podman
  Desktop and `wsl --install --no-distribution` need administrator rights. Deploy
  them through Intune or SCCM.
- **macOS**: deploy Podman Desktop (Docker Desktop on Intel Macs, which Podman 6 and
  later don't support) and the biolaunch `.dmg` through Jamf/Self Service. Don't create
  Podman machines for people: biolaunch creates each person's own, with Rosetta. Unsigned builds need an exception, or sign them (the Installers workflow
  signs and notarises when `MACOS_SIGN_IDENTITY` and `MACOS_NOTARY_PROFILE` secrets
  exist).
- **Download links**: every release has the installers both with the version in the
  name and without it, so
  `https://github.com/ccp-volume-em/biolaunch/releases/latest/download/biolaunch-windows-setup.exe`
  (and the same for the other files) always gets the newest release. Check downloads
  against the release's `SHA256SUMS` file (`sha256sum -c SHA256SUMS --ignore-missing`,
  or `Get-FileHash` on Windows).
- **Linux**: `podman`, `uidmap`, subuid/subgid ranges for users, and
  `libxcb-cursor0` for the desktop app.
- **Proxies**: configure the engine's proxy (Podman machine / Docker Desktop settings)
  and `HTTPS_PROXY`. Allow `quay.io` and `ghcr.io`.
- **Docker Desktop** needs a paid subscription in larger organisations: check your
  licence before deploying it. Podman Desktop is free (Apache-2.0).

## Resource limits on shared workstations

Set `memory:` and `cpus:` in `site.yaml` as defaults for every container, and lock
them if needed. On HPC, the scheduler's limits apply automatically.
