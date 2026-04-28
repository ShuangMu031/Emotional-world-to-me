"""C13.C 数据恢复。

从 backup_data.py 产出的 tar.gz 还原 .data/ 目录。
默认拒绝覆盖已存在数据；--force 才会覆盖。

用法：
    .venv/bin/python scripts/restore_data.py --input backups/backup_v0.4.0a13_*.tar.gz
    .venv/bin/python scripts/restore_data.py --input X --target /tmp/restored
    .venv/bin/python scripts/restore_data.py --input X --force          # 覆盖
"""

import argparse
import json
import shutil
import sys
import tarfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from the_new_world import __version__


def _read_manifest_from_tar(archive_path: Path):
    with tarfile.open(archive_path, "r:gz") as tar:
        for member in tar.getmembers():
            if member.name.endswith("_backup_manifest.json"):
                f = tar.extractfile(member)
                if f is None:
                    return None
                return json.loads(f.read().decode("utf-8"))
    return None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", required=True, help="备份 tar.gz")
    p.add_argument("--target", default=".data", help="还原目标（默认 .data）")
    p.add_argument("--force", action="store_true",
                   help="目标存在时覆盖（默认拒绝）")
    p.add_argument("--ignore-version", action="store_true",
                   help="忽略 version 不匹配警告")
    args = p.parse_args()

    archive_path = Path(args.input)
    if not archive_path.exists():
        print(f"[error] backup not found: {archive_path}")
        sys.exit(1)

    target = Path(args.target)

    manifest = _read_manifest_from_tar(archive_path)
    if manifest is None:
        print("[warn] backup 没有 manifest，可能不是 backup_data.py 产出")
    else:
        print(f"[manifest] backup_version={manifest.get('the_new_world_version', '?')}  "
              f"created_at={manifest.get('created_at', '?')}")
        backup_v = manifest.get("the_new_world_version", "")
        if backup_v and backup_v != __version__ and not args.ignore_version:
            print(f"[warn] backup version ({backup_v}) != current ({__version__})")
            print("[warn] schema 可能不兼容；用 --ignore-version 跳过此警告")
            sys.exit(2)

    if target.exists() and not args.force:
        print(f"[error] target {target} 已存在；用 --force 覆盖")
        sys.exit(3)

    if target.exists() and args.force:
        shutil.rmtree(target)

    target.mkdir(parents=True, exist_ok=True)

    with tarfile.open(archive_path, "r:gz") as tar:
        tar.extractall(target.parent)

    extracted_root = None
    with tarfile.open(archive_path, "r:gz") as tar:
        for m in tar.getmembers():
            if "/" not in m.name and m.isdir():
                extracted_root = m.name
                break
    if extracted_root and extracted_root != target.name:
        src = target.parent / extracted_root
        if src.exists() and src != target:
            for item in src.iterdir():
                shutil.move(str(item), str(target / item.name))
            src.rmdir()

    manifest_residue = target / "_backup_manifest.json"
    manifest_residue.unlink(missing_ok=True)

    print(f"[ok] restored -> {target}")


if __name__ == "__main__":
    main()
