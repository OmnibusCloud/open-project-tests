"""Draws tests of a Python project that may fit, writes each as one program for the sandbox, and tries it with the sandbox's own Python.
For GitHub's runners only: it runs a stranger's code.

    python tools/python_pack.py <owner/name> <results of the runs> <runtime folder> <folder for the programs> [--draw 30] [--of fits|files] [--stand-ins]

--of fits draws among the tests that touch nothing the sandbox lacks; --of files among those whose only touch is files, read or written, which the
program carries along. --stand-ins tries what does not pass once more, with carrier/python in the place of what the sandbox's Python lacks; that is noted apart. Needs the package wasmtime. Leaves tasks.jsonl (a taskset of Verify) and tried.json."""
import argparse, collections, glob, json, os, random, re, shutil, subprocess, sys, tempfile
from look import read, why_not
import sandbox
from python_run import HERE, INSTALL_S, WORK, step
SEED, VERSION = 20261218, "3.14"
BROUGHT = {"numpy": "python-3.14.6-numpy-2.5.4", "sympy": "python-3.14.6-sympy-1.14.0"}   # what a runtime of the sandbox has inside: a task takes one of them
OPTIONS = ("-p", "no:cacheprovider", "-p", "no:faulthandler", "--capture=sys", "--assert=plain")
STAND_INS = ("zlib", "_ssl", "_socket")
NUMBERS = """import _socket, _ssl, json
plain = lambda module: {k: v for k, v in vars(module).items() if isinstance(v, (int, str, tuple)) and not k.startswith("__")}
made = _ssl._SSLContext(_ssl.PROTOCOL_TLS_CLIENT)
names = "options verify_flags minimum_version maximum_version post_handshake_auth num_tickets keylog_filename sni_callback _host_flags _msg_callback security_level".split()
print(json.dumps({"zlib": {}, "_ssl": {"NUMBERS": plain(_ssl), "DEFAULTS": {n: getattr(made, n, None) for n in names}}, "_socket": {"NUMBERS": plain(_socket)}}))"""
PLUGINS = "import importlib.metadata as m; print(*(e.name + '\\t' + e.module.split('.')[0] for e in m.entry_points(group='pytest11')), sep='\\n')"


def candidates(folder, suite, which):
    _, plain = read(os.path.join(folder, suite + ".outcomes.jsonl.gz"))
    _, watched = read(os.path.join(folder, suite + ".touch.jsonl.gz"))
    ends = {t["id"]: t["outcome"] for t in plain}
    for t in watched:
        if t["outcome"] == "passed" == ends.get(t["id"]):
            reasons = why_not(t)
            if not reasons if which == "fits" else reasons and set(reasons) <= {"read", "written"}:
                yield t["id"], tuple(t["needs"] + t["may need"])


def literal(text):
    """A string literal of the text that is as long as the text, all but for what must be escaped."""
    text = text.replace("\\", "\\\\").replace("\r", "\\r").replace("\0", "\\x00").replace("'", "\\'")
    return "'''" + text + "'''"


def shorter(blob):
    """(words, text): the bytes as characters, each frequent word as one character."""
    text, first, most = blob.decode("latin-1"), 0x4E00, 20_000
    word = re.compile(r"[ \n]*[A-Za-z_][A-Za-z_0-9]*|[ \n]+|[-=#.\"]{4,}")
    counts = collections.Counter(word.findall(text))
    best = sorted(counts, key=lambda w: (len(w) + 1 - (len(w) - 1) * counts[w], w))[:most]
    codes = {w: chr(first + i) for i, w in enumerate(w for w in best if (len(w) - 1) * counts[w] > len(w) + 1)}
    return "\0".join(codes), word.sub(lambda m: codes.get(m[0], m[0]), text)


def given(asked, cwd, root):
    """The test as pytest is given it: its name counts from pytest's own root, which may be another folder than the one the tests start in."""
    file = asked.split("::")[0]
    return asked if os.path.exists(os.path.join(cwd, file)) or not os.path.exists(os.path.join(root, file)) else os.path.join(root, asked)


def files_of(asked, options, env, python, cwd, args, log):
    """The files the test opens, the folders it lists and its path, a line each; nothing when it does not pass alone."""
    names = os.path.join(tempfile.mkdtemp(), "files")
    env = dict(env, FILES_OF_OUT=names, PYTHONPYCACHEPREFIX=os.path.join(tempfile.mkdtemp(), "none"), PYTHONDONTWRITEBYTECODE="1")
    return names if step([], "files of", [python, os.path.join(HERE, "carrier", "files_of.py"), *options, *args, asked], 600, log, cwd=cwd, env=env) else None


def stand_ins(python):
    """name -> (the module that answers in its place, what is put into it first): the numbers are those of the Python the test was tried with."""
    given = json.loads(subprocess.run([python, "-c", NUMBERS], capture_output=True, text=True, check=True).stdout)
    return {name: (open(os.path.join(HERE, "carrier", "python", name + ".py"), encoding="utf-8").read(), given[name]) for name in STAND_INS}


def unneeded(asked, env, python, cwd, args, log):
    """The plugins from outside that pytest loads by itself and that this suite runs without: (name, package) each."""
    said = subprocess.run([python, "-c", PLUGINS], env=env, cwd=cwd, capture_output=True, text=True).stdout
    left_out = []
    for name, package in (x.split("\t") for x in said.split("\n") if x):
        if files_of(asked, [*OPTIONS, *(x for n, _ in [*left_out, (name, package)] for x in ("-p", "no:" + n))], env, python, cwd, args, log):
            left_out.append((name, package))
    return left_out


def program(asked, needs, plugins, env, python, cwd, root, args, log):
    """(what makes the program for a list of modules to leave empty and for the stand-ins, why there is none)"""
    without = [x for name, package in plugins if package not in needs for x in ("-p", "no:" + name)]
    options = [*OPTIONS, *without]
    names = files_of(asked, options, env, python, cwd, args, log)
    if not names and without:
        options = [*OPTIONS]
        names = files_of(asked, options, env, python, cwd, args, log)
    if not names:
        return None, "does not pass alone on " + VERSION
    lines = [x.rstrip("\n").split("\t") for x in open(names, encoding="utf-8")]
    ours = (root + os.sep, env["VIRTUAL_ENV"] + os.sep)
    inside = lambda path: path == root or path.startswith(ours)
    index, blob = {}, bytearray()
    wanted = {n for k, n in lines if k == "file" and inside(n)}
    for name in [n for n in wanted if n.endswith(".so") and os.sep + "site-packages" + os.sep in n]:
        home, _, rest = name.partition(os.sep + "site-packages" + os.sep)   # what a package uses where its compiled part is missing was not opened here: all of its source goes along
        if os.sep in rest:
            wanted.update(glob.glob(os.path.join(home, "site-packages", rest.split(os.sep)[0], "**", "*.py"), recursive=True))
    runtime = next((r for package, r in BROUGHT.items() if package in needs), "python-3.14.6")
    brought = next((package for package, r in BROUGHT.items() if r == runtime), None)
    theirs = re.compile(r"[\\/]site-packages[\\/]" + brought + r"[\\/.-]") if brought else None
    for name in sorted(n for n in wanted if not n.endswith((".so", ".pyc", ".pyd")) and not (theirs and theirs.search(n))):
        with open(name, "rb") as f:
            data = f.read()
        index[name] = [len(blob), len(data)]
        blob += data
    keep = {k: v for k, v in env.items() if k in ("PYTHONWARNINGS", "CI", "MPLBACKEND")}
    plan = {"asked": asked, "argv": [*options, *args], "cwd": cwd, "path": [n for k, n in lines if k == "path" and inside(n)], "environ": {"HOME": "/home", "PATH": "/bin", **keep},
            "size": len(blob), "files": index, "folders": [n for k, n in lines if k == "folder" and inside(n)] + [cwd, "/tmp", "/home"]}
    guest = open(os.path.join(HERE, "carrier", "guest.py"), encoding="utf-8").read()
    words, data = map(literal, shorter(bytes(blob)))

    def with_empty(names, answering=None):
        return guest.replace('"@PLAN@"', literal(json.dumps(dict(plan, empty=names, **{"stand-ins": answering or {}})))).replace('"@WORDS@"', words).replace('"@DATA@"', data)
    size = len(with_empty([]))
    return ((with_empty, runtime), None) if size <= sandbox.OF_A_TASK else (None, f"larger than a task may be: {size:,} characters")


def lacking(result):
    """The module of Python's own library whose absence ended the run, if that is what ended it."""
    found = re.findall(r"No module named '([\w.]+)'", result["said"] + result["err"])
    name = found[-1].split(".")[0] if found else ""
    name = {"_ssl": "ssl", "_ctypes": "ctypes", "_sqlite3": "sqlite3"}.get(name, name)
    return name if name in sys.stdlib_module_names else None


def main():
    parser = argparse.ArgumentParser()
    for name in ("repository", "results", "runtime", "out"):
        parser.add_argument(name)
    parser.add_argument("--draw", type=int, default=30)
    parser.add_argument("--of", choices=("fits", "files"), default="fits")
    parser.add_argument("--stand-ins", action="store_true")
    o = parser.parse_args()
    out = os.path.abspath(o.out)
    os.makedirs(out, exist_ok=True)
    folder = os.path.join(os.path.abspath(o.results), o.repository.replace("/", "__"))
    about = next(p for p in json.load(open(os.path.join(HERE, "picks", "Python.json"), encoding="utf-8"))["taken"] if p["repository"] == o.repository)
    suites = {s.get("name", "tests"): s for s in json.load(open(os.path.join(HERE, "projects", "Python.json"), encoding="utf-8"))[o.repository]}
    all_ = sorted((name, *t) for name in suites for t in candidates(folder, name, o.of))
    drawn = sorted(random.Random(SEED).sample(all_, min(o.draw, len(all_))))
    print(f"{o.repository}: {len(drawn)} drawn of {len(all_)}", flush=True)
    root, steps, tried, python_of_the_sandbox = os.path.join(WORK, "code"), [], [], sandbox.python(o.runtime)
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("GITHUB_", "ACTIONS_", "RUNNER_"))}
    clean["CI"] = "true"
    log = os.path.join(out, "log.txt")
    os.makedirs(root, exist_ok=True)
    fetch = f"git init -q . && git fetch -q --depth 1 https://github.com/{o.repository} {about['commit']} && git checkout -q FETCH_HEAD && git submodule -q update --init --depth 1"
    if not step(steps, "fetch", fetch, INSTALL_S, log, cwd=root):
        sys.exit("no code")
    with open(os.path.join(out, "tasks.jsonl"), "w", encoding="utf-8", newline="\n") as tasks:
        for name in dict.fromkeys(n for n, *_ in drawn):
            suite, venv = suites[name], os.path.join(WORK, f"venv-{name}")
            env = dict(clean, VIRTUAL_ENV=venv, PATH=os.path.join(venv, "bin") + os.pathsep + clean["PATH"], **suite.get("env", {}))
            good = all(step(steps, "before", c, INSTALL_S, log, cwd=root) for c in suite.get("before", ()))
            good = good and step(steps, "python", f"uv venv -q --python {VERSION} {venv}", 600, log, cwd=root, env=env)
            for command in suite["install"]:
                good = good and step(steps, "install", command, INSTALL_S, log, cwd=os.path.join(root, suite.get("install in", ".")), env=env)
            plugins = answering = None
            for asked, needs in [x[1:] for x in drawn if x[0] == name]:
                row = {"suite": name, "id": asked}
                tried.append(row)
                if not good:
                    row["no program"] = "not installed on " + VERSION
                    continue
                cwd = os.path.normpath(os.path.join(root, suite.get("dir", ".")))
                python, args = os.path.join(venv, "bin", "python"), [a for a in suite["args"] if a.startswith("-")]
                if plugins is None:
                    plugins = unneeded(given(asked, cwd, root), env, python, cwd, args, log)
                    print("plugins left out where a test does not need them:", ", ".join(n for n, _ in plugins) or "none", flush=True)
                text, why = program(given(asked, cwd, root), needs, plugins, env, python, cwd, root, args, log)
                if why:
                    row["no program"] = why
                    print(f"  {asked}: {why}", flush=True)
                    continue
                text, runtime = text
                if runtime != "python-3.14.6":   # it starts from a state the sandbox keeps, which only the sandbox itself can start
                    row.update(characters=len(text([])), runtime=runtime)
                    tasks.write(json.dumps(sandbox.task(len(tried) - 1, runtime, "test.py", text([]), asked)) + "\n")
                    print(f"  {asked}: for {runtime}, {row['characters']:,} characters", flush=True)
                    continue
                # Strictly first. Then, noted apart, with an empty module in the place of each one that the sandbox's Python lacks.
                empty, result = [], python_of_the_sandbox(text([]), [asked])
                row.update(characters=len(text([])), **result)
                while not result["passed"] and len(empty) < 8 and lacking(result) not in (None, *empty):
                    empty.append(lacking(result))
                    result = python_of_the_sandbox(text(empty), [asked])
                if empty:
                    row["with empty modules"] = {"modules": empty, **result}
                last = text(empty)
                if o.stand_ins and not row["passed"]:
                    answering, empty_too = answering or stand_ins(python), []
                    last = text(empty_too, answering)
                    other = python_of_the_sandbox(last, [asked])
                    while not other["passed"] and len(empty_too) < 8 and lacking(other) not in (None, "zlib", "ssl", *empty_too):
                        empty_too.append(lacking(other))
                        last = text(empty_too, answering)
                        other = python_of_the_sandbox(last, [asked])
                    if len(last) > sandbox.OF_A_TASK:
                        other = dict(other, passed=False, said=f"larger than a task may be: {len(last):,} characters")
                    row["with stand-ins"] = {"empty": empty_too, "characters": len(last), **other}
                    print(f"  {asked}: {'passed' if other['passed'] else 'NOT, ' + (other['said'] + other['err'])[-700:]} with stand-ins", flush=True)
                tasks.write(json.dumps(sandbox.task(len(tried) - 1, runtime, "test.py", last, asked)) + "\n")
                ends = "passed" if row["passed"] else f"NOT, and {'passed' if result['passed'] else 'NOT'} with empty {', '.join(empty)}" if empty else "NOT"
                print(f"  {asked}: {ends} {row['characters']:,} characters {result['fuel'] / 1e9:.1f}e9 {result['seconds']} s {result['trap'] or ''} {'' if result['passed'] else result['said'][-300:] + result['err'][-700:]}", flush=True)
            shutil.rmtree(venv, ignore_errors=True)
    with open(os.path.join(out, "tried.json"), "w", encoding="utf-8") as f:
        json.dump({"repository": o.repository, "commit": about["commit"], "of": o.of, "may fit": len(all_), "drawn": len(drawn), "steps": steps, "tried": tried}, f, indent=1)
    theirs = sum("runtime" in t for t in tried)
    strict = sum(bool(t.get("passed")) for t in tried)
    if o.stand_ins:
        print(f"{strict + sum(bool(t.get('with stand-ins', {}).get('passed')) for t in tried)} of {len(tried)} with stand-ins for {', '.join(STAND_INS)}")
    print(f"{strict} of {len(tried)} pass in the sandbox's Python, {strict + sum(bool(t.get('with empty modules', {}).get('passed')) for t in tried)} with empty modules in the place of those it lacks; {theirs} wait for a runtime of the sandbox's own")


if __name__ == "__main__":
    main()
