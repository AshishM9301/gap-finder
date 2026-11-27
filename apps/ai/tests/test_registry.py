import logging

import pytest
from langchain_core.messages import HumanMessage

from app.core.config import Settings
from app.llm.registry import PLACEHOLDER_API_KEY, ModelRegistry, is_local_endpoint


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


# --- T-082: a local OpenAI-compatible backend is configuration, not code -------------------------


def test_a_local_backend_recognises_the_host_docker_name() -> None:
    assert is_local_endpoint("http://host.docker.internal:11434/v1")
    assert is_local_endpoint("http://localhost:11434/v1")
    assert is_local_endpoint("http://127.0.0.1:8000/v1")
    assert not is_local_endpoint("https://openrouter.ai/api/v1")


def test_a_local_backend_is_sent_no_unknown_fields() -> None:
    registry = ModelRegistry(
        _settings(
            ai_worker_base_url="http://host.docker.internal:11434/v1",
            ai_worker_model="qwen3-coder-32k:latest ",
        )
    )
    worker = registry.model_for("worker")
    payload = worker._get_request_payload([HumanMessage(content="hello")])

    assert worker.model_name == "qwen3-coder-32k:latest"  # trailing space trimmed
    assert "reasoning_effort" not in payload
    assert "thinking" not in payload
    assert "extra_body" not in payload
    assert registry.describe("worker")["provider"] == "local"


def test_a_remote_backend_keeps_the_role_specific_fields() -> None:
    worker = ModelRegistry(_settings()).model_for("worker")
    payload = worker._get_request_payload([HumanMessage(content="hello")])

    assert payload["reasoning_effort"] == "high"
    assert payload["extra_body"]["thinking"] == {"type": "enabled"}


def test_per_backend_flags_can_suppress_fields_on_a_remote_backend() -> None:
    registry = ModelRegistry(
        _settings(
            ai_worker_send_reasoning_effort=False,
            ai_worker_send_thinking=False,
        )
    )
    payload = registry.model_for("worker")._get_request_payload([HumanMessage(content="hello")])

    assert "reasoning_effort" not in payload
    assert "extra_body" not in payload


def test_no_key_works_for_manager_fast_and_a_local_backend(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="app.llm.registry")
    registry = ModelRegistry(_settings(ai_worker_base_url="http://host.docker.internal:11434/v1"))

    fast = registry.model_for("manager_fast")
    local = registry.model_for("worker")

    assert fast.openai_api_key.get_secret_value() == PLACEHOLDER_API_KEY
    assert local.openai_api_key.get_secret_value() == PLACEHOLDER_API_KEY
    assert "not-configured" not in caplog.text
    assert registry.describe("manager_fast")["provider"] == "minimax"
    assert registry.describe("worker")["provider"] == "local"
