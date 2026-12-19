"""Make the signed manifest readable by streaming JAR verifiers too."""
import hashlib
from pathlib import Path
import sys
from zipfile import ZipFile


def reorder(path):
    output = path.with_name("pharmasafe-verified.aab")
    manifest = "META-INF/MANIFEST.MF"
    with ZipFile(path) as original:
        names = original.namelist()
        if len(names) != len(set(names)) or manifest not in names:
            raise ValueError("Duplicate entries or missing signed manifest")
        first = [manifest] + [n for n in names if n.startswith("META-INF/") and n != manifest]
        digests = {}
        with ZipFile(output, "w") as target:
            for name in first + [n for n in names if n not in first]:
                data = original.read(name)
                digests[name] = hashlib.sha256(data).digest()
                target.writestr(original.getinfo(name), data)
    with ZipFile(output) as check:
        if digests != {n: hashlib.sha256(check.read(n)).digest() for n in check.namelist()}:
            raise ValueError("Bundle content mismatch")
    print(f"Verified identical contents for {len(digests)} entries")


if __name__ == "__main__":
    reorder(Path(sys.argv[1]))
