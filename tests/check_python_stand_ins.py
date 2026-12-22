"""The stand-ins for what the sandbox's Python lacks, held against the real modules of the Python that runs this.

    python tests/check_python_stand_ins.py"""
import importlib.util, json, os, random, socket, subprocess, sys, types, zlib as real
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))


def stand_in(name):
    spec = importlib.util.spec_from_file_location("our_" + name, os.path.join(HERE, "carrier", "python", name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def pieces(data, size):
    return [data[i:i + size] for i in range(0, len(data), size)] or [b""]


def fails(does, *given):
    try:
        does(*given)
    except Exception as e:
        return type(e).__name__
    return None


def check_zlib():
    ours, chance, count = stand_in("zlib"), random.Random(7), 0
    texts = [b"", b"a", b"abc" * 5000, os.urandom(3000), bytes(chance.choice(b"abcdefgh \n") for _ in range(40_000)), open(__file__, "rb").read(), bytes(80_000)]
    for text in texts:
        assert ours.adler32(text) == real.adler32(text) and ours.crc32(text, 5) == real.crc32(text, 5)
        for wbits in (15, -15, 31, 9, -9):
            for level, strategy in ((0, 0), (1, 0), (9, 0), (6, real.Z_FIXED), (6, real.Z_HUFFMAN_ONLY)):
                maker = real.compressobj(level, real.DEFLATED, wbits, 8, strategy)
                half = len(text) // 2
                packed = maker.compress(text[:half]) + maker.flush(real.Z_SYNC_FLUSH) + maker.compress(text[half:]) + maker.flush()
                assert ours.decompress(packed, wbits) == text
                if wbits > 0:
                    assert ours.decompress(packed, 47) == text   # by its first bytes
                for size, most in ((1, 0), (977, 0), (977, 100), (len(packed) + 9, 5000)):
                    if len(text) > 20_000 and size == 1:
                        continue
                    a, b, mine, theirs = ours.decompressobj(wbits), real.decompressobj(wbits), b"", b""
                    for part in pieces(packed + b"what follows", size):
                        for work, name in ((a, "a"), (b, "b")):
                            made = more = work.decompress(part, most)
                            while most and len(more) == most and not work.eof:   # as much as was asked for came: there may be more
                                more = work.decompress(work.unconsumed_tail, most)
                                made += more
                            assert not most or len(more) <= most
                            if name == "a":
                                mine += made
                            else:
                                theirs += made
                    mine, theirs = (made if work.eof else made + work.flush() for made, work in ((mine, a), (theirs, b)))   # the real one hands the leftover back twice otherwise
                    assert mine == theirs == text, (len(text), wbits, level, size, most, len(mine), len(theirs))
                    assert a.eof and b.eof and a.unused_data == b.unused_data == b"what follows", (a.unused_data, b.unused_data)
                    count += 1
            made = ours.compressobj(6, ours.DEFLATED, wbits)
            packed = made.compress(text[:7]) + made.flush(ours.Z_SYNC_FLUSH) + made.compress(text[7:]) + made.flush()
            assert real.decompress(packed, wbits) == text and ours.decompress(packed, wbits) == text
            if hasattr(real, "_ZlibDecompressor"):
                a, b = ours._ZlibDecompressor(wbits), real._ZlibDecompressor(wbits)
                a_made, b_made = a.decompress(packed + b"tail", 10), b.decompress(packed + b"tail", 10)
                while not b.eof:
                    assert (a_made, a.needs_input, a.eof) == (b_made, b.needs_input, b.eof), (a_made, b_made, a.needs_input, b.needs_input)
                    a_made, b_made = a.decompress(b"", 4096), b.decompress(b"", 4096)
                assert a.eof and a_made == b_made and a.unused_data == b.unused_data == b"tail" and fails(a.decompress, b"") == "EOFError"
    bad = real.compress(b"some text of some length")
    for broken in (b"no zlib at all", bad[:-1] + b"\0", bad[:6] + b"\xff\xff\xff" + bad[9:], bad[:-3]):
        assert fails(real.decompress, broken) == fails(ours.decompress, broken) == "error", broken
    words = b"these words are known"
    maker = real.compressobj(zdict=words)
    packed = maker.compress(b"these words are known, are they") + maker.flush()
    assert ours.decompressobj(zdict=words).decompress(packed) == b"these words are known, are they" and fails(ours.decompressobj().decompress, packed) == "error"
    half = ours.decompressobj()
    made = half.decompress(bad[:12])
    twin = half.copy()
    assert made + half.decompress(bad[12:]) == made + twin.decompress(bad[12:]) == b"some text of some length"
    print("zlib:", count, "streams read as the real one reads them")


OF_SSL = """import json, os, sys, types
text, given, real = json.load(sys.stdin)
sys.modules["_ssl"] = module = types.ModuleType("_ssl")
module.__dict__.update(given)
exec(compile(text, "_ssl.py", "exec"), module.__dict__)
if os.name == "nt":
    module.enum_certificates = module.enum_crls = lambda store: []   # Windows alone has them, the sandbox does not
import ssl, urllib.request, http.client, asyncio.sslproto
said = {}
for name, make in dict(client=lambda: ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT), server=lambda: ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER), usual=ssl.create_default_context).items():
    c = make()
    said[name] = [int(c.verify_mode), c.check_hostname, int(c.minimum_version), int(c.maximum_version), int(c.protocol)]
c = ssl.create_default_context()
try:
    c.verify_mode = ssl.CERT_NONE
except ValueError as e:
    said["none"] = str(e)
c.check_hostname = False
c.verify_mode = ssl.CERT_NONE
c.check_hostname = True
said["turned"] = int(c.verify_mode)
c.options |= ssl.OP_NO_TLSv1_3
said["set"] = bool(c.options & ssl.OP_NO_TLSv1_3)
c.minimum_version = ssl.TLSVersion.TLSv1_3
said["minimum"] = c.minimum_version.name
said["purpose"] = [ssl.Purpose.SERVER_AUTH.shortname, ssl.Purpose.CLIENT_AUTH.nid]
said["version"] = [ssl.OPENSSL_VERSION, list(ssl.OPENSSL_VERSION_INFO), ssl.HAS_SNI, ssl.HAS_TLSv1_3]
try:
    c.load_verify_locations("/no/such/file")
except FileNotFoundError:
    said["no file"] = True
if not real:
    bio = ssl.MemoryBIO()
    bio.write(b"abc")
    try:
        c.wrap_bio(bio, ssl.MemoryBIO(), server_hostname="x").do_handshake()
    except ssl.SSLError as e:
        assert "nothing connects" in str(e)
print(json.dumps(said, sort_keys=True))
"""


def check_ssl():
    import python_pack
    text, given = python_pack.stand_ins(sys.executable)["_ssl"]
    ours = subprocess.run([sys.executable, "-c", OF_SSL], input=json.dumps([text, given, False]), capture_output=True, text=True)
    assert ours.returncode == 0, ours.stderr[-1500:]
    skip = OF_SSL.replace('sys.modules["_ssl"] = module = types.ModuleType("_ssl")', "").replace("module.__dict__.update(given)", "").replace('exec(compile(text, "_ssl.py", "exec"), module.__dict__)', "").replace('os.name == "nt"', "False")
    theirs = subprocess.run([sys.executable, "-c", skip], input=json.dumps([text, given, True]), capture_output=True, text=True)
    assert theirs.returncode == 0, theirs.stderr[-1500:]
    assert ours.stdout == theirs.stdout, (ours.stdout, theirs.stdout)
    print("ssl: contexts begin and change as the real ones do")


def check_socket():
    import python_pack
    text, given = python_pack.stand_ins(sys.executable)["_socket"]
    module = types.ModuleType("_socket")
    module.socket = object
    module.AF_INET = 77   # what is there already stays
    module.__dict__.update(given)
    exec(compile(text, "_socket.py", "exec"), module.__dict__)
    assert module.AF_INET == 77 and not hasattr(module, "NUMBERS")
    module = types.ModuleType("_socket")
    module.__dict__.update(given)
    exec(compile(text, "_socket.py", "exec"), module.__dict__)
    for host in ("127.0.0.1", "::1", "10.1.2.3"):
        assert module.getaddrinfo(host, 80, 0, socket.SOCK_STREAM, 6)[0][4] == socket.getaddrinfo(host, 80, 0, socket.SOCK_STREAM, 6)[0][4]
    assert fails(module.getaddrinfo, "no.such.name", 80) == "gaierror"
    for family, text_ in ((socket.AF_INET, "192.168.7.1"), (socket.AF_INET6, "fe80::1")):
        packed = socket.inet_pton(family, text_)
        assert module.inet_pton(family, text_) == packed and module.inet_ntop(family, packed) == text_ and fails(module.inet_pton, family, "nothing") == "OSError"
    for name in ("ntohs", "htons", "ntohl", "htonl"):
        assert getattr(module, name)(4660) == getattr(socket, name)(4660)
    print("socket: addresses in numbers are read as the real one reads them, names are not known")


def main():
    check_zlib()
    check_ssl()
    check_socket()
    print("all as expected")


if __name__ == "__main__":
    main()
