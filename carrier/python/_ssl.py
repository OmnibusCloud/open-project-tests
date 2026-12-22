"""What Python's own ssl.py asks of the compiled _ssl: its numbers, and contexts that can be made, set and asked. Nothing connects: there is no network here.
NUMBERS and DEFAULTS are put in before this runs; they are read from the _ssl of the Python that packs the test."""
import os

globals().update({name: tuple(value) if isinstance(value, list) else value for name, value in NUMBERS.items()})
PURPOSES = ((129, "serverAuth", "TLS Web Server Authentication", "1.3.6.1.5.5.7.3.1"), (130, "clientAuth", "TLS Web Client Authentication", "1.3.6.1.5.5.7.3.2"))


class SSLError(OSError):
    def __str__(self):
        return self.strerror if isinstance(self.strerror, str) else super().__str__()


class SSLZeroReturnError(SSLError):
    pass


class SSLWantReadError(SSLError):
    pass


class SSLWantWriteError(SSLError):
    pass


class SSLSyscallError(SSLError):
    pass


class SSLEOFError(SSLError):
    pass


class SSLCertVerificationError(SSLError, ValueError):
    pass


class SSLSession:
    pass


class Certificate:
    pass


class _SSLSocket:
    pass


class MemoryBIO:
    def __init__(self):
        self._held, self.eof = bytearray(), False

    @property
    def pending(self):
        return len(self._held)

    def read(self, size=-1):
        size = len(self._held) if size < 0 else size
        made = bytes(self._held[:size])
        del self._held[:size]
        return made

    def write(self, data):
        self._held += data
        return len(data)

    def write_eof(self):
        self.eof = True


def _kept(name):
    return property(lambda self: self._set[name], lambda self, value: self._set.__setitem__(name, value))


class _SSLContext:
    def __new__(cls, protocol):
        self = super().__new__(cls)
        client = protocol == NUMBERS["PROTOCOL_TLS_CLIENT"]
        self._set = dict(DEFAULTS, protocol=protocol, verify_mode=NUMBERS["CERT_REQUIRED"] if client else NUMBERS["CERT_NONE"], check_hostname=client)
        return self

    protocol = property(lambda self: self._set["protocol"])
    security_level = property(lambda self: self._set["security_level"])

    @property
    def check_hostname(self):
        return self._set["check_hostname"]

    @check_hostname.setter
    def check_hostname(self, value):
        self._set["check_hostname"] = bool(value)
        if value and self._set["verify_mode"] == NUMBERS["CERT_NONE"]:
            self._set["verify_mode"] = NUMBERS["CERT_REQUIRED"]

    @property
    def verify_mode(self):
        return self._set["verify_mode"]

    @verify_mode.setter
    def verify_mode(self, value):
        if value == NUMBERS["CERT_NONE"] and self._set["check_hostname"]:
            raise ValueError("Cannot set verify_mode to CERT_NONE when check_hostname is enabled.")
        self._set["verify_mode"] = int(value)

    def set_ciphers(self, ciphers, /):
        if not isinstance(ciphers, str):
            raise TypeError("a str is expected")

    def get_ciphers(self):
        return []

    def set_ecdh_curve(self, name, /):
        pass

    def load_dh_params(self, path, /):
        open(path, "rb").close()

    def set_default_verify_paths(self):
        pass

    def load_verify_locations(self, cafile=None, capath=None, cadata=None):
        if cafile is capath is cadata is None:
            raise TypeError("cafile, capath and cadata cannot be all omitted")
        if cafile is not None:
            open(cafile, "rb").close()

    def load_cert_chain(self, certfile, keyfile=None, password=None):
        for path in (certfile, keyfile):
            if path is not None:
                open(path, "rb").close()

    def cert_store_stats(self):
        return {"x509": 0, "crl": 0, "x509_ca": 0}

    def get_ca_certs(self, binary_form=False):
        return []

    def session_stats(self):
        return dict.fromkeys(("number", "connect", "connect_good", "connect_renegotiate", "accept", "accept_good", "accept_renegotiate", "hits", "misses", "timeouts", "cache_full"), 0)

    def _set_alpn_protocols(self, protocols, /):
        pass

    def _wrap_socket(self, *given, **named):
        raise SSLError(1, "nothing connects in the sandbox")

    _wrap_bio = _wrap_socket


for _name in ("options", "verify_flags", "minimum_version", "maximum_version", "post_handshake_auth", "num_tickets", "keylog_filename", "sni_callback", "_host_flags", "_msg_callback"):
    setattr(_SSLContext, _name, _kept(_name))


def txt2obj(txt, name=False):
    for entry in PURPOSES:
        if txt == entry[3] or name and txt in entry[1:3]:
            return entry
    raise ValueError(f"unknown object {txt[:100]!r}")


def nid2obj(nid, /):
    for entry in PURPOSES:
        if nid == entry[0]:
            return entry
    raise ValueError(f"unknown NID {nid}")


def RAND_status():
    return True


def RAND_add(string, entropy, /):
    pass


def RAND_bytes(n, /):
    return os.urandom(n)


def get_default_verify_paths():
    return "SSL_CERT_FILE", "/usr/lib/ssl/cert.pem", "SSL_CERT_DIR", "/usr/lib/ssl/certs"
