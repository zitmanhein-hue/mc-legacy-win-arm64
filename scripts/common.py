"""Shared helpers for mc-legacy-win-arm64 scripts. Uses the standard library only."""

import hashlib
import json
import os
import struct
import sys
import time
import urllib.error
import urllib.request

PE_MACHINES = {
    0x014C: "x86",
    0x01C4: "arm",
    0x8664: "x86-64",
    0xAA64: "arm64",
}
ARM64 = 0xAA64

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def repo_path(*parts):
    return os.path.join(ROOT, *parts)


def read_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def write_json(path, data):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def sha1_bytes(data):
    return hashlib.sha1(data).hexdigest()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha1_file(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url, dest=None, retries=4, timeout=120):
    """Download url. Return bytes when dest is None, else the file path."""
    last = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "mc-legacy-win-arm64"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if dest is None:
                    return resp.read()
                os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
                tmp = dest + ".part"
                with open(tmp, "wb") as f:
                    while True:
                        chunk = resp.read(1 << 20)
                        if not chunk:
                            break
                        f.write(chunk)
                os.replace(tmp, dest)
                return dest
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:
            last = exc
            if attempt < retries:
                time.sleep(2 * attempt)
    raise RuntimeError("Download failed: %s (%s)" % (url, last))


def url_exists(url, timeout=30):
    for method in ("HEAD", "GET"):
        try:
            req = urllib.request.Request(
                url, method=method, headers={"User-Agent": "mc-legacy-win-arm64"}
            )
            with urllib.request.urlopen(req, timeout=timeout):
                return True
        except urllib.error.HTTPError as exc:
            if exc.code < 400:
                return True
            if exc.code not in (403, 405, 501):
                return False
        except (urllib.error.URLError, TimeoutError, OSError):
            return False
    return False


def pe_machine(data):
    """Return the COFF machine value of a PE image (exe or dll)."""
    if len(data) < 0x40 or data[:2] != b"MZ":
        raise ValueError("Not a PE file (missing MZ header)")
    pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe_offset : pe_offset + 4] != b"PE\0\0":
        raise ValueError("Not a PE file (missing PE signature)")
    return struct.unpack_from("<H", data, pe_offset + 4)[0]


def machine_name(machine):
    return PE_MACHINES.get(machine, "unknown(0x%04x)" % machine)


def fail(message):
    print("FAIL: " + message, file=sys.stderr)
    raise SystemExit(1)
