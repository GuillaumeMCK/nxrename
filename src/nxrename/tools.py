"""Find nstool, or install the pinned release into the cache."""
import os
import platform
import shutil
import zipfile
from pathlib import Path

from . import config
from .download import fetch


def system_key():
    machine = platform.machine().lower()
    machine = {"amd64": "x86_64", "aarch64": "arm64"}.get(machine, machine)
    return platform.system(), machine


def exe_name():
    return "nstool.exe" if platform.system() == "Windows" else "nstool"


def installed_path():
    return config.CACHE / "tools" / f"nstool-{config.NSTOOL_VERSION}" / exe_name()


def install_nstool():
    key = system_key()
    if key not in config.NSTOOL_BUILDS:
        raise ValueError(f"no prebuilt nstool for {key[0]} {key[1]}: "
                         "build it from source and pass --nstool")
    build, digest = config.NSTOOL_BUILDS[key]
    url = config.NSTOOL_URL.format(version=config.NSTOOL_VERSION, build=build)
    target = installed_path()
    archive = fetch(url, target.parent / "nstool.zip", sha256=digest)
    with zipfile.ZipFile(archive) as z:
        data = z.read(exe_name())  # take only the one file we expect
    temp = target.with_name(target.name + ".part")
    temp.write_bytes(data)
    os.chmod(temp, 0o755)
    temp.replace(target)
    archive.unlink()
    return target


def get_nstool(given=None):
    """--nstool wins, then PATH, then our cached copy, then a fresh download."""
    if given:
        if not Path(given).is_file():
            raise ValueError(f"nstool not found: {given}")
        return str(Path(given).resolve())
    found = shutil.which("nstool")
    if found:
        return found
    cached = installed_path()
    return str(cached if cached.is_file() else install_nstool())
