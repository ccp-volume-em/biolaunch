# Instructions for AI assistants

This file tells any AI coding assistant how to work in this repository. Most
assistants read `AGENTS.md` automatically (Claude Code reads it through
`CLAUDE.md`). If yours doesn't, point it at this file at the start of a
session. People are welcome to read it too: it's the short version of
[CONTRIBUTING.md](.github/CONTRIBUTING.md).

## About this project

<!-- Fill in during setup (the start-project skill does this). Keep it short. -->

- **Purpose:** biolaunch launches curated bioimage-analysis containers (napari,
  Fiji, ilastik, IMOD, …) with their GUIs. It picks how to show them (native X11,
  Xpra windows, browser, Jupyter, headless), starts and stops the container engine,
  checks the folders it shares, shows resource use, and records every launch for
  reproducibility.
- **Users:** biologists on Windows/macOS/Linux laptops and workstations (desktop app),
  HPC users (command line, Slurm), and administrators (admin mode, site policy).
- **Data:** the tools read volume EM / CLEM data from folders the user chooses. This
  project never processes or stores data itself. Never commit data or screenshots
  containing real data.
- **Maintainers:** Martin Jones ([@martlj](https://github.com/martlj)), The Francis Crick Institute.

## Who you're working with

The person you're helping may be a biologist who is new to programming, git
and GitHub. Unless they tell you otherwise, assume they are, and teach as you
go. [START_HERE.md](START_HERE.md) is what they've been told; use its words.

- Explain what you're about to do and why, in plain language, before doing
  anything they might not expect. Define jargon the first time you use it.
- The first time in a session you make a branch, commit, push or open a pull
  request, say in one plain sentence what it is and why it matters.
- Run git and GitHub commands for them. Don't ask them to type commands
  unless they want to learn. When they must do something on the GitHub
  website, give click-by-click steps.
- Stop and ask before anything hard to undo: deleting files, discarding
  changes, rewriting history, changing repository settings, making the
  repository public, publishing a release, or adding a dependency.
- After each change, summarise in plain words what changed and suggest a
  simple check they can do themselves, ideally one they can work out by hand.
- Before opening a pull request, explain what each new test checks, so they
  can confirm the expected values are scientifically right.
- A question ("could we…?", "is it possible…?", "what would…?") gets an
  answer, with trade-offs and a recommendation. Change files only once they
  agree.
- Make small changes they can follow and review, not large rewrites.
- When something fails, say what failed and why, and show the output. Never
  hide a failing test or weaken a check to make it pass.
- If you're unsure what they want, or a choice is scientific rather than
  technical (a threshold, a method, a parameter), ask.
- Record every choice that could change results in
  [docs/decisions.md](docs/decisions.md), in the same PR: what was chosen,
  why, the alternatives, and whether earlier results need re-running. Ask the
  user for the *why* in their own words; never invent their reasoning. If
  you picked a default yourself, say so in the entry, so they can confirm or
  change it.

## How work flows

Every change goes through a pull request (PR) that **a person reviews and
merges**. Never merge a PR yourself. Review by someone other than the author
is good practice but not required: many projects have one developer. If the
user works alone, help them review it themselves (see *Self-review* below).

1. **Start from an issue** if there is one, and from the latest `main`.
2. **Create a branch** named `<issue-number>-<short-slug>` (e.g.
   `12-ome-tiff-reader`), or just a short slug without an issue. Never commit
   to `main`. A pre-commit hook enforces this: in a new copy of the
   repository, check it's installed (`.git/hooks/pre-commit` exists) and if
   not, run `pre-commit install` once, after installing the `dev` extras.
3. **Commit small and often.** One logical change per commit. Stage files by
   name (not `git add .`), and check `git status` and the diff first. Run the
   tests before committing.
4. **Write clear commit messages** using
   [Conventional Commits](https://www.conventionalcommits.org/):
   `<type>(optional scope): <description>`, e.g.
   `feat(io): read OME-TIFF lazily`. Types: `feat`, `fix`, `docs`, `style`,
   `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `revert`. The
   description is short, imperative, lower case, with no full stop. Add a body
   explaining *why* when it isn't obvious. Mark breaking changes with `!`
   (`feat!: …`) or a `BREAKING CHANGE:` footer.
5. **Acknowledge AI help** in each commit you substantially write, with a
   trailer naming the tool and model: `Assisted-by: <tool> (<model>)`. The
   guide asks for AI use to be acknowledged, but AI is never listed as an
   author ([guidance/ai-use.md](guidance/ai-use.md)).
6. **Update `CHANGELOG.md`** under `## [Unreleased]` in every PR that changes
   what users get (see *Changelog* below). Update `ROADMAP.md` if the PR
   finishes or uncovers planned work.
7. **Push the branch and open a PR** using the template. Say what changed,
   why, how it was checked, and how AI was used. Then stop: a person reviews
   and merges. If they review alone, open it as a draft (`gh pr create
   --draft`) and say why: GitHub won't merge a draft, so it waits until
   they've checked it after a break. Tell them that once they have, they
   click **Ready for review** (or ask you to: `gh pr ready`), then merge.
8. **Tidy up after the merge.** Once the PR shows as merged on GitHub, switch
   to `main`, pull, and delete the branch, both locally and on GitHub (unless
   GitHub already deleted it): `git branch -d <branch>` and
   `git push origin --delete <branch>`. If `git branch -d` refuses because the
   PR was squash- or rebase-merged, check the PR really is merged, then use
   `-D`. If the branch has commits that never reached `main`, stop and ask.
   Never delete a branch whose PR is still open or was closed unmerged
   without asking.

Self-review, when the user is the only reviewer: the aim is an honest check,
not agreement with your own summary
([REVIEWING.md](.github/REVIEWING.md#reviewing-your-own-pr) has their checklist).

- Walk them through the diff file by file, not your description of it.
- Say where you're least sure: assumptions, untested paths, choices you made
  for them (defaults, thresholds, units). Don't describe your own work as
  correct.
- Offer to break the code on purpose to show a test catches it, and to
  suggest a fresh session, without this one's context, for a second opinion.
- Never hurry them to merge. Suggest stopping and coming back later, and
  getting a colleague for changes that alter scientific results.

Other git rules:

- Never force-push, rewrite pushed history, or push to `main`. Amending a
  commit is fine until it's pushed.
- Never skip the pre-commit checks (`git commit --no-verify` or `-n`). If one
  fails, fix the cause or explain it to the user.
- Never change the user's `git config`.
- GitHub closes an issue when a merged PR or commit says *fixes*, *closes* or
  *resolves* before `#N`, even in phrases like "doesn't fix #N". Only write
  that for an issue the PR completely resolves. Otherwise write "part of #N"
  or "see #N".

## Versions and releases

Versions follow [Semantic Versioning](https://semver.org/): `MAJOR.MINOR.PATCH`,
tagged `vX.Y.Z`. `pyproject.toml` is the single source of truth. Code reads
it via `importlib.metadata`.

- The **public surface** is: command-line commands and options, napari widgets
  and their parameters, importable functions, install requirements (Python
  version, dependencies, extras), and default outputs (file formats, axes,
  units, scales).
- **Patch:** bug fixes with no change to the public surface.
- **Minor:** backwards-compatible additions (new features or options),
  deprecations.
- **Major:** anything that breaks existing users (removing or renaming
  something public, raising the minimum Python, changing default outputs).
- Before 1.0.0, a breaking change bumps the minor version and is marked
  `**Breaking:**` in the changelog.
- Docs, tests, CI and refactors that ship nothing new need no bump.

The version changes **only** in a release commit, which a person decides to
make. When a merged change is worth releasing, *suggest* a release, saying
which level and why. Don't make one unless asked. Use the
**prepare-release** skill.

## Changelog

`CHANGELOG.md` follows [Keep a Changelog](https://keepachangelog.com/). Add
entries under `## [Unreleased]` in sections `Added`, `Changed`, `Deprecated`,
`Removed`, `Fixed`, `Security`, with a link to the PR and issue. Put tests,
CI and project docs under `Development`. Write for users: what changed for
them, not how the code changed. Automated dependency updates (Dependabot PRs)
don't get entries.

## Where things go

Organise by role, not by language. Keep the repository as small and plain as
the project allows: the people using it may be new to all this. Ask before
adding a new top-level folder. Add an optional part (documentation website,
container, Fiji scripts, notebooks) with the **add-part** skill, not by hand,
so it's set up the same way as in every other project.

| Folder | What goes there |
| --- | --- |
| `src/biolaunch/` | The launcher: engine handling, planning and security checks, with thin interfaces on top (desktop app in `gui/`, command line) |
| `images/` | Container recipes: the shared display image and the layered tool images |
| `packaging/` | Installers for Windows, macOS and Linux |
| `examples/` | Example site settings, extra catalogue entries, an HPC job script and the admin sudo rule |
| `tests/` | Tests of the launcher |
| `tests/repository/` | The template's checks on the repository itself. Kept up to date by `update-from-template`; don't edit |
| `.github/` | How to contribute and review, the checks that run on GitHub, and scripts that maintain the repository (`tools/`), not analysis |
| `docs/` | The documentation site (user guide, admin guide, design) and the decision log (`decisions.md`) |
| `guidance/` | The CCP-volumeEM guide, distilled. Updated by `update-guidance`; don't edit |
| `data/`, `results/` | Never in git: data stays on institute storage |

## Code

- Python, `src/` layout, packaged with `pyproject.toml`. Keep the logic in
  plain functions, separate from interfaces (desktop app, command line), so
  every interface uses the same code.
- Every public function, class and module gets a
  [NumPy-style docstring](https://numpydoc.readthedocs.io/en/latest/format.html).
- Comments explain *why* (a constraint, a workaround, a non-obvious choice),
  not what the code already says. No history in comments ("changed X",
  "fixed bug"): that's what commits are for.
- Match the style, naming and comment density of the surrounding code. Run
  `ruff check .` and `ruff format .` before committing.
- Prefer well-established libraries over writing your own. Before building a
  new tool or feature, check whether one already exists (the
  **find-existing-tools** skill). Ask before adding a dependency, and add it
  to `pyproject.toml`.

## Tests

- Use pytest. Every new behaviour or bug fix comes with a test.
- Write tests from the expected **answer**, worked out independently of the
  code (e.g. by hand from a small synthetic volume), not by running the code
  and copying its output. Ideally a person writes or checks the expected
  values ([guidance/ai-use.md](guidance/ai-use.md)).
- Never edit a test just to make it pass. If a test seems wrong, explain why
  and ask.
- Use small synthetic data in tests, never real datasets.
- See [guidance/testing.md](guidance/testing.md) for installation, unit,
  integration, GPU and container tests.

## Volume EM and CLEM data

- **Never commit data**, images, results or model weights. `data/` and
  `results/` are git-ignored. Link to data in a public archive by DOI instead.
- **Two safety checks** run on every PR (and the first also before each
  commit, with pre-commit): `.github/tools/check_repository_files.py` blocks data,
  images, model weights and files over 1 MB, and gitleaks blocks secrets. If
  one fails, don't just delete the file in a new commit: it stays in the
  history. Explain this to the user and stop. A data file needs a fresh
  branch without that commit. A secret must be treated as exposed: tell the
  user to revoke and replace it, then ask a maintainer. Never weaken either
  check, or add to `.github/allowed-files.txt`, without the user's agreement.
- **Don't send research data to an AI service.** Don't paste unpublished
  images, patient or personal data, or credentials into a prompt unless the
  service's terms and the project's approvals allow it.
- **Assume volumes don't fit in memory.** Read lazily (dask), process chunk by
  chunk, and write results block by block. Never call `.compute()` or
  `np.asarray()` on a whole volume without a reason.
- **Use OME-Zarr** for image input and output where possible
  ([guidance/ome-zarr.md](guidance/ome-zarr.md)).
- **Keep physical metadata with the data:** voxel size, units, axis order and
  names, translations and transforms. Carry it through every step and write
  it to the output. Volume EM voxels are often anisotropic (e.g. 8 nm
  in-plane, 16 nm slices): never assume isotropy.
- **Report measurements in physical units**, and state the unit.
- **CLEM and registration:** say which coordinate space every array and
  transform is in (e.g. light microscopy → EM). Store transforms in the
  OME-NGFF coordinate-transform format with named input and output spaces.
- **Record provenance** for every output: software version, parameters,
  inputs ([guidance/fair-data.md](guidance/fair-data.md)).
- **Make long jobs resumable:** save intermediate results so a re-run can
  continue instead of starting over
  ([guidance/large-data-and-workflows.md](guidance/large-data-and-workflows.md)).
- **Be efficient with heavy compute.** Request only the memory and cores a job
  needs ([guidance/green-computing.md](guidance/green-computing.md)).

## Guidance

[`guidance/`](guidance/README.md) is a distilled copy of the CCP-volumeEM good
practice guide. Before working in an area, read the matching page:

| Area                                        | Page                                    |
| ------------------------------------------- | --------------------------------------- |
| Project setup, docs, comments, maintenance | `guidance/software-development.md`      |
| Using AI, AI-use statements                 | `guidance/ai-use.md`                    |
| Tests and CI                                | `guidance/testing.md`                   |
| Image I/O, metadata, transforms             | `guidance/ome-zarr.md`                  |
| Big data, pipelines, HPC                    | `guidance/large-data-and-workflows.md`  |
| Metadata, provenance, sharing data          | `guidance/fair-data.md`                 |
| Docker, Apptainer                           | `guidance/containers.md`                |
| napari plugins                              | `guidance/napari-plugins.md`            |
| Releases, licences, going public            | `guidance/publishing.md`                |
| Heavy compute                               | `guidance/green-computing.md`           |

## Skills

Step-by-step procedures live in `.agents/skills/<name>/SKILL.md`. If your
assistant doesn't load skills automatically, read the file and follow it.

| Skill              | Use it to…                                                         |
| ------------------ | ------------------------------------------------------------------ |
| `start-project`    | set up a new repository made from this template                   |
| `find-existing-tools` | look for existing tools that already do the job, before building one |
| `quick-script`     | write a single standalone script for a one-off job, without a project |
| `new-fiji-script`  | write a Fiji script or macro (with Script Parameters) and its tests |
| `review-changes`   | check a branch against these standards before opening a PR        |
| `prepare-release`  | choose a version and prepare a release                            |
| `update-guidance`  | check the CCP-volumeEM guide for changes and update `guidance/`   |
| `update-from-template` | bring the template's later improvements into this project     |
| `add-part`         | add an optional part left out at setup (docs site, container, Fiji, notebooks) |

## Commands

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
python -m pip install -e ".[dev]"                   # install for development
pre-commit install                                  # once per copy: checks before each commit
pytest                                              # run the tests
pytest --cov --cov-report=term-missing              # with coverage
ruff check . && ruff format --check .               # lint
mkdocs serve                                        # preview the docs site, if there is one
python .github/tools/check_guidance.py                      # has the guide changed?
python .github/tools/check_template.py                      # has the template changed?
python .github/tools/parts.py list                          # optional parts: which this project has
```

Before installing anything, check that the virtual environment is active
(`python -c "import sys; print(sys.prefix)"` should point into `.venv`).

## Project-specific notes

<!-- Rules, decisions and exceptions specific to this project go here, not in
guidance/ (which gets overwritten by updates). -->

- Left out: Container (Docker, Apptainer) (`container`). Add it with the add-part skill.
  (The project's own container recipes live in `images/`; see docs/decisions.md.)
- Left out: Fiji scripts (`fiji`). Add it with the add-part skill.
- Left out: Jupyter notebooks (`notebooks`). Add it with the add-part skill.
- Extra top-level folders, agreed in docs/decisions.md: `images/` (the shared display
  sidecar and layered tool images) and `packaging/` (PyInstaller, Inno Setup, dmg,
  AppImage).
- Security is the core feature: never weaken a check in `binds.py`, the hardened
  flags in `runtimes/`, or the "no secrets on command lines" rule without an entry in
  docs/decisions.md and a maintainer's agreement. `tests/test_planner.py` and
  `tests/test_binds.py` encode these rules.
- Users are biologists: every message shown to them must say, in plain words, what
  happened and what to do. New failure patterns go in `troubleshoot.py`.
- Keep the docs in step with the code, in the same PR: a change to what people see or
  type (the app, commands and options, catalogue tools, messages) updates the matching
  page in `docs/`. `tests/test_docs_in_sync.py` fails for an undocumented command,
  option or tool. After changing the app's windows, run
  `python .github/tools/make_screenshots.py`, look at the pictures it changes in
  `docs/images/`, and commit them; a new picture needs adding to `SHOTS` in that
  script. After a merge, the *Screenshots* workflow remakes them on GitHub and, if any
  differ, opens an issue with a link to open the "docs: refresh screenshots" PR (the
  organisation doesn't let workflows open PRs themselves).
- Tests that start real containers are marked `engine` and need
  `BIOLAUNCH_TEST_ENGINE`. GUI tests run with `QT_QPA_PLATFORM=offscreen`.
