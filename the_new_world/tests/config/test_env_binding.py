"""env_binding 单元测试。

确保声明式环境注入：
  - 命中 env 时正确写到配置树上的目标字段
  - filter_provider 严格过滤，不会无差别覆盖（C12 抓到的那类 bug 永远不再发生）
  - cast 失败、choices 失败、空字符串都安全地被跳过
"""

from dataclasses import dataclass, field

import pytest

from the_new_world.config.env_binding import (
    EnvBinding,
    LLM_BINDINGS,
    apply_bindings,
    apply_special_overrides,
)


@dataclass
class _Tier:
    model: str = ""
    temperature: float = 0.0
    max_tokens: int = 0


@dataclass
class _LLM:
    provider: str = "mock"
    base_url: str = ""
    api_key_env: str = ""
    runtime_mode: str = "dev"
    strict_init: bool = False
    timeout_seconds: int = 30
    cheap: _Tier = field(default_factory=_Tier)
    standard: _Tier = field(default_factory=_Tier)
    top: _Tier = field(default_factory=_Tier)


@dataclass
class _Cfg:
    llm: _LLM = field(default_factory=_LLM)


class TestApplyBindings:
    def test_simple_string_binding(self):
        cfg = _Cfg()
        bindings = [EnvBinding("MY_URL", "llm.base_url")]
        apply_bindings(cfg, bindings, env={"MY_URL": "https://x"})
        assert cfg.llm.base_url == "https://x"

    def test_int_cast(self):
        cfg = _Cfg()
        bindings = [EnvBinding("TIMEOUT", "llm.timeout_seconds", cast=int)]
        apply_bindings(cfg, bindings, env={"TIMEOUT": "60"})
        assert cfg.llm.timeout_seconds == 60

    def test_float_cast_failure_is_silently_skipped(self):
        cfg = _Cfg()
        bindings = [EnvBinding("TEMP", "llm.cheap.temperature", cast=float)]
        apply_bindings(cfg, bindings, env={"TEMP": "not-a-number"})
        assert cfg.llm.cheap.temperature == 0.0

    def test_empty_string_skipped_unless_allowed(self):
        cfg = _Cfg()
        cfg.llm.base_url = "default"
        bindings = [EnvBinding("URL", "llm.base_url")]
        apply_bindings(cfg, bindings, env={"URL": ""})
        assert cfg.llm.base_url == "default"

    def test_choices_filter_rejects_invalid(self):
        cfg = _Cfg()
        bindings = [EnvBinding("MODE", "llm.runtime_mode", cast=str.lower,
                               choices=("dev", "prod"))]
        apply_bindings(cfg, bindings, env={"MODE": "staging"})
        assert cfg.llm.runtime_mode == "dev"

    def test_choices_filter_accepts_valid(self):
        cfg = _Cfg()
        bindings = [EnvBinding("MODE", "llm.runtime_mode", cast=str.lower,
                               choices=("dev", "prod"))]
        apply_bindings(cfg, bindings, env={"MODE": "prod"})
        assert cfg.llm.runtime_mode == "prod"

    def test_filter_provider_blocks_when_mismatch(self):
        cfg = _Cfg()
        cfg.llm.provider = "siliconflow"
        cfg.llm.cheap.model = "Qwen-default"
        bindings = [EnvBinding("OPENAI_MODEL_CHEAP", "llm.cheap.model",
                               filter_provider="openai")]
        apply_bindings(cfg, bindings, env={"OPENAI_MODEL_CHEAP": "gpt-4o-mini"})
        assert cfg.llm.cheap.model == "Qwen-default"

    def test_filter_provider_passes_when_match(self):
        cfg = _Cfg()
        cfg.llm.provider = "openai"
        bindings = [EnvBinding("OPENAI_MODEL_CHEAP", "llm.cheap.model",
                               filter_provider="openai")]
        apply_bindings(cfg, bindings, env={"OPENAI_MODEL_CHEAP": "gpt-4o-mini"})
        assert cfg.llm.cheap.model == "gpt-4o-mini"

    def test_dotted_target_resolves_three_levels(self):
        cfg = _Cfg()
        bindings = [EnvBinding("M", "llm.cheap.max_tokens", cast=int)]
        apply_bindings(cfg, bindings, env={"M": "999"})
        assert cfg.llm.cheap.max_tokens == 999


class TestSpecialOverrides:
    def test_prod_mode_forces_strict_init_when_strict_unset(self):
        cfg = _Cfg()
        cfg.llm.runtime_mode = "prod"
        notes = apply_special_overrides(cfg, env={})
        assert cfg.llm.strict_init is True
        assert any("forced by runtime_mode=prod" in n for n in notes)

    def test_explicit_strict_false_overrides_prod_default(self):
        cfg = _Cfg()
        cfg.llm.runtime_mode = "prod"
        notes = apply_special_overrides(cfg, env={"STRICT_LLM_INIT": "false"})
        assert cfg.llm.strict_init is False

    def test_explicit_strict_true_in_dev_mode(self):
        cfg = _Cfg()
        cfg.llm.runtime_mode = "dev"
        apply_special_overrides(cfg, env={"STRICT_LLM_INIT": "true"})
        assert cfg.llm.strict_init is True

    def test_sf_api_key_routes_to_sf_env(self):
        cfg = _Cfg()
        cfg.llm.provider = "siliconflow"
        apply_special_overrides(cfg, env={"SILICONFLOW_API_KEY": "sk-xxx"})
        assert cfg.llm.api_key_env == "SILICONFLOW_API_KEY"

    def test_openai_api_key_does_not_apply_when_provider_is_sf(self):
        cfg = _Cfg()
        cfg.llm.provider = "siliconflow"
        cfg.llm.api_key_env = "ORIGINAL"
        apply_special_overrides(cfg, env={"OPENAI_API_KEY": "sk-yyy"})
        assert cfg.llm.api_key_env == "ORIGINAL"


class TestRegression_C12_SF_Override:
    """这一组测试专门盯着 C12 抓到的那类 bug：
    .env 里有 OPENAI_MODEL_* 但 provider=siliconflow 时，不能让 OpenAI 模型名
    覆盖 SF 模型名。"""

    def test_openai_model_does_not_override_siliconflow(self):
        cfg = _Cfg()
        cfg.llm.provider = "siliconflow"
        cfg.llm.cheap.model = "Qwen/Qwen2.5-7B-Instruct"
        env = {
            "SF_MODEL_CHEAP": "Qwen/Qwen2.5-7B-Instruct",
            "OPENAI_MODEL_CHEAP": "gpt-4o-mini",
        }
        apply_bindings(cfg, LLM_BINDINGS, env=env)
        assert cfg.llm.cheap.model == "Qwen/Qwen2.5-7B-Instruct"

    def test_openai_model_does_apply_when_provider_is_openai(self):
        cfg = _Cfg()
        cfg.llm.provider = "openai"
        env = {"OPENAI_MODEL_CHEAP": "gpt-4o-mini"}
        apply_bindings(cfg, LLM_BINDINGS, env=env)
        assert cfg.llm.cheap.model == "gpt-4o-mini"
