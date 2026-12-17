"""Shared fixtures. The real CSVs in data/toolA_coaching are opened read-only."""
import pytest

import golden
import helpers

from app.config import get_config
from app.context import RuleContext
from app.loader import load_raw
from app.store import Store
from app.validation import validate


@pytest.fixture(scope="session")
def config():
    return get_config({})  # defaults: AS_OF 2026-12-10, repo data folder


@pytest.fixture(scope="session")
def raw(config):
    return load_raw(config.data_dir)


@pytest.fixture(scope="session")
def clean(raw, config):
    return validate(raw, config.as_of)


@pytest.fixture(scope="session")
def ctx(clean, config):
    return RuleContext(store=Store(clean), as_of=config.as_of)


@pytest.fixture(scope="session")
def store(ctx):
    return ctx.store


@pytest.fixture(scope="session")
def issues_by_id(clean):
    out = {}
    for issue in clean.issues:
        out.setdefault(issue.issue_id, []).append(issue)
    return out


@pytest.fixture(scope="session", autouse=True)
def source_files_untouched(config):
    """/data must be byte-identical before and after the whole test run."""
    before = helpers.source_hashes(config.data_dir)
    assert before == golden.SOURCE_SHA256, "source CSVs differ from the recorded hashes"
    yield
    after = helpers.source_hashes(config.data_dir)
    assert after == before, "a test run changed the source CSVs"


# ------------------------------------------------------------------ API fixtures (T3)
import warnings  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

from app.main import create_app  # noqa: E402


@pytest.fixture(scope="session")
def client(config):
    """The real app over the real CSVs. Errors come back as responses, not exceptions."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        application = create_app(config)
    return TestClient(application, raise_server_exceptions=False)


@pytest.fixture(scope="session")
def matrix(client, clean):
    """Every principal x every guarded request, run once and shared by the API tests."""
    import matrix as matrix_module
    return matrix_module.run_matrix(client, clean)
