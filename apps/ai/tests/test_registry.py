import logging

import pytest

from app.core.config import Settings
from app.llm.registry import PLACEHOLDER_API_KEY, ModelRegistry


def _settings(**overrides: object) -> Settings:
    defaults: dict[str, object] = {
        "ai_manager_base_url": "https://api.minimax.io/v1",
        "ai_manager_api_key": "",
        "ai_manager_model": "MiniMax-M3.1-Flash",
        "ai_manager_fast_model": "MiniMax-M3",
        "ai_manager_reasoning_effort": "high",
        "ai_worker_base_url": "https://api.deepseek.com",
        "ai_worker_api_key": "",
        "ai_worker_model": "deepseek-v4-pro",
        "ai_worker_fast_model": "deepseek-flash",
        "ai_worker_reasoning_effort": "high",
        "ai_judge_base_url": "",
        "ai_judge_api_key": "",
        "ai_judge_model": "",
    }
    defaults.update(overrides)
    return Settings(**defaults)


def test_roles_resolve_to_the_configured_models() -> None:
    registry = ModelRegistry(_settings())

    assert registry.model_for("manager").model_name == "MiniMax-M3.1-Flash"
    assert registry.model_for("worker").model_name == "deepseek-v4-pro"
    assert registry.model_for("worker_fast").model_name == "deepseek-flash"


def test_manager_fast_uses_the_configured_fast_model() -> None:
    registry = ModelRegistry(_settings())
    fast = registry.model_for("manager_fast")

    assert fast.model_name == "MiniMax-M3"
    assert fast.base_url == "https://api.minimax.io/v1"
    assert registry.describe("manager_fast") == {
        "role": "manager_fast",
        "provider": "minimax",
        "model": "MiniMax-M3",
        "base_url": "https://api.minimax.io/v1",
    }


def test_manager_fast_falls_back_to_the_manager_when_unset() -> None:
    registry = ModelRegistry(_settings(ai_manager_fast_model=""))

    assert registry.model_for("manager_fast").model_name == "MiniMax-M3.1-Flash"
    assert registry.describe("manager_fast")["model"] == "MiniMax-M3.1-Flash"


def test_manager_uses_the_minimax_base_url_not_openai() -> None:
    manager = ModelRegistry(_settings()).model_for("manager")

    assert manager.base_url == "https://api.minimax.io/v1"
    assert "openai.com" not in manager.base_url


def test_judge_falls_back_to_the_worker_fast_model() -> None:
    judge = ModelRegistry(_settings()).model_for("judge")

    assert judge.model_name == "deepseek-flash"
    assert judge.base_url == "https://api.deepseek.com"


def test_judge_uses_its_own_config_when_set() -> None:
    registry = ModelRegistry(
        _settings(
            ai_judge_base_url="https://judge.example/v1",
            ai_judge_api_key="judge-key",
            ai_judge_model="judge-model",
        )
    )

    judge = registry.model_for("judge")

    assert judge.model_name == "judge-model"
    assert judge.base_url == "https://judge.example/v1"


def test_registry_is_lazy_and_builds_with_no_keys() -> None:
    registry = ModelRegistry(_settings())

    # No exception even though both keys are empty.
    manager = registry.model_for("manager")

    assert manager.openai_api_key.get_secret_value() == PLACEHOLDER_API_KEY


def test_invalid_role_is_rejected() -> None:
    registry = ModelRegistry(_settings())

    with pytest.raises(ValueError, match="unknown role"):
        registry.model_for("nope")  # type: ignore[arg-type]


def test_key_never_appears_in_repr_logs_or_describe(
    caplog: pytest.LogCaptureFixture,
) -> None:
    secret = "sk-test-super-secret"
    caplog.set_level(logging.INFO, logger="app.llm.registry")

    registry = ModelRegistry(_settings(ai_manager_api_key=secret))
    manager = registry.model_for("manager")
    described = registry.describe("manager")
    fast = registry.model_for("manager_fast")
    described_fast = registry.describe("manager_fast")

    assert secret not in repr(manager)
    assert secret not in str(manager)
    assert secret not in caplog.text
    assert secret not in repr(described)
    assert secret not in repr(fast)
    assert secret not in str(fast)
    assert secret not in repr(described_fast)
    assert "model_configured" in caplog.text
    assert described["role"] == "manager"
    assert described["provider"] == "minimax"
    assert described_fast["role"] == "manager_fast"
    assert described_fast["provider"] == "minimax"
    assert described_fast["model"] == "MiniMax-M3"
