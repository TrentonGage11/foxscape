"""Signs an update file (MAR) and checks the signature.

Usage: python3 sign_update.py KEY_PEM CERT_DER IN.mar OUT.mar
       python3 sign_update.py --check CERT_DER FILE.mar
FoxScape only installs updates that match the certificate it was built with.
Format: https://wiki.mozilla.org/Software_Update:MAR
"""
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

RSA_SHA384 = 2
SIZE = 512  # bytes of an RSA 4096 signature


def openssl(*args, data=None):
    return subprocess.run(["openssl", *args], input=data, check=True, capture_output=True).stdout


def split(data):
    """Returns the signatures and the place where the rest of the file begins."""
    if data[:4] != b"MAR1":
        sys.exit("not an update file")
    count = struct.unpack(">I", data[16:20])[0]
    place, found = 20, []
    for _ in range(count):
        kind, size = struct.unpack(">II", data[place:place + 8])
        found.append((kind, data[place + 8:place + 8 + size]))
        place += 8 + size
    return found, place


def signed_part(data):
    """Everything except the signatures themselves."""
    found, rest = split(data)
    place, parts = 20, [data[:20]]
    for _, signature in found:
        parts.append(data[place:place + 8])
        place += 8 + len(signature)
    return b"".join(parts) + data[rest:]


def add_room(data):
    """Makes room for one signature and moves the file positions behind it."""
    found, rest = split(data)
    if found:
        sys.exit("this file is signed already")
    move = 8 + SIZE
    index = struct.unpack(">I", data[4:8])[0]
    length = struct.unpack(">I", data[index:index + 4])[0]
    if index + 4 + length != len(data):
        sys.exit("the list of files is damaged")
    entries, place = bytearray(data[index + 4:]), 0
    while place < len(entries):
        offset = struct.unpack(">I", entries[place:place + 4])[0]
        entries[place:place + 4] = struct.pack(">I", offset + move)
        place = entries.index(0, place + 12) + 1
    head = b"MAR1" + struct.pack(">IQI", index + move, len(data) + move, 1) + struct.pack(">II", RSA_SHA384, SIZE)
    return head + bytes(SIZE) + data[rest:index + 4] + bytes(entries)


def check(cert, data):
    found, _ = split(data)
    if [(kind, len(signature)) for kind, signature in found] != [(RSA_SHA384, SIZE)]:
        sys.exit("expected exactly one RSA 4096 signature with SHA-384")
    if struct.unpack(">Q", data[8:16])[0] != len(data):
        sys.exit("wrong file size inside the update file")
    with tempfile.TemporaryDirectory() as folder:
        public, signature = Path(folder, "public.pem"), Path(folder, "signature")
        public.write_bytes(openssl("x509", "-inform", "DER", "-in", cert, "-noout", "-pubkey"))
        signature.write_bytes(found[0][1])
        done = subprocess.run(["openssl", "dgst", "-sha384", "-verify", str(public), "-signature", str(signature)],
                              input=signed_part(data), capture_output=True)
    if done.returncode:
        sys.exit("the signature does not match the certificate")


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--check":
        check(sys.argv[2], Path(sys.argv[3]).read_bytes())
        print("signature is right")
    elif len(sys.argv) == 5:
        key, cert, source, target = sys.argv[1:]
        data = add_room(Path(source).read_bytes())
        signature = openssl("dgst", "-sha384", "-sign", key, data=signed_part(data))
        if len(signature) != SIZE:
            sys.exit("the key must be RSA 4096")
        data = data[:28] + signature + data[28 + SIZE:]
        check(cert, data)
        Path(target).write_bytes(data)
        print(f"{target}: signed, {len(data)} bytes")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
