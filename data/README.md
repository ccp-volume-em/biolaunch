# Data

Data are **not** stored in git: this folder is ignored except for this file.

biolaunch keeps no data of its own. The tools it opens read data from the
folders each user chooses when launching them, and write results to a results
folder outside the repository. Tests use small files they create themselves.

To share data, deposit it in a public archive such as the
[BioImage Archive](https://www.ebi.ac.uk/bioimage-archive/) or
[EMPIAR](https://www.ebi.ac.uk/empiar/), preferably as OME-Zarr. See
`guidance/fair-data.md`.
