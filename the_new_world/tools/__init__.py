from the_new_world.tools.tool_types import ToolParameter, ToolRequest, ToolResult, ToolSpec
from the_new_world.tools.base_tool import BaseTool
from the_new_world.tools.tool_registry import ToolRegistry
from the_new_world.tools.tool_executor import ToolExecutor
from the_new_world.tools.time_tool import TimeTool
from the_new_world.tools.memory_search_tool import MemorySearchTool
from the_new_world.tools.world_state_tool import WorldStateTool


def create_default_registry(state=None) -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(TimeTool(state=state))
    registry.register(MemorySearchTool(state=state))
    registry.register(WorldStateTool(state=state))
    return registry
