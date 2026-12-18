import tomllib
from pathlib import Path

from app.main import __version__


def test_application_version_matches_oci_metadata():
    project = Path(__file__).resolve().parents[2]
    declared = tomllib.loads((project / "pyproject.toml").read_text(encoding="utf-8"))
    dockerfile = (project / "docker/Dockerfile").read_text(encoding="utf-8")
    assert declared["project"]["version"] == __version__
    assert f'org.opencontainers.image.version="{__version__}"' in dockerfile
