# Prompt Changelog

> 本文档记录所有 Prompt 模板的变更历史。
> **任何修改 prompt 内容（system/developer/user）的 PR，必须同时更新对应模板的 `version` 字段并在此文档追加一行。**
> 不变更 version 而改内容会导致 SHA256 漂移而无法在 trace 中追溯，是禁止行为。

## 模板清单（截至 C11 起点）

| 模板名 | 当前版本 | 用途 | 任务类型 |
|-------|---------|------|---------|
| `response_builder` | v1 | 主对话回复 | response_generation |
| `proactive_response` | v1 | 主动消息生成 | proactive_response |
| `emotion_insight` | v1 | 情绪分析（JSON） | emotion_insight |
| `context_check` | v1 | 上下文检查（JSON） | context_check |

> 注：`PersonaPromptComposer` 是动态组装的人格 prompt，不在 PromptRegistry 中，由 `PersonaProfile` 直接管理。其内容变更走 `PERSONA_CONTRACT.md` 的版本流程。

## 变更记录

### 2026-04-28 — C11 起步基线

- 所有模板初始化为 `version="v1"`。
- 引入 SHA256 哈希自动计算（`PromptTemplate.prompt_hash`）。
- 引入 `PromptRegistry.manifest()` 用于一次性导出全部模板版本与 hash。
- LLMRouter 的 trace 新增字段 `prompt_id` / `prompt_version` / `prompt_hash`。
- 调用点更新（4 处）将 `template.metadata_dict()` 注入 `LLMRequest.metadata`：
  - `supervisor/modules/emotion_insight_module.py`
  - `supervisor/modules/context_check_module.py`
  - `runtime/foreground/response_builder.py`
  - `runtime/foreground/proactive_response_builder.py`

## 修改流程（必读）

1. 在对应 `*_prompt.py` 中修改 prompt 内容
2. 把该模板的 `version` 由 `vN` 升到 `v(N+1)`
3. 在本 CHANGELOG 追加一条变更记录，说明：
   - 改了什么（system / developer / user 中的哪一段）
   - 为什么改（动机、对应的体验问题或工程问题）
   - 影响面（哪些 task_type / 哪些场景受影响）
   - 是否需要重跑质量基线 `pytest the_new_world/tests/test_quality_baseline.py`
4. 重跑全部测试：`pytest`
5. 若改的是强 JSON 输出模板（`emotion_insight` / `context_check`），强烈建议在真实 API 下手测
   `python scripts/verify_llm_provider.py` 一遍

## 红线

- ❌ 不准修改 prompt 内容而保留同一 version。
- ❌ 不准 PromptRegistry 之外的代码动态拼接绕过模板（人格 composer 例外）。
- ❌ 不准在生产中使用未通过质量基线的 prompt 版本。
