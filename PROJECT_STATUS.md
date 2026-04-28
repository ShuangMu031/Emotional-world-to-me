# PROJECT STATUS - the_new_world

## 基本信息

- 项目名称: the_new_world
- 版本: 0.4.0-cycle10-alpha
- Python: >=3.10
- 当前阶段: 周期十进行中
- 已完成: 周期一至周期九
- 当前重点: Tool System v0 — ToolRegistry / ToolRequest / ToolExecutor / 低风险工具
- 下一阶段: 周期十 工具系统完善

## 快速启动

```bash
# 安装
pip install -e ".[dev]"

# 运行
python -m the_new_world

# 测试
pytest
```

## 目录结构

```
the_new_world/
├── __init__.py          # 架构原则 + 版本号
├── __main__.py          # CLI 入口
├── cli/                 # 交互式 CLI (周期八新增)
│   ├── __init__.py
│   └── interactive_cli.py
├── config/              # 配置层
│   ├── default_config.py
│   ├── time_config.py
│   ├── persona_config.py
│   └── proactive_config.py
├── core/                # 核心层
│   ├── clock/           # 统一时间基
│   ├── contracts/       # 模块契约
│   ├── events/          # 事件调度
│   ├── observability/   # 可观测性
│   ├── state/           # 运行时状态
│   └── timeline/        # 时间线引擎 + 规则
│       └── rules/       # 23条规则 (lifecycle/interaction/world)
├── memory/              # 记忆层
│   ├── short_term_*.py  # 短期记忆
│   ├── event_*.py       # 事件记忆
│   ├── long_term_*.py   # 长期记忆
│   ├── digest_*.py      # 摘要
│   ├── profile_*.py     # 用户画像
│   ├── relationship_*.py # 关系追踪
│   └── startup_context_builder.py
├── persistence/         # 持久化层
│   ├── data_paths.py    # 统一数据路径
│   └── repositories/    # 8个Repository
├── prompts/             # 提示词层
│   ├── persona_profile.py
│   ├── persona_prompt.py
│   ├── prompt_context.py  # 统一 prompt 输入对象
│   ├── prompt_registry.py # Prompt 模板注册中心
│   ├── default_registry.py# 默认四模板注册
│   ├── response_prompt.py # 普通回复 + 主动回复
│   ├── emotion_prompt.py  # 情绪分析 prompt
│   └── context_check_prompt.py # 上下文检查 prompt
├── llm/                  # LLM 层 (周期九新增)
│   ├── base.py           # LLMMessage/Request/Response + BaseLLMProvider
│   ├── mock_provider.py  # MockLLM (支持JSON/文本/主动消息按task_type输出)
│   ├── llm_config.py     # LLMConfig + TierModelConfig 三档模型配置
│   ├── llm_router.py     # LLMRouter 统一调度 (支持三档路由)
│   ├── task_type.py      # LLMTaskType 枚举
│   ├── tiered_provider.py # TieredProvider 三档模型按 task_type 路由
│   ├── errors.py         # LLM 异常类
│   └── openai_compatible_provider.py # OpenAI 兼容 (SiliconFlow 兼容)
├── runtime/             # 运行时层
│   ├── bootstrap/       # 启动
│   ├── background/      # 后台循环
│   ├── foreground/      # 前台循环
│   ├── orchestrator/    # 编排器
│   └── actions/         # 内部动作执行器 (周期八新增)
├── supervisor/          # 总控层
│   ├── supervisor_kernel.py
│   ├── decision_merger.py
│   ├── action_plan.py   # 含 ActionStep + planned_steps
│   ├── proactive_guard.py
│   ├── proactive_planner.py
│   ├── followup_hook.py
│   └── modules/
├── triggers/            # 触发层 (周期七)
│   ├── trigger_registry.py
│   ├── trigger_candidate.py
│   ├── followup_trigger_source.py
│   ├── world_trigger_source.py
│   ├── event_trigger_source.py
│   ├── reconnect_trigger_source.py
│   └── relationship_trigger_source.py
├── world/               # 世界层
│   ├── world_runtime_state.py
│   ├── place_state.py
│   ├── ambient_state.py
│   ├── npc_runtime_state.py
│   ├── npc_registry.py
│   ├── npc_relation.py
│   ├── world_event_*.py  # 事件生成/存储/桥接/召回
│   └── world_snapshot_builder.py
├── tools/               # 工具层 (周期十)
│   ├── __init__.py      # 导出 + create_default_registry
│   ├── tool_types.py    # ToolSpec/ToolRequest/ToolResult/ToolParameter
│   ├── base_tool.py     # BaseTool 抽象基类
│   ├── tool_registry.py # ToolRegistry 注册中心
│   ├── tool_executor.py # ToolExecutor 审核执行器
│   ├── time_tool.py     # 时间查询工具
│   ├── memory_search_tool.py # 记忆搜索工具
│   └── world_state_tool.py   # 世界状态查询工具
├── RUNTIME_CONTRACTS.md  # 运行时合同 (周期八冻结)
├── INVARIANTS.md          # 系统不变量 (周期八冻结)
├── TRIGGER_SPEC.md        # 触发系统规格 (周期八冻结)
├── ACTION_PLAN_SPEC.md    # ActionPlan 规格 (周期八冻结)
├── CONTEXT_BUNDLE_SPEC.md # ContextBundle 规格 (周期八冻结)
└── PERSONA_CONTRACT.md    # 人设合同 (周期八冻结)
└── tests/               # 测试
    ├── test_smoke.py
    ├── test_cycle2.py
    ├── test_cycle3.py
    ├── test_cycle4.py
    ├── test_cycle5.py
    ├── test_cycle6.py
    ├── test_cycle7.py
    ├── test_cycle8.py
    ├── test_cycle8_baseline.py
    ├── test_cycle8_cleanup.py
    ├── test_cycle9_llm_provider.py
    ├── test_cycle9_runtime_integration.py
    ├── test_demo_cycle1.py
    ├── test_clock.py
    └── test_timeline.py
```

## 数据目录

```
.data/                   # 可通过 THE_NEW_WORLD_DATA_DIR 环境变量覆盖
├── memory/              # 短期记忆
├── events/              # 事件记忆
├── long_term/           # 长期记忆
├── digests/             # 摘要
├── profiles/            # 用户画像
├── world/               # 世界状态
├── npcs/                # NPC状态
└── world_events/        # 世界事件
```

## 各周期对应模块

| 周期 | 核心模块 | 状态 |
|------|----------|------|
| 周期一 | 统一时间基 (clock) | ✅ 完成 |
| 周期二 | 总控内核 (supervisor) | ✅ 完成 |
| 周期三 | 短期记忆 (short_term) | ✅ 完成 |
| 周期四 | 事件记忆 (event_memory) | ✅ 完成 |
| 周期五 | 长期记忆/画像 (long_term/profile/digest) | ✅ 完成 |
| 周期六 | 世界系统 (world/events/npc) | ✅ 完成 (6.1收口) |
| 周期七 | 主动交流/触发 | ✅ 完成 |
| 周期八 | 架构冻结/人设提示词配置 | ✅ 完成 |
| 周期九 | LLM Provider / 三档路由 / .env 接入 | ✅ 完成 (9-beta) |
| 周期十 | Tool System v0 | 进行中 (10-alpha) |

## 架构原则

1. **单一裁决路径**: 所有回复经 SupervisorKernel -> DecisionMerger -> ResponseBuilder
2. **三层记忆**: short_term -> event_memory -> long_term/profile，不创建平行记忆系统
3. **规则分类**: lifecycle / interaction / world，新规则必须声明 category
4. **世界-记忆桥接**: WorldEventBridge 是世界事件进入 EventMemory 的唯一路径
5. **触发约束**: 触发器只产出候选，不得绕过 Supervisor 直接发消息
6. **人设外壳**: 沈鹿溪是系统的人格化表达外壳，不声称真实人类，系统能力由 Supervisor 控制

## 测试

当前测试覆盖：周期一至周期九主要链路均有测试文件。
本地预期：pytest 应全部通过。
正式状态以 CI 或本地完整 pytest 输出为准。

```
pytest                          # 全量测试（429项）
pytest the_new_world/tests/test_cycle9_llm_provider.py      # 周期九 provider/prompt/模块/三档路由/校验/trace测试（66项）
pytest the_new_world/tests/test_cycle9_runtime_integration.py # 周期九运行时集成测试（15项）
pytest the_new_world/tests/test_cycle10_tool_system.py      # 周期十 工具系统测试（33项）
```

## 已知问题

- LLM 集成依赖外部 API (SiliconFlow/OpenAI)
- SiliconFlow 调用需要网络连接和有效 API key
- 严格模式 (STRICT_LLM_INIT=true) 下 key 缺失会导致启动失败
- MockLLM 的 JSON 输出为固定模板，真实模型接入时需验证 JSON 可靠性

## .env 配置说明

```
# SiliconFlow API 配置
SILICONFLOW_API_KEY=sk-xxx
SILICONFLOW_BASE_URL=https://api.siliconflow.cn/v1

# 三档模型
SF_MODEL_CHEAP=Qwen/Qwen2.5-7B-Instruct      # 情绪脑/记忆脑
SF_MODEL_STANDARD=Qwen/Qwen2.5-72B-Instruct    # 世界脑/NPC脑/回复生成
SF_MODEL_TOP=deepseek-ai/DeepSeek-V4-Flash     # 总控脑

# 三档参数
SF_CHEAP_TEMPERATURE=0.3
SF_CHEAP_MAX_TOKENS=400
SF_STANDARD_TEMPERATURE=0.4
SF_STANDARD_MAX_TOKENS=800
SF_TOP_TEMPERATURE=0.5
SF_TOP_MAX_TOKENS=1200

# 请求超时
SF_TIMEOUT_SECONDS=30

# OpenAI API 配置（可选备用）
OPENAI_API_KEY=
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL_CHEAP=gpt-4o-mini
OPENAI_MODEL_STANDARD=gpt-4.1-mini
OPENAI_MODEL_TOP=gpt-4.1

# 运行模式
RUNTIME_MODE=dev            # dev=允许MockLLM兜底, prod=严格校验
STRICT_LLM_INIT=false       # true=provider缺失就启动失败
```

### 三档模型任务路由

| 档位 | 适用任务 | 默认模型 |
|------|---------|----------|
| cheap | emotion_insight, context_check, event_extraction, profile_summary | Qwen2.5-7B |
| standard | response_generation, proactive_response | Qwen2.5-72B |
| top | (预留总控脑) | DeepSeek-V4-Flash |
