"""The sandbox outside Verify: a module under wasmtime with Verify's arguments, fuel and memory, given nothing else but what is named."""
import json, os, shutil, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
FUEL, MEMORY, OF_A_TASK = 240_000_000_000, 2 << 30, 8_000_000   # a task's units of fuel, its memory and the characters of its text
LONGEST_S = int(os.environ.get("LONGEST_S", 600))   # of real time, for a program that only waits burns no fuel


class Sandbox:
    def __init__(self, module, root=None):
        import wasmtime
        self.w, self.root = wasmtime, root
        config = wasmtime.Config()
        config.consume_fuel = config.epoch_interruption = True
        config.max_wasm_stack = 2 << 20   # the most this binding allows; the sandbox gives 8 MiB
        self.engine = wasmtime.Engine(config)
        self.module = wasmtime.Module.from_file(self.engine, module)
        threading.Thread(target=self.tick, daemon=True).start()

    def tick(self):
        while True:
            time.sleep(1)
            self.engine.increment_epoch()

    def run(self, argv, env=()):
        """Runs it once; it passed when it says so and nothing else, and ends well."""
        w, folder = self.w, tempfile.mkdtemp()
        out, err = os.path.join(folder, "out"), os.path.join(folder, "err")
        wasi = w.WasiConfig()
        wasi.argv, wasi.env = list(argv), list(env)
        if self.root:
            wasi.preopen_dir(self.root, "/", False)
        wasi.stdout_file, wasi.stderr_file = out, err
        store = w.Store(self.engine)
        store.set_limits(memory_size=MEMORY)
        store.set_wasi(wasi)
        store.set_fuel(FUEL)
        store.set_epoch_deadline(LONGEST_S)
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


def each(try_, given):
    """Tries them on all of the machine's cores; what came of it, in their order."""
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        return list(pool.map(try_, given))


def python(runtime):
    """The sandbox's own Python: a program and its arguments -> how it ended."""
    root = os.path.join(runtime, "python-3.14.6")
    box, env = Sandbox(os.path.join(root, "python.wasm"), root), [("PYTHONHOME", "/"), ("PYTHONHASHSEED", "0"), ("PYTHONDONTWRITEBYTECODE", "1"), ("PYTHONUNBUFFERED", "1")]
    return lambda text, args: box.run(["python.wasm", "-P", "-B", "-c", text, *args], env)


def quickjs(runtime):
    """The sandbox's own QuickJS."""
    box = Sandbox(os.path.join(runtime, "qjs-wasi.wasm"))
    return lambda text, args: box.run(["qjs", "-e", text, "--", *args])


def task(index, runtime, entry, text, *asked):
    """A task of Verify, one line of a taskset."""
    return {"index": index, "runtime": runtime, "entry": entry, "sources": {entry: text}, "args": list(asked), "suite": [{"expected_stdout": "passed\n"}], "limits": {"fuel": FUEL, "memory": MEMORY}}
