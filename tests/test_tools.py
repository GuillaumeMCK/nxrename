import hashlib
import io
import zipfile

import pytest

from nxrename import config, tools


@pytest.fixture
def fake_release(monkeypatch, tmp_path):
    """Serve a tiny zip in place of the GitHub release."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(tools.exe_name(), b"fake binary")
    payload = buf.getvalue()
    monkeypatch.setattr(config, "CACHE", tmp_path)
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: io.BytesIO(payload))

    def set_digest(digest):
        monkeypatch.setitem(config.NSTOOL_BUILDS, tools.system_key(), ("test", digest))

    return payload, set_digest


def test_installs_verified_download(fake_release):
    payload, set_digest = fake_release
    set_digest(hashlib.sha256(payload).hexdigest())
    assert tools.install_nstool().read_bytes() == b"fake binary"


def test_rejects_wrong_checksum(fake_release):
    _, set_digest = fake_release
    set_digest("0" * 64)
    with pytest.raises(ValueError, match="checksum"):
        tools.install_nstool()
    assert not tools.installed_path().exists()
