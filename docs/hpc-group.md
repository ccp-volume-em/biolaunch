# A group's space on a cluster

One copy of biolaunch, and one copy of each tool, in your group's space on a cluster
(HPC). One person looks after it: this page calls them the **group's organiser**. They
don't need administrator rights, only permission to write in the group's space. Everyone
else needs only [the last section](#for-the-people-using-it).

| Shared, changed only by the organiser | Each person's own |
| --- | --- |
| The app and its updates | Settings and favourites, in `~/.config/biolaunch` |
| The list of tools | Launch history and logs, in `~/.local/state/biolaunch` |
| The tools, downloaded once | Download cache and each tool's own settings, in their scratch space |
| The group's settings | Results, wherever they choose |

!!! note "Before you start"
    You need a release **newer than 0.7.1**. Ask your cluster's support team:

    - Is **Apptainer** (or Singularity) available, and how is it loaded? Often it's
      `module load apptainer`.
    - Which **Linux group** covers your group's members, and where is its shared space?
      The support team adds and removes members.
    - Where is each person's **scratch space**, e.g. `/scratch/<user name>`?
    - Where may you do **long downloads**: a login node, a data-transfer node or a job?

    Allow about 100 GB in the group's space for all the built-in tools.

The examples use the group `imaging`, the space `/group/imaging` and scratch in
`/scratch/<user name>`. Change these to yours.

## 1. Install uv

[uv](https://docs.astral.sh/uv/) installs biolaunch. Only the organiser needs it:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Log out and in again, so the cluster finds it.

## 2. Install biolaunch in the group's space

Look up the newest version on the
[releases page](https://github.com/ccp-volume-em/biolaunch/releases), and put it in
place of `X.Y.Z`:

```bash
curl -LsSfO https://raw.githubusercontent.com/ccp-volume-em/biolaunch/main/packaging/linux/install-shared.sh
```

```bash
sh install-shared.sh --prefix /group/imaging/biolaunch --group imaging --personal '/scratch/$USER' --version X.Y.Z
```

Keep the single quotes: `$USER` must reach the settings as it is, so that it becomes each
person's own user name. Use a **new folder** for `--prefix`, because the installer sets
who can read it. Add `--no-gui` if nobody uses a remote desktop on the cluster.

This makes:

```text
/group/imaging/biolaunch/
├── bin/      what people run: biolaunch and biolaunch-gui
├── app/      each installed version of biolaunch
├── sif/      the shared tools
├── addons/   JupyterLab add-ons (optional, step 6)
└── site/     site.yaml (settings) and catalog.yaml (the tool list)
```

The group can read and run everything here. Only the organiser can change it.

## 3. Choose the tools and settings

- **`site/catalog.yaml`** is the group's tool list. Everyone gets all the built-in tools
  unless you choose some with `builtin_tools:`. Add your group's own tools under
  `tools:`. People can also add tools just for themselves.
- **`site/site.yaml`** has the settings. The installer wrote a working one. Two lines are
  worth adding:

    ```yaml
    ssh_jump_host: login.cluster.example.org   # the address people use to log in
    min_free_gb: 20                            # don't start downloads with less space
    ```

People can change settings for themselves, e.g. to keep tools' own settings somewhere
else, except those under `locked`. The
[administrator guide](admin.md#site-policy-etcbiolaunchsiteyaml) explains both files.

??? question "Why doesn't the group share one Apptainer cache?"
    [Apptainer's cache can't be
    shared](https://apptainer.org/docs/user/main/build_env.html#cache-folders) between
    people. It isn't needed either: the cache only helps while downloading, and the
    organiser does that once. What the group shares is the finished tools, in `sif/`.

## 4. Download the tools

Where your support team allows long downloads:

```bash
module load apptainer
```

```bash
/group/imaging/biolaunch/bin/biolaunch fetch
```

This downloads every tool on the list and builds the shared display image, which shows
tools' windows. Allow a few hours for all of them; it's safe to stop and run again,
because finished tools are skipped. Add `--dry-run` to see what's missing.

- **"No space left" in `/tmp`:** use scratch for the conversion. Run
  `mkdir -p /scratch/$USER/tmp`, then `export APPTAINER_TMPDIR=/scratch/$USER/tmp`, and
  fetch again.
- **The display image can't be built:** some clusters don't let people build images. On
  another Intel/AMD Linux computer with biolaunch and Apptainer, run
  `biolaunch build-display --sif biolaunch-display.sif`. Copy that file and
  `biolaunch-display.recipe`, which says which version it is, into the group's `sif/`
  folder. Then run `chmod g+r` on both.

## 5. Make it easy to start

If your cluster uses environment modules (Lmod), save this as
`/group/imaging/modulefiles/biolaunch.lua`:

```lua
help("biolaunch: bioimage-analysis tools for the imaging group")
depends_on("apptainer")
prepend_path("PATH", "/group/imaging/biolaunch/bin")
```

People then load it with `module use /group/imaging/modulefiles` and `module load
biolaunch`. Without modules, they can add the folder to their `PATH` instead (see
[below](#for-the-people-using-it)).

Give people a job script to copy. This one opens napari in their own web browser. The
`#SBATCH` lines depend on your cluster:

```bash
#!/bin/bash
#SBATCH --job-name=napari
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=04:00:00
#SBATCH --output=napari-%j.out
module use /group/imaging/modulefiles
module load biolaunch
biolaunch run napari-clemreg-empanada --mode xpra-html5 --no-browser \
    --ro "/scratch/$USER/images" --work "/scratch/$USER/napari-results"
```

## 6. Optional: JupyterLab without internet

The first time someone opens a tool in Jupyter, biolaunch downloads JupyterLab for it
into their own space. If compute nodes have no internet, prepare it once for everyone:

1. In the organiser's **own** settings, `~/.config/biolaunch/config.yaml`, add
   `user_addons_dir: /group/imaging/biolaunch/addons`.
2. Somewhere with internet, start each tool once with `--mode jupyter`, then stop it.
3. Run `chmod -R g+rX /group/imaging/biolaunch/addons`.

## 7. Check it works

Ask **another member** of the group to do this, because the organiser can read files that
others can't:

1. Run `biolaunch doctor` inside a job. **Apptainer engine** and **Display image** should
   have a ✓.
2. Submit the job script. The tool should start **without downloading**.
3. Look in their scratch space for the results, and run `biolaunch history` to see the
   launch.

## Looking after it

| To… | The organiser does this |
| --- | --- |
| Add or remove a person | Ask the support team to change the Linux group. Nothing changes in biolaunch |
| Update biolaunch | Run [step 2's](#2-install-biolaunch-in-the-groups-space) `install-shared.sh` line with the new version, then `biolaunch fetch` |
| Go back a version | The same line with the old version number: it's still there, so it takes seconds |
| Add or remove a tool | Edit `site/catalog.yaml`, then `biolaunch fetch` |
| Update tools that aren't pinned | `biolaunch fetch --refresh TOOL` (`biolaunch list` shows which aren't pinned) |
| Free up space | `biolaunch fetch` ends by listing files the current tools don't use. Check nobody has them open before deleting them |
| Hand over to someone else | Ask the support team to make the new organiser the owner of the whole folder |

Jobs that are already running keep the version they started with. An earlier version
stays in `app/` until the organiser deletes its folder.

For results you may need to repeat, pin each tool to an exact version: see
[site policy](admin.md#site-policy-etcbiolaunchsiteyaml).

## For the people using it

*Send this to your group, with your own paths:*

> biolaunch is ready to use on the cluster, with the tools already downloaded.
>
> 1. Once only, run this, then log out and in again:
>    `echo 'module use /group/imaging/modulefiles' >> ~/.bashrc`
> 2. Copy the group's job script. Change the folders after `--ro` (your images, which
>    can't be changed) and `--work` (where results go).
> 3. Submit it with `sbatch`. The output file shows a command to run on your own
>    computer, then a link to open in your browser.
>
> Your settings, history and logs are your own, in your home folder. To keep something
> elsewhere, or to change a default, see
> [Settings](https://ccp-volume-em.github.io/biolaunch/usage/#settings).

If the cluster doesn't use modules, replace step 1 with
`echo 'export PATH=/group/imaging/biolaunch/bin:$PATH' >> ~/.bashrc`.
