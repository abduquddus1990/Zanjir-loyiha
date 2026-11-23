import os
import sys
import tarfile
import fnmatch

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_DIR = r"C:\Zanjir-loyiha"
DEPLOY_DIR = r"C:\Zanjir-loyiha\deploy"

EXCLUDES = [
    "*.pyc", "__pycache__", ".git*", "venv", ".idea", ".vscode", "*.log",
    "output/clean_football*", "downloads/clean_football*",
    "data/yt_profile*", "data/retro_photos*", "deploy/zanjir_bundle*.tar.gz",
    "deploy/bundle_*.tar.gz"
]

def matches_any(rel_path, patterns):
    norm = rel_path.replace("\\", "/")
    base = os.path.basename(norm)
    for p in patterns:
        if fnmatch.fnmatch(norm, p) or fnmatch.fnmatch(base, p):
            return True
        if p.endswith("*") and p[:-1] in norm:
            return True
    return False

def create_bundle(name, filter_func):
    tar_path = os.path.join(DEPLOY_DIR, name)
    print(f"Packaging {name} ...")
    count = 0
    with tarfile.open(tar_path, "w:gz") as tar:
        for root, dirs, files in os.walk(PROJECT_DIR):
            for file in files:
                full = os.path.join(root, file)
                rel = os.path.relpath(full, PROJECT_DIR)
                if matches_any(rel, EXCLUDES):
                    continue
                if filter_func(rel):
                    tar.add(full, arcname=rel)
                    count += 1
    size_mb = os.path.getsize(tar_path) / (1024 * 1024)
    print(f"  -> {name}: {count} files, {size_mb:.2f} MB")
    return tar_path

def is_code(rel):
    norm = rel.replace("\\", "/")
    # Root files
    if "/" not in norm:
        return True
    first = norm.split("/")[0]
    return first in ["modules", "deploy", "data"]

def is_assets(rel):
    norm = rel.replace("\\", "/")
    first = norm.split("/")[0]
    return first in ["assets", "music"]

def is_media(rel):
    norm = rel.replace("\\", "/")
    first = norm.split("/")[0]
    return first in ["output", "downloads"]

if __name__ == "__main__":
    create_bundle("bundle_code.tar.gz", is_code)
    create_bundle("bundle_assets.tar.gz", is_assets)
    create_bundle("bundle_media.tar.gz", is_media)
    print("Done packaging all 3 bundles.")
