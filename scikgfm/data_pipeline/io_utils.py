"""Download / extract helpers (curl-backed for robust redirects + resume)."""
from __future__ import annotations

import os
import subprocess
import tarfile
import zipfile


def download(url: str, dest: str, overwrite: bool = False) -> str:
    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    if os.path.exists(dest) and os.path.getsize(dest) > 0 and not overwrite:
        print(f"[skip] {os.path.basename(dest)} exists ({os.path.getsize(dest)/1e6:.1f} MB)")
        return dest
    print(f"[get ] {url}")
    tmp = dest + ".part"
    subprocess.run(
        ["curl", "-L", "--fail", "--retry", "3", "--retry-delay", "2",
         "-A", "Mozilla/5.0 (research data pipeline)", "-o", tmp, url],
        check=True,
    )
    os.replace(tmp, dest)
    print(f"[done] {os.path.basename(dest)} ({os.path.getsize(dest)/1e6:.1f} MB)")
    return dest


def git_clone(url: str, dest: str) -> str:
    """Shallow-clone a public repository into `dest` unless it is already there."""
    if os.path.isdir(dest) and os.listdir(dest):
        print(f"[skip] {os.path.basename(dest)} exists")
        return dest
    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    print(f"[git ] {url}")
    subprocess.run(["git", "clone", "--depth", "1", url, dest], check=True)
    return dest

def extract(path: str, dest_dir: str) -> str:
    os.makedirs(dest_dir, exist_ok=True)
    if path.endswith((".tar.gz", ".tgz", ".tar")):
        with tarfile.open(path) as t:
            t.extractall(dest_dir)
    elif path.endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            z.extractall(dest_dir)
    else:
        raise ValueError(f"don't know how to extract {path}")
    print(f"[unz ] {os.path.basename(path)} -> {dest_dir}")
    return dest_dir
