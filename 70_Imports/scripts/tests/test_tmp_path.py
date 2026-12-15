import os
from pathlib import Path
import shutil
import sqlite3
import stat
import tempfile
from unittest.mock import Mock

import pytest
from stock_test_tree import input_scope


class Sample:
    def test_empty(self, tmp_path, observe):
        observe(tmp_path)

    def test_legacy(self, tmpdir_factory):
        assert tmpdir_factory.getbasetemp().isdir()

    def test_inputs(self, synthetic_cache_repo, tmp_path_factory, observe):
        observe(synthetic_cache_repo)
        assert (synthetic_cache_repo / "synthetic_cache_module.py").is_file()
        assert (synthetic_cache_repo / "test_synthetic_cache.py").is_file()
        observe(tmp_path_factory.getbasetemp())

    def test_data(self, tmp_path, tmp_path_factory, observe):
        observe(tmp_path)
        child = tmp_path / "nested"
        child.mkdir()
        (child / "result.csv").write_bytes(b"synthetic\n")
        connection = sqlite3.connect(child / "test.db")
        try:
            connection.execute("CREATE TABLE synthetic(value)")
        finally:
            connection.close()
        native = tmp_path_factory.getbasetemp() / "nested"
        native.mkdir()
        (native / "output.txt").write_text("native")

    def test_copy(self, tmp_path, observe, source, operation):
        observe(tmp_path)
        target = tmp_path / "copy"
        if operation == "file":
            shutil.copyfile(source, target)
        elif operation == "stream":
            with source.open("rb") as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst)
        elif operation == "bytes":
            target.write_bytes(source.read_bytes())
        else:
            src = sqlite3.connect(source)
            dst = sqlite3.connect(target)
            try:
                src.backup(dst)
            finally:
                src.close()
                dst.close()

    def test_setup_copy(self, setup_copy):
        assert setup_copy.read_bytes() == b"external fixture"

    def test_native_copy(self, tmp_path_factory, source):
        target = tmp_path_factory.getbasetemp() / "copy"
        target.write_bytes(source.read_bytes())

    def test_dynamic_copy(self, request, source, observe):
        tmp_path = request.getfixturevalue("tmp_path")
        observe(tmp_path)
        (tmp_path / "copy").write_bytes(source.read_bytes())

    def test_substituted_input(self, tmp_path, observe, source):
        observe(tmp_path)
        original = tmp_path / "original"
        parked = tmp_path / "parked"
        original.write_bytes(b"synthetic")
        original.rename(parked)
        source.rename(original)
        try:
            (tmp_path / "copy").write_bytes(original.read_bytes())
        finally:
            original.rename(source)
            parked.rename(original)

    def test_creation_swap(self, tmp_path, observe, source, monkeypatch):
        observe(tmp_path)
        child = tmp_path / "child"
        lstat = Path.lstat

        def swap(path):
            if path == child and child.exists() and source.exists():
                child.rename(source.with_name("parked"))
                source.rename(child)
            return lstat(path)

        monkeypatch.setattr(Path, "lstat", swap)
        child.mkdir()
        child.lstat()

    def test_mutation(self, tmp_path, observe, operation, monkeypatch):
        observe(tmp_path)
        target = tmp_path / "target"
        target.write_bytes(b"original")
        original = tmp_path / "original"
        target.rename(original)
        outside = tmp_path / "foreign"
        outside.write_bytes(b"preserve")
        outside.rename(target)
        if operation != "absolute":
            monkeypatch.chdir(tmp_path)
            target = Path("target")
        with pytest.raises(OSError):
            if operation == "explicit_default":
                with open(target, "wb", opener=None) as handle:
                    handle.write(b"changed")
            elif operation == "positional_default":
                with open(target, "wb", -1, None, None, None, True, None) as handle:
                    handle.write(b"changed")
            else:
                target.write_bytes(b"changed")
        assert target.read_bytes() == b"preserve"
        target.rename(outside)
        original.rename(target)

    def test_failure(self, tmp_path, tmp_path_factory, observe, request):
        observe(tmp_path)
        tmp_path_factory.getbasetemp()
        (tmp_path / "failure.txt").write_text("failure")

        def fail():
            raise RuntimeError("synthetic teardown failure")

        request.addfinalizer(fail)


class Probe:
    def __init__(self, root):
        self.root = root
        self.native = root / "native"
        self.before_cleanup = None
        self.action = None

    @pytest.fixture
    def operation(self):
        return self.action

    @pytest.fixture
    def observe(self):
        def record(path):
            assert path.is_relative_to(self.root)
            self.case = path
        return record

    @pytest.fixture
    def source(self):
        return self.root / "outside"

    @pytest.fixture
    def setup_copy(self, tmp_path, observe, source):
        observe(tmp_path)
        target = tmp_path / "copy"
        target.write_bytes(source.read_bytes())
        return target

    def pytest_sessionfinish(self):
        if self.before_cleanup:
            self.before_cleanup()

    def run(self, *cases, keep=False):
        # Nested pytest reads its own plugins and test source before its cases start.
        with input_scope(None):
            return pytest.main([
                "-p", "no:cacheprovider", "--basetemp", str(self.native),
                *(["--keep-stock-temp"] if keep else []),
                "-o", "python_classes=Sample",
                *(f"{__file__}::Sample::test_{case}" for case in cases),
            ], plugins=[self])


@pytest.fixture
def probe(tmp_path, monkeypatch):
    monkeypatch.setenv("STOCK_PYTEST_TMPDIR", str(tmp_path))
    return Probe(tmp_path)


@pytest.mark.skipif(os.name != "nt", reason="Requires Windows file disposition by handle")
def test_success_releases_verified_inputs_and_empty_native_root(tmp_path, probe):
    assert probe.run("inputs") == pytest.ExitCode.OK
    assert not list(tmp_path.iterdir())


def test_legacy_factory_releases_empty_native_root(tmp_path, probe):
    assert probe.run("legacy") == pytest.ExitCode.OK
    assert not list(tmp_path.iterdir())


@pytest.mark.skipif(os.name != "nt", reason="Requires Windows file disposition by handle")
def test_success_releases_synthetic_files_and_db_but_not_previous_run(tmp_path, probe):
    previous = tmp_path / "previous"
    previous.mkdir()
    assert probe.run("empty", "data") == pytest.ExitCode.OK
    assert list(tmp_path.iterdir()) == [previous]


@pytest.mark.parametrize("change", ["unregistered", "replace_file", "replace_dir", "reparse", "keep"])
def test_unsafe_or_requested_tree_is_retained_intact(tmp_path, probe, capsys, monkeypatch, change):
    other = tmp_path / "other"
    if change == "replace_file":
        other.write_bytes(b"replacement")
    if change == "replace_dir":
        other.mkdir()
    if change.startswith("replace"):
        replacement = other.lstat()
    parked = tmp_path / "parked"

    def intervene():
        nested = probe.case / "nested"
        if change == "unregistered":
            (nested / "unknown").write_bytes(b"unknown")
            (probe.native / "nested" / "unknown").mkdir()
        if change.startswith("replace"):
            target = nested if change == "replace_dir" else nested / "result.csv"
            target.rename(parked)
            other.rename(target)
        if change == "reparse":
            lstat = Path.lstat
            scan = os.scandir

            def linked(path):
                info = lstat(path)
                if path == nested:
                    return Mock(wraps=info, st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)
                return info

            def no_follow(path):
                assert Path(path) != nested
                return scan(path)

            monkeypatch.setattr(Path, "lstat", linked)
            monkeypatch.setattr(os, "scandir", no_follow)

    probe.before_cleanup = intervene
    assert probe.run("data", keep=change == "keep") == pytest.ExitCode.OK
    nested = probe.case / "nested"
    output = capsys.readouterr().out
    assert f"Stock pytest retained: {probe.case.parent}" in output
    if change in {"keep", "unregistered"}:
        assert f"Stock pytest retained: {probe.native}" in output
        assert (probe.native / "nested" / "output.txt").read_text() == "native"
    if change == "unregistered":
        assert (nested / "unknown").read_bytes() == b"unknown"
        assert (probe.native / "nested" / "unknown").is_dir()
    if change.startswith("replace"):
        target = nested if change == "replace_dir" else nested / "result.csv"
        assert os.path.samestat(target.lstat(), replacement)
        target.rename(other)
        parked.rename(target)
        if change == "replace_file":
            assert other.read_bytes() == b"replacement"
        else:
            assert other.is_dir()
    assert (nested / "test.db").stat().st_size > 0
    assert (nested / "result.csv").read_bytes() == b"synthetic\n"


@pytest.mark.parametrize("operation", ["file", "stream", "bytes", "database"])
def test_copy_from_outside_the_run_is_not_disposable(tmp_path, probe, capsys, operation):
    probe.action = operation
    if operation == "database":
        db = sqlite3.connect(tmp_path / "outside")
        try:
            db.execute("CREATE TABLE original(value)")
        finally:
            db.close()
    else:
        (tmp_path / "outside").write_bytes(b"external fixture")
    assert probe.run("copy") == pytest.ExitCode.OK
    assert f"Stock pytest retained: {probe.case.parent}" in capsys.readouterr().out
    if operation == "database":
        db = sqlite3.connect(probe.case / "copy")
        try:
            assert db.execute("SELECT count(*) FROM original").fetchone() == (0,)
        finally:
            db.close()
    else:
        assert (probe.case / "copy").read_bytes() == b"external fixture"


@pytest.mark.parametrize("operation", ["absolute", "relative", "explicit_default", "positional_default"])
def test_replaced_synthetic_target_cannot_be_overwritten(probe, capsys, operation):
    probe.action = operation
    assert probe.run("mutation") == pytest.ExitCode.OK
    assert f"Stock pytest retained: {probe.case.parent}" in capsys.readouterr().out
    assert (probe.case / "foreign").read_bytes() == b"preserve"


@pytest.mark.parametrize("case", ["setup_copy", "native_copy", "dynamic_copy", "substituted_input"])
def test_external_fixture_or_native_input_preserved(tmp_path, probe, case, capsys):
    (tmp_path / "outside").write_bytes(b"external fixture")
    assert probe.run(case) == pytest.ExitCode.OK
    if case == "native_copy":
        directory = root = probe.native
    else:
        directory = probe.case
        root = directory.parent
    assert f"Stock pytest retained: {root}" in capsys.readouterr().out
    assert (directory / "copy").read_bytes() == b"external fixture"


@pytest.mark.skipif(os.name != "nt", reason="Requires Windows directory creation handles")
def test_directory_swapped_before_first_lookup_is_not_adopted(tmp_path, probe, capsys):
    replacement = tmp_path / "outside"
    replacement.mkdir()
    created = replacement.lstat()
    assert probe.run("creation_swap") == pytest.ExitCode.OK
    child = probe.case / "child"
    assert child.is_dir() and os.path.samestat(child.lstat(), created)
    assert f"Stock pytest retained: {probe.case.parent}" in capsys.readouterr().out
    child.rename(replacement)
    (tmp_path / "parked").rename(child)


def test_collection_skip_retains_successful_cases(probe, capsys):
    def skipped(session):
        session.config.hook.pytest_collectreport(
            report=pytest.CollectReport("omitted", "skipped", ("omitted", 1, "skipped"), [])
        )

    probe.pytest_collection_finish = skipped
    assert probe.run("empty") == pytest.ExitCode.OK
    assert probe.case.is_dir()
    assert f"Stock pytest retained: {probe.case.parent}" in capsys.readouterr().out


def test_created_path_reported_if_ownership_capture_fails(tmp_path, monkeypatch, capsys):
    from stock_test_tree import SyntheticTree, directory as original

    root = tmp_path / "just-created"

    def inaccessible(path):
        if path != root:
            return original(path)
        raise OSError("cannot verify creation")

    monkeypatch.setattr("stock_test_tree.directory", inaccessible)
    with pytest.raises(OSError, match="cannot verify creation"):
        SyntheticTree.create(root, "pytest")
    assert root.is_dir()
    assert f"Stock pytest retained: {root}" in capsys.readouterr().out


def test_teardown_failure_keeps_the_run(probe, capsys):
    assert probe.run("failure") == pytest.ExitCode.TESTS_FAILED
    assert probe.case.is_dir() and probe.native.is_dir()
    assert (probe.case / "failure.txt").read_text() == "failure"
    output = capsys.readouterr().out
    assert f"Stock pytest retained: {probe.case.parent}" in output
    assert f"Stock pytest retained: {probe.native}" in output


def test_existing_native_basetemp_is_rejected_before_pytest_can_clear_it(probe):
    probe.native.mkdir()
    assert probe.run("empty") == pytest.ExitCode.USAGE_ERROR
    assert probe.native.is_dir()


def test_default_temporary_files_stay_in_the_run(tmp_path):
    with tempfile.NamedTemporaryFile() as stream:
        assert Path(stream.name).is_relative_to(tmp_path.parent)
