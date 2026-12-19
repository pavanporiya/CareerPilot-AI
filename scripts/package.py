"""Package a built release, explicitly excluding data, key files and installed packages."""

import re
import sys
import json
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
target = Path(sys.argv[1]).resolve()
assert target.suffix.lower() == ".zip"
target.parent.mkdir(exist_ok=True, parents=True)
files = set()
for d in [
    "backend",
    "migrations",
    "infrastructure",
    "docs",
    "scripts",
    "frontend/app",
    "frontend/components",
    "frontend/.next/static",
]:
    for f in (root / d).rglob("*"):
        if (
            f.is_file()
            and not f.is_symlink()
            and not any(x in f.parts for x in ["__pycache__", ".pytest_cache", "node_modules"])
            and f.suffix not in (".pyc", ".log", ".db", ".pem", ".key", ".env", ".tsbuildinfo")
        ):
            files.add(f.relative_to(root).as_posix())
for f in [
    "README.md",
    "Start-CareerPilot.cmd",
    ".env.example",
    ".gitignore",
    ".dockerignore",
    "alembic.ini",
    "docker-compose.yml",
    "frontend/.npmrc",
    "frontend/package.json",
    "frontend/next-env.d.ts",
    "frontend/tsconfig.json",
    "frontend/postcss.config.mjs",
    "frontend/next.config.mjs",
    "frontend/tailwind.config.js",
    "frontend/.next/server/app/index.html",
]:
    assert (root / f).exists(), f
    files.add(f)
if (root / "frontend/package-lock.json").exists():
    files.add("frontend/package-lock.json")
keys = [
    (root / ".local" / name).read_bytes().strip()
    for name in ["LOCAL_KEY", "DATA_KEY"]
    if (root / ".local" / name).is_file()
]
with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as out:
    for f in sorted(files):
        assert not any(k in f.split("/") for k in [".env", ".venv", ".local", ".git"])
        raw = (root / f).read_bytes()
        if f.endswith(".cmd"):
            raw = raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        assert all(k not in raw for k in keys if k), f
        out.writestr("careerpilot-ai/" + f, raw)
with zipfile.ZipFile(target) as z:
    assert not z.testzip()
    names = set(z.namelist())
    main = z.read("careerpilot-ai/frontend/.next/server/app/index.html").decode()
    refs = re.findall(r'(?:src|href)="(/_next/static/[^"]+)"', main)
    assert refs and all(
        "careerpilot-ai/frontend/.next/static/" + path.split("/static/")[1] in names for path in refs
    )
    assert len(json.loads(z.read("careerpilot-ai/docs/openapi.json"))["paths"]) >= 20
    assert z.read("careerpilot-ai/infrastructure/schema.sql").count(b"CREATE TABLE") >= 35
    for n in names:
        if n.endswith(".py"):
            compile(z.read(n), n, "exec")
    print("Verified", len(names), "files,", len(refs), "assets and", target.stat().st_size, "bytes")
