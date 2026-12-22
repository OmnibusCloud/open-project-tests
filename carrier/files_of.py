"""Runs pytest with the arguments given and writes down every file it opened and folder it listed: FILES_OF_OUT gets the names, a line each."""
import os
import runpy
import sys

opened, listed = {}, {}


def heard(event, args):
    if event == "open" and args[0] is not None and not isinstance(args[0], int):
        if isinstance(args[1], str) and any(c in args[1] for c in "wax+") or not isinstance(args[1], str) and (args[2] or 0) & (os.O_WRONLY | os.O_RDWR | os.O_CREAT):
            return
        opened[os.path.abspath(os.fsdecode(args[0]))] = 1
    elif event in ("os.listdir", "os.scandir") and args[0] is not None and not isinstance(args[0], int):
        listed[os.path.abspath(os.fsdecode(args[0]))] = 1


sys.addaudithook(heard)
out = os.environ.pop("FILES_OF_OUT")
sys.argv = ["pytest", *sys.argv[1:]]
code = 1
try:
    runpy.run_module("pytest", run_name="__main__", alter_sys=True)
except SystemExit as e:
    code = e.code
finally:
    for module in list(sys.modules.values()):   # compiled modules are opened by the loader of the system, which tells nobody
        name = getattr(module, "__file__", None)
        if isinstance(name, str) and name.endswith((".so", ".pyd")):
            opened[os.path.abspath(name)] = 1
    homes = {}   # a package installed in place is found by a hook and not by the path: its folder is named here
    for name, module in list(sys.modules.items()):
        file = getattr(module, "__file__", None)
        if "." not in name and isinstance(file, str):
            home, last = os.path.split(os.path.abspath(file))
            if last == "__init__.py" and os.path.basename(home) == name:
                homes[os.path.dirname(home)] = 1
            elif last == name + ".py":
                homes[home] = 1
    with open(out, "w", encoding="utf-8") as f:
        for name in opened:
            if os.path.isfile(name):
                print("file\t" + name, file=f)
        for name in listed:
            if os.path.isdir(name):
                print("folder\t" + name, file=f)
        for name in dict.fromkeys([*sys.path, *homes]):
            if os.path.isdir(name):
                print("path\t" + os.path.abspath(name), file=f)
sys.exit(code)
