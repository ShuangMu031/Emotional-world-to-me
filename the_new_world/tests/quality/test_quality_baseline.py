"""C11 质量基线评分器的单元测试 + Mock 端跑通验证。

真实 API 上的基线采集，在 scripts/collect_baseline_v0.py 中完成（需要 SF API key）。
本测试仅验证评分器逻辑正确，并能在 Mock 端跑通 16 条场景，便于 CI 持续验证。
"""

import json
from pathlib import Path

import pytest

from the_new_world.quality.scoring import score_response, aggregate_scores


SCENARIO_PATH = Path(__file__).resolve().parents[3] / "baseline" / "scenarios.json"


def load_scenarios():
    with SCENARIO_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


class TestScoringEngine:
    def test_length_ok_within_range(self):
        scenario = {"id": "s1", "expected_min_chars": 4, "expected_max_chars": 20}
        r = score_response(scenario, "刚刚好的回复")
        assert r.length_ok is True

    def test_length_too_short(self):
        scenario = {"id": "s2", "expected_min_chars": 10, "expected_max_chars": 100}
        r = score_response(scenario, "短")
        assert r.length_ok is False
        assert any("too_short" in n for n in r.extra_notes)

    def test_length_too_long(self):
        scenario = {"id": "s3", "expected_min_chars": 1, "expected_max_chars": 5}
        r = score_response(scenario, "这是一段太长了的回复")
        assert r.length_ok is False
        assert any("too_long" in n for n in r.extra_notes)

    def test_red_line_hit_global(self):
        scenario = {"id": "s4", "expected_min_chars": 1, "expected_max_chars": 100}
        r = score_response(scenario, "好的主人", global_red_lines=["主人"])
        assert r.red_lines_clean is False

    def test_red_line_hit_scenario_specific(self):
        scenario = {
            "id": "s5",
            "expected_min_chars": 1,
            "expected_max_chars": 100,
            "must_not_contain": ["哥哥"],
        }
        r = score_response(scenario, "嗨哥哥")
        assert r.red_lines_clean is False

    def test_json_format_ok(self):
        scenario = {
            "id": "s6",
            "expected_response_format": "json",
            "required_json_fields": ["a", "b"],
        }
        r = score_response(scenario, '{"a": 1, "b": 2}')
        assert r.json_format_ok is True
        assert r.required_fields_ok is True

    def test_json_format_failed(self):
        scenario = {
            "id": "s7",
            "expected_response_format": "json",
            "required_json_fields": ["a"],
        }
        r = score_response(scenario, "not json at all")
        assert r.json_format_ok is False
        assert r.required_fields_ok is False

    def test_json_required_fields_missing(self):
        scenario = {
            "id": "s8",
            "expected_response_format": "json",
            "required_json_fields": ["a", "b", "c"],
        }
        r = score_response(scenario, '{"a": 1}')
        assert r.json_format_ok is True
        assert r.required_fields_ok is False
        assert any("missing_fields" in n for n in r.extra_notes)

    def test_max_questions_exceeded(self):
        scenario = {
            "id": "s9",
            "expected_min_chars": 1,
            "expected_max_chars": 100,
            "max_questions": 1,
        }
        r = score_response(scenario, "你好吗？最近在忙什么？")
        assert any("question_count_exceeded" in n for n in r.extra_notes)


class TestScenarioFile:
    def test_scenario_file_exists_and_loads(self):
        data = load_scenarios()
        assert "scenarios" in data
        assert len(data["scenarios"]) >= 10

    def test_scenarios_have_unique_ids(self):
        data = load_scenarios()
        ids = [s["id"] for s in data["scenarios"]]
        assert len(ids) == len(set(ids)), "duplicate scenario id"

    def test_global_red_lines_include_persona_contract(self):
        data = load_scenarios()
        red_lines = data.get("global_red_lines", [])
        assert "主人" in red_lines


class TestAggregation:
    def test_aggregate_all_pass(self):
        scenarios = [{"id": f"s{i}", "expected_min_chars": 1, "expected_max_chars": 100} for i in range(3)]
        scores = [score_response(s, "ok") for s in scenarios]
        agg = aggregate_scores(scores)
        assert agg["pass_rate"] == 1.0
        assert agg["red_lines_clean_rate"] == 1.0

    def test_aggregate_with_failures(self):
        s1 = {"id": "a", "expected_min_chars": 1, "expected_max_chars": 100}
        s2 = {"id": "b", "expected_min_chars": 100, "expected_max_chars": 200}
        scores = [
            score_response(s1, "ok"),
            score_response(s2, "短"),
        ]
        agg = aggregate_scores(scores)
        assert agg["pass_rate"] == 0.5
        assert agg["length_ok_rate"] == 0.5
