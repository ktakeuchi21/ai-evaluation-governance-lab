from collections.abc import Iterator

import pytest

from scripts.test_stack import LiveStack, SandboxDatabase, disposable_database, live_stack


@pytest.fixture
def database() -> Iterator[SandboxDatabase]:
    with disposable_database() as sandbox:
        yield sandbox


@pytest.fixture(scope="module")
def stack() -> Iterator[LiveStack]:
    with live_stack() as running:
        yield running
