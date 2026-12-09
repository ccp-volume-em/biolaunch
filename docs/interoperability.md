# Interoperability: BioContainers, quay.io and workflows

Imaging experiments are increasingly multimodal: EM and light microscopy, but also
sequencing, proteomics and statistics. biolaunch therefore follows the conventions
of [BioContainers](https://biocontainers.pro), the community standard for
bioinformatics containers. The same images can then serve the desktop app,
HPC users, Galaxy, and Nextflow/nf-core pipelines.

## BioContainers' design, and how biolaunch aligns

| BioContainers choice | What biolaunch does |
| --- | --- |
| **OCI images on quay.io** (`quay.io/biocontainers/<tool>:<tag>`), built from Bioconda recipes | Uses them directly (`biolaunch biocontainers add <tool>`, or **Add from BioContainers…** on the Tools tab). Our own images are published to `quay.io/ccp-volume-em` |
| **Ready-made Apptainer/Singularity images** at `depot.galaxyproject.org/singularity`, mirrored on **CVMFS** (`/cvmfs/singularity.galaxyproject.org`) | On HPC biolaunch uses the CVMFS file in place (no download, no conversion), or downloads the ready-made SIF. Catalogue fields `cvmfs_path` and `sif_url` |
| **Immutable tags** `<version>--<build>`; no `latest` | biolaunch treats such tags as pinned. Our own images use the same pattern (`napari-clemreg-empanada:0.4.18--0`), and publishing refuses to overwrite an existing tag |
| **One tool per container**; multi-tool "mulled" images when needed | Curated GUI images bundle a viewer with its plugins (one *application* per image); command-line tools stay one per container |
| **Metadata labels** (`software`, `software.version`, `about.summary`, `about.home`, `about.license`, `about.tags`, `extra.identifiers.biotools`, `base_image`) | Our images carry these labels, plus the OCI standard annotations |
| **Registry API** (GA4GH TRS v2, `api.biocontainers.pro`) | `biolaunch biocontainers search/info/add` uses it. Exact `version--build` references work offline |
| Images run as root by default and assume nothing about the user | biolaunch runs them as the person, with no capabilities (see [Design](design.md)). Command-line BioContainers don't need root |

Try it:

```bash
biolaunch biocontainers search samtools
biolaunch biocontainers add fastqc:0.12.1--hdfd78af_0      # exact version (works offline)
biolaunch run bc-fastqc --ro ~/seq/run42 --work ~/results -- fastqc /data/run42/sample.fastq.gz -o /work
```

### Where it differs, and why

- **GUIs.** BioContainers are mostly command-line tools. biolaunch adds the display
  layer (the shared Xpra sidecar) *outside* the images, so BioContainers and GUI
  images work unchanged.
- **Bundled GUI images** (napari + plugins) are bigger than one-tool containers.
  We keep them layered (`base → napari → napari-torch → plugin`) so shared layers
  are stored once.
- **Seqera Containers.** nf-core is moving its modules from BioContainers to Seqera
  Containers (built by Wave, multi-architecture). They use the same idea (OCI image
  plus a ready-made SIF), so biolaunch's `image` / `sif_url` fields work for them too.

## Hosting our images on quay.io (free account)

Yes, a free quay.io account (or organisation) is fine for **public** images:

- quay.io's pricing is based on **private** repositories. Public repositories are
  free, with unlimited count, storage and downloads, subject to fair-use soft limits
  on very heavy storage or traffic.
- Free accounts can't have private repositories. **A repository created by a
  push is private**, so the push fails on the free plan. Create each repository
  as **Public** in the quay.io web interface first, or with the quay.io API.
- Use a **robot account** with write access to just these repositories for CI
  (secrets `QUAY_ROBOT_USER`, `QUAY_ROBOT_TOKEN`). Never use a personal password.
- quay.io accepts OCI artifacts, so the **Apptainer SIF can be published next to the
  OCI image** (`oras://quay.io/ccp-volume-em/<name>-sif:<tag>`). Clusters then
  download it directly instead of converting a 10 GB image. *Check this with one
  test push before relying on it.*
- Registries aren't archives. Each release should also be deposited (recipe, and the
  image if size allows) on Zenodo ([guidance/containers.md](https://github.com/ccp-volume-em/biolaunch/blob/main/guidance/containers.md)).

The *Images* workflow (`.github/workflows/images.yml`) builds everything on pull
requests. When the repository variable `PUBLISH_IMAGES` is `true`, running it by
hand publishes both formats with immutable tags.

Contributing tools *to* BioContainers: command-line tools packaged in Bioconda get
BioContainers automatically. Recipes for tools with GUIs belong in our own
`images/` and `quay.io/ccp-volume-em`.

## Workflows: Nextflow (first step done, more planned)

`biolaunch export nextflow -o biolaunch.config` writes a Nextflow configuration with
one **label** per catalogue tool and three profiles (`biolaunch_docker`,
`biolaunch_podman`, `biolaunch_apptainer`). It uses the same container versions as
the app, the same safety options (non-root, no capabilities), the shared SIF store,
and CVMFS or ready-made SIFs where available. A pipeline step then just says which
tool it needs:

```groovy
process SEGMENT_MITO {
    label 'biolaunch_napari_clemreg_empanada'
    input:  path volume
    output: path 'labels.ome.zarr'
    script: "python /work/segment.py ${volume}"
}
```

```bash
nextflow run my_pipeline.nf -c biolaunch.config -profile biolaunch_apptainer
```

The next steps towards user-friendly, end-to-end multimodal analysis are on the
[roadmap](https://github.com/ccp-volume-em/biolaunch/blob/main/ROADMAP.md).
