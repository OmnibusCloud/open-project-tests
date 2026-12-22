# One pytest test as one program: the files it needs are in the text below, served from memory by the functions a program asks files with.
# Built by tools/python_pack.py, which fills in PLAN. The arguments are the test's id. It prints "passed" and nothing else when the test passes.
import builtins
import errno
import importlib
import importlib.machinery
import io
import json
import os
import posixpath
import stat as modes
import sys
import types

PLAN = "@PLAN@"  # asked (the test as pytest is given it), argv, cwd, path, environ, folders, size, empty, stand-ins, and files: name -> [offset, length]
WORDS = "@WORDS@"  # frequent words, each of which is one character of DATA from FIRST on: the sandbox's Python has no zlib, and a task is counted in characters
DATA = "@DATA@"  # all files one after another, a character a byte
FIRST = 0x4E00

plan = json.loads(PLAN)
blob = DATA.translate({FIRST + i: word for i, word in enumerate(WORDS.split("\0"))}).encode("latin-1")
if len(blob) != plan["size"]:
    sys.exit("the files did not arrive whole")
files = {name: blob[at:at + size] for name, (at, size) in plan["files"].items()}
files["/dev/null"] = b""
folders = {"/"}
here = plan["cwd"]
REAL = {name: getattr(os, name) for name in ("stat", "lstat", "listdir", "scandir", "open", "access") if hasattr(os, name)}
real_open, real_get_data = io.open, importlib.machinery.SourceFileLoader.get_data


def add_folder(path):
    while path not in folders:
        folders.add(path)
        path = posixpath.dirname(path)


for known in files:
    add_folder(posixpath.dirname(known))
for known in plan["folders"]:
    add_folder(known)


def full(path):
    path = os.fsdecode(os.fspath(path))
    return posixpath.normpath(path if path.startswith("/") else posixpath.join(here, path))


def fail(code, path):
    raise OSError(code, os.strerror(code), path)


def stat(path, *, dir_fd=None, follow_symlinks=True):
    if path in handles:
        path = handles[path].full
    if isinstance(path, int):
        return REAL["stat"](path)
    name = full(path)
    if name in files:
        mode, size = modes.S_IFREG | 0o644, len(files[name])
    elif name in folders:
        mode, size = modes.S_IFDIR | 0o755, 0
    else:
        fail(errno.ENOENT, path)
    return os.stat_result((mode, hash(name) & 0xFFFFFFFF, 1, 1, 0, 0, size, 0, 0, 0))


def listdir(path="."):
    name = full(path)
    if name not in folders:
        fail(errno.ENOTDIR if name in files else errno.ENOENT, path)
    start = name.rstrip("/") + "/"
    return sorted({x[len(start):].split("/")[0] for x in list(files) + list(folders) if x.startswith(start) and x != start})


class Entry:
    def __init__(self, parent, name):
        self.name, self.path = name, posixpath.join(parent, name)

    def __fspath__(self):
        return self.path

    def is_dir(self, *, follow_symlinks=True):
        return full(self.path) in folders

    def is_file(self, *, follow_symlinks=True):
        return full(self.path) in files

    def is_symlink(self):
        return False

    def is_junction(self):
        return False

    def stat(self, *, follow_symlinks=True):
        return stat(self.path)

    def inode(self):
        return self.stat().st_ino


class Scan(list):
    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def __next__(self):
        if not self:
            raise StopIteration
        return self.pop(0)

    def close(self):
        pass


def scandir(path="."):
    path = os.fsdecode(os.fspath(path))
    return Scan(Entry(path, name) for name in listdir(path))


def access(path, mode, **_):
    name = full(path)
    return name in files or name in folders


class Written(io.BytesIO):
    """A file that is being written: its bytes are the file's from every flush on."""

    def __init__(self, name, start, at_end):
        super().__init__(start)
        self.at, self.name = name, name
        files[name] = start
        if at_end:
            self.seek(0, 2)

    def flush(self):
        files[self.at] = self.getvalue()

    def write(self, data):
        count = super().write(data)
        self.flush()
        return count

    def truncate(self, size=None):
        size = super().truncate(size)
        self.flush()
        return size


def open_(file, mode="r", buffering=-1, encoding=None, errors=None, newline=None, closefd=True, opener=None):
    if file in handles:
        held = handles[file]
        file, mode = held.full, mode.replace("w", "r+")
    if isinstance(file, int):
        return real_open(file, mode, buffering, encoding, errors, newline, closefd, opener)
    name = full(file)
    if name in folders:
        fail(errno.EISDIR, file)
    kind = mode.replace("b", "").replace("t", "").replace("U", "") or "r"
    if kind[0] == "x" and name in files:
        fail(errno.EEXIST, file)
    if kind[0] == "r" and name not in files:
        fail(errno.ENOENT, file)
    if posixpath.dirname(name) not in folders:
        fail(errno.ENOENT, file)
    if kind == "r" or name == "/dev/null":
        raw = io.BytesIO(files[name])
        raw.name = file
    else:
        raw = Written(name, files.get(name, b"") if kind[0] in "ra" else b"", kind[0] == "a")
    if "b" in mode:
        raw.mode = mode
        return raw
    text = io.TextIOWrapper(raw, encoding or "utf-8", errors, newline, write_through=True)
    text.mode = mode
    return text


handles = {}   # number -> file, for what asks the system for files by number


def os_open(path, flags, mode=0o777, *, dir_fd=None):
    name = full(path)
    if name in folders:
        fail(errno.EISDIR, path)
    if flags & os.O_EXCL and name in files:
        fail(errno.EEXIST, path)
    writes = flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT)
    number = 1000 + len(handles)
    handles[number] = open_(path, "rb" if not writes else "wb" if flags & os.O_TRUNC or name not in files else "r+b")
    handles[number].full = name
    return number


def of_handle(name, does):
    real = getattr(os, name)
    return lambda number, *a, **k: does(handles[number], *a) if number in handles else real(number, *a, **k)


def mkdir(path, mode=0o777, *, dir_fd=None):
    name = full(path)
    if name in files or name in folders:
        fail(errno.EEXIST, path)
    if posixpath.dirname(name) not in folders:
        fail(errno.ENOENT, path)
    folders.add(name)


def unlink(path, *, dir_fd=None):
    if files.pop(full(path), None) is None:
        fail(errno.ENOENT, path)


def rmdir(path, *, dir_fd=None):
    if listdir(path):
        fail(errno.ENOTEMPTY, path)
    folders.discard(full(path))


def rename(old, new, **_):
    a, b = full(old), full(new)
    if a in files:
        files[b] = files.pop(a)
    elif a in folders:
        for x in [x for x in files if x.startswith(a + "/")]:
            files[b + x[len(a):]] = files.pop(x)
        for x in [x for x in folders if x == a or x.startswith(a + "/")]:
            folders.discard(x)
            folders.add(b + x[len(a):])
    else:
        fail(errno.ENOENT, old)


def chdir(path):
    global here
    if full(path) not in folders:
        fail(errno.ENOENT, path)
    here = full(path)


def readlink(path, **_):
    stat(path)
    fail(errno.EINVAL, path)


def get_data(self, path):
    if full(path) in files:
        return files[full(path)]
    return real_get_data(self, path)


def path_stats(self, path):
    return {"mtime": 0, "size": stat(path).st_size}


class Finder:
    @staticmethod
    def find_spec(name, path=None, target=None):
        last, spaces = name.rpartition(".")[2], []
        for folder in sys.path if path is None else path:
            base = posixpath.join(full(folder or "."), last)
            for file, inside in ((base + "/__init__.py", [base]), (base + ".py", None)):
                if file in files:
                    return importlib.util.spec_from_file_location(name, file, submodule_search_locations=inside)
            if base in folders:
                spaces.append(base)
        if spaces:
            spec = importlib.machinery.ModuleSpec(name, None, is_package=True)
            spec.submodule_search_locations = spaces
            return spec
        return None

    @staticmethod
    def invalidate_caches():
        pass

    @staticmethod
    def find_distributions(context=None):
        import importlib.metadata
        return importlib.metadata.MetadataPathFinder.find_distributions(context) if context else importlib.metadata.MetadataPathFinder.find_distributions()


def put_in():
    import importlib.util
    for name, function in dict(stat=stat, lstat=stat, listdir=listdir, scandir=scandir, access=access, mkdir=mkdir, unlink=unlink, remove=unlink, rmdir=rmdir, rename=rename,
                               replace=rename, chdir=chdir, readlink=readlink, getcwd=lambda: here, getcwdb=lambda: here.encode(), chmod=lambda *a, **k: None,
                               utime=lambda *a, **k: None, getpid=lambda: 42).items():
        setattr(os, name, function)
    for name, does in dict(read=lambda f, n: f.read(n), write=lambda f, data: f.write(data), close=lambda f: f.flush(), lseek=lambda f, at, how: f.seek(at, how), fsync=lambda f: None).items():
        if hasattr(os, name):
            setattr(os, name, of_handle(name, does))
    os.open, os.fstat = os_open, stat
    for name, value in dict(getuid=lambda: 0, geteuid=lambda: 0, umask=lambda mask: 0o22).items():
        if not hasattr(os, name):
            setattr(os, name, value)
    for loader in (importlib.machinery.SourceFileLoader, importlib.machinery.SourcelessFileLoader):
        loader.get_data = get_data
    importlib.machinery.SourceFileLoader.path_stats = path_stats
    importlib.machinery.SourceFileLoader.set_data = lambda *a, **k: None
    builtins.open = io.open = open_
    io.open_code = lambda path: open_(path, "rb")
    sys.path[:] = [p for p in sys.path if p] + plan["path"]
    sys.meta_path.append(Finder)
    for name, (text, given) in plan["stand-ins"].items():   # what answers in the place of a compiled module that the sandbox's Python lacks (carrier/python)
        module = importlib.import_module(name) if name == "_socket" else types.ModuleType(name)
        if name != "_socket":
            module.__spec__ = importlib.machinery.ModuleSpec(name, None)
            sys.modules[name] = module
        module.__dict__.update(given)
        exec(compile(text, name + ".py", "exec"), module.__dict__)
    for name in plan["empty"]:   # modules of Python's own library that the sandbox's Python lacks
        sys.modules[name] = Empty(name)
    os.environ.clear()
    os.environ.update(plan["environ"])


class Empty(types.ModuleType):
    """Importing it succeeds, asking it for anything fails as the import would have: code that expects a missing module goes its own other way.
    It has the one thing that code names while it is only being loaded: the class of its errors."""

    def __init__(self, name):
        super().__init__(name)
        self.error = type("error", (Exception,), {"__module__": name})

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        raise ImportError(f"cannot import name {name!r} from {self.__name__!r}, which is empty here")


class Told:
    ends = {}

    def pytest_runtest_logreport(self, report):
        self.ends.setdefault(report.nodeid, []).append("xfail" if hasattr(report, "wasxfail") else report.outcome)


def main():
    asked, out = sys.argv[1], sys.stdout
    put_in()
    import pytest
    told = Told()
    sys.stdout = sys.stderr
    code = pytest.main([*plan["argv"], plan["asked"]], plugins=[told])
    sys.stdout = out
    ends = told.ends.get(asked, [])   # set up, called, torn down, and one more for each subtest
    good = int(code) == 0 and len(ends) >= 3 and set(ends) == {"passed"}
    print("passed" if good else f"not passed: exit {int(code)}, {told.ends}"[:2000])
    sys.stdout.flush()


main()
