"""Apptainer commands (HPC).

Apptainer shares the computer's network and runs as the person. Isolation
comes from ``--containall`` (private /tmp, IPC and process space, clean
environment, no automatic home), explicit binds only, private per-session
folders for sockets, and per-session secrets.
"""

from __future__ import annotations

from ..detect import HostFacts, RuntimeInfo
from ..spec import ContainerSpec

CONTAINER_HOME = "/home/biolaunch"


class ApptainerRenderer:
    """Build ``apptainer`` command lines."""

    kind = "apptainer"

    def __init__(self, info: RuntimeInfo, facts: HostFacts):
        self.info = info
        self.facts = facts
        self.exe = info.path or "apptainer"

    def _common(self, s: ContainerSpec) -> list[str]:
        a = ["--containall", "--cleanenv"]
        a += ["--home", f"{s.home}:{CONTAINER_HOME}"] if s.home else ["--no-home"]
        if s.tmp:
            # Otherwise /tmp is kept in memory and holds only 64 MB (`sessiondir max size`).
            a += ["--workdir", s.tmp]
        if not s.readonly_rootfs:
            a += ["--writable-tmpfs"]
        if s.gpu:
            a += ["--nv"]  # only the GPUs the scheduler gave the job (CUDA_VISIBLE_DEVICES)
        for m in s.mounts:
            a += ["--bind", f"{m.src}:{m.dst}:{'ro' if m.ro else 'rw'}"]
        if s.workdir:
            a += ["--pwd", s.workdir]
        for k, v in s.env.items():
            a += ["--env", f"{k}={v}"]
        if s.env_file:
            a += ["--env-file", s.env_file]
        return a

    def run(self, s: ContainerSpec, **_limits) -> list[str]:
        image = s.sif or f"docker://{s.image}"
        if s.detach:
            # `instance run` (Apptainer >= 1.1) runs the runscript (the OCI entrypoint)
            # as a named background instance, stopped with `apptainer instance stop`.
            return [
                self.exe,
                "instance",
                "run",
                *self._common(s),
                image,
                s.name,
                *(s.command or []),
            ]
        if s.command:
            return [self.exe, "exec", *self._common(s), image, *s.command]
        return [self.exe, "run", *self._common(s), image]

    def stop(self, name: str, grace: int = 10) -> list[str]:
        return [self.exe, "instance", "stop", "-t", str(grace), name]

    def kill(self, name: str) -> list[str]:
        return [self.exe, "instance", "stop", "-F", name]

    def list_instances(self) -> list[str]:
        return [self.exe, "instance", "list", "--json"]

    def pull(self, ref: str, dest: str, arch: str | None = None) -> list[str]:
        # --arch picks the image build; Apptainer otherwise takes this computer's own.
        return [self.exe, "pull", *(["--arch", arch] if arch else []), dest, f"docker://{ref}"]
