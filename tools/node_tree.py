"""Installs and builds one TypeScript project on GitHub's runner, as its own workflow does, and keeps the files as they then lie. For GitHub's runners only: it runs a stranger's code.

    python tools/node_tree.py <owner/name> <file.tar.gz>

What is made of the files afterwards may be read anywhere: nothing of the project has to run a second time."""
import json, os, sys, tarfile
from python_run import HERE, INSTALL_S, WORK, step


def listed(repository):
    """The commit the draw took, and how the project is installed, built and tested."""
    commit = next(p for p in json.load(open(os.path.join(HERE, "picks", "TypeScript.json"), encoding="utf-8"))["taken"] if p["repository"] == repository)["commit"]
    return commit, json.load(open(os.path.join(HERE, "projects", "TypeScript.json"), encoding="utf-8"))[repository]


def built(repository, commit, source, project, log):
    """Installs and builds the project; its folder and the environment it was built in."""
    root, steps = os.path.join(os.path.realpath(WORK), "code"), []
    os.makedirs(root)
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("GITHUB_", "ACTIONS_", "RUNNER_"))}
    clean.update(CI="true", **project.get("env", {}))
    good = step(steps, "fetch", f"git init -q . && git fetch -q --depth 1 {source} {commit} && git checkout -q FETCH_HEAD && git submodule -q update --init --depth 1", INSTALL_S, log, cwd=root)
    for name in ("before", "install", "build"):
        for command in project.get(name, ()):
            good = good and step(steps, f"{name}: {command}", command, INSTALL_S, log, cwd=root, env=clean)
    if not good:
        sys.exit(f"{repository} was not built: {steps[-1]}")
    return root, clean


def main(repository, out):
    out = os.path.abspath(out)
    commit, project = listed(repository)
    root, _ = built(repository, commit, f"https://github.com/{repository}", project, out + ".log")
    with tarfile.open(out, "w:gz", compresslevel=6) as tar:   # links stay links
        tar.add(root, arcname="code", filter=lambda one: None if one.name == "code/.git" or not (one.isreg() or one.isdir() or one.issym() or one.islnk()) else one)


if __name__ == "__main__":
    main(*sys.argv[1:])
