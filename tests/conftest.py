import os
import tempfile
import time
from pathlib import Path

HOME = Path(tempfile.mkdtemp(prefix="keepers-test-"))
os.environ.update(KEEPERS_HOME=str(HOME), KEEPERS_VISUAL_SEARCH="false", KEEPERS_VISION="off")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from keepers import api  # noqa: E402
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


def wait(client: TestClient) -> dict:
    for _ in range(300):
        job = client.get("/api/job").json()
        if not job["running"]:
            return job
        time.sleep(0.1)
    raise TimeoutError


@pytest.fixture(scope="session")
def owner(shoot) -> TestClient:
    client = TestClient(api.app)
    api.lib()
    assert client.get(f"/api/login?token={api.state.token}", follow_redirects=False).status_code == 303
    client.post("/api/scan", json={"folder": str(shoot)})
    assert "error" not in wait(client)
    return client
