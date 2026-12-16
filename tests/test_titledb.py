import io
import json

import pytest

from nxrename import config
from nxrename.titledb import TitleDB


@pytest.fixture
def cache(monkeypatch, tmp_path):
    """Serve a one-game TitleDB and cache it in a temporary folder."""
    payload = json.dumps({"1": {"id": "01", "name": "Game"}}).encode()
    monkeypatch.setattr(config, "CACHE", tmp_path)
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: io.BytesIO(payload))
    return tmp_path / "US.en.names-v1.json"


def test_download_is_cached(cache, monkeypatch):
    assert TitleDB(["US.en"]).get("01") == "Game"
    monkeypatch.setattr("urllib.request.urlopen", None)  # a second download would fail
    assert TitleDB(["US.en"]).get("01") == "Game"
    assert [p.name for p in cache.parent.iterdir()] == [cache.name]


def test_damaged_cache_is_downloaded_again(cache):
    cache.write_text('{"01": "Ga')
    assert TitleDB(["US.en"]).get("01") == "Game"
    assert json.loads(cache.read_text()) == {"01": "Game"}
