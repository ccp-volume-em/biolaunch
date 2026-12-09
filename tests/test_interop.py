"""BioContainers interoperability and the Nextflow export."""

import pytest
from helpers import HPC_JOB, host

from biolaunch import biocontainers as bc
from biolaunch.binds import Bind
from biolaunch.catalog import Settings, Tool, load_catalog
from biolaunch.launcher import render_dry_run
from biolaunch.nextflow import export_config, label
from biolaunch.planner import Planner
from biolaunch.records import LaunchConfig
from biolaunch.session import Session

FASTQC = "fastqc:0.12.1--hdfd78af_0"


def test_exact_reference_resolves_offline_to_all_three_formats():
    c = bc.resolve(FASTQC)
    assert c.docker == "quay.io/biocontainers/fastqc:0.12.1--hdfd78af_0"
    assert c.sif_url == "https://depot.galaxyproject.org/singularity/fastqc:0.12.1--hdfd78af_0"
    assert str(c.cvmfs_path) == "/cvmfs/singularity.galaxyproject.org/all/fastqc:0.12.1--hdfd78af_0"


@pytest.mark.parametrize(
    "ref",
    [
        "quay.io/biocontainers/" + FASTQC,
        "biocontainers/" + FASTQC,
        "https://depot.galaxyproject.org/singularity/" + FASTQC,
    ],
)
def test_references_in_other_formats_are_understood(ref):
    assert bc.parse_ref(ref) == ("fastqc", "0.12.1--hdfd78af_0")


def test_newest_docker_image_is_chosen_from_the_registry(monkeypatch):
    versions = [
        {
            "meta_version": "0.11.9",
            "images": [
                {
                    "image_type": "Docker",
                    "image_name": "quay.io/biocontainers/fastqc:0.11.9--0",
                    "updated": "2020-01-01",
                    "size": 1,
                }
            ],
        },
        {
            "meta_version": "0.12.1",
            "images": [
                {
                    "image_type": "Singularity",
                    "image_name": "https://depot.galaxyproject.org/singularity/fastqc:0.12.1--hdfd78af_0",
                    "updated": "2024-01-01",
                },
                {
                    "image_type": "Docker",
                    "image_name": "quay.io/biocontainers/fastqc:0.12.1--hdfd78af_0",
                    "updated": "2024-01-01",
                    "size": 2,
                },
            ],
        },
    ]
    monkeypatch.setattr(
        bc,
        "_get",
        lambda path: (
            versions
            if path.endswith("versions")
            else {"description": "QC for reads", "license": "GPL"}
        ),
    )
    c = bc.resolve("fastqc")
    assert c.tag == "0.12.1--hdfd78af_0" and c.description == "QC for reads"


def test_added_tool_appears_in_the_catalogue_as_pinned_batch_tool():
    key = bc.add_to_catalog(bc.resolve(FASTQC))
    t = load_catalog()[key]
    assert t.source == "biocontainers" and t.gui == "none" and t.pinned
    assert t.sif_url.startswith("https://depot.galaxyproject.org/")


def _apptainer_plan(tool, tmp_path):
    facts = host(**HPC_JOB)
    work = tmp_path / "w"
    work.mkdir(exist_ok=True)
    s = Settings(user_sif_store=str(tmp_path / "sif"))
    sess = Session.create(tool.name, "headless", "apptainer", "ana", "node1")
    cfg = LaunchConfig(
        tool.name,
        mode="headless",
        runtime="apptainer",
        command=["fastqc", "-v"],
        binds=[Bind(str(work), "/work", "rw", role="work")],
    )
    plan = Planner(tool, facts, s, sess, cfg).build()
    return plan, render_dry_run(plan, sess)


def test_cvmfs_copy_is_used_without_downloading(tmp_path):
    sif = tmp_path / "fastqc.sif"
    sif.write_bytes(b"sif")
    tool = Tool(
        **{"name": "bc-fastqc", **bc.resolve(FASTQC).catalog_entry(), "cvmfs_path": str(sif)}
    )
    plan, text = _apptainer_plan(tool, tmp_path)
    assert str(sif) in text
    assert not any(s.kind == "prepare" and "download" in s.describe for s in plan.steps)


def test_ready_made_sif_is_downloaded_instead_of_converted(tmp_path):
    tool = Tool(
        **{
            "name": "bc-fastqc",
            **bc.resolve(FASTQC).catalog_entry(),
            "cvmfs_path": str(tmp_path / "absent.sif"),
        }
    )
    plan, _ = _apptainer_plan(tool, tmp_path)
    assert any("ready-made" in s.describe for s in plan.steps)


def test_nextflow_export_has_profiles_labels_and_hardening():
    tools = list(load_catalog().values())
    text = export_config(tools, Settings())
    for profile in ("biolaunch_docker", "biolaunch_podman", "biolaunch_apptainer"):
        assert profile in text
    assert f"withLabel: '{label(tools[0])}'" in text
    assert "--cap-drop=ALL" in text and "--userns=keep-id" in text
    assert "not pinned" in text  # honest about unpinned images
    assert text.count("{") == text.count("}")
