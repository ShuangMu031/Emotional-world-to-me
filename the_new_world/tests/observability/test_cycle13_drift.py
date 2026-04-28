"""C13 漂移检测 + 健康快照 + 周报 单元测试。"""

import json
import shutil
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from the_new_world.core.observability import (
    DriftReport,
    HealthSnapshotter,
    TraceArchive,
    build_weekly_digest,
    detect_drift,
    render_digest_markdown,
    render_drift,
    write_digest,
)
from the_new_world.core.observability.turn_snapshot import build_turn_snapshot


def _snap(turn_id: int, *, ts: str = None, speak_mode: str = "normal",
          primary_goal: str = "respond", emotion_priority: str = "low",
          response: str = "ok", bad_tags=None, fallback: bool = False,
          retry: int = 0, source: str = "user_input"):
    s = build_turn_snapshot(
        turn_id=turn_id,
        trace_id=f"t{turn_id:04d}",
        envelope_source=source,
        user_message=f"msg{turn_id}",
        response_message=response,
        should_emit=True,
        action_plan_dict={
            "primary_goal": primary_goal,
            "speak_mode": speak_mode,
            "emotion_priority": emotion_priority,
            "confidence": 0.7,
            "can_speak": True,
        },
        whitebox_dict={},
        trace_steps=[
            {"step": "llm_call", "task_type": "response_generation",
             "success": True, "fallback_used": fallback, "retry_count": retry,
             "latency_ms": 100.0},
        ],
        writeback_summary_dict={},
        duration_ms=100.0,
        timestamp=ts,
    )
    s.bad_case_tags = list(bad_tags or [])
    return s


class TestDriftDetectorBasics:
    def test_no_drift_on_identical_distributions(self):
        ref = [_snap(i, speak_mode="normal") for i in range(20)]
        cur = [_snap(i + 100, speak_mode="normal") for i in range(20)]
        report = detect_drift(ref, cur)
        assert not report.has_drift

    def test_speak_mode_drift_triggered(self):
        ref = [_snap(i, speak_mode="normal") for i in range(20)]
        cur = [_snap(i + 100, speak_mode="comfort_only") for i in range(20)]
        report = detect_drift(ref, cur)
        names = {s.name for s in report.triggered_signals}
        assert "speak_mode_drift" in names

    def test_bad_case_rate_jump_triggered(self):
        ref = [_snap(i) for i in range(20)]
        cur = [_snap(i + 100, bad_tags=["fallback_used"]) for i in range(20)]
        report = detect_drift(ref, cur)
        names = {s.name for s in report.triggered_signals}
        assert "bad_case_rate_delta" in names

    def test_fallback_rate_jump_triggered(self):
        ref = [_snap(i, fallback=False) for i in range(20)]
        cur = [_snap(i + 100, fallback=True) for i in range(20)]
        report = detect_drift(ref, cur)
        names = {s.name for s in report.triggered_signals}
        assert "fallback_rate_delta" in names

    def test_response_length_drift_triggered(self):
        ref = [_snap(i, response="嗯") for i in range(20)]
        cur = [_snap(i + 100, response="这是一段非常非常长的回复，远比上周的回复长得多得多得多") for i in range(20)]
        report = detect_drift(ref, cur)
        names = {s.name for s in report.triggered_signals}
        assert "response_length_drift" in names

    def test_empty_input_returns_empty_report(self):
        report = detect_drift([], [])
        assert not report.has_drift
        assert report.signals == []

    def test_render_drift_does_not_crash(self):
        ref = [_snap(i) for i in range(10)]
        cur = [_snap(i + 50, fallback=True) for i in range(10)]
        text = render_drift(detect_drift(ref, cur))
        assert "Drift Report" in text


class TestHealthSnapshotter:
    def setup_method(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="health_test_"))
        self.archive = TraceArchive(root=self.tmp / "traces")
        self.snapshotter = HealthSnapshotter(archive=self.archive,
                                              root=self.tmp / "health")

    def teardown_method(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_snapshot_written_when_turns_exist(self):
        for i in range(5):
            self.archive.persist(_snap(i + 1))
        path = self.snapshotter.force_snapshot(now=datetime.now())
        assert path is not None
        assert path.exists()
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        assert "metrics" in data
        assert data["metrics"]["turn_count"] == 5

    def test_no_snapshot_when_no_turns(self):
        path = self.snapshotter.force_snapshot()
        assert path is None

    def test_idempotent_per_day(self):
        for i in range(3):
            self.archive.persist(_snap(i + 1))
        path1 = self.snapshotter.maybe_snapshot()
        path2 = self.snapshotter.maybe_snapshot()
        assert path1 == path2


class TestWeeklyDigest:
    def setup_method(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="digest_test_"))
        self.archive = TraceArchive(root=self.tmp / "traces")

    def teardown_method(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_digest_with_two_weeks_of_data(self):
        base = datetime.now() - timedelta(days=14)
        for i in range(7):
            ts = (base + timedelta(days=i)).isoformat()
            self.archive.persist(_snap(i + 1, ts=ts))
        for i in range(7):
            ts = (base + timedelta(days=i + 7)).isoformat()
            self.archive.persist(_snap(i + 100, ts=ts, speak_mode="comfort_only"))

        digest = build_weekly_digest(self.archive, week_end=base + timedelta(days=13))
        d = digest.to_dict()
        assert d["current_metrics"]["turn_count"] == 7
        assert d["previous_metrics"]["turn_count"] == 7
        assert d["drift_report"] is not None
        assert d["drift_report"]["has_drift"]

    def test_digest_first_week_has_no_drift(self):
        base = datetime.now() - timedelta(days=7)
        for i in range(7):
            ts = (base + timedelta(days=i)).isoformat()
            self.archive.persist(_snap(i + 1, ts=ts))

        digest = build_weekly_digest(self.archive, week_end=base + timedelta(days=6))
        d = digest.to_dict()
        assert d["current_metrics"]["turn_count"] == 7
        assert d["previous_metrics"] is None
        assert d["drift_report"] is None

    def test_render_markdown_has_required_sections(self):
        base = datetime.now() - timedelta(days=7)
        for i in range(5):
            ts = (base + timedelta(days=i)).isoformat()
            self.archive.persist(_snap(i + 1, ts=ts))
        digest = build_weekly_digest(self.archive, week_end=base + timedelta(days=6))
        md = render_digest_markdown(digest)
        assert "# 周报" in md
        assert "一句话摘要" in md
        assert "健康指标" in md

    def test_write_digest_creates_md_and_json(self):
        base = datetime.now() - timedelta(days=7)
        for i in range(5):
            ts = (base + timedelta(days=i)).isoformat()
            self.archive.persist(_snap(i + 1, ts=ts))
        path = write_digest(self.archive,
                             week_end=base + timedelta(days=6),
                             root=self.tmp / "digests")
        assert path.exists()
        json_path = path.with_suffix(".json")
        assert json_path.exists()
