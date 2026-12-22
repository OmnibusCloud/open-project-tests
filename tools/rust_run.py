"""Runs the tests of one Rust project on GitHub's runner: once as they are, once one by one and watched, and builds them for wasm32-wasip1, where those that
touch nothing are tried. For GitHub's runners only: it builds and runs a stranger's code.

    python tools/rust_run.py <owner/name> <folder for the results>

Leaves tests.outcomes.jsonl.gz, tests.touch.jsonl.gz, log.txt and run.json, in the form tools/python_run.py leaves them in, and tasks.jsonl, a taskset of Verify
with those of thirty drawn tests that pass."""
import base64, glob, gzip, json, os, random, re, shutil, subprocess, sys, tempfile
import rust_functions, sandbox
from look import why_not
from python_run import HERE, INSTALL_S, RUN_S, TOUCH_S, WORK, step
WASM, MOST, SEED, DRAWN = "wasm32-wasip1", 8 << 20, 20261218, 30
SMALL = {f"CARGO_PROFILE_{p}_{k}": v for p in ("DEV", "TEST", "RELEASE") for k, v in (("DEBUG", "0"), ("STRIP", "symbols"), ("OPT_LEVEL", "s"))}


def main(repository, out):
    about = next(p for p in json.load(open(os.path.join(HERE, "picks", "Rust.json"), encoding="utf-8"))["taken"] if p["repository"] == repository)
    run_project(repository, about["commit"], f"https://github.com/{repository}", json.load(open(os.path.join(HERE, "projects", "Rust.json"), encoding="utf-8"))[repository], out)


def sheets(folder, mode):
    for path in sorted(glob.glob(os.path.join(folder, f"*.{mode}*.json"))):
        with open(path, encoding="utf-8") as f:
            yield json.load(f)


def write(path, head, rows):
    with gzip.open(path, "wt", encoding="utf-8") as f:
        for row in (head, *rows):
            print(json.dumps(row), file=f)


def run_project(repository, commit, source, project, out):
    out = os.path.abspath(out)
    os.makedirs(out, exist_ok=True)
    root, log, steps = os.path.join(os.path.realpath(WORK), "code"), os.path.join(out, "log.txt"), []
    os.makedirs(root)
    toolchain = project.get("rust", "stable")
    done = {"repository": repository, "commit": commit, "language": "Rust", "rust": toolchain, "suites": [{"name": "tests", "steps": steps}]}
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("GITHUB_", "ACTIONS_", "RUNNER_"))}
    clean.update(CI="true", RUSTUP_TOOLCHAIN=toolchain, CARGO_INCREMENTAL="0", **project.get("env", {}))

    def leave():
        with open(os.path.join(out, "run.json"), "w", encoding="utf-8") as f:
            json.dump(done, f, indent=1)
    fetch = f"git init -q . && git fetch -q --depth 1 {source} {commit} && git checkout -q FETCH_HEAD && git submodule -q update --init --depth 1"
    good = step(steps, "fetch", fetch, INSTALL_S, log, cwd=root)
    # The project may name another toolchain in a file of its own; the one of the table is asked for by the environment, which goes before it.
    good = good and step(steps, "rust", f"rustup toolchain install {toolchain} --profile minimal -c llvm-tools {project.get('components', '')} -t {WASM} && rustc -vV", 900, log, cwd=root, env=clean)
    for command in project.get("before", ()):
        good = good and step(steps, f"before: {command}", command, INSTALL_S, log, cwd=root, env=clean)
    leave()
    if not good:
        return
    host = subprocess.run(["rustc", "-vV"], cwd=root, env=clean, capture_output=True, text=True).stdout.split("host: ")[1].split()[0]
    llvm = os.path.join(subprocess.run(["rustc", "--print", "sysroot"], cwd=root, env=clean, capture_output=True, text=True).stdout.strip(), "lib", "rustlib", host, "bin")
    found = os.path.join(WORK, "found")
    os.makedirs(found)
    each = dict(clean, **{f"CARGO_TARGET_{host.upper().replace('-', '_')}_RUNNER": f"{sys.executable} {os.path.join(HERE, 'tools', 'rust_each.py')}"}, RUST_EACH_OUT=found, RUST_EACH_ROOT=root, RUST_EACH_LLVM=llvm)
    whole = lambda args: "" if re.search(r"--(lib|tests|bins?|examples|test)\b", args) else " --tests"   # of the library, the programs and the test folders
    for args in project["tests"]:
        step(steps, f"outcomes: {args}", f"cargo test {args}{whole(args)} --no-fail-fast", RUN_S * 2, log, cwd=root, env=dict(each, RUST_EACH_MODE="outcomes", CARGO_TARGET_DIR=os.path.join(WORK, "plain")))
        said = subprocess.run(f"cargo test {args} --doc -- --list --format terse", shell=True, cwd=root, env=dict(clean, CARGO_TARGET_DIR=os.path.join(WORK, "plain")), capture_output=True, text=True, errors="replace").stdout if whole(args) else ""
        done["doctests"] = done.get("doctests", 0) + sum(line.endswith(": test") for line in said.splitlines())
        leave()
    shutil.rmtree(os.path.join(WORK, "plain"), ignore_errors=True)
    for args in project["tests"]:
        step(steps, f"touch: {args}", f"cargo test {args}{whole(args)} --no-fail-fast", TOUCH_S, log, cwd=root,
             env=dict(each, RUST_EACH_MODE="touch", CARGO_TARGET_DIR=os.path.join(WORK, "watched"), RUSTFLAGS=(clean.get("RUSTFLAGS", "") + " -C instrument-coverage").strip(), LLVM_PROFILE_FILE=os.path.join(tempfile.gettempdir(), "build-%m.raw")))
        leave()
    shutil.rmtree(os.path.join(WORK, "watched"), ignore_errors=True)

    def built(args, folder, modules):
        """Builds the tests for the sandbox, adds them to the modules by package and target; the crates that would not compile."""
        kinds = args if re.search(r"--(lib|tests|bins?|examples|test)\b", args) else args + " --tests"
        command = ["cargo", "build", "--keep-going", "--message-format=json", "--target", WASM, *re.sub(r"--profile \S+", "", kinds).split()]
        with open(log, "ab") as f:
            f.write(("\n$ " + " ".join(command) + "\n").encode())
            f.flush()
            begin = f.tell()
            said = subprocess.run(command, cwd=root, env=dict(clean, **SMALL, CARGO_TARGET_DIR=os.path.join(WORK, folder.replace(" ", "-"))), stdout=subprocess.PIPE, stderr=f, text=True, errors="replace")
        steps.append({"step": f"build for {folder}: {args}", "exit": said.returncode})
        for line in said.stdout.splitlines():
            row = json.loads(line) if line.startswith("{") else {}
            # A crate of macros is built for the host whatever is asked, so the file itself has to say that it is a module.
            if row.get("reason") == "compiler-artifact" and row.get("executable") and row["profile"]["test"] and open(row["executable"], "rb").read(4) == b"\0asm":
                package = re.split(r"[#@]", row["package_id"].rpartition("/")[2])
                name = package[1] if len(package) > 2 else re.split(r"[#@ ]", row["package_id"].rpartition("/")[2])[0]
                modules.setdefault((name, row["target"]["name"].replace("-", "_")), []).append(row["executable"])
        leave()
        with open(log, "rb") as f:
            f.seek(begin)
            text = f.read().decode("utf-8", "replace")
        return sorted(set(re.findall(r"could not compile `([^`]+)`", text) + re.findall(r"custom build command for `([^` ]+)", text)))

    modules, apart, without = {}, {}, set()
    lost = {args: built(args, WASM, modules) for args in project["tests"]}
    done["does not compile for the sandbox"] = sorted({x for crates in lost.values() for x in crates})
    # Noted apart, and only after all is built as it is: whether they build without the packages for tests alone that do not, or that bring one that does not.
    for args, crates in lost.items():
        manifest = re.search(r"--manifest-path (\S+)", args)
        for member, package in (for_tests_only(crates, root, clean, manifest[1] if manifest else None) if crates else ()):
            if subprocess.run(["cargo", "remove", "--dev", package, "--manifest-path", member], cwd=root, env=clean, capture_output=True).returncode == 0:
                without.add(package)
        if crates and without:
            built(args, WASM + " without " + " ".join(sorted(without)), apart)
    done["modules"] = [{"package": p, "target": t, "bytes": [os.path.getsize(m) for m in ms]} for (p, t), ms in sorted(modules.items())]

    table = rust_functions.functions(root)
    place, rows, plain = rust_functions.at(table), [], []
    for sheet in sheets(found, "outcomes"):
        for name, end in (sheet.get("ends") or {}).items():
            plain.append({"id": f"{sheet['package']}::{sheet['target']} {name}", "outcome": end})
    trial, stands = Trial(modules), {}
    for sheet in sheets(found, "touch"):
        places = {n: place(*p) for n, p in sheet["places"].items()}
        numbers = [places.get(n) for n in sheet["functions"]]
        ours = modules.get((sheet["package"], sheet["target"].replace("-", "_")), [])
        others = [] if ours else apart.get((sheet["package"], sheet["target"].replace("-", "_")), [])
        for t in sheet["tests"]:
            row = {"id": f"{sheet['package']}::{sheet['target']} {t['name']}", "outcome": t["outcome"], "seconds": t["seconds"], "touch": t["touch"], "entered": [], "needs": [], "may need": [], "needs compiled": [], "may need compiled": [],
                   "functions": sorted({numbers[i] for i in t["functions"]} - {None}), "module": min((os.path.getsize(m) for m in ours), default=None)}
            if not set(t["touch"]) - {"chance", "looks", "clock"} and ours:
                row["tried"] = trial.of(ours, t["name"])
                stands[row["id"]] = (ours, t["name"])
            elif not set(t["touch"]) - {"chance", "looks", "clock"} and others:
                row["apart"] = {"without": sorted(without), "module": min(os.path.getsize(m) for m in others), "tried": trial.of(others, t["name"])}
            rows.append(row)
    unique = lambda rows: list({r["id"]: r for r in rows}.values())   # the same tests under other features: the last ones, which are the fullest
    drawn(unique(rows), stands, trial, os.path.join(out, "tasks.jsonl"))
    write(os.path.join(out, "tests.outcomes.jsonl.gz"), {"mode": "outcomes", "rust": toolchain}, unique(plain))
    write(os.path.join(out, "tests.touch.jsonl.gz"), {"mode": "touch", "rust": toolchain, "functions": [[f, first, name, True] for f, first, _, name in table], "packages": {}}, unique(rows))
    leave()
    print(f"{len(unique(plain))} tests, {len(unique(rows))} watched, {sum(1 for r in unique(rows) if r['module'])} of them build for the sandbox, {sum(1 for r in unique(rows) if r.get('tried', {}).get('passed'))} pass there, {sum(1 for r in unique(rows) if r.get('apart', {}).get('tried', {}).get('passed'))} more without {', '.join(sorted(without)) or 'nothing'}; {len(table)} functions with a branch", flush=True)


def drawn(rows, stands, trial, path):
    """The taskset of the drawn tests that pass, and beside it which tests were drawn, by their index. The sandbox's clock moves only when a program sleeps, so the time
    Rust's harness names is always none."""
    fit, told = {r["id"]: r for r in rows if r["outcome"] == "passed" and not why_not(r)}, []
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for i, id_ in enumerate(sorted(random.Random(SEED).sample(sorted(fit), min(DRAWN, len(fit))))):
            files, name = stands.get(id_, ((), ""))
            told.append({"id": id_, "passed": False})
            for file in files:
                end = trial.run(file, name, True)
                if end["passed"]:
                    told[-1]["passed"] = True
                    with open(file, "rb") as m:
                        text = base64.b64encode(m.read()).decode()
                    f.write(json.dumps(sandbox.task(i, "wasi", "test.wasm", text, *Trial.asked(name), says=re.sub(r"finished in [\d.]+s", "finished in 0.00s", end["said"]))) + "\n")
                    break
    with open(os.path.join(os.path.dirname(path), "tried.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(told, f, indent=1)


def for_tests_only(crates, root, env, manifest):
    """(manifest of a package, a package only its tests ask for) wherever that one is, or needs in turn, a crate that does not compile."""
    said = subprocess.run(["cargo", "metadata", "--format-version", "1", "--all-features", *(["--manifest-path", manifest] if manifest else [])], cwd=root, env=env, capture_output=True, text=True, errors="replace")
    if said.returncode != 0:
        return []
    all_ = json.loads(said.stdout)
    packages, nodes, found = {p["id"]: p for p in all_["packages"]}, {n["id"]: n for n in all_["resolve"]["nodes"]}, []
    for member in all_["workspace_members"]:
        for dep in nodes[member]["deps"]:
            if any(k["kind"] != "dev" for k in dep["dep_kinds"]):
                continue
            seen, more = {dep["pkg"]}, [dep["pkg"]]
            while more:
                for inner in nodes[more.pop()]["deps"]:
                    if inner["pkg"] not in seen and any(k["kind"] != "dev" for k in inner["dep_kinds"]):
                        seen.add(inner["pkg"])
                        more.append(inner["pkg"])
            if any(packages[i]["name"] in crates for i in seen):
                named = next((d for d in packages[member]["dependencies"] if d["name"] == packages[dep["pkg"]]["name"] and d["kind"] == "dev"), None)
                found.append((packages[member]["manifest_path"], (named or {}).get("rename") or packages[dep["pkg"]]["name"]))
    return found


class Trial:
    """The modules under wasmtime, with nothing given to them but arguments."""

    def __init__(self, modules):
        import wasmtime
        self.w, config = wasmtime, wasmtime.Config()
        config.consume_fuel = True
        self.engine, self.ready = wasmtime.Engine(config), {}   # no wait takes real time, and what works burns fuel: nothing runs for ever
        self.linker = wasmtime.Linker(self.engine)
        self.linker.define_wasi()
        self.anew = sandbox.own_time(wasmtime, self.linker)

    def of(self, files, name):
        result = {}
        for file in files:
            result = {"bytes": os.path.getsize(file), **self.run(file, name)}
            if result["passed"]:
                break
        return result

    @staticmethod
    def asked(name):
        return ["--exact", name, "--test-threads=1"]

    def run(self, file, name, whole=False):
        w, folder = self.w, tempfile.mkdtemp()
        if file not in self.ready:
            try:
                self.ready[file] = w.Module.from_file(self.engine, file)
            except w.WasmtimeError as e:
                self.ready[file] = "cannot be loaded: " + str(e)[:300]
        if isinstance(self.ready[file], str):
            return {"passed": False, "trap": self.ready[file]}
        wasi = w.WasiConfig()
        wasi.argv = ["test.wasm", *self.asked(name)]
        wasi.stdout_file, wasi.stderr_file = os.path.join(folder, "out"), os.path.join(folder, "err")
        store = w.Store(self.engine)
        store.set_limits(memory_size=2 << 30)
        store.set_wasi(wasi)
        store.set_fuel(240_000_000_000)
        self.anew()
        trap = None
        try:
            self.linker.instantiate(store, self.ready[file]).exports(store)["_start"](store)
        except w.ExitTrap as e:
            trap = None if e.code == 0 else f"exit {e.code}"
        except (w.Trap, w.WasmtimeError) as e:
            trap = str(e).strip().splitlines()[-1][:200]
        said = open(os.path.join(folder, "out"), "rb").read().decode("utf-8", "replace")
        why = open(os.path.join(folder, "err"), "rb").read().decode("utf-8", "replace")
        shutil.rmtree(folder, ignore_errors=True)
        passed = trap is None and "1 passed" in said
        return {"passed": passed, "fuel": 240_000_000_000 - store.get_fuel(), **({"said": said} if whole else {} if passed else {"trap": trap, "said": said[-300:], "err": why[-500:]})}


if __name__ == "__main__":
    main(*sys.argv[1:3])
