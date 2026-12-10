# Development

Contributions are welcome. The full guide is
[CONTRIBUTING.md](https://github.com/ccp-volume-em/biolaunch/blob/main/.github/CONTRIBUTING.md)
in the repository.

In short:

1. Work on a branch, never on `main`.
2. Make small commits with [Conventional Commit](https://www.conventionalcommits.org/) messages.
3. Add tests, and update the docs and `CHANGELOG.md`.
4. Open a pull request. It's reviewed (by a colleague where possible, or by
   yourself with the self-review checklist in `.github/REVIEWING.md`) and merged.

Set up a development environment:

```bash
git clone https://github.com/ccp-volume-em/biolaunch.git
cd biolaunch
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install -e ".[dev]"
pytest
```

Install the desktop-app dependencies too (`.[dev]` includes them). Tests that start
real containers are skipped unless you ask for them:

```bash
docker build -t localhost/biolaunch-display:test images/display
BIOLAUNCH_TEST_ENGINE=docker pytest -m engine
```

Build the installers locally with PyInstaller (see `packaging/biolaunch.spec`); the
*Installers* workflow builds all of them on GitHub when a release is published.

## Writing documentation

The documentation is a website built from `docs/` with Material for MkDocs (settings in
`mkdocs.yml`). Preview it with `mkdocs serve`; the *Docs* check builds it with
`mkdocs build --strict` on every pull request, so a broken link fails the check.

Pages are grouped by what the reader needs
([Diátaxis](https://diataxis.fr)). Put a new page in the group it fits, and add it to
`nav` in `mkdocs.yml`:

| Group | For | Folder or page |
| --- | --- | --- |
| Tutorials | Learning by doing a whole task, start to finish | `docs/tutorials/` |
| User guide, Administrators | How to do one particular thing | `usage.md`, `troubleshooting.md`, `admin.md` |
| Background | Why it works this way | `design.md`, `interoperability.md`, `decisions.md` |
| Reference | Looking things up | `reference.md` (built from the docstrings) |

Keep to features that need no extra plugins (admonitions, tabs, cards, Mermaid
diagrams): Material for MkDocs reaches end of life in May 2027, and its successor,
Zensical, builds this site unchanged today (`pip install zensical`, then
`zensical build`). Link to files outside `docs/` (such as `ROADMAP.md`) by their full
GitHub address, since the site only contains `docs/`.

When the repository is public, every merge to `main` publishes the site to
<https://ccp-volume-em.github.io/biolaunch/> (the *Docs* workflow's `deploy` job).

This project follows the
[CCP-volumeEM good practice guide](https://ccp-volume-em.github.io/guide/),
summarised in the repository's `guidance/` folder.
