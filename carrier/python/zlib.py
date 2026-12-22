"""zlib in plain Python, for a Python built without it. It reads whatever zlib, gzip or raw deflate wrote; what it writes is valid and not made smaller."""
from binascii import crc32 as _crc32

MAX_WBITS, DEFLATED, DEF_MEM_LEVEL, DEF_BUF_SIZE = 15, 8, 8, 16384
Z_NO_COMPRESSION, Z_BEST_SPEED, Z_BEST_COMPRESSION, Z_DEFAULT_COMPRESSION = 0, 1, 9, -1
Z_FILTERED, Z_HUFFMAN_ONLY, Z_RLE, Z_FIXED, Z_DEFAULT_STRATEGY = 1, 2, 3, 4, 0
Z_NO_FLUSH, Z_PARTIAL_FLUSH, Z_SYNC_FLUSH, Z_FULL_FLUSH, Z_FINISH, Z_BLOCK, Z_TREES = 0, 1, 2, 3, 4, 5, 6
ZLIB_VERSION = ZLIB_RUNTIME_VERSION = "1.3.1"
WINDOW = 1 << 15
ORDER = (16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15)
LENGTHS = [(3 + i, 0) for i in range(8)] + [((4 + i % 4 << i // 4 - 1) + 3, i // 4 - 1) for i in range(8, 28)] + [(258, 0)]
DISTANCES = [(1 + i, 0) for i in range(4)] + [((2 + i % 2 << i // 2 - 1) + 1, i // 2 - 1) for i in range(4, 30)]


class error(Exception):
    pass


def crc32(data, value=0, /):
    return _crc32(data, value)


def adler32(data, value=1, /):
    low, high = value & 0xFFFF, value >> 16 & 0xFFFF
    for byte in memoryview(data).cast("B"):
        low += byte
        high += low
    return high % 65521 << 16 | low % 65521


def codes(lengths):
    """1 and the code's bits after it -> what it stands for."""
    found, code = {}, 0
    for length in range(1, 16):
        code <<= 1
        for symbol, own in enumerate(lengths):
            if own == length:
                found[1 << length | code] = symbol
                code += 1
    return found


FIXED = codes([8] * 144 + [9] * 112 + [7] * 24 + [8] * 8), codes([5] * 30)


class Inflate:
    """The input so far, the bit it is read at, and what came out of it. The work stops where the input ends or enough came out, and goes on from there."""

    def __init__(self, wbits, zdict=b""):
        self.data, self.at, self.out, self.given, self.limit = bytearray(), 0, bytearray(zdict or b""), len(zdict or b""), None
        self.eof, self.kind, self.zdict = False, wbits, zdict
        self.work = self.stream()

    def bits(self, count):
        value = 0
        for i in range(count):
            value |= (self.data[self.at >> 3] >> (self.at & 7) & 1) << i   # an IndexError here means: the input ends
            self.at += 1
        return value

    def symbol(self, known):
        code = 1
        while code < 1 << 16:
            code = code << 1 | self.data[self.at >> 3] >> (self.at & 7) & 1
            self.at += 1
            if code in known:
                return known[code]
        raise error("Error -3 while decompressing data: invalid code")

    def wait(self, read, *given):
        """What is read; where the input ends within it, it is read again from its first bit when there is more."""
        while True:
            at = self.at
            try:
                return read(*given)
            except IndexError:
                self.at = at
                yield

    def stream(self):
        kind = self.kind
        if kind > 40 or 32 <= kind:   # by its first bytes
            at = self.at
            first = yield from self.wait(self.bits, 16)
            self.at, kind = at, 31 if first == 0x8B1F else 15
        if kind > 15:
            yield from self.gzip_head()
        elif kind >= 0:
            yield from self.zlib_head()
        start = len(self.out)
        self.sum, self.size, self.summed = (0 if kind > 15 else 1), 0, start
        last = False
        while not last:
            last, how = (yield from self.wait(self.bits, 1)), (yield from self.wait(self.bits, 2))
            if how == 0:
                yield from self.stored()
            elif how == 3:
                raise error("Error -3 while decompressing data: invalid block type")
            else:
                yield from self.packed(*(FIXED if how == 1 else (yield from self.tables())))
        self.at = self.at + 7 & ~7
        self.add_up(kind)
        if kind > 15:
            told, size = (yield from self.wait(self.bits, 32)), (yield from self.wait(self.bits, 32))
            if told != self.sum:
                raise error("Error -3 while decompressing data: incorrect data check")
            if size != self.size & 0xFFFFFFFF:
                raise error("Error -3 while decompressing data: incorrect length check")
        elif kind >= 0:
            told = int.from_bytes((yield from self.wait(self.bits, 32)).to_bytes(4, "little"), "big")
            if told != self.sum:
                raise error("Error -3 while decompressing data: incorrect data check")
        self.eof = True

    def add_up(self, kind=None):
        kind = self.kind if kind is None else kind
        new = self.out[self.summed:]
        self.size += len(new)
        if kind >= 0:
            self.sum = _crc32(new, self.sum) if self.gzip else adler32(new, self.sum)
        self.summed = len(self.out)

    gzip = False

    def zlib_head(self):
        first, flags = (yield from self.wait(self.bits, 8)), (yield from self.wait(self.bits, 8))
        if (first << 8 | flags) % 31:
            raise error("Error -3 while decompressing data: incorrect header check")
        if first & 15 != DEFLATED:
            raise error("Error -3 while decompressing data: unknown compression method")
        if flags & 32:
            told = int.from_bytes((yield from self.wait(self.bits, 32)).to_bytes(4, "little"), "big")
            if not self.zdict:
                raise error("Error 2 while decompressing data")
            if told != adler32(self.zdict):
                raise error("Error -3 while setting zdict")

    def gzip_head(self):
        self.gzip = True
        if (yield from self.wait(self.bits, 16)) != 0x8B1F:
            raise error("Error -3 while decompressing data: incorrect header check")
        method, flags = (yield from self.wait(self.bits, 8)), (yield from self.wait(self.bits, 8))
        if method != DEFLATED:
            raise error("Error -3 while decompressing data: unknown compression method")
        yield from self.wait(self.bits, 48)
        if flags & 4:
            for _ in range((yield from self.wait(self.bits, 16))):
                yield from self.wait(self.bits, 8)
        for flag in (8, 16):
            while flags & flag and (yield from self.wait(self.bits, 8)):
                pass
        if flags & 2:
            yield from self.wait(self.bits, 16)

    def full(self):
        return self.limit is not None and len(self.out) - self.given >= self.limit

    def stored(self):
        self.at = self.at + 7 & ~7
        left, other = (yield from self.wait(self.bits, 16)), (yield from self.wait(self.bits, 16))
        if left ^ other != 0xFFFF:
            raise error("Error -3 while decompressing data: invalid stored block lengths")
        while left:
            start = self.at >> 3
            some = self.data[start:start + left]
            if self.limit is not None:
                some = some[:max(0, self.limit - (len(self.out) - self.given))]
            if not some:
                yield
                continue
            self.out += some
            self.at += len(some) * 8
            left -= len(some)

    def tables(self):
        literals, distances, own = (yield from self.wait(self.bits, 5)) + 257, (yield from self.wait(self.bits, 5)) + 1, (yield from self.wait(self.bits, 4)) + 4
        lengths = [0] * 19
        for place in ORDER[:own]:
            lengths[place] = yield from self.wait(self.bits, 3)
        known, lengths = codes(lengths), []
        while len(lengths) < literals + distances:
            symbol = yield from self.wait(self.symbol, known)
            if symbol < 16:
                lengths.append(symbol)
            elif symbol == 16 and not lengths:
                raise error("Error -3 while decompressing data: invalid bit length repeat")
            else:
                count, extra = {16: (3, 2), 17: (3, 3), 18: (11, 7)}[symbol]
                lengths += [lengths[-1] if symbol == 16 else 0] * (count + (yield from self.wait(self.bits, extra)))
        return codes(lengths[:literals]), codes(lengths[literals:])

    def packed(self, literals, distances):
        while True:
            while self.full():
                yield
            symbol = yield from self.wait(self.symbol, literals)
            if symbol < 256:
                self.out.append(symbol)
            elif symbol == 256:
                return
            elif symbol > 285:
                raise error("Error -3 while decompressing data: invalid literal/length code")
            else:
                base, extra = LENGTHS[symbol - 257]
                length = base + (yield from self.wait(self.bits, extra))
                far = yield from self.wait(self.symbol, distances)
                if far > 29:
                    raise error("Error -3 while decompressing data: invalid distance code")
                base, extra = DISTANCES[far]
                back = base + (yield from self.wait(self.bits, extra))
                if back > len(self.out):
                    raise error("Error -3 while decompressing data: invalid distance too far back")
                part = self.out[-back:][:length]
                self.out += (part * (length // len(part) + 1))[:length]

    def more(self, data, limit=None):
        """What comes out of the input so far and this, at most so much."""
        self.data += data
        self.limit = limit
        if not self.eof and not self.full():
            next(self.work, None)
        end = len(self.out) if limit is None else min(len(self.out), self.given + limit)
        made = bytes(self.out[self.given:end])
        self.given = end
        if not self.eof and self.given > 4 * WINDOW:
            self.add_up()
            cut = self.given - WINDOW
            del self.out[:cut]
            self.given, self.summed = self.given - cut, self.summed - cut
        used = self.at >> 3
        if used > WINDOW and not self.eof:
            del self.data[:used]
            self.at -= used * 8
        return made

    def rest(self):
        """The input not read yet; it is taken out."""
        start = self.at + 7 >> 3
        rest = bytes(self.data[start:])
        del self.data[start:]
        return rest


class Decompress:
    def __init__(self, wbits=MAX_WBITS, zdict=b""):
        self._work, self._fed, self._sizes = Inflate(wbits, zdict), [], (wbits, zdict)
        self.unused_data = self.unconsumed_tail = b""

    @property
    def eof(self):
        return self._work.eof and self._work.given == len(self._work.out)

    def decompress(self, data, /, max_length=0):
        if max_length < 0:
            raise ValueError("max_length must be non-negative")
        if self._work.eof and self.eof:
            self.unused_data += bytes(data)
            return b""
        self._fed.append((bytes(data), max_length))
        made = self._work.more(data, max_length or None)
        if self._work.eof:
            self.unused_data += self._work.rest()
            self.unconsumed_tail = b""
        else:
            self.unconsumed_tail = self._work.rest() if self._work.full() or max_length and len(made) == max_length else b""
        return made

    def flush(self, length=DEF_BUF_SIZE, /):
        if length <= 0:
            raise ValueError("length must be greater than zero")
        tail, self.unconsumed_tail = self.unconsumed_tail, b""
        made = self._work.more(tail) if not self._work.eof or not self.eof else b""
        if self._work.eof:
            self.unused_data += self._work.rest()
        return made

    def copy(self):
        other = Decompress(*self._sizes)
        for data, most in self._fed:
            other.decompress(data, most)
        return other

    __copy__ = copy

    def __deepcopy__(self, memo):
        return self.copy()


class _ZlibDecompressor:
    """The one gzip reads with: it keeps the input it did not come to."""

    def __init__(self, wbits=MAX_WBITS, zdict=b""):
        self._work, self.unused_data, self.needs_input = Inflate(wbits, zdict), b"", True

    @property
    def eof(self):
        return self._work.eof and self._work.given == len(self._work.out)

    def decompress(self, data, max_length=-1):
        if self.eof:
            raise EOFError("End of stream already reached")
        made = self._work.more(data, None if max_length < 0 else max_length)
        if self._work.eof:
            self.unused_data += self._work.rest()
        self.needs_input = not self.eof and not (max_length >= 0 and len(made) == max_length)
        return made


class Compress:
    def __init__(self, wbits):
        self._kind, self._held, self._begun, self._sum, self._size = wbits, bytearray(), False, 0 if wbits > 15 else 1, 0

    def compress(self, data, /):
        data = bytes(data)
        self._held += data
        self._size += len(data)
        self._sum = _crc32(data, self._sum) if self._kind > 15 else adler32(data, self._sum)
        return b""

    def flush(self, mode=Z_FINISH, /):
        if mode == Z_NO_FLUSH:
            return b""
        made = bytearray()
        if not self._begun and self._kind > 0:
            first = (self._kind - 8 << 4 | DEFLATED) << 8 | 0x80
            made += b"\x1f\x8b\x08\0\0\0\0\0\0\x03" if self._kind > 15 else (first + 31 - first % 31).to_bytes(2, "big")
        self._begun = True
        parts = [self._held[i:i + 0xFFFF] for i in range(0, len(self._held), 0xFFFF)]
        if mode == Z_FINISH:
            parts = parts or [b""]
        else:
            parts.append(b"")
        for i, part in enumerate(parts):
            made += bytes([mode == Z_FINISH and i == len(parts) - 1]) + len(part).to_bytes(2, "little") + (len(part) ^ 0xFFFF).to_bytes(2, "little") + part
        self._held.clear()
        if mode == Z_FINISH and self._kind > 0:
            made += self._sum.to_bytes(4, "little") + (self._size & 0xFFFFFFFF).to_bytes(4, "little") if self._kind > 15 else self._sum.to_bytes(4, "big")
        return bytes(made)

    def copy(self):
        other = Compress(self._kind)
        other._held, other._begun, other._sum, other._size = bytearray(self._held), self._begun, self._sum, self._size
        return other

    __copy__ = copy

    def __deepcopy__(self, memo):
        return self.copy()


def compressobj(level=-1, method=DEFLATED, wbits=MAX_WBITS, memLevel=DEF_MEM_LEVEL, strategy=Z_DEFAULT_STRATEGY, zdict=None):
    return Compress(wbits)


def decompressobj(wbits=MAX_WBITS, zdict=b""):
    return Decompress(wbits, zdict)


def compress(data, /, level=-1, wbits=MAX_WBITS):
    made = Compress(wbits)
    return made.compress(data) + made.flush()


def decompress(data, /, wbits=MAX_WBITS, bufsize=DEF_BUF_SIZE):
    work = Inflate(wbits)
    made = work.more(data)
    if not work.eof:
        raise error("Error -5 while decompressing data: incomplete or truncated stream")
    return made
