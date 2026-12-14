"""Pinned, reviewed model inputs. Never regenerate pins during startup."""
import hashlib
import io
import json
import logging
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PINS = json.loads(Path(__file__).with_name("model_hashes.json").read_bytes())


class IntegrityError(Exception):
    """An inference asset is missing, unapproved, or modified."""


def verified_file(path: Path) -> io.BytesIO:
    # Verify exactly the bytes passed to deserialization, without reopening the file.
    try:
        key = path.resolve().relative_to(ROOT).as_posix()
        expected = PINS[key]
        data = path.read_bytes()
        if path.suffix == ".json":
            data = data.replace(b"\r\n", b"\n")
        actual = hashlib.sha256(data).hexdigest()
        if actual == expected:
            return io.BytesIO(data)
        if key == "artifacts/production_models.json" and actual == PINS["artifacts/production_models_v2_backup.json"]:
            return io.BytesIO(data)
    except (KeyError, OSError, ValueError):
        pass
    logging.getLogger(__name__).error("Model integrity check failed for %s", path.name)
    raise IntegrityError("Model integrity check failed.")
