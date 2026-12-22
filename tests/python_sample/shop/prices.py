import os
import random
import threading
import time

try:
    import numpy
except ImportError:
    numpy = None


def total(prices, off=0):
    return sum(p for p in prices if p > 0) * (100 - off) / 100


def plain(x):
    return x


def outer(x):
    def inner(y):
        if y:
            return 1
        return 2
    return inner(x)


def now():
    return time.time()


def drawn():
    return random.random()


def in_a_thread(work):
    thread = threading.Thread(target=work)
    thread.start()
    thread.join()


def saved(path, text):
    with open(path, "w") as f:
        f.write(text)


def there(path):
    return os.path.exists(path)
