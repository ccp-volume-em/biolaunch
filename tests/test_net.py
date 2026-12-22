"""HTTPS from the packaged app, whose Python has no list of trusted authorities."""

import ssl
import sys
import urllib.error

import pytest
from helpers import MAC, host

from biolaunch import doctor, net
from biolaunch.catalog import Settings


@pytest.fixture
def no_authorities(monkeypatch, tmp_path):
    """Python as it is in the packaged app: its certificate paths don't exist."""
    monkeypatch.setenv("SSL_CERT_FILE", str(tmp_path / "missing.pem"))
    monkeypatch.setenv("SSL_CERT_DIR", str(tmp_path / "missing"))
    net.https_context.cache_clear()
    yield
    net.https_context.cache_clear()


@pytest.mark.skipif(sys.platform.startswith("win"), reason="Windows has its own store")
def test_the_systems_authorities_are_used_when_python_has_none(no_authorities):
    if not any(map(net.os.path.exists, net.CA_BUNDLES)):
        pytest.skip("this computer keeps its certificates somewhere else")
    assert ssl.create_default_context().cert_store_stats()["x509_ca"] == 0
    assert net.https_context().cert_store_stats()["x509_ca"] > 0


def test_certificates_are_always_checked(no_authorities, monkeypatch):
    monkeypatch.setattr(net, "CA_BUNDLES", ())  # nothing to fall back on
    ctx = net.https_context()
    assert ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname


@pytest.mark.parametrize(
    ("error", "status"),
    [
        (urllib.error.HTTPError("https://quay.io/v2/", 401, "Unauthorized", {}, None), "ok"),
        (urllib.error.URLError(ssl.SSLCertVerificationError("self-signed")), "untrusted"),
        (urllib.error.URLError(OSError("no route to host")), "unreachable"),
        (TimeoutError("timed out"), "unreachable"),
    ],
)
def test_why_the_registry_cant_be_used(monkeypatch, error, status):
    def fail(*_a, **_k):
        raise error

    monkeypatch.setattr(doctor, "urlopen", fail)
    assert doctor._registry_status() == status


def test_a_replaced_certificate_isnt_called_a_missing_network(monkeypatch):
    monkeypatch.setattr(doctor, "_registry_status", lambda: "untrusted")
    monkeypatch.setattr(doctor.display, "labels_command", lambda *_: [sys.executable, "-c", ""])
    checks = doctor.run_checks(host(**MAC), Settings())
    check = next(c for c in checks if c.name == "Network")
    assert "certificate" in check.summary and "inspection" in check.it_request
