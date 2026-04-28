import pytest

from the_new_world.tools import (
    BaseTool,
    ToolExecutor,
    ToolParameter,
    ToolRegistry,
    ToolRequest,
    ToolResult,
    ToolSpec,
    create_default_registry,
)
from the_new_world.tools.time_tool import TimeTool
from the_new_world.tools.memory_search_tool import MemorySearchTool
from the_new_world.tools.world_state_tool import WorldStateTool
from the_new_world.core.state.runtime_state import create_empty_runtime


class TestToolTypes:
    def test_tool_spec_to_dict(self):
        spec = ToolSpec(
            name="test_tool",
            description="a test",
            parameters=[ToolParameter(name="q", type="string", required=True)],
            risk_level="low",
        )
        d = spec.to_dict()
        assert d["name"] == "test_tool"
        assert len(d["parameters"]) == 1
        assert d["parameters"][0]["required"] is True

    def test_tool_request_to_dict(self):
        req = ToolRequest(tool_name="time_tool", arguments={"format": "iso"}, requester="test")
        d = req.to_dict()
        assert d["tool_name"] == "time_tool"
        assert d["arguments"]["format"] == "iso"

    def test_tool_result_to_dict(self):
        res = ToolResult(tool_name="time_tool", success=True, result={"a": 1})
        d = res.to_dict()
        assert d["success"] is True
        assert d["result"]["a"] == 1


class TestToolRegistry:
    def test_register_and_get(self):
        registry = ToolRegistry()
        tool = TimeTool()
        registry.register(tool)
        assert registry.has("time_tool")
        assert registry.get("time_tool") is tool

    def test_register_duplicate_raises(self):
        registry = ToolRegistry()
        registry.register(TimeTool())
        with pytest.raises(ValueError, match="already registered"):
            registry.register(TimeTool())

    def test_get_unknown_returns_none(self):
        registry = ToolRegistry()
        assert registry.get("unknown") is None

    def test_list_tools(self):
        registry = ToolRegistry()
        registry.register(TimeTool())
        registry.register(MemorySearchTool())
        names = [s.name for s in registry.list_tools()]
        assert "time_tool" in names
        assert "memory_search_tool" in names

    def test_unregister(self):
        registry = ToolRegistry()
        registry.register(TimeTool())
        registry.unregister("time_tool")
        assert not registry.has("time_tool")

    def test_unregister_nonexistent_no_error(self):
        registry = ToolRegistry()
        registry.unregister("nothing")


class TestToolExecutor:
    def test_execute_approved_tool(self):
        registry = ToolRegistry()
        state = create_empty_runtime()
        registry.register(TimeTool(state=state))
        executor = ToolExecutor(registry)

        req = ToolRequest(tool_name="time_tool", arguments={"format": "readable"})
        result = executor.approve_and_execute(req)
        assert result.success is True
        assert result.approved_by == "supervisor"
        assert "world_time" in result.result

    def test_execute_unknown_tool(self):
        registry = ToolRegistry()
        executor = ToolExecutor(registry)

        req = ToolRequest(tool_name="nonexistent", arguments={})
        result = executor.approve_and_execute(req)
        assert result.success is False
        assert "not found" in result.error

    def test_high_risk_tool_rejected(self):
        class HighRiskTool(BaseTool):
            def spec(self):
                return ToolSpec(name="danger", description="dangerous", risk_level="high")
            def execute(self, arguments):
                return ToolResult(tool_name="danger", success=True)

        registry = ToolRegistry()
        registry.register(HighRiskTool())
        executor = ToolExecutor(registry)

        req = ToolRequest(tool_name="danger", arguments={})
        result = executor.approve_and_execute(req)
        assert result.success is False
        assert "risk_level" in result.error

    def test_missing_required_param(self):
        class StrictTool(BaseTool):
            def spec(self):
                return ToolSpec(
                    name="strict",
                    description="needs params",
                    parameters=[ToolParameter(name="query", type="string", required=True)],
                    risk_level="low",
                )
            def execute(self, arguments):
                return ToolResult(tool_name="strict", success=True)

        registry = ToolRegistry()
        registry.register(StrictTool())
        executor = ToolExecutor(registry)

        req = ToolRequest(tool_name="strict", arguments={})
        result = executor.approve_and_execute(req)
        assert result.success is False
        assert "missing" in result.error

    def test_execution_log(self):
        registry = ToolRegistry()
        state = create_empty_runtime()
        registry.register(TimeTool(state=state))
        executor = ToolExecutor(registry)

        req = ToolRequest(tool_name="time_tool", arguments={})
        executor.approve_and_execute(req)
        assert len(executor.execution_log) == 1
        assert executor.execution_log[0].tool_name == "time_tool"

    def test_execution_time_recorded(self):
        registry = ToolRegistry()
        state = create_empty_runtime()
        registry.register(TimeTool(state=state))
        executor = ToolExecutor(registry)

        req = ToolRequest(tool_name="time_tool", arguments={})
        result = executor.approve_and_execute(req)
        assert result.execution_time_ms >= 0


class TestTimeTool:
    def test_readable_format(self):
        state = create_empty_runtime()
        tool = TimeTool(state=state)
        result = tool.execute({"format": "readable"})
        assert result.success is True
        assert "world_time" in result.result
        assert "idle_seconds" in result.result

    def test_iso_format(self):
        state = create_empty_runtime()
        tool = TimeTool(state=state)
        result = tool.execute({"format": "iso"})
        assert result.success is True
        assert "T" in result.result["world_time"]

    def test_raw_format(self):
        state = create_empty_runtime()
        tool = TimeTool(state=state)
        result = tool.execute({"format": "raw"})
        assert result.success is True
        assert "session_id" in result.result

    def test_no_state(self):
        tool = TimeTool()
        result = tool.execute({})
        assert result.success is False
        assert "state not available" in result.error

    def test_spec(self):
        tool = TimeTool()
        spec = tool.spec()
        assert spec.name == "time_tool"
        assert spec.risk_level == "low"


class TestMemorySearchTool:
    def test_search_all_empty(self):
        state = create_empty_runtime()
        tool = MemorySearchTool(state=state)
        result = tool.execute({"query": "", "source": "all"})
        assert result.success is True
        assert result.result["count"] >= 0

    def test_search_short_term(self):
        state = create_empty_runtime()
        tool = MemorySearchTool(state=state)
        result = tool.execute({"source": "short_term"})
        assert result.success is True

    def test_search_events(self):
        state = create_empty_runtime()
        tool = MemorySearchTool(state=state)
        result = tool.execute({"source": "events"})
        assert result.success is True

    def test_no_state(self):
        tool = MemorySearchTool()
        result = tool.execute({})
        assert result.success is False

    def test_spec(self):
        tool = MemorySearchTool()
        spec = tool.spec()
        assert spec.name == "memory_search_tool"
        assert spec.risk_level == "low"


class TestWorldStateTool:
    def test_default_query(self):
        state = create_empty_runtime()
        tool = WorldStateTool(state=state)
        result = tool.execute({})
        assert result.success is True
        assert "scene_id" in result.result
        assert "npcs" in result.result
        assert "places" in result.result

    def test_no_npcs(self):
        state = create_empty_runtime()
        tool = WorldStateTool(state=state)
        result = tool.execute({"include_npcs": False})
        assert result.success is True
        assert "npcs" not in result.result

    def test_no_places(self):
        state = create_empty_runtime()
        tool = WorldStateTool(state=state)
        result = tool.execute({"include_places": False})
        assert result.success is True
        assert "places" not in result.result

    def test_no_state(self):
        tool = WorldStateTool()
        result = tool.execute({})
        assert result.success is False

    def test_spec(self):
        tool = WorldStateTool()
        spec = tool.spec()
        assert spec.name == "world_state_tool"
        assert spec.risk_level == "low"


class TestCreateDefaultRegistry:
    def test_creates_three_tools(self):
        state = create_empty_runtime()
        registry = create_default_registry(state)
        names = [s.name for s in registry.list_tools()]
        assert "time_tool" in names
        assert "memory_search_tool" in names
        assert "world_state_tool" in names

    def test_all_tools_executable(self):
        state = create_empty_runtime()
        registry = create_default_registry(state)
        executor = ToolExecutor(registry)

        for spec in registry.list_tools():
            req = ToolRequest(tool_name=spec.name, arguments={})
            result = executor.approve_and_execute(req)
            assert result.success is True, f"{spec.name} failed: {result.error}"


class TestToolExecutionException:
    def test_tool_exception_caught(self):
        class BrokenTool(BaseTool):
            def spec(self):
                return ToolSpec(name="broken", description="always breaks", risk_level="low")
            def execute(self, arguments):
                raise RuntimeError("boom")

        registry = ToolRegistry()
        registry.register(BrokenTool())
        executor = ToolExecutor(registry)

        req = ToolRequest(tool_name="broken", arguments={})
        result = executor.approve_and_execute(req)
        assert result.success is False
        assert "boom" in result.error
