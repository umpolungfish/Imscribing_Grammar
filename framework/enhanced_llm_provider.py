"""
Enhanced LLM Provider Factory with Multi-Provider Support for AjintK (Async Version)

Provider defaults are loaded from provider_defaults.yaml configuration file.
"""
import os
import re
import json
import logging
import httpx
import asyncio
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type, retry_if_exception

from .llm_provider_abc import LLMProvider

logger = logging.getLogger(__name__)

# Reasoning-token toggle. IG_THINK is the name across the repos (MODOT_THINK
# still reads); auto.py --thinking sets this module global directly. Default ON:
# the agent loop has a THINK phase, and with reasoning disabled the template
# emits a closed <think></think> before the model writes a token, so that phase
# produces nothing — which is exactly how every winding came to log an empty
# THINK line.
# What "uncapped" means for an in-process generate, which needs a number.
_LOCAL_UNCAPPED_MAX_TOKENS = 262144


def _thinking_default() -> bool:
    """OFF unless asked. This global governs the ob3ect design call, whose --thinking
    flag is documented as default off and which sets this to True only when the flag
    is given. Defaulting it ON sent the local kernel's whole output into a think
    block, so `--raw` returned the empty text after `</think>`, the design call
    parsed nothing, and with --retries at its default of infinity it re-asked
    forever. The agent loop does NOT read this — it has its own IG_THINK reader and
    is on by default there, where a THINK phase is the point.

    An explicit IG_THINK=1 still turns it on here.
    """
    import os as _os
    raw = (_os.environ.get("IG_THINK") or _os.environ.get("MODOT_THINK") or "").strip().lower()
    return raw in ("1", "true", "on", "yes")


enable_thinking: bool = _thinking_default()


class ProviderResponseError(RuntimeError):
    """A provider failure carried inside an HTTP-success response."""

    def __init__(self, message: str, code=None):
        super().__init__(message)
        try:
            self.code = int(code)
        except (TypeError, ValueError):
            self.code = None


# Common retry configuration for all providers
def _is_retryable_http_error(exc: BaseException) -> bool:
    if isinstance(exc, ProviderResponseError):
        return exc.code == 429 or (exc.code is not None and exc.code >= 500)
    if isinstance(exc, httpx.HTTPStatusError):
        # 4xx client errors (except 429 rate-limit) are permanent — don't retry
        return exc.response.status_code == 429 or exc.response.status_code >= 500
    return False

llm_retry = retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=1, min=4, max=60),
    retry=(
        retry_if_exception_type(httpx.RequestError) |
        retry_if_exception_type(asyncio.TimeoutError) |
        retry_if_exception(_is_retryable_http_error)
    ),
    reraise=True
)

# Provider defaults cache (loaded lazily from config)
_provider_defaults: Optional[Dict[str, Any]] = None


def _load_provider_defaults() -> Dict[str, Any]:
    """Load provider defaults from YAML config file."""
    global _provider_defaults

    if _provider_defaults is not None:
        return _provider_defaults

    # Try to load from provider_defaults.yaml
    config_paths = [
        Path(__file__).parent.parent / "provider_defaults.yaml",
        Path(__file__).parent / "provider_defaults.yaml",
        Path.cwd() / "provider_defaults.yaml",
    ]

    for config_path in config_paths:
        if config_path.exists():
            try:
                import yaml
                with open(config_path, "r") as f:
                    config = yaml.safe_load(f) or {}
                    _provider_defaults = config.get("providers", {})
                    logger.info(f"Loaded provider defaults from {config_path}")
                    return _provider_defaults
            except Exception as e:
                logger.warning(f"Error loading provider config from {config_path}: {e}")

    # Fallback to built-in defaults
    _provider_defaults = {
        "anthropic": {
            "default_model": "claude-sonnet-4-5-20250929",
            "base_url": "https://api.anthropic.com",
        },
        "deepseek": {
            "default_model": "deepseek-v4-pro",
            "base_url": "https://api.deepseek.com/chat/completions",
        },
        "qwen": {
            "default_model": "qwen3-max",
            "base_url": "https://api.mulerouter.ai/vendors/openai/v1/chat/completions",
        },
        "mistral": {
            "default_model": "codestral-2508",
            "base_url": "https://api.mistral.ai",
        },
        "google": {
            "default_model": "gemini-flash-latest",  # -latest: an exp/dated slug retires and 404s
            "base_url": "https://generativelanguage.googleapis.com",
        },
        "openrouter": {
            "default_model": "deepseek/deepseek-chat",
            "base_url": "https://openrouter.ai/api/v1/chat/completions",
        },
        "orcarouter": {
            "default_model": "orcarouter/auto",
            "base_url": "https://api.orcarouter.ai/v1/chat/completions",
        },
        "groq": {
            "default_model": "llama-3.3-70b-versatile",
            "base_url": "https://api.groq.com/openai/v1/chat/completions",
        },
        "nvidia": {
            "default_model": "mistralai/mistral-large-4-1t-a52b",
            "base_url": "https://integrate.api.nvidia.com/v1/chat/completions",
        },
    }
    logger.info("Using built-in provider defaults")
    return _provider_defaults


def _sampling_card(model_path: str) -> dict:
    """The sampling a local model's own card asks for, keyed off its path.

    Qwen3 and Qwen3.5 differ and the difference is not cosmetic: 3.5 thinks at
    temperature 1.0 and asks for a presence penalty of 1.5 where 3 asked for
    none. An unrecognized checkpoint gets Qwen3's numbers, the conservative pair.
    """
    name = (model_path or "").lower()
    if "qwen3.5" in name or "qwen3_5" in name or "qwen35" in name:
        return {"think_temp": 1.0, "instruct_temp": 0.7, "top_p": 0.8, "top_k": 20,
                "presence_penalty": 1.5}
    return {"think_temp": 0.6, "instruct_temp": 0.7, "top_p": 0.8, "top_k": 20,
            "presence_penalty": 0.0}


# Device selection lives in one place, ig_devices, so `ask --provider local`,
# this loader and the training scripts all answer to the same IG_DEVICES.
from .ig_devices import cpu_forced as _cpu_forced, devices as ig_devices, device_plan as ig_device_plan, attn_implementation as _attn_impl, warmup_devices as _warmup_devices  # noqa: F401


def _get_default_model(provider: str) -> str:
    """Get default model for a provider from config."""
    defaults = _load_provider_defaults()
    provider_config = defaults.get(provider, {})
    model = provider_config.get("default_model")
    if model:
        return model
    # No silent cross-provider default. A model slug is provider-scoped, so
    # handing back some other vendor's slug turns a missing entry into a 404
    # against a healthy endpoint and hides the real fault, which is that this
    # provider has no default configured.
    raise ValueError(
        f"provider '{provider}' has no default_model configured; add one to the "
        f"provider defaults rather than inheriting another provider's slug"
    )

class AnthropicProvider(LLMProvider):
    """LLM Provider for Anthropic's Claude models (Async)."""

    def __init__(self, api_key: str, model: Optional[str] = None):
        super().__init__()
        self.api_key = api_key
        # Use config-driven default if model not specified
        self.model = model or _get_default_model("anthropic")
        self.client = None

        if not self.api_key or self.api_key == "YOUR_ANTHROPIC_API_KEY_HERE":
            raise ValueError("Anthropic API key is not configured properly.")

    @llm_retry
    async def query(self, prompt: str, **kwargs) -> str:
        temp = kwargs.get("temperature", 0.7)
        max_tokens = kwargs.get("max_tokens", 4096)
        system = kwargs.get("system", "You are a helpful assistant.")

        cached_response = await self.get_cached_response(prompt, model=self.model, temperature=temp, max_tokens=max_tokens)
        if cached_response:
            return cached_response

        from anthropic import AsyncAnthropic

        if self.client is None:
            self.client = AsyncAnthropic(api_key=self.api_key)

        try:
            message = await self.client.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                temperature=temp,
                system=system,
                messages=[{"role": "user", "content": prompt}]
            )

            content = message.content[0].text if message.content else ""
            await self.cache_response(prompt, content, model=self.model, temperature=temp, max_tokens=max_tokens)
            return content
        except Exception as e:
            logger.error(f"Error during Anthropic API call: {e}")
            raise


class GoogleProvider(LLMProvider):
    """LLM Provider for Google's Gemini models (Async)."""

    def __init__(self, api_key: str, model: Optional[str] = None):
        super().__init__()
        self.api_key = api_key
        # Use config-driven default if model not specified
        self.model_name = model or _get_default_model("google")
        self.client = None

        if not self.api_key or self.api_key == "YOUR_GOOGLE_API_KEY_HERE":
            raise ValueError("Google API key is not configured properly.")

    @llm_retry
    async def query(self, prompt: str, **kwargs) -> str:
        cached_response = await self.get_cached_response(prompt, model=self.model_name)
        if cached_response:
            return cached_response

        # Use new google.genai package (google.generativeai is deprecated)
        from google.genai import Client

        if self.client is None:
            self.client = Client(api_key=self.api_key)

        try:
            response = await self.client.aio.models.generate_content(
                model=self.model_name,
                contents=prompt
            )
            content = response.text if response.text else ""

            await self.cache_response(prompt, content, model=self.model_name)
            return content
        except Exception as e:
            logger.error(f"Error during Google API call: {e}")
            raise


class HttpProvider(LLMProvider):
    """Base class for HTTP-based providers like DeepSeek and Qwen (Async)."""

    def __init__(self, api_key: str, model: Optional[str], base_url: str, provider_name: str):
        super().__init__()
        self.api_key = api_key
        self.provider_name = provider_name
        # Use config-driven default if model not specified
        self.model = model or _get_default_model(provider_name)
        self.base_url = base_url
        # Local loopback servers accept (and need) fields the cloud vendors reject.
        self.local_http = provider_name in (
            "vllm", "llama-server", "llamacpp", "ollama",
            "lm-studio", "lmstudio", "local-http",
        )

    def _check_response_error(self, payload):
        if isinstance(payload, dict) and payload.get("error") is not None:
            error = payload["error"]
            code = error.get("code") if isinstance(error, dict) else None
            detail = error.get("message", "unspecified provider error") if isinstance(error, dict) else str(error)
            metadata = error.get("metadata") if isinstance(error, dict) else None
            upstream = metadata.get("provider_name") if isinstance(metadata, dict) else None
            location = f"{self.provider_name}/{self.model}"
            if upstream:
                location += f" (upstream {upstream})"
            raise ProviderResponseError(f"{location}: provider error {code}: {str(detail)[:800]}", code)

    def _response_content(self, response):
        location = f"{self.provider_name}/{self.model}"
        try:
            payload = response.json()
        except ValueError as exc:
            raise ProviderResponseError(
                f"{location}: HTTP {response.status_code} returned a non-JSON completion"
            ) from exc
        self._check_response_error(payload)
        choices = payload.get("choices") if isinstance(payload, dict) else None
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            fields = ", ".join(sorted(payload)) if isinstance(payload, dict) else type(payload).__name__
            raise ProviderResponseError(
                f"{location}: HTTP {response.status_code} returned no completion choices (fields: {fields})"
            )
        choice = choices[0]
        self._check_response_error(choice)
        message = choice.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise ProviderResponseError(
                f"{location}: API returned no text content (finish_reason={choice.get('finish_reason', 'unknown')!r})"
            )
        return content

    @llm_retry
    async def query(self, prompt: str, **kwargs) -> str:
        temp = kwargs.get("temperature", 0.7)
        # `None` means UNCAPPED: the field is left out of the payload entirely so
        # the model answers to its own limit. A design or proof call that hits a
        # 4096-token ceiling comes back truncated, and truncated JSON reads as
        # "the provider returned no text" three layers up — which is how a
        # working key looks like a dead lane.
        max_tokens = kwargs.get("max_tokens", 4096)
        system = kwargs.get("system")
        # Clamp temperature to valid range (max 2.0 for most providers including Gemini)
        MAX_TEMP = 2.0
        if temp > MAX_TEMP:
            logger.warning(
                f"Temperature {temp} exceeds max {MAX_TEMP} for {self.provider_name}/{self.model}. "
                f"Clamping to {MAX_TEMP}."
            )
            temp = MAX_TEMP

        cached_response = await self.get_cached_response(prompt, model=self.model, temperature=temp, max_tokens=max_tokens)
        if cached_response:
            return cached_response

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        data = {
            "model": self.model,
            "messages": messages,
            "temperature": temp,
        }
        if max_tokens is not None:
            data["max_tokens"] = max_tokens
        # A local OpenAI-compatible server running a thinking model (llama.cpp
        # serving Qwen3.5) writes its chain of thought into `reasoning_content`
        # and leaves `content` EMPTY until it finishes. Under a cap the answer
        # never arrives at all: finish_reason=length, content="". That is the
        # failure `_thinking_default` already documents for the local kernel —
        # the design call parses nothing and retries forever — reaching the HTTP
        # route, which never carried the switch. `chat_template_kwargs` is the
        # llama.cpp/vLLM spelling; it is sent ONLY to local servers because the
        # cloud vendors 400 on unknown fields, the same reason `reasoning` is
        # not in this shared payload.
        if getattr(self, "local_http", False):
            data["chat_template_kwargs"] = {"enable_thinking": bool(enable_thinking)}
        # NOTE: no reasoning switch here. `reasoning`/`reasoning_effort` is OpenRouter's
        # unified field and DeepSeek's own API 400s on it, so it is NOT vendor-neutral and
        # cannot live in the shared payload. OpenRouterProvider sends it; see there.
        # Streaming: the caller passes on_token and gets each delta as it lands.
        # The full text is still returned, so every caller downstream — the JSON
        # extractor, the cache — is unchanged; streaming is a view of the same
        # answer, not a different path through it.
        on_token = kwargs.get("on_token")
        if on_token is not None:
            data["stream"] = True
            chunks: List[str] = []
            async with httpx.AsyncClient(timeout=None) as client:
                async with client.stream("POST", self.base_url, headers=headers, json=data) as resp:
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        payload = line[5:].strip()
                        if payload == "[DONE]":
                            break
                        try:
                            evt = json.loads(payload)
                        except Exception:
                            continue
                        self._check_response_error(evt)
                        for choice in evt.get("choices") or []:
                            piece = (choice.get("delta") or {}).get("content")
                            if piece:
                                chunks.append(piece)
                                on_token(piece)
            content = "".join(chunks)
            if not content:
                raise ValueError("stream produced no content")
            await self.cache_response(prompt, content, model=self.model,
                                      temperature=temp, max_tokens=max_tokens)
            return content

        try:
            # No deadline on the non-streaming path either. Sixty seconds is
            # shorter than a design call, and a timeout here returns empty text
            # rather than an error, so the failure arrives disguised.
            async with httpx.AsyncClient(timeout=None) as client:
                response = await client.post(self.base_url, headers=headers, json=data)
                response.raise_for_status()

                content = self._response_content(response)

                # Strip <think>...</think> reasoning blocks (Grok, DeepSeek-R1, etc.)
                content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()

                await self.cache_response(prompt, content, model=self.model, temperature=temp, max_tokens=max_tokens)
                return content
        except Exception as e:
            logger.error(f"Error during API call to {self.base_url}: {e}")
            raise


class DeepSeekProvider(HttpProvider):
    def __init__(self, api_key: str, model: Optional[str] = None):
        # Use the official OpenAI-compatible endpoint. DeepSeek accepts both
        # https://api.deepseek.com/chat/completions and /v1 variant.
        model = model or "deepseek-v4-pro"
        super().__init__(api_key, model, "https://api.deepseek.com/chat/completions", "deepseek")


class QwenProvider(HttpProvider):
    def __init__(self, api_key: str, model: Optional[str] = None):
        super().__init__(api_key, model, "https://api.mulerouter.ai/vendors/openai/v1/chat/completions", "qwen")


class GroqProvider(HttpProvider):
    """Groq — OpenAI-compatible, LPU inference (very low latency). API key: GROQ_API_KEY.
    Model slugs may carry a vendor prefix (moonshotai/kimi-k2-instruct,
    openai/gpt-oss-120b); the slash is part of the id and is not stripped."""
    def __init__(self, api_key: str, model: Optional[str] = None):
        model = model or "llama-3.3-70b-versatile"
        super().__init__(api_key, model, "https://api.groq.com/openai/v1/chat/completions", "groq")


class KiloProvider(HttpProvider):
    """Kilo Code / Kilo AI Gateway — OpenAI-compatible gateway. API key: KILO_API_KEY."""
    def __init__(self, api_key: str, model: Optional[str] = None):
        super().__init__(api_key, model, "https://api.kilo.ai/api/gateway/chat/completions", "kilo")


class NvidiaProvider(HttpProvider):
    """NVIDIA NIM (integrate.api.nvidia.com) — OpenAI-compatible. Key: NVIDIA_API_KEY.

    Model ids are vendor-qualified slugs (mistralai/mistral-large-4-1t-a52b); the
    slash is part of the id and must not be stripped. Reasoning is requested via
    `reasoning_effort` at the body top level, which HttpProvider does not send;
    this provider overrides query only to add it.
    """
    def __init__(self, api_key: str, model: Optional[str] = None):
        model = model or _get_default_model("nvidia")
        super().__init__(api_key, model, "https://integrate.api.nvidia.com/v1/chat/completions", "nvidia")


class OpenRouterProvider(HttpProvider):
    """OpenRouter — OpenAI-compatible gateway to 200+ models. API key: OPENROUTER_API_KEY."""
    def __init__(self, api_key: str, model: Optional[str] = None):
        super().__init__(api_key, model, "https://openrouter.ai/api/v1/chat/completions", "openrouter")

    @llm_retry
    async def query(self, prompt: str, **kwargs) -> str:
        temp = kwargs.get("temperature", 0.7)
        max_tokens = kwargs.get("max_tokens", 4096)
        system = kwargs.get("system")
        # Clamp temperature to valid range (max 2.0 for most models on OpenRouter)
        MAX_TEMP = 2.0
        if temp > MAX_TEMP:
            logger.warning(
                f"Temperature {temp} exceeds max {MAX_TEMP} for openrouter/{self.model}. "
                f"Clamping to {MAX_TEMP}."
            )
            temp = MAX_TEMP

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
            "HTTP-Referer": os.environ.get("OPENROUTER_REFERER", "https://github.com/umpolungfish/imscrbgrmr"),
            "X-Title": "Imscribing Grammar",
        }

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        data = {
            "model": self.model,
            "messages": messages,
            "temperature": temp,
        }
        if max_tokens is not None:
            data["max_tokens"] = max_tokens
        # A trivial call (e.g. the guided imscribe pick: reply with a number) does not need a
        # reasoning model to think — that just burns the budget and stalls. Turn reasoning off
        # for it via OpenRouter's unified switch; models that always reason ignore it harmlessly.
        if kwargs.get("reasoning_off"):
            data["reasoning"] = {"enabled": False}

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(self.base_url, headers=headers, json=data)
                response.raise_for_status()
                content = self._response_content(response)
                content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()
                return content
        except httpx.HTTPStatusError as e:
            try:
                body = e.response.text[:800] if e.response else "no body"
            except Exception:
                body = "unreadable"
            # The comment above assumed "models that always reason ignore [reasoning:off]
            # harmlessly" — false for endpoints that make reasoning mandatory: they 400
            # instead of ignoring the switch. That's not a transient failure the @llm_retry
            # wrapper should burn attempts re-sending identically; it's a fixed request-shape
            # mismatch, so drop the switch once and resend rather than failing the call.
            if (
                e.response is not None
                and e.response.status_code == 400
                and "reasoning" in data
                and "reasoning is mandatory" in body.lower()
            ):
                logger.warning(
                    f"openrouter/{self.model} makes reasoning mandatory — retrying "
                    "without the reasoning:off switch instead of failing the call."
                )
                data.pop("reasoning", None)
                async with httpx.AsyncClient(timeout=120.0) as client:
                    response = await client.post(self.base_url, headers=headers, json=data)
                    response.raise_for_status()
                    content = self._response_content(response)
                    content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()
                    return content
            logger.error(f"HTTP {e.response.status_code} from {self.base_url}: {body}")
            raise


class OrcaRouterProvider(OpenRouterProvider):
    """OrcaRouter — OpenAI-compatible meta-router gateway. API key: ORCAROUTER_API_KEY.

    Same request shape as OpenRouter (both are OpenAI-compatible routers), so
    this reuses OpenRouterProvider.query unchanged: temperature clamp, streaming
    absence check, `<think>` strip and the mandatory-reasoning 400 retry all
    apply. The only differences are the endpoint and the default model slug.
    """
    def __init__(self, api_key: str, model: Optional[str] = None):
        HttpProvider.__init__(
            self, api_key, model,
            "https://api.orcarouter.ai/v1/chat/completions",
            "orcarouter",
        )


class LocalProvider(LLMProvider):
    """Local inference served by the Rust kernel — no API key, no second model.

    The kernel lives in Rust. Its local inference is candle running IN-PROCESS
    inside `ask_native` (ask_native/src/local.rs). To route the local model the
    SAME way MoDoT does, ob3ect does not load its own copy in Python/transformers
    — it shells out to the `ask` binary in raw mode:

        ask --provider local --raw --system <sys> --ask <prompt>

    so every `--provider local` completion is produced by the identical candle
    engine the organism uses. One brain, owned by the kernel; Python only calls
    it. (The former in-process transformers path is retained below, renamed and
    unused, in case a pure-Python fallback is ever wanted.)

    Binary resolution:
      1. MODOT_ASK_BIN env var
      2. ~/imsgct/MoDoT/ask   (the wrapper that builds/execs the native binary)

    The model the kernel loads is selected on the Rust side via
    IG_LOCAL_MODEL_DIR (default /home/mrnob0dy666/imsgct/.modelz/q38/Q3p8.gguf, ask_native/src/local.rs), and
    the cards it runs on via IG_DEVICES — with two cards open the model is SPLIT
    across them layer by layer;
    ob3ect does not second-guess it, which is exactly what "routed the same"
    means. NOTE: the native binary must be built WITH the local provider —
    `cargo build --release --features local,cuda` (a plain build strips it).
    """

    # Retained only as the identity string for the response cache key and for the
    # renamed pure-Python fallback below. The kernel resolves the real model dir.
    DEFAULT_MODEL_PATH = "/home/mrnob0dy666/imsgct/.modelz/q38/Q3p8.gguf"

    DEFAULT_ASK_BIN = "~/imsgct/MoDoT/ask"

    # Class-level singleton state (used only by the renamed transformers fallback)
    _model = None
    _tokenizer = None
    _loaded_path: Optional[str] = None
    _load_lock = None  # threading.Lock, created on first use

    def __init__(self, model_path: Optional[str] = None, use_nested_tensor: bool = False):
        super().__init__()
        self.ask_bin = str(
            Path(os.getenv("MODOT_ASK_BIN") or self.DEFAULT_ASK_BIN).expanduser()
        )
        raw = (
            model_path
            or os.getenv("IG_LOCAL_MODEL_DIR") or os.getenv("LOCAL_MODEL_PATH")
            or os.getenv("MODOT_LOCAL_MODEL_DIR")
            or self.DEFAULT_MODEL_PATH
        )
        self.model_path = str(Path(raw).expanduser())
        self.use_nested_tensor = use_nested_tensor

    def _ensure_loaded(self) -> None:
        import threading
        if LocalProvider._load_lock is None:
            LocalProvider._load_lock = threading.Lock()
        if LocalProvider._loaded_path == self.model_path:
            return
        with LocalProvider._load_lock:
            if LocalProvider._loaded_path == self.model_path:
                return
            import os, torch
            from transformers import AutoModelForCausalLM, AutoTokenizer

            # Set env vars before any CUDA init (must precede torch.cuda calls).
            os.environ.setdefault("CUDA_DEVICE_ORDER", "PCI_BUS_ID")
            os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "max_split_size_mb:512")
            os.environ.setdefault("OMP_NUM_THREADS", "8")
            os.environ.setdefault("TORCH_CUDNN_V8_API_ENABLED", "1")
            os.environ.setdefault("CUDA_LAUNCH_BLOCKING", "0")

            if not Path(self.model_path).exists():
                raise FileNotFoundError(
                    f"Local model path not found: {self.model_path}. "
                    f"Set IG_LOCAL_MODEL_DIR env var or pass model_path= to LocalProvider."
                )

            logger.info(f"Loading local model from {self.model_path} ...")

            tok = AutoTokenizer.from_pretrained(
                self.model_path, trust_remote_code=True, local_files_only=True,
                use_fast=False,
            )
            # Merged QLoRA models often lose chat_template from tokenizer_config.json.
            # Try to recover it from the base model recorded in config.json /
            # adapter_config.json.
            if tok.chat_template is None:
                import json as _j
                _base_name: Optional[str] = None
                for _cfg_name in ("config.json", "adapter_config.json"):
                    _cfg_p = Path(self.model_path) / _cfg_name
                    if _cfg_p.exists():
                        with open(_cfg_p) as _f:
                            _d = _j.load(_f)
                        _base_name = _d.get("_name_or_path") or _d.get("base_model_name_or_path")
                        if _base_name:
                            break
                if _base_name:
                    try:
                        _btok = AutoTokenizer.from_pretrained(
                            _base_name, trust_remote_code=True, local_files_only=True,
                        )
                        if _btok.chat_template:
                            tok.chat_template = _btok.chat_template
                            logger.info(f"Recovered chat_template from base model: {_base_name}")
                    except Exception as _e:
                        logger.warning(
                            f"Could not recover chat_template from '{_base_name}' ({_e}). "
                            f"Fix: from the base tokenizer run "
                            f"tok.save_pretrained('{self.model_path}')."
                        )
                else:
                    logger.warning(
                        "tokenizer.chat_template is None and no base model name found in "
                        "config.json / adapter_config.json. apply_chat_template will fail."
                    )
            device_map, max_memory = ig_device_plan(logger)

            # 4-bit BitsAndBytes quantization — off by default; set LOAD_IN_4BIT=1 to enable.
            load_kwargs: dict = {
                "device_map": device_map,
                "max_memory": max_memory,
                "trust_remote_code": True,
                "attn_implementation": _attn_impl(),  # flash_attention_2 > sdpa > eager; auto-detected from GPU
                "dtype": torch.float16,
                "low_cpu_mem_usage": True,
            }
            if max_memory is None:
                load_kwargs.pop("max_memory", None)
            if os.getenv("LOAD_IN_4BIT", "").strip() not in ("", "0"):
                from transformers import BitsAndBytesConfig
                load_kwargs["quantization_config"] = BitsAndBytesConfig(
                    load_in_4bit=True,
                    bnb_4bit_use_double_quant=True,
                    bnb_4bit_quant_type="nf4",
                    bnb_4bit_compute_dtype=torch.float16,
                )
                load_kwargs.pop("torch_dtype", None)
                logger.info("4-bit BitsAndBytes quantization enabled.")
            elif os.getenv("LOAD_IN_8BIT", "").strip() not in ("", "0"):
                # LOAD_IN_8BIT was documented nowhere and implemented nowhere: only
                # the 4-bit branch existed, so exporting it changed nothing and a
                # 27B kept loading at full width. Measured: the same run OOM'd
                # byte-for-byte with the variable set and unset.
                from transformers import BitsAndBytesConfig
                # `llm_int8_enable_fp32_cpu_offload` is not optional for a model
                # that does not fit entirely in VRAM. Without it bitsandbytes
                # REFUSES any module dispatched to CPU or disk — it raises rather
                # than spilling — and the loader then falls all the way back to a
                # full-CPU load, which is minutes per token. Measured on the 27B
                # at int8 across 2×12GB: ~26GB quantized against 24GB available,
                # hard failure, then a CPU load that never finished. With the flag
                # the overflow layers ride in fp32 on the host and the rest stays
                # on the cards.
                load_kwargs["quantization_config"] = BitsAndBytesConfig(
                    load_in_8bit=True,
                    llm_int8_enable_fp32_cpu_offload=True,
                )
                load_kwargs.pop("torch_dtype", None)
                load_kwargs.pop("dtype", None)
                logger.info("8-bit BitsAndBytes quantization enabled "
                            "(fp32 CPU offload permitted for overflow layers).")

            load_kwargs["local_files_only"] = True
            # ── GrammaFormer detection ──────────────────────────────────
            _cfg_p = Path(self.model_path) / "config.json"
            _is_grammaformer = False
            if _cfg_p.exists():
                try:
                    import json as _j2
                    _cfg = _j2.loads(_cfg_p.read_text())
                    _is_grammaformer = _cfg.get("_grammaformer_marker") == "grammaformer_v1"
                except Exception:
                    pass

            if _is_grammaformer:
                print("[GF] detected grammaformer; loading ...", flush=True)
                _gf_root = str(Path(__file__).resolve().parent.parent)
                import sys as _sys2
                if _gf_root not in _sys2.path:
                    _sys2.path.insert(0, _gf_root)
                from framework.grammaformer import GrammaFormerForCausalLM
                print("[GF] reading pytorch_model.bin ...", flush=True)
                mdl = GrammaFormerForCausalLM.from_pretrained(self.model_path)
                print("[GF] weights loaded to CPU.", flush=True)
                mdl = mdl.to(torch.bfloat16)
                # Pick CUDA device — wrap entirely so any cuDNN/CUDA init failure
                # falls back gracefully to CPU without crashing the agent.
                _dev_target: Any = "cpu"
                try:
                    if torch.cuda.is_available() and not _cpu_forced():
                        _cands = ig_devices() or list(range(torch.cuda.device_count()))
                        _best = max(_cands, key=lambda i: torch.cuda.mem_get_info(i)[0])
                        _free_gb = torch.cuda.mem_get_info(_best)[0] / 1024 ** 3
                        _model_gb = sum(p.numel() * p.element_size()
                                       for p in mdl.parameters()) / 1024 ** 3
                        print(f"[GF] GPU {_best}: {_free_gb:.1f} GB free, model {_model_gb:.1f} GB (bf16)", flush=True)
                        if _free_gb > _model_gb + 1.5:
                            _dev_target = _best
                        else:
                            print(f"[GF] not enough VRAM; staying on CPU.", flush=True)
                    if _dev_target != "cpu":
                        print(f"[GF] moving to cuda:{_dev_target} ...", flush=True)
                        mdl = mdl.to(_dev_target)
                except Exception as _cuda_err:
                    print(f"[GF] CUDA unavailable ({type(_cuda_err).__name__}: {_cuda_err}); using CPU.", flush=True)
                    mdl = mdl.to("cpu").to(torch.float32)
                    _dev_target = "cpu"
                mdl.eval()
                print(f"[GF] ready on {mdl.device}.", flush=True)
            else:
                try:
                    mdl = AutoModelForCausalLM.from_pretrained(self.model_path, **load_kwargs)
                    logger.info(f"Local model loaded (device_map={device_map}).")
                except Exception as e:
                    # A CPU fallback is not a detail. It is the difference between
                    # an ⊙perator that answers and one that appears to hang or to
                    # return nothing, because a 27B on CPU cannot finish a winding
                    # in any time the loop will wait — which is exactly how "the
                    # model returns an empty turn" was produced, with the real
                    # cause a quiet line in a log nobody reads. Say it loudly, on
                    # stderr, with the size that did not fit.
                    import sys as _sys
                    try:
                        _n_gb = sum(
                            f.stat().st_size for f in Path(self.model_path).glob("*.safetensors")
                        ) / 1024 ** 3
                    except Exception:
                        _n_gb = 0.0
                    _banner = (
                        "\n" + "!" * 72 +
                        f"\n!! LOCAL MODEL FELL BACK TO CPU — generation will be minutes per token."
                        f"\n!! model : {self.model_path} ({_n_gb:.1f} GB on disk)"
                        f"\n!! reason: {str(e)[:300]}"
                        f"\n!! This model does not fit the GPUs as configured. Use a smaller"
                        f"\n!! checkpoint, LOAD_IN_4BIT=1, or serve it with vLLM instead."
                        "\n" + "!" * 72 + "\n"
                    )
                    print(_banner, file=_sys.stderr, flush=True)
                    logger.warning(f"Load failed ({e}); retrying on CPU.")
                    load_kwargs["device_map"] = "cpu"
                    load_kwargs.pop("max_memory", None)
                    load_kwargs["dtype"] = torch.float32
                    load_kwargs.pop("quantization_config", None)
                    mdl = AutoModelForCausalLM.from_pretrained(self.model_path, **load_kwargs)
                    logger.info("Local model loaded on CPU.")
                mdl.eval()

            # ── Toroidal attention integration ──────────────────────────
            # IG_TOROIDAL_ATTENTION=1 replaces flash_attn/sdpa with
            # FFT-based circulant convolution on Z_N or Z_m×Z_n.
            # Config: IG_TOROIDAL_SIGMA=0.15 (kernel width),
            #         IG_TOROIDAL_MODE=1d|2d (geometry)
            if os.getenv("IG_TOROIDAL_ATTENTION", "").strip() not in ("", "0"):
                _sigma = float(os.getenv("IG_TOROIDAL_SIGMA", "0.15"))
                _mode = os.getenv("IG_TOROIDAL_MODE", "1d").strip()
                _layers_s = os.getenv("IG_TOROIDAL_LAYERS", "").strip()
                _layers = None
                if _layers_s:
                    _layers = [int(x.strip()) for x in _layers_s.split(",") if x.strip().isdigit()]
                try:
                    from framework.ig_toroidal_attention import patch_with_toroidal
                    patch_with_toroidal(mdl, sigma=_sigma, mode=_mode,
                                       layers_to_patch=_layers)
                    logger.info(
                        f"Toroidal attention active (σ={_sigma}, {_mode}"
                        + (f", layers={_layers}" if _layers else ", all layers")
                        + ")"
                    )
                except Exception as _tor_err:
                    logger.warning(
                        f"Toroidal attention patch failed ({_tor_err}); "
                        f"using default attention ({_attn_impl()})."
                    )
            # ─────────────────────────────────────────────────────────
            LocalProvider._tokenizer = tok
            LocalProvider._model = mdl
            LocalProvider._loaded_path = self.model_path
            logger.info("Local model ready.")

    def _sync_generate(
        self,
        prompt: str,
        system: Optional[str],
        temperature: float,
        max_new_tokens: int,
        stream: bool = False,
        on_token=None,
    ) -> str:
        """Route local inference through the Rust kernel (candle in-process)."""
        if on_token is not None:
            return self._stream_generate(prompt, system, temperature, max_new_tokens, on_token)
        return self._kernel_generate(prompt, system, temperature, max_new_tokens, stream)

    def _stream_generate(
        self,
        prompt: str,
        system: Optional[str],
        temperature: float,
        max_new_tokens: int,
        on_token,
    ) -> str:
        """Generate in-process, handing back each token as the model produces it.

        The weights are already resident here, so generation can be watched
        directly rather than inferred from a subprocess's stderr: transformers'
        TextIteratorStreamer puts decoded text on a queue as it is generated,
        `generate` runs on a worker thread, and this loop drains the queue,
        calling `on_token` per piece and accumulating the whole answer to return.

        Sampling follows the model's card, the same table the non-streaming path
        uses. The full text is still the return value, so a streaming call and a
        silent one produce the same answer by the same route.
        """
        import threading
        import torch
        from transformers import TextIteratorStreamer

        self._ensure_loaded()
        tok = LocalProvider._tokenizer
        mdl = LocalProvider._model

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        text = tok.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True,
            enable_thinking=enable_thinking,
        )
        inputs = tok(text, return_tensors="pt").to(mdl.device)

        card = _sampling_card(self.model_path)
        streamer = TextIteratorStreamer(tok, skip_prompt=True, skip_special_tokens=True)
        gen_kwargs = dict(
            **inputs,
            streamer=streamer,
            max_new_tokens=int(max_new_tokens),
            do_sample=temperature > 0,
            pad_token_id=tok.eos_token_id,
            eos_token_id=tok.eos_token_id,
        )
        if temperature > 0:
            gen_kwargs.update(temperature=temperature, top_p=card["top_p"], top_k=card["top_k"])

        error: List[BaseException] = []

        def _run():
            try:
                with torch.no_grad():
                    mdl.generate(**gen_kwargs)
            except BaseException as exc:            # surfaced after the drain
                error.append(exc)

        worker = threading.Thread(target=_run, daemon=True)
        worker.start()

        pieces: List[str] = []
        for piece in streamer:
            if piece:
                pieces.append(piece)
                on_token(piece)
        worker.join()
        if error:
            raise error[0]

        response = "".join(pieces).strip()
        response = re.sub(r"<think>.*?</think>", "", response, flags=re.DOTALL).strip()
        return response

    def _kernel_generate(
        self,
        prompt: str,
        system: Optional[str],
        temperature: float,
        max_new_tokens: int,
        stream: bool = False,
    ) -> str:
        import subprocess

        if not Path(self.ask_bin).exists():
            raise RuntimeError(
                f"ask binary not found: {self.ask_bin}. Set MODOT_ASK_BIN, and build "
                f"it with `cargo build --release --features local,cuda` (a plain "
                f"build strips the local provider)."
            )
        cmd = [
            self.ask_bin,
            "--provider", "local",
            "--raw",
            "--temperature", str(temperature),
            "--max-tokens", str(int(max_new_tokens)),
        ]
        if system:
            cmd += ["--system", system]
        cmd += ["--ask", prompt]
        # enable_thinking mirrors MoDoT's --think toggle; keep it explicit so the
        # kernel's reasoning state matches ob3ect's, not the binary's own default.
        env = dict(os.environ)
        env["IG_THINK"] = env["MODOT_THINK"] = "1" if enable_thinking else "0"
        # The kernel writes its live token stream to STDERR (IG_LOCAL_STREAM, on
        # by default) and the finished answer to stdout. Capturing stderr is what
        # swallows the stream, so under `stream` it is left attached to the
        # terminal and the tokens appear as they are generated. stdout is still
        # captured — the answer is a return value, not a display.
        if stream:
            env.setdefault("IG_LOCAL_STREAM", "1")
            proc = subprocess.run(cmd, stdout=subprocess.PIPE, text=True, env=env)
        else:
            proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
        if proc.returncode != 0:
            raise RuntimeError(
                f"kernel ask (local/raw) failed [{proc.returncode}]: "
                f"{(proc.stderr or '').strip() or proc.stdout.strip()}"
            )
        response = proc.stdout.strip()
        response = re.sub(r"<think>.*?</think>", "", response, flags=re.DOTALL).strip()
        return response

    def _transformers_generate(
        self,
        prompt: str,
        system: Optional[str],
        temperature: float,
        max_new_tokens: int,
    ) -> str:
        # Retained, unused: the former pure-Python in-process path. Kept so a
        # non-kernel fallback exists, but `_sync_generate` no longer calls it —
        # local inference is owned by the Rust kernel (see _kernel_generate).
        import torch

        self._ensure_loaded()
        tok = LocalProvider._tokenizer
        mdl = LocalProvider._model

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        text = tok.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True,
            enable_thinking=enable_thinking,
        )
        _dev = mdl.device

        # ── Nested-tensor path when sequences have variable length ──────
        # Tokenize → if multiple sequences with different lengths detected,
        # wrap with torch.nested.as_nested_tensor (jagged layout).
        # For single-sequence generation (standard generate), fall back to
        # the padded tensor path since transformers' generate() expects dense.
        inputs = tok(text, return_tensors="pt")
        input_ids = inputs.input_ids

        # Detect variable-length sequences in a batch context
        if hasattr(self, "use_nested_tensor") and self.use_nested_tensor and input_ids.dim() == 2:
            seq_lengths = (input_ids != tok.pad_token_id).sum(dim=1)
            if len(set(seq_lengths.tolist())) > 1:
                # Variable-length batch → wrap as jagged nested tensor
                tensors = [input_ids[i, :seq_lengths[i]] for i in range(input_ids.size(0))]
                nested_ids = torch.nested.nested_tensor(tensors, layout=torch.jagged)
                logger.info(f"Wrapped {input_ids.size(0)} variable-length sequences as nested tensor "
                            f"(lengths: {seq_lengths.tolist()})")
                # For autoregressive generation with transformers, we still need
                # the last element as a dense tensor; the nested path improves
                # encoding fidelity (⋈^ì → ⋈^ż) but we fall back to padded for generate
                input_ids = inputs.input_ids
            else:
                input_ids = inputs.input_ids
        else:
            input_ids = inputs.input_ids

        input_ids = input_ids.to(_dev)
        attention_mask = inputs.get("attention_mask")
        if attention_mask is not None:
            attention_mask = attention_mask.to(_dev)

        # GrammaFormer has no KV cache: truncate context and cap output to keep latency sane.
        _is_gf = type(mdl).__name__ == "GrammaFormerForCausalLM"
        if _is_gf:
            _GF_MAX_CTX = 2048
            _GF_MAX_NEW = 128
            if input_ids.shape[1] > _GF_MAX_CTX:
                print(f"[GF] truncating context {input_ids.shape[1]} → {_GF_MAX_CTX}", flush=True)
                input_ids = input_ids[:, -_GF_MAX_CTX:]
                if attention_mask is not None:
                    attention_mask = attention_mask[:, -_GF_MAX_CTX:]
            if max_new_tokens > _GF_MAX_NEW:
                print(f"[GF] capping max_new_tokens {max_new_tokens} → {_GF_MAX_NEW}", flush=True)
                max_new_tokens = _GF_MAX_NEW

        if _dev.type == "cuda":
            try:
                _w = torch.zeros(1, device=_dev)
                torch.cuda.synchronize(_dev)
                del _w
            except Exception:
                pass

        with torch.no_grad():
            # Clear max_length from generation config so max_new_tokens is unambiguous
            if hasattr(mdl, "generation_config") and hasattr(mdl.generation_config, "max_length"):
                mdl.generation_config.max_length = None
            # Sampling from the model's own card. Qwen3 non-thinking: temp=0.7,
            # top_p=0.8, top_k=20. Qwen3.5 keeps top_k=20 and adds a PRESENCE
            # penalty of 1.5 in both modes — additive, once per distinct token,
            # which is not what a repetition penalty does and cannot be spelled
            # as one. A caller temperature of 0 still means greedy.
            _is_gf = type(mdl).__name__ == "GrammaFormerForCausalLM"
            _card = _sampling_card(self.model_path)
            gen_kwargs = {
                "input_ids": input_ids,
                "max_new_tokens": max_new_tokens,
                "temperature": temperature if temperature > 0 else None,
                "do_sample": temperature > 0,
                "pad_token_id": tok.eos_token_id,
                "eos_token_id": tok.eos_token_id,
            }
            if temperature > 0:
                gen_kwargs["top_k"] = _card["top_k"]
                gen_kwargs["top_p"] = _card["top_p"]
                if _card["presence_penalty"]:
                    # transformers spells this encoder_repetition_penalty-free:
                    # the additive form is exposed as `presence_penalty` only on
                    # newer versions, so pass it when the installed generate()
                    # accepts it and say so plainly when it does not.
                    import inspect as _inspect
                    if "presence_penalty" in _inspect.signature(mdl.generate).parameters or hasattr(
                        mdl.generation_config, "presence_penalty"
                    ):
                        gen_kwargs["presence_penalty"] = _card["presence_penalty"]
                    else:
                        logger.info(
                            "transformers here has no presence_penalty; the card asks for "
                            f"{_card['presence_penalty']} and it is being left off rather than "
                            "substituted with a repetition penalty, which is a different thing."
                        )
            elif _is_gf:
                gen_kwargs["top_k"] = 20
                gen_kwargs["top_p"] = 0.8
            if attention_mask is not None:
                gen_kwargs["attention_mask"] = attention_mask
            try:
                outputs = mdl.generate(**gen_kwargs)
            except RuntimeError as _cuda_err:
                if _dev.type != "cuda" or not (
                    "cuda" in str(_cuda_err).lower() or "device" in str(_cuda_err).lower()
                ):
                    raise
                logger.warning(f"GPU generate failed ({_cuda_err}); reloading on CPU.")
                # A CUDA fault leaves the context sticky: every later CUDA call in
                # this process raises again, so the whole process stays on the host
                # from here. FORCE_CPU is how _ensure_loaded is already told that,
                # which is why the reload goes back through it rather than
                # duplicating the GrammaFormer/AutoModel branch.
                os.environ["FORCE_CPU"] = "1"
                LocalProvider._model = None
                LocalProvider._loaded_path = None
                del mdl
                try:
                    torch.cuda.empty_cache()
                except Exception:
                    pass
                self._ensure_loaded()
                mdl = LocalProvider._model
                _dev = mdl.device
                gen_kwargs["input_ids"] = input_ids = input_ids.to(_dev)
                if attention_mask is not None:
                    gen_kwargs["attention_mask"] = attention_mask.to(_dev)
                outputs = mdl.generate(**gen_kwargs)

        new_tokens = outputs[0][input_ids.shape[1]:]
        response = tok.decode(new_tokens, skip_special_tokens=True).strip()
        # Strip any stray thinking blocks
        response = re.sub(r"<think>.*?</think>", "", response, flags=re.DOTALL).strip()
        return response

    async def query(self, prompt: str, **kwargs) -> str:
        system = kwargs.get("system")
        temperature = float(kwargs.get("temperature", 0.7))
        # None at the call site means UNCAPPED, which the HTTP route expresses by
        # omitting the field. transformers needs a number, so uncapped becomes the
        # largest generation this provider will do — int(None) raised TypeError
        # and made a loaded local model read as a broken lane in the fallback chain.
        _max_tokens = kwargs.get("max_tokens", 512)
        max_tokens = _LOCAL_UNCAPPED_MAX_TOKENS if _max_tokens is None else int(_max_tokens)

        cached = await self.get_cached_response(
            prompt, model=self.model_path, temperature=temperature, max_tokens=max_tokens
        )
        if cached:
            return cached

        # `on_token` is the streaming request, and it is served in-process: the
        # weights are already here, so the tokens are handed over as the model
        # produces them rather than read off a subprocess's stderr.
        on_token = kwargs.get("on_token")
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None, self._sync_generate, prompt, system, temperature, max_tokens,
            on_token is not None, on_token,
        )

        await self.cache_response(
            prompt, result, model=self.model_path, temperature=temperature, max_tokens=max_tokens
        )
        return result


class MistralProvider(LLMProvider):
    """LLM Provider for Mistral (Async)."""
    def __init__(self, api_key: str, model: Optional[str] = None):
        super().__init__()
        self.api_key = api_key
        # Use config-driven default if model not specified
        self.model = model or _get_default_model("mistral")
        self.client = None

    @llm_retry
    async def query(self, prompt: str, **kwargs) -> str:
        system = kwargs.get("system")
        cached_response = await self.get_cached_response(prompt, model=self.model)
        if cached_response:
            return cached_response

        from mistralai import Mistral

        if self.client is None:
            self.client = Mistral(api_key=self.api_key)

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        try:
            chat_response = await self.client.chat.complete_async(
                model=self.model,
                messages=messages,
            )

            if chat_response.choices:
                content = chat_response.choices[0].message.content
                content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()
                await self.cache_response(prompt, content, model=self.model)
                return content
            return "Error: No response choices from API."
        except Exception as e:
            logger.error(f"Error during Mistral API call: {e}")
            raise


class ModelRouter:
    """
    Intelligent router that selects the best provider for a given task type.

    get_provider_chain() returns an ordered preference list; get_adaptive_provider()
    walks that list and falls back to the next candidate on failure.
    """

    def __init__(self):
        self.task_model_mapping: Dict[str, List[str]] = {
            'coding':    ['aider', 'qwen', 'mistral', 'deepseek'],
            'refactor':  ['aider', 'qwen', 'deepseek', 'mistral'],
            'reasoning': ['qwen', 'deepseek', 'mistral'],
            'creative':  ['qwen', 'deepseek', 'mistral'],
            'analysis':  ['qwen', 'deepseek', 'mistral'],
            'general':   ['qwen', 'mistral', 'deepseek'],
            'imscription_generation': ['qwen', 'deepseek'],
        }
        # Track which providers have failed during this session
        self._failed_providers: set = set()

    def get_provider_chain(self, task_type: str) -> List[str]:
        """Return the ordered list of provider names for a task type."""
        return self.task_model_mapping.get(task_type, ['qwen', 'mistral', 'deepseek'])

    def select_best_provider(self, task_type: str) -> str:
        """Return the top-priority available provider for a task type."""
        for name in self.get_provider_chain(task_type):
            if name not in self._failed_providers:
                return name
        # All known providers have failed — reset and try first in chain
        self._failed_providers.clear()
        return self.get_provider_chain(task_type)[0]

    def mark_failed(self, provider_name: str) -> None:
        """Mark a provider as unavailable for this session."""
        self._failed_providers.add(provider_name)
        logger.warning(f"Provider '{provider_name}' marked as failed; will fall back to next in chain.")


def _served_model_id(chat_url: str) -> Optional[str]:
    """The id a local OpenAI-compatible server reports, or None.

    llama-server answers /v1/models with the GGUF path as the id and rejects a
    name it does not serve, so guessing one turns every ob3ect call into a 400.
    Asking costs one request and removes the guess.
    """
    try:
        import httpx
        models_url = chat_url.replace('/chat/completions', '/models')
        r = httpx.get(models_url, timeout=3.0)
        r.raise_for_status()
        data = r.json().get('data') or []
        if data:
            return data[0].get('id')
    except Exception:
        return None
    return None


def get_llm_provider(provider_name: str, **kwargs) -> LLMProvider:
    """
    Get LLM provider instance by name.

    Args:
        provider_name: Provider name (anthropic, deepseek, qwen, mistral, google, aider)
        **kwargs: Provider-specific configuration

    Returns:
        LLMProvider instance

    Raises:
        ValueError: If provider not supported or API key missing
    """
    provider_name = provider_name.lower()

    # Local provider — no API key required
    if provider_name == 'local':
        return LocalProvider(model_path=kwargs.get("model_path"))

    # OpenAI-compatible servers running on this machine — vLLM, llama-server,
    # Ollama, LM Studio. No API key: the endpoint is on loopback.
    #
    # The endpoint table is NOT redefined here. `agents/agents_cli.py` already
    # owns LOCAL_BASE_URLS (vllm -> localhost:8000/v1 and friends) and that is
    # the built integration; this only makes it reachable from the provider
    # factory that ob3ect uses, which previously had no path to it at all.
    if provider_name in ('vllm', 'llama-server', 'llamacpp', 'ollama',
                         'lm-studio', 'lmstudio', 'local-http'):
        base = None
        try:
            from imscribing_grammar.agents.agents_cli import LOCAL_BASE_URLS
            base = LOCAL_BASE_URLS.get(provider_name)
        except Exception:
            pass
        if base is None:
            # Same defaults as that table, used only when it cannot be imported.
            base = {
                'vllm': 'http://localhost:8000/v1',
                'llama-server': 'http://localhost:8000/v1',
                'llamacpp': 'http://localhost:8000/v1',
                'local-http': os.environ.get('LOCAL_BASE_URL', 'http://localhost:8000/v1'),
                'ollama': os.environ.get('OLLAMA_HOST', 'http://localhost:11434') + '/v1',
                'lm-studio': 'http://localhost:1234/v1',
                'lmstudio': 'http://localhost:1234/v1',
            }[provider_name]
        base = os.environ.get('IG_LOCAL_HTTP_BASE_URL', base).rstrip('/')
        if not base.endswith('/chat/completions'):
            base = base + '/chat/completions'
        # Which model to name. A local server serves exactly one thing and
        # rejects any other id, so ITS answer outranks the environment.
        #
        # IG_MODEL routinely holds a cloud slug (deepseek/deepseek-v4-pro was in
        # the environment when this was written). Handing that to llama-server
        # is a guaranteed 400 — the same mistake this file already guards in the
        # other direction, where a local checkpoint path must never go to a
        # cloud provider. Precedence: explicit argument, then a prefixed
        # IG_MODEL naming this route, then whatever the server reports, and a
        # bare cloud-shaped IG_MODEL is ignored rather than forwarded.
        model = kwargs.get('model') or ''
        env_model = (os.environ.get('IG_MODEL') or '').strip()
        if not model and ':' in env_model:
            prefix, rest = env_model.split(':', 1)
            if prefix.lower() == provider_name:
                model = rest
        if not model:
            model = _served_model_id(base) or ''
        if not model and env_model and '/' not in env_model:
            model = env_model
        if not model:
            model = 'default'
        return HttpProvider(api_key='sk-local', model=model,
                            base_url=base, provider_name=provider_name)

    # Special case: aider doesn't require API key (uses underlying LLM's keys)
    if provider_name == 'aider':
        from .aider_provider import AiderLLMProvider
        return AiderLLMProvider(**kwargs)

    # Canonical API key env var overrides (providers that don't follow {NAME}_API_KEY)
    _api_key_env_overrides = {
        "google": "GOOGLE_API_KEY",
        "gemini": "GOOGLE_API_KEY",
    }
    api_key_env = _api_key_env_overrides.get(provider_name, f"{provider_name.upper()}_API_KEY")
    api_key = os.getenv(api_key_env)

    if not api_key and provider_name not in ('google', 'gemini'):
        raise ValueError(f"{api_key_env} environment variable not set.")

    # IG_MODEL env var → default model when not explicitly passed
    # IG_MODEL names ONE provider's model, and it is read here by every
    # provider the fallback chain reaches. IG_PROVIDER=llamacpp with
    # IG_MODEL=Q3p527b meant OpenRouter and DeepSeek were both handed a local
    # model nickname and answered 400 "not a valid model ID" — a routing fault
    # wearing a billing fault's clothes. A `provider:model` prefix names its
    # route explicitly; a bare value belongs to IG_PROVIDER when one is set,
    # and is ignored by everyone else.
    if "model" not in kwargs or kwargs.get("model") is None:
        ig_model = os.environ.get("IG_MODEL", "").strip()
        ig_provider = os.environ.get("IG_PROVIDER", "").strip().lower()
        if ig_model and ':' in ig_model:
            prefix, rest = ig_model.split(':', 1)
            ig_model = rest if prefix.lower() == provider_name else ""
        elif ig_model and ig_provider and ig_provider != provider_name:
            ig_model = ""
        if ig_model:
            kwargs["model"] = ig_model

    if provider_name == 'qwen':
        return QwenProvider(api_key=api_key, **kwargs)
    elif provider_name == 'mistral':
        return MistralProvider(api_key=api_key, **kwargs)
    elif provider_name == 'anthropic':
        return AnthropicProvider(api_key=api_key, **kwargs)
    elif provider_name in ('google', 'gemini'):
        api_key = os.getenv("GOOGLE_API_KEY")
        return GoogleProvider(api_key=api_key, **kwargs)
    elif provider_name == 'deepseek':
        return DeepSeekProvider(api_key=api_key, **kwargs)
    elif provider_name == 'openrouter':
        return OpenRouterProvider(api_key=api_key, **kwargs)
    elif provider_name == 'orcarouter':
        return OrcaRouterProvider(api_key=api_key, **kwargs)
    elif provider_name == 'groq':
        return GroqProvider(api_key=api_key, **kwargs)
    elif provider_name == 'nvidia':
        return NvidiaProvider(api_key=api_key, **kwargs)
    elif provider_name in ('kilo', 'kilocode'):
        return KiloProvider(api_key=api_key, **kwargs)
    else:
        raise ValueError(f"Unsupported LLM provider: {provider_name}")


async def get_adaptive_provider(task_type: str = "general", **kwargs) -> Tuple[LLMProvider, str]:
    """
    Return the best available provider for task_type, falling back through the
    priority chain if a provider is misconfigured or unavailable.
    """
    router = ModelRouter()
    chain = router.get_provider_chain(task_type)

    last_error: Optional[Exception] = None
    for provider_name in chain:
        try:
            provider = get_llm_provider(provider_name, **kwargs)
            logger.info(f"Adaptive provider selected: {provider_name} for task_type='{task_type}'")
            return provider, provider_name
        except (ValueError, Exception) as e:
            logger.warning(f"Provider '{provider_name}' unavailable ({e}), trying next in chain.")
            last_error = e

    raise RuntimeError(
        f"No available LLM provider for task_type='{task_type}'. "
        f"Chain tried: {chain}. Last error: {last_error}"
    )