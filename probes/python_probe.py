"""A pytest plugin that writes down what every test touches and which functions of the project it enters (RULES.md, section 4 and its notes).

    PROBE_MODE=outcomes|touch  PROBE_ROOT=<the project's clone>  PROBE_OUT=<file>.jsonl.gz  python -m pytest -p python_probe ...

"outcomes" only writes how each test ended. "touch" also listens to the interpreter: its audit events (files, sockets, processes, threads) and
sys.monitoring (functions entered, calls of the clock, of chance and of compiled code), so it needs Python 3.12."""
import ast
import datetime
import gzip
import json
import os
import random
import sys
import sysconfig
import threading
import time
import types

import pytest

MODE, ROOT, OUT = os.environ["PROBE_MODE"], os.path.realpath(os.environ["PROBE_ROOT"]), os.path.abspath(os.environ["PROBE_OUT"])
SITE = tuple({os.path.realpath(sysconfig.get_path(x)) + os.sep for x in ("purelib", "platlib")})
STDLIB = tuple({os.path.realpath(sysconfig.get_path(x)) + os.sep for x in ("stdlib", "platstdlib")})
TOOLS = {"pytest", "_pytest", "pluggy", "iniconfig", "pygments", "coverage", "xdist", "execnet", "exceptiongroup", "tomli", "_distutils_hack", "setuptools", "pkg_resources", "pip"}
TOOL, STD, PROJECT, TEST, OTHER = "tool", "stdlib", "project", "test", "other"
WRITING_FIXTURES = {"tmp_path", "tmpdir", "tmp_path_factory", "tmpdir_factory", "testdir", "pytester"}
CLOCK = {"time", "time_ns", "monotonic", "monotonic_ns", "perf_counter", "perf_counter_ns", "process_time", "process_time_ns", "thread_time", "sleep", "clock_gettime"}
LOOKS = {"stat", "lstat", "access", "listdir", "scandir", "readlink", "statvfs"}
PROCESS_CALLS = {"fork", "forkpty", "posix_spawn", "posix_spawnp", "system", "kill", "waitpid", "wait"}
WRITE_EVENTS = ("os.mkdir", "os.remove", "os.rename", "os.rmdir", "os.link", "os.symlink", "os.truncate", "os.chmod", "os.chown", "os.utime", "shutil.", "tempfile.")
READ_EVENTS = ("os.listdir", "os.scandir", "glob.glob", "os.fwalk", "os.walk")
PROCESS_EVENTS = ("subprocess.Popen", "os.fork", "os.forkpty", "os.posix_spawn", "os.exec", "os.system", "os.spawn", "os.kill", "pty.spawn")
THREAD_EVENTS = ("_thread.start_new_thread", "_thread.start_joinable_thread")


class Seen:
    """What was touched in one stretch: kind -> up to five examples; functions entered; packages entered."""

    def __init__(self):
        self.touch, self.functions, self.outside = {}, set(), set()

    def note(self, kind, what):
        known = self.touch.setdefault(kind, [])
        if len(known) < 5 and what not in known:
            known.append(what)

    def take(self, other):
        for kind, whats in other.touch.items():
            for what in whats:
                self.note(kind, what)
        self.functions |= other.functions
        self.outside |= other.outside


now = None          # the stretch that is being watched, None between tests
shared = {}         # id(fixture) -> what setting it up touched
tests, results, items = [], {}, {}
busy = threading.local()
origins = {}


def is_test_file(relative):
    parts = relative.replace("\\", "/").split("/")
    name = parts[-1]
    return any(p in ("test", "tests", "testing", "spec", "specs") for p in parts[:-1]) or name.startswith("test_") or name.endswith("_test.py") or name in ("conftest.py", "tests.py", "test.py")


def origin(filename):
    """(kind, name) of the code in a file: the name is the package for code from outside and the path for the project's."""
    found = origins.get(filename)
    if found is None:
        origins[filename] = found = judge(filename)
    return found


def judge(filename):
    if filename.startswith("<doctest"):
        return TEST, filename
    if filename.startswith("<"):
        return STD, filename
    path = os.path.realpath(filename)
    if path == os.path.realpath(__file__):
        return TOOL, "probe"
    for site in SITE:
        if path.startswith(site):
            name = path[len(site):].split(os.sep)[0].split(".")[0]
            return (TOOL, name) if name in TOOLS or name.startswith(("pytest_", "__editable__")) else ("outside", name)
    if path.startswith(STDLIB):
        return STD, path
    if path.startswith(ROOT + os.sep):
        relative = path[len(ROOT) + 1:].replace(os.sep, "/")
        return (TEST if is_test_file(relative) else PROJECT), relative
    return OTHER, path


def asked_by(frame):
    """Whose doing it is: the nearest code that is not Python's own. None when it is only the loading of a module."""
    while frame is not None:
        name = frame.f_code.co_filename
        if name.startswith("<frozen importlib"):
            return None
        kind, _ = origin(name)
        if kind != STD:
            return kind
        frame = frame.f_back
    return OTHER  # a thread that runs Python's own code only


def on_audit(event, args):
    if now is None or getattr(busy, "yes", False):
        return
    if event == "open":
        path, mode, flags = args
        if isinstance(path, int):
            return
        writes = any(c in mode for c in "wax+") if isinstance(mode, str) else bool((flags or 0) & (os.O_WRONLY | os.O_RDWR | os.O_CREAT))
        kind = "written" if writes else "read"
        what = path
    elif event.startswith("socket."):
        kind, what = "network", event
    elif event in THREAD_EVENTS:
        kind, what = "threads", event
    elif event in PROCESS_EVENTS:
        kind, what = "processes", event
    elif event.startswith(WRITE_EVENTS):
        kind, what = "written", args[0] if args else event
    elif event in READ_EVENTS:
        kind, what = "read", args[0] if args else event
    elif event.startswith("ctypes.dlopen"):
        kind, what = "native", "ctypes"
    else:
        return
    busy.yes = True
    try:
        if asked_by(sys._getframe(1)) in (None, TOOL):
            return
        what = os.fsdecode(what) if isinstance(what, (str, bytes, os.PathLike)) else event
        if what in ("/dev/urandom", "/dev/random"):
            kind = "chance"
        elif what == os.devnull:
            return
        if now is not None:
            now.note(kind, tidy(what))
    finally:
        busy.yes = False


def tidy(path):
    path = path.replace(ROOT + os.sep, "")
    for site in SITE:
        path = path.replace(site, "site-packages/")
    return path[:200]


def on_start(code, _):
    if now is not None:
        kind, name = origin(code.co_filename)
        if kind == PROJECT:
            now.functions.add((name, code.co_firstlineno, code.co_name))
        elif kind == "outside":
            now.outside.add(name)
    return sys.monitoring.DISABLE


natives = {}


def native_of(module, is_compiled=False):
    """The module that holds this compiled code, or None when it is Python's own. A compiled module may name parts of itself that have no file, and
    a compiled function may name the package it is offered by (numpy.arange says "numpy"): then is_compiled says that it is one."""
    if not isinstance(module, str):
        return None
    if (module, is_compiled) not in natives:
        holder = module
        while holder and not getattr(sys.modules.get(holder), "__file__", None):
            holder = holder.rpartition(".")[0]
        file = getattr(sys.modules.get(holder), "__file__", None) or ""
        kind = origin(file)[0] if file and (is_compiled or file.endswith((".so", ".pyd"))) else STD
        natives[module, is_compiled] = holder if kind in ("outside", PROJECT, TEST) else None
    return natives[module, is_compiled]


COMPILED = {"builtin_function_or_method", "method_descriptor", "classmethod_descriptor", "cython_function_or_method", "fused_cython_function", "method-wrapper", "nb_func", "nb_method", "instancemethod"}


def kind_of_call(what):
    if isinstance(what, (types.FunctionType, types.MethodType)):
        return None
    if isinstance(what, type):
        package = native_of(what.__dict__.get("__module__"))
        return package and ("native", package)
    if type(what).__name__ not in COMPILED:
        return None
    module, name, holder = getattr(what, "__module__", None), getattr(what, "__name__", ""), getattr(what, "__self__", None)
    if module == "time" and name in CLOCK or isinstance(holder, type) and issubclass(holder, datetime.date) and name in ("now", "utcnow", "today"):
        return "clock", f"{module or holder.__name__}.{name}"
    if module == "posix":
        if name in LOOKS:
            return "looks", name
        if name in ("urandom", "getrandom"):
            return "chance", name
        if name in PROCESS_CALLS:
            return "processes", name
        return None
    if module == "_posixsubprocess":
        return "processes", name
    if holder is random._inst:
        return "chance", f"random.{name}"
    says_itself = module is not None
    if module is None and holder is not None and not isinstance(holder, types.ModuleType):
        # The holder may be an object of a class written in Python, whose built-in methods are Python's own.
        module = (holder if isinstance(holder, type) else type(holder)).__dict__.get("__module__")
    package = native_of(module, says_itself)
    return package and ("native", package)


def on_call(code, _offset, what, _first):
    if now is None or getattr(busy, "yes", False):
        return sys.monitoring.DISABLE
    busy.yes = True
    try:
        found = kind_of_call(what)
        if found:
            if asked_by(sys._getframe(1)) in (None, TOOL):
                return None  # the same place may be the test's own next time
            now.note(*found)
    finally:
        busy.yes = False
    return sys.monitoring.DISABLE


def watch(seen):
    global now
    now = seen
    if seen is not None:
        sys.monitoring.restart_events()


if MODE == "touch":
    @pytest.hookimpl(hookwrapper=True, tryfirst=True)
    def pytest_runtest_protocol(item, nextitem):
        seen, begun = Seen(), time.perf_counter()
        items[item.nodeid] = item
        watch(seen)
        yield
        watch(None)
        names = [n for n in getattr(item, "fixturenames", ())]
        for name in names:
            for fixture in getattr(item, "_fixtureinfo").name2fixturedefs.get(name, ()):
                if id(fixture) in shared:
                    seen.take(shared[id(fixture)])
            if name in WRITING_FIXTURES:
                seen.note("written", f"fixture {name}")
        path = os.path.realpath(str(getattr(item, "path", "") or getattr(item, "fspath", "")))
        tests.append({"id": item.nodeid, "file": path, "seconds": round(time.perf_counter() - begun, 4), "fixtures": names, "seen": seen})

    @pytest.hookimpl(hookwrapper=True, tryfirst=True)
    def pytest_fixture_setup(fixturedef, request):
        outer, seen = now, Seen()
        watch(seen)
        yield
        shared.setdefault(id(fixturedef), Seen()).take(seen)
        if outer is not None:
            outer.take(seen)
        watch(outer)


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_logreport(report):
    ended = results.setdefault(report.nodeid, [])
    ended.append("xfail" if hasattr(report, "wasxfail") else report.outcome)


def outcome(nodeid):
    ended = results.get(nodeid, [])
    return next((x for x in ("failed", "xfail", "skipped") if x in ended), "passed" if ended else "not run")


def pytest_configure(config):
    if MODE == "touch":
        monitoring, events = sys.monitoring, sys.monitoring.events
        monitoring.use_tool_id(4, "open-project-tests")
        monitoring.register_callback(4, events.PY_START, on_start)
        monitoring.register_callback(4, events.CALL, on_call)
        monitoring.set_events(4, events.PY_START | events.CALL)
        sys.addaudithook(on_audit)


@pytest.hookimpl(trylast=True)
def pytest_sessionfinish(session, exitstatus):
    watch(None)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with gzip.open(OUT, "wt", encoding="utf-8") as out:
        head = {"mode": MODE, "python": sys.version.split()[0], "pytest": pytest.__version__, "exit": int(exitstatus)}
        if MODE != "touch":
            print(json.dumps(head), file=out)
            for nodeid in results:
                print(json.dumps({"id": nodeid, "outcome": outcome(nodeid)}), file=out)
            return
        sys.monitoring.set_events(4, 0)
        keys = sorted(set().union(*(t["seen"].functions for t in tests))) if tests else []
        numbers, table = {}, []
        for file, line, name in keys:
            branch = functions_of(file).get(line)
            if branch is not None and branch[0] == name:
                numbers[file, line, name] = len(table)
                table.append([file, line, name, branch[1]])
        needs = Needs()
        rows = []
        for t in tests:
            (needed, compiled), (optional, may_compiled) = needs.of(t["file"])
            seen = t["seen"]
            rows.append({"id": t["id"], "outcome": outcome(t["id"]), "seconds": t["seconds"], "fixtures": t["fixtures"], "touch": seen.touch, "entered": sorted(seen.outside),
                         "needs": sorted(needed), "may need": sorted(optional - needed),
                         "needs compiled": sorted(compiled), "may need compiled": sorted(may_compiled - compiled), "functions": sorted(numbers[k] for k in seen.functions if k in numbers)})
        head.update(functions=table, packages=needs.packages())
        print(json.dumps(head), file=out)
        for row in rows:
            print(json.dumps(row), file=out)


trees = {}


def functions_of(relative):
    """first line -> (name, whether it has a branch of its own) for every function of a file of the project"""
    if relative not in trees:
        trees[relative] = found = {}
        try:
            with open(os.path.join(ROOT, relative), "rb") as f:
                tree = ast.parse(f.read())
        except (OSError, SyntaxError, ValueError):
            return found
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                line = min([node.lineno] + [d.lineno for d in node.decorator_list])
                found[line] = (node.name, any(map(branches, own(node))))
    return trees[relative]


def own(function):
    stack = list(function.body)
    while stack:
        node = stack.pop()
        yield node
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            stack.extend(ast.iter_child_nodes(node))


def branches(node):
    return isinstance(node, (ast.If, ast.IfExp, ast.For, ast.AsyncFor, ast.While, ast.BoolOp, ast.ExceptHandler, ast.Match)) or isinstance(node, ast.comprehension) and bool(node.ifs)


class Needs:
    """Which packages from outside a test's file needs to be loaded, by the imports at the top level of the modules that are loaded."""

    def __init__(self):
        self.edges, self.files, self.known = {}, {}, {}
        for name, module in list(sys.modules.items()):
            file = getattr(module, "__file__", None)
            if isinstance(file, str):
                self.files.setdefault(os.path.realpath(file), name)

    def of(self, file):
        """((packages, compiled modules) it needs, the same with what it can do without)"""
        if file not in self.known:
            names = [self.files[file]] if file in self.files else []
            self.known[file] = self.reach(names, False), self.reach(names, True)
        return self.known[file]

    def reach(self, names, with_optional):
        met, stack, packages, compiled = set(), list(names), set(), set()
        while stack:
            name = stack.pop()
            if name in met:
                continue
            met.add(name)
            file = getattr(sys.modules.get(name), "__file__", None)
            kind, package = origin(file) if isinstance(file, str) else (STD, "")
            if kind == "outside":
                packages.add(package)
            if kind in ("outside", PROJECT, TEST) and file.endswith((".so", ".pyd")):
                compiled.add(name)
            if kind in ("outside", PROJECT, TEST, OTHER):
                needed, optional = self.imports(name, file)
                stack.extend(needed | optional if with_optional else needed)
        return packages, compiled

    def imports(self, name, file):
        if name not in self.edges:
            needed, optional = set(), set()
            self.edges[name] = needed, optional
            if file.endswith(".py"):
                try:
                    with open(file, "rb") as f:
                        tree = ast.parse(f.read())
                except (OSError, SyntaxError, ValueError):
                    return self.edges[name]
                package = getattr(sys.modules[name], "__package__", None) or (name if file.endswith("__init__.py") else name.rpartition(".")[0])
                self.read(tree.body, package, needed, optional, False)
        return self.edges[name]

    def read(self, body, package, needed, optional, may_fail):
        for node in body:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                for name in self.names(node, package):
                    parts = name.split(".")
                    for i in range(1, len(parts) + 1):
                        if ".".join(parts[:i]) in sys.modules:
                            (optional if may_fail else needed).add(".".join(parts[:i]))
            elif isinstance(node, ast.If):
                if "TYPE_CHECKING" not in ast.unparse(node.test):
                    self.read(node.body, package, needed, optional, may_fail)
                self.read(node.orelse, package, needed, optional, may_fail)
            elif isinstance(node, ast.Try):
                # A handler that raises again does not forgive: numpy only words its own failure better.
                caught = " ".join(ast.unparse(h.type) if h.type else "ImportError" for h in node.handlers if not any(isinstance(x, ast.Raise) for x in h.body))
                forgiven = may_fail or any(w in caught for w in ("ImportError", "ModuleNotFoundError", "Exception"))
                self.read(node.body, package, needed, optional, forgiven)
                for part in [h.body for h in node.handlers] + [node.orelse, node.finalbody]:
                    self.read(part, package, needed, optional, forgiven)
            elif isinstance(node, (ast.With, ast.ClassDef, ast.For, ast.While)):
                self.read(node.body, package, needed, optional, may_fail)

    @staticmethod
    def names(node, package):
        if isinstance(node, ast.Import):
            return [a.name for a in node.names]
        base = node.module or ""
        if node.level:
            parts = package.split(".")
            parts = parts[:len(parts) - node.level + 1]
            base = ".".join(parts + ([node.module] if node.module else []))
        return [f"{base}.{a.name}" if f"{base}.{a.name}" in sys.modules else base for a in node.names]

    def packages(self):
        """name -> how many of its modules are loaded, and which of them are compiled"""
        found = {}
        for file, name in self.files.items():
            kind, package = origin(file)
            if kind == "outside":
                about = found.setdefault(package, {"modules": 0, "compiled": []})
                about["modules"] += 1
                if file.endswith((".so", ".pyd")) and len(about["compiled"]) < 5:
                    about["compiled"].append(name)
        return dict(sorted(found.items()))
