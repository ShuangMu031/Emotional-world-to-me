# PROJECT STATUS - the_new_world

## 基本信息

- 项目名称: the_new_world
- 版本: 0.4.0a14（单源 `the_new_world/__init__.py:__version__`）
- Python: >=3.10
- 当前阶段: 周期十三完成（评估基础设施侧）
- 已完成: 周期一至周期十三（C12 + C13 全部代码侧、合成长跑通过）
- 待用户操作: 30 天真实试运行 + C13.7 评估周期（论文准备）
- 下一阶段（建议）: C13.5 RuntimeStateView 重构 → C13.7 评估周期 → 投稿 workshop

## 周期十三落地速查（2026-04-29）

新增模块：
- `the_new_world/core/observability/drift_detector.py` — 6 维漂移检测 + JS 散度计算
- `the_new_world/core/observability/health_snapshotter.py` — 每日健康快照持久化
- `the_new_world/core/observability/weekly_digest.py` — 中文周报 markdown + JSON

新增脚本：
- `scripts/backup_data.py` — `.data/` 目录打包成 tar.gz
- `scripts/restore_data.py` — 还原 tar.gz；版本号校验 + 拒绝覆盖
- `scripts/longrun_simulate.py` — N 天 × M 轮合成长跑（验证基础设施）

新增 CLI：
- `/digest [save]` — 生成本周周报，加 `save` 落盘

新增数据目录：
- `.data/health/<YYYY-MM-DD>.json` — 每日健康快照
- `.data/digests/weekly/<YYYY-Www>.md` + `.json` — 周报

测试：
- `tests/observability/test_cycle13_drift.py` 14 项
- `tests/runtime/test_cycle13_backup.py` 3 项

测试现状：**541 passed, 3 skipped**（C12 524 + C13 17 = 541）。

## 周期十二完善期落地速查（2026-04-29 第二轮）

C12 增量（H/I/J）：
- `the_new_world/core/observability/health_metrics.py` — 跨 turn 聚合 + 命令行渲染
- `the_new_world/core/observability/trace_filter.py` — TurnFilter（since/until/tag/source/only_emit）
- `the_new_world/core/observability/__init__.py` — 公共 API 门面
- `the_new_world/core/observability/trace_viewer.py` 新增 `render_diff`
- `scripts/trace_view.py` 新增 `--metrics / --diff A B / --since / --until / --source / --only-emit`
- `the_new_world/cli/interactive_cli.py` 新增 `/metrics [N]` `/diff A B`

工程债偿还：
- `the_new_world/__init__.py` 单源版本号 `0.4.0a13`；`pyproject.toml` `dynamic = ["version"]`
- `the_new_world/config/env_binding.py` — 声明式 EnvBinding；专项回归 `tests/config/test_env_binding.py` 16 项
- `the_new_world/runtime/bootstrap/startup.py` `_apply_env_to_config` 从 100+ 行缩为 4 行
- `tests/` 重组为 11 个域目录（core/supervisor/memory/world/triggers/llm/runtime/observability/config/quality/smoke）
- `tests/quality/test_quality_baseline.py` 与 `tests/llm/test_cycle11_integration.py` 的 `parents[2]→parents[3]`；`tests/supervisor/test_cycle8_cleanup.py` 的 `_PROJECT_ROOT` 调整

测试现状：**524 passed, 3 skipped**（增加 16 项 env_binding 回归）。

## 周期十二落地速查（2026-04-29）

新增模块：
- `the_new_world/core/observability/turn_snapshot.py` — TurnSnapshot 数据载体
- `the_new_world/core/observability/trace_archive.py` — `.data/traces/<日期>/` 落盘
- `the_new_world/core/observability/bad_case_detector.py` — 7 条规则的坏样本检测
- `the_new_world/core/observability/bad_case_archive.py` — `.data/bad_cases/<日期>/<tag>/`
- `the_new_world/core/observability/trace_viewer.py` — brief / detailed / llm_only 渲染
- `the_new_world/core/observability/decision_explainer.py` — 中文决策解释（纯规则）

接入点：
- `the_new_world/runtime/orchestrator/runtime_orchestrator.py` — finally 阶段挂 `_maybe_archive_turn`
- `the_new_world/runtime/bootstrap/startup.py` — 默认创建 TraceArchive + BadCaseArchiver

CLI / 脚本：
- `the_new_world/cli/interactive_cli.py` — `/trace [N|--llm]`、`/view [turn]`、`/explain [turn]`、`/bad [tag]`
- `scripts/trace_view.py` — 独立浏览器 `--last / --turn / --explain / --bad / --tag`

测试：
- `the_new_world/tests/test_cycle12_observability.py` — 32 项全过

顺手修复：
- `_apply_env_to_config` 中 OPENAI_MODEL_CHEAP/STANDARD/TOP override 现在严格检查 `provider == "openai"`，不再无差别覆盖 SF 模型名（C12 上线即捕获）

测试现状：540 passed, 3 skipped。

## 周期十一落地速查（2026-04-29）

新增/修改文件：
- `the_new_world/prompts/prompt_registry.py` — `PromptTemplate` 加 `version`，自动 SHA256 hash
- `the_new_world/prompts/CHANGELOG.md` — Prompt 版本变更日志
- `the_new_world/llm/openai_compatible_provider.py` — 新增 `RetryConfig`，429/瞬时错误退避重试
- `the_new_world/llm/llm_config.py` — 新增 `retry_enabled` / `retry_max_429` / `retry_max_transient`
- `the_new_world/llm/tiered_provider.py` — 把 RetryConfig 透传到 OpenAICompatibleProvider
- `the_new_world/llm/llm_router.py` — trace 新增 `prompt_id/version/hash`、`retry_count/reasons`，按 `runtime_mode=prod` 时降级写 stderr 警告
- `the_new_world/runtime/bootstrap/startup.py` — `prod` 模式默认 strict_init=True；启动横幅；router 接收 runtime_mode
- `the_new_world/quality/scoring.py` — 4 维评分（JSON 格式 / 必填字段 / 长度合理 / 红线扫描）
- `baseline/scenarios.json` — 16 条覆盖 4 类场景的样本集
- `the_new_world/tests/test_quality_baseline.py` — 14 项评分器单测
- `the_new_world/tests/test_cycle11_integration.py` — 12 项集成测试（含真实 API skip）
- `scripts/collect_baseline_v0.py` — 真实 API 基线采集脚本
- `scripts/stress_simulate.py` — 50/100 轮压力预检脚本
- `pyproject.toml` — 注册 `integration` pytest mark

测试现状：473 passed, 3 skipped。Mock 端 50 轮压力 0 失败、内存增长 0.9 MB。
真实 API 验证（待人工触发）：见 `项目的未来规划.md` C11 出口标准 1/5/6。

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
