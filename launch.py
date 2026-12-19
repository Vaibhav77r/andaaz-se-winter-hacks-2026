"""Bootstrap a local app from the download or a source checkout."""

from __future__ import annotations
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import venv
import webbrowser

ROOT = Path(__file__).resolve().parent
API = ROOT / "backend"
WEB = ROOT / "frontend"
ENV = API / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(*cmd, cwd=API):
    subprocess.run([str(c) for c in cmd], cwd=cwd, check=True)


def open_when_ready(url):
    for _ in range(90):
        try:
            with urllib.request.urlopen(url + "/api/health", timeout=1) as res:
                if res.status == 200:
                    webbrowser.open(url + "/studio")
                    return
        except OSError:
            time.sleep(1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument(
        "--skip-models",
        action="store_true",
        help="Use the supplied example with its captions and frame labels if no models are present.",
    )
    parser.add_argument("--models-only", action="store_true")
    parser.add_argument("--rebuild", action="store_true")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 12):
        print(
            "Please run this launcher with 64-bit Python 3.12. On Windows use py -3.12 launch.py"
        )
        return 1
    if not PYTHON.is_file():
        print("Creating a project-only Python environment...", flush=True)
        venv.EnvBuilder(with_pip=True).create(ENV)
    marker = ENV / "andaaz-installed.txt"
    digest = hashlib.sha256((API / "requirements.txt").read_bytes()).hexdigest()
    if not marker.exists() or marker.read_text() != digest:
        run(
            PYTHON,
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "-r",
            "requirements.txt",
        )
        marker.write_text(digest)
    if args.models_only or not args.skip_models:
        print("Checking local models. The first download is about 165 MB.", flush=True)
        try:
            run(PYTHON, "model_setup.py")
        except subprocess.CalledProcessError:
            if args.models_only:
                raise
            print(
                "Model check failed. The supplied video can still use its labeled storyboard. Retry with Install-Models.bat.",
                flush=True,
            )
    if args.models_only:
        return 0
    if args.rebuild or not (WEB / "dist" / "index.html").exists():
        npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
        if not npm:
            print(
                "A source checkout needs Node.js and npm for the frontend build. The release ZIP has the interface built in."
            )
            return 1
        run(npm, "ci", "--no-fund", "--no-audit", cwd=WEB)
        run(npm, "run", "build", cwd=WEB)
    base = f"http://127.0.0.1:{args.port}"
    print(f"Opening {base}/studio  |  Press Ctrl+C to stop.", flush=True)
    if not args.no_browser:
        threading.Thread(target=open_when_ready, args=(base,), daemon=True).start()
    run(
        PYTHON,
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        args.port,
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        pass
    except subprocess.CalledProcessError as exc:
        print(
            f"Could not complete setup or start. See the error above (exit {exc.returncode})."
        )
        sys.exit(exc.returncode)
