"""Check the Python runtime inventory and Flutter lockfile against OSV."""
import argparse
import json
from pathlib import Path
from urllib.request import Request, urlopen

import yaml

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "backend/runtime-versions.txt"


def runtime():
    from importlib.metadata import distribution
    from packaging.requirements import Requirement
    from packaging.utils import canonicalize_name

    pending = "django djangorestframework django-cors-headers pillow numpy opencv-python-headless pandas scipy scikit-learn joblib torch torchvision waitress".split()
    pending.extend(["transformers", "safetensors", "huggingface-hub"])
    found = {}
    while pending:
        name = canonicalize_name(pending.pop())
        if name in found:
            continue
        dist = distribution(name)
        found[name] = dist.version.split("+")[0]
        for dependency in dist.requires or []:
            req = Requirement(dependency)
            if not req.marker or req.marker.evaluate():
                pending.append(req.name)
    return "".join(f"{name}=={found[name]}\n" for name in sorted(found))


def audit(queries):
    failed = False
    for start in range(0, len(queries), 50):
        batch = queries[start:start + 50]
        request = Request("https://api.osv.dev/v1/querybatch",
                          data=json.dumps({"queries": batch}).encode(),
                          headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=30) as response:
            results = json.load(response)["results"]
        for query, result in zip(batch, results, strict=True):
            if "error" in result or result.get("next_page_token"):
                raise ValueError("Incomplete response")
            for vuln in result.get("vulns", []):
                failed = True
                print(query["package"]["name"], query["version"], vuln["id"])
    print(f"Checked {len(queries)} package versions")
    return int(failed)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--installed", action="store_true")
    args = parser.parse_args()
    if args.refresh:
        SNAPSHOT.write_text(runtime(), encoding="utf8")
    versions = SNAPSHOT.read_text(encoding="utf8")
    if args.installed and runtime() != versions:
        raise ValueError("Refresh the runtime snapshot")
    packages = yaml.safe_load((ROOT / "flutter_app/pubspec.lock").read_text(encoding="utf8"))["packages"]
    pairs = [("PyPI", *line.split("==")) for line in versions.splitlines()]
    # Include Railway-only pins without requiring cloud SDKs in the local ML environment.
    for name in ("requirements-railway.txt", "requirements-bucket.txt"):
        for line in (ROOT / "backend" / name).read_text(encoding="utf8").splitlines():
            if "==" in line:
                pairs.append(("PyPI", *line.split("==")))
    pairs = list(dict.fromkeys(pairs))
    pairs.extend(("Pub", name, item["version"]) for name, item in packages.items()
                 if item["source"] == "hosted")
    if not any(ec == "Pub" for ec, _, _ in pairs) or not versions.strip():
        raise ValueError("Missing dependencies")
    return audit([{"package": {"ecosystem": ec, "name": name}, "version": version}
                  for ec, name, version in pairs])


if __name__ == "__main__":
    raise SystemExit(main())
