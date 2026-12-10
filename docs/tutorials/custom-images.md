# Make your own image with extra plugins

In this tutorial you take one of the curated tools, add the napari or Fiji plugins
your lab uses, and save the result as a new container **image** with its own name and
version. You then open it with biolaunch, and share it so that colleagues can install
exactly the same thing.

**You'll need:** about 30 minutes, an internet connection, about 20 GB of free disk
space, and biolaunch with its container engine already working
([Getting started](../getting-started.md)). You'll type a few commands in a terminal:
each one is given in full, with what it does.

!!! info "Coming later: a Customise… button"
    biolaunch will do most of this for you: you'll install plugins in the tool as
    usual, and it will write the recipe, build the image and offer to share it. Until
    then, this tutorial does the same steps by hand. See the
    [roadmap](https://github.com/ccp-volume-em/biolaunch/blob/main/ROADMAP.md).

## How it works

You don't change the original image. You write a short **recipe** (a text file called
`Dockerfile`) that says "start from this exact image, then add these plugins at these
versions". Your container engine follows the recipe and adds **one thin layer** on
top of the original, so the original's gigabytes are stored only once on your
computer, however many custom images you make.

```mermaid
flowchart LR
  A["Curated image<br/>(exact version)"] --> C["Build"]
  B["Your recipe<br/>(Dockerfile)"] --> C
  C --> D["Your image<br/>original + one thin layer"]
  D --> E["Open it in biolaunch"]
  D --> F["Share it"]
```

A recipe is better than saving a running tool as it is, for three reasons:

- **Anyone can read it.** It says exactly what was added.
- **Anyone can rebuild it.** That includes rebuilding later on a newer version of the
  tool.
- **It works on clusters too.** Apptainer can't save a running container.

!!! note "Docker or Podman?"
    The commands below say `docker`. If you use Podman, type `podman` instead: the
    options are the same.

## Part 1: napari plugins

### Step 1: Pick the image, and pin its exact version

Find the tool you're starting from in biolaunch's **Tools** list, or with
`biolaunch list`. This tutorial uses `napari-clemreg-empanada`.

An image's name, such as `...:latest`, can point to different contents over time. Its
**digest**, a long `sha256:…` code, always means exactly the same contents. Ask
biolaunch for it:

```bash
biolaunch pin napari-clemreg-empanada
```

Copy the `sha256:…` it prints. Then download the image (or check you already have it):

```bash
docker pull quay.io/rosalindfranklininstitute/napari-clemreg-empanada@sha256:PASTE-THE-DIGEST
```

From here on, `IMAGE` stands for that whole `quay.io/…@sha256:…` reference.

### Step 2: Look inside

You need three facts about the image: which Python napari uses, napari's version,
and which user the image normally runs as.

```bash
docker run --rm --entrypoint sh IMAGE -c 'command -v python python3; python -c "import napari, sys; print(napari.__version__, sys.version)"'
docker image inspect --format '{{.Config.User}}' IMAGE
```

- The first command prints where Python is, and napari's and Python's versions. If it
  says `python: not found`, look at the tool's `python:` line in the catalogue (for
  `napari-clemreg-empanada` it is `/opt/Python-3.9.21/python`) and use that path in
  place of `python`.
- The second prints the image's user. It may print nothing, which means the user is
  `root`. Write it down for step 4.

### Step 3: Choose your plugins, and their exact versions

Find plugins on the [napari hub](https://napari-hub.org/) or [PyPI](https://pypi.org/).
For each one, note:

- its **package name**, the name you'd `pip install`, e.g. `napari-skimage-regionprops`;
- an **exact version**, e.g. `0.10.1`. "Latest" changes over time, so a recipe without
  versions builds something different next month;
- that it supports **your napari and Python versions** from step 2. Older images may
  have an older Python, such as 3.9, which recent plugins may not support.

### Step 4: Write the recipe

Make a new folder named after your image, for example `mylab-napari`, and in it a
text file called `Dockerfile` (no extension) containing:

```dockerfile
# My lab's napari: the curated napari image plus the plugins we use.

# 1. The exact image to start from (from step 1).
ARG BASE=quay.io/rosalindfranklininstitute/napari-clemreg-empanada@sha256:PASTE-THE-DIGEST
FROM ${BASE}
ARG BASE

# 2. Installing needs administrator rights inside the image. biolaunch still runs
#    the finished tool as you, never as root.
USER root

# 3. The plugins, each at an exact version (from step 3).
#    already-installed.txt lists every package in the image at its current version,
#    and -c makes pip keep them: if a plugin needs a different version of one, the
#    build stops with an error instead of quietly changing the tool underneath you.
ARG PYTHON=python
RUN ${PYTHON} -m pip list --format=freeze > /tmp/already-installed.txt \
 && ${PYTHON} -m pip install --no-cache-dir -c /tmp/already-installed.txt \
        "napari-skimage-regionprops==0.10.1" \
 && rm /tmp/already-installed.txt

# 4. Back to the user the original image ran as (from step 2).
#    Delete this line if step 2 printed nothing.
USER 1000

# 5. Labels: who made this, from what, and what's in it. biolaunch, registries and
#    BioContainers tools read these.
LABEL software="mylab-napari" \
      software.version="napari-skimage-regionprops 0.10.1" \
      version="1" \
      base_image="${BASE}" \
      org.opencontainers.image.base.name="${BASE}" \
      org.opencontainers.image.title="My lab's napari" \
      org.opencontainers.image.authors="Your Name <you@example.org>" \
      about.summary="napari-clemreg-empanada plus napari-skimage-regionprops" \
      org.biolaunch.gui="qt"
```

Change the parts in capitals and the example plugin to your own. For several plugins,
put one per line, each in quotes, with a `\` at the end of every line but the last.
If step 2 showed Python somewhere other than `python`, change `ARG PYTHON=python` to
that path.

!!! warning "Never put passwords, tokens or data in a recipe"
    Everything in a recipe, and every file it copies, is stored inside the image, and
    stays there even if a later line deletes it. Anyone who gets the image can read
    it.

### Step 5: Build it

In a terminal, go into the folder (`cd mylab-napari`) and run:

```bash
docker build -t localhost/mylab-napari:1.0--1 .
```

The **tag** after the colon follows the BioContainers convention,
`<version>--<build>`:

- `1.0` is your version. Raise it when you change the plugins.
- `--1` is the build number. Raise it when you rebuild the same plugins, for example
  on a newer original image.
- Never reuse a tag for different contents, so that a tag always means one thing.

The first build downloads the plugins and takes a few minutes. If it stops with
*conflicting dependencies*, a plugin needs a different version of a package the tool
depends on. Try another version of that plugin, or ask the maintainers about a newer
original image.

### Step 6: Check the plugins load

Ask the image's Python to import each plugin. The name to import is the package name
with `-` replaced by `_`:

```bash
docker run --rm --entrypoint python localhost/mylab-napari:1.0--1 -c "import napari_skimage_regionprops; print('OK')"
```

`OK` means the plugin is installed where napari will find it.

### Step 7: Open it with biolaunch

Tell biolaunch about your image by adding it to your **personal catalogue**: a file
called `catalog.yaml` in your settings folder. **Setup check** shows the folder;
usually it is:

| System | Settings folder |
| --- | --- |
| Windows | `C:\Users\YOU\AppData\Local\biolaunch` |
| macOS | `~/Library/Application Support/biolaunch` |
| Linux | `~/.config/biolaunch` |

Create the file if it doesn't exist, and add your image. Copy the settings of the
tool you started from (shown in biolaunch's built-in catalogue), and change the name,
title, description and image:

```yaml
tools:
  mylab-napari:
    title: "My lab's napari"
    description: napari-clemreg-empanada plus napari-skimage-regionprops 0.10.1.
    image: localhost/mylab-napari:1.0--1
    source: user
    gui: qt
    python: auto
    gpu: recommended
    network: true
    shm_size: 4g
    min_memory_gb: 16
```

Restart biolaunch. **My lab's napari** is now in the **Tools** list (and in
`biolaunch list`). Open it as usual: your plugins are in napari's **Plugins** menu,
and the launch record notes the image you used.

The list says *version not pinned* for your image. That's expected for an image that
exists only on your computer: once you publish it (Part 3), you can pin it.

## Part 2: Fiji plugins

Fiji plugins come from **update sites**. The recipe adds the update site and runs
Fiji's own updater while the image is built.

!!! warning "Fiji recipes don't rebuild exactly"
    Update sites always serve their newest files, so building the same Fiji recipe
    next month may give newer plugins. So for Fiji, share the **image you built**
    (Part 3, options 2 to 4), not only the recipe. The recipe below also stores a list
    of the added files and their checksums inside the image, so anyone can see exactly
    what yours contains.

### Step 1: Pin the image and look inside

Pin it as in Part 1 (`biolaunch pin fiji-mobie`), then find the Fiji folder, its
launcher, and the user:

```bash
docker run --rm --entrypoint sh IMAGE -c 'ls -d /opt/*/; ls /opt/*/ | grep -iE "imagej|fiji"'
docker image inspect --format '{{.Config.User}}' IMAGE
```

Look for a folder such as `/opt/Fiji.app` and, inside it, the launcher:
`ImageJ-linux64` in most Fiji versions, or `fiji-linux-x64` in the newest.

### Step 2: Find the update site

In Fiji, **Help → Update… → Manage update sites** lists each site's **name** and
**URL**. The [list of update sites](https://imagej.net/list-of-update-sites/) has
them too.

### Step 3: Write the recipe

```dockerfile
# My lab's Fiji: the curated Fiji image plus one update site.
ARG BASE=quay.io/rosalindfranklininstitute/fiji-mobie@sha256:PASTE-THE-DIGEST
FROM ${BASE}
ARG BASE

USER root

# Where Fiji is, and its launcher (from step 1).
ARG FIJI=/opt/Fiji.app
ARG LAUNCHER=ImageJ-linux64

# Add the update site and update, then list every file that changed, with its
# checksum, so the image records exactly what was added.
RUN touch /tmp/before \
 && "${FIJI}/${LAUNCHER}" --update add-update-site "SITE-NAME" "https://sites.imagej.net/SITE-NAME/" \
 && "${FIJI}/${LAUNCHER}" --update update \
 && mkdir -p /opt/biolaunch \
 && find "${FIJI}" -type f -newer /tmp/before -exec sha256sum {} + > /opt/biolaunch/added-files.sha256 \
 && rm /tmp/before

# Back to the original user (from step 1). Delete this line if it printed nothing.
USER 1000

LABEL software="mylab-fiji" \
      version="1" \
      base_image="${BASE}" \
      org.opencontainers.image.base.name="${BASE}" \
      org.opencontainers.image.title="My lab's Fiji" \
      org.opencontainers.image.authors="Your Name <you@example.org>" \
      about.summary="fiji-mobie plus the SITE-NAME update site" \
      extra.fiji.update_sites="SITE-NAME https://sites.imagej.net/SITE-NAME/" \
      org.biolaunch.gui="java"
```

For several update sites, repeat the `add-update-site` line for each, before the
single `update` line.

### Step 4: Build, check and add to biolaunch

Build and tag it as in Part 1, steps 5 and 7, with `gui: java` in the catalogue
entry. To see what was added:

```bash
docker run --rm --entrypoint cat localhost/mylab-fiji:1.0--1 /opt/biolaunch/added-files.sha256
```

## Part 3: Share it

| Option | Best for | What the other person needs |
| --- | --- | --- |
| 1. The recipe folder | napari images; colleagues; papers | Docker or Podman, a few minutes to build |
| 2. An image file | Offline computers and clusters | The file (several GB) |
| 3. Your own registry account | Anyone, anywhere | Just biolaunch |
| 4. The curated catalogue | Everyone using biolaunch | Nothing: it appears in their Tools list |

### Option 1: the recipe folder

Send the folder (the `Dockerfile`, plus a short `README` saying what it's for). Your
colleague builds it with the same `docker build` command (Part 1, step 5) and adds
the same catalogue entry. Recipes are tiny, so they can go in a paper's
supplementary material or a Git repository.

### Option 2: an image file

```bash
docker save -o mylab-napari_1.0--1.tar localhost/mylab-napari:1.0--1
```

Your colleague loads it with `docker load -i mylab-napari_1.0--1.tar`. On a cluster
with Apptainer, turn it into a SIF file instead:

```bash
apptainer build mylab-napari_1.0--1.sif docker-archive://mylab-napari_1.0--1.tar
```

### Option 3: your own registry account

A **registry** is a website that stores images, such as [quay.io](https://quay.io)
or GitHub's `ghcr.io`.

1. On quay.io, create a repository named `mylab-napari`, and choose **Public**. A
   repository created by pushing to it is private, and free accounts can't have
   private repositories ([more about quay.io](../interoperability.md#hosting-our-images-on-quayio-free-account)).
2. Sign in from the terminal: `docker login quay.io`. Type your password or token
   when asked, never as part of the command.
3. Give the image its registry name, and upload it:

    ```bash
    docker tag localhost/mylab-napari:1.0--1 quay.io/YOUR-NAME/mylab-napari:1.0--1
    docker push quay.io/YOUR-NAME/mylab-napari:1.0--1
    ```

4. In your `catalog.yaml`, change `image:` to `quay.io/YOUR-NAME/mylab-napari:1.0--1`,
   then run `biolaunch pin mylab-napari` and add the digest it prints as a
   `digest:` line. Send that catalogue entry to colleagues: they add it to their own
   `catalog.yaml`, and biolaunch downloads exactly your image.

### Option 4: the curated catalogue

To offer your image to everyone using biolaunch, propose it for
`quay.io/ccp-volume-em`. Open an
[issue](https://github.com/ccp-volume-em/biolaunch/issues) with your recipe, or a pull
request that adds it as `images/<name>/Dockerfile` with an entry in
`images/docker-bake.hcl` and `src/biolaunch/catalog.yaml`
([how to contribute](https://github.com/ccp-volume-em/biolaunch/blob/main/.github/CONTRIBUTING.md)).
A maintainer reviews it. The *Images* workflow then builds and tests it, and publishes
it with a permanent version tag.

## Stay safe

- **Plugins are code from the internet.** Install only plugins from sources you trust,
  as you would on your own computer.
- **A public image is public.** Anyone can download it, and every file in it.
- **Keep data out of images.** Open your data folders at launch instead: biolaunch
  shares them with the tool without copying them into anything.

## If something goes wrong

| What you see | What it means, and what to do |
| --- | --- |
| *conflicting dependencies* while building | A plugin needs a different version of something the tool uses. Try another version of the plugin. |
| *No module named pip* | That Python has no pip. Check step 2: you may have the wrong Python. |
| *Permission denied* while building | The `USER root` line is missing, or comes after the install. |
| The plugin isn't in napari | It went into a different Python. Use the Python from step 2 in `ARG PYTHON=`. |
| *unauthorized* or *denied* when pushing | Sign in again with `docker login`, and check the repository exists and is public. |
| *version not pinned* in the Tools list | Expected for images only on your computer. Pin after publishing (option 3). |

Anything else: see [Troubleshooting](../troubleshooting.md), or ask in the
[issue tracker](https://github.com/ccp-volume-em/biolaunch/issues).
