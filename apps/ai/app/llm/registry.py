"""Model registry: `model_for(role)` -> a configured OpenAI-compatible chat model.

Both providers speak the OpenAI API, so one client class covers them; only base_url, model and
reasoning settings differ. The registry is **lazy**: importing it or asking for a model never needs
an API key, and no provider call is made until `.invoke()`/`.ainvoke()` is used.

Facts: docs/research/01-minimax-api.md, 02-deepseek-api.md, 03-langchain-v1.md.
"""

import logging
from typing import Literal
from urllib.parse import urlparse

from app.core.config import Settings, get_settings
from app.llm.reasoning import ReasoningPreservingChatOpenAI

logger = logging.getLogger(__name__)

Role = Literal["manager", "manager_fast", "worker", "worker_fast", "judge"]

_ROLES: tuple[Role, ...] = ("manager", "manager_fast", "worker", "worker_fast", "judge")

# Never sent anywhere: no model call happens in this task. It exists so a fresh clone with empty
# keys can still build the registry (and therefore /health) instead of crashing at import.
PLACEHOLDER_API_KEY = "not-configured"

#: Hosts that mean "a model on this machine / the Docker host", not a paid provider. A local
#: OpenAI-compatible server (Ollama and friends) must not be sent fields it does not understand
# (T-082). `localhost` **inside a container is the container**; the host is host.docker.internal.
_LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1", "host.docker.internal"})


def is_local_endpoint(base_url: str) -> bool:
    """Whether a base URL points at a local OpenAI-compatible backend, not a paid provider."""
    try:
        return (urlparse(base_url).hostname or "").lower() in _LOCAL_HOSTS
    except ValueError:
        return False


class ProviderChatModel(ReasoningPreservingChatOpenAI):
    """ChatOpenAI with a `base_url` alias (the SDK field is `openai_api_base`)."""

    @property
    def base_url(self) -> str:
        return str(self.openai_api_base or "")


class ModelRegistry:
    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._models: dict[Role, ProviderChatModel] = {}

    def model_for(self, role: Role) -> ProviderChatModel:
        if role not in _ROLES:
            raise ValueError(f"unknown role {role!r}; expected one of {', '.join(_ROLES)}")

        model = self._models.get(role)
        if model is None:
            model = self._build(role)
            self._models[role] = model
            logger.info(
                "model_configured",
                extra={
                    "role": role,
                    "provider": self._provider(role, model),
                    "model": model.model_name,
                    "base_url": model.base_url,
                },
            )
        return model

    def describe(self, role: Role) -> dict[str, str]:
        """Safe, loggable description — never includes the key."""
        model = self.model_for(role)
        return {
            "role": role,
            "provider": self._provider(role, model),
            "model": model.model_name,
            "base_url": model.base_url,
        }

    def _provider(self, role: Role, model: ProviderChatModel | None = None) -> str:
        """What was actually configured — a local backend is never reported as MiniMax/DeepSeek."""
        endpoint = model if model is not None else self._models.get(role)
        if endpoint is not None and is_local_endpoint(endpoint.base_url):
            return "local"
        if role in ("manager", "manager_fast"):
            return "minimax"
        if role == "judge" and self._settings.judge_is_configured:
            return "custom"
        return "deepseek"

    def _manager_client(self, model: str) -> ProviderChatModel:
        return self._client(
            base_url=self._settings.ai_manager_base_url,
            api_key=self._settings.ai_manager_api_key,
            model=model,
            reasoning_effort=self._settings.ai_manager_reasoning_effort,
            # MiniMax-M3.1-Flash always thinks; M3.1-Flash rejects thinking:disabled.
            extra_body=None,
            send_reasoning_effort=self._settings.ai_manager_send_reasoning_effort,
        )

    def _build(self, role: Role) -> ProviderChatModel:
        if role == "manager":
            return self._manager_client(self._settings.ai_manager_model)

        if role == "manager_fast":
            # T-071: the narrative's polish runs on the cheap manager when one is configured.
            # An empty setting means "use the manager" — the registry never invents a model.
            fast = self._settings.ai_manager_fast_model.strip()
            if not fast:
                return self._build("manager")
            return self._manager_client(fast)

        if role in ("worker", "worker_fast"):
            model = (
                self._settings.ai_worker_model
                if role == "worker"
                else self._settings.ai_worker_fast_model
            )
            return self._client(
                base_url=self._settings.ai_worker_base_url,
                api_key=self._settings.ai_worker_api_key,
                model=model,
                reasoning_effort=self._settings.ai_worker_reasoning_effort,
                extra_body={"thinking": {"type": "enabled"}},
                send_reasoning_effort=self._settings.ai_worker_send_reasoning_effort,
                send_thinking=self._settings.ai_worker_send_thinking,
            )

        if self._settings.judge_is_configured:
            return self._client(
                base_url=self._settings.ai_judge_base_url,
                api_key=self._settings.ai_judge_api_key,
                model=self._settings.ai_judge_model,
                reasoning_effort=None,
                extra_body=None,
            )

        # Judge falls back to the worker's fast model when AI_JUDGE_* is empty.
        return self._client(
            base_url=self._settings.ai_worker_base_url,
            api_key=self._settings.ai_worker_api_key,
            model=self._settings.ai_worker_fast_model,
            reasoning_effort=self._settings.ai_worker_reasoning_effort,
            extra_body=None,
            send_reasoning_effort=self._settings.ai_worker_send_reasoning_effort,
        )

    @staticmethod
    def _client(
        *,
        base_url: str,
        api_key: str,
        model: str,
        reasoning_effort: str | None,
        extra_body: dict[str, object] | None,
        send_reasoning_effort: bool = True,
        send_thinking: bool = True,
    ) -> ProviderChatModel:
        # Measured (T-082): Ollama accepts unknown fields and ignores them (200), but other
        # local servers reject them with a 400 — so they are not sent to any local host. A
        # trailing space in a model name breaks the request. Neither is a code change for the
        # operator — both are configuration (T-082).
        model = model.strip()
        if is_local_endpoint(base_url):
            reasoning_effort, extra_body = None, None
        else:
            if not send_reasoning_effort:
                reasoning_effort = None
            if not send_thinking:
                extra_body = None
        return ProviderChatModel(
            model=model,
            base_url=base_url.strip(),
            api_key=api_key or PLACEHOLDER_API_KEY,
            reasoning_effort=reasoning_effort,
            extra_body=extra_body,
        )


_registry = ModelRegistry()


def model_for(role: Role) -> ProviderChatModel:
    return _registry.model_for(role)
