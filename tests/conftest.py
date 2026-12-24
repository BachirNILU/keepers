import os
import tempfile
from pathlib import Path

HOME = Path(tempfile.mkdtemp(prefix="keepers-test-"))
os.environ.update(KEEPERS_HOME=str(HOME), KEEPERS_VISUAL_SEARCH="false", KEEPERS_VISION="off")

import pytest  # noqa: E402

from keepers.config import Settings  # noqa: E402
from keepers.demo import make_shoot  # noqa: E402
from keepers.library import Library  # noqa: E402


@pytest.fixture(scope="session")
def shoot(tmp_path_factory) -> Path:
    folder = tmp_path_factory.mktemp("shoot")
    make_shoot(folder)
    return folder


@pytest.fixture
def env(tmp_path) -> tuple[Settings, Library]:
    s = Settings(home=tmp_path / "home", visual_search=False)
    s.cache.mkdir(parents=True)
    return s, Library(s.db)
