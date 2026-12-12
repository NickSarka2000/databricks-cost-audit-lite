"""Build dist/run_cost_audit_standalone.py: one Databricks notebook with the package embedded.

Useful where you can't deploy the bundle (e.g. Free Edition, or a quick try): import the file
via Workspace > Import and run it on serverless.
"""
import base64
import io
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
pkg = ROOT / "src" / "cost_audit"
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
    for p in sorted(pkg.rglob("*")):
        if p.is_file() and p.suffix in {".py", ".sql"} and "__pycache__" not in p.parts:
            z.write(p, p.relative_to(pkg.parent).as_posix())
b64 = base64.b64encode(buf.getvalue()).decode()
lines = "\n".join(b64[i:i + 100] for i in range(0, len(b64), 100))

nb = (ROOT / "notebooks" / "run_cost_audit.py").read_text()
loader = f'''import base64, io, os, sys, tempfile, zipfile

# Standalone build: the cost_audit package is embedded below, so no other files are needed.
_PKG_ZIP = """
{lines}
"""
_pkg_dir = os.path.join(tempfile.gettempdir(), "cost_audit_standalone")
zipfile.ZipFile(io.BytesIO(base64.b64decode("".join(_PKG_ZIP.split())))).extractall(_pkg_dir)
sys.path.insert(0, _pkg_dir)
for _m in [m for m in sys.modules if m == "cost_audit" or m.startswith("cost_audit.")]:
    del sys.modules[_m]
'''
pattern = re.compile(r"import os\nimport sys\n\n# The bundle syncs.*?\nsys\.path\.insert\([^\n]*\n", re.S)
assert pattern.search(nb), "notebook import block not found"
out = pattern.sub(lambda m: loader, nb, count=1)
dist = ROOT / "dist"
dist.mkdir(exist_ok=True)
(dist / "run_cost_audit_standalone.py").write_text(out)
print(dist / "run_cost_audit_standalone.py", len(out))
