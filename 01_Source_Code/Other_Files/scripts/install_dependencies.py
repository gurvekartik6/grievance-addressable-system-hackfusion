"""Single backend dependency installation entry point, without executing application tests."""
import argparse
import platform
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PROFILES = {"production": "ai", "development": "ai,dev", "semantic": "ai,dev,semantic"}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=PROFILES, default="production")
    parser.add_argument("--editable", action="store_true")
    parser.add_argument("--require-lock", action="store_true", help="Fail instead of installing without target constraints")
    args = parser.parse_args()
    lock = ROOT / "locks" / (args.profile + ".txt")
    supported = sys.version_info[:2] == (3, 12) and sys.platform.startswith("linux") and platform.machine().lower() in ("x86_64", "amd64")
    command = [sys.executable, "-m", "pip", "install"]
    if supported and lock.is_file():
        command += ["--constraint", str(lock)]
    elif args.require_lock:
        parser.error("Matching Python 3.12 Linux x86_64 constraints required")
    else:
        print("WARNING: matching dependency constraints unavailable; using manifest ranges (not a locked install).", file=sys.stderr)
    if args.editable:
        command.append("-e")
    command.append(".[" + PROFILES[args.profile] + "]")
    subprocess.run(command, cwd=ROOT, check=True)

if __name__ == "__main__":
    main()
