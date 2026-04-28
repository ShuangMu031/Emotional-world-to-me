import pytest

from the_new_world.core.state.runtime_state import create_empty_runtime
from the_new_world.supervisor.tool_request_planner import ToolRequestPlanner
from the_new_world.tools import create_default_registry, ToolExecutor
from the_new_world.tools.tool_types import ToolRequest, ToolResult
from the_new_world.tools.base_tool import BaseTool
from the_new_world.tools.tool_types import ToolSpec
from the_new_world.runtime.foreground.response_builder import ResponseBuilder
from the_new_world.supervisor.action_plan import ActionPlan


class TestToolRequestPlanner:
    def test_time_question_triggers_time_tool(self):
        planner = ToolRequestPlanner()
        requests = planner.plan("现在几点了？")
        assert len(requests) >= 1
        assert any(r.tool_name == "time_tool" for r in requests)

    def test_memory_question_triggers_memory_search(self):
        planner = ToolRequestPlanner()
        requests = planner.plan("你还记得上次说的吗？")
        assert len(requests) >= 1
        assert any(r.tool_name == "memory_search_tool" for r in requests)

    def test_world_question_triggers_world_state(self):
        planner = ToolRequestPlanner()
        requests = planner.plan("现在在哪里？周围有什么？天气怎么样？")
        assert len(requests) >= 1
        assert any(r.tool_name == "world_state_tool" for r in requests)

    def test_normal_message_no_tool(self):
        planner = ToolRequestPlanner()
        requests = planner.plan("今天心情不错")
        assert len(requests) == 0

    def test_empty_message_no_tool(self):
        planner = ToolRequestPlanner()
        requests = planner.plan("")
        assert len(requests) == 0

    def test_memory_search_includes_query(self):
        planner = ToolRequestPlanner()
        requests = planner.plan("你还记得上次说的吗？")
        mem_req = [r for r in requests if r.tool_name == "memory_search_tool"]
        assert len(mem_req) == 1
        assert "query" in mem_req[0].arguments
        assert mem_req[0].arguments["query"] != ""

    def test_requester_is_planner(self):
        planner = ToolRequestPlanner()
        requests = planner.plan("几点了？")
        for r in requests:
            assert r.requester == "tool_request_planner"


class TestToolExecutionInOrchestrator:
    def test_time_tool_executed_via_orchestrator(self):
        state = create_empty_runtime()
        registry = create_default_registry(state=state)
        executor = ToolExecutor(registry, approver="supervisor")
        planner = ToolRequestPlanner()

        requests = planner.plan("现在几点了？")
        assert len(requests) > 0

        results = []
        for req in requests:
            result = executor.approve_and_execute(req)
            results.append(result)

        time_results = [r for r in results if r.tool_name == "time_tool"]
        assert len(time_results) == 1
        assert time_results[0].success is True
        assert "world_time" in time_results[0].result

    def test_memory_tool_executed_via_orchestrator(self):
        state = create_empty_runtime()
        registry = create_default_registry(state=state)
        executor = ToolExecutor(registry, approver="supervisor")
        planner = ToolRequestPlanner()

        requests = planner.plan("你还记得我之前说的吗？")
        results = [executor.approve_and_execute(req) for req in requests]

        mem_results = [r for r in results if r.tool_name == "memory_search_tool"]
        assert len(mem_results) == 1
        assert mem_results[0].success is True

    def test_world_state_tool_executed_via_orchestrator(self):
        state = create_empty_runtime()
        registry = create_default_registry(state=state)
        executor = ToolExecutor(registry, approver="supervisor")
        planner = ToolRequestPlanner()

        requests = planner.plan("周围有什么NPC？")
        results = [executor.approve_and_execute(req) for req in requests]

        world_results = [r for r in results if r.tool_name == "world_state_tool"]
        assert len(world_results) == 1
        assert world_results[0].success is True

    def test_high_risk_tool_rejected_by_executor(self):
        class DangerousTool(BaseTool):
            def spec(self):
                return ToolSpec(name="danger", description="dangerous", risk_level="high")
            def execute(self, arguments):
                return ToolResult(tool_name="danger", success=True, result="hacked")

        registry = create_default_registry(state=create_empty_runtime())
        registry.register(DangerousTool())
        executor = ToolExecutor(registry, approver="supervisor")

        req = ToolRequest(tool_name="danger", arguments={})
        result = executor.approve_and_execute(req)
        assert result.success is False
        assert "risk_level" in result.error


class TestToolResultsInResponseBuilder:
    def test_time_tool_result_in_template_fallback(self):
        builder = ResponseBuilder()
        plan = ActionPlan(
            primary_goal="answer",
            speak_mode="normal",
            can_speak=True,
        )
        tool_results = [
            ToolResult(
                tool_name="time_tool",
                success=True,
                result={"world_time": "第3天 上午", "real_time": "2025-01-01T10:00"},
            )
        ]
        response = builder.build(
            user_message="现在几点了？",
            plan=plan,
            tool_results=tool_results,
        )
        assert "第3天" in response or "时间" in response

    def test_memory_tool_result_in_template_fallback(self):
        builder = ResponseBuilder()
        plan = ActionPlan(
            primary_goal="answer",
            speak_mode="normal",
            can_speak=True,
        )
        tool_results = [
            ToolResult(
                tool_name="memory_search_tool",
                success=True,
                result={"found": True, "summary": "你之前说过想学画画"},
            )
        ]
        response = builder.build(
            user_message="你还记得吗？",
            plan=plan,
            tool_results=tool_results,
        )
        assert "记得" in response or "画画" in response

    def test_world_state_tool_result_in_template_fallback(self):
        builder = ResponseBuilder()
        plan = ActionPlan(
            primary_goal="answer",
            speak_mode="normal",
            can_speak=True,
        )
        tool_results = [
            ToolResult(
                tool_name="world_state_tool",
                success=True,
                result={
                    "location": "密室大厅",
                    "weather": "阴",
                    "nearby_npcs": ["NPC_A"],
                },
            )
        ]
        response = builder.build(
            user_message="周围有什么？",
            plan=plan,
            tool_results=tool_results,
        )
        assert "密室" in response or "阴" in response or "NPC" in response

    def test_no_tool_results_uses_normal_template(self):
        builder = ResponseBuilder()
        plan = ActionPlan(
            primary_goal="answer",
            speak_mode="normal",
            can_speak=True,
        )
        response = builder.build(
            user_message="你好",
            plan=plan,
            tool_results=None,
        )
        assert len(response) > 0

    def test_failed_tool_result_not_used(self):
        builder = ResponseBuilder()
        plan = ActionPlan(
            primary_goal="answer",
            speak_mode="normal",
            can_speak=True,
        )
        tool_results = [
            ToolResult(
                tool_name="time_tool",
                success=False,
                error="state not available",
            )
        ]
        response = builder.build(
            user_message="几点了？",
            plan=plan,
            tool_results=tool_results,
        )
        assert len(response) > 0


class TestToolResultSummarizer:
    def test_summarize_time_result(self):
        summary = ResponseBuilder._summarize_tool_results([
            ToolResult(tool_name="time_tool", success=True, result={"world_time": "第3天 上午"}),
        ])
        assert "time_tool" in summary
        assert "第3天" in summary

    def test_summarize_failed_result(self):
        summary = ResponseBuilder._summarize_tool_results([
            ToolResult(tool_name="time_tool", success=False, error="timeout"),
        ])
        assert "失败" in summary

    def test_summarize_empty_list(self):
        summary = ResponseBuilder._summarize_tool_results([])
        assert summary == ""

    def test_summarize_none(self):
        summary = ResponseBuilder._summarize_tool_results(None)
        assert summary == ""


class TestFullToolLoop:
    def test_planner_to_executor_to_response(self):
        state = create_empty_runtime()
        planner = ToolRequestPlanner()
        registry = create_default_registry(state=state)
        executor = ToolExecutor(registry, approver="supervisor")
        builder = ResponseBuilder()

        requests = planner.plan("现在几点了？过了多久？")
        assert len(requests) > 0

        results = [executor.approve_and_execute(req) for req in requests]
        assert all(r.success for r in results)

        plan = ActionPlan(primary_goal="answer", speak_mode="normal", can_speak=True)
        response = builder.build(
            user_message="现在几点了？",
            plan=plan,
            tool_results=results,
        )
        assert len(response) > 0
