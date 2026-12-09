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

Preview this documentation with `mkdocs serve`.

This project follows the
[CCP-volumeEM good practice guide](https://ccp-volume-em.github.io/guide/),
summarised in the repository's `guidance/` folder.
