"""Synthetic computers for tests: no real container engine needed."""

from __future__ import annotations

import os

from biolaunch.detect import HostFacts, RuntimeInfo


def rt(name: str, **kw) -> RuntimeInfo:
    kw.setdefault("usable", True)
    return RuntimeInfo(name, name, "1.0", **kw)


def host(**kw) -> HostFacts:
    base = dict(
        os="linux",
        arch="x86_64",
        hostname="ws1",
        user="ana",
        uid=os.getuid() if hasattr(os, "getuid") else 1000,
        gid=os.getgid() if hasattr(os, "getgid") else 1000,
        interactive=False,
        host_xauth=False,
    )
    base.update(kw)
    return HostFacts(**base)


LAPTOP_LINUX = dict(
    display=":0",
    display_local=True,
    x11_socket_dir="/tmp/.X11-unix",
    runtimes={"podman": rt("podman", rootless=True)},
    host_xpra="6.2",
)
MAC = dict(
    os="darwin", arch="arm64", runtimes={"docker": rt("docker", desktop_vm=True)}, host_xpra="6.2"
)
MAC_NO_XPRA = dict(os="darwin", arch="arm64", runtimes={"podman": rt("podman", desktop_vm=True)})
WINDOWS = dict(os="windows", uid=None, gid=None, runtimes={"podman": rt("podman", desktop_vm=True)})
HPC_JOB = dict(
    scheduler="slurm",
    job_id="123",
    ssh_session=True,
    shared_host=True,
    nvidia_gpu=True,
    runtimes={"apptainer": rt("apptainer", rootless=True)},
)
CLOUD_SSH = dict(
    cloud="aws",
    ssh_session=True,
    nvidia_gpu=True,
    runtimes={"docker": rt("docker", rootless=True, gpu_runtime=True)},
)
