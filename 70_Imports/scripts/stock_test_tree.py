"""Ownership of synthetic pytest and quality-gate trees, never existing vaults."""

import builtins
from contextlib import contextmanager, ExitStack
import io
import json
import os
from pathlib import Path
import shutil
import sqlite3
import stat
import sys
import tempfile
from unittest.mock import patch
import uuid


WINDOWS_TEMP = Path(r"D:\Codex\_tmp")
RECORD_PREFIX = "Stock synthetic creations: "
PYTEST_COMPLETE = "Stock pytest complete"
_active = []
_readers = []


def identity(info):
    if (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or not info.st_ino
            or not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode) and info.st_nlink == 1)):
        raise OSError("unverified file, directory or link")
    return info.st_dev, info.st_ino, getattr(info, "st_birthtime_ns", None), stat.S_IFMT(info.st_mode)


def directory(path):
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode):
        raise OSError("not a plain directory")
    return identity(info)


def check_path(path):
    if not path.is_absolute() or ".." in path.parts:
        raise OSError("requires an absolute local temp path")
    if os.name == "nt" and (
        not path.is_relative_to(WINDOWS_TEMP)
        or any(part.endswith((" ", ".")) or ":" in part for part in path.parts[1:])
    ):
        raise OSError(f"requires a path under {WINDOWS_TEMP}")
    for parent in reversed(path.parents):
        directory(parent)


def temp_parent():
    default = WINDOWS_TEMP if os.name == "nt" else Path(tempfile.gettempdir())
    parent = Path(os.environ.get("STOCK_PYTEST_TMPDIR") or default).expanduser()
    check_path(parent)
    directory(parent)
    return parent


def _owners(path):
    return [tree for tree in reversed(_active) if path.is_relative_to(tree.root)]


def _require(path, info):
    for tree in _owners(path):
        if identity(info) != tree.entries.get(path, tree.scratch.get(path)):
            tree.unsafe = path
            raise OSError(f"unverified mutation target: {path}")


def _input(path, stream=None):
    if not _readers or _readers[-1] is None:
        return
    scope = _readers[-1]
    if path in scope.references:
        return
    try:
        record = identity(os.fstat(stream.fileno()) if stream is not None else path.lstat())
        for tree in scope.trees:
            if tree.entries.get(path) == record or record in tree.scratch.values():
                return
    except OSError:
        pass
    scope.external = True


class SyntheticInputs:
    def __init__(self):
        self.trees = []
        self.references = set()
        self.external = False


@contextmanager
def input_scope(scope):
    _readers.append(scope)
    try:
        yield
    finally:
        _readers.pop()
        if scope is not None and scope.external:
            for tree in scope.trees:
                tree.unsafe = tree.root


def watch_file_inputs(stack):
    stack.enter_context(patch.object(builtins, "open", _open))
    stack.enter_context(patch.object(io, "open", _open))
    stack.enter_context(patch.object(sqlite3, "connect", _connect))


def _mkstemp(*args, **kwargs):
    fd, name = _original_mkstemp(*args, **kwargs)
    path = Path(os.fsdecode(name))
    # Workbook writers reopen their own temporary XML. Never claim it for removal.
    for tree in _owners(path):
        tree.scratch[path] = identity(os.fstat(fd))
    return fd, name


def _created(path, info):
    for tree in _owners(path):
        record = identity(info)
        if tree.entries.setdefault(path, record) != record:
            tree.unsafe = path


def _create_directory(path, mode):
    check_path(path)
    if os.name == "nt":
        info = _windows_mkdir(path, mode)
    else:
        _original_mkdir(path, mode)
        info = path.lstat()
    _created(path, info)
    return info


def _windows_mkdir(path, mode):
    import _winapi
    import ctypes as c
    import msvcrt
    from ctypes import wintypes as w

    # CreateDirectory closes its handle, leaving a replacement window before lstat.
    class UnicodeString(c.Structure):
        _fields_ = [("length", w.USHORT), ("capacity", w.USHORT), ("buffer", w.LPWSTR)]

    class ObjectAttributes(c.Structure):
        _fields_ = [("size", w.ULONG), ("root", w.HANDLE), ("name", c.POINTER(UnicodeString)),
                    ("flags", w.ULONG), ("security", w.LPVOID), ("qos", w.LPVOID)]

    name = UnicodeString()
    native_path = c.create_unicode_buffer("\\??\\" + str(path))
    nt = c.windll.ntdll
    nt.RtlInitUnicodeString(c.byref(name), native_path)
    descriptor = w.LPVOID()
    if mode == 0o700:
        # Match the owner/admin restriction of Python's private temporary directories.
        convert = c.windll.advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW
        if not convert("D:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;FA;;;OW)", 1, c.byref(descriptor), None):
            raise c.WinError()
    handle = w.HANDLE()
    try:
        attributes = ObjectAttributes(c.sizeof(ObjectAttributes), None, c.pointer(name), 0x40, descriptor, None)
        status_block = (w.LPVOID * 2)()
        # FILE_CREATE + FILE_DIRECTORY_FILE, without sharing delete access.
        sys.audit("os.mkdir", str(path), mode, -1)
        status = nt.NtCreateFile(c.byref(handle), 0x80, c.byref(attributes), status_block,
                                 None, 0, 3, 2, 1, None, 0)
        if status != 0:
            raise c.WinError(nt.RtlNtStatusToDosError(status))
    finally:
        if descriptor:
            c.windll.kernel32.LocalFree(descriptor)
    try:
        fd = msvcrt.open_osfhandle(handle.value, os.O_RDONLY | os.O_BINARY)
    except BaseException:
        _winapi.CloseHandle(handle.value)
        raise
    try:
        return os.fstat(fd)
    finally:
        os.close(fd)


def _mkdir(path, mode=0o777, *, dir_fd=None):
    if dir_fd is None and isinstance(path, (str, Path)):
        target = Path(os.path.abspath(path))
        if _owners(target):
            _create_directory(target, mode)
            return
    _original_mkdir(path, mode, dir_fd=dir_fd)


def _open(file, mode="r", *args, **kwargs):
    path = Path(os.path.abspath(file)) if isinstance(file, (str, Path)) else None
    if len(args) == 6 and args[-1] is None and "opener" not in kwargs:
        args = args[:-1]
    if (path and any(c in mode for c in "wax+")
            and _owners(path) and kwargs.get("opener") is None and len(args) < 6):
        def create(name, flags):
            check_path(path)
            if flags & os.O_CREAT:
                try:
                    fd = os.open(name, flags | os.O_EXCL)
                except FileExistsError:
                    if flags & os.O_EXCL:
                        raise
                else:
                    try:
                        _created(path, os.fstat(fd))
                    except BaseException:
                        os.close(fd)
                        raise
                    return fd
            _require(path, path.lstat())
            fd = os.open(name, flags & ~(os.O_CREAT | os.O_TRUNC))
            try:
                _require(path, os.fstat(fd))
                if flags & os.O_TRUNC:
                    os.ftruncate(fd, 0)
            except BaseException:
                os.close(fd)
                raise
            return fd

        kwargs["opener"] = create
    stream = _original_open(file, mode, *args, **kwargs)
    if path and ("r" in mode or "+" in mode):
        _input(path, stream)
    return stream


def _connect(database, *args, **kwargs):
    name = str(database).removeprefix("file:").split("?")[0] if kwargs.get("uri") else database
    path = Path(os.path.abspath(name))
    if _owners(path) and not kwargs.get("uri"):
        # SQLite's native file creation bypasses Python open.
        try:
            with open(database, "xb"):
                pass
        except FileExistsError:
            _require(path, path.lstat())
    if database != ":memory:":
        _input(path)
    return _original_connect(database, *args, **kwargs)


def _copy2(src, dst, *, follow_symlinks=True):
    if not _owners(Path(os.path.abspath(dst))):
        return _original_copy2(src, dst, follow_symlinks=follow_symlinks)
    if os.path.isdir(dst):
        dst = os.path.join(dst, os.path.basename(src))
    # Native CopyFile2 does not expose the creation handle.
    shutil.copyfile(src, dst, follow_symlinks=follow_symlinks)
    _require(Path(os.path.abspath(dst)), Path(dst).lstat())
    shutil.copystat(src, dst, follow_symlinks=follow_symlinks)
    return dst


def _copyfileobj(fsrc, fdst, *args, **kwargs):
    target = getattr(fdst, "name", None)
    source = getattr(fsrc, "name", None)
    if isinstance(target, (str, Path)):
        for tree in _owners(Path(os.path.abspath(target))):
            if not isinstance(source, (str, Path)) or Path(os.path.abspath(source)) not in tree.entries:
                tree.unsafe = Path(target)
    return _original_copyfileobj(fsrc, fdst, *args, **kwargs)


_original_mkdir = os.mkdir
_original_mkstemp = tempfile._mkstemp_inner
_original_open = builtins.open
_original_connect = sqlite3.connect
_original_copy2 = shutil.copy2
_original_copyfileobj = shutil.copyfileobj


@contextmanager
def _pin(path, expected, data):
    import _winapi
    import msvcrt

    # Keep all verified handles open through preflight, denying writers and renames.
    access = 0x10000 | (0x80 if data is None else _winapi.GENERIC_READ)
    handle = _winapi.CreateFile(str(path), access, 1, 0, _winapi.OPEN_EXISTING, 0x02200000, 0)
    try:
        process = _winapi.GetCurrentProcess()
        duplicate = _winapi.DuplicateHandle(process, handle, process, 0, False, _winapi.DUPLICATE_SAME_ACCESS)
        try:
            fd = msvcrt.open_osfhandle(duplicate, os.O_RDONLY | os.O_BINARY)
        except BaseException:
            _winapi.CloseHandle(duplicate)
            raise
        try:
            current = os.fstat(fd)
            if identity(current) != expected or (data is not None and os.read(fd, len(data) + 1) != data):
                raise OSError("changed synthetic item")
        finally:
            os.close(fd)
        yield handle
    finally:
        _winapi.CloseHandle(handle)


def _remove_owned(handle):
    import ctypes

    disposition = ctypes.c_int(1)
    set_info = ctypes.WinDLL("kernel32", use_last_error=True).SetFileInformationByHandle
    if not set_info(ctypes.c_void_p(handle), 4, ctypes.byref(disposition), ctypes.sizeof(disposition)):
        raise ctypes.WinError(ctypes.get_last_error())


class SyntheticTree:
    @classmethod
    def create(cls, root, label):
        try:
            info = _create_directory(root, 0o700)
            tree = cls(root, identity(info))
            tree.require_directory(root)
            return tree
        except FileExistsError:
            raise
        except BaseException:
            print(f"Stock {label} retained: {root}", flush=True)
            raise

    @classmethod
    def fresh(cls, parent, prefix, label):
        return cls.create(parent / f"{prefix}{uuid.uuid4().hex}", label)

    def __init__(self, root, root_id):
        check_path(root)
        self.root = root
        self.entries = {root: root_id}
        self.scratch = {}
        self.unsafe = None
        self.inputs = {}

    @contextmanager
    def track(self):
        with ExitStack() as stack:
            stack.enter_context(patch.object(tempfile, "tempdir", str(self.root)))
            if not _active:
                watch_file_inputs(stack)
                for module, name, wrapper in (
                    (tempfile, "_mkstemp_inner", _mkstemp),
                    (os, "mkdir", _mkdir), (shutil, "copyfileobj", _copyfileobj),
                    (shutil, "copy2", _copy2),
                ):
                    stack.enter_context(patch.object(module, name, wrapper))
            _active.append(self)
            try:
                yield
            finally:
                _active.remove(self)

    def require_directory(self, path):
        check_path(path)
        if self.entries.get(path) != directory(path):
            raise OSError("synthetic directory was replaced")

    def records(self):
        return json.dumps({str(p.relative_to(self.root)): v for p, v in self.entries.items()})

    def verify(self, locks=None):
        if self.unsafe:
            raise OSError(f"unverified creation: {self.unsafe}")
        for path, record in self.entries.items():
            check_path(path)
            if identity(path.lstat()) != record:
                raise OSError(f"unregistered or replaced: {path}")
            if locks is not None and os.name == "nt" and stat.S_ISDIR(record[-1]):
                locks.enter_context(_pin(path, record, None))

    def receive(self, output):
        lines = output.splitlines()
        if not lines or not lines[-1].startswith(RECORD_PREFIX):
            self.unsafe = self.root
            return output
        records = json.loads(lines.pop()[len(RECORD_PREFIX):])
        for relative, record in records.items():
            path = self.root / relative
            if not path.is_relative_to(self.root) or ".." in path.parts:
                self.unsafe = self.root
                break
            for tree in _owners(path):
                if tree.entries.setdefault(path, tuple(record)) != tuple(record):
                    tree.unsafe = path
        return "\n".join(lines)

    def _release(self):
        check_path(self.root)
        if self.unsafe:
            raise OSError(f"unverified creation: {self.unsafe}")
        pending = [self.root]
        pinned = []
        with ExitStack() as stack:
            while pending:
                path = pending.pop()
                info = path.lstat()
                expected = self.entries.get(path)
                if expected is None or identity(info) != expected:
                    raise OSError(f"unregistered or replaced: {path}")
                if os.name == "nt":
                    lock = ExitStack()
                    stack.callback(lock.close)
                    source = self.inputs.get(path)
                    if source and (info.st_mtime_ns, info.st_file_attributes) != source[:2]:
                        raise OSError(f"changed input: {path}")
                    handle = lock.enter_context(_pin(path, expected, source[2] if source else None))
                    pinned.append((path, handle, lock))
                elif not stat.S_ISDIR(info.st_mode):
                    raise OSError("file disposition by handle unavailable")
                else:
                    pinned.append((path, None, None))
                if stat.S_ISDIR(info.st_mode):
                    pending.extend(path.iterdir())

            for path, handle, lock in reversed(pinned):
                if handle is not None:
                    if identity(path.lstat()) != self.entries[path]:
                        raise OSError(f"changed before release: {path}")
                    _remove_owned(handle)
                    lock.close()
                else:
                    self.require_directory(path)
                    path.rmdir()
                try:
                    path.lstat()
                except FileNotFoundError:
                    continue
                raise OSError(f"path still present: {path}")

    def finish(self, label, success):
        if success:
            try:
                self._release()
                print(f"Stock {label} released: {self.root}", flush=True)
                return
            except OSError as exc:
                print(f"Stock {label} cleanup stopped: {exc}")
        print(f"Stock {label} retained: {self.root}", flush=True)


if __name__ == "__main__":
    import main

    sys.argv.pop(0)
    records = sys.argv.pop(0)
    tree = SyntheticTree(Path(sys.argv[sys.argv.index("--vault-root") + 1]), tuple(json.loads(records)["."]))
    inputs = SyntheticInputs()
    inputs.trees.append(tree)
    with tree.track(), input_scope(inputs), ExitStack() as locks:
        tree.receive(RECORD_PREFIX + records)
        tree.verify(locks)
        result = main.main()
    if result == 0 and not tree.unsafe:
        print(RECORD_PREFIX + tree.records())
    raise SystemExit(result)
