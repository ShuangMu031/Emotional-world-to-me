"""C13.C 数据备份。

把整个 .data/ 目录打包成 tar.gz，文件名带版本号 + 时间戳。
长期试运行的标准动作：每周末跑一次，保存 4 周历史。

用法：
    .venv/bin/python scripts/backup_data.py
    .venv/bin/python scripts/backup_data.py --output /path/to/save_dir
    .venv/bin/python scripts/backup_data.py --data-dir /custom/data --output /tmp
"""

import argparse
import json
import os
import sys
import tarfile
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from the_new_world import __version__


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data-dir", default=None,
                   help="要备份的数据目录（默认 .data 或 $THE_NEW_WORLD_DATA_DIR）")
    p.add_argument("--output", default="backups",
                   help="备份输出目录（默认 ./backups/）")
    p.add_argument("--label", default="",
                   help="可选标签（会附加到文件名）")
    args = p.parse_args()

    data_dir = Path(args.data_dir) if args.data_dir else Path(
        os.environ.get("THE_NEW_WORLD_DATA_DIR", ".data")
    )
    if not data_dir.exists():
        print(f"[error] data dir not found: {data_dir}")
        sys.exit(1)

    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    label = f"_{args.label}" if args.label else ""
    name = f"backup_v{__version__}_{ts}{label}.tar.gz"
    archive_path = out_dir / name

    manifest = {
        "schema_version": "v1",
        "the_new_world_version": __version__,
        "created_at": datetime.now().isoformat(),
        "source_dir": str(data_dir.resolve()),
        "label": args.label,
    }

    with tarfile.open(archive_path, "w:gz") as tar:
        manifest_path = data_dir / "_backup_manifest.json"
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2))
        try:
            tar.add(data_dir, arcname=data_dir.name)
        finally:
            manifest_path.unlink(missing_ok=True)

    size_mb = archive_path.stat().st_size / (1024 * 1024)
    print(f"[ok] backup -> {archive_path}  ({size_mb:.1f} MB)")
    print(f"     version={__version__}  source={data_dir}")


if __name__ == "__main__":
    main()
