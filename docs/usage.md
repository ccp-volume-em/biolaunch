# Using biolaunch

```mermaid
flowchart LR
    you(["You"]) --> app["biolaunch app<br>(or command line)"]
    app -->|starts if needed| engine["Container engine<br>Podman / Docker / Apptainer"]
    app -->|checks| folders[/"Your folders<br>data: read-only<br>results: read-write"/]
    engine --> tool["Tool container<br>e.g. napari"]
    engine --> display["Display container<br>(shared by all tools)"]
    tool -->|draws its windows on| display
    display -->|browser tab or window| you
    app -->|writes| record[/"Launch record<br>(exact versions, folders)"/]
```

## The main window

New to the app? [A tour of the app](gui-tour.md) walks round every tab, button and
menu. This page covers the tasks.

## Launching a tool

![Launch window](images/launch-dialog.png)

**Show it**: *Automatic* picks the best way for this computer. The choices are:

| Choice | What you get | When biolaunch picks it |
| --- | --- | --- |
| Windows on this screen | The tool's own windows, fastest, direct GPU graphics | Linux desktops and Windows WSL |
| In a web browser tab | The tool inside a browser tab; nothing to install | Mac/Windows without Xpra, any remote computer, HPC |
| Windows via the Xpra app | Native-looking windows on Mac/Windows; you can disconnect and reconnect | When the free Xpra app is installed |
| JupyterLab | Notebooks using the tool's Python; GUI windows in a second tab | When you choose it |
| No window | Runs a command (e.g. a batch script) with no display | Batch jobs |

Choices that can't work on this computer are greyed out. Hover over one to see why.

**Version** (only for tools that offer more than one): which version of the tool to
run. The one marked **★ (recommended)** is chosen unless you pick another, and if you
keep it, you always get whatever is recommended at the time. Pick another to repeat
older work, or to compare versions. Every version is pinned to an exact build, and the
launch record notes which one ran. On the command line, `biolaunch list` shows the
versions and `--tag` chooses one.

**Folders the tool can use.** A container sees *only* the folders listed here:

- The **results folder** (bold, shown as `/work` inside the tool) is always
  read-write. Save your results there. It defaults to the folder you're in, but
  **never your whole home folder**. In that case biolaunch uses `~/biolaunch-work`.
- **Data folders** you add are **read-only** by default: the tool can read them but
  can't change or delete anything. Switch a folder to **Read-write** only if the tool
  must write next to your data.
- In the tool, your data appears under `/data/<folder name>`. You can rename that in
  the *Appears in the tool as* column.

The **Check** column, and the box under the table, explain anything that needs your
attention. Here, sharing the whole home folder read-write needs explicit agreement,
so **Launch** stays greyed out until the box is ticked:

![A folder that needs agreement](images/launch-dialog-warning.png)


| Sign | Meaning | Examples |
| --- | --- | --- |
| ✗ red | Not allowed: change it to continue | the whole drive; system folders read-write; `~/.ssh` read-write; a folder that doesn't exist; a folder you can't write to, shared read-write |
| ⚠ needs agreement | Allowed once you tick **I understand the risks** | your whole home folder (it contains passwords and keys); a system folder read-only |
| ⚠ warning | Allowed, but read the advice | a OneDrive/Dropbox folder read-write (deletions sync to the cloud); a folder Docker Desktop can't see by default |
| ℹ | Good to know | a network drive (slower); cloud files kept "online only" |

**Processor** (under *How to open it*): biolaunch detects your computer's processor
type and says which build of the tool will run. Tools built for your type run at full
speed (✓). On an ARM computer (Apple Silicon Mac, Windows on Snapdragon, an ARM
server) a tool that only has an Intel/AMD build runs under **emulation**: it works,
but you'll see a ⚠ warning with an estimate of how much slower it will be (roughly
1.5–2× with Rosetta on a Mac, 3–10× with QEMU), and the GPU can't be used.

**More options**: memory and processor limits (useful on shared workstations), the
command for *No window* mode, and **Processor type** (advanced). Leave it on
*Automatic*, which picks your computer's own type when the tool has one. Choose
another only to compare builds or to work around a broken one.

**Preview commands…** shows exactly what biolaunch will run, for the curious or for
your IT team. **★ Add to Quick Access…** saves the whole set-up under a name.

## While it runs

![Running](images/running.png)

- The bars at the top show the **whole computer's** processor, memory and GPU use,
  and how much memory the container engine may use.
- Each session shows its **status**, **processor (CPU) %** (100% = one full core),
  **memory** (used / limit) and **GPU memory**.
- **Open** brings the tool back if you closed its browser tab.
- **Stop** asks the tool to close. It gets 10 seconds to save, then its container is
  removed. Use this normally.
- **Force stop** ends it immediately. Unsaved work *in the tool* is lost. Files it has
  already written to your folders are kept. Use it when a tool hangs.
- **Show log** shows everything the tool prints, live (see below). It's also what to
  send when asking for help.
- **Launch record** shows exactly what ran.

### Following what the tool prints

Tools started from biolaunch have no terminal of their own, but much of what they
report goes to one: anything the tool, or a plugin inside it, writes to the terminal
(its standard output and error). biolaunch saves all of it, and **Show log** shows it in
a window that keeps updating while it's open (biolaunch 0.7.0 and later). Keep it beside
the tool to follow, for example:

- **napari plugins** that print progress or results, use progress bars, or log
  messages, such as segmentation, registration or training plugins;
- **model and data downloads** on first use (deep-learning weights, for example);
- **pipelines** a plugin runs in the background, such as Nextflow or Snakemake, with
  their progress tables;
- **warnings and errors**, often with the full error report (traceback) that a plugin
  prints when it fails. When a button in a plugin seems to do nothing, look here first.

Progress bars show their latest state, and colour codes are removed. If you've scrolled
up to read something, the window stays there; scroll to the bottom to follow new lines
again. **Copy** copies the text, for example into a bug report.

Messages a tool shows only in its own windows stay there, such as those in Fiji's *Log*
window.

Prefer a terminal? Each session's log is a plain text file: the `logs` folder inside
the folder listed under *Settings* in **Setup check**, named after the session. To follow
it, `tail -f` that file. On Linux:

```bash
tail -f "$(ls -t ~/.local/state/biolaunch/logs/*.log | head -1)"   # the newest session
```

Closing the biolaunch window **doesn't stop your tools**. biolaunch keeps running
in the system tray (the icon by the clock), from where you can open or stop them.
**File → Quit** asks whether to stop running tools or leave them running. If
biolaunch started the container engine, it also stops it on quit when nothing is
running, so its memory is freed.

If the computer restarted or biolaunch crashed, a session may show **lost**. Use
**Force stop** to clean it up.

## Launch records: reproducibility

Every launch writes a small text file (YAML) like this:

```yaml
# biolaunch launch record: what ran, with which container version and folders.
# Launch it again with:  biolaunch run --config <this file>
tool: napari-clemreg-empanada
mode: xpra-html5
runtime: podman
binds:
- host: /Users/ana/em/HeLa-01
  target: /data/HeLa-01
  mode: ro
  role: data
- host: /Users/ana/results/clem
  target: /work
  mode: rw
  role: work
gpu: auto
image: quay.io/rosalindfranklininstitute/napari-clemreg-empanada:testing
image_digest: sha256:4f6c…
tool_title: napari + CLEM-Reg + Empanada
runtime_version: 5.3.1
biolaunch_version: 0.1.0
host: {os: Darwin, release: 24.1.0, machine: arm64, hostname: ana-mbp}
created: 2026-12-09T10:15:00+0000
session: ana-napari-clem-3fa2c1
```

It is saved twice: in `biolaunch-records/` inside your results folder, next to the
results it produced, and in your launch history (shown under **Recent**).

- `image_digest` is the container's exact fingerprint. Tags like `latest` change
  over time, but a digest never does. Quote it in your methods section.
- Relaunch exactly: **Recent → right-click → Launch again**, **File → Open launch
  record…**, or `biolaunch run --config FILE`. This also uses the settings of the
  version that ran, even if another version is recommended now. To use the current
  catalogue version instead, untick *Use exactly the same container version* (CLI:
  `--latest`), or choose another **Version** (CLI: `--tag`).

## Quick Access favourites

Click **★ Add to Quick Access** in the launch window, or right-click any Recent
launch or running session. Favourites are kept in
`favourites.yaml` in your settings folder, a plain text file you can back up or
copy to another computer.

## Your own tools and plugins

To add the napari or Fiji plugins your lab uses to a curated tool, and share the result,
follow the tutorial [Make your own image with extra plugins](tutorials/custom-images.md).
Tools you add yourself go in `catalog.yaml` in your settings folder (same format as the
built-in catalogue); `biolaunch biocontainers add` adds command-line tools from
BioContainers. To help people find a tool, give it a `description`, `tags` (shown in the
app) and `keywords` (other words the search should find, such as abbreviations).

If a tool's container won't start until you accept a licence, add this to its entry.
biolaunch then asks each person once, and sets the variable to `yes` only if they accept:

```yaml
    licence:
      name: MATLAB Runtime licence
      url: https://mib.helsinki.fi/Matlab_MCR_license.txt
      agree_env: AGREE_TO_MATLAB_RUNTIME_LICENSE
```

## Command line

```bash
biolaunch                       # the desktop app
biolaunch list                  # tools (★ = in your favourites), and their versions
biolaunch doctor [TOOL]         # checks; with TOOL, which display modes work here
    --offline                   # skip the network check;  --json for scripts
biolaunch run TOOL [options] [-- COMMAND …]
    --ro DIR[=NAME]             # share read-only at /data/NAME (repeatable; or --data)
    --rw DIR[=NAME]             # share read-write (careful)
    --work DIR                  # results folder (/work)
    --mode auto|ask|x11|xpra-html5|xpra-seamless|jupyter|headless
    --runtime auto|docker|podman|apptainer   # which container engine
    --gpu auto|on|off   --memory 32g   --cpus 8
    --tag TAG                   # which version (default: the recommended one, ★)
    --platform auto|linux/amd64|linux/arm64   # advanced: which build (default: yours)
    --last | --favourite NAME | --config RECORD [--latest]
    --dry-run                   # show the commands only
    --detach                    # keep the tool running after this command ends
    --no-browser                # don't open the web browser (browser modes)
    --public --ssl-cert FILE --ssl-key FILE
                                # listen on the network, encrypted; only if your
                                # site's settings allow it (allow_public)
    --yes                       # agree to folder warnings that need it (scripts)
biolaunch sessions [--all]      # what's running, CPU and memory
biolaunch stats                 # the same, plus the whole computer and GPUs
biolaunch stop SESSION|all [--force]
biolaunch open SESSION          # reopen in the browser
biolaunch history [--tool TOOL] [--limit N]
biolaunch favourites [add NAME | remove NAME]
biolaunch storage [--clean [ITEM …]]
biolaunch engine status|start|stop
biolaunch build-display [--sif FILE] [--platform linux/amd64,linux/arm64]
                                # builds for your processor type unless told otherwise
biolaunch biocontainers search|info|add TOOL[:VERSION--BUILD] [--name NAME]
biolaunch export nextflow [TOOL …] -o/--output biolaunch.config
biolaunch pin TOOL [--tag TAG]  # look up the exact build (digest) of a tool's image
biolaunch fetch [TOOL …] [--dry-run] [--refresh]   # download tools ahead of time, for
                                # yourself or a group (Apptainer); --refresh gets them again
```

## On an HPC cluster

Run tools inside a job, so they use the job's processors, memory and GPUs, not the
login node's:

```bash
sbatch examples/slurm-napari.sh      # or: srun --gres=gpu:1 --mem=64G --pty bash
```

The job output shows two things:

1. An `ssh -N -L …` command. **Run it on your own computer**, and leave it open.
2. A `http://127.0.0.1:…` link. Open it in your browser.

Sessions keep running if your connection drops. Reconnect with the same two steps.
When the job ends, biolaunch closes the tool and deletes the session's passwords and
sockets.

Apptainer keeps a download cache that can quickly fill a small home-directory quota.
Your administrator can point it at scratch space (see the admin guide), or you can
set `apptainer_cachedir: /scratch/$USER/apptainer-cache` in your settings.

## Settings

Your settings live in `config.yaml` in the settings folder (shown in Setup check).
Common ones:

```yaml
engine_stop_on_exit: if-started   # never | if-started | always
podman_machine_memory: auto       # auto | off: on a Mac, size the Podman machine's memory
min_free_gb: 10                   # warn below this much free disk space
records_in_workdir: true          # also save launch records next to results
check_for_updates: true           # say when a new version is out (asks github.com once a day)
memory: 32g                       # default memory limit for tools
apptainer_cachedir: /scratch/ana/apptainer-cache
```

Your institute may lock some settings (see the admin guide).
