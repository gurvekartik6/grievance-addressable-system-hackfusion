"""Generate real registry-resolved dependency locks; never install or run the application."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PROFILES = {"production": ("ai",), "development": ("ai", "dev"), "semantic": ("ai", "dev", "semantic")}

def run(profile):
    if profile == "frontend":
        npm = shutil.which("npm")
        if not npm:
            raise RuntimeError("Node.js 22 and npm are required")
        frontend = ROOT / "frontend"
        # Resolve in a clean staging directory. Do not copy node_modules, local config or secrets.
        with tempfile.TemporaryDirectory() as directory:
            stage = Path(directory)
            for name in ("package.json", "package-lock.json", ".npmrc"):
                source = frontend / name
                if source.is_file():
                    shutil.copyfile(source, stage / name)
            subprocess.run([npm, "install", "--package-lock-only", "--ignore-scripts", "--no-audit", "--no-fund", "--fetch-retries=1", "--fetch-timeout=60000"], cwd=stage, check=True)
            data = json.loads((stage / "package-lock.json").read_text(encoding="utf-8"))
            manifest = json.loads((frontend / "package.json").read_text(encoding="utf-8"))
            root = data.get("packages", {}).get("", {})
            for group in ("dependencies", "devDependencies"):
                if root.get(group, {}) != manifest.get(group, {}):
                    raise RuntimeError("Resolved npm lock does not match manifest")
            if data.get("lockfileVersion") != 3 or len(data.get("packages", {})) < 2:
                raise RuntimeError("Incomplete npm lock")
            shutil.copyfile(stage / "package-lock.json", frontend / "package-lock.json")
        return
    uv = shutil.which("uv")
    if not uv:
        raise RuntimeError("Install uv before resolving Python dependencies")
    target = ROOT / "locks" / (profile + ".txt")
    target.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as directory:
        staged = Path(directory) / target.name
        if target.is_file():
            shutil.copyfile(target, staged)
        command = [uv, "pip", "compile", "pyproject.toml", "--python-version", "3.12",
                   "--python-platform", "x86_64-unknown-linux-gnu", "--output-file", str(staged)]
        for extra in PROFILES[profile]:
            command += ["--extra", extra]
        subprocess.run(command, cwd=ROOT, check=True)
        if not staged.is_file() or not staged.stat().st_size:
            raise RuntimeError("Resolver produced no constraints")
        staged.replace(target)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=["frontend", *PROFILES])
    run(parser.parse_args().profile)
