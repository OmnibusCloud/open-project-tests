"""The sandbox outside Verify: a module under wasmtime with Verify's arguments, fuel and memory, given nothing else but what is named."""
import os, shutil, struct, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
FUEL, MEMORY, OF_A_TASK = 240_000_000_000, 2 << 30, 8_000_000   # a task's units of fuel, its memory and the characters of its text
LONGEST_S = int(os.environ.get("LONGEST_S", 600))   # of real time, should fuel not end a program


def own_time(w, linker):
    """A run's own time, by the rules of Verify's sandbox (Shared/Wasm/WasmHostLinker.cs of OmnibusCloud/Controllers): the clock begins at nought and moves only when the
    program waits, a wait takes no real time, and a folder is not listed. Gives what sets the clock of this thread's next run back; the functions themselves are entered once,
    for wasmtime's table of them is not made for several threads."""
    i32, i64, end, run = w.ValType.i32(), w.ValType.i64(), 2 ** 63 - 1, threading.local()
    linker.allow_shadowing = True

    def clock(caller, which, precision, to):
        caller["memory"].write(caller, struct.pack("<q", run.now), to & 0xFFFFFFFF)
        return 0

    def poll(caller, asked, told, count, stored):
        memory, asked, told, stored = caller["memory"], asked & 0xFFFFFFFF, told & 0xFFFFFFFF, stored & 0xFFFFFFFF
        if not 0 < count <= 4096:
            return 28
        waits = []
        for i in range(count):
            record = bytes(memory.read(caller, asked + 48 * i, asked + 48 * (i + 1)))
            timeout, absolute = struct.unpack_from("<Q", record, 24)[0], struct.unpack_from("<H", record, 40)[0] & 1
            waits.append((record[:8], record[8], min(end, timeout if absolute else run.now + timeout)))
        ready = [(u, kind) for u, kind, _ in waits if kind]   # a descriptor is always ready
        if not ready:
            run.now = min(end, max(run.now + 1, min(due for *_, due in waits)))
            ready = [(u, kind) for u, kind, due in waits if due <= run.now]
        memory.write(caller, b"".join(u + struct.pack("<HB21x", 0, kind) for u, kind in ready), told)
        memory.write(caller, struct.pack("<i", len(ready)), stored)
        return 0

    for name, takes, call in (("clock_time_get", [i32, i64, i32], clock), ("poll_oneoff", [i32] * 4, poll), ("fd_readdir", [i32, i32, i32, i64, i32], lambda caller, *_: 2)):
        linker.define_func("wasi_snapshot_preview1", name, w.FuncType(takes, [i32]), call, access_caller=True)
    return lambda: setattr(run, "now", 0)


class Sandbox:
    def __init__(self, module, root=None):
        import wasmtime
        self.w, self.root = wasmtime, root
        config = wasmtime.Config()
        config.consume_fuel = config.epoch_interruption = True
        config.max_wasm_stack = 2 << 20   # the most this binding allows; the sandbox gives 8 MiB
        self.engine = wasmtime.Engine(config)
        self.module = wasmtime.Module.from_file(self.engine, module)
        self.linker = wasmtime.Linker(self.engine)
        self.linker.define_wasi()
        self.anew = own_time(wasmtime, self.linker)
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
        self.anew()
        begun, trap = time.time(), None
        try:
            self.linker.instantiate(store, self.module).exports(store)["_start"](store)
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


def task(index, runtime, entry, text, *asked, says="passed\n"):
    """A task of Verify, one line of a taskset: it passes when the program says this and nothing else."""
    return {"index": index, "runtime": runtime, "entry": entry, "sources": {entry: text}, "args": list(asked), "suite": [{"expected_stdout": says}], "limits": {"fuel": FUEL, "memory": MEMORY}}
