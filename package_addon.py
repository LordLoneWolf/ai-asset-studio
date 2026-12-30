from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parent
src = root / "ai_asset_studio"
manifest = (src / "blender_manifest.toml").read_text(encoding="utf-8")
version = re.search(r'^version\s*=\s*"([0-9]+\.[0-9]+\.[0-9]+)"', manifest, re.MULTILINE)
if not version:
    raise ValueError("Expected a numeric Blender extension version")
with ZipFile(root / f"ai_asset_studio-{version.group(1)}.zip", "w", ZIP_DEFLATED) as out:
    for p in sorted(src.rglob("*")):
        if p.is_file() and p.suffix in {".py", ".toml"}:
            if p.suffix == ".py":
                compile(p.read_bytes(), str(p), "exec")
            out.write(p, p.relative_to(src).as_posix())
    out.write(root / "LICENSE", "LICENSE")
    out.write(root / "README.md", "README.md")
    out.write(root / "THIRD_PARTY.md", "THIRD_PARTY.md")
