# A tour of the app

This page walks round the biolaunch window, one part at a time. For step-by-step
tasks (sharing folders, launch records, the command line), see
[Using biolaunch](usage.md).

![The biolaunch window, showing the Tools tab](images/tools.png)

The window has four parts:

1. **Tabs** across the top: **Tools**, **Running**, **Storage**, **Setup check**, and
   **Admin** for administrators.
2. A **sidebar** on the left: **★ Quick Access** and **Recent**.
3. A **menu bar**: **File**, **Quick Access** and **Help**.
4. A **status bar** at the bottom, showing the container engine biolaunch is using,
   whether it's running, and biolaunch's version.

When a new version is out, a blue bar above the tabs says so, with buttons to see what's
new and to get it (see [Updating](updating.md)). **Help → Check for updates…** looks
straight away.

## Setup check: start here

The first time you open biolaunch, look at **Setup check**. It checks that this
computer can run the tools: the container engine, the display image, disk space,
memory, the GPU, and your processor type.

![Setup check](images/setup-check.png)

- Each line shows a sign: **✓** fine, **ℹ** good to know, **⚠** works but read the
  advice, **✗** must be fixed before tools can run.
- **Click a line** to see what it means and **what to do** in the box underneath.
- The buttons along the bottom:

| Button | What it does |
| --- | --- |
| **Run checks again** | Repeats the checks, e.g. after you've installed or started something |
| **Start container engine** | Starts Podman's machine or Docker Desktop, if they're stopped |
| **Install container engine…** | Offers to install Podman Desktop for you (Windows and Apple Silicon Macs), or Docker Desktop (Intel Macs) |
| **Copy request for IT** | Copies an email to your IT team listing what needs administrator rights, and why |
| **Open help** | Opens the [Troubleshooting](troubleshooting.md) page |

The same checks run from a terminal with `biolaunch doctor`.

## Tools

The **Tools** tab lists the [standard tools](tools/index.md), plus any you add
yourself.

- **Search** by typing part of a tool's name or what you want to do, such as
  *segmentation* or *CLEM*. The search looks at names, descriptions and tags.
- **Sort by** *A–Z*, or *Last used* to put the tools you opened most recently first.
- **Hover** over a tool for a short summary, or **click** it to see its details on the
  right. **Double-click** it to open it.

The details show:

- what the tool is for;
- whether it *has a window* or runs with *no window*, how much it needs a GPU (*no
  GPU*, *GPU optional*, *GPU recommended*, *needs a GPU*), how many *versions* you can
  choose from, if more than one, and *version not pinned* if the catalogue entry
  doesn't fix an exact container version;
- **tags** saying what it does and which kinds of microscopy it's for. Click one to find
  similar tools. The standard tools' tags use the same words as
  [biii.eu](https://biii.eu), an index of bioimage analysis tools (from the
  [EDAM-bioimaging](https://github.com/edamontology/edam-bioimaging) ontology);
- the memory it needs, its versions, when you last used it, and a link to its
  documentation, if there is one.

Under the details are two buttons:

- **Open…** shows the launch window;
- **Same as last time**, once you've used the tool, relaunches it with the same folders
  and options without asking.

**Add from BioContainers…** (top right) adds one of thousands of command-line tools
from [BioContainers](https://biocontainers.pro), such as `samtools`. They appear in
the same list.

## The launch window

Clicking **Open…** shows the launch window. You choose how the tool is shown, which
folders it can see, and how much of the computer it may use.

![The launch window](images/launch-dialog.png)

From top to bottom:

- **Version**, for tools with more than one: ★ marks the recommended version, which is
  chosen unless you pick another.
- **How to open it.** **Show it** picks how the tool appears. *Automatic* picks the
  best way for this computer. You can choose
  windows on this screen, a web-browser tab, windows via the Xpra app, JupyterLab, or
  no window. Choices that can't work here are greyed out: hover over one to see why.
  The **Processor** line says which build of the tool will run, and warns you if it
  will be emulated (see [Tips](tips.md#arm-and-intelamd-processors)). **Container
  engine** is normally *Automatic*.
- **GPU.** *Automatic*, *Use the GPU* or *Don't use the GPU*. The label says how
  much this tool needs one.
- **Folders the tool can use.** The **results folder** (shown in bold, `/work` inside
  the tool) is where results go: **Change results folder…** picks another.
  **Add data folder…** shares more folders, **read-only** unless you change it. The **Check** column flags anything risky, and
  the box underneath explains it.
- **More options.** Memory and processor limits, the command for *no window* mode,
  and the processor type (advanced).
- **Buttons.** **Preview commands…** shows exactly what will run. **★ Add to Quick
  Access…** saves the whole set-up under a name. **Launch** starts the tool.

If a folder needs your agreement (your whole home folder, say), **Launch** stays
greyed out until you tick **I understand the risks**:

![The launch window, asking for agreement before sharing the home folder](images/launch-dialog-warning.png)

## Running

The **Running** tab shows the tools that are open now, and what they're using.

![Running](images/running.png)

- The bars at the top show the **whole computer's** processor, memory and GPU use,
  and the most memory the container engine may use.
- The table lists each session: tool, status, processor use (100% = one full core),
  memory (used / limit) and GPU memory.
- Select a session, then use the buttons:

| Button | What it does |
| --- | --- |
| **Open** | Brings the tool back, e.g. if you closed its browser tab |
| **Stop** | Asks you to confirm, naming the tool, then asks the tool to close. Save your work first: it gets 10 seconds. Use this normally |
| **Force stop** | Asks you to confirm, then ends it at once. Unsaved work in the tool is lost; files already saved are kept |
| **Show log** | Everything the tool prints (downloads, pipeline progress, errors), updating live while the window is open. Include it when you [report a problem](troubleshooting.md#reporting-a-problem) |
| **Launch record** | Exactly what ran: tool version, folders, options |
| **★ Add to Quick Access** | Saves this session's set-up for next time |
| **Clear finished** | Removes finished tools from the list. [Lost](troubleshooting.md#a-session-is-stuck-or-shows-lost) ones stay, because they may still be running |

The **first launch of a tool** (or of a new version) downloads its container image,
often several GB. While it downloads, a bar under the table shows how far it has got,
e.g. *1.2 GB of 2.3 GB (52%)*. This happens only once: the image is then kept on this
computer, so later launches start without downloading. On Windows, with Apptainer,
and with Podman on Linux unless its socket service is on, biolaunch can't read the
engine's progress reports: the bar then moves without a percentage, and the status
shows the size and the time so far.

If a launch fails, this tab shows a plain-language explanation of what went wrong.

## Storage

Container images are large and are never deleted automatically. The **Storage** tab
shows what is using disk space and lets you remove what you don't need.

![Storage](images/storage.png)

The bars at the top show the free space on each disk biolaunch uses, named after
what's on it: your home folder, biolaunch's data, the tool home folders (settings,
downloaded models) and, on Linux, the container engine's images. Places on the same
disk share one bar. **Setup check** reports the same disks.

1. Click **Measure**. It can take a moment.
2. Tick the items you don't need.
3. Click **Clean up ticked items…**. biolaunch lists what it will remove and asks
   you to confirm.

It never removes your data, results, launch records, or anything a running or
★ Quick Access tool needs. A removed tool is downloaded again the next time you
launch it.

## ★ Quick Access and Recent

The sidebar on the left keeps your set-ups close at hand.

- **★ Quick Access** holds the set-ups you've saved (tool, folders and options).
  Double-click one to review and launch it. Right-click it to **Launch now**,
  **Rename…** or **Remove from Quick Access**. Hover over one to see its folders.
- **Recent** lists your last ten launches. Double-click one to review and launch it.
  Right-click it to **Launch again (same container version)**, add it to Quick
  Access, or **Show launch record**.

Quick Access is also in the menu bar and in the tray icon's menu.

## Menus and the tray icon

- **File → Open launch record…** relaunches from a launch record, for example one a
  colleague sent you, or one saved next to old results.
- **File → Settings file** opens the folder with your settings (`config.yaml`) and
  favourites (`favourites.yaml`).
- **File → Quit** closes biolaunch. If tools are still running, it asks whether to
  stop them or leave them running.
- **Quick Access** lists your saved set-ups. Pick one to launch it straight away.
- **Help** opens this user guide or the troubleshooting page.

**Closing the window doesn't stop your tools.** biolaunch keeps running as an icon in
the **system tray** (Windows: by the clock; macOS: the menu bar; Linux: depends on the
desktop). Its menu has **Show biolaunch**, your Quick Access set-ups, each running
tool with **Open** and **Stop**, and **Quit biolaunch**.

## Admin (administrators only)

On a shared workstation, administrators see an extra **Admin** tab listing **every
user's** sessions, so they can stop forgotten tools before maintenance. See the
[Administrator guide](admin.md#administrator-mode).

## Next steps

- Open your first tool: the [Quick start](getting-started.md#try-it).
- Learn more about each tool: [Standard tools](tools/index.md).
- Get the most out of biolaunch: [Tips and tricks](tips.md).
