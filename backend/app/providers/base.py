"""Provider-independent LLM layer. Providers are data, not code: add one via the API Manager."""
from dataclasses import dataclass

import httpx

from app.core.security import validate_public_url

PRESETS = {
    "openrouter": {"base_url": "https://openrouter.ai/api/v1", "kind": "openai"},
    "openai": {"base_url": "https://api.openai.com/v1", "kind": "openai"},
    "groq": {"base_url": "https://api.groq.com/openai/v1", "kind": "openai"},
    "gemini": {"base_url": "https://generativelanguage.googleapis.com/v1beta", "kind": "gemini"},
    "custom": {"base_url": "", "kind": "openai"},
}

TASKS = ["video_analysis", "transcript_analysis", "highlight_detection", "title_generation",
         "description_generation", "caption_translation"]


class ProviderError(Exception):
    pass


@dataclass
class ProviderConfig:
    provider: str
    api_key: str
    base_url: str
    kind: str


def build_config(provider: str, api_key: str, base_url: str | None = None) -> ProviderConfig:
    if provider not in PRESETS:
        raise ProviderError(f"Unknown provider '{provider}'")
    preset = PRESETS[provider]
    url = (base_url or preset["base_url"]).rstrip("/")
    if not url:
        raise ProviderError("Custom providers need a base URL")
    try:
        # SSRF guard: custom endpoints must be public https
        # Preset hosts are fixed and trusted; only user-supplied endpoints need DNS-level checks.
        validate_public_url(url, resolve=(provider == "custom" or base_url is not None))
    except ValueError as e:
        raise ProviderError(f"Base URL rejected: {e}") from e
    return ProviderConfig(provider, api_key, url, preset["kind"])


def _err(r: httpx.Response) -> ProviderError:
    # Never echo request headers/keys; surface only status + short upstream message.
    try:
        msg = r.json().get("error", {})
        msg = msg.get("message") if isinstance(msg, dict) else str(msg)
    except Exception:
        msg = r.text[:200]
    return ProviderError(f"Provider returned {r.status_code}: {msg}")


async def list_models(cfg: ProviderConfig, client: httpx.AsyncClient | None = None) -> list[str]:
    own = client is None
    client = client or httpx.AsyncClient(timeout=20)
    try:
        if cfg.kind == "gemini":
            r = await client.get(f"{cfg.base_url}/models", params={"key": cfg.api_key})
            if r.status_code != 200:
                raise _err(r)
            return sorted(m["name"].removeprefix("models/") for m in r.json().get("models", [])
                          if "generateContent" in m.get("supportedGenerationMethods", []))
        r = await client.get(f"{cfg.base_url}/models", headers={"Authorization": f"Bearer {cfg.api_key}"})
        if r.status_code != 200:
            raise _err(r)
        return sorted(m["id"] for m in r.json().get("data", []))
    except httpx.HTTPError as e:
        raise ProviderError(f"Connection failed: {type(e).__name__}") from e
    finally:
        if own:
            await client.aclose()


async def chat_json(cfg: ProviderConfig, model: str, system: str, user: str,
                    client: httpx.AsyncClient | None = None) -> str:
    """Return the model's raw text (expected to be JSON)."""
    own = client is None
    client = client or httpx.AsyncClient(timeout=120)
    try:
        if cfg.kind == "gemini":
            r = await client.post(
                f"{cfg.base_url}/models/{model}:generateContent", params={"key": cfg.api_key},
                json={"systemInstruction": {"parts": [{"text": system}]},
                      "contents": [{"role": "user", "parts": [{"text": user}]}],
                      "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2}})
            if r.status_code != 200:
                raise _err(r)
            return r.json()["candidates"][0]["content"]["parts"][0]["text"]
        body = {"model": model, "temperature": 0.2,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "response_format": {"type": "json_object"}}
        r = await client.post(f"{cfg.base_url}/chat/completions", json=body,
                              headers={"Authorization": f"Bearer {cfg.api_key}"})
        if r.status_code != 200:
            raise _err(r)
        return r.json()["choices"][0]["message"]["content"]
    except httpx.HTTPError as e:
        raise ProviderError(f"Connection failed: {type(e).__name__}") from e
    except (KeyError, IndexError) as e:
        raise ProviderError("Unexpected provider response shape") from e
    finally:
        if own:
            await client.aclose()
