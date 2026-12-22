"""Called by cargo in the place of a test binary (CARGO_TARGET_<TRIPLE>_RUNNER): runs its tests and writes down how they end, or what each touches.

    RUST_EACH_MODE=outcomes|touch  RUST_EACH_OUT=<folder>  RUST_EACH_ROOT=<the project's clone>  python rust_each.py <binary> [arguments]

"outcomes" runs the binary as cargo would. "touch" runs every test that passed there alone, under strace, and keeps the functions it entered, for
the binary is built with coverage. The harness of Rust starts one thread for a test: that one is not the test's."""
import collections, glob, json, os, re, shutil, subprocess, sys, tempfile, time
IGNORED = ("/proc/", "/sys/", "/dev/null", "/dev/tty", "/dev/urandom", "/dev/random", "/etc/ld.so", "/lib/", "/lib64/", "/usr/lib/", "/usr/lib64/", "/etc/localtime", "/usr/share/zoneinfo", "/etc/nsswitch", "/etc/ssl")
WRITES = {"mkdir", "mkdirat", "unlink", "unlinkat", "rmdir", "rename", "renameat", "renameat2", "symlink", "symlinkat", "link", "linkat", "chmod", "fchmodat", "chown", "fchownat", "truncate", "utimensat", "mknod", "mknodat", "creat"}
LOOKS = {"stat", "lstat", "newfstatat", "statx", "access", "faccessat", "faccessat2", "readlink", "readlinkat", "statfs"}
NETWORK = {"socket", "connect", "bind", "listen", "accept", "accept4", "sendto", "recvfrom", "sendmsg", "recvmsg", "socketpair"}
CALL = re.compile(r"^(?:\d+ +)?(\w+)\((.*)$")
TEXT = re.compile(r'"((?:[^"\\]|\\.)*)"')


def names_of(binary, env, more=()):
    said = subprocess.run([binary, *more, "--list", "--format", "terse"], capture_output=True, text=True, env=env, errors="replace", timeout=600)
    return [line[:-6] for line in said.stdout.splitlines() if line.endswith(": test")] if said.returncode == 0 else None


def run_all(binary, env):
    """name -> passed, failed or skipped, as its own run tells it."""
    ends = {}
    said = subprocess.run([binary, "-Z", "unstable-options", "--format", "json"], capture_output=True, text=True, env=dict(env, RUSTC_BOOTSTRAP="1"), errors="replace", timeout=3000)
    for line in said.stdout.splitlines():
        if line.startswith("{"):
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if row.get("type") == "test" and row.get("event") in ("ok", "failed", "ignored", "timeout"):
                ends[row["name"]] = {"ok": "passed", "ignored": "skipped"}.get(row["event"], "failed")
    return ends, said.returncode


def touched(trace, binary, root, own):
    """kind -> up to five examples, from what strace wrote."""
    touch, threads = {}, 0

    def note(kind, what):
        known = touch.setdefault(kind, [])
        what = what.replace(root + "/", "")[:200]
        if len(known) < 5 and what not in known:
            known.append(what)
    lines = open(trace, encoding="utf-8", errors="replace").read().splitlines()
    # What comes before the harness starts the test's thread is the loader's and the harness's own.
    begin = next((i for i, line in enumerate(lines) if "CLONE_THREAD" in line), None)
    if begin is None:
        note("unwatched", "the test has no thread of its own")
    children = set()
    for line in lines[begin or 0:]:
        found, who = CALL.match(line), line.split(" ", 1)[0]
        if "execve" in line and line.endswith("= 0"):   # told in one line or in two; from here on it is another program
            children.add(who)
        elif not found or who in children:
            continue
        if not found:
            continue
        name, rest = found.groups()
        if name in ("clone", "clone3", "fork", "vfork"):
            if "CLONE_THREAD" in rest:
                threads += 1
            else:
                note("processes", name)
        elif name in ("execve", "execveat"):
            note("processes", (TEXT.search(rest) or [None, name])[1])
        elif name in NETWORK:
            note("network", name + " " + rest.split(",")[0][:40])
        elif name == "getrandom":
            note("chance", name)
        elif name in ("open", "openat", "openat2") or name in WRITES or name in LOOKS:
            path = (TEXT.search(rest) or [None, ""])[1]
            if not path or path == binary or path.startswith((*IGNORED, own)) or own.startswith(path.rstrip("/") + "/"):   # the last: the runtime of the coverage makes the folders above its file
                continue
            writes = name in WRITES or re.search(r"O_WRONLY|O_RDWR|O_CREAT", rest)
            note("written" if writes else "looks" if name in LOOKS else "read", path)
    if threads > 1:
        note("threads", f"{threads - 1} more")
    return touch


def entered(profile, tools):
    """The mangled names of the functions that ran."""
    merged = profile + ".data"
    if subprocess.run([os.path.join(tools, "llvm-profdata"), "merge", "-sparse", *glob.glob(profile + "*.raw"), "-o", merged], capture_output=True).returncode != 0:
        return set()
    said = subprocess.run([os.path.join(tools, "llvm-profdata"), "show", "--all-functions", merged], capture_output=True, text=True, errors="replace").stdout
    functions, name = set(), None
    for line in said.splitlines():
        if line.startswith("  ") and not line.startswith("   ") and line.endswith(":"):
            name = re.split(r"[;]", line.strip()[:-1])[-1]
        elif "Function count:" in line and name and not line.rstrip().endswith(": 0"):
            functions.add(name)
    return functions


def main(binary, *arguments):
    env = {k: v for k, v in os.environ.items() if not (k.startswith("CARGO_TARGET_") and k.endswith("_RUNNER"))}
    if os.environ.get("RUST_EACH_INSIDE"):
        os.execve(binary, [binary, *arguments], env)
    mode, out, root = (os.environ["RUST_EACH_" + x] for x in ("MODE", "OUT", "ROOT"))
    env["RUST_EACH_INSIDE"] = "1"
    binary = os.path.abspath(binary)
    stem = re.sub(r"-[0-9a-f]{16}$", "", os.path.basename(binary))
    package = os.environ.get("CARGO_PKG_NAME", "")
    about = {"package": package, "target": stem, "binary": binary, "folder": os.path.relpath(os.getcwd(), root), "file": os.path.basename(binary)}
    path = os.path.join(out, f"{package}.{stem}.{mode}.json")
    while os.path.exists(path):
        path = path[:-5] + "+.json"
    names = names_of(binary, env)
    if mode == "outcomes":
        about["listed"] = names
        if names:
            about["ends"], about["exit"] = run_all(binary, env)
    else:
        with open(path.replace(".touch", ".outcomes"), encoding="utf-8") as f:
            ends = json.load(f).get("ends", {})
        tools, about["tests"], all_functions, numbers = os.environ["RUST_EACH_LLVM"], [], [], {}
        own = tempfile.mkdtemp() + "/"
        for name in [n for n in names or () if ends.get(n) == "passed"]:
            for left in glob.glob(own + "*"):
                os.remove(left)
            begun = time.time()
            command = ["strace", "-f", "-qq", "-s", "300", "-o", own + "trace", "-e", "trace=%file,%network,%process,getrandom", binary, "--exact", name, "--test-threads=1"]
            try:
                said = subprocess.run(command, capture_output=True, text=True, errors="replace", env=dict(env, LLVM_PROFILE_FILE=own + "p%m-%p.raw"), timeout=300)
                passed = said.returncode == 0 and "1 passed" in said.stdout
            except subprocess.TimeoutExpired:
                passed = False
            functions = entered(own + "p", tools)
            for f in sorted(functions - numbers.keys()):
                numbers[f] = len(all_functions)
                all_functions.append(f)
            about["tests"].append({"name": name, "outcome": "passed" if passed else "failed", "seconds": round(time.time() - begun, 3), "touch": touched(own + "trace", binary, root, own), "functions": sorted(numbers[f] for f in functions)})
        about["functions"] = all_functions
        shutil.rmtree(own, ignore_errors=True)
        # One more run of everything, for the map of the names to the lines of the sources.
        profile = tempfile.mkdtemp() + "/all"
        subprocess.run([binary], capture_output=True, env=dict(env, LLVM_PROFILE_FILE=profile + "%m-%p.raw"), timeout=3000)
        about["places"] = places(binary, profile, tools, root)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(about, f)
    print(f"{package} {stem}: {len(names) if names is not None else 'no'} tests")


def places(binary, profile, tools, root):
    """mangled name -> [file, first line] for the functions of the project."""
    merged = profile + ".data"
    subprocess.run([os.path.join(tools, "llvm-profdata"), "merge", "-sparse", *glob.glob(profile + "*.raw"), "-o", merged], capture_output=True)
    said = subprocess.run([os.path.join(tools, "llvm-cov"), "export", "--format=text", "--skip-expansions", "--ignore-filename-regex=/(\\.cargo|\\.rustup|rustc)/", "--instr-profile", merged, binary], capture_output=True, text=True, errors="replace").stdout
    found = {}
    try:
        for f in json.loads(said)["data"][0]["functions"]:
            if f["count"] and f["filenames"][0].startswith(root + "/"):
                found[re.split(r"[;]", f["name"])[-1]] = [os.path.relpath(f["filenames"][0], root), f["regions"][0][0]]
    except (ValueError, KeyError, IndexError):
        pass
    return found


if __name__ == "__main__":
    main(*sys.argv[1:])
