"""Durable, Blender-independent queue and worker orchestration."""
import json
import os
import re
import shutil
import struct
import time
import uuid
from pathlib import Path

STAGES = ("trellis", "scale", "ultra", "paint")
LABELS = dict(zip(STAGES, ("TRELLIS.2-4B", "RealScale", "UltraShape", "Hunyuan Paint")))
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
DEFAULT_ROOT = r"E:\AI\AIAssetStudio-Trellis" if os.name == "nt" else str(Path.home() / "AIAssetStudio-Trellis")
STAGE_FILE = {s: f"{i+1:02d}_{s}.glb" for i, s in enumerate(STAGES)}


class AddResult(int):
    """Number of added images plus counts of the paths that were skipped.

    The value is the added count as an ``int``, so callers that only use the
    return value as a number keep working.
    """

    def __new__(cls, added=0, duplicates=0, unsupported=0, missing=0):
        value = super().__new__(cls, added)
        value.added = added
        value.duplicates = duplicates
        value.unsupported = unsupported
        value.missing = missing
        return value

    def summary(self):
        """Return a short report without file paths."""
        text = f"Added {self.added} image(s)"
        skipped = []
        if self.duplicates:
            skipped.append(f"{self.duplicates} duplicate")
        if self.unsupported:
            skipped.append(f"{self.unsupported} unsupported")
        if self.missing:
            skipped.append(f"{self.missing} missing")
        if skipped:
            text += "; skipped " + ", ".join(skipped)
        return text + "."


def save_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        with temp.open("w", encoding="utf-8") as out:
            json.dump(value, out, indent=2, ensure_ascii=False, allow_nan=False)
            out.flush()
            os.fsync(out.fileno())
        os.replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink()


def read_json(path):
    with Path(path).open(encoding="utf-8") as stream:
        return json.load(stream)


def safe_name(name):
    name = re.sub(r"[^\w.-]+", "_", name, flags=re.UNICODE).strip(" ._")
    return (name or "Asset")[:80]


def is_glb(path):
    """Check the GLB 2 header and first JSON chunk bounds without reading the mesh."""
    try:
        with Path(path).open("rb") as f:
            header = f.read(20)  # 12-byte file header and 8-byte chunk header
            if len(header) != 20:
                return False
            magic, version, size, chunk_size, chunk_type = struct.unpack("<4sIII4s", header)
            return (magic == b"glTF" and version == 2 and size == os.fstat(f.fileno()).st_size and
                    chunk_type == b"JSON" and chunk_size % 4 == 0 and
                    0 < chunk_size <= size - len(header))
    except OSError:
        return False


def default_config():
    return {
        "schema": 1,
        "backends": {s: {"python": "", "adapter": "", "cwd": "", "settings": {},
                         "mode": "persistent"} for s in STAGES},
        "defaults": {"texture_views": 1, "quality": "balanced"}
    }


class Queue:
    def __init__(self, root):
        self.root = Path(root).expanduser().resolve()
        self.path = self.root / "queue.json"
        self.config_path = self.root / "backends.json"
        self.root.mkdir(parents=True, exist_ok=True)
        if not self.config_path.exists():
            save_json(self.config_path, default_config())
        self.data = read_json(self.path) if self.path.exists() else {"schema": 1, "jobs": []}
        if any("trellis" not in j["stages"] for j in self.jobs): raise ValueError("Select a new TRELLIS workspace. Legacy SAM queue preserved.")
        if self.data.get("schema") != 1:
            raise ValueError("Incompatible queue schema.")

    @property
    def jobs(self):
        return self.data["jobs"]

    def job_counts(self, stages):
        """Return completed and failed job counts for the selected pipeline."""
        completed = failed = 0
        for job in self.jobs:
            records = job["stages"]
            if any(records[s]["state"] == "failed" for s in stages):
                failed += 1
            elif records[stages[-1]]["state"] == "done":
                completed += 1
        return completed, failed

    def save(self):
        save_json(self.path, self.data)

    def add(self, paths, quality="balanced", views=1):
        existing = {os.path.normcase(j["source"]) for j in self.jobs}
        added = duplicates = unsupported = missing = 0
        for p in paths:
            p = Path(p).expanduser().resolve()
            key = os.path.normcase(str(p))
            if not p.exists():
                missing += 1
                continue
            if not p.is_file() or p.suffix.lower() not in IMAGE_EXTENSIONS:
                unsupported += 1
                continue
            if key in existing:
                duplicates += 1
                continue
            uid = uuid.uuid4().hex[:12]
            reference = self.root / "assets" / (safe_name(p.stem) + "_" + uid) / ("reference" + p.suffix.lower())
            reference.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, reference)
            self.jobs.append({
                "reference": str(reference), "id": uid, "name": safe_name(p.stem), "source": str(p),
                "options": {"quality": quality, "texture_views": views},
                "stages": {s: {"state": "pending"} for s in STAGES},
                "dimensions": None, "created": time.time()
            })
            existing.add(key)
            added += 1
        self.save()
        return AddResult(added, duplicates, unsupported, missing)

    def job_dir(self, job):
        return self.root / "assets" / (job["name"] + "_" + job["id"])

    def checkpoint(self, job, stage):
        return self.job_dir(job) / STAGE_FILE[stage]

    def eligible(self, stage):
        index = STAGES.index(stage)
        return [j for j in self.jobs
                if j["stages"][stage]["state"] == "pending"
                and all(j["stages"][s]["state"] == "done" for s in STAGES[:index])]

    def validate_checkpoints(self):
        """Invalid or missing completed outputs invalidate every downstream stage."""
        changed = False
        for j in self.jobs:
            invalid = False
            for s in STAGES:
                r = j["stages"][s]
                invalid = invalid or (r["state"] == "done" and not is_glb(self.checkpoint(j, s)))
                if invalid or r["state"] == "running":
                    j["stages"][s] = {"state": "pending"}
                    changed = True
                if invalid and s == "scale":
                    j["dimensions"] = None
        if changed:
            self.save()

    def retry(self, job=None):
        for j in ([job] if job else self.jobs):
            for s in STAGES:
                if j["stages"][s]["state"] in {"failed", "running"}:
                    j["stages"][s] = {"state": "pending"}
        self.save()

    def task(self, job, stage, raw):
        index = STAGES.index(stage)
        return {"id": job["id"], "stage": stage, "name": job["name"],
                "image": job.get("reference", job["source"]), "input_mesh": str(self.checkpoint(job, STAGES[index-1])) if index else None,
                "output_mesh": str(raw), "dimensions_m": job["dimensions"],
                "options": job["options"]}

    def validate_backends(self, stages=STAGES):
        config = read_json(self.config_path)
        errors = []
        for s in stages:
            if not any(j["stages"][s]["state"] in ("pending", "running") for j in self.jobs):
                continue
            cfg = config.get("backends", {}).get(s, {})
            for key in ("python", "adapter"):
                p = os.path.expandvars(os.path.expanduser(str(cfg.get(key, ""))))
                if not p or not Path(p).is_file():
                    errors.append(f"{LABELS[s]}: set a valid {key} path in backends.json")
                else:
                    cfg[key] = str(Path(p).resolve())
            if cfg.get("cwd"):
                p = Path(os.path.expandvars(os.path.expanduser(str(cfg["cwd"]))))
                if not p.is_dir():
                    errors.append(f"{LABELS[s]}: invalid working directory")
                cfg["cwd"] = str(p.resolve())
            if cfg.get("mode", "persistent") != "persistent":
                errors.append(f"{LABELS[s]}: unsupported worker mode")
            if not isinstance(cfg.get("settings", {}), dict):
                errors.append(f"{LABELS[s]}: settings must be a JSON object")
        if errors:
            raise ValueError("\n".join(errors))
        return config
