"""Docker and Podman commands, with a hardened default profile."""

from __future__ import annotations

from ..detect import HostFacts, RuntimeInfo
from ..spec import ContainerSpec, Mount

CONTAINER_HOME = "/home/biolaunch"
LABEL = "org.biolaunch.session"


class OCIRenderer:
    """Build ``docker``/``podman`` command lines.

    Every container: runs as the person (never root), has no Linux
    capabilities and can't gain privileges, has a read-only system disk, a
    process limit, network unless the catalogue says ``network: false``, ports
    only on 127.0.0.1, and only the folders it was given.
    """

    kind = "oci"

    def __init__(self, info: RuntimeInfo, facts: HostFacts):
        self.info = info
        self.facts = facts
        self.exe = info.path if info.path else info.name

    def _user(self) -> list[str]:
        if self.info.name == "podman" and (self.info.rootless or self.info.desktop_vm):
            return ["--userns=keep-id"]
        uid = self.facts.uid if self.facts.uid is not None else 1000
        gid = self.facts.gid if self.facts.gid is not None else 1000
        return ["--user", f"{uid}:{gid}"]

    @staticmethod
    def _mount(m: Mount) -> list[str]:
        kind = "volume" if m.kind == "volume" else "bind"
        spec = f"type={kind},source={m.src},target={m.dst}"
        if m.ro:
            spec += ",readonly"
        return ["--mount", spec]

    def run(
        self,
        s: ContainerSpec,
        pids_limit: int = 4096,
        memory: str | None = None,
        cpus: str | None = None,
    ) -> list[str]:
        a = [self.exe, "run", "--rm", "--name", s.name, "--hostname", "biolaunch"]
        a += ["-d"] if s.detach else ["--init", "-i"]
        if s.platform:
            # Without it, Docker Desktop and Podman refuse images that lack a build for
            # this computer's processor instead of emulating them.
            a += ["--platform", s.platform]
        a += self._user()
        a += ["--cap-drop=ALL", "--security-opt=no-new-privileges", f"--pids-limit={pids_limit}"]
        # Podman's virtual machine on macOS and Windows runs Fedora with SELinux
        # enforcing, whatever the computer itself has. Its labels stop the display from
        # creating the X socket in the shared in-memory volume.
        podman_vm = self.info.name == "podman" and self.info.desktop_vm
        if self.facts.selinux or podman_vm:
            # Relabelling (:z) would permanently change the labels on the person's
            # own folders; disabling labelling for this container is the safer trade.
            a += ["--security-opt=label=disable"]
        memory = s.memory or memory
        cpus = s.cpus or cpus
        if memory:
            a += [f"--memory={memory}"]
        if cpus:
            a += [f"--cpus={cpus}"]
        if s.readonly_rootfs:
            a += ["--read-only", "--tmpfs", "/tmp:rw,nosuid,nodev,size=4g"]
        if s.shm_size:
            a += [f"--shm-size={s.shm_size}"]
        if not s.network and not s.ports:
            a += ["--network=none"]
        for p in s.ports:
            a += ["-p", f"{p.host_ip}:{p.host_port}:{p.container_port}"]
        cdi_gpu = s.gpu and self.info.name == "podman"
        if s.gpu:
            if cdi_gpu:
                a += ["--device", "nvidia.com/gpu=all"]  # CDI: `nvidia-ctk cdi generate`
            else:
                a += ["--gpus", "all"]
            a += ["-e", "NVIDIA_DRIVER_CAPABILITIES=compute,utility,graphics"]
        # The NVIDIA CDI spec already adds the card's /dev/dri nodes. Adding the folder
        # again makes runc fail to create the same node twice (docs/decisions.md).
        if s.dri and self.facts.dri and not cdi_gpu:
            a += ["--device", "/dev/dri"]
        if s.home:
            a += self._mount(Mount(s.home, CONTAINER_HOME)) + ["-e", f"HOME={CONTAINER_HOME}"]
        for m in s.mounts:
            a += self._mount(m)
        if s.workdir:
            a += ["-w", s.workdir]
        for k, v in s.env.items():
            a += ["-e", f"{k}={v}"]
        if s.env_file:
            a += ["--env-file", s.env_file]  # secrets stay out of the process list
        for k, v in s.labels.items():
            a += ["--label", f"{k}={v}"]
        command = list(s.command or [])
        if s.entrypoint is not None:
            a += ["--entrypoint", s.entrypoint[0] if s.entrypoint else ""]
            command = [*s.entrypoint[1:], *command]
        a.append(s.image)
        return a + command

    # ---- management -------------------------------------------------------
    def stop(self, name: str, grace: int = 10) -> list[str]:
        return [self.exe, "stop", "-t", str(grace), name]

    def kill(self, name: str) -> list[str]:
        return [self.exe, "kill", name]

    def rm(self, name: str) -> list[str]:
        return [self.exe, "rm", "-f", name]

    def ps_labelled(self, label: str = LABEL) -> list[str]:
        return [self.exe, "ps", "-a", "--filter", f"label={label}", "--format", "{{json .}}"]

    def stats(self, names: list[str]) -> list[str]:
        return [self.exe, "stats", "--no-stream", "--format", "{{json .}}", *names]

    def top_pids(self, name: str) -> list[str]:
        if self.info.name == "podman":
            return [self.exe, "top", name, "hpid"]
        return [self.exe, "top", name, "-eo", "pid"]

    def volume_create(self, name: str, opts: dict[str, str], labels: dict[str, str]) -> list[str]:
        a = [self.exe, "volume", "create"]
        for k, v in opts.items():
            a += ["--opt", f"{k}={v}"]
        for k, v in labels.items():
            a += ["--label", f"{k}={v}"]
        return a + [name]

    def volume_rm(self, name: str) -> list[str]:
        return [self.exe, "volume", "rm", "-f", name]

    def pull(self, ref: str, platform: str | None = None) -> list[str]:
        return [self.exe, "pull", *(["--platform", platform] if platform else []), ref]

    def image_exists(self, ref: str) -> list[str]:
        return [self.exe, "image", "inspect", "--format", "{{.Id}}", ref]

    def image_digests(self, ref: str) -> list[str]:
        return [self.exe, "image", "inspect", "--format", "{{json .RepoDigests}}", ref]
