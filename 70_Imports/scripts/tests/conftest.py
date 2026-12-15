from contextlib import ExitStack
import os
from pathlib import Path
import tempfile
import uuid

import pytest
from stock_test_tree import PYTEST_COMPLETE, SyntheticInputs, SyntheticTree, check_path, input_scope, temp_parent, watch_file_inputs


_OWNED = pytest.StashKey[SyntheticTree]()
_NATIVE = pytest.StashKey[SyntheticTree]()
_SOURCES = pytest.StashKey[SyntheticInputs]()
_INCOMPLETE = pytest.StashKey[bool]()
_CACHE_SOURCES = {
    "synthetic_cache_module.py": b"VALUE = 7\n",
    "test_synthetic_cache.py": (
        b"import synthetic_cache_module\n\n"
        b"def test_value():\n"
        b"    assert synthetic_cache_module.VALUE == 7\n"
    ),
}


def pytest_addoption(parser):
    parser.addoption("--keep-stock-temp", action="store_true", help="Retain successful Stock test trees")


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config):
    try:
        base = temp_parent()
        native = Path(config.option.basetemp or base / f"stock-native-{uuid.uuid4().hex}")
        check_path(native)
        try:
            native.lstat()
        except FileNotFoundError:
            config.option.basetemp = str(native)
        else:
            raise pytest.UsageError("Stock pytest requires a new --basetemp")
    except OSError as exc:
        raise pytest.UsageError("Stock pytest requires accessible temp parents") from exc


@pytest.fixture(scope="session")
def tmp_path_factory(request, tmp_path_factory):
    path = Path(request.config.option.basetemp)
    tree = request.session.stash[_NATIVE] = SyntheticTree.create(path, "pytest")
    request.session.stash[_SOURCES].trees.append(tree)
    # pytest otherwise clears an existing base on first use and removes links at exit.
    tmp_path_factory._basetemp = path
    try:
        with tree.track():
            yield tmp_path_factory
    finally:
        tmp_path_factory._basetemp = None


@pytest.fixture(scope="session")
def tmpdir_factory(tmp_path_factory, tmpdir_factory):
    # Legacy pytest shares the native factory but does not request its fixture.
    return tmpdir_factory


@pytest.fixture(scope="session")
def stock_run(request):
    tree = request.session.stash[_OWNED] = SyntheticTree.fresh(temp_parent(), "stock-cases-", "pytest")
    request.session.stash[_SOURCES].trees.append(tree)
    with tree.track():
        yield tree.root


@pytest.fixture
def tmp_path(request, stock_run) -> Path:
    owned = request.session.stash[_OWNED]
    owned.require_directory(stock_run)
    path = Path(tempfile.mkdtemp(dir=stock_run))
    owned.require_directory(path)
    return path


@pytest.fixture
def synthetic_cache_repo(tmp_path, request) -> Path:
    tree = request.session.stash[_OWNED]
    for name, data in _CACHE_SOURCES.items():
        tree.require_directory(tmp_path)
        path = tmp_path / name
        with path.open("xb") as stream:
            stream.write(data)
            created = os.fstat(stream.fileno())
        info = path.lstat()
        if not os.path.samestat(created, info):
            pytest.fail("Synthetic cache input was replaced during creation")
        tree.inputs[path] = (info.st_mtime_ns, getattr(info, "st_file_attributes", 0), data)
    return tmp_path


def pytest_sessionstart(session):
    stack = ExitStack()
    session.config.add_cleanup(stack.close)
    watch_file_inputs(stack)
    scope = session.stash[_SOURCES] = SyntheticInputs()
    scope.references.add(Path(__file__).resolve().parents[3] / "05_Principles" / "Portfolio_Return_Principal_Rules.md")


@pytest.hookimpl(wrapper=True, trylast=True)
def pytest_runtest_protocol(item):
    with input_scope(item.session.stash[_SOURCES]):
        return (yield)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    if not report.passed or hasattr(report, "wasxfail"):
        item.session.stash[_INCOMPLETE] = True
    return report


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_sessionfinish(session, exitstatus):
    success = False
    try:
        yield
        reporter = session.config.pluginmanager.getplugin("terminalreporter")
        complete = (exitstatus == session.exitstatus == pytest.ExitCode.OK
                    and not session.stash.get(_INCOMPLETE, False)
                    and reporter is not None and not reporter.stats.get("skipped"))
        if complete:
            print(PYTEST_COMPLETE)
        success = complete and not session.config.getoption("--keep-stock-temp")
    finally:
        for key in (_NATIVE, _OWNED):
            if key in session.stash:
                session.stash[key].finish("pytest", success)
