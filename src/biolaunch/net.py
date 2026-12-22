"""HTTPS requests that trust the same certificate authorities as the computer.

The packaged app brings its own Python, whose list of trusted authorities points
at a folder that exists only on the computer that built it. Without a list, every
HTTPS request fails, which looks as if the network were blocked.
"""

from __future__ import annotations

import os
import ssl
import sys
import urllib.request
from functools import lru_cache

# The system's own list: macOS and Alpine, Debian/Ubuntu, Fedora/RHEL, openSUSE.
CA_BUNDLES = (
    "/etc/ssl/cert.pem",
    "/etc/ssl/certs/ca-certificates.crt",
    "/etc/pki/tls/certs/ca-bundle.crt",
    "/etc/ssl/ca-bundle.pem",
)


def _python_has_authorities() -> bool:
    if sys.platform.startswith("win"):
        return True  # Python reads the Windows certificate store itself
    found = ssl.get_default_verify_paths()
    if found.cafile:
        return True
    return bool(found.capath and os.listdir(found.capath))


@lru_cache(maxsize=1)
def https_context() -> ssl.SSLContext:
    """Full certificate checking, with the system's authorities if Python finds none."""
    ctx = ssl.create_default_context()
    if not _python_has_authorities():
        bundle = next((b for b in CA_BUNDLES if os.path.exists(b)), None)
        if bundle:
            ctx.load_verify_locations(bundle)
    return ctx


def urlopen(request: str | urllib.request.Request, timeout: float):
    """``urllib.request.urlopen`` with [`https_context`][biolaunch.net.https_context]."""
    return urllib.request.urlopen(  # noqa: S310 - callers pass https addresses
        request, timeout=timeout, context=https_context()
    )
