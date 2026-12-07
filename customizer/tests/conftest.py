"""The OpenSCAD runner shared by the customizer tests.

Tests that need OpenSCAD take the `customizer` fixture. OpenSCAD is looked up only
when such a test first runs it, and a missing OpenSCAD fails that test with a
message saying how to set OPENSCAD. Jobs declared with scad.prefetch start in
a thread pool as soon as the first of these tests runs, in test order.
"""
from __future__ import annotations

from collections.abc import Iterator

import pytest
from scad import Customizer, OpenSCADError, OpenSCADNotFound, find_openscad

_JOBS = pytest.StashKey[list]()
_RUNNER = pytest.StashKey[Customizer]()


def pytest_collection_finish(session: pytest.Session) -> None:
    """Remember the jobs of the selected tests, in the order they will run."""
    jobs = []
    for item in session.items:
        jobs += getattr(getattr(item, 'function', None), 'openscad_jobs', ())
    session.config.stash[_JOBS] = jobs


def _locate() -> str:
    try:
        return find_openscad()
    except OpenSCADNotFound as error:
        message = str(error)
    pytest.fail(message, pytrace=False)


@pytest.fixture(scope='session')
def customizer(request: pytest.FixtureRequest,
               tmp_path_factory: pytest.TempPathFactory) -> Iterator[Customizer]:
    """Runs the customizer in OpenSCAD, caching each distinct job for the session."""
    runner = request.config.stash[_RUNNER] = Customizer(tmp_path_factory.mktemp('openscad'),
                                                        locate=_locate)
    try:
        runner.start(request.config.stash.get(_JOBS, []))
    except (pytest.fail.Exception, OpenSCADError):
        pass  # Each test that needs OpenSCAD fails with the reason when it asks for it.
    yield runner
    runner.close()


def pytest_terminal_summary(terminalreporter, exitstatus: int, config: pytest.Config) -> None:
    """Report how many OpenSCAD jobs ran, and how many no test declared with prefetch."""
    runner = config.stash.get(_RUNNER, None)
    if runner is not None and any(runner.started.values()):
        started = runner.started
        terminalreporter.write_line(f'OpenSCAD jobs: {started["ahead"]} started ahead, '
                                    f'{started["on_demand"]} on demand')
