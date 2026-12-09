"""Turn runtime-neutral :class:`~biolaunch.spec.ContainerSpec` objects into commands."""

from ..detect import HostFacts
from .apptainer import ApptainerRenderer
from .oci import OCIRenderer


def renderer_for(name: str, facts: HostFacts):
    """The command renderer for engine ``name`` (``docker``, ``podman`` or ``apptainer``)."""
    info = facts.runtimes[name]
    if name in ("docker", "podman"):
        return OCIRenderer(info, facts)
    if name == "apptainer":
        return ApptainerRenderer(info, facts)
    raise ValueError(name)


__all__ = ["renderer_for", "OCIRenderer", "ApptainerRenderer"]
