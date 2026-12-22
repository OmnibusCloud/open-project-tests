"""Runs one Python project's own tests twice, as projects/Python.json says: as they are, and with the probe. For GitHub's runners only: it runs a
stranger's code.

    python tools/python_run.py <owner/name> <folder for the results>

Leaves <suite>.outcomes.jsonl.gz, <suite>.touch.jsonl.gz, the logs and run.json, which says how every step ended."""
import json, os, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), "project")
INSTALL_S, RUN_S, TOUCH_S = 1800, 2400, 5400


def step(steps, name, command, seconds, log, **how):
    """Runs a command, its output into a log; True when it ended with 0."""
    begun = time.time()
    with open(log, "ab") as out:
        out.write(f"\n$ {command}\n".encode())
        out.flush()
        process = subprocess.Popen(command, shell=isinstance(command, str), stdout=out, stderr=subprocess.STDOUT, start_new_session=True, stdin=subprocess.DEVNULL, **how)
        try:
            code = process.wait(seconds)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, 9)
            process.wait()
            code = "out of time"
    steps.append({"step": name, "exit": code, "seconds": round(time.time() - begun, 1)})
    print(f"{name}: {code}, {time.time() - begun:.0f} s", flush=True)
    return code == 0


def has(python, module):
    return subprocess.run([python, "-c", f"import {module}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def main(repository, out):
    out = os.path.abspath(out)
    os.makedirs(out, exist_ok=True)
    about = next(p for p in json.load(open(os.path.join(HERE, "picks", "Python.json"), encoding="utf-8"))["taken"] if p["repository"] == repository)
    suites = json.load(open(os.path.join(HERE, "projects", "Python.json"), encoding="utf-8"))[repository]
    done = {"repository": repository, "commit": about["commit"], "suites": []}
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("GITHUB_", "ACTIONS_", "RUNNER_"))}
    clean["CI"] = "true"
    for number, suite in enumerate(suites):
        name = suite.get("name", "tests")
        steps, log = [], os.path.join(out, f"{name}.log")
        done["suites"].append({"name": name, "python": suite["python"], "steps": steps})
        root = os.path.join(WORK, "code")
        if number == 0:
            os.makedirs(root)
            fetch = f"git init -q . && git fetch -q --depth 1 https://github.com/{repository} {about['commit']} && git checkout -q FETCH_HEAD && git submodule -q update --init --depth 1"
            if not step(steps, "fetch", fetch, INSTALL_S, log, cwd=root):
                break
        for command in suite.get("before", ()):
            step(steps, "before", command, INSTALL_S, log, cwd=root)
        # The probe needs 3.12: an older suite runs as it is on its own version, and with the probe on 3.12.
        watched = suite["python"] if tuple(map(int, suite["python"].split("."))) >= (3, 12) else "3.12"
        ready = {}
        for version in dict.fromkeys((suite["python"], watched)):
            venv = os.path.join(WORK, f"venv-{name}-{version}")
            env = dict(clean, VIRTUAL_ENV=venv, PATH=os.path.join(venv, "bin") + os.pathsep + clean["PATH"])
            where = os.path.join(root, suite.get("install in", "."))
            good = step(steps, f"python {version}", f"uv venv -q --python {version} {venv}", 600, log, cwd=root, env=env)
            for command in suite["install"]:
                good = good and step(steps, f"install on {version}", command, INSTALL_S, log, cwd=where, env=env)
            if good:
                ready[version] = env
        for mode, version, seconds in (("outcomes", suite["python"], RUN_S), ("touch", watched, TOUCH_S)):
            if version not in ready:
                continue
            python = os.path.join(ready[version]["VIRTUAL_ENV"], "bin", "python")
            env = dict(ready[version], **suite.get("env", {}), PROBE_MODE=mode, PROBE_ROOT=root, PROBE_OUT=os.path.join(out, f"{name}.{mode}.jsonl.gz"))
            env["PYTHONPATH"] = os.pathsep.join([os.path.join(HERE, "probes")] + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else []))
            command = [python, "-m", "pytest", "-p", "python_probe", "-p", "no:cacheprovider", *suite["args"]]
            command += [o for module, o in (("xdist", "-n0"), ("pytest_cov", "--no-cov"), ("pytest_randomly", "-pno:randomly")) if has(python, module)]
            step(steps, mode, command, seconds, log, cwd=os.path.join(root, suite.get("dir", ".")), env=env)
        for version in ready:
            shutil.rmtree(ready[version]["VIRTUAL_ENV"], ignore_errors=True)
        with open(os.path.join(out, "run.json"), "w", encoding="utf-8") as f:
            json.dump(done, f, indent=1)
    with open(os.path.join(out, "run.json"), "w", encoding="utf-8") as f:
        json.dump(done, f, indent=1)


if __name__ == "__main__":
    main(*sys.argv[1:3])
