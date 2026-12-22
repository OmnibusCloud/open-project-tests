"""Draws tests of a Python project that may fit, writes each as one program for the sandbox, and tries it with the sandbox's own Python.
For GitHub's runners only: it runs a stranger's code.

    python tools/python_pack.py <owner/name> <results of the runs> <runtime folder> <folder for the programs> [--draw 30] [--of fits|files]

--of fits draws among the tests that touch nothing the sandbox lacks; --of files among those whose only touch is files, read or written, which the
program carries along. Needs the package wasmtime. Leaves tasks.jsonl (a taskset of Verify) and tried.json."""
import argparse, json, os, random, shutil, sys, tempfile, time
from python_look import read, why_not
from python_run import HERE, INSTALL_S, WORK, step
SEED, VERSION, FUEL, MEMORY, OF_A_TASK = 20261218, "3.14", 240_000_000_000, 2 << 30, 8_000_000
UNASKED = {"hypothesis": "hypothesispytest"}   # plugins that pytest loads by itself, by package: they stay out of a program whose test does not need the package


def candidates(folder, suite, which):
    _, plain = read(os.path.join(folder, suite + ".outcomes.jsonl.gz"))
    _, watched = read(os.path.join(folder, suite + ".touch.jsonl.gz"))
    ends = {t["id"]: t["outcome"] for t in plain}
    for t in watched:
        if t["outcome"] == "passed" == ends.get(t["id"]):
            reasons = why_not(t)
            if not reasons if which == "fits" else reasons and set(reasons) <= {"read", "written"}:
                yield t["id"], tuple(t["needs"] + t["may need"])


def program(asked, needs, env, python, cwd, root, args, log):
    """(the program, why there is none)"""
    names = os.path.join(tempfile.mkdtemp(), "files")
    env = dict(env, FILES_OF_OUT=names, PYTHONPYCACHEPREFIX=os.path.join(tempfile.mkdtemp(), "none"), PYTHONDONTWRITEBYTECODE="1")
    steps = []
    options = ["-p", "no:cacheprovider", "-p", "no:faulthandler", "--capture=sys", "--assert=plain"]
    unasked = [x for package, plugin in UNASKED.items() if package not in needs for x in ("-p", "no:" + plugin)]
    for left_out in ([*options, *unasked], options):
        if step(steps, "files of", [python, os.path.join(HERE, "carrier", "files_of.py"), *left_out, *args, asked], 600, log, cwd=cwd, env=env):
            options = left_out
            break
    else:
        return None, "does not pass alone on " + VERSION
    lines = [x.rstrip("\n").split("\t") for x in open(names, encoding="utf-8")]
    ours = (root + os.sep, env["VIRTUAL_ENV"] + os.sep)
    inside = lambda path: path == root or path.startswith(ours)
    index, blob = {}, bytearray()
    for name in sorted({n for k, n in lines if k == "file" and inside(n) and not n.endswith((".so", ".pyc", ".pyd"))}):
        with open(name, "rb") as f:
            data = f.read()
        index[name] = [len(blob), len(data)]
        blob += data
    keep = {k: v for k, v in env.items() if k in ("PYTHONWARNINGS", "CI", "MPLBACKEND")}
    plan = {"argv": [*options, *args], "cwd": cwd, "path": [n for k, n in lines if k == "path" and inside(n)], "environ": {"HOME": "/home", "PATH": "/bin", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "", **keep},
            "size": len(blob), "files": index, "folders": [n for k, n in lines if k == "folder" and inside(n)] + [cwd, "/tmp", "/home"]}
    plan["environ"].pop("PYTEST_DISABLE_PLUGIN_AUTOLOAD")
    guest = open(os.path.join(HERE, "carrier", "guest.py"), encoding="utf-8").read()
    text = guest.replace('"@PLAN@"', repr(json.dumps(plan))).replace('b"@DATA@"', repr(bytes(blob)))
    return (text, None) if len(text) <= OF_A_TASK else (None, f"larger than a task may be: {len(text):,} characters")


class Sandbox:
    """python.wasm of the sandbox's runtime under wasmtime, with the sandbox's arguments, environment and fuel."""

    def __init__(self, runtime):
        import wasmtime
        self.w, self.runtime = wasmtime, os.path.join(runtime, "python-3.14.6")
        config = wasmtime.Config()
        config.consume_fuel = True
        config.max_wasm_stack = 2 << 20   # the most this binding allows; the sandbox gives 8 MiB
        self.engine = wasmtime.Engine(config)
        self.module = wasmtime.Module.from_file(self.engine, os.path.join(self.runtime, "python.wasm"))

    def run(self, text, args):
        w, folder = self.w, tempfile.mkdtemp()
        out, err = os.path.join(folder, "out"), os.path.join(folder, "err")
        wasi = w.WasiConfig()
        wasi.argv = ["python.wasm", "-P", "-B", "-c", text, *args]
        wasi.env = [("PYTHONHOME", "/"), ("PYTHONHASHSEED", "0"), ("PYTHONDONTWRITEBYTECODE", "1"), ("PYTHONUNBUFFERED", "1")]
        wasi.preopen_dir(self.runtime, "/", False)
        wasi.stdout_file, wasi.stderr_file = out, err
        store = w.Store(self.engine)
        store.set_limits(memory_size=MEMORY)
        store.set_wasi(wasi)
        store.set_fuel(FUEL)
        linker = w.Linker(self.engine)
        linker.define_wasi()
        begun, trap = time.time(), None
        try:
            linker.instantiate(store, self.module).exports(store)["_start"](store)
        except w.ExitTrap as e:
            trap = None if e.code == 0 else f"exit {e.code}"
        except (w.Trap, w.WasmtimeError) as e:
            trap = str(e).strip().splitlines()[-1][:300]
        text_of = lambda p: open(p, "rb").read().decode("utf-8", "replace")
        said = text_of(out)
        result = {"passed": said == "passed\n" and trap is None, "said": said[:1500], "trap": trap, "err": text_of(err)[-2500:], "fuel": FUEL - store.get_fuel(), "seconds": round(time.time() - begun, 1)}
        shutil.rmtree(folder, ignore_errors=True)
        return result


def main():
    parser = argparse.ArgumentParser()
    for name in ("repository", "results", "runtime", "out"):
        parser.add_argument(name)
    parser.add_argument("--draw", type=int, default=30)
    parser.add_argument("--of", choices=("fits", "files"), default="fits")
    o = parser.parse_args()
    out = os.path.abspath(o.out)
    os.makedirs(out, exist_ok=True)
    folder = os.path.join(os.path.abspath(o.results), o.repository.replace("/", "__"))
    about = next(p for p in json.load(open(os.path.join(HERE, "picks", "Python.json"), encoding="utf-8"))["taken"] if p["repository"] == o.repository)
    suites = {s.get("name", "tests"): s for s in json.load(open(os.path.join(HERE, "projects", "Python.json"), encoding="utf-8"))[o.repository]}
    all_ = sorted((name, *t) for name in suites for t in candidates(folder, name, o.of))
    drawn = sorted(random.Random(SEED).sample(all_, min(o.draw, len(all_))))
    print(f"{o.repository}: {len(drawn)} drawn of {len(all_)}", flush=True)
    root, steps, tried, sandbox = os.path.join(WORK, "code"), [], [], Sandbox(o.runtime)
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
            for asked, needs in [x[1:] for x in drawn if x[0] == name]:
                row = {"suite": name, "id": asked}
                tried.append(row)
                if not good:
                    row["no program"] = "not installed on " + VERSION
                    continue
                cwd = os.path.normpath(os.path.join(root, suite.get("dir", ".")))
                rootdir = os.path.normpath(os.path.join(cwd, "."))
                text, why = program(asked, needs, env, os.path.join(venv, "bin", "python"), rootdir, root, [a for a in suite["args"] if a.startswith("-")], log)
                if why:
                    row["no program"] = why
                    print(f"  {asked}: {why}", flush=True)
                    continue
                task = {"index": len(tried) - 1, "runtime": "python-3.14.6", "entry": "test.py", "sources": {"test.py": text}, "args": [asked],
                        "suite": [{"expected_stdout": "passed\n"}], "limits": {"fuel": FUEL, "memory": MEMORY}}
                tasks.write(json.dumps(task) + "\n")
                row.update(characters=len(text), **sandbox.run(text, [asked]))
                print(f"  {asked}: {'passed' if row['passed'] else 'NOT'} {row['fuel'] / 1e9:.1f}e9 {row['seconds']} s {row['trap'] or ''} {'' if row['passed'] else row['said'][-300:] + row['err'][-700:]}", flush=True)
            shutil.rmtree(venv, ignore_errors=True)
    with open(os.path.join(out, "tried.json"), "w", encoding="utf-8") as f:
        json.dump({"repository": o.repository, "commit": about["commit"], "of": o.of, "may fit": len(all_), "drawn": len(drawn), "steps": steps, "tried": tried}, f, indent=1)
    print(f"{sum(bool(t.get('passed')) for t in tried)} of {len(tried)} pass in the sandbox's Python")


if __name__ == "__main__":
    main()
