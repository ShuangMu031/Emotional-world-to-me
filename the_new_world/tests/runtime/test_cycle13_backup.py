"""C13 备份/恢复脚本 round-trip 测试。"""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[3]
PYTHON = sys.executable


def _make_data_dir(tmp: Path) -> Path:
    d = tmp / "data"
    d.mkdir(parents=True, exist_ok=True)
    (d / "traces").mkdir()
    (d / "memory").mkdir()
    (d / "traces" / "sample.json").write_text('{"hello": "world"}', encoding="utf-8")
    (d / "memory" / "stm.json").write_text('{"a": 1}', encoding="utf-8")
    return d


class TestBackupRestoreRoundTrip:
    def setup_method(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="backup_test_"))

    def teardown_method(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_backup_creates_file(self):
        data_dir = _make_data_dir(self.tmp)
        out = self.tmp / "out"
        result = subprocess.run(
            [PYTHON, str(REPO_ROOT / "scripts" / "backup_data.py"),
             "--data-dir", str(data_dir),
             "--output", str(out)],
            capture_output=True, text=True,
        )
        assert result.returncode == 0, result.stderr
        files = list(out.glob("*.tar.gz"))
        assert len(files) == 1

    def test_restore_reproduces_files(self):
        data_dir = _make_data_dir(self.tmp)
        out = self.tmp / "out"
        result = subprocess.run(
            [PYTHON, str(REPO_ROOT / "scripts" / "backup_data.py"),
             "--data-dir", str(data_dir),
             "--output", str(out)],
            capture_output=True, text=True,
        )
        assert result.returncode == 0, result.stderr
        archive = next(out.glob("*.tar.gz"))

        target = self.tmp / "restored"
        result = subprocess.run(
            [PYTHON, str(REPO_ROOT / "scripts" / "restore_data.py"),
             "--input", str(archive),
             "--target", str(target)],
            capture_output=True, text=True,
        )
        assert result.returncode == 0, result.stderr
        assert (target / "traces" / "sample.json").exists()
        assert (target / "memory" / "stm.json").exists()

    def test_restore_refuses_to_overwrite(self):
        data_dir = _make_data_dir(self.tmp)
        out = self.tmp / "out"
        subprocess.run(
            [PYTHON, str(REPO_ROOT / "scripts" / "backup_data.py"),
             "--data-dir", str(data_dir),
             "--output", str(out)],
            capture_output=True, text=True, check=True,
        )
        archive = next(out.glob("*.tar.gz"))

        target = self.tmp / "restored2"
        target.mkdir()
        (target / "existing.txt").write_text("don't overwrite me")

        result = subprocess.run(
            [PYTHON, str(REPO_ROOT / "scripts" / "restore_data.py"),
             "--input", str(archive),
             "--target", str(target)],
            capture_output=True, text=True,
        )
        assert result.returncode != 0
        assert (target / "existing.txt").exists()
