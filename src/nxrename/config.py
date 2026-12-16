"""Defaults and pinned download locations."""
import os
from pathlib import Path

# environment variables override the defaults; command line arguments override both
DEFAULT_DIR = os.environ.get("NXRENAME_DIR") or "."
DEFAULT_KEYS = os.environ.get("NXRENAME_KEYS") or str(Path.home() / ".switch" / "prod.keys")
DEFAULT_REGIONS = "US.en,GB.en"
EXTS = {".nsp", ".nsz", ".xci", ".xcz", ".nup"}

CACHE = Path(os.environ.get("NXRENAME_CACHE") or Path.home() / ".cache" / "nxrename")

TITLEDB_URL = "https://raw.githubusercontent.com/blawar/titledb/master/{}.json"

NSTOOL_VERSION = "1.9.2"
NSTOOL_URL = ("https://github.com/jakcron/nstool/releases/download/"
              "v{version}/nstool-v{version}-{build}.zip")
# (system, machine) -> (build name, SHA-256 of the zip)
NSTOOL_BUILDS = {
    ("Linux", "x86_64"): (
        "ubuntu_x86_64", "2ab1d484d79199d1bb428cb920a49cece0ae4d7129c80120eaf48b7361785351"),
    ("Darwin", "x86_64"): (
        "macos_x86_64", "4a483d9a04e353afc59cabc0070d92b2e9e98627ac631168830890dd8cf98ad0"),
    ("Darwin", "arm64"): (
        "macos_arm64", "fe3df0b0e7ec8205d56834577a20b26e42554456e086e86e3b9e5fe749d3b378"),
    ("Windows", "x86_64"): (
        "win_x64", "34659dc47249a3c00f7fc88a11f4e5ba14dfbec0a6a96b4f3f71368a7e1c9374"),
}
