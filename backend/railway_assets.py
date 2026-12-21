"""Upload the reviewed inference inventory once, or hydrate it from a private bucket."""
import argparse
import hashlib
import io
import json
import os
import tempfile
from contextlib import closing
from getpass import getpass
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
FILES = json.loads(Path(__file__).with_name("railway_models.json").read_bytes())
CANDIDATE = "artifacts/mode2_convnext_tiny_v4/candidate.json"


def bucket(upload=False):
    import boto3
    from botocore.config import Config

    def get(key, hidden=False):
        value = os.environ.get("MODEL_" + key, "").strip()
        if not value and upload:
            value = (getpass if hidden else input)(f"Bucket {key}: ").strip()
        if not value:
            raise ValueError("Missing bucket configuration")
        return value

    endpoint = get("ENDPOINT").rstrip("/")
    url = urlsplit(endpoint)
    if (url.scheme != "https" or not url.hostname or url.username or url.password
            or url.path or url.query or url.fragment or url.port):
        raise ValueError("Expected the HTTPS bucket endpoint")
    style = os.environ.get("MODEL_ADDRESSING_STYLE", "virtual")
    if style not in {"path", "virtual"}:
        raise ValueError("Unknown bucket addressing style")
    client = boto3.client(
        "s3", endpoint_url=endpoint, region_name=get("REGION"),
        aws_access_key_id=get("ACCESS_KEY_ID", True),
        aws_secret_access_key=get("SECRET_ACCESS_KEY", True),
        config=Config(signature_version="s3v4", s3={"addressing_style": style},
                      connect_timeout=8, read_timeout=90, retries={"max_attempts": 3},
                      request_checksum_calculation="when_required"),
    )
    return client, get("BUCKET")


def object_key(info):
    return "pharmasafe/sha256/" + info["sha256"]


def local_source(key):
    if key.startswith("torch/"):
        home = Path(os.environ.get("TORCH_HOME", Path.home() / ".cache/torch"))
        return (home / key.removeprefix("torch/")).open("rb")
    path = ROOT / key
    if key == CANDIDATE:
        return io.BytesIO(path.read_bytes().replace(b"\r\n", b"\n"))
    return path.open("rb")


def check_local():
    for key, info in FILES.items():
        with local_source(key) as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
            if digest != info["sha256"] or stream.seek(0, 2) != info["size"]:
                raise ValueError(f"Unapproved local file: {key}")
    print(f"Verified {len(FILES)} assets ({sum(i['size'] for i in FILES.values()):,} bytes).")


def upload_models():
    check_local()
    client, name = bucket(upload=True)
    for key, info in FILES.items():
        with local_source(key) as stream:
            client.put_object(Bucket=name, Key=object_key(info), Body=stream, ContentLength=info["size"])
        print(f"Uploaded {key}", flush=True)


def hydrate(client, name, root=ROOT):
    for key, info in FILES.items():
        path = root / key
        if not path.resolve().is_relative_to(root.resolve()):
            raise ValueError("Invalid model destination")
        if path.is_file() and path.stat().st_size == info["size"]:
            with path.open("rb") as existing:
                if hashlib.file_digest(existing, "sha256").hexdigest() == info["sha256"]:
                    continue

        path.parent.mkdir(parents=True, exist_ok=True)
        response = client.get_object(Bucket=name, Key=object_key(info))
        with closing(response["Body"]) as body:
            expected = info["size"]
            if response["ContentLength"] != expected:
                raise ValueError(f"Unexpected size for {key}")
            digest = hashlib.sha256()
            target = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
            temp = Path(target.name)
            try:
                with target:
                    while chunk := body.read(1024 * 1024):
                        expected -= len(chunk)
                        if expected < 0:
                            raise ValueError("Object larger than declared")
                        digest.update(chunk)
                        target.write(chunk)
                    if expected or digest.hexdigest() != info["sha256"]:
                        raise ValueError(f"Invalid object: {key}")
                temp.replace(path)
            finally:
                temp.unlink(missing_ok=True)
    print("Private model inventory verified.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["check", "upload"])
    if parser.parse_args().action == "check":
        check_local()
    else:
        upload_models()
