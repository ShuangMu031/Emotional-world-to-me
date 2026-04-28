"""C12 白盒观测台单元测试。

覆盖范围：
- TurnSnapshot 序列化与反序列化
- TraceArchive 持久化、按 turn_id/trace_id 查询、按日期分桶
- BadCaseDetector 各规则独立触发、互不干扰
- BadCaseArchiver 命中即写桶、不命中不写
- TraceViewer brief/detailed/llm_only 三模式渲染
- DecisionExplainer 中文输出关键短语
- 端到端：跑一轮 → 落盘 → 加载 → 渲染 → 解释；坏样本注入触发归档
"""

import json
import shutil
import tempfile
from pathlib import Path

import pytest

from the_new_world.core.observability.bad_case_archive import BadCaseArchiver
from the_new_world.core.observability.bad_case_detector import BadCaseDetector
from the_new_world.core.observability.decision_explainer import explain
from the_new_world.core.observability.trace_archive import TraceArchive
from the_new_world.core.observability.trace_viewer import (
    render_brief, render_detailed, render_llm_only,
)
from the_new_world.core.observability.turn_snapshot import TurnSnapshot, build_turn_snapshot


def _make_snapshot(**overrides) -> TurnSnapshot:
    base = dict(
        turn_id=42,
        trace_id="abcd1234deadbeef",
        envelope_source="user_input",
        user_message="测试消息",
        response_message="测试回复",
        should_emit=True,
        action_plan_dict={
            "primary_goal": "respond",
            "speak_mode": "normal",
            "expression_style": "neutral",
            "response_strategy": "respond_user",
            "confidence": 0.7,
            "should_comfort": False,
            "should_ask_question": False,
            "should_pause": False,
            "can_speak": True,
            "reasoning_summary": "测试理由",
        },
        whitebox_dict={
            "module_judgments": [
                {"layer": "emotion_insight_module", "content": {
                    "primary_emotion": "anxious",
                    "intensity": 0.8,
                }},
                {"layer": "context_check_module", "content": {
                    "needs_memory_recall": True,
                    "needs_clarification": False,
                }},
            ],
        },
        trace_steps=[
            {"step": "envelope_received", "envelope_id": "e1"},
            {
                "step": "llm_call",
                "task_type": "emotion_insight",
                "success": True,
                "fallback_used": False,
                "retry_count": 0,
                "prompt_id": "emotion_insight",
                "prompt_version": "v1",
                "prompt_hash": "65f02742d79d1a38",
                "tier": "cheap",
                "latency_ms": 250.0,
                "content_preview": '{"primary_emotion": "anxious"}',
            },
        ],
        writeback_summary_dict={"repositories_saved": ["short_term_memory"]},
        duration_ms=320.0,
    )
    base.update(overrides)
    return build_turn_snapshot(**base)


class TestTurnSnapshotRoundTrip:
    def test_to_dict_and_back(self):
        snap = _make_snapshot()
        d = snap.to_dict()
        snap2 = TurnSnapshot.from_dict(d)
        assert snap2.turn_id == snap.turn_id
        assert snap2.trace_id == snap.trace_id
        assert snap2.action_plan == snap.action_plan
        assert snap2.trace_steps == snap.trace_steps

    def test_llm_calls_filter(self):
        snap = _make_snapshot()
        calls = snap.llm_calls()
        assert len(calls) == 1
        assert calls[0]["task_type"] == "emotion_insight"


class TestTraceArchive:
    def setup_method(self):
        self.tmp = tempfile.mkdtemp(prefix="trace_archive_test_")
        self.arch = TraceArchive(root=self.tmp)

    def teardown_method(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_persist_and_load_by_turn(self):
        snap = _make_snapshot(turn_id=100)
        path = self.arch.persist(snap)
        assert path.exists()
        loaded = self.arch.load_by_turn_id(100)
        assert loaded is not None
        assert loaded.turn_id == 100

    def test_persist_and_load_by_trace_id(self):
        snap = _make_snapshot(turn_id=101, trace_id="zzzz9999feedface")
        self.arch.persist(snap)
        loaded = self.arch.load_by_trace_id("zzzz9999feedface")
        assert loaded is not None
        assert loaded.trace_id == "zzzz9999feedface"

    def test_load_recent_orders_by_turn_id(self):
        for tid in (3, 1, 2):
            self.arch.persist(_make_snapshot(turn_id=tid))
        snaps = self.arch.load_recent(count=10)
        assert [s.turn_id for s in snaps] == [1, 2, 3]

    def test_load_by_turn_id_returns_none_when_missing(self):
        assert self.arch.load_by_turn_id(999) is None

    def test_count_returns_total_files(self):
        for tid in (1, 2, 3, 4, 5):
            self.arch.persist(_make_snapshot(turn_id=tid))
        assert self.arch.count() == 5


class TestBadCaseDetector:
    def setup_method(self):
        self.det = BadCaseDetector(red_lines=["主人", "刚下班"])

    def test_no_tags_on_clean_turn(self):
        snap = _make_snapshot()
        assert self.det.detect(snap) == []

    def test_detect_llm_failure(self):
        snap = _make_snapshot(trace_steps=[
            {"step": "llm_call", "task_type": "emotion_insight",
             "success": False, "error_type": "http_5xx_server_error",
             "fallback_used": False, "retry_count": 0},
        ])
        tags = self.det.detect(snap)
        assert any(t.tag == "llm_failure" for t in tags)

    def test_detect_fallback_used(self):
        snap = _make_snapshot(trace_steps=[
            {"step": "llm_call", "task_type": "response_generation",
             "success": True, "fallback_used": True, "retry_count": 0,
             "error_type": "timeout"},
        ])
        tags = self.det.detect(snap)
        assert any(t.tag == "fallback_used" for t in tags)

    def test_detect_retry_used(self):
        snap = _make_snapshot(trace_steps=[
            {"step": "llm_call", "task_type": "response_generation",
             "success": True, "fallback_used": False, "retry_count": 2,
             "retry_reasons": ["http_429_rate_limited", "http_429_rate_limited"]},
        ])
        tags = self.det.detect(snap)
        assert any(t.tag == "retry_used" for t in tags)

    def test_detect_red_line_hit(self):
        snap = _make_snapshot(response_message="好的主人，我马上去")
        tags = self.det.detect(snap)
        assert any(t.tag == "red_line_hit" for t in tags)

    def test_detect_json_parse_failed(self):
        snap = _make_snapshot(whitebox_dict={
            "module_judgments": [
                {"layer": "emotion_insight_module", "content": {
                    "json_parse_mode": "failed",
                }},
            ],
        })
        tags = self.det.detect(snap)
        assert any(t.tag == "json_parse_failed" for t in tags)

    def test_detect_missed_emit(self):
        snap = _make_snapshot(response_message="", should_emit=True,
                              action_plan_dict={**_make_snapshot().action_plan, "can_speak": True})
        tags = self.det.detect(snap)
        assert any(t.tag == "missed_emit" for t in tags)

    def test_detect_low_confidence(self):
        ap = dict(_make_snapshot().action_plan)
        ap["confidence"] = 0.1
        snap = _make_snapshot(action_plan_dict=ap, should_emit=True)
        tags = self.det.detect(snap)
        assert any(t.tag == "low_confidence" for t in tags)

    def test_multiple_tags_compose(self):
        snap = _make_snapshot(
            response_message="主人在",
            trace_steps=[
                {"step": "llm_call", "task_type": "response_generation",
                 "success": False, "fallback_used": True, "retry_count": 1,
                 "retry_reasons": ["timeout"], "error_type": "timeout"},
            ],
        )
        tags = self.det.detect(snap)
        names = {t.tag for t in tags}
        assert {"llm_failure", "fallback_used", "retry_used", "red_line_hit"}.issubset(names)


class TestBadCaseArchiver:
    def setup_method(self):
        self.tmp = tempfile.mkdtemp(prefix="bad_case_test_")
        self.archiver = BadCaseArchiver(
            detector=BadCaseDetector(red_lines=["主人"]),
            root=self.tmp,
        )

    def teardown_method(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_clean_turn_not_archived(self):
        snap = _make_snapshot()
        tags = self.archiver.maybe_archive(snap)
        assert tags == []
        assert not list(Path(self.tmp).rglob("*.json"))

    def test_dirty_turn_archived_with_tag_buckets(self):
        snap = _make_snapshot(response_message="好的主人")
        tags = self.archiver.maybe_archive(snap)
        assert any(t.tag == "red_line_hit" for t in tags)
        files = list(Path(self.tmp).rglob("*.json"))
        assert files, "expected at least one bad case file"
        assert any("red_line_hit" in str(f) for f in files)

    def test_snapshot_tags_stamped_in_memory(self):
        snap = _make_snapshot(response_message="好的主人")
        self.archiver.maybe_archive(snap)
        assert "red_line_hit" in snap.bad_case_tags

    def test_list_tags(self):
        snap = _make_snapshot(response_message="好的主人")
        self.archiver.maybe_archive(snap)
        tags = self.archiver.list_tags()
        assert "red_line_hit" in tags

    def test_list_recent_filters_by_tag(self):
        snap = _make_snapshot(response_message="好的主人")
        self.archiver.maybe_archive(snap)
        only_red = self.archiver.list_recent(tag="red_line_hit")
        assert len(only_red) == 1


class TestTraceViewer:
    def test_brief_includes_turn_id_and_response(self):
        snap = _make_snapshot()
        line = render_brief(snap)
        assert "42" in line
        assert "测试回复" in line

    def test_brief_marks_bad_case(self):
        snap = _make_snapshot()
        snap.bad_case_tags = ["fallback_used"]
        line = render_brief(snap)
        assert "fallback_used" in line

    def test_detailed_contains_action_plan_fields(self):
        snap = _make_snapshot()
        text = render_detailed(snap)
        assert "ActionPlan" in text
        assert "primary_goal" in text
        assert "测试回复" in text

    def test_llm_only_lists_call(self):
        snap = _make_snapshot()
        text = render_llm_only(snap)
        assert "emotion_insight" in text
        assert "65f02742d7" in text
        assert "v1" in text

    def test_llm_only_no_calls(self):
        snap = _make_snapshot(trace_steps=[{"step": "envelope_received"}])
        text = render_llm_only(snap)
        assert "no LLM calls" in text


class TestDecisionExplainer:
    def test_explain_emits_target_phrase(self):
        snap = _make_snapshot()
        text = explain(snap)
        assert "她这一轮的目标" in text
        assert "回复" in text or "回应" in text or "respond" in text

    def test_explain_mentions_emotion_when_detected(self):
        snap = _make_snapshot()
        text = explain(snap)
        assert "anxious" in text or "焦虑" in text or "情绪" in text

    def test_explain_handles_proactive(self):
        snap = _make_snapshot(envelope_source="proactive", user_message="")
        text = explain(snap)
        assert "主动" in text

    def test_explain_marks_bad_case(self):
        snap = _make_snapshot()
        snap.bad_case_tags = ["fallback_used"]
        text = explain(snap)
        assert "坏样本" in text or "fallback_used" in text


class TestEndToEnd:
    def setup_method(self):
        self.tmp = tempfile.mkdtemp(prefix="c12_e2e_")
        import os
        self._old_data_dir = os.environ.get("THE_NEW_WORLD_DATA_DIR")
        os.environ["THE_NEW_WORLD_DATA_DIR"] = self.tmp
        from importlib import reload
        from the_new_world.persistence import data_paths
        reload(data_paths)

    def teardown_method(self):
        import os
        if self._old_data_dir is None:
            os.environ.pop("THE_NEW_WORLD_DATA_DIR", None)
        else:
            os.environ["THE_NEW_WORLD_DATA_DIR"] = self._old_data_dir
        from importlib import reload
        from the_new_world.persistence import data_paths
        reload(data_paths)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_run_turn_produces_archive_and_renders(self):
        from the_new_world.config.default_config import DefaultConfig
        from the_new_world.config.time_config import TimeConfig
        from the_new_world.runtime.bootstrap.startup import Startup

        cfg = DefaultConfig()
        cfg.llm.enabled = False
        cfg.llm.provider = "mock"
        startup = Startup(config=cfg, time_config=TimeConfig(), load_memory=False)
        startup._skip_env_load = True
        startup.initialize()

        startup.foreground.handle_user_input("你好")

        archive = startup.trace_archive
        recent = archive.load_recent(count=1)
        assert recent, "no archived turn after one user input"
        snap = recent[-1]
        assert snap.user_message == "你好"
        assert snap.response_message
        assert "你好" in render_brief(snap) or "你好" in render_detailed(snap)
        assert "她这一轮" in explain(snap)

    def test_red_line_hit_triggers_bad_case_archive(self):
        from the_new_world.core.observability.bad_case_archive import BadCaseArchiver
        from the_new_world.core.observability.bad_case_detector import BadCaseDetector
        from the_new_world.core.observability.trace_archive import TraceArchive

        detector = BadCaseDetector(red_lines=["特殊红线词"])
        arch_root = Path(self.tmp) / "traces"
        bad_root = Path(self.tmp) / "bad_cases"
        arch = TraceArchive(root=arch_root)
        archiver = BadCaseArchiver(detector=detector, root=bad_root)

        snap = _make_snapshot(response_message="这里有特殊红线词")
        path = arch.persist(snap)
        tags = archiver.maybe_archive(snap, source_path=path)

        assert any(t.tag == "red_line_hit" for t in tags)
        assert (bad_root / snap.timestamp[:10] / "red_line_hit").exists()

        with path.open("r", encoding="utf-8") as f:
            d = json.load(f)
        assert "red_line_hit" in d.get("bad_case_tags", [])
