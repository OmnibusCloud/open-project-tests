"""The coding of files in a program: what goes in comes out, whatever the bytes are."""
import os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import python_pack

CASES = {
    "nothing": b"",
    "every byte": bytes(range(256)) * 3,
    "a zero before a digit": b"\x001\x0077\x00",
    "quotes and slashes": b"''' \\ \\' '\\\\''\r\n\\n\"\"\" '",
    "source": b"def one(self):\n        return self.value\n\n\n" * 200 + "\u0416 \u4e00 \U0001f600".encode() * 30,
    "chance": bytes(random.Random(1).choices(range(256), k=50_000)),
}
wrong = 0
for name, blob in CASES.items():
    words, data = python_pack.shorter(blob)
    said = {}
    exec(f"WORDS = {python_pack.literal(words)}\nDATA = {python_pack.literal(data)}\n", said)
    back = said["DATA"].translate({0x4E00 + i: word for i, word in enumerate(said["WORDS"].split("\0"))}).encode("latin-1")
    good = back == blob and len(data) <= len(blob)
    wrong += not good
    print("as expected" if good else "WRONG", "-", name)
sys.exit(wrong > 0)
