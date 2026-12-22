"""The names of the compiled _socket that the sandbox's lacks: this runs inside that module and adds only what is not there. No name is known here but the machine's own.
NUMBERS is put in before this runs; it is read from the _socket of the Python that packs the test."""
import ipaddress as _ipaddress

for _name, _value in NUMBERS.items():
    globals().setdefault(_name, _value)
if "gaierror" not in globals():
    class gaierror(OSError):
        pass
if "herror" not in globals():
    class herror(OSError):
        pass


def _address(host):
    host = host.decode() if isinstance(host, bytes) else host
    try:
        return _ipaddress.ip_address(host)
    except ValueError:
        return None


def _getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    found = _address("127.0.0.1" if host in (None, "", "localhost") else host)
    if found is None or family not in (0, AF_INET if found.version == 4 else AF_INET6):
        raise gaierror(-2, "Name or service not known")
    where = (str(found), int(port or 0)) + ((0, 0) if found.version == 6 else ())
    return [(AF_INET if found.version == 4 else AF_INET6, type or SOCK_STREAM, proto or 6, "", where)]


def _gethostbyname(name):
    return _getaddrinfo(name, 0, AF_INET)[0][4][0]


def _inet_pton(family, text):
    found = _address(text)
    if found is None or (family == AF_INET) != (found.version == 4):
        raise OSError("illegal IP address string passed to inet_pton")
    return found.packed


def _inet_ntop(family, packed):
    if len(packed) != (4 if family == AF_INET else 16):
        raise ValueError("invalid length of packed IP address string")
    return str(_ipaddress.ip_address(bytes(packed)))


def _refused(*given, **named):
    raise OSError(1, "there is no network in the sandbox")


for _name, _does in dict(getaddrinfo=_getaddrinfo, gethostbyname=_gethostbyname, gethostbyname_ex=lambda name: (name, [], [_gethostbyname(name)]), gethostname=lambda: "localhost",
                         gethostbyaddr=_refused, getnameinfo=_refused, getservbyname=_refused, getservbyport=_refused, getprotobyname=_refused, if_nameindex=lambda: [], if_nametoindex=_refused,
                         inet_pton=_inet_pton, inet_ntop=_inet_ntop, inet_aton=lambda text: _inet_pton(AF_INET, text), inet_ntoa=lambda packed: _inet_ntop(AF_INET, packed),
                         ntohs=lambda x: x >> 8 & 255 | (x & 255) << 8, htons=lambda x: x >> 8 & 255 | (x & 255) << 8,
                         ntohl=lambda x: int.from_bytes(x.to_bytes(4, "little"), "big"), htonl=lambda x: int.from_bytes(x.to_bytes(4, "little"), "big")).items():
    globals().setdefault(_name, _does)
del NUMBERS   # "from _socket import *" would take it
