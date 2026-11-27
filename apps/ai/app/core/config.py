from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-backed settings. Names match `.env.example`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "gap-finder-ai"
    app_version: str = "0.1.0"
    log_level: str = "INFO"

    database_url: str = "postgresql+asyncpg://gapfinder:gapfinder@postgres:5432/gapfinder"
    redis_url: str = "redis://redis:6379/0"
    data_dir: str = "./data"

    # manager (MiniMax)
    ai_manager_base_url: str = "https://api.minimax.io/v1"
    ai_manager_api_key: str = ""
    ai_manager_model: str = "MiniMax-M3.1-Flash"
    ai_manager_fast_model: str = "MiniMax-M3"
    ai_manager_reasoning_effort: str = "high"
    # Per-backend knobs (T-082). A local OpenAI-compatible server may reject fields a paid
    # provider expects; false means "never send this field". A local URL is detected and the fields
    # are omitted regardless, but the flags also cover a remote server that does not advertise them.
    ai_manager_send_reasoning_effort: bool = True

    # worker (DeepSeek)
    ai_worker_base_url: str = "https://api.deepseek.com"
    ai_worker_api_key: str = ""
    ai_worker_model: str = "deepseek-v4-pro"
    ai_worker_fast_model: str = "deepseek-flash"
    ai_worker_reasoning_effort: str = "high"
    ai_worker_send_reasoning_effort: bool = True
    ai_worker_send_thinking: bool = True

    # judge — empty means "reuse the worker's fast model"
    ai_judge_base_url: str = ""
    ai_judge_api_key: str = ""
    ai_judge_model: str = ""

    # embeddings are off in v1
    ai_embedding_base_url: str = ""
    ai_embedding_api_key: str = ""
    ai_embedding_model: str = ""
    ai_embedding_dim: int = 1536

    # budget guards. The model-call cap is the runaway-retry guard now that the extraction is on
    # its way to deterministic code: a normal job spends a handful of calls, so hitting the cap
    # means a loop, not a big document (T-071). The work-item cap bounds the deterministic work a
    # pathological JD can ask for (500 requirements must not mean 500 scans).
    ai_max_model_calls_per_job: int = 12
    ai_max_work_items_per_job: int = 200
    ai_max_tool_calls_per_job: int = 8

    # extraction chains (T-029c): total attempts, so 2 = one repair pass. 1 disables the retry.
    ai_chain_max_attempts: int = 2

    # cost table (USD per 1M tokens); 0 means "price unknown" and records a zero cost
    ai_manager_input_cost_per_mtok: float = 0
    ai_manager_output_cost_per_mtok: float = 0
    ai_worker_input_cost_per_mtok: float = 0
    ai_worker_output_cost_per_mtok: float = 0

    # parser bounds (T-021)
    parser_max_bytes: int = 20 * 1024 * 1024
    parser_max_pages: int = 100
    parser_ocr_max_pages: int = 20
    parser_ocr_dpi: int = 200
    parser_ocr_language: str = "eng"

    # boilerplate removal (T-061): how many non-empty lines at the top and bottom of each page may
    # be a repeating header/footer. 0 on both disables the pass entirely.
    parser_boilerplate_header_lines: int = 3
    parser_boilerplate_footer_lines: int = 3

    # retrieval chunking (T-022)
    chunk_max_chars: int = 1200
    chunk_overlap_chars: int = 0

    # jobs / worker (T-023)
    job_lease_seconds: int = 60
    job_max_attempts: int = 2
    job_sweep_seconds: int = 30
    sse_keepalive_seconds: float = 15.0

    # chains (T-024, T-063): the most a chain reads from one document, in characters. 48 000 is
    # about 12 000 tokens - the input side of one call - and T-060 measured the whole document at
    # ~3 000 tokens, ~1 % of a call: prompt size is not what costs the analysis its minutes (the
    # number of **calls** is), so a long CV is read whole instead of being cut at 12 000 and turned
    # into false gaps. The cut itself is section-aligned now (`chains.support.read_window`), which
    # is the actual fix; the number only decides how often it bites.
    profile_max_chars: int = 48000

    # chains (T-025, T-063)
    requirements_max_chars: int = 48000

    # the ambiguity triage (T-066): the judgement call sees only the spans a rule cannot read, never
    # the document. The cap keeps that one call small — when the triage hands it more, the extra
    # spans are excluded and named (the triggers are too broad, not the prompt too short).
    ambiguity_max_spans: int = 12
    ambiguity_context_chars: int = 600

    dependency_timeout_seconds: float = 2.5

    @property
    def judge_is_configured(self) -> bool:
        return bool(self.ai_judge_base_url and self.ai_judge_api_key and self.ai_judge_model)


@lru_cache
def get_settings() -> Settings:
    return Settings()
